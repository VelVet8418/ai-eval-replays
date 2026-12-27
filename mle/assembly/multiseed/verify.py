"""Check multi-seed aggregate records with Python's standard library, without fetching reports."""
from collections import Counter
from hashlib import sha256
from itertools import combinations, permutations
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, pstdev, stdev

HERE = Path(__file__).resolve().parent
PIN = "7c857d1afda79eaba923cbca1d5584364e5b961fcf6f7160ec9b1fa04c8f20fe"
TAGS = "ABCDE"
ALL = [1529, 1291, 461, 144, 67, 52, 263]
FIRST = [1401, 1186, 423, 131, 64, 49, 244]
LAST = [1404, 1186, 424, 136, 58, 46, 240]


def check(ok, label):
    if not ok:
        raise ValueError(label)


def read():
    data = (HERE / "hosts.json").read_bytes()
    check(sha256(data).hexdigest() == PIN, "host capture")
    meta = json.loads(data)
    for name, key in [("inputs.json", "inputs"), ("probe.py", "probe")]:
        check(sha256((HERE / name).read_bytes()).hexdigest() == meta[key], name)
    raw = (HERE / "observations.json").read_bytes()
    check(meta["observations"] == dict.fromkeys(("Windows", "Linux"), sha256(raw).hexdigest()), "two hosts")
    return json.loads(raw)


def counts(record):
    rows = record["coverage"]
    check(len(rows) == 6 and all(len(x) == 6 and all(type(v) is int and v >= 0 for v in x) and x[5] > 0
                                 for x in rows), "coverage rows")
    check(len({tuple(x[:5]) for x in rows}) == 6, "distinct patterns")
    cases = [v[:5] for v in rows for _ in range(v[-1])]
    check(Counter(map(sum, cases)) == {19: 1, 20: 19, 21: 55} and len(cases) == 75, "coverage histogram")
    check(all((sum(c[:4]) == 0 and c[4] == 20) or (min(c[:4]) > 0 and c[4] == 0)
              for c in cases), "disjoint fifth group")
    source = json.loads((HERE / "inputs.json").read_bytes())
    expected = [[v["count"], v["unique"]] for v in source["reports"]]
    by_file = [[sum(col), sum(v > 0 for v in col)] for col in zip(*cases)]
    check(record["files"] == by_file == expected, "file totals")
    check(sum(sum(c) for c in cases) == 1554, "total")
    check(sum(sum(v > 0 for v in c) for c in cases) == 288, "occupied file cells")
    subsets = {}
    for size in range(1, 6):
        for ids in combinations(range(5), size):
            lengths = [sum(c[i] for i in ids) for c in cases]
            subsets["".join(TAGS[i] for i in ids)] = [min(lengths), max(lengths)]
    check(record["subset"] == subsets and len(subsets) == 31, "subset capacities")
    return cases


def totals(matrix):
    return list(map(sum, zip(*matrix)))


def orders(record, cases):
    expected = {"".join(seq) for seq in permutations("ABCD")}
    check(record["orders"].keys() == expected, "all orders")
    bounds = [sum(sum(c) > i for c in cases) for i in range(21)]
    check(bounds == [75] * 19 + [74, 55] and 75 * 21 - sum(bounds) == 21, "padding")
    first = []
    for tag, matrix in [*record["orders"].items(), ("tail", record["last19"])]:
        trailing = tag == "tail"
        check(len(matrix) == (19 if trailing else 21), "length")
        for limit, row in zip(bounds, matrix):
            check(len(row) == 7 and all(type(n) is int for n in row), "row shape")
            check(limit >= row[0] >= row[1] >= row[2] >= row[6] == sum(row[3:6])
                  and min(row) >= 0, "outcome counts")
        check(totals(matrix) == (LAST if trailing else ALL), "preserved counts")
        if not trailing:
            first.append(totals(matrix[:19]))
    check(totals(record["orders"]["ABCD"][:19]) == FIRST, "reference order")
    check([min(col) for col in zip(*first)] == [1401, 1183, 418, 131, 59, 44, 238], "low")
    check([max(col) for col in zip(*first)] == [1404, 1187, 426, 132, 64, 50, 244], "high")
    check(sum(a != b for a, b in zip(FIRST, LAST)) == 6, "window choice")
    return record["orders"]["ABCD"]


def comparisons(record, original):
    stats = record["main"]
    check(set(stats) == {"0/3", "0/19", "0/-1", "1/19", "1/20", "1/21", "1/-1"}, "entry points")
    check(stats["0/19"] == stats["0/-1"] == stats["1/19"] and stats["1/21"] == stats["1/-1"],
          "explicit versus available")
    for key, metrics in stats.items():
        cap = int(key.split("/")[1])
        if cap == -1:
            cap = 19 if key[0] == "0" else 21
        check(len(metrics) == 7, "seven percentage metrics")
        for col, result in zip(zip(*original[:cap]), metrics, strict=True):
            avg, sem, competition = result
            check(isclose(avg, mean(col) * 100 / 75, rel_tol=0, abs_tol=1e-9), "mean")
            check(isclose(sem, stdev(col) * 100 / (75 * sqrt(cap)), rel_tol=0, abs_tol=1e-9), "seed SEM")
            check(0 < competition <= 50 / sqrt(75) + 0.5, "competition SE")
    # Each bin is a count of competitions with j successes, including zero.
    diffs = []
    for cap, field, key in [(19, "first19_hist", "0/-1"), (21, "all_hist", "1/-1")]:
        for hist, total, row in zip(record[field], totals(original[:cap]), stats[key], strict=True):
            check(len(hist) == cap + 1 and sum(hist) == 75 and all(type(n) is int and n >= 0 for n in hist),
                  "histogram size")
            values = [j for j, n in enumerate(hist) for _ in range(n)]
            check(sum(values) == total, "histogram total")
            exact = 100 * pstdev(values) / cap / sqrt(75)
            diffs.append(abs(exact - row[2]))
    check(0.0292 < max(diffs) < 0.0293, "recorded draw error")
    return max(diffs)


def verify(record):
    return comparisons(record, orders(record, counts(record)))


if __name__ == "__main__":
    err = verify(read())
    print("MLE-Bench | 1554 rows across five groups, 19 complete positions, 21 with padding.")
    print("120 orders, 31 subsets, 244 vs 240 medal outcomes under two windows.")
    print(f"Largest difference from the conditional SE across 14 comparisons: {err:.6f} points.")
