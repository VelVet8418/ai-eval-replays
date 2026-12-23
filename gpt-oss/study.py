"""Verify captured report rows offline or rebuild them from pinned external files."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType

REV = "277020131d524f06bed5f66b694a92ed7f6e5224"
PINS = (
    "50522c2b2eeabfee743c561020487cc0428ff2407547165e7061668acb7cbd64",
    "8c7161765cd2a6bd426db2ce493c337da3eafe50d2efacc02a318b16afacfadb",
    "682595a7b1d40311c14193a76d6cc341b51fad5b40b189015e5bc953df14d33d",
    "b65b8d221a3a86dd0a64259cb74c57f3f3dc2aed72f46922735dc9d54937372e",
)
RECORD = Path(__file__).with_name("rows.jsonl")


def fixtures():
    # Expected visible text is literal, not computed with the template filters.
    scores = [(None, None), (0.0, "0.0"), (-0.25, "-0.25"),
              (0.1236, "0.124"), (0.0004, "0.0"), (1.0, "1.0")]
    metrics = [None, {}, {"n": 0}, {"length": 3, "weight": 0.625}]
    for i, (score, visible) in enumerate(scores):
        for j, other in enumerate(metrics):
            yield f"direct-{i}-{j}", dict(score=score, metrics=other), visible, other

    # Each sample has a score and an optional numeric length.
    # The last two entries are hand-calculated aggregate fields.
    for name, samples, default, overrides, score, other in [
        ("empty", [], ["mean"], {}, None, {}),
        ("omitted", [[None, 2], [None, 4]], ["mean"], {}, None, {"length": 3.0}),
        ("sparse", [[0.0, None], [None, None], [0.5, None]], ["mean"], {}, "0.25", {}),
        ("cancel", [[-0.5, 2], [0.5, 4]], [], {"score": ["mean"]}, "0.0", {}),
        ("counts", [[0.5, 2], [None, 4]], ["n_samples"], {}, None,
         {"length:n_samples": 2, "score:n_samples": 1}),
        ("bounds", [[0.0, 1], [1.0, 3]], ["min", "max"], {}, None,
         {"length:min": 1, "length:max": 3, "score:min": 0.0, "score:max": 1.0}),
        ("hidden", [[1.0, 4], [0.0, 2]], [], {}, None, {}),
        ("defaults", [[0.0, 2], [1.0, 4]], ["mean", "std"], {}, "0.5",
         {"length": 3.0, "length:std": 1.0, "score:std": 0.5}),
        ("mixed", [[0.5, 2], [1.0, 4]], ["mean"], {"score": ["n_samples"]}, None,
         {"length": 3.0, "score:n_samples": 2}),
    ]:
        yield name, dict(samples=samples, default=default, overrides=overrides), score, other
    yield "duplicate-label", dict(score=0.5, metrics={"Score": 0.75}), "0.5", {"Score": 0.75}


class Summary(HTMLParser):
    """Collect the visible table structure before Examples, with Score emphasis."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.tables = 0
        self.cell = None
        self.row = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables += 1
        if tag == "tr":
            self.row = []
            self.bold = False
        if tag == "td":
            self.cell = ""
        if tag == "b" and self.cell is not None:
            self.bold = True

    def handle_data(self, text):
        if self.cell is not None:
            self.cell += text

    def handle_endtag(self, tag):
        if tag == "td":
            self.row.append(self.cell.strip())
            self.cell = None
        if tag == "tr" and self.row:
            assert len(self.row) == 2
            self.rows.append(["top" if self.bold else "metric", *self.row])


def extract(mod, params):
    if "samples" in params:
        items = [mod.SingleEvalResult(score=s, metrics={} if n is None else {"length": n},
                                      html=f"<p>example {i}</p>")
                 for i, (s, n) in enumerate(params["samples"])]
        result = mod.aggregate_results(items, default_stats=tuple(params["default"]),
                                       name2stats={k: tuple(v) for k, v in params["overrides"].items()})
    else:
        result = mod.EvalResult(**params, htmls=["<p>example 0</p>"], convos=[], metadata={})
    page = mod.make_report(result)
    summary, delimiter, examples = page.partition("<h1>Examples</h1>")
    assert delimiter and examples.count("<hr>") == len(result.htmls)
    assert all(item in examples for item in result.htmls)
    parser = Summary()
    parser.feed(summary)
    parser.close()
    assert summary.count("<h1>Metrics</h1>") == parser.tables == int(bool(parser.rows))
    return parser.rows, examples, result


def module(name, source):
    obj = ModuleType("offline." + name)
    sys.modules[obj.__name__] = obj
    obj.__package__ = "offline"
    exec(compile(source, name + ".py", "exec"), obj.__dict__)
    return obj


def render(paths):
    raw, types, diff = [Path(p).read_bytes().replace(b"\r\n", b"\n") for p in paths]
    assert tuple(hashlib.sha256(b).hexdigest() for b in (raw, types, diff)) == PINS[:3]
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        target = "gpt_oss/evals/report.py"
        file = Path(tmp) / target
        file.parent.mkdir(parents=True)
        file.write_bytes(raw)
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index",
                        "--include=" + target, "-"], input=diff, check=True, cwd=tmp,
                       env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path.cwd())))
        candidate = file.read_bytes()
    assert hashlib.sha256(candidate).hexdigest() == PINS[3]
    module("types", types)
    mods = [module("baseline", raw), module("candidate", candidate)]
    for name, params, _, _ in fixtures():
        a, b = [extract(mod, params) for mod in mods]
        assert a[1:] == b[1:], name
        yield dict(case=name, input=params, baseline=a[0], candidate=b[0])


def verify(records):
    totals = Counter()
    for item, (name, params, score, metrics) in zip(records, fixtures(), strict=True):
        assert (item["case"], item["input"]) == (name, params)
        metric_rows = [["metric", k, str(v)] for k, v in (metrics or {}).items()]
        expected = ([] if score is None else [["top", "Score", score]]) + metric_rows
        assert item["candidate"] == expected, name
        baseline = item["baseline"]
        if baseline == expected:
            totals["unchanged"] += 1
        elif not baseline and score is not None and not metric_rows:
            totals["missing_score"] += 1
        elif score is None and baseline == [["top", "Score", "0.0"]] + metric_rows:
            totals["false_zero"] += 1
        else:
            raise AssertionError(name)
    by_name = {r["case"]: r["candidate"] for r in records}
    assert by_name["direct-1-2"] == by_name["direct-4-2"]
    assert [row[1] for row in by_name["duplicate-label"]] == ["Score", "Score"]
    return dict(cases=len(records), **totals)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (1, 4):
        raise SystemExit("Run without -O: python study.py [report.py types.py oss.patch]")
    expected = [json.loads(line) for line in RECORD.read_text(encoding="utf8").splitlines()]
    result = verify(expected)
    if len(sys.argv) == 4:
        for _ in range(2):
            rows = list(render(sys.argv[1:]))
            assert verify(rows) == result and rows == expected
        result["render_passes"] = 2
    print(json.dumps(result, sort_keys=True))
