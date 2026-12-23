"""Offline CLI identity and artifact checks. Python 3.10+ with the standard library."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
from hashlib import sha256
from io import StringIO
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

PINS = {
    "base": "b5d36aa75d7e090ce7b3112278bb8e2d104948de31d5e37eeaf1de58b9bd837d",
    "258": "3c1ab8e9563bfb7fd4367e21c8fa018e04703daa78b7bebbc7a52e6501fbc538",
    "353": "be9506667f2ad78c85d8ddb21c6e7869a4557d8eda12ba2561fcceeb6c16d6e7",
    "summary": "864ab295f183455d0e8204c842bcea15756a243e3136a662d618af0b33c99efd",
}
EVALS = ("basic", "gpqa", "aime25", "healthbench", "healthbench_hard", "healthbench_consensus")
MODELS = ("alpha", "hard_alpha", "consensus_alpha", "org/model", "org__model",
          "org/team/model", "org/team__model", "org__team/model", "org__team__model",
          "hard_org/model", "consensus_org__model", "control_v2-20b")
EFFORTS = ("low", "high")
IDS = {(name, f"{model}-{effort}"): i
       for i, (model, effort, name) in enumerate(product(MODELS, EFFORTS, EVALS))}


def reference(source):
    """Modify the pinned base in memory. No PR code is needed."""
    edits = [
        ("mergekey2resultpath = {}", "runs = []\n    counts = {}"),
        ('model_name = model_name.replace', 'file_model = model_name.replace'),
        ('{eval_name}_{model_name}_temp', '{eval_name}_{file_model}_temp'),
        ('file_stem += f"_{date_str}"', '''file_stem += f"_{date_str}"
            count = counts.get(file_stem, 0) + 1
            counts[file_stem] = count
            if count > 1:
                file_stem += f"_{count}"'''),
        ('mergekey2resultpath[f"{file_stem}"] = result_filename',
         'runs.append((eval_name, model_name, result_filename))'),
        ('for eval_model_name, result_filename in mergekey2resultpath.items():',
         'for eval_name, model_name, result_filename in runs:'),
        ('result = json.load(open(result_filename, "r+"))',
         'with open(result_filename) as handle:\n                result = json.load(handle)'),
        ('        eval_name = eval_model_name[: eval_model_name.find("_")]\n'
         '        model_name = eval_model_name[eval_model_name.find("_") + 1 :]\n', ''),
    ]
    for old, new in edits:
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    return source


def pinned(root, key):
    path = root / "gpt_oss/evals" / ("summary.py" if key == "summary" else "__main__.py")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == PINS[key], path
    return raw.decode()


def evaluate(name):
    def factory(subset_name=None, **kwargs):
        label = name + ("_" + subset_name if subset_name else "")

        def run(sampler):
            i = IDS[label, f"{sampler.model}-{sampler.reasoning_effort}"]
            metrics = {"id": i}
            if i % 2 == 0:
                metrics["f1_score"] = i / 512
            return SimpleNamespace(score=(i + 256) / 512, metrics=metrics, metadata=i,
                                   htmls=[f"<b>{i}</b>"], convos=[])
        return run
    return factory


def load(root, key):
    pkg = ModuleType("offline")
    pkg.__path__ = []
    pkg.report = SimpleNamespace(make_report=lambda r: r.htmls[0])
    modules = {"offline": pkg,
               "offline.chat_completions_sampler": SimpleNamespace(
                   ChatCompletionsSampler=SimpleNamespace, OPENAI_SYSTEM_MESSAGE_API=""),
               "offline.responses_sampler": SimpleNamespace(ResponsesSampler=SimpleNamespace)}
    for name, cls in zip(EVALS, ("BasicEval", "GPQAEval", "AIME25Eval", "HealthBenchEval")):
        modules[f"offline.{name.removesuffix('25')}_eval"] = SimpleNamespace(**{cls: evaluate(name)})
    with patch.dict(sys.modules, modules):
        summary = None
        if key == "258":
            summary = sys.modules["offline.summary"] = ModuleType("offline.summary")
            exec(pinned(root, "summary"), vars(summary))
        cli = ModuleType("offline.cli")
        cli.__package__ = "offline"
        source = reference(pinned(root, "base")) if key == "reference" else pinned(root, key)
        exec(source, vars(cli))
        cli.datetime = SimpleNamespace(now=lambda: datetime(2026, 1, 1))
    return cli, summary


def batch(cli, summary, reverse_models, reverse_evals, debug):
    models = MODELS[::-1] if reverse_models else MODELS
    names = EVALS[::-1] if reverse_evals else EVALS
    args = ["evals", "--model", ",".join(models), "--eval", ",".join(names),
            "--reasoning-effort", ",".join(EFFORTS)] + (["--debug"] if debug else [])
    expected = [(name, f"{model}-{effort}") for model, effort, name in product(models, EFFORTS, names)]
    writes = []

    def redirect(path, mode="r"):
        assert path.startswith("/tmp/") and Path(path).name == path[5:]
        if mode == "w":
            writes.append(path[5:])
        return (folder / path[5:]).open(mode, encoding="utf8")

    cli.open = redirect
    if summary:
        summary.open = redirect
    with TemporaryDirectory() as tmp, patch.object(sys, "argv", args), redirect_stdout(StringIO()):
        folder = Path(tmp)
        rows = cli.main()
        assert len(writes) == 3 * len(expected)
        sets, remapped, damaged = set(), 0, []
        for pos, pair in enumerate(expected):
            html, metrics, full = writes[3*pos:3*pos+3]
            stem = html.removesuffix(".html")
            assert [html, metrics, full] == [stem + ext for ext in (".html", ".json", "_allresults.json")]
            assert stem.endswith("_DEBUG") == debug
            original = f"{pair[0]}_{pair[1].replace('/', '__')}_temp1.0_20260101_000000"
            if stem.removesuffix("_DEBUG") != original:
                remapped += 1
            sets.add(stem)
            short = json.loads((folder / metrics).read_bytes())
            doc = json.loads((folder / full).read_bytes())
            i = doc["metadata"]
            assert short == dict(doc["metrics"], score=doc["score"])
            assert short["id"] == i and short["score"] == (i + 256) / 512
            assert (folder / html).read_text() == f"<b>{i}</b>"
            if i != IDS[pair]:
                damaged.append(IDS[pair])
        assert len(list(folder.iterdir())) == 3 * len(sets)
    pairs = [(row["eval_name"], row["model_name"]) for row in rows]
    scores = [(i if i % 2 == 0 else i + 256) / 512 for i in range(len(IDS))]
    truth = Counter((a, b, scores[i]) for (a, b), i in IDS.items())
    actual = Counter((*pair, row["metric"]) for pair, row in zip(pairs, rows))
    counts = dict(requests=len(expected), sets=len(sets), intact=len(expected)-len(damaged),
                  rows=len(rows), identities=sum((Counter(pairs) & Counter(expected)).values()),
                  distinct_expected_scores=len(set(scores) & {row["metric"] for row in rows}),
                  exact=sum((truth & actual).values()), renamed=remapped)
    return counts, damaged, pairs == expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--pr258", type=Path)
    parser.add_argument("--pr353", type=Path)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    results = {}
    for key, root in (("base", args.base), ("258", args.pr258), ("353", args.pr353),
                      ("reference", args.base)):
        if not root:
            continue
        loaded = load(root, key)
        batches = {}
        for flags in product((False, True), repeat=3):
            counts, lost, ordered = batch(*loaded, *flags)
            if key == "reference":
                assert ordered and not lost and counts["exact"] == len(IDS)
                assert counts["sets"] == len(IDS)
                assert counts["renamed"] == len(IDS) - results["base"]["counts_per_batch"]["sets"]
            batches["".join(str(int(x)) for x in flags)] = dict(overwritten_ids=lost, exact=counts.pop("exact"))
            if len(batches) == 1:
                first = counts
            assert first == counts, (key, flags, first, counts)
        results[key] = dict(counts_per_batch=first, batches=batches)
    if args.check:
        assert results == json.loads(args.check.read_bytes())
    print(json.dumps(results, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    main()
