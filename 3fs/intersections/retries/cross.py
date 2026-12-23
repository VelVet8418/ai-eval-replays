"""Independent 21-disk arithmetic and differential tests for the 22-disk checker."""
from itertools import combinations, product
from math import comb, gcd
from pathlib import Path
import runpy
import sys

def check_21():
    # DP over all 66 group pairs, with no degree assumptions on individual groups.
    # Retain maximum coverage with multiplicities for each mass and rectangle count.
    best = {(0, 0):0}
    for _ in range(66):
        nxt = {}
        for (mass, cost), cover in best.items():
            for x in range(8):
                key = mass+x, cost+comb(x, 2)
                if key[0] <= 126 and key[1] <= 63:
                    nxt[key] = max(nxt.get(key, -1), cover+(x if x >= 3 else 0))
        best = nxt
    by_rectangles = {cost:cover for (mass,cost),cover in best.items() if mass == 126}
    assert by_rectangles == {60:0, 61:3, 62:6, 63:9}
    lower = {}
    for n0 in range(22):
        for n1 in range(22-n0):
            n2 = 21-n0-n1
            doubled = 4*n0+5*n1+6*n2
            if doubled%2 or doubled//2 not in by_rectangles:
                continue
            z = doubled//2
            lower[z] = min(lower.get(z, 100), n2)
    assert lower == {60:15, 61:17, 62:19, 63:21}
    assert all(by_rectangles[z] < lower[z] for z in lower)
    print("21: maximum possible coverage",by_rectangles,"minimum required",lower)

def check_bounds(script):
    def closed(v,k):
        step = k//gcd(v,k)
        r = ((v-2)//(step*(k-1))+1)*step
        b = v*r//k
        lo, extra0 = divmod(r*(k-1)-1, v-1)
        extra = extra0+1
        hi = min(lo+2,r)
        q, rem = divmod(k*(r-1), b-1)
        minimum = b*((b-1)*comb(q,2)+rem*q)
        full, rem = divmod(extra,hi-lo)
        maximum = v*(full*comb(hi,2)+comb(lo+rem,2)+(v-2-full)*comb(lo,2))
        return r,b,lo,hi,extra,minimum,maximum
    for v in range(3,33):
        for k in range(2,v):
            assert script['window'](v,k)==closed(v,k),(v,k)
    print("465 exact degree/window and convex extremum matches")

def differential(lib):
    # Two classes, arbitrary nonempty option pools drawn from 4 exterior triples.
    # Use compressed demands for five exterior points; the other two are absent.
    outside=lib['OUTSIDE']
    triples=[sum(outside[i] for i in s) for s in ((0,1,2),(0,3,4),(1,2,3),(1,2,4))]
    # Five labels force all triples to intersect. Add a sixth to exercise disjointness.
    triples[3] = outside[3]+outside[4]+outside[5]
    choices=[]
    for mask in range(1,16):
        pool=[x for j,x in enumerate(triples) if mask>>j & 1]
        for need in range(1,min(2,len(pool))+1):
            choices.append((need,pool))
    yes=no=0
    for (n,pool),(m,other) in product(choices, repeat=2):
        left=[x|1 for x in pool]
        right=[x|2 for x in other]
        targets=set()
        for a,b in product(combinations(left,n), combinations(right,m)):
            if all(x&y for x in a for y in b):
                targets.add(tuple(sum(bool(z&w) for z in a+b) for w in outside))
        # Exhaust the outer product of two unrestricted families, including
        # impossible targets obtained from disjoint selections and perturbations.
        probes={tuple(sum(bool(z&w) for z in a+b) for w in outside)
                for a,b in product(combinations(left,n),combinations(right,m))}
        for d in list(probes):
            probes.add((d[0]+1,*d[1:]))
            probes.add(d[:-1]+(1,))
        for d in probes:
            got=lib['can_fill_all']([(1,n,left),(2,m,right)],d)
            assert got==(d in targets)
            if got:yes+=1
            else:no+=1
    print("Differential tests, feasible and infeasible",yes,no)
    assert (yes,no) == (2167,6230)

if __name__=='__main__':
    if not __debug__:raise RuntimeError("Enable assertions")
    folder=Path(__file__).resolve().parent
    check_21()
    check_bounds(runpy.run_path(str(folder/'second.py')))
    lib=runpy.run_path(str(folder/'twenty_two.py'))
    differential(lib)
    def valid():
        return {prefix for prefix in lib['profiles'](2)
                if all(2<=1+sum(x&p==p for x in prefix)<=3 for p in lib['PAIRS'])}
    original=valid()
    lib['profiles'].__globals__['PAIRS']=tuple(map(sum, combinations(lib['INSIDE'],2)))
    assert valid()==original and len(original)==5
    print("Same five relevant profiles under numeric pair order")
