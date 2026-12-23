"""Recompute all expected grid rows from group memberships. No Pyomo required."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def expected(d, fixed, linear):
    v, k, groups = (d[x] for x in ("v", "k", "groups"))
    labels = [{j for j, g in enumerate(groups) if i in g} for i in range(v)]
    r = next(i for i in range(1, 100) if v*i % k == 0 and i*(k-1) >= v-1)
    b = v*r//k
    assert len(groups) == b and all(len(t) == r for t in labels)
    assert all(len(g) == k and len(set(g)) == k for g in groups)
    overlaps = [len(a & c) for a, c in combinations(labels, 2)]
    assert 2*sum(overlaps) == v*r*(k-1)
    q = (r*(k-1)+v-2)//(v-1)
    lo, hi = min(overlaps), max(overlaps)
    lb, ub = max(1, q-lo), max(0, hi-q)
    floor, ceiling = (max(0, q-lb), q+ub) if fixed else (q-1, q)
    aux = comb(v, 2)*b if linear else 0
    return [2*sum(overlaps), lo, hi, lb, ub, floor, ceiling,
            sum(x < floor for x in overlaps), sum(x > ceiling for x in overlaps),
            v+b+v*(v-1)+3*aux, v*b+aux, v+b-1]


def auto(d, fixed):
    assert d["floor"] == (1 if fixed else 2)
    assert len(d["groups"]) == 5
    assert all(len(set(g)) == len(g) == 3 for g in d["groups"])
    assert Counter(x for g in d["groups"] for x in g) == {i: 3 for i in range(1, 6)}
    pairs = Counter(p for g in d["groups"] for p in combinations(sorted(g), 2))
    assert Counter(pairs.values()) == {1: 5, 2: 5}
    assert sorted(list(p) for p, n in pairs.items() if n < d["floor"]) == d["failed"]


def symmetry():
    data = json.loads((HERE / "symmetry/result.json").read_bytes())
    observed = {(x["linear"], x["option"]): x for x in data["auto"]}
    assert len(observed) == len(data["auto"]) == 8
    for linear in (False, True):
        for flag, (count, changed) in {"none": (0, 0), "-symd": (5, 2),
                                       "-symg": (5, 4), "-sym": (9, 5)}.items():
            r = observed[linear, flag]
            assert r["fixed"] == count and len(r["changed"]) == changed
            assert r["cached_identity"] and r["caller_preserved"]
            assert all(before != after for _, _, before, after in r["changed"])
    s = data["switch"]
    def failures(inc, switch):
        return sum(1 for g in range(1, 4) if len({switch[i] for i, j in inc if j == g}) < 2)
    sw = {i: (i-1)//2 for i in range(1, 7)}
    assert failures(s["before"], sw) == s["original_violations"] == 0
    assert failures(s["after"], sw) == 1
    sw[2], sw[3] = sw[3], sw[2]
    assert failures(s["after"], sw) == s["remap_violations"] == 0


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    m = json.loads((HERE / "checks.json").read_bytes())
    for f, h in m["sha256"].items():
        assert sha256((HERE / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == h, f
    assert m["base"] == "721c286b1c0ae99b7d2540bf40e2f954514ea707"
    for host, tests in [("linux", 91), ("windows", 90)]:
        t = m["hosts"][host]
        assert t["versions"] == "3.12.4 6.8.0 8.2.1 1.14.0"
        assert t["pytest"] == dict(base=tests, fixed=tests+6)
        assert t["exit"] == dict(base=0, fixed=0, red=1, green=0)
        assert t["regression_methods"] == 6 and t["original_failures_including_subtests"] == 20
        assert t["grid"] == m["sha256"]["grid.json"]
        assert t["symmetry"] == m["sha256"]["symmetry/result.json"]
        assert t["compare"] == dict(auto=2, checks=326, cyclic=192, manual=128, partial_internal=4,
                                    partial_auto_refused=4, partial_validate_refused=4, rows=60380)
    symmetry()
    catalog = runpy.run_path(str(HERE / "replay.py"))["catalog"]()
    assert len(set((x["v"], x["k"]) for x in catalog)) == len(catalog) == 465
    runs = json.loads((HERE / "grid.json").read_bytes())
    assert len(runs) == 4 and {(t["arm"], t["part"]) for t in runs} == {
        (a, i) for a in ("base", "fixed") for i in range(2)}
    totals = {}
    for arm in ("base", "fixed"):
        fit = arm == "fixed"
        stats = Counter()
        for t in (x for x in runs if x["arm"] == arm):
            assert t["parts"] == 2 and len(t["auto"]) == 2
            for d in t["auto"]:
                auto(d, fit)
                assert d["groups"] == runs[0]["auto"][0]["groups"]
            for row, entry in zip(t["cases"], catalog[t["part"]::2], strict=True):
                v, k, products, linear = row
                assert (v, k) == (entry["v"], entry["k"])
                assert products == expected(entry, fit, False)
                assert linear == expected(entry, fit, True)
                stats.update(layouts=1, affected=int(bool(products[7]+products[8])),
                             low=products[7], high=products[8], products=products[9],
                             linearized=linear[9], pins=products[11])
        assert (stats["layouts"], stats["pins"], stats["products"], stats["linearized"]) == (
            465, 25784, 271769, 15163667)
        assert (stats["affected"], stats["low"], stats["high"]) == (
            (0, 0, 0) if fit else (91, 2328, 3446))
        totals[arm] = dict(stats)
    print(json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    main()
