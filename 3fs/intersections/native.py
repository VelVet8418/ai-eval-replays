"""Evaluate positive certificates against pinned 3FS EC constraints. No solver."""
import argparse
from collections import Counter
import csv
import gc
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MANIFEST = "6b55f51226df1b59781e1bed82cd0e4baa1c0bb17413abee4d920ea0d97b8b55"


def prepare(source, dst):
    raw = (HERE.parent / "precheck/source.json").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == MANIFEST
    if not (source / "src/model/data_placement.py").is_file():
        source = source / "deploy/data_placement"
    for name, digest in json.loads(raw).items():
        if not name.startswith("src/"):
            continue
        content = (source / name).read_bytes().replace(b"\r\n", b"\n")
        assert sha256(content).hexdigest() == digest, name
        path = dst / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def relabel(groups, v):
    # Choose a group, move its disks to 1..k and place every group with
    # its first disk before all others. This meets both sets of fixed cells.
    first = groups[0]
    order = first + sorted(set(range(v)).difference(first))
    labels = {x: i for i, x in enumerate(order, 1)}
    slots = sorted(groups, key=lambda g: first[0] not in g)
    return {(labels[x], j): True for j, group in enumerate(slots, 1) for x in group}


def visit(model, groups, po, validate_shape):
    v, k, b, r = model.v, model.k, model.b, model.r
    incidence = relabel(groups, v)
    validate_shape(incidence, v, b, r, k)
    assert model.all_targets_used and (model.relax_lb, model.relax_ub) == (1, 0)
    instance = model.build_model(feasibility_model=True)
    pins = {idx: x.value for idx, x in instance.disk_used_by_group.items() if x.fixed}
    assert len(pins) == v+b-1
    assert all(incidence.get(idx, False) == val for idx, val in pins.items())
    # The native heuristic validator may fit a wider interval. Keep the
    # constructor's initial interval and inspect every active constraint.
    model._seed_from_incidence(instance, incidence)
    assert model.get_incidence_matrix(instance) == incidence
    assert all(instance.disk_used_by_group[idx].fixed and
               instance.disk_used_by_group[idx].value == val for idx, val in pins.items())
    total, low, high = model.check_solution(instance)
    assert total == v*r*(k-1) and model.λ-1 <= low <= high <= model.λ
    variables = constraints = 0
    for var in instance.component_data_objects(po.Var, active=True):
        assert var.value in (0, 1) and var.value in var.domain
        assert var.lb <= var.value <= var.ub
        variables += 1
    for eq in instance.component_data_objects(po.Constraint, active=True):
        value = po.value(eq.body)
        if eq.lower is not None:
            assert po.value(eq.lower) <= value, (v, k, eq.name, "low")
        if eq.upper is not None:
            assert value <= po.value(eq.upper), (v, k, eq.name, "high")
        constraints += 1
    aux = v*(v-1)//2*b if model.qlinearize else 0
    assert variables == v*b+aux and constraints == v+b+v*(v-1)+3*aux
    return dict(layouts=1, variables=variables, constraints=constraints, pins=len(pins))


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--parts", type=int, default=1)
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--form", choices=["both", "products", "linearized"], default="both")
    opt = ap.parse_args()
    assert 0 <= opt.part < opt.parts <= 374
    sys.path.insert(0, str(HERE))
    import layouts
    layouts.check()
    with (HERE / "initial.csv").open(encoding="utf-8-sig", newline="") as f:
        catalog = list(csv.DictReader(f))
    archive = list(map(json.loads, (HERE / "layouts.jsonl").read_text(encoding="utf-8").splitlines()))
    result = dict(part=opt.part, parts=opt.parts, constructors=0)
    with tempfile.TemporaryDirectory() as temp:
        prepare(opt.source.resolve(), Path(temp))
        sys.path.insert(0, temp)
        import pyomo.environ as po
        from loguru import logger
        from src.model.data_placement import DataPlacementModel
        from src.model.placement.incidence import validate_shape
        logger.remove()
        for row in catalog[opt.part::opt.parts]:
            v, k, b, r, lo, hi = (int(row[h]) for h in ("v", "k", "b", "r", "L", "U"))
            m = DataPlacementModel("EC", v, k)
            assert (m.b, m.r, m.λ-1, m.λ) == (b, r, lo, hi) and m.all_targets_used
            assert (m.relax_lb, m.relax_ub) == (1, 0)
            result["constructors"] += 1
        for form in ("products", "linearized"):
            if opt.form not in ("both", form):
                continue
            stats = Counter()
            for idx, cert in enumerate(archive[opt.part::opt.parts]):
                m = DataPlacementModel("EC", cert["v"], cert["k"], qlinearize=form == "linearized",
                                       break_disk_symmetry=True, break_group_symmetry=True)
                stats.update(visit(m, cert["groups"], po, validate_shape))
                if idx % 3 == 0:
                    gc.collect()
            result[form] = dict(stats)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
