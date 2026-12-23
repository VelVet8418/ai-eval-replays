"""Recompute the offline report checks with Python 3.10+ and three pinned upstream files."""
import argparse
from collections import Counter
from concurrent.futures import Future
import csv
import difflib
from hashlib import sha256
from io import StringIO
from itertools import product, combinations
import json
from pathlib import Path
import re
import sys
from types import ModuleType

HERE = Path(__file__).resolve().parent
PINS = {
    "generate_report": "13df7118a3c50c83c4c3250a606d5f2b20b25a3d44cbc392b3d669ec75281453",
    "run_loop": "7bd6f674203168520517eec94c55f493c0d154339b061b4d7c0f0dad187d0f21",
    "run_eval": "43e3b8f80dbf69c343967ba77e268fae991d9fa3ed68b32a0ff02532cd48657f",
}


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"}:
        raise RuntimeError("offline only")


def module(name, code=""):
    m = ModuleType(name)
    sys.modules[name] = m
    exec(compile(code, name, "exec"), m.__dict__)
    return m


def candidate(source):
    replacements = {
        "    # Add rows for each iteration": (
            "    def query_summary(passed, total):\n"
            "        if passed is None or not total:\n"
            "            return ''\n"
            "        return f'<strong>{passed}/{total} queries passed</strong><br>'\n\n"
            "    # Add rows for each iteration"
        ),
        "Best Score:</strong>": "Best Score (queries passed):</strong>",
        '<div class="summary">': '<div class="summary">\n        <p>The highlighted row maximizes queries passed on Test, or Train without a test set. Attempt counts are descriptive.</p>',
    }
    for key in ("train", "test"):
        original = '<td><span class="score {' + key + '_class}">'
        replacements[original] = (
            '<td>{query_summary(' + key + '_passed, ' + key + '_total)}'
            '<span class="score {' + key + '_class}">'
        )
        tail = '{' + key + '_runs}</span></td>'
        replacements[tail] = '{' + key + '_runs} attempts correct</span></td>'
    for before, after in replacements.items():
        assert source.count(before) == 1
        source = source.replace(before, after)
    return source


def load(root):
    source = {}
    for key, digest in PINS.items():
        raw = (root / (key + ".py")).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Expected pinned LF bytes for {key}.py")
        source[key] = raw.decode()
    module("scripts").__path__ = []
    module("scripts.utils").parse_skill_md = lambda path: ("example", "A", "")
    module("scripts.improve_description").improve_description = lambda **kw: "B"
    renderer = module("scripts.generate_report", source["generate_report"])
    evaluator = module("scripts.run_eval", source["run_eval"])
    loop = module("scripts.run_loop", source["run_loop"])
    loop.find_project_root = lambda: Path(".")
    edited = candidate(source["generate_report"])
    probe = module("probe_report", edited)
    name = "skills/skill-creator/scripts/generate_report.py"
    diff = "".join(difflib.unified_diff(source["generate_report"].splitlines(True),
                   edited.splitlines(True), "a/"+name, "b/"+name, n=1))
    return evaluator, loop, renderer, probe, diff


def simulate(evaluator, loop, vectors, repeats):
    # The pinned splitter determines the held-out identities and their polarities.
    queries = [dict(query=f"q{i}", should_trigger=i < 5) for i in range(10)]
    train, test = loop.split_eval_set(queries, 0.4)
    assert [q["should_trigger"] for q in test] == [True, True, False, False]
    polarity = {q["query"]: q["should_trigger"] for q in queries}
    index = {q["query"]: i for i, q in enumerate(test)}
    submitted = Counter()

    class LocalPool:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def submit(self, worker, query, name, desc, *args):
            assert worker is evaluator.run_single_query
            n = submitted[desc, query]
            submitted[desc, query] += 1
            num_correct = vectors[ord(desc)-65][index[query]] if query in index else 0
            answer = polarity[query] if n < num_correct else not polarity[query]
            f = Future()
            f.set_result(answer)
            return f

    evaluator.ProcessPoolExecutor = LocalPool
    evaluator.as_completed = iter  # deterministic order of already completed futures
    data = loop.run_loop(queries, Path("."), None, 1, 30, len(vectors), repeats,
                         0.5, 0.4, "offline", False)
    assert data["iterations_run"] == len(vectors)
    assert len(submitted) == 10*len(vectors) and set(submitted.values()) == {repeats}
    assert data["train_size"] == len(train) == 6 and data["test_size"] == 4
    return data


def verify(data, vectors, repeats, renderer, probe):
    # Independent half-threshold arithmetic. An exact tie passes a positive query only.
    passes = [sum(2*c >= repeats if i < 2 else 2*c > repeats for i,c in enumerate(v))
              for v in vectors]
    winner = passes.index(max(passes))
    assert data["best_description"] == "AB"[winner]
    assert data["best_score"] == f"{passes[winner]}/4"
    before = json.dumps(data)
    original, edited = renderer.generate_html(data), probe.generate_html(data)
    assert json.dumps(data) == before
    assert "Best Score (queries passed):</strong> "+data["best_score"]+" (test)" in edited
    assert "Best Score:</strong> "+data["best_score"]+" (test)" in original
    for page in (original, edited):
        assert re.findall(r'<tr class="best-row">\s*<td>(\d+)</td>', page) == [str(winner+1)]
    assert re.findall(r'<td class="result .*?</td>', original) == re.findall(r'<td class="result .*?</td>', edited)
    raw = re.findall(r'<span class="score [^"]+">([\d/]+)</span>', original)
    rows = re.findall(r'<strong>([\d/]+) queries passed</strong><br><span class="score [^"]+">([\d/]+) attempts correct</span>', edited)
    assert len(raw) == len(rows) == 2*len(vectors)
    for j, v in enumerate(vectors):
        h = data["history"][j]
        assert h["test_passed"] == passes[j]
        assert h["train_passed"] == 0
        assert rows[2*j] == ("0/6", raw[2*j]) == ("0/6", f"0/{6*repeats}")
        assert rows[2*j+1] == (f"{passes[j]}/4", raw[2*j+1]) == (f"{passes[j]}/4", f"{sum(v)}/{4*repeats}")
        yield [repeats, *v, passes[j], sum(v), raw[2*j+1], *rows[2*j+1]]


def table(header, rows):
    out = StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header.split())
    w.writerows(rows)
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scripts", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.addaudithook(offline)
    evaluator, loop, renderer, probe, diff = load(args.scripts)
    header = "attempts_each positive_1 positive_2 negative_1 negative_2 passed correct original_test candidate_queries candidate_attempts"
    pairs = [((2,2,2,2), (3,3,3,1)), ((3,3,3,1), (2,2,2,2)),
             ((2,2,2,2),(3,3,3,3)), ((3,3,3,3),(0,0,0,0))]
    examples = []
    for n, vectors in enumerate(pairs, 1):
        data = simulate(evaluator, loop, vectors, 3)
        for label, row in zip("AB", verify(data, vectors, 3, renderer, probe)):
            examples.append([n, label, data["best_description"], *row])
    all_rows, summary = [], []
    for repeats in (1, 2, 3, 5):
        rows = []
        for v in product(range(repeats+1), repeat=4):
            data = simulate(evaluator, loop, [v], repeats)
            rows.extend(verify(data, [v], repeats, renderer, probe))
        all_rows.extend(rows)
        # Each distinct pair of count vectors has equal weight here.
        counts = Counter()
        for a, b in combinations(rows, 2):
            x, y = a[5]-b[5], a[6]-b[6]
            key = ("opposite" if x*y < 0 else "same" if x*y > 0 else
                   "queries_tie" if y else "attempts_tie" if x else "both_tie")
            counts[key] += 1
        summary.append([repeats, len(rows), sum(counts.values()),
                        *(counts[k] for k in ("same", "opposite", "queries_tie", "attempts_tie", "both_tie"))])
    legacy = {"history": [{"iteration": 1, "passed": 1, "total": 1, "results": [
        dict(query="example", should_trigger=True, triggers=2, runs=3, **{"pass": True})]}]}
    html = probe.generate_html(legacy)
    assert "1/1 queries passed" in html and "None/None" not in html
    assert "2/3 attempts correct" in html and "0/0 queries passed" not in html
    output = {
        "examples.csv": table("pair iteration best "+header, examples),
        "grid.csv": table(header, all_rows),
        "summary.csv": table("attempts_each vectors pairs same opposite queries_tie attempts_tie both_tie", summary),
        "report.patch": diff,
    }
    for name, value in output.items():
        if args.check:
            assert (HERE/name).read_bytes().replace(b"\r\n", b"\n") == value.encode(), name
        else:
            (HERE/name).write_bytes(value.encode())
    print(output["summary.csv"], end="")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    main()
