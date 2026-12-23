"""Verify pre-export counting formulas on small pinned Pyomo models. No solver."""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def measure(instance):
    from pyomo.repn.standard_repn import generate_standard_repn
    import pyomo.environ as po

    counts = Counter()
    for x in instance.component_data_objects(po.Var, active=True):
        assert not x.fixed
        if x.is_binary():
            counts["binary"] += 1
        else:
            assert x.is_continuous() and x.bounds == (0, 1)
            counts["unit"] += 1
    for row in instance.component_data_objects(po.Constraint, active=True):
        terms = generate_standard_repn(row.body)
        assert terms.nonlinear_expr is None
        assert all(abs(c) == 1 for c in terms.linear_coefs + terms.quadratic_coefs)
        counts.update(constraints=1, linear=len(terms.linear_coefs),
                      quadratic=len(terms.quadratic_coefs))
    return counts


def check(version):
    from loguru import logger
    from src.model.data_placement import DataPlacementModel as Model

    logger.remove()
    out = {"version": version}
    for linear in (False, True):
        totals = Counter()
        for v in range(3, 13):
            for k in range(2, v):
                for kind in ("CR", "EC"):
                    # Fix the degree explicitly to compare the same shapes.
                    r = next(x for x in range(1, 100) if v*x % k == 0 and x*(k-1) >= v-1)
                    b = v*r//k
                    model = Model(kind, v, k, num_targets_per_disk=r, qlinearize=linear)
                    assert model.all_targets_used and model.b == b
                    legacy = version == "legacy"
                    instance = model.build_model() if legacy else model.build_model(feasibility_model=True)
                    stats = measure(instance)
                    p, n = v*(v-1)//2, v*b
                    a = p*b if linear else 0
                    expected = Counter(binary=n + (a if legacy else 0), unit=0 if legacy else a,
                                       constraints=v+b+2*p+3*a, linear=2*n+9*a,
                                       quadratic=0 if linear else 2*p*b)
                    assert expected == stats, (v, k, kind, stats, expected)
                    totals.update(stats)
                    totals["models"] += 1
        assert totals["models"] == 110
        out["linearized" if linear else "products"] = dict(totals)
    print(json.dumps(out, sort_keys=True))


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("version", choices=("legacy", "vnext"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        prepare = runpy.run_path(str(HERE / "native.py"))["prepare"]
        prepare(args.source.resolve(), Path(tmp), args.version)
        sys.path.insert(0, tmp)
        check(args.version)


if __name__ == "__main__":
    main()
