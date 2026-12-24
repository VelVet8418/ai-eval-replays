"""Independently recount the synthetic grid and all report summaries offline."""
from collections import Counter, defaultdict
import csv
import hashlib
from itertools import combinations_with_replacement, permutations, product
import json
from math import factorial, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "5f6d38e3cbeec48ed5c3552dcc34dacf981a4e315ba755e9e5fd1bdb458dcd2f"
TRIPLES = tuple("".join(x) for x in product("-01", repeat=3))
NAMES = ("submission_exists", "valid_submission", "above_median", "gold_medal",
         "silver_medal", "bronze_medal", "any_medal")
REV = ["3f3a50b15ed3a7362562dd3153bae373dde8f4d5", "8d3d3a013f98d4d407fa8773fd29a737d2010786"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    return json.loads((HERE / name).read_bytes())


def choices(s, pack):
    # A success contributes at the number of prior observations or prior files.
    return tuple(sum(1 << (i - (s[:i].count("-") if pack else 0))
                     for i, v in enumerate(s) if v == "1") & ((1 << k) - 1)
                 for k in (1, 2, 3))


PACKED = {t: choices(t, True) for t in TRIPLES}
FILES = {t: choices(t, False) for t in TRIPLES}


def moment(bits, k):
    positions = tuple(sum((v >> i) & 1 for v in bits) for i in range(k))
    total = sum(positions)
    seed = k * sum(t * t for t in positions) - total * total
    competition = len(bits) * sum(v.bit_count()**2 for v in bits) - total * total
    return (total, seed, competition), positions


def compare(cols, k):
    a = [PACKED[c][k - 1] for c in cols]
    b = [FILES[c][k - 1] for c in cols]
    x, y = moment(a, k), moment(b, k)
    check(x[0][0] >= y[0][0], "Compaction lost successes")
    flags = tuple(u != v for u, v in zip(x[0], y[0]))
    return flags, a != b, (x[1], y[1])


def synthetic():
    # Four exchangeable tasks. Weight each sorted multiset by its orbit size.
    stats = [Counter() for _ in range(3)]
    weighted = distinct = 0
    for cols in combinations_with_replacement(TRIPLES, 4):
        weight = factorial(4) // prod(factorial(n) for n in Counter(cols).values())
        distinct += 1
        weighted += weight
        available = 3 - min(c.count("-") for c in cols)
        for k, s in enumerate(stats, 1):
            s["unavailable"] += weight * int(k > available)
            if k > available:
                continue
            (mean, sem, se), changed, _ = compare(cols, k)
            s.update(available=weight, mean=weight * mean, seed_sem=weight * sem,
                     competition_sd=weight * se, changed_positions=weight * changed,
                     same_mean_different_sem=weight * (sem and not mean))
    check(distinct == 27405 and weighted == 531441, "Incomplete grid")
    check(dict(revisions=REV, by_k=[dict(c) for c in stats],
               matrices=weighted) == read("grid.json"), "Native grid differs")
    return weighted


def reports():
    raw = (HERE / "patterns.csv").read_bytes().replace(b"\r\n", b"\n")
    check(hashlib.sha256(raw).hexdigest() == PIN, "Pattern counts changed")
    patterns = list(csv.DictReader(raw.decode("ascii").splitlines()))
    with (HERE.parent / "marginals.csv").open(encoding="utf-8-sig", newline="") as stream:
        marginal = {(r["group"], r["metric"]): r for r in csv.DictReader(stream)}
    expected = list(product([f"E{x:02d}" for x in range(1, 8)], NAMES))
    check([(r["group"], r["metric"]) for r in patterns] == expected, "Missing rows")
    stats = {scope: [Counter() for _ in range(3)] for scope in ("path_order", "all_orders")}
    observed = defaultdict(dict)
    moved = Counter()
    coverage = {}
    for row in patterns:
        key = group, metric = row["group"], row["metric"]
        counts = [int(row["p" + t]) for t in TRIPLES]
        check(min(counts) >= 0 and sum(counts) == 75, "Invalid coverage")
        seq = [t for t, n in zip(TRIPLES, counts) for _ in range(n)]
        missing = sum(t.count("-") for t in seq)
        hist = Counter(t.count("1") for t in seq)
        ref = marginal[key]
        check(missing == int(ref["missing"]) and
              [hist[x] for x in range(4)] == list(map(int, ref["bins"].split())), "Marginals")
        profile = Counter(t.replace("1", "0") for t in seq)
        check(coverage.setdefault(group, profile) == profile and profile["000"] > 0, "Coverage drift")
        for order in permutations(range(3)):
            order_id = "".join(str(i + 1) for i in order)
            cols = ["".join(t[i] for i in order) for t in seq]
            if metric == NAMES[0]:
                shifts = sum(c != "-" and "-" in t[:i] for t in cols for i, c in enumerate(t))
                if order_id == "123":
                    moved["path"] += shifts
                if order_id == {"E02": "321", "E07": "312"}.get(group, "123"):
                    moved["manifest"] += shifts
            for k in (1, 2, 3):
                (mean, sem, se), _, positions = compare(cols, k)
                for scope, buckets in stats.items():
                    if scope == "path_order" and order_id != "123":
                        continue
                    buckets[k - 1].update(comparisons=1, mean=int(mean), seed_sem=int(sem),
                                          competition_sd=int(se))
                if group == "E02":
                    observed[order_id, k][metric] = positions
    check(moved == {"path": 5, "manifest": 6}, "Order sensitivity")
    check([coverage[g]["---"] for g in ("E02", "E07")] == [22, 1], "Entirely absent")
    check(observed["321", 2]["any_medal"] == ((45, 47), (45, 46)), "Digest order")
    check(observed["123", 2]["any_medal"] == ((47, 46), (47, 46)), "Path order")
    for name in NAMES[:2]:
        check(observed["123", 3][name] == ((53, 48, 47), (52, 48, 48)), "E02 SEM")
    check(observed["231", 3]["any_medal"] == ((46, 46, 46), (46, 45, 47)), "Reassignment")
    native = read("native_result.json")
    # The Monte Carlo maximum is a recorded quantity, separate from our exact recount.
    check(native["max_abs_mc_vs_exact_pp"] == 0.10863091, "Recorded Monte Carlo maximum")
    for scope, buckets in stats.items():
        check([dict(x) for x in buckets] == native[scope], "Report changes differ")
    check(native["revisions"] == REV and native["main_calls"] == 7 * 6 * 3 * 2 * 2, "Provenance")
    check(native["legacy_values_equal"] == 252 * 8 * 4 and
          native["reference_values_equal"] == 252 * 7 * 5 and
          native["change_flags_equal"] == 126 * 7 * 3, "Native dimensions")
    return dict(histograms=len(patterns), moved=moved, path_order=stats["path_order"])


if __name__ == "__main__":
    print(json.dumps(dict(matrices=synthetic(), **reports()), sort_keys=True))
