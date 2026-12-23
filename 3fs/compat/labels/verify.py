"""Reconstruct label changes and check the timing table offline. Python 3.10+."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ORDER = ((1, 2, 6, 4), (2, 4, 1, 6), (4, 6, 2, 1), (6, 1, 4, 2))
INPUTS = {
    "layouts.jsonl": "331440e2bf0fc362d66616ae8e6c8359ec11697448589a3202cb07b5ed551c81",
    "retries/later.jsonl": "f708ff7121f3392ce135d9375db18309ad5b45d5f36fc4c77bef88e8a2bce819",
}


def require(valid, message):
    if not valid:
        raise ValueError(message)


def digest(file):
    return sha256(file.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def layouts(lab):
    entries = {}
    for path, expected in INPUTS.items():
        source = lab / "intersections" / path
        require(digest(source) == expected, path)
        for d in map(json.loads, source.read_bytes().splitlines()):
            key = d["v"], d["k"]
            require(key not in entries, "duplicate case")
            entries[key] = d["groups"]
    require(sorted(entries) == [(v, k) for v in range(3, 33) for k in range(2, v)], "grid")
    return sorted(entries.items())


def derive(lab):
    # Use dense rows with ordered columns, independently of the native sparse seed.
    result = {str(i): [] for i in range(4)}
    distinct = 0
    for (v, k), groups in layouts(lab):
        b = len(groups)
        r = next(i for i in range(1, 100) if v*i % k == 0 and i*(k-1) >= v-1)
        require(b*k == v*r and all(len(set(g)) == len(g) == k for g in groups), "shape")
        require(Counter(d for g in groups for d in g) == Counter({d:r for d in range(v)}), "degree")
        first = groups[0]
        order = first + [d for d in range(v) if d not in first]
        cols = [g for keep in (True, False) for g in groups if (first[0] in g) == keep]
        rows = tuple(bytes(d in g for g in cols) for d in order)
        rev = tuple(row[::-1] for row in rows)
        options = rows, rows[::-1], rev, rev[::-1]
        pairs = [(i, j) for i, j in combinations(range(4), 2) if options[i] == options[j]]
        require(pairs == ([(0, 3), (1, 2)] if k == v-1 else []), "coincident inputs")
        distinct += len(set(options))
        template = bytes(j < r for j in range(b)) + bytes(d < k for d in range(1, v))
        for i, matrix in enumerate(options):
            boundary = matrix[0] + bytes(row[0] for row in matrix[1:])
            diff = sum(a != z for a, z in zip(template, boundary, strict=True))
            result[str(i)].append([v, k, v+b+v*(v-1), v+b-1, diff])
    return result, distinct


def ratios(runs):
    expected = [(i, w) for i, seq in enumerate(ORDER) for w in seq]
    require(len(runs) == len(expected), "expected 16 complete batches")
    times = {}
    for row, key in zip(runs, expected, strict=True):
        require(set(row) == {"variant", "workers", "elapsed_ns", "cpu_us"}, "timing fields")
        require(all(type(x) is int for x in row.values()), "integer timing values")
        require((row["variant"], row["workers"]) == key, "order")
        require(min(row["elapsed_ns"], row["cpu_us"]) > 0, "positive clock values")
        times[key] = row["elapsed_ns"], row["cpu_us"]
    summary = []
    for n in sorted(ORDER[0]):
        wall, cpu = zip(*(times[i, n] for i in range(4)))
        paired = [Fraction(times[i, 1][0], times[i, n][0]) for i in range(4)]
        summary.append(dict(workers=n, wall=round(median(wall) / 1e9, 6),
                            paired=round(float(median(paired)), 6),
                            mean=round(sum(cpu)*1000 / sum(wall), 6),
                            fastest=round(min(wall) / 1e9, 6), slowest=round(max(wall) / 1e9, 6)))
    return summary


def audit(lab, saved):
    require(set(saved) == {"script", "shards", "outcomes", "runs"}, "record fields")
    require(saved["shards"] == 12 and saved["script"] == digest(HERE / "replay.py"), "driver")
    outcomes, unique = derive(lab)
    require(saved["outcomes"] == outcomes, "recorded matrices")
    require(all(type(x) is int for data in saved["outcomes"].values() for row in data for x in row),
            "integer measurements")
    changed, affected = [], []
    for lines in outcomes.values():
        require(sum(row[2] for row in lines) == 271769 and sum(row[3] for row in lines) == 25784, "rows")
        changed.append(sum(row[4] for row in lines))
        affected.append(sum(row[4] > 0 for row in lines))
    return dict(distinct=unique, changed=changed, affected=affected,
                layouts=sum(len(x) for x in outcomes.values()), workers=ratios(saved["runs"]))


def redact(raw):
    """Retain the application measurements from the full local report."""
    d = raw.get("result", raw)
    require(d["pilot"] is False, "use the complete run")
    runs = [{k: r[k] for k in ("variant", "workers", "elapsed_ns", "cpu_us")} for r in d["runs"]]
    return dict(script=d["script"], shards=d["shards"], outcomes=d["outcomes"], runs=runs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--lab", type=Path, default=HERE.parents[1], help="3fs folder")
    ap.add_argument("--native", type=Path, help="check another full run from replay.py")
    args = ap.parse_args()
    saved = (redact(json.loads(args.native.read_bytes())) if args.native else
             json.loads((HERE / "results.json").read_bytes()))
    print(json.dumps(audit(args.lab, saved), sort_keys=True))


if __name__ == "__main__":
    main()
