"""Binary square layouts with at least one double edge. Standard library only."""
from collections import Counter
from functools import cache
from itertools import combinations
from math import gcd, isqrt
from pathlib import Path


def parts(total, lo=2):
    if total == 0:
        yield ()
    for n in range(lo, total+1):
        for tail in parts(total-n, n):
            yield (n, *tail)


def gram(shape, k, c):
    v = sum(shape)
    g = [[k if i == j else c for j in range(v)] for i in range(v)]
    start = 0
    for n in shape:
        for i in range(n):
            for step in (-1, 1):
                g[start+i][start+(i+step) % n] += 1
        start += n
    return g


def determinant(g):
    a = [r[:] for r in g]
    prev = 1
    for j in range(len(a)-1):
        pivot = a[j][j]
        assert pivot > 0
        for i in range(j+1, len(a)):
            for h in range(j+1, len(a)):
                value = pivot*a[i][h] - a[i][j]*a[j][h]
                assert value % prev == 0
                a[i][h] = value // prev
        prev = pivot
    return a[-1][-1]


def radical(g, p):
    """Return nullity and determinant of a nonsingular summand modulo odd p."""
    a = [[x % p for x in row] for row in g]
    disc = 1
    while a:
        n = len(a)
        j = next((i for i in range(n) if a[i][i]), None)
        if j is None:
            pos = next(((i, h) for i in range(n) for h in range(i+1, n) if a[i][h]), None)
            if pos is None:
                break
            j, h = pos
            a[j] = [(x+y) % p for x, y in zip(a[j], a[h])]
            for row in a:
                row[j] = (row[j]+row[h]) % p
        pivot = a[j][j]
        disc = disc*pivot % p
        inv = pow(pivot, -1, p)
        rest = [i for i in range(n) if i != j]
        a = [[(a[i][h] - a[i][j]*inv*a[j][h]) % p for h in rest] for i in rest]
    return len(a), disc


def obstructs(g, det, p):
    r, disc = radical(g, p)
    e = 0
    while det % p == 0:
        e += 1
        det //= p
    if e != r or r % 2:
        return False
    return pow((-1)**(r//2)*disc, (p-1)//2, p) == p-1


@cache
def options(m, n, k, c):
    """All segment correlations, with the weight at index zero."""
    g = gcd(m, n)
    repeat = n//g
    limit = min(k, n)
    if g < m:
        limit = min(limit, c + int(g == 1) + int(g == m-1))
    result = {(0,)*(1 + m//2)}
    for w in range(1, limit//repeat+1):
        for tail in combinations(range(1, g), w-1):
            bits = 1 + sum(1 << j for j in tail)
            twice = (bits << g) | bits
            result.add(tuple(repeat * (bits & (twice >> (h % g))).bit_count()
                             for h in range(m//2+1)))
    return sorted(result)


def patterns(shape, m, k, c):
    """Weight tuples sorted on equal cycles, ignoring independent rotations."""
    target = (k, c+1+int(m == 2)) + (c,)*(m//2-1)

    def visit(i, residual, weights):
        if i == len(shape):
            if not any(residual):
                yield weights
            return
        n = shape[i]
        for opt in options(m, n, k, c):
            if opt[0] > residual[0]:
                break
            if i and n == shape[i-1] and opt[0] < weights[-1]:
                continue
            left = tuple(x-y for x, y in zip(residual, opt, strict=True))
            if min(left) >= 0:
                yield from visit(i+1, left, (*weights, opt[0]))
    yield from visit(0, target, ())


def weight_test(shape, k, c):
    """Can columns supply the required total weight on all two-cycles?"""
    count = shape.count(2)
    totals = {0}
    for m in sorted(set(shape)):
        choices = {sum(w[:count]) for w in patterns(shape, m, k, c)}
        for _ in range(m*shape.count(m)):
            totals = {x+y for x in totals for y in choices}
    return 2*count*k in totals


def check_witness():
    rows = Path(__file__).with_name("witness.txt").read_text(encoding="ascii").splitlines()
    assert len(rows) == 23 and all(len(r) == 23 and set(r) <= {"0", "1"} for r in rows)
    x = [list(map(int, r)) for r in rows]
    for a, b in ((x, 10), ([[1-t for t in row] for row in x], 13)):
        assert all(sum(r) == b for r in a) and all(sum(r) == b for r in zip(*a))
        assert [[sum(u*v for u, v in zip(i, j)) for i in a] for j in a] == gram(
            (2, 3, 6, 6, 6), b, b-6)
    print("Verified 23 by 23 witness and complement.")


def sweep(v, k, c, prime):
    counts = Counter()
    for tail in parts(v-2):
        shape = (2, *tail)
        counts["all"] += 1
        if not all(next(patterns(shape, m, k, c), None) is not None for m in sorted(set(shape))):
            continue
        counts["period"] += 1
        g = gram(shape, k, c)
        det = determinant(g)
        if isqrt(det)**2 != det:
            continue
        counts["square"] += 1
        if obstructs(g, det, prime):
            print("modular obstruction", shape, prime, radical(g, prime))
            continue
        counts["modular"] += 1
        if not weight_test(shape, k, c):
            print("weight obstruction", shape)
            continue
        counts["weight"] += 1
        assert (v, k, c) == (29, 6, 1) and shape == (2,)*4+(3,)*7
        assert set(patterns(shape, 2, k, c)) == {(0,1,1,1,0,0,0,0,0,0,3)}
        assert set(patterns(shape, 3, k, c)) == {
            (0,0,0,0,0,0,0,1,1,2,2), (0,0,0,2,0,0,0,1,1,1,1)
        }
        print("requires final counting argument", shape)
    print(v, dict(counts))
    return tuple(counts[n] for n in ("all", "period", "square", "modular", "weight"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    check_witness()
    assert sweep(29, 6, 1, 7) == (574, 11, 6, 3, 1)
    assert sweep(31, 14, 6, 5) == (847, 2, 1, 0, 0)
