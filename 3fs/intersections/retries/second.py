"""Independent arithmetic checks for the second automatic EC window."""
import csv
from pathlib import Path
from functools import lru_cache
import json


@lru_cache(None)
def extrema(n, mass, cap):
    """Min and max of sum choose(x,2) over n integers 0..cap summing to mass."""
    assert 0 <= mass <= n * cap
    if n == 0:
        return 0, 0
    low, high = mass * mass + 1, -1
    for x in range(max(0, mass-(n-1)*cap), min(mass, cap)+1):
        a, b = extrema(n-1, mass-x, cap)
        c = x*(x-1)//2
        low = min(low, a+c)
        high = max(high, b+c)
    return low, high


def window(v, k):
    r = next(d for d in range(1,100) if v*d%k == 0 and d*(k-1) >= v-1)
    b = v*r//k
    q = (r*(k-1)+v-2)//(v-1)
    floor = q-1
    cap = min(q+1,r)
    extra = r*(k-1) - floor*(v-1)
    minimum = b*extrema(b-1, k*(r-1), k)[0]
    maximum = v*((v-1)*floor*(floor-1)//2 + floor*extra + extrema(v-1, extra, cap-floor)[1])
    return r, b, floor, cap, extra, minimum, maximum


def main():
    with (Path(__file__).resolve().parent.parent / "classifications.csv").open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f, strict=True))
    grid = {(int(a["v"]),int(a["k"])):a["evidence"] for a in records}
    assert len(records) == len(grid) == 465
    assert set(grid) == {(v,k) for v in range(3,33) for k in range(2,v)}
    bad = {key for key,val in grid.items() if val != "layout"}
    assert len(bad) == 91
    rectangle, forced = [], []
    for key in sorted(bad):
        r,b,floor,cap,extra,lo,hi = window(*key)
        if lo > hi:
            rectangle.append(key)
        elif extra == 1:
            assert grid[key] in ("gram", "matching")
            forced.append(key)
    assert len(rectangle) == 19
    assert forced == [(20,5),(30,6)]
    v,k = 21,7
    assert (v,k) in bad
    assert window(v,k) == (4,12,1,3,4,120,126)
    # Let T sum (x-1)(x-2)/2 over all pairs of groups, and let D count
    # disks with fewer than two peers of overlap three.
    # Cost D + 2*T <= 6. A group pair of size x >= 3 covers x disks,
    # at most three times its cost choose(x-1,2) in the undoubled sum.
    for x in range(3,k+1):
        assert x <= 3*(x-1)*(x-2)//2
    assert all(v - (6-2*t) > 3*t for t in range(4))
    assert window(22,8) == (4,11,1,3,7,198,220)
    assert window(22,14)[:4] == (7,11,4,6)
    assert {(22,8),(22,14)} <= bad
    import runpy
    analyze = runpy.run_path(str(Path(__file__).with_name("twenty_two.py")))["analyze"]
    results = [analyze(t) for t in (3,2)]
    assert [(a["profiles"],a["seeds"],a["enough"],a["survivors"]) for a in results] == [
        (8,100,70,0),(5,1558,1444,0)]
    print(json.dumps(dict(rectangle=rectangle, forced=forced, local=[[v,k]],
                          enumeration=[[22,8],[22,14]], counts=results,
                          excluded=len(rectangle)+len(forced)+3)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main()
