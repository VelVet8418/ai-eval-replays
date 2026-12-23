"""Additional necessary conditions on the recorded automatic EC first windows."""
from collections import Counter
import csv
from math import isqrt
from pathlib import Path


def spectrum(v, k, r, low, high):
    # A disk meets each peer either low or high times. Exactly d reach high.
    assert low >= 0 and high == low + 1
    d = r * (k - 1) - low * (v - 1)
    assert 0 <= d <= v - 1
    if d in (0, v - 1):
        common = low if d == 0 else high
        return "uniform", [(k*r, 1), (r-common, v-1)]
    if d not in (1, v - 2):
        return "other", []
    # The less frequent overlap forms a perfect matching.
    assert v % 2 == 0
    common, sign = (low, 1) if d == 1 else (high, -1)
    a = r - common
    return "matching", [(k*r, 1), (a+sign, v//2-1), (a-sign, v//2)]


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    with Path(__file__).with_name("initial.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [(int(t["v"]), int(t["k"])) for t in rows] == [
        (v, k) for v in range(3, 33) for k in range(2, v)]
    counts, rejected = Counter(), {}
    for row in rows:
        v, k, r, b, low, high = (int(row[x]) for x in ("v", "k", "r", "b", "L", "U"))
        assert r == next(i for i in range(1, 100) if v*i % k == 0 and i*(k-1) >= v-1)
        assert v*r == b*k and high == -(-r*(k-1)//(v-1)) and low == high-1
        assert (row["lb"], row["ub"]) == ("1", "0")
        if row["result"] == "rectangle":
            counts["rectangle"] += 1
            continue
        assert row["result"] == "open"
        kind, eigenvalues = spectrum(v, k, r, low, high)
        counts[kind] += 1
        if not eigenvalues:
            continue
        rank = sum(m for x, m in eigenvalues if x != 0)
        assert rank <= b and all(x >= 0 for x, _ in eigenvalues)
        if b == v:
            det = 1
            for x, m in eigenvalues:
                det *= x**m
            if isqrt(det)**2 != det:
                rejected[v, k] = det
                print(v, k, kind, "det", det)
    assert counts["rectangle"] == 72
    assert rejected == {(20, 5): 25 * 5**9 * 3**10, (22, 7): 49 * 5**21,
                        (22, 15): 225 * 5**21, (22, 17): 289 * 3**10 * 5**11}
    print(dict(counts), "additional rejections", len(rejected),
          "undecided", len(rows) - counts["rectangle"] - len(rejected))
    return rejected


if __name__ == "__main__":
    main()
