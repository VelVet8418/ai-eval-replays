"""Check a complete 3FS rectangle replay CSV. Use Python 3.10+ beside rectangles.py."""
from collections import Counter
import csv
from itertools import combinations
import json
from math import isfinite
from pathlib import Path
import runpy
import sys

MATH = runpy.run_path(str(Path(__file__).with_name("rectangles.py")))
FIELDS = ("round order solver case v k r auto_r relax variant windows outcomes backend "
          "terminal matrices groups window_s backend_s run_s").split()
CASES = (
    ("small", 4, 3, 3, 1, 1),
    ("explicit", 8, 4, 2, 0, 1),
    ("default", 8, 4, 3, 1, 1),
    ("single", 8, 4, 3, 1, 0),
    ("wide", 10, 5, 2, 0, 1),
    ("equal", 10, 5, 3, 1, 1),
    ("twelve", 12, 6, 3, 1, 0),
    ("fourteen", 14, 6, 3, 1, 0),
)
SUCCESS = ("optimal", "feasible")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def schedule():
    for rep in (1, 2):
        for i, case in enumerate(CASES):
            sides = ("base", "candidate") if (rep+i) % 2 else ("candidate", "base")
            for solver in ("cbc", "appsi_highs"):
                for order, side in enumerate(sides, 1):
                    yield (rep, order, solver, *case, side)


def matrix(text, v, k, r, lower, upper):
    groups = text.split()
    check(len(groups)*k == v*r and text == " ".join(sorted(groups)), "group count or ordering")
    degree, shared = Counter(), Counter()
    for word in groups:
        disks = list(map(int, word.split("-")))
        check(len(disks) == k and disks == sorted(set(disks)), "group width or repeated disk")
        check(1 <= disks[0] and disks[-1] <= v and word == "-".join(map(str, disks)), "disk labels")
        degree.update(disks)
        shared.update(combinations(disks, 2))
    labels = range(1, v+1)
    check(all(degree[d] == r for d in labels), "disk degrees")
    check(all(lower <= shared[p] <= upper for p in combinations(labels, 2)), "peer bounds")


def validate(row, expected, counts):
    _, _, _, _, v, k, r, auto, relax, side = expected
    check([row[f] for f in FIELDS[:10]] == list(map(str, expected)), "schedule")
    check(not auto or MATH["automatic"](v, k) == r, "automatic degree")
    target = r*(k-1)
    q = (target+v-2)//(v-1)
    limit = 2*q if relax else 1
    windows = row["windows"].split()
    outcomes = row["outcomes"].split()
    flags = row["backend"].split()
    times = list(map(float, row["window_s"].split()))
    backend = list(map(float, row["backend_s"].split()))
    total = float(row["run_s"])
    n = len(windows)
    check(1 <= n <= limit and n == len(outcomes) == len(flags) == len(times), "trace length")
    check(set(flags) <= {"0", "1"} and len(backend) == flags.count("1"), "call flags or timers")
    check(all(isfinite(x) and x >= 0 for x in [*times, *backend, total]), "invalid duration")
    # Allow one coarse Windows clock tick plus rounding per window.
    check(sum(times) <= total + 0.02*n, "window times exceed run time")
    calls = iter(backend)
    counts["runs"] += 1
    for i, (window, outcome, flag, seconds) in enumerate(zip(windows, outcomes, flags, times, strict=True)):
        lb, ub = 1+i//2, (i+1)//2
        check(window == f"{lb}:{ub}", "relaxation schedule")
        lower, upper = max(0, q-lb), min(r, q+ub)
        check((v-1)*lower <= target <= (v-1)*upper, "old floor or cap rejects")
        proof = MATH["window"](v, k, r, lb, ub)
        check((lower, upper) == (proof["L"], proof["U"]), "bound mismatch")
        check(proof["result"] in ("open", "rectangle"), "unexpected certificate")
        reject = proof["result"] == "rectangle"
        skipped = side == "candidate" and reject
        check(flag == ("0" if skipped else "1"), "unexpected backend dispatch")
        if not skipped:
            check(next(calls) <= seconds + 0.02, "backend timer exceeds its window")
        if reject:
            check(outcome in (("infeasible",) if skipped else ("infeasible", "timeout")),
                  "inconsistent result on certified window")
        else:
            # Each open window in this schedule is a known feasible control or a relaxation.
            check(outcome in (*SUCCESS, "timeout"), "unexpected result on open window")
        check(outcome not in SUCCESS or i == n-1, "continued after success")
        counts["windows"] += 1
        counts["calls"] += int(flag)
        counts["certified"] += int(reject)
        counts["skipped"] += int(skipped)
        counts["open_timeouts"] += int(not reject and outcome == "timeout")
        counts[outcome] += 1
    if outcomes[-1] in SUCCESS:
        check(row["terminal"] == "ok" and row["matrices"] == "1", "success metadata")
        matrix(row["groups"], v, k, r, lower, upper)
        counts["matrices"] += 1
    else:
        check(n == limit, "stopped before the retry limit")
        terminal = {"infeasible":"InfeasibleModel", "timeout":"SolverTimeout"}[outcomes[-1]]
        check(row["terminal"] == terminal and row["matrices"] == "0" and row["groups"] == "",
              "failure metadata or unexpected groups")


def verify(path):
    stats = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        check(next(reader, None) == FIELDS, "header")
        for line, expected in enumerate(schedule(), 2):
            values = next(reader, None)
            check(values is not None and len(values) == len(FIELDS), f"row {line}: missing row or field count")
            counts = stats.setdefault(expected[2], {}).setdefault(expected[-1], Counter())
            try:
                validate(dict(zip(FIELDS, values, strict=True)), expected, counts)
            except ValueError as exc:
                raise ValueError(f"row {line}: {exc}") from exc
        check(next(reader, None) is None, "unexpected trailing row")
    return stats


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("Usage: python -I -B -S verify.py FILE.csv (assertions required)")
    print(json.dumps(verify(Path(sys.argv[1])), sort_keys=True))
