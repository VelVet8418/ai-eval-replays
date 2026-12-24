"""Check both pinned MLE-Bench seed builders on all three-file, four-task inputs."""
import argparse
from collections import Counter
import hashlib
import importlib.util
from itertools import product
import json
from multiprocessing import get_context
from pathlib import Path
import sys

PINS = {
    "3f3a50b15ed3a7362562dd3153bae373dde8f4d5": "1ae008d36db9ddc38b118a12ff61f5ac84a53c19d6ac1c4f292d6f0b78b44793",
    "8d3d3a013f98d4d407fa8773fd29a737d2010786": "418c29c7ca18ba975bceff872cbd238dcc0d1806661e7ab8b5b8431db2256550",
}
IDS = ("A", "B", "C", "D")
COLS = list(product((-1, 0, 1), repeat=3))


def setup(base, head):
    global modules
    modules = []
    for path, (rev, pin) in zip((base, head), PINS.items()):
        if hashlib.sha256(path.read_bytes()).hexdigest() != pin:
            raise ValueError("Wrong file bytes for " + rev)
        name = "aggregate_" + rev[:10]
        spec = importlib.util.spec_from_file_location(name, path)
        m = importlib.util.module_from_spec(spec)
        sys.modules[name] = m
        spec.loader.exec_module(m)
        rows = {(c, x): m.CompetitionReport(c, bool(x), False, False, bool(x), bool(x), bool(x))
                for c in IDS for x in (0, 1)}
        modules.append((m, rows))


def reduce_result(matrix):
    k = len(matrix)
    row_totals = [sum(row) for row in matrix]
    col_totals = [sum(col) for col in zip(*matrix)]
    total = sum(row_totals)
    return (total, k * sum(x*x for x in row_totals) - total**2,
            len(IDS) * sum(x*x for x in col_totals) - total**2)


def worker(first):
    counts = [Counter() for _ in range(3)]
    for tail in product(COLS, repeat=3):
        cols = (first,) + tail
        present = [(cid, x) for row in zip(*cols) for cid, x in zip(IDS, row) if x != -1]
        tables = [(m, [lookup[p] for p in present]) for m, lookup in modules]
        capacity = max(sum(x >= 0 for x in col) for col in cols)
        fixed = [[int(x == 1) for x in row] for row in zip(*cols)]
        expected = tuple(tuple(row) for row in zip(*[([x for x in col if x >= 0]+[0]*3)[:3] for col in cols]))
        for k, c in enumerate(counts, start=1):
            for m, rows in tables:
                try:
                    built = m.build_complete_seeds(rows, list(IDS), k, pad_missing=True)
                    seeds = m.select_seeds(built, k)
                except ValueError:
                    if k <= capacity:
                        raise
                    continue
                if k > capacity or len(seeds) != k or any(tuple(x.competition_id for x in s) != IDS for s in seeds):
                    raise ValueError("Unexpected selection or order")
                actual = tuple(tuple(int(x.gold_medal) for x in s) for s in seeds)
                if actual != expected[:k]:
                    raise ValueError("Unexpected assembly")
            if k > capacity:
                c["unavailable"] += 1
                continue
            a, b = reduce_result(actual), reduce_result(fixed[:k])
            c["available"] += 1
            c["mean"] += int(a[0] != b[0])
            c["seed_sem"] += int(a[1] != b[1])
            c["competition_sd"] += int(a[2] != b[2])
            c["same_mean_different_sem"] += int(a[0] == b[0] and a[1] != b[1])
            c["changed_positions"] += int(actual != tuple(tuple(r) for r in fixed[:k]))
            if a[0] < b[0]:
                raise ValueError("A prefix lost a positive observation")
    return counts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("head", type=Path)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--check", action="store_true", help="Compare to the recorded counts")
    args = p.parse_args()
    if args.workers < 1 or args.workers > len(COLS):
        p.error("Choose between 1 and 27 workers")
    setup(args.base, args.head)
    ctx = get_context("fork" if sys.platform == "linux" else "spawn")
    with ctx.Pool(args.workers, initializer=setup, initargs=(args.base, args.head)) as pool:
        parts = pool.map(worker, COLS, chunksize=1)
    totals = [Counter() for _ in range(3)]
    for part in parts:
        for total, chunk in zip(totals, part):
            total.update(chunk)
    result = {"matrices": 3**12, "revisions": list(PINS), "by_k": totals}
    if args.check and json.loads(Path(__file__).with_name("grid.json").read_bytes()) != result:
        raise ValueError("Grid results differ")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
