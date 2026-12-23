"""A second multi-cycle row check via unlabelled partitions and residual vectors."""
from functools import cache
from math import gcd

NEGATIVE = [(17, 6, 2, -1), (23, 7, 2, -1), (23, 10, 4, 1),
            (29, 6, 1, 1), (29, 11, 4, -1), (31, 14, 6, 1)]


def partition(n):
    ways = [set() for _ in range(n+1)]
    ways[0].add(())
    for q in range(3, n+1):
        for total in range(q, n+1):
            ways[total].update(p+(q,) for p in ways[total-q])
    return sorted(ways[n])


@cache
def contributions(m, n, k, c, s):
    g = gcd(m, n)
    # The outer loop tests shortest row cycles first. Stop loudly if an
    # unexpected large segment would make the all-words check expensive.
    if g > 21:
        raise ValueError((m, n, "unsupported residual segment"))
    out = set()
    for bits in range(1 << g):
        w = bits.bit_count()*n//g
        if w > k:
            continue
        word = bits * (((1 << n)-1)//((1 << g)-1))
        curve = [w]
        for j in range(1, m):
            h = j % n
            x = (word & ((word >> h) | (word << (n-h)))).bit_count()
            if x > c+(s if j in (1, m-1) else 0):
                break
            curve.append(x)
        if len(curve) == m:
            out.add(tuple(curve))
    return sorted(out)


def admits(shape, m, k, c, s):
    left = {(k, c+s)+(c,)*(m-3)+(c+s,)}
    for n in shape:
        nxt = set()
        opts = contributions(m, n, k, c, s)
        for rem in left:
            for o in opts:
                if o[0] > rem[0]:
                    break
                x = tuple(a-b for a, b in zip(rem, o))
                if min(x) >= 0:
                    nxt.add(x)
        left = nxt
        if not left:
            return False
    return (0,)*m in left


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    for shape, k, c, s in [((3,)*4, 5, 2, -1), ((14, 14), 11, 4, 1), ((15, 15), 8, 2, -1)]:
        assert all(admits(shape, m, k, c, s) for m in set(shape))
    total = 0
    for v, k, c, s in NEGATIVE:
        many = [p for p in partition(v) if len(p) > 1]
        survivors = [p for p in many if all(admits(p, m, k, c, s) for m in sorted(set(p)))]
        print(v, k, len(many), len(survivors), flush=True)
        assert not survivors
        total += len(many)
    assert total == 1132


if __name__ == "__main__":
    main()
