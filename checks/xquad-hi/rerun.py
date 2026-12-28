"""Recompute a corpus-wide, deterministic normalization check without model calls."""

from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import sys
import tempfile
import types
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from design import LABELS, check, contrast, digest, expected, summary, variants


def download(url, limit):
    """Retry a transient transport failure. The caller checks pinned bytes separately."""
    from http.client import IncompleteRead
    from time import sleep
    from urllib.error import HTTPError

    for attempt in range(4):
        try:
            with urlopen(url, timeout=65) as response:
                return response.read(limit)
        except HTTPError as exc:
            if attempt == 3 or exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
        except (OSError, IncompleteRead):
            if attempt == 3:
                raise
        sleep(2**attempt)
    raise RuntimeError("unreachable")


def source(spec, folder, side, name):
    if folder:
        data = (folder / side / name).read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/{spec['repo']}/{spec['commit']}/{name}"
        data = download(url, 4000000)
    oid = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    if side == "official-hi":
        check(oid == spec["blob"] and hashlib.sha256(data).hexdigest() == spec["sha256"], name)
    else:
        check(oid == spec["files"][name], name)
    return data


def inputs(folder):
    data = json.loads((HERE / "inputs.json").read_bytes())
    files = {}
    work = [(data[s], "danda" + s, n) for s in ("base", "head") for n in data[s]["files"]]
    work.append((data["corpus"], "official-hi", "xquad.hi.json"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = [pool.submit(source, sp, folder, side, name) for sp, side, name in work]
        for (_, side, name), r in zip(work, results, strict=True):
            files[side, name] = r.result()
    return files


def execute(files, site):
    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.bind"):
            raise RuntimeError("Unexpected network during scoring")

    sys.addaudithook(offline)
    if site:
        sys.path.insert(0, str(site.resolve()))
    import pytest

    # The datasets import is used only as a type annotation on an unused preprocessing path.
    stub = types.ModuleType("datasets")
    stub.Dataset = type("Dataset", (), {})
    sys.modules["datasets"] = stub
    os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    rows = json.loads(files["official-hi", "xquad.hi.json"])["data"]
    records = [q for part in rows for p in part["paragraphs"] for q in p["qas"]]
    ids = [q["id"] for q in records]
    check(
        len(set(ids)) == len(records) == 1190 and all(len(q["answers"]) == 1 for q in records),
        "single answers",
    )
    golds = [q["answers"][0]["text"] for q in records]
    result = {
        "size": len(golds),
        "distinct": len(set(golds)),
        "ids": digest(ids),
        "ends_with_mark": sum(g.endswith(("।", "॥")) for g in golds),
        "groups": {},
    }
    with tempfile.TemporaryDirectory(prefix="xquad-") as tmp:
        wd = Path(tmp).resolve()
        for (side, n), content in files.items():
            if side == "official-hi":
                continue
            dst = wd / side / n
            check(wd in dst.resolve().parents, "destination")
            dst.parent.mkdir(exist_ok=True, parents=True)
            dst.write_bytes(content)
        sys.path.insert(0, str(wd / "dandahead"))
        from lm_eval.tasks.xquad.utils import process_results_hi, process_results_qa

        base = types.ModuleType("old_xquad")
        text = files["dandabase", "lm_eval/tasks/xquad/utils.py"]
        exec(compile(text, "base_xquad.py", "exec"), base.__dict__)
        for n in (
            "lm_eval/api/squad_metrics.py",
            "lm_eval/tasks/mlqa/utils.py",
            "lm_eval/tasks/xquad/xquad_common_yaml",
        ):
            check(files["dandabase", n] == files["dandahead", n], n)
        check(
            b"!function utils.process_results_hi"
            in files["dandahead", "lm_eval/tasks/xquad/xquad_hi.yaml"],
            "callback",
        )
        check(
            b"!function utils.process_results_qa"
            in files["dandabase", "lm_eval/tasks/xquad/xquad_common_yaml"],
            "default",
        )
        check(
            b"process_results" not in files["dandabase", "lm_eval/tasks/xquad/xquad_hi.yaml"],
            "inherited",
        )

        class Tests:
            def __init__(self):
                self.outcomes = []

            def pytest_runtest_logreport(self, report):
                if report.when == "call" or not report.passed:
                    self.outcomes.append(report.outcome)

        tests = Tests()
        path = wd / "dandahead" / "tests/test_xquad_hi_metrics.py"
        status = pytest.main(
            ["-p", "no:cacheprovider", "-q", "--disable-warnings", "--rootdir", str(wd), str(path)],
            plugins=[tests],
        )
        check(int(status) == 0 and tests.outcomes == ["passed"] * 7, "proposal tests")
        result["proposal_tests"] = len(tests.outcomes)

        def score(fn, g, p):
            d = fn({"answers": {"text": [g], "answer_start": [0]}}, [p])
            return [int(d["exact_match"]), round(float(d["f1"]), 12)]

        def strip_pair(t):
            return t.replace("।", "").replace("॥", "")

        for i, label in enumerate(LABELS):
            values = {k: [] for k in ("base", "head", "two")}
            for g in golds:
                p = variants(g)[i]
                observed = {
                    "base": score(base.process_results_qa, g, p),
                    "head": score(process_results_hi, g, p),
                    "two": score(base.process_results_qa, strip_pair(g), strip_pair(p)),
                }
                check(score(process_results_qa, g, p) == observed["base"], "generic regression")
                for mode, pair in observed.items():
                    check(pair == expected(g, p, mode), mode + " reference " + label)
                    values[mode].append(pair)
            row = {k: summary(scores) for k, scores in values.items()}
            row["comparison"] = contrast(ids, values)
            result["groups"][label] = row
            print(
                label,
                [(k, row[k]["exact"], row[k]["mean_f1"]) for k in values],
                "extra",
                row["comparison"]["two"]["changed"],
                flush=True,
            )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    use = p.add_mutually_exclusive_group(required=True)
    use.add_argument("--sources", type=Path)
    use.add_argument("--fetch", action="store_true")
    p.add_argument("--site", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    data = execute(inputs(args.sources), args.site)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(data, sort_keys=True, indent=1) + "\n")
    else:
        check(data == json.loads((HERE / "observed.json").read_bytes()), "different corpus observations")
        print("Matched all recorded outcomes.")
