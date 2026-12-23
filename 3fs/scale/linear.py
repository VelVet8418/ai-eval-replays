"""Full fixed-assignment scalar replay, with no Pyomo, solver or network."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
V, K = 127, 5
CASES = (("legacy", "CR", 0), ("legacy", "CR", 1), ("legacy", "EC", 0),
         ("vnext", "CR", 0), ("vnext", "EC", 0))


def degree(fanout, stop):
    return next((d for d in range(1, stop) if V*d % K == 0 and d*fanout >= V-1), None)


def assignment(starts):
    """Expand seven base rows and check every auxiliary cell, one pair at a time."""
    assert type(starts) is list and len(starts) == 7
    rows = [bytearray() for _ in range(V)]
    seen = set()
    distances = Counter()
    for seed in starts:
        assert type(seed) is list and len(seed) == K
        assert all(type(x) is int and 0 <= x < V for x in seed) and len(set(seed)) == K
        distances.update(min(abs(i-j), V-abs(i-j)) for i, j in combinations(seed, 2))
        # Rotate an entire binary column at a time, independently of native.py.
        base = bytes(int(i in seed) for i in range(V))
        for shift in range(V):
            col = base[-shift:] + base[:-shift]
            assert sum(col) == K and col not in seen
            seen.add(col)
            for row, bit in zip(rows, col, strict=True):
                row.append(bit)
    b = len(seen)
    r = degree(K-1, 100)
    assert b == 889 and r == 35 and all(len(x) == b and sum(x) == r for x in rows)
    assert set(distances) == set(range(1, 64))
    assert sorted(d for d, freq in distances.items() if freq == 2) == [2, 5, 18, 22, 34, 38, 45]
    hist = Counter()
    aux = ones = 0
    for i, j in combinations(range(V), 2):
        count = 0
        for x, z in zip(rows[i], rows[j], strict=True):
            # Both x and z belong to {0,1}. Continuous or binary y is forced.
            y = x*z
            assert x+z <= y+1 and y <= x and y <= z and 0 <= y <= 1
            count += y
            aux += 1
        assert count == distances[min(j-i, V-j+i)]  # An independent cyclic count.
        hist[count] += 1
        ones += count
    p = sum(hist.values())
    n = V*b
    assert hist == {1: 7112, 2: 889} and p == V*(V-1)//2
    assert aux == p*b and ones == b*K*(K-1)//2 == 8890
    assert degree(1, 100) is None and degree(1, 131) == 130
    product = dict(variables=n, constraints=V+b+2*p, linear_terms=2*n, quadratic_terms=2*aux)
    linear = dict(variables=n+aux, constraints=V+b+2*p+3*aux, nonzeros=2*n+9*aux,
                  auxiliary_cells=aux, auxiliary_ones=ones)
    return r, b, hist, product, linear


def evaluate(starts):
    r, b, hist, product, linear = assignment(starts)
    cases = []
    for version, kind, ub in CASES:
        old_cr = version == "legacy" and kind == "CR"
        scale = K-1 if old_cr else 1
        q = (r*(K-1)//scale + V-2)//(V-1)
        lower, upper = max(0, q-1), q+ub
        # Constraint rows use raw overlaps. check_solution uses ordered pairs
        # and only the old CR implementation divides raw overlaps by k-1.
        assert min(hist) >= lower
        failures = sum(n for x, n in hist.items() if x > upper)
        assert failures == (889 if old_cr and ub == 0 else 0)
        assert lower <= min(hist)/scale <= max(hist)/scale <= upper
        assert (max(hist)-min(hist))/scale <= 1+ub
        ordered = 2*sum(x*n for x, n in hist.items())/scale
        assert ordered == V*r*(K-1)/scale
        cases.append(dict(version=version, kind=kind, ub=ub, q=q,
                          explicit=(version == "vnext" and kind == "CR"),
                          shape=[V, b, r, K], variables=product["variables"],
                          constraints=product["constraints"], raw_upper_violations=failures,
                          check_solution=[ordered, min(hist)/scale, max(hist)/scale]))
    assert sum((x-1)*n for x, n in hist.items()) == 889
    return dict(product=product, linear=linear, pair_histogram=hist, runs=cases)


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--basis", type=Path, default=HERE/"basis.json")
    parser.add_argument("--native", type=Path, help="also compare the five product-model records")
    args = parser.parse_args()
    result = evaluate(json.loads(args.basis.read_bytes()))
    if args.native:
        recorded = json.loads(args.native.read_bytes())["runs"]
        def key(x):
            return x["version"], x["kind"], x["ub"]
        assert sorted(recorded, key=key) == sorted(result["runs"], key=key)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
