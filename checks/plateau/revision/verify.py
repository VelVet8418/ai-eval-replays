"""Rebuild both references and check the two CPU runs without JAX or network access."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from packages import verify_packages
from records import HERE, REVISION, SOURCES, canonical, inputs, read, require, sha

PRECISION = {"bfloat16": (8, -126), "float16": (11, -14),
             "float32": (24, -126), "float64": (53, -1022)}
METHODS = ("base", "head", "updated")
CASTS = (0.30078125, 0.300048828125, 0.30000001192092896, 0.3)
STREAMS = [(1, 0), (1, 1), (1, -1), (-1, -1), (-1, -0.5), (-1, -3), (3, 0.3), (1, 0.5)]
TOLS = ("0.1", "0.5", "0.9", "0.999", "0.9999", "0.99999999", "1.0")
MODES = ("direct", "jit")


def quantum(dtype, x):
    # Distance to the next larger magnitude, with a fixed subnormal step.
    bits, minimum = PRECISION[dtype]
    if not x:
        return F(2) ** (minimum + 1 - bits)
    exponent = x.numerator.bit_length() - x.denominator.bit_length()
    if x < F(2) ** exponent:
        exponent -= 1
    return F(2) ** (max(exponent, minimum) + 1 - bits)


def neighbours(dtype, t):
    # This oracle uses rational binade widths. The live generator searches bit patterns.
    step = quantum(dtype, abs(t))
    mid = round(t / step) * step
    width = quantum(dtype, abs(mid))
    inner = quantum(dtype, abs(mid) - width / 2) if mid else width
    return (mid - (inner if mid > 0 else width), mid, mid + (inner if mid < 0 else width))


def target(a, b, cutoff):
    return [float(b), 1., 1.] if F(b) < cutoff else [float(a), .5, .5]


def digest(row):
    return sha(canonical(row))


def compare(rows, reference, keys):
    def match(r, k):
        return r[k] == r[reference]
    transitions = Counter((match(r, "head"), match(r, "updated")) for r in rows)
    return dict(rows=len(rows), correct={k: sum(match(r, k) for r in rows) for k in keys},
                corrected=transitions[False, True], regressed=transitions[True, False],
                still_wrong=transitions[False, False], both_right=transitions[True, True])


def original(rows, old):
    expected = product(PRECISION, TOLS, MODES, STREAMS)
    coords = set()
    require(len(rows) == len(old) == 448, "fixed coverage")
    for r, saved, (dt, tol, mode, pair) in zip(rows, old, expected, strict=True):
        a, raw = pair
        b = dict(zip(PRECISION, CASTS))[dt] if raw == 0.3 else float(raw)
        cutoff = F(a) - abs(a) * F(float(tol))
        require((r["dtype"], r["rtol"], r["mode"], r["metrics"]) ==
                (dt, tol, mode, list(pair)), "fixed coordinates")
        require(r["actual_second"] == b and r["expected"] == target(a, b, cutoff), "fixed reference")
        row = {k: v for k, v in saved.items() if k not in ("control", "promoted")}
        require(canonical(r) == canonical(dict(row, updated=saved["control"])), "historical comparison")
        coords.add((dt, tol, mode, a, b))
    misses = [r for r in rows if r["updated"] != r["expected"]]
    require([(r["mode"], r["dtype"], r["rtol"], r["metrics"]) for r in misses] ==
            [(m, "float16", "0.99999999", [1, 0]) for m in MODES], "underflow example")
    require(all(r["base"] == ["inf", .25, .25] and r["head"] == r["updated"] == [1., .5, .5]
                and r["expected"] == [0., 1., 1.] for r in misses), "underflow outcomes")
    return compare(rows, "expected", METHODS), coords


def focused(native):
    require(set(native) == set(METHODS), "native implementations")
    expected_failures = {
        "base": ["test_negative_metric_values0", "test_negative_metric_values1",
                 "test_rtol_one_improves_on_initial_inf"],
        "head": ["test_float16_high_rtol_positive_metric"], "updated": []}
    for name in METHODS:
        tests = native[name]
        require(len(tests) == 14 and tests.keys() == native["base"].keys(), "native test list")
        require(all(s in ("pass", "fail") for s in tests.values()), "native status")
        require(sorted(k for k, v in tests.items() if v == "fail") == expected_failures[name],
                "native failures")
    return {name: list(native[name].values()).count("pass") for name in METHODS}


def witness(rows):
    examples = [r for r in rows if (r["dtype"], r["rtol"], r["a"], r["b"]) ==
                ("bfloat16", "0.1", -3, -3.3125)]
    cutoff = -3 - 3 * F(0.1)
    lower, rounded, _ = neighbours("bfloat16", cutoff)
    coeff = neighbours("bfloat16", F(1 + .1))[1]
    product = -3 * coeff
    require(coeff == F(1.1015625) and 2 * product == lower + rounded, "coefficient midpoint")
    require(neighbours("bfloat16", product)[1] == lower == F(-3.3125) < rounded == F(-3.296875),
            "ties to even")
    require([r["mode"] for r in examples] == list(MODES), "witness coverage")
    for r in examples:
        require(r["updated"] == [-3., .5, .5] and
                r["head"] == r["base"] == r["promoted"] == r["exact"] == r["once"] ==
                [-3.3125, 1., 1.], "witness observation")
    return dict(coefficient=float(coeff), product=float(product), rounded_once=float(rounded),
                rounded_twice=float(lower), metric=float(lower), modes=len(examples))

def sweep(rows, plan, old):
    keys = plan["variants"]
    coords = product(plan["dtypes"], plan["rtol"], plan["modes"], plan["first"], plan["offset"])
    require(len(rows) == 1344, "sweep coverage")
    combined = []
    pairs = {}
    seen = set()
    for r, (dt, tol, mode, a, offset) in zip(rows, coords, strict=True):
        t = F(a) - abs(F(a)) * F(float(tol))
        points = neighbours(dt, t)
        b = points[1 + offset]
        coord = (dt, tol, mode, a, b)
        require(coord not in seen and (r["dtype"], r["rtol"], r["mode"], r["a"], r["b"]) ==
                coord and r["offset"] == offset, "neighbour coordinates")
        seen.add(coord)
        relation = "lt" if b < t else "eq" if b == t else "gt"
        require(r["relation"] == relation and r["threshold"] == str(t), "neighbour threshold")
        exact, once = target(a, b, t), target(a, b, points[1])
        require(r["expected"] == exact, "neighbour reference")
        require(set(r["initial"]) == set(r["final"]) == set(keys), "method coverage")
        for k in keys:
            start, end = r["initial"][k], r["final"][k]
            require(start == [a, 1., 1.] or
                    (k == "base" and dt == "float16" and start == ["inf", .5, .5]),
                    "first update")
            require(end[0] in (a, b, "inf") and end[1] == end[2] and end[1] in (.25, .5, 1.),
                    "final update")
            require(k == "base" or end in ([a, .5, .5], [b, 1., 1.]), "decision and scale")
        pair = (dt, tol, a, b)
        states = canonical([r["initial"], r["final"]])
        if mode == "direct":
            pairs[pair] = states
        else:
            require(states == pairs.pop(pair), "JIT comparison")
        combined.append(dict(dtype=dt, rtol=tol, mode=mode, a=a, b=float(b), offset=offset,
                             relation=relation, exact=exact, once=once, **r["final"]))
    require(not pairs, "incomplete modes")
    groups = {
        "all": combined,
        "negative": [r for r in combined if r["a"] < 0],
        "positive": [r for r in combined if r["a"] > 0],
        "near_one": [r for r in combined if r["rtol"] in plan["near_one"]],
        "other_tolerances": [r for r in combined if r["rtol"] not in plan["near_one"]],
        **{key: [r for r in combined if r["dtype"] == key] for key in plan["dtypes"]},
    }
    out = {}
    for group, sample in groups.items():
        misses = [r for r in sample if r["updated"] != r["exact"]]
        shared = [r for r in misses if r["updated"] != r["once"]]
        out[group] = {
            "exact": compare(sample, "exact", keys), "once": compare(sample, "once", keys),
            "reference_disagreements": sum(r["exact"] != r["once"] for r in sample),
            "updated_misses_both": len(shared),
            "new_under_both": sum(r["head"] == r["exact"] == r["once"] for r in shared),
            "by_relation": {rel: [sum(r["relation"] == rel for r in sample),
                                  sum(r["relation"] == rel for r in misses)] for rel in ("lt", "eq", "gt")},
            "miss_offsets": {str(i): sum(r["offset"] == i for r in misses) for i in (-1, 0, 1)},
        }
    return dict(summary=out, overlap=len(seen & old), pairs=len(combined) // 2,
                initial_misses={k: sum(r["initial"][k] != [r["a"], 1., 1.] for r in rows) for k in keys},
                witness=witness(combined))


def evaluate(host, data):
    plan, previous = inputs()
    require(data["env"] == dict(os=host, python="3.12.4", jax="0.12.2", optax="0.2.9",
                                numpy="2.5.5", x64=True, backend="cpu"), "environment")
    require(data["revision"] == REVISION and data["sources"] == SOURCES, "source identity")
    fixed, coords = original(data["fixed"], previous)
    return dict(fixed=fixed, tests=focused(data["native"]),
                neighbours=sweep(data["neighbours"], plan, coords))


def combined(runs):
    require(set(runs) == {"Linux", "Windows"}, "both hosts required")
    report = {k: evaluate(k, v) for k, v in runs.items()}
    require(report["Linux"] == report["Windows"], "summary mismatch")
    shared = {k: canonical({a: b for a, b in v.items() if a != "env"}) for k, v in runs.items()}
    require(shared["Linux"] == shared["Windows"], "CPU trace mismatch")
    return dict(revision=REVISION, digests={k: digest(v) for k, v in runs.items()},
                **report["Linux"])


def verify():
    verify_packages()
    runs = {host: read(host) for host in ("Linux", "Windows")}
    outcome = combined(runs)
    reference = json.loads((HERE / "results.json").read_bytes())
    require(canonical(outcome) == canonical(reference), "saved summary")
    require(sha(canonical(outcome)) == "3e0a9c4202c5665f63b882ed44a2bb2d25f0887eeb003afbf805c94c2eb07090", "summary digest")
    return outcome


if __name__ == "__main__":
    v = verify()
    fixed, follow = v["fixed"], v["neighbours"]["summary"]["all"]["exact"]
    print(f'Optax on both CPUs: {fixed["correct"]["updated"]}/{fixed["rows"]} original, '
          f'{v["tests"]["updated"]}/14 focused, {follow["correct"]["updated"]}/{follow["rows"]} threshold probes.')
