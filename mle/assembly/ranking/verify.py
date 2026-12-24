"""Count changes in pairwise order, from occurrence prefixes to file prefixes."""
import argparse
from collections import Counter
import csv
import hashlib
from itertools import combinations, permutations, product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATTERN_PIN = "5f6d38e3cbeec48ed5c3552dcc34dacf981a4e315ba755e9e5fd1bdb458dcd2f"
TRIPLES = tuple(map("".join, product("-01", repeat=3)))
ORDERS = tuple(permutations(range(3)))
GROUPS = tuple(f"E{i:02d}" for i in range(1, 8))
METRICS = ("submission_exists", "valid_submission", "above_median",
           "gold_medal", "silver_medal", "bronze_medal", "any_medal")
CLASSES = ("strict_flip", "tie_split", "tie_created", "strict_stable", "tie_stable")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def scores(column, k):
    return column.replace("-", "")[:k].count("1"), column[:k].count("1")


def classify(left, right):
    x = left[0] - right[0]
    y = left[1] - right[1]
    if x * y < 0:
        return "strict_flip"
    if x == y == 0:
        return "tie_stable"
    if x == 0:
        return "tie_split"
    if y == 0:
        return "tie_created"
    return "strict_stable"


def distribution(k):
    # Multiply four single-task generating functions. The flag records
    # whether any column has k actual observations, including failures.
    single = Counter((*scores(t, k), 3 - t.count("-") >= k) for t in TRIPLES)
    state = Counter({(0, 0, False): 1})
    for _ in range(4):
        nxt = Counter()
        for (a, b, ok), n in state.items():
            for (x, y, has_k), m in single.items():
                nxt[a+x, b+y, ok or has_k] += n * m
        state = nxt
    check(sum(state.values()) == 3**12, "grid size")
    return {(x, y): n for (x, y, ok), n in sorted(state.items()) if ok}


def tally():
    return Counter(dict.fromkeys(CLASSES, 0))


def synthetic(k):
    joint = distribution(k)
    n = sum(joint.values())
    counts = tally()
    for x, a in joint.items():
        for y, b in joint.items():
            # A matrix cannot be paired with itself, even inside a tie.
            counts[classify(x, y)] += a * (b - int(x == y))
    check(sum(counts.values()) == n * (n - 1), "ordered pairs")
    check(all(v % 2 == 0 for v in counts.values()), "symmetric pairs")
    check(all(x >= y for x, y in joint), "success lost to compaction")
    return dict(eligible=n, ordered_pairs=n*(n-1), outcomes=counts,
                joint=[[x, y, m] for (x, y), m in joint.items()])


def read_patterns(path):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    check(hashlib.sha256(raw).hexdigest() == PATTERN_PIN, "unexpected patterns.csv")
    patterns = {}
    for row in csv.DictReader(raw.decode("ascii").splitlines()):
        cells = {t: int(row["p"+t]) for t in TRIPLES}
        check(sum(cells.values()) == 75 and min(cells.values()) >= 0, "coverage")
        check(any("-" not in t and n for t, n in cells.items()), "missing complete task")
        patterns[row["group"], row["metric"]] = {t: n for t, n in cells.items() if n}
    check(set(patterns) == set(product(GROUPS, METRICS)), "group and metric grid")
    return patterns


def report_scores(histogram, order, k):
    a = b = 0
    for column, n in histogram.items():
        x, y = scores("".join(column[i] for i in order), k)
        a += n*x
        b += n*y
    return a, b


def order_id(order):
    return "".join(str(i+1) for i in order)


def reports(patterns, k):
    cache = {(g, m, p): report_scores(hist, p, k)
             for (g, m), hist in patterns.items() for p in ORDERS}
    check(all(a >= b for a, b in cache.values()), "invalid report totals")
    scopes = {}
    for label, choices in (
        ("path", [(ORDERS[0], ORDERS[0])]),
        ("shared", [(p, p) for p in ORDERS]),
        ("independent", list(product(ORDERS, repeat=2))),
    ):
        counts = tally()
        by_metric = {}
        flips = []
        for metric in METRICS:
            freq = tally()
            for left, right in combinations(GROUPS, 2):
                for p, q in choices:
                    a, b = cache[left, metric, p], cache[right, metric, q]
                    outcome = classify(a, b)
                    freq[outcome] += 1
                    if outcome == "strict_flip":
                        flips.append([metric, left, right, order_id(p), order_id(q), *a, *b])
            by_metric[metric] = dict(freq)
            counts.update(freq)
        check(sum(counts.values()) == 21 * 7 * len(choices), "report comparisons")
        check(len(flips) == counts["strict_flip"], "missing flip")
        scopes[label] = dict(comparisons=sum(counts.values()), outcomes=counts,
                             by_metric=by_metric, flips=flips)
    return scopes


def study(path):
    patterns = read_patterns(path)
    results = {}
    for k, eligible, moved in [(1, 531440, 251600), (2, 529040, 296080), (3, 401120, 0)]:
        grid = synthetic(k)
        check(grid["eligible"] == eligible, "eligible matrices")
        check(sum(n for x, y, n in grid["joint"] if x != y) == moved, "changed means")
        real = reports(patterns, k)
        if k == 3:
            for row in [grid, *real.values()]:
                check(not any(row["outcomes"][key] for key in CLASSES[:3]), "full length changed")
        results[str(k)] = dict(synthetic=grid, reports=real)
    return dict(direction="occurrence_to_file", patterns_sha256=PATTERN_PIN, by_k=results)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--patterns", type=Path, default=HERE.parent / "patterns.csv")
    cli.add_argument("--emit", action="store_true", help="print recomputed JSON without reading result.json")
    args = cli.parse_args()
    result = study(args.patterns)
    if args.emit:
        print(json.dumps(result, indent=2))
        return
    check(result == json.loads((HERE / "result.json").read_bytes()), "saved ranking results differ")
    for k, row in result["by_k"].items():
        grid = row["synthetic"]
        sets = row["reports"]
        print(f"k={k} synthetic strict flips {grid['outcomes']['strict_flip']}/{grid['ordered_pairs']}",
              *(f"{s} {v['outcomes']['strict_flip']}/{v['comparisons']}" for s, v in sets.items()))


if __name__ == "__main__":
    main()
