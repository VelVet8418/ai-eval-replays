"""Reconstruct the span and indentation grids from small combinatorial rules."""

from collections import Counter
import hashlib
from itertools import product
import json
from math import perm
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "9bab46ec37fe76f4c94bd2e272cdcc85051c4901837000f6bc9e0004959a68dc"
SOURCE = "3a60534ea4efaf8fe16284ed1d53645e819cc8155b2d749bd3513c1aacfd4676"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def same(left, right, context):
    check(
        json.dumps(left, sort_keys=True, allow_nan=False)
        == json.dumps(right, sort_keys=True, allow_nan=False),
        context,
    )


def load():
    raw = (HERE / "observed.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "observations")
    check(hashlib.sha256((HERE / "inputs.json").read_bytes()).hexdigest() == SOURCE, "input files")
    same(json.loads((HERE / "hosts.json").read_bytes()), {"Windows": PIN, "Linux": PIN}, "receipt")
    return json.loads(raw)


def task_expected(route):
    grid = {}
    for n in range(1, 5):
        # A single n-token bag can match only one of the n one-word gold bags.
        if route:
            joined = [float(n == 1), round(2 / (n * (n + 1)), 2)]
            split = [1.0, 1.0]
            wrong = [0.0, 0.0]
        else:
            joined = [1.0, None]
            split = [float(n == 1), None]
            wrong = [0.0, None]
        grid[str(n)] = [[joined, split, wrong]] * perm(4, n)
    registered = (
        {"em": [1.0, 0.0, 1.0], "f1": [1.0, 0.0, 1.0]} if route else {"em": [0.25, 0.0, 1.0]}
    )
    return {"permutations": grid, "registered": registered}


def counts():
    answers = [r for n in range(1, 5) for r in product((0, 1), repeat=n)]
    em, changed, f1, strict = [], [], [], []
    for a, b in product(answers, repeat=2):
        matches = sum(min(a.count(t), b.count(t)) for t in (0, 1))
        em.append(int(set(a) == set(b)))
        changed.append(int(set(a) == set(b) and len(a) == len(b)))
        strict.append(int(matches == len(a) == len(b)))
        f1.append(round(matches / max(len(a), len(b)), 2))
    check([len(em), sum(em), sum(changed), sum(strict)] == [900, 516, 244, 98], "span counts")
    check(
        sum(x != y for x, y in zip(em, changed)) == 272
        and sum(x != y for x, y in zip(changed, strict)) == 146,
        "differences",
    )
    return {
        "route": {"em": "".join(map(str, em)), "f1": f1},
        "both": {"em": "".join(map(str, changed)), "f1": f1},
    }


def verify(data):
    check(set(data) == {"numpy", "scipy", "tasks", "spans", "indent"}, "keys")
    check(data["numpy"] == "1.26.4" and data["scipy"] == "1.14.1", "packages")
    same(
        data["tasks"],
        {k: task_expected(k in {"route", "both"}) for k in ("base", "route", "length", "both")},
        "prompt and score",
    )
    same(data["spans"], counts(), "pairwise scores")
    check(set(data["indent"]) == {"base", "length"}, "indent arms")
    before = data["indent"]["base"]
    after = data["indent"]["length"]
    ideal = "".join(str(int(a < b < c)) * 81 for a, b, c in product(range(4), repeat=3))
    check(after == ideal and len(before) == len(after) == 5184, "indent rules")
    check(
        hashlib.sha256(before.encode("ascii")).hexdigest()
        == "fc7829d573b0140b1d10715bd515c72fcdf58a441ca678f467805aae17f15e17",
        "original decisions",
    )
    check(
        Counter(zip(before, after)) == {("0", "0"): 4860, ("0", "1"): 259, ("1", "1"): 65},
        "indent transitions",
    )


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(HERE))
    import validation_check

    sys.path.insert(0, str(HERE / "titles"))
    import audit_titles

    audit_titles.report()
    validation_check.report()
    verify(load())
    print(
        "LightEval    60 multi-span choices returned verbatim lose exact match under the proposed metric switch."
    )
    print(
        "             900 span pairs. 272 length corrections. 259 more valid indentation patterns accepted."
    )
