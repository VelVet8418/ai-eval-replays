"""Measure independent batch concurrency on a Linux host using trusted 3FS fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import gc
import json
import os
from pathlib import Path
import platform
import resource
import runpy
import subprocess
import sys
import tempfile
import time

ORDERS = ((1, 2, 6, 4), (2, 4, 1, 6), (4, 6, 2, 1), (6, 1, 4, 2))
SHARDS = 12


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def split(data):
    bins = [[] for _ in range(SHARDS)]
    score = [0] * SHARDS
    def weight(d):
        return d["v"] ** 2 * (len(d["groups"]) + 3)
    for d in sorted(data, key=weight, reverse=True):
        i = score.index(min(score))
        bins[i].append(d)
        score[i] += weight(d)
    return bins


def one(po, cls, d, before_seed, ref, relabel):
    v, k, b = d["v"], d["k"], len(d["groups"])
    m = cls("EC", v, k, qlinearize=False, break_disk_symmetry=True, break_group_symmetry=True)
    assert (v, k, b) == (m.v, m.k, m.b)
    def pins(model):
        return {index: x.value for index, x in model.disk_used_by_group.items() if x.fixed}
    initial = pins(m.build_model(feasibility_model=True))
    assert len(initial) == v + b - 1
    assert all(initial[i, 1] == int(i <= k) for i in range(1, v+1))
    assert all(initial[1, j] == int(j <= m.r) for j in range(1, b+1))
    inc = {(v+1-i if relabel & 1 else i, b+1-j if relabel & 2 else j): True
           for i, j in before_seed(v, d["groups"])}
    original = dict(inc)
    x = m.validate_incidence(inc, "ordered")
    assert m.get_incidence_matrix(x) == inc == original
    retained = pins(x)
    assert retained.keys() == initial.keys()
    assert all(retained[p] == int(p in original) for p in retained)
    changed = sum(initial[p] != retained[p] for p in initial)
    if not relabel:
        assert changed == 0
    assert list(m.check_solution(x)) == ref[:3]
    assert [m.relax_lb, m.relax_ub] == ref[3:5]
    assert {c.lb for c in x.peer_recovery_traffic_lower_bound_eqn.values()} == {ref[5]}
    assert {c.ub for c in x.peer_recovery_traffic_upper_bound_eqn.values()} == {ref[6]}
    rows = 0
    for c in x.component_data_objects(po.Constraint, active=True):
        y = po.value(c.body)
        assert (c.lb is None or c.lb <= y) and (c.ub is None or y <= c.ub)
        rows += 1
    assert [0, 0, rows, v*b, len(retained)] == ref[7:]
    return [v, k, rows, len(initial), changed]


def shard(target, lab, relabel, part):
    sys.path.insert(0, str(target))
    from loguru import logger
    import pyomo.environ as po
    from src.model.data_placement import DataPlacementModel
    logger.remove()
    bounds = runpy.run_path(str(lab / "bounds/replay.py"))
    grid = json.loads((lab / "bounds/grid.json").read_bytes())
    refs = {(v, k): product for piece in grid if piece["arm"] == "fixed"
            for v, k, product, _ in piece["cases"]}
    assert len(refs) == 465
    items = []
    for i, d in enumerate(split(bounds["catalog"]())[part]):
        items.append(one(po, DataPlacementModel, d, bounds["seed"], refs[d["v"], d["k"]], relabel))
        if i % 4 == 3:
            gc.collect()
    print(json.dumps(items))


def host():
    return list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))


def child_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1_000_000 * (r.ru_utime+r.ru_stime))


def batch(target, lab, variant, cap, tasks):
    def work(part):
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()),
                            str(target), str(lab), "--child", str(variant), str(part)],
                           capture_output=True, timeout=480)
        if p.returncode:
            raise RuntimeError(p.stderr.decode("utf8", "replace")[-1000:])
        return json.loads(p.stdout)
    pre = host()
    t = stamp()
    begin = time.monotonic_ns()
    c0 = child_cpu()
    with ThreadPoolExecutor(max_workers=cap) as pool:
        parts = list(pool.map(work, tasks))
    cpu_us = child_cpu() - c0
    elapsed_ns = time.monotonic_ns() - begin
    stop = stamp()
    diff = [b-a for a, b in zip(pre, host())]
    records = sorted(r for p in parts for r in p)
    if len(tasks) == SHARDS:
        assert [r[:2] for r in records] == [[v, k] for v in range(3, 33) for k in range(2, v)]
        assert sum(r[2] for r in records) == 271769
    return dict(variant=variant, workers=cap, start=t, end=stop, cpu_us=cpu_us,
                elapsed_ns=elapsed_ns, machine_ticks=diff, rows=records)


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("source", type=Path)
    ap.add_argument("lab", type=Path, help="3fs subdirectory of the 0.3.0 release")
    ap.add_argument("--child", nargs=2, type=int, help=argparse.SUPPRESS)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--pilot", action="store_true")
    args = ap.parse_args()
    lab, src = args.lab.resolve(), args.source.resolve()
    if args.child is not None:
        shard(src, lab, *args.child)
        return
    if not args.output or args.output.exists():
        ap.error("choose a new --output file")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    compat = runpy.run_path(str(lab / "compat/replay.py"))
    m, patches = compat["load"]()
    if (src / compat["ROOT"]).is_dir():
        src /= compat["ROOT"]
    out = dict(pilot=args.pilot, python=platform.python_version(), shards=SHARDS,
               nice=os.nice(0), cpus=os.cpu_count(), allowed=len(os.sched_getaffinity(0)),
               script=sha256(Path(__file__).read_bytes()).hexdigest(), runs=[], outcomes={})
    with tempfile.TemporaryDirectory() as td:
        target = compat["prepare"](src, Path(td), m, patches, tuple(patches))
        for v, order in enumerate(ORDERS):
            for cap in ((1,) if args.pilot else order):
                row = batch(target, lab, v, cap, [0] if args.pilot else list(range(SHARDS)))
                data = row.pop("rows")
                assert out["outcomes"].setdefault(v, data) == data
                out["runs"].append(row)
                stage = args.output.with_suffix(".partial")
                stage.write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf8")
                stage.replace(args.output)
                print(v, cap, round(row["elapsed_ns"]/1e9, 3), flush=True)


if __name__ == "__main__":
    main()
