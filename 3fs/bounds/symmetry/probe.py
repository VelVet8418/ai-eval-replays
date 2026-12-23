"""Small offline probe for the pinned 3FS placement tree. No solver executables needed."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch


def probe():
    from loguru import logger
    from src.model.data_placement import DataPlacementModel as Model, _model_from_args
    from src.model.placement.cli import parse_args
    from src.model.placement.strategies import tabu_sw
    from src.model.placement.incidence import peer_traffic
    logger.remove()

    def pins(inst):
        return {index: x.value for index, x in inst.disk_used_by_group.items() if x.fixed}

    def delta(before, after):
        assert before.keys() == after.keys()
        return [[i, j, before[i, j], after[i, j]] for i, j in before if before[i, j] != after[i, j]]

    out = []
    for linear in (False, True):
        for flag in ("", "-symd", "-symg", "-sym"):
            argv = "-type EC -v 5 -k 3 -r 3 -solver auto -j 1".split()
            m = _model_from_args(parse_args(argv + ([flag] if flag else []) + (["-ql"] if linear else [])))
            before = pins(m.build_model(feasibility_model=True))
            x = m.solve("auto", threads=1, timelimit=1)
            auto = m.get_incidence_matrix(x)
            assert m.check_solution(x) == (30, 1, 2)
            assert len(auto) == 15
            changes = delta(before, pins(x))
            assert len(changes) == {"": 0, "-symd": 2, "-symg": 4, "-sym": 5}[flag]
            y = m.solve("auto", threads=1, timelimit=1)
            assert x is y is m._cyclic_instance and pins(x) == pins(y)
            assert m.get_incidence_matrix(y) == auto
            supplied = {(i+1, (i+j) % 5+1): True for i in range(5) for j in (1, 2, 3)}
            original = supplied.copy()
            z = m.validate_incidence(supplied, "caller")
            assert m.get_incidence_matrix(z) == supplied == original
            assert delta(before, pins(z)) == changes
            assert pins(m.build_model(feasibility_model=True)) == before
            out.append(dict(linear=linear, option=flag or "none", fixed=len(before),
                            changed=changes, cached_identity=x is y, caller_preserved=True))

    # Inject a deterministic search candidate. Use the real ordering, validation
    # and switch metadata code and stop at the output boundary.
    m = Model("EC", 6, 2, num_targets_per_disk=1, break_disk_symmetry=True,
              break_group_symmetry=True)
    candidate = tabu_sw._Candidate([{0}, {1}, {0}, {2}, {1}, {2}],
                                   [0, 0, 1, 1, 2, 2], 1, 0, {0: 12, 1: 3})
    sizes = [2, 2, 2]
    with patch.object(tabu_sw, "_search", return_value=candidate), \
         patch.object(tabu_sw, "_save_solution") as save:
        tabu_sw.run(m, sizes, 1, 1, "unused")
        _, inc, traffic, metadata = save.call_args.args
    assignment = metadata["switch_assignment"]
    assert m.check_switch_solution(inc, assignment, sizes, 1) == 0
    assert metadata["new_to_old_disk"] == {i: i for i in range(1, 7)}
    assert metadata["switch_ranges"] == {0: (1, 2), 1: (3, 4), 2: (5, 6)}
    # Counterfactual: forcing group 1 to disks 1 and 2 without remapping switches.
    perm = {1: 1, 2: 3, 3: 2, 4: 4, 5: 5, 6: 6}
    other = {(perm[i], j): True for i, j in inc}
    assert Counter(peer_traffic(other, 6).values()) == Counter(traffic.values())
    try:
        m.check_switch_solution(other, assignment, sizes, 1)
    except AssertionError as exc:
        assert "EC-tolerance violated" in str(exc)
        reason = str(exc)
    else:
        raise AssertionError("expected switch cap violation after relabeling")
    remapped = {perm[i]: s for i, s in assignment.items()}
    assert m.check_switch_solution(other, remapped, sizes, 1) == 0
    assert remapped[2] != assignment[2]
    return dict(auto=out, switch=dict(before=sorted(inc), after=sorted(other),
                                    original_violations=0, relabel_only=reason,
                                    remap_violations=0, ranges_preserved=False))


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("tree", type=Path)
    source = parser.parse_args().tree.resolve()
    if not (source / "src/model/data_placement.py").exists():
        source = source / "deploy/data_placement"
    raw = (source / "src/model/data_placement.py").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == "b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80"
    sys.path.insert(0, str(source))
    print(json.dumps(probe(), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
