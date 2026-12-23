"""Exact multiset enumeration of small regular uniform incidence matrices."""
from collections import Counter
from itertools import combinations, combinations_with_replacement, product
import json
from pathlib import Path


def designs(v, k, r):
    # Group order does not change incidence counts. Disk labels remain distinct.
    def visit(residual, blocks):
        if not any(residual):
            yield blocks
            return
        available = [i for i, degree in enumerate(residual) if degree]
        if len(available) < k or max(residual)*k > sum(residual):
            return
        i = available[0]
        choices = combinations(available[1:], k-1)
        for tails in combinations_with_replacement(choices, residual[i]):
            rest = list(residual)
            rest[i] = 0
            for tail in tails:
                for j in tail:
                    rest[j] -= 1
            if min(rest) >= 0:
                yield from visit(rest, blocks + [(i,) + t for t in tails])
    yield from visit([r]*v, [])


def check(condition):
    if not condition:
        raise ValueError("enumeration invariant violated")


def inspect(v,k,r):
    pairs = list(combinations(range(v),2))
    counts = Counter()
    for blocks in designs(v,k,r):
        check(len(blocks)*k == v*r)
        check(all(sum(i in b for b in blocks) == r for i in range(v)))
        overlap = Counter(pair for b in blocks for pair in combinations(b,2))
        for i in range(v):
            check(sum(overlap[p] for p in pairs if i in p) == r*(k-1))
        values = [overlap[p] for p in pairs]
        counts[min(values),max(values)] += 1
    check(counts)
    return counts


def main():
    stats = Counter()
    missed = []
    for v in range(3,7):
        for k in range(2,v+1):
            for r in range(1,v+1):
                if v*r % k:
                    continue
                shape = inspect(v,k,r)
                stats['shapes'] += 1
                stats['designs'] += sum(shape.values())
                total = r*(k-1)
                ceiling = (total+v-2)//(v-1)
                for lb,ub in product((-1,0,1,2,3),(0,1,2)):
                    floor = max(0,ceiling-lb)
                    impossible = floor*(v-1)>total
                    ok = any(a>=floor and b<=ceiling+ub for a,b in shape)
                    stats['windows'] += 1
                    stats['rejections'] += int(impossible)
                    stats['feasible'] += int(ok)
                    stats['false_rejections'] += int(impossible and ok)
                    stats['equality_feasible'] += int(floor*(v-1)==total and ok)
                    if not impossible and not ok:
                        missed.append([v,k,r,lb,ub])
                    if k==2 and lb in (0,1) and ub==0:
                        stats['grid_windows']+=1
                        stats['grid_infeasible']+=int(not ok)
                        check(impossible == (not ok))
    check(stats['false_rejections']==0)
    summary = dict(stats)
    summary['undetected_infeasible'] = len(missed)
    summary['first_undetected_v_k_r_lb_ub'] = missed[:3]
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
