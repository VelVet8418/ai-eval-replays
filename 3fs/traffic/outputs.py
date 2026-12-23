"""Byte-compare fresh save_solution files and test the exact-binary fallback."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch


def run(classes, dst):
    import pyomo.environ as po
    from loguru import logger
    logger.remove()
    stats = Counter()
    options = ("default", "quadratic_obj", "minimize_peer_traffic_gap")
    for case, (chain, linear, gap, mode) in enumerate(
        product(("EC", "CR"), (False, True), options, ("int", "float", "mixed"))
    ):
        inc = {(i+1, (i+j) % 5+1): True for i in range(5) for j in range(3)}
        saved = []
        for arm, cls in classes.items():
            m = cls(chain, 5, 3, num_targets_per_disk=3, qlinearize=linear,
                    **({gap: True} if gap != "default" else {}))
            with patch.object(m, "get_peer_traffic", wraps=m.get_peer_traffic) as call:
                x = m.validate_incidence(inc, "test")
                assert call.call_count == 2
                stats["validation_calls"] += call.call_count
            for (d, g), var in x.disk_used_by_group.items():
                if mode == "float" or (mode == "mixed" and (d, g) == (1, 4)):
                    var.value = float(var.value)
            folder = dst / f"{case}-{arm}"
            folder.mkdir()
            m.save_solution(x, str(folder))
            files = ("incidence_matrix.pickle", "peer_traffic_map.pickle")
            assert sorted(p.name for p in folder.iterdir()) == list(files)
            raw = tuple((folder / key).read_bytes() for key in files)
            assert all(raw)
            before = m.get_peer_traffic(x)
            x.disk_used_by_group[1, 1].value = 0
            after = m.get_peer_traffic(x)
            assert before != after
            saved.append((raw, before, after))
        assert saved[0] == saved[1]
        stats["matched_placements"] += 1
        stats["matched_files"] += 2
    for mode in ("binary", "float", "near_last", "near_first"):
        counts = {}
        for arm, cls in classes.items():
            m = cls("EC", 5, 3, num_targets_per_disk=3)
            x = m.build_model(feasibility_model=True)
            for val in x.disk_used_by_group.values():
                val.value = 1.0 if mode == "float" else 1
            if mode.startswith("near"):
                idx = (1, 1) if mode == "near_first" else (5, 5)
                x.disk_used_by_group[idx].set_value(1-1e-10, skip_validation=True)
            with patch.object(po, "value", wraps=po.value) as value:
                output = m.get_peer_traffic(x)
                counts[arm] = value.call_count
                if arm == "base":
                    ref = output
                else:
                    assert output == ref
        assert counts == {"base": 200, "fixed": {"near_last": 225, "near_first": 201}.get(mode, 25)}
        stats[mode] = counts
    return dict(stats)


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    src = parser.parse_args().source.resolve()
    driver = runpy.run_path(str(Path(__file__).resolve().with_name("replay.py")))
    if not (src / driver["MODEL"]).is_file():
        src = src / "deploy/data_placement"
    with TemporaryDirectory() as name:
        tmp = Path(name)
        classes = driver["prepare"](src, tmp)
        print(json.dumps(run(classes, tmp), sort_keys=True))


if __name__ == "__main__":
    main()
