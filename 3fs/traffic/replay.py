"""Paired 3FS measurements for a supplied binary placement. No solver is started."""
import argparse
from collections import Counter
import gc
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import pickle
import runpy
import sys
import tempfile
from time import perf_counter_ns, process_time_ns

HERE = Path(__file__).resolve().parent
BASE = "b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80"
FIXED = "c3cd89d39ac6d6cf87dcf2cb90789c5790cd1ecfd5e12161da287bc576c70968"
MODEL = "src/model/data_placement.py"
PLANS = ("grid", "method", "validation", "large-method", "large-validation")


def read(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == expected, path
    return raw


def prepare(src, tmp):
    manifest = read(HERE.parent / "precheck/source.json",
                    "6b55f51226df1b59781e1bed82cd0e4baa1c0bb17413abee4d920ea0d97b8b55")
    for key, digest in json.loads(manifest).items():
        if not key.startswith("src/"):
            continue
        dest = tmp / key
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(read(src / key, BASE if key == MODEL else digest))
    assert sha256((tmp / MODEL).read_bytes()).hexdigest() == BASE
    fixed = tmp / "faster.py"
    patch = read(HERE / "traffic.patch", "a1e03f2bec27ccf4dbcf04158c4ae05b0c8c9ff0555f392b324e6ec72a5b8ddc").decode()
    # Apply to the one method in the temporary copy, retaining the original.
    # The full Git patch, including tests, is checked separately by the native suites.
    delta = patch.split("\ndiff --git ")[0].split("\n@@ ")[1].split("@@\n")[-1].splitlines()
    old = "\n".join(s[1:] for s in delta if s[:1] in (" ", "-")) + "\n"
    new = "\n".join(s[1:] for s in delta if s[:1] in (" ", "+")) + "\n"
    text = (tmp / MODEL).read_text("utf8")
    assert text.count(old) == 1
    fixed.write_bytes(text.replace(old, new).encode())
    read(fixed, FIXED)
    sys.path.insert(0, str(tmp))
    from src.model.data_placement import DataPlacementModel
    return {"base": DataPlacementModel, "fixed": runpy.run_path(str(fixed))["DataPlacementModel"]}


def fixture(v, groups):
    inc = {(d+1, j): True for j, g in enumerate(groups, 1) for d in g}
    memberships = [set() for _ in range(v+1)]
    for d, g in inc:
        memberships[d].add(g)
    expected = {(d, e): len(memberships[d] & memberships[e])
                for d in range(1, v+1) for e in range(1, v+1) if d != e}
    return inc, expected


def assert_values(actual, expected):
    assert list(actual) == list(expected) and actual == expected
    assert all(type(n) is type(expected[p]) for p, n in actual.items())
    assert pickle.dumps(actual, protocol=5) == pickle.dumps(expected, protocol=5)


def minimal(po, v, b):
    m = po.ConcreteModel()
    m.disks = po.RangeSet(1, v)
    m.groups = po.RangeSet(1, b)
    m.disk_used_by_group = po.Var(m.disks, m.groups, domain=po.Binary)
    return m


def grid(po, classes, archive):
    from unittest.mock import patch
    counts = Counter()
    models = [cls("EC", 3, 2) for cls in classes.values()]
    x = minimal(po, 3, 2)
    for bits in product((0, 1, 0.0, 1.0), repeat=6):
        for c, z in zip(x.disk_used_by_group.values(), bits, strict=True):
            c.value = z
        a, b = (m.get_peer_traffic(x) for m in models)
        assert_values(b, a)
        counts["typed"] += 1
    for row in archive:
        v, k, groups = row["v"], row["k"], row["groups"]
        inc, expected = fixture(v, groups)
        m = minimal(po, v, len(groups))
        for (i, j), cell in m.disk_used_by_group.items():
            cell.value = int((i, j) in inc)
        for name, cls in classes.items():
            model = cls("EC", v, k)
            result = model.get_peer_traffic(m)
            assert_values(result, expected)
        counts.update(layouts=1, entries=v*(v-1), cells=v*len(groups))
        if (v, k) in ((3, 2), (8, 4), (15, 5), (32, 31)):
            for name, cls in classes.items():
                fn = po.value
                calls = 0
                def watched(*args, **kwargs):
                    nonlocal calls
                    calls += 1
                    return fn(*args, **kwargs)
                with patch.object(po, "value", watched):
                    assert_values(cls("EC", v, k).get_peer_traffic(m), expected)
                assert calls == v*len(groups)*(2*(v-1) if name == "base" else 1)
                counts[name + "_reads"] += calls
    return dict(counts)


def measure(classes, cert, mode, pairs):
    v, k, groups = cert["v"], cert["k"], cert["groups"]
    inc, expected = fixture(v, groups)
    b = len(groups)
    m0 = classes["base"]("EC", v, k)
    assert (m0.b, m0.k) == (b, k)
    method = mode.endswith("method")
    if method:
        instance = m0.build_model(feasibility_model=True)
        m0._seed_from_incidence(instance, inc)
        assert m0.get_incidence_matrix(instance) == inc
    rows = []
    for step in range(pairs+1):
        order = ("base", "fixed") if step % 2 == 1 else ("fixed", "base")
        for name in order:
            model = classes[name]("EC", v, k)
            assert model.b == b
            gc.collect()
            c0, t0 = process_time_ns(), perf_counter_ns()
            if method:
                result = model.get_peer_traffic(instance)
            else:
                result = model.validate_incidence(inc, "timed")
            t1, c1 = perf_counter_ns(), process_time_ns()
            if method:
                assert_values(result, expected)
            else:
                assert model.get_incidence_matrix(result) == inc
                assert (model.relax_lb, model.relax_ub) == (
                    max(1, model.λ-min(expected.values())), max(0, max(expected.values())-model.λ))
                # Verify each returned model outside the timed block with one shared reader.
                assert_values(classes["fixed"]("EC", v, k).get_peer_traffic(result), expected)
            del result
            if step:
                rows.append([step, name, t1-t0, c1-c0])
    hist = Counter(expected.values())
    return dict(v=v, k=k, b=b, r=m0.r, ordered_counts=dict(hist), rows=rows)


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("source", type=Path)
    ap.add_argument("plan", choices=PLANS)
    args = ap.parse_args()
    plan = args.plan
    src = args.source.resolve()
    if not (src / MODEL).is_file():
        src = src / "deploy/data_placement"
    archive = runpy.run_path(str(HERE.parent / "bounds/replay.py"))["catalog"]()
    with tempfile.TemporaryDirectory() as tmp:
        classes = prepare(src, Path(tmp))
        from loguru import logger
        import pyomo
        import pyomo.environ as po
        import platform
        logger.remove()
        result = dict(plan=plan, system=platform.system(), python=platform.python_version(),
                      pyomo=pyomo.__version__)
        if plan == "grid":
            result["checks"] = grid(po, classes, archive)
        else:
            result["columns"] = ["pair", "arm", "wall_ns", "cpu_ns"]
            if plan.startswith("large"):
                tool = runpy.run_path(str(HERE.parent / "scale/catalog.py"))
                cert = tool["generate"](127, 35)
                tool["validate"](cert)
                cases = [cert]
                pairs = 6 if plan.endswith("method") else 4
            else:
                wanted = [(5, 3), (8, 4), (15, 5), (22, 8), (32, 10), (32, 31), (32, 2)]
                cases = [d for d in archive if (d["v"], d["k"]) in wanted]
                assert len(cases) == len(wanted)
                pairs = 8 if plan == "method" else 4
            result["cases"] = [measure(classes, d, plan, pairs) for d in cases]
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
