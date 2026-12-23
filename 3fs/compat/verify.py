"""Cross-check archived test and composition reports. Requires Python 3.10+."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
FILES = """compat/probe.py compat/replay.py compat/source.json bounds/replay.py bounds/bounds.patch
bounds/grid.json intersections/layouts.jsonl intersections/retries/later.jsonl traffic/traffic.patch
relax.patch""".split()


def main():
    if not __debug__ or len(sys.argv) != 1:
        raise SystemExit("Usage: python -I -B -S -X utf8 verify.py")
    records = json.loads((HERE / "checks.json").read_bytes())
    assert set(records["sha256"]) == set(FILES)
    for name, digest in records["sha256"].items():
        assert sha256((LAB / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
    replay = runpy.run_path(str(HERE / "replay.py"))
    m, patches = replay["load"]()
    assert m["base"] == "721c286b1c0ae99b7d2540bf40e2f954514ea707"
    assert m["head"] == "484f321937d1bb0f50d278e30967e8fb473f1c4f"
    assert m["columns"] == ["base", "539", "bounds+traffic", "all"]
    assert [len(replay["expect"](m, j)) for j in range(4)] == [55, 55, 57, 57]
    assert len(m["blobs"]) == 5
    for name, row in m["blobs"].items():
        assert row[0] == m["source"].get(name)
        assert row[0] != row[3]
    orders = [list(order) for order in permutations(patches)]
    grid = json.loads((LAB / "bounds/grid.json").read_bytes())
    totals = dict(orders=len(orders))
    for host in ("linux", "windows"):
        system = host.title()
        results = records[host]
        assert results["orders"] == dict(orders=orders, system=system, task="orders",
                                         final_files=57, checked=18, applied=18)
        tests = results["tests"]
        passed = 102 if host == "linux" else 101
        flags = [] if host == "linux" else ["--ignore=tests/test_blocksdesign_r.py"]
        counts = dict(active_rows=1484, cache_reuse=6, checks=10, reads=296)
        probe = dict(checks=counts, highs="1.14.0", platform=system, pyomo="6.8.0",
                     pytest="8.2.1", python="3.12.4")
        assert tests == dict(system=system, task="tests", excluded=flags, passed=passed, probe=probe)
        totals[host] = passed
        layouts = rows = 0
        for i in range(2):
            reference = grid[2*i+1]
            assert reference["arm"] == "fixed" and reference["part"] == i
            cases = reference["cases"]
            assert all(c[j][7:9] == [0, 0] for c in cases for j in (2, 3))
            active = [sum(c[j][9] for c in cases) for j in (2, 3)]
            task = f"grid{i}"
            assert results[task] == dict(task=task, system=system, matched=len(cases),
                                          active=active, part=i)
            layouts += len(cases)
            rows += sum(active)
        assert (layouts, rows) == (465, 15435436)
        totals.update(layouts=layouts, constraints=rows)
    print(json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    main()
