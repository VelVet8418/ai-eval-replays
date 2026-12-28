"""Recompute one-dimensional values independently of the graph builder, without imports from ONNX."""

import base64
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINS = {
    "linux.json": "757b928b0b9afbf017bef1c987b1156821f8f4de17ca847ffe7fd420644cfb58",
    "models.json": "490120cf7030469df167a40afba58d7d9dd61c08d6defddbceadd2bcbdb39fda",
    "windows.json": "481ccad9576f5eb36c0f0eb83652ab37be8ec8295f954252e6fa10ef552b2164",
}


def check(ok, key):
    if not ok:
        raise ValueError(key)


def load(name):
    raw = (ROOT / name).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PINS[name], name)
    return json.loads(raw)


def expected(key):
    # Gather by output index, independently of the builder's forward scatter.
    s, d, p, pattern, o = key
    n = 4 * s + 2 * d + 1 - 2 * p + o
    out = []
    for y in range(n):
        value = 0 if pattern == "ones" else 7
        for j in range(3):
            i, rest = divmod(y + p - j * d, s)
            if not rest and 0 <= i < 5:
                value += 1 if pattern == "ones" else (i + 1) * (j + 1)
        out.append(value)
    return out


def validate(key, model, run):
    s, d, _, _, extra = key
    check(model["key"] == run["key"] == list(key), key)
    check(extra < max(s, d) and extra >= 0, key)
    value = expected(key)
    check(
        model["expect"] == value and all(type(v) is int for v in model["expect"]), key
    )
    digest = hashlib.sha256(base64.b64decode(model["model"], validate=True)).hexdigest()
    check(model["sha256"] == digest, "serialized graph")
    if extra < s:
        check(run["verdict"] == "match" and run["observed"] == value, key)
        check(all(type(v) is int for v in run["observed"]), key)
    else:
        check(run["verdict"] == "shape_error" and run["observed"] is None, key)


def keys():
    for s, d, p, pattern in itertools.product(
        [1, 2, 3], [1, 2, 3, 4], [0, 1, 2], ["ones", "distinct"]
    ):
        for extra in range(max(s, d)):
            yield s, d, p, pattern, extra


def check_all():
    fixtures = load("models.json")
    win, linux = load("windows.json"), load("linux.json")
    check(
        (fixtures["onnx"], fixtures["torch"]) == ("1.24.0", "2.6.0+cpu"),
        "reference toolchain",
    )
    check((win["os"], linux["os"]) == ("Windows", "Linux"), "operating systems")
    check((win["numpy"], linux["numpy"]) == ("2.5.5", "1.26.4"), "NumPy")
    check(win["rows"] == linux["rows"], "platforms")
    for record in (win, linux):
        check(
            (record["python"], record["ort"]) == ("3.12.4", "1.32.0"), "CPU toolchain"
        )
        check(record["fixture"] == PINS["models.json"], "common graph inputs")
    counts = Counter()
    changed = Counter()
    for k, model, a, b in zip(
        keys(), fixtures["rows"], win["rows"], linux["rows"], strict=True
    ):
        validate(k, model, a)
        validate(k, model, b)
        counts[a["verdict"]] += 1
        s, _, pad, profile, o = k
        if o >= s:
            baseline = expected((*k[:-1], 0))
            y = model["expect"]
            check(y[: len(baseline)] == baseline, "old positions")
            if any(t != (0 if profile == "ones" else 7) for t in y[len(baseline) :]):
                changed[pad] += 1
    check(counts == {"match": 144, "shape_error": 60}, "runtime results")
    check(changed == {1: 20, 2: 20}, "new values beyond bias")
    check(expected((1, 2, 1, "ones", 1)) == [1, 2, 2, 3, 2, 2, 1, 1], "minimal case")
    check(
        expected((1, 2, 0, "ones", 1)) == [1, 1, 2, 2, 3, 2, 2, 1, 1, 0],
        "reported case",
    )
    return fixtures, win, linux


if __name__ == "__main__":
    check_all()
    print(
        "204 fixed graphs, two CPU runs. 144 exact matches and 60 shape rejections per host."
    )
    print(
        "40 of 60 reference outputs extend beyond bias. For padding 1, the example ends in 1."
    )
