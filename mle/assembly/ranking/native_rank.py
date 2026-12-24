"""Offline cross-check of pairwise order using two pinned MLE-Bench seed builders."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations, permutations, product
import json
import multiprocessing as mp
from pathlib import Path
import platform
import runpy
import sys
import time

HERE = Path(__file__).resolve().parent
IDS = tuple("ABCD")
SYMBOLS = (-1, 0, 1)
ORDERS = tuple(permutations(range(3)))
PREFIXES = (1, 2, 3)


def check(ok, label):
    if not ok:
        raise ValueError(label)


def initialize(assembly, paths):
    global versions, tables, driver
    driver = runpy.run_path(str(assembly / "native_reports.py"))
    versions = driver["pinned_modules"](paths)
    tables = []
    for m in versions:
        tables.append([(m.zero_report(cid), m.CompetitionReport(cid, True, False, False,
                                                                True, True, True)) for cid in IDS])


def build(m, reports, ids, capacity):
    # The pinned builders form every available seed up to three in one call.
    try:
        seeds = m.build_complete_seeds(reports, ids, 3, pad_missing=True)
    except ValueError as exc:
        if capacity or "No reports available" not in str(exc):
            raise
        return []
    check(len(seeds) == capacity and capacity > 0, "wrong available length")
    return seeds


def grid_chunk(first):
    frequencies = [Counter() for _ in PREFIXES]
    for tail in product(SYMBOLS, repeat=7):
        # Row-major input. Positions 0..3 represent tasks in file one.
        cells = first + tail
        capacity = max(3 - cells[i::4].count(-1) for i in range(4))
        outputs = []
        for m, lookup in zip(versions, tables):
            rows = [lookup[i % 4][max(x, 0)] for i, x in enumerate(cells)]
            present = [r for x, r in zip(cells, rows) if x != -1]
            sequences = []
            for values, n in ((present, capacity), (rows, 3)):
                seeds = build(m, values, IDS, n)
                # Select each prefix separately. Sum the last row incrementally.
                total = 0
                series = []
                for k in range(1, n + 1):
                    selected = m.select_seeds(seeds, k)
                    check(len(selected) == k and selected == seeds[:k], "prefix changed")
                    last = selected[-1]
                    check(tuple(r.competition_id for r in last) == IDS, "task order")
                    total += sum(r.gold_medal for r in last)
                    series.append(total)
                sequences.append(series)
            outputs.append(sequences)
        check(outputs[0] == outputs[1], "different revision totals")
        for j, pair in enumerate(zip(*outputs[0])):
            frequencies[j][pair] += 1
    return frequencies


def ranked(joint):
    # Count inversions only between different occurrence totals. Insert an
    # entire tied block after comparing it with the lower-scoring blocks.
    occ = Counter()
    files = Counter()
    inversions = 0
    for x in sorted({a for a, b in joint}):
        new = Counter()
        for (a, b), n in joint.items():
            if a == x:
                inversions += n * sum(v for f, v in files.items() if f > b)
                new[b] += n
                occ[a] += n
        files.update(new)

    def ties(histogram):
        return sum(n * (n - 1) for n in histogram.values())

    n = sum(joint.values())
    both = ties(joint)
    stable = n*(n-1) - ties(occ) - ties(files) + both - 2*inversions
    counts = dict(strict_flip=2*inversions, tie_stable=both, tie_split=ties(occ)-both,
                  tie_created=ties(files)-both, strict_stable=stable)
    return dict(eligible=n, ordered_pairs=n*(n-1), outcomes=counts,
                joint=[[x, y, n] for (x, y), n in sorted(joint.items())])


def load_scores(groups):
    ids = driver["IDS"]
    scores = {}
    for group, reports in sorted(groups.items()):
        for order in ORDERS:
            for explicit in (False, True):
                outputs = []
                for m in versions:
                    rows = []
                    for i in order:
                        for cid, bits in zip(ids, reports[i], strict=True):
                            if bits is not None:
                                rows.append(m.CompetitionReport(cid, **dict(zip(driver["FIELDS"], map(bool, bits[:6])))))
                            elif explicit:
                                rows.append(m.zero_report(cid))
                    seeds = build(m, rows, ids, 3)
                    values = []
                    for k in PREFIXES:
                        picked = m.select_seeds(seeds, k)
                        metrics = [m.calculate_metrics_for_a_seed(s) for s in picked]
                        check(len(picked) == k and all(t.total_competitions == 75 for t in metrics), "seed shape")
                        for field in driver["METRICS"]:
                            scaled = sum(getattr(r, field) for r in metrics) * 75 / 100
                            check(abs(scaled - round(scaled)) < 1e-9, "non-integral score")
                            values.append(round(scaled))
                    outputs.append(values)
                check(outputs[0] == outputs[1], "different report scores")
                for (k, field), total in zip(product(PREFIXES, (*driver["FIELDS"], "any_medal")),
                                             outputs[0], strict=True):
                    scores[group, order, k, field, explicit] = total
    return scores


def report_counts(scores, groups, k):
    result = {}
    for label, orders in (("path", [(ORDERS[0], ORDERS[0])]),
                          ("shared", list(zip(ORDERS, ORDERS))),
                          ("independent", list(product(ORDERS, repeat=2)))):
        flips = []
        by_metric = {}
        counts = Counter()
        for field in (*driver["FIELDS"], "any_medal"):
            cells = Counter()
            for a, b in combinations(sorted(groups), 2):
                for p, q in orders:
                    left = [scores[a, p, k, field, v] for v in (False, True)]
                    right = [scores[b, q, k, field, v] for v in (False, True)]
                    signs = tuple((x > y) - (x < y) for x, y in zip(left, right))
                    cells[signs] += 1
                    if signs in ((-1, 1), (1, -1)):
                        flips.append([field, a, b, *("".join(str(i+1) for i in v) for v in (p, q)),
                                      *left, *right])
            freq = dict(strict_flip=cells[-1, 1] + cells[1, -1], tie_stable=cells[0, 0],
                        tie_split=cells[0, 1] + cells[0, -1], tie_created=cells[1, 0] + cells[-1, 0],
                        strict_stable=cells[-1, -1] + cells[1, 1])
            by_metric[field] = freq
            counts.update(freq)
        result[label] = dict(comparisons=sum(counts.values()), outcomes=counts,
                             by_metric=by_metric, flips=flips)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("head", type=Path)
    cli.add_argument("--assembly", type=Path, default=HERE.parent)
    cli.add_argument("--expected", type=Path, default=HERE / "result.json")
    cli.add_argument("--projection", type=Path, help="existing verified local projection, no downloads")
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    check(1 <= args.workers <= 32, "choose 1 through 32 workers")
    paths = (args.base, args.head)
    start = time.perf_counter()
    expected = json.loads(args.expected.read_bytes())
    check(expected["direction"] == "occurrence_to_file", "unexpected direction")
    initialize(args.assembly, paths)
    init = time.perf_counter()
    context = mp.get_context("fork" if sys.platform == "linux" else "spawn")
    combined = [Counter() for _ in PREFIXES]
    with context.Pool(args.workers, initializer=initialize, initargs=(args.assembly, paths)) as pool:
        for chunk in pool.imap_unordered(grid_chunk, product(SYMBOLS, repeat=5)):
            for hist, partial in zip(combined, chunk):
                hist.update(partial)
    grid = [ranked(hist) for hist in combined]
    for k, result in zip(PREFIXES, grid):
        check(result == expected["by_k"][str(k)]["synthetic"], "joint scores or ranks differ")
    after_grid = time.perf_counter()
    summary = dict(revisions=list(driver["PINS"]), matrices=3**12, grid_builds=4*3**12,
                   prefixes=[dict(k=k, bins=len(r["joint"]), eligible=r["eligible"],
                                  strict_flip=r["outcomes"]["strict_flip"]) for k, r in zip(PREFIXES, grid)])
    if args.projection:
        groups = driver["INPUTS"]["load"](projection=args.projection, path_order=True)
        scores = load_scores(groups)
        for k in PREFIXES:
            reports = report_counts(scores, groups, k)
            check(reports == expected["by_k"][str(k)]["reports"], "report order classifications differ")
        summary.update(report_builds=7*6*2*2, report_totals_per_revision=len(scores),
                       report_comparisons=3*(147+882+5292))
    import numpy
    import scipy
    print(json.dumps(dict(summary=summary, platform=sys.platform, python=platform.python_version(),
                          numpy=numpy.__version__, scipy=scipy.__version__, workers=args.workers,
                          startup_seconds=round(init-start, 3), grid_seconds=round(after_grid-init, 3),
                          total_seconds=round(time.perf_counter()-start, 3),
                          expected_sha256=sha256(args.expected.read_bytes().replace(b"\r\n", b"\n")).hexdigest()),
                     indent=2))


if __name__ == "__main__":
    main()
