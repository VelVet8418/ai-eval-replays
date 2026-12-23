"""Audit the pinned 3FS candidate, arithmetic bounds and captured pairs offline.

Run beside the recorded tables with Python 3.10+ and assertions enabled.
No 3FS checkout or solver is needed. This checks the arithmetic method in
isolation. Use replay.py for native model building, dispatch and solver tests.
"""
from collections import Counter
import csv
from functools import cache
from hashlib import sha256
from itertools import product
import json
from math import comb
from pathlib import Path
import textwrap
from types import SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
PIN = "3dfe64546d028de900b9808eeee411872803a9fd024a8eba8b062e639468e7c3"


class Rejected(Exception):
    pass


def method():
    patch = (HERE / "intersections.patch").read_bytes().replace(b"\r\n", b"\n")
    if sha256(patch).hexdigest() != PIN:
        raise ValueError("Unexpected patch")
    lines = patch.decode().splitlines()
    start = lines.index("+  def _check_peer_intersections(self, instance):")
    end = lines.index(" ", start)
    assert all(s.startswith("+") for s in lines[start:end])
    code = textwrap.dedent("\n".join(s[1:] for s in lines[start:end]))
    namespace = {"InfeasibleModel": Rejected}
    exec(compile(code, "intersections.patch", "exec"), namespace)
    return namespace["_check_peer_intersections"]


@cache
def extreme(n, total, lo, hi, largest):
    """Optimize sum C(x_i,2) at fixed sum by splitting a vector in half.

    Every allowed left subtotal has a matching right subtotal. Enumerate
    the entire interval, then optimize each half by the same recurrence.
    """
    assert n > 0 and n * lo <= total <= n * hi
    if n == 1:
        return comb(total, 2)
    a = n // 2
    b = n - a
    first = max(a * lo, total - b * hi)
    last = min(a * hi, total - b * lo)
    choose = max if largest else min
    return choose(extreme(a, x, lo, hi, largest) + extreme(b, total-x, lo, hi, largest)
                  for x in range(first, last+1))


def trial(check, v, k, r, lb, ub):
    assert v*r % k == 0
    b = v*r // k
    s = r * (k-1)
    q = -(-s // (v-1))
    lo, hi = max(0, q-lb), min(q+ub, r)
    m = NS(v=v, k=k, b=b, r=r, relax_lb=lb, relax_ub=ub, all_targets_used=True,
           max_recovery_traffic_on_peer=q, chain_table_type="EC", bibd_only=False,
           quadratic_obj=False, last_solution_optimal=True)
    instance = NS(peer_recovery_traffic_lower_bound_eqn=NS(active=True),
                  peer_recovery_traffic_upper_bound_eqn=NS(active=True))
    minimum = maximum = ""
    if s < (v-1)*lo:
        result = "floor"
    elif s > (v-1)*hi:
        result = "cap"
    else:
        minimum = str(b * extreme(b-1, k*(r-1), 0, k, False))
        maximum = str(v * extreme(v-1, s, lo, hi, True))
        result = "rectangle" if int(minimum) > int(maximum) else "open"
    try:
        check(m, instance)
    except Rejected as exc:
        assert not m.last_solution_optimal
        assert result != "open"
        if result == "rectangle":
            assert f"at least {minimum} and at most {maximum}" in str(exc)
        else:
            assert "total per disk" in str(exc)
    else:
        assert m.last_solution_optimal and result == "open"
    return (b, lo, hi, minimum, maximum, result)


def guards(check):
    # Without each guard this fixture would be rejected (18 > 16).
    model = dict(v=8, k=4, b=6, r=3, relax_lb=1, relax_ub=0, all_targets_used=True,
                 max_recovery_traffic_on_peer=2, chain_table_type="EC",
                 bibd_only=False, quadratic_obj=False, last_solution_optimal=True)
    names = ["peer_recovery_traffic_" + part + "_bound_eqn" for part in ("lower", "upper")]
    active = dict.fromkeys(names, NS(active=True))
    cases = [({"chain_table_type": "CR"}, active), ({"bibd_only": True}, active),
             ({"quadratic_obj": True}, active), ({"all_targets_used": False}, active)]
    for name in ("v", "b", "k", "r", "relax_lb", "relax_ub"):
        cases.append(({name: float(model[name])}, active))
    for i in (0, 1):
        cases.append(({}, {names[i]: NS(active=True)}))
        cases.append(({}, {**active, names[i]: NS(active=False)}))
    for change, bounds in cases:
        m = NS(**{**model, **change})
        assert check(m, NS(**bounds)) is None and m.last_solution_optimal
    return len(cases)


def rows(name):
    with (HERE / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def tables(check):
    out = {}
    for name, size in [("initial", 465), ("small", 288)]:
        table = rows(name)
        assert len(table) == size
        keys = set()
        counts = Counter()
        for row in table:
            key = tuple(int(row[x]) for x in ("v", "k", "r", "lb", "ub"))
            keys.add(key)
            calculated = trial(check, *key)
            assert tuple(map(str, calculated)) == tuple(
                row[x] for x in ("b", "L", "U", "group_min2", "disk_max2", "result"))
            counts[calculated[-1]] += 1
        assert len(keys) == size
        out[name] = counts
    # Supplement the saved grids with explicit degrees and tighter bounds.
    # This compares the method to an independent numerical optimization,
    # without assuming that undecided windows have feasible placements.
    out["stress"] = Counter(
        trial(check, v, k, r, lb, ub)[-1]
        for v in range(3, 13) for k in range(2, v) for r in range(1, 13) if v*r % k == 0
        for lb, ub in product(range(-1, 4), repeat=2))
    assert out["initial"] == dict(open=393, rectangle=72)
    assert out["small"] == dict(open=202, floor=81, rectangle=5)
    assert out["stress"] == dict(open=3598, floor=2435, cap=903, rectangle=14)
    return out


# The exact stopping labels and longest call belong to the saved runs only.
# Use verify.py on a newly measured CSV, where timings and outcomes can vary.
OBSERVED = {
    # Per baseline arm: timeout count, calls over thirty seconds, longest call.
    ("windows", "cbc"): (8, 5, 36.3070498),
    ("windows", "appsi_highs"): (5, 0, 7.0845082),
    ("linux", "cbc"): (4, 0, 5.34928764),
    ("linux", "appsi_highs"): (2, 0, 5.32871837),
}


def paired(name):
    table = rows(name)
    assert len(table) == 64
    totals = {}
    for solver in ("cbc", "appsi_highs"):
        records = [x for x in table if x["solver"] == solver]
        assert len(records) == 32
        groups = {}
        for row in records:
            groups.setdefault((row["case"], row["round"]), {})[row["variant"]] = row
        assert len(groups) == 16
        matches = 0
        for pair in groups.values():
            a, b = pair["base"], pair["candidate"]
            assert a["windows"] == b["windows"]
            assert a["matrices"] == b["matrices"] and a["groups"] == b["groups"]
            if a["groups"]:
                matches += 1
        assert matches == 10
        stats = dict(matched_outputs=matches)
        for side in ("base", "candidate"):
            arm = [pair[side] for pair in groups.values()]
            results = Counter(o for x in arm for o in x["outcomes"].split())
            times = [float(t) for x in arm for t in x["backend_s"].split()]
            assert len(times) == sum(x["backend"].split().count("1") for x in arm)
            assert len(times) == (22 if side == "base" else 10)
            assert sum(results.values()) == 22 and results["optimal"] == 10
            assert results["infeasible"] + results["timeout"] == 12
            slow = sum(t > 30 for t in times)
            if side == "base":
                assert (results["timeout"], slow, max(times)) == OBSERVED[name, solver]
            else:
                assert results["timeout"] == 0 and slow == 0
            stats[side] = dict(outcomes=results, calls=len(times), max_call_s=max(times),
                               calls_over_30s=slow)
        totals[solver] = stats
    return totals


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    check = method()
    print(json.dumps(dict(guards=guards(check), arithmetic=tables(check),
                          windows=paired("windows"), linux=paired("linux")), sort_keys=True))


if __name__ == "__main__":
    main()
