"""Exhaust two local obstructions for 22 disks and width 8, second window."""
from itertools import combinations, combinations_with_replacement, permutations
from math import comb
from collections import Counter

ROOT = 15
INSIDE = tuple(1 << i for i in range(4))
OUTSIDE = tuple(1 << i for i in range(4, 11))
PAIRS = tuple(sorted(map(sum, combinations(INSIDE, 2))))
TRIPLES = tuple(map(sum, combinations(OUTSIDE, 3)))


def profiles(t):
    """Canonical intersections of all nonsingleton neighbors with ROOT."""
    for missing in combinations_with_replacement(INSIDE, t):
        for doubles in combinations_with_replacement(PAIRS, 7-2*t):
            def image(p):
                f = dict(zip(INSIDE, p))
                return (tuple(sorted(f[x] for x in missing)),
                        tuple(sorted(sum(f[i] for i in INSIDE if i & a) for a in doubles)))
            if (missing, doubles) > min(image(p) for p in permutations(INSIDE)):
                continue
            yield tuple(ROOT ^ i for i in missing) + doubles


def legal(rows, new, t):
    """The new disk must intersect all previous disks and respect local caps."""
    neighbors = [a for a in rows if (a & new).bit_count() == 3]
    if len(neighbors) > t or new in rows or not all(a & new for a in rows):
        return False
    if any(sum((a & b).bit_count() == 3 for b in rows) >= t for a in neighbors):
        return False
    if t == 2:
        bits = [x for x in INSIDE + OUTSIDE if x & new]
        if any(sum(a & pair == pair for a in rows) >= 3
               for pair in map(sum, combinations(bits, 2))):
            return False
    return True


def complete(prefix, t, rows=(ROOT,), used=0):
    if not prefix:
        yield rows
        return
    need = 4 - prefix[0].bit_count()
    for indices in combinations(range(min(7, used+need)), need):
        # Fresh labels are interchangeable. Introduce the next consecutive ones.
        if not set(range(used, indices[-1]+1)).issubset(indices):
            continue
        new = prefix[0] + sum(OUTSIDE[j] for j in indices)
        if legal(rows, new, t):
            yield from complete(prefix[1:], t, rows+(new,), max(used, indices[-1]+1))


def can_fill_one(rows, i, family):
    """Only disks of class i can still change overlaps from i to outside."""
    extended = rows + family
    if any(not 2 <= sum(a & (i+x) == i+x for a in extended) <= 3 for x in OUTSIDE):
        return False
    return all(sum((a & b).bit_count() == 3 for b in extended) <= 2 for a in extended)


def can_fill_all(classes, demand):
    """Relaxation: keep cross-class intersection and exact outside degrees."""
    if not classes:
        return not any(demand)
    for x, d in zip(OUTSIDE, demand):
        lo = sum(max(0, n-sum(not (x & a) for a in pool)) for _, n, pool in classes)
        hi = sum(min(n, sum(bool(x & a) for a in pool)) for _, n, pool in classes)
        if not lo <= d <= hi:
            return False
    (_, count, pool), *rest = sorted(classes, key=lambda c: comb(len(c[2]), c[1]))
    for family in combinations(pool, count):
        rem = tuple(d-sum(bool(x & a) for a in family) for x,d in zip(OUTSIDE,demand))
        smaller = []
        for i, n, options in rest:
            allowed = [a for a in options if all(a & b for b in family)]
            if len(allowed) < n:
                break
            smaller.append((i,n,allowed))
        else:
            if can_fill_all(smaller, rem):
                return True
    return False


def analyze(t):
    stats = Counter()
    for prefix in profiles(t):
        if t == 2 and any(not 2 <= 1+sum(a & p == p for a in prefix) <= 3 for p in PAIRS):
            continue
        stats["profiles"] += 1
        for rows in complete(prefix, t):
            stats["seeds"] += 1
            classes = []
            for i in INSIDE:
                n = 8-sum(bool(a & i) for a in rows)
                pool = [i+x for x in TRIPLES if legal(rows, i+x, t)]
                if len(pool) < n:
                    break
                classes.append((i,n,pool))
            else:
                stats["enough"] += 1
                if t == 2:
                    classes.sort(key=lambda c: comb(len(c[2]), c[1]))
                    if not all(any(can_fill_one(rows,i,f) for f in combinations(pool,n))
                               for i,n,pool in classes):
                        continue
                demand = tuple(8-sum(bool(a & x) for a in rows) for x in OUTSIDE)
                if can_fill_all(classes, demand):
                    stats["survivors"] += 1
    return dict(stats, survivors=stats["survivors"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    for t in (3,2):
        out = analyze(t)
        print(t, out, flush=True)
        assert out["profiles"] == (8 if t == 3 else 5)
        assert out["enough"] > 0 and out["survivors"] == 0
