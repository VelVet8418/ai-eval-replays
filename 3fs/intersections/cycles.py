"""Necessary cyclic row tests for square windows with two exceptional peers per disk."""
from collections import defaultdict
from functools import cache
from itertools import combinations
from math import gcd
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def partitions(n, floor=3):
    if n == 0:
        yield ()
    for m in range(floor, n+1):
        for tail in partitions(n-m, m):
            yield (m, *tail)


def compositions(total, length):
    for cuts in combinations(range(1, total), length-1):
        yield tuple(b-a for a, b in zip((0, *cuts), (*cuts, total)))


def single(v, k, c, s):
    """Enumerate binary words by runs, using lag one and two before trying other lags."""
    runs = k-c-s
    singleton_count = c-k+2*runs
    gaps = defaultdict(list)
    for zeros in compositions(v-k, runs):
        gaps[zeros.count(1)].append(zeros)
    tested = 0
    for ones in compositions(k, runs):
        # Rotate and reflect the word so the vector of one-run lengths is minimal.
        if any(ones > w[i:]+w[:i] for w in (ones, ones[::-1]) for i in range(runs)):
            continue
        for zeros in gaps[singleton_count-ones.count(1)]:
            z = 0
            for x, y in zip(ones, zeros):
                z = ((z << x) | ((1 << x)-1)) << y
            tested += 1
            twice = (z << v) | z
            if all((z & (twice >> j)).bit_count() == c for j in range(3, v//2+1)):
                assert (z & (twice >> 1)).bit_count() == c+s
                assert (z & (twice >> 2)).bit_count() == c
                return True, tested
    return False, tested


@cache
def spectra(m, n, t):
    """Correlations contributed by an n-column segment of weight t, period dividing g."""
    g = gcd(m, n)
    assert t*g % n == 0
    per = t*g // n
    if per == 0:
        return ((0,)*(m//2),)
    found = set()
    # An independent rotation of a segment does not alter its autocorrelations.
    for tail in combinations(range(1, g), per-1):
        z = 1 + sum(1 << i for i in tail)
        twice = (z << g) | z
        found.add(tuple((n//g) * (z & (twice >> (h % g))).bit_count()
                        for h in range(1, m//2+1)))
    return tuple(sorted(found))


def row_possible(shape, m, k, c, s):
    target = (c+s,) + (c,)*(m//2-1)

    def weights(j, left, previous):
        if j == len(shape):
            if left == 0:
                yield ()
            return
        n = shape[j]
        g = gcd(m, n)
        for t in range(0, min(n, left)+1, n//g):
            if j and shape[j-1] == n and t < previous:
                continue
            if g < m and t > target[g-1]:  # full segment repeats at lag g
                continue
            for rest in weights(j+1, left-t, t):
                yield (t, *rest)

    def fits(j, w, residual):
        if j == len(shape):
            return not any(residual)
        for curve in spectra(m, shape[j], w[j]):
            rem = tuple(a-b for a, b in zip(residual, curve, strict=True))
            if min(rem) >= 0 and fits(j+1, w, rem):
                return True
        return False

    return any(fits(0, w, target) for w in weights(0, k, 0))


def analyze(v, k, c, s):
    assert k-c > 2 and c >= 0 and v >= 5
    one, tested = single(v, k, c, s)
    count = 0
    surviving = []
    for shape in partitions(v):
        if len(shape) == 1:
            continue
        count += 1
        if all(row_possible(shape, m, k, c, s) for m in sorted(set(shape))):
            surviving.append(shape)
    return dict(v=v, k=k, c=c, sign=s, single=one, tested=tested,
                multiple=count, survivors=surviving)


def cases():
    with (HERE / "initial.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            v, k, r, b, lo, hi = (int(row[h]) for h in ("v", "k", "r", "b", "L", "U"))
            if v != b or k > v//2 or row["result"] != "open":
                continue
            assert r == k and hi == lo+1
            d = k*(k-1)-lo*(v-1)
            if d == 2:
                yield v, k, lo, 1
            elif d == v-3:
                yield v, k, hi, -1


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    results = [analyze(*case) for case in cases()]
    excluded = [(r["v"],r["k"]) for r in results if not r["single"] and not r["survivors"]]
    assert len(results) == 12
    assert excluded == [(17,6), (23,7), (23,10), (29,6), (29,11), (31,14)]

    with (HERE / "initial.csv").open(encoding="utf-8-sig", newline="") as f:
        grid = {(int(row["v"]), int(row["k"])): row for row in csv.DictReader(f)}
    for v, k in excluded:
        a, b = grid[v, k], grid[v, v-k]
        assert b["result"] == "open"
        assert int(b["r"]) == v-k and int(b["b"]) == v
        assert all(int(a[h]) + v-2*k == int(b[h]) for h in ("L", "U"))
    assert sum(r["tested"] for r in results if (r["v"], r["k"]) in excluded) == 367860
    assert sum(r["multiple"] for r in results if (r["v"], r["k"]) in excluded) == 1132
    print(json.dumps(results, separators=(",", ":")))
    return results


if __name__ == "__main__":
    main()
