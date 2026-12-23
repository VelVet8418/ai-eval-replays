"""Compare fitted heuristic instances against fresh Pyomo row bounds, offline."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import runpy
import sys
import tempfile


def compare():
    from loguru import logger
    import pyomo.environ as po
    from src.model.data_placement import DataPlacementModel as Model
    from src.model.placement.exceptions import InfeasibleModel
    from src.model.placement.strategies.tabu import _use_cyclic

    logger.remove()
    stats = Counter()

    def signature(x):
        return {c.name: (c.lb, c.ub, c.equality)
                for c in x.component_data_objects(po.Constraint, active=True)}

    def evaluate(m, x, path):
        m.check_solution(x)
        for c in x.component_data_objects(po.Constraint, active=True):
            y = po.value(c.body)
            assert c.lb is None or c.lb <= y, (path, c.name, c.lb, y)
            assert c.ub is None or y <= c.ub, (path, c.name, y, c.ub)
            stats["rows"] += 1
        # Compare names, equality flags and numeric bounds. Fixed variable
        # values and expression trees are outside this row-level comparison.
        fresh = m.build_model(feasibility_model=True)
        assert signature(fresh) == signature(x), (path, m)
        stats[path] += 1

    for linear in (False, True):
        m = Model("EC", 5, 3, num_targets_per_disk=3, relax_lb=0, qlinearize=linear,
                  break_disk_symmetry=True, break_group_symmetry=True)
        evaluate(m, m.solve("auto", threads=1, timelimit=1), "auto")
        for chain in ("EC", "CR"):
            m = Model(chain, 6, 3, num_groups=5, num_targets_per_disk=3, qlinearize=linear)
            try:
                m.solve("auto", threads=1, timelimit=1)
            except InfeasibleModel as exc:
                assert "auto requires" in str(exc)
                stats["partial_auto_refused"] += 1
            else:
                raise AssertionError("auto accepted unused targets")
            inc = {(i+1, (i+j) % 6+1): True for i in range(6) for j in range(3)
                   if (i+j) % 6 < 5}
            try:
                m.validate_incidence(inc, "partial")
            except AssertionError as exc:
                assert "row-sum" in str(exc)
                stats["partial_validate_refused"] += 1
            else:
                raise AssertionError("validate_incidence accepted unused targets")
            # Only an internal guard check. Neither public path reaches this fit.
            x = m.build_model(feasibility_model=True)
            m._seed_from_incidence(x, inc)
            m._fit_relax_window_to(x, "internal")
            evaluate(m, x, "partial_internal")
            assert not hasattr(x, "peer_recovery_traffic_lower_bound_eqn")

    modes = ("normal", "bibd_only", "minimize_peer_traffic_gap", "quadratic_obj")
    for chain, linear, remove, mode in product(("EC", "CR"), (False, True), (False, True), modes):
        opts = {mode: True} if mode != "normal" else {}
        for v, k, r, offsets in ((7, 3, 3, (0, 1, 3)), (7, 3, 3, (0, 1, 2)),
                                 (5, 3, 3, (0, 1, 2)), (4, 2, 1, None)):
            m = Model(chain, v, k, num_targets_per_disk=r, remove_lb=remove,
                      qlinearize=linear, relax_lb=0, **opts)
            if offsets is None:
                inc = {(i+1, i//2+1): True for i in range(v)}
            else:
                inc = {(i+1, (i+j) % v+1): True for i in range(v) for j in offsets}
            x = m.validate_incidence(inc, "manual")
            assert m.get_incidence_matrix(x) == inc
            evaluate(m, x, "manual")
            if chain == "EC" and offsets is not None:
                # Reuse this populated instance to isolate cached window changes.
                m._cyclic_instance = x
                for window in ((2, 1), (0, 0), (0, 3), (1, 0)):
                    assert x is _use_cyclic(m, window)
                    assert m.get_incidence_matrix(x) == inc
                    evaluate(m, x, "cyclic")
    stats["checks"] = sum(stats[k] for k in ("auto", "partial_internal", "manual", "cyclic"))
    expected = dict(auto=2, partial_internal=4, manual=128, cyclic=192, checks=326,
                    rows=60380, partial_auto_refused=4, partial_validate_refused=4)
    assert dict(stats) == expected, stats
    return stats


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("source", type=Path, help="fixed tree with bounds.patch already applied")
    args = ap.parse_args()
    replay = runpy.run_path(str(Path(__file__).resolve().with_name("replay.py")))
    with tempfile.TemporaryDirectory() as tmp:
        replay["prepare"](args.source.resolve(), Path(tmp), "fixed")
        sys.path.insert(0, tmp)
        print(json.dumps(compare(), sort_keys=True))


if __name__ == "__main__":
    main()
