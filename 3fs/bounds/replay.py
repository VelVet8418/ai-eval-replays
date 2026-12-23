"""Measure fitted peer bounds and active Pyomo rows in one pinned 3FS tree."""
from argparse import ArgumentParser
import gc
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
GRID = HERE.parent / "intersections"
MODEL = "src/model/data_placement.py"
FIT = "src/model/placement/strategies/heuristic.py"
NEXT = "b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80"
CANDIDATE = "a6687e9c9573c8ffcee3cb1a4fc34d18664b19b6b5c628c12703e741da955e8a"


def pinned(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == expected, path.name
    return raw


def prepare(src, tmp, arm):
    if not (src / MODEL).is_file():
        src = src / "deploy/data_placement"
    keys = json.loads(pinned(HERE.parent / "precheck/source.json",
                             "6b55f51226df1b59781e1bed82cd0e4baa1c0bb17413abee4d920ea0d97b8b55"))
    keys[MODEL] = NEXT
    if arm == "fixed":
        keys[FIT] = CANDIDATE
    for k, v in keys.items():
        if k.startswith("src/"):
            out = tmp / k
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(pinned(src / k, v))


def catalog():
    first = pinned(GRID / "layouts.jsonl",
                   "331440e2bf0fc362d66616ae8e6c8359ec11697448589a3202cb07b5ed551c81")
    later = pinned(GRID / "retries/later.jsonl",
                   "f708ff7121f3392ce135d9375db18309ad5b45d5f36fc4c77bef88e8a2bce819")
    return sorted(map(json.loads, (first + later).splitlines()), key=lambda d: (d["v"], d["k"]))


def seed(v, groups):
    first = groups[0]
    order = first + sorted(set(range(v)) - set(first))
    rank = {d: i for i, d in enumerate(order, 1)}
    slots = sorted(groups, key=lambda g: first[0] not in g)
    return {(rank[d], j): True for j, g in enumerate(slots, 1) for d in g}


def inspect(po, model, inst, incidence):
    assert model.get_incidence_matrix(inst) == incidence
    v, b, k = model.v, model.b, model.k
    scores = model.check_solution(inst)
    assert scores[0] == v*model.r*(k-1)
    fixed = variables = rows = lower = upper = 0
    for var in inst.component_data_objects(po.Var, active=True):
        assert var.value in (0, 1) and var.value in var.domain and var.lb <= var.value <= var.ub
        if var.fixed:
            assert var.parent_component() is inst.disk_used_by_group
            d, j = var.index()
            assert (d == 1 or j == 1) and var.value == (d <= k and j <= model.r)
            fixed += 1
        variables += 1
    lo_rows = inst.peer_recovery_traffic_lower_bound_eqn
    hi_rows = inst.peer_recovery_traffic_upper_bound_eqn
    for eq in inst.component_data_objects(po.Constraint, active=True):
        y = po.value(eq.body)
        if eq.has_lb() and y < po.value(eq.lower):
            assert eq.parent_component() is lo_rows
            lower += 1
        if eq.has_ub() and y > po.value(eq.upper):
            assert eq.parent_component() is hi_rows
            upper += 1
        rows += 1
    low = {eq.lb for eq in lo_rows.values()}
    high = {eq.ub for eq in hi_rows.values()}
    assert len(low) == len(high) == 1
    aux = v*(v-1)//2*b if model.qlinearize else 0
    assert variables == v*b+aux and rows == v+b+v*(v-1)+3*aux
    assert fixed == v+b-1
    return [*scores, model.relax_lb, model.relax_ub, int(low.pop()), int(high.pop()),
            lower, upper, rows, variables, fixed]


def exercise(po, cls, cert, linear):
    v, k = cert["v"], cert["k"]
    model = cls("EC", v, k, qlinearize=linear, break_disk_symmetry=True, break_group_symmetry=True)
    inc = seed(v, cert["groups"])
    assert (model.relax_lb, model.relax_ub) == (1, 0) and model.all_targets_used
    x = model.validate_incidence(inc, "fixture")
    return inspect(po, model, x, inc)


def automatic(po, cls, linear):
    model = cls("EC", 5, 3, num_targets_per_disk=3, qlinearize=linear, relax_lb=0)
    x = model.solve("auto", threads=1, timelimit=1)
    assert model.check_solution(x) == (30, 1, 2)
    assert (model.relax_lb, model.relax_ub) == (1, 0)
    incidence = model.get_incidence_matrix(x)
    assert len(incidence) == 15
    bad = []
    for eq in x.component_data_objects(po.Constraint, active=True):
        val = po.value(eq.body)
        if eq.has_lb() and val < po.value(eq.lower):
            assert eq.parent_component() is x.peer_recovery_traffic_lower_bound_eqn
            bad.append(eq.index())
        if eq.has_ub():
            assert val <= po.value(eq.upper)
    return dict(groups=[sorted(d for d, g in incidence if g == j) for j in range(1, 6)],
                failed=sorted(bad), floor=int(next(iter(x.peer_recovery_traffic_lower_bound_eqn.values())).lb))


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("source", type=Path)
    ap.add_argument("arm", choices=("base", "fixed"))
    ap.add_argument("--parts", type=int, default=1)
    ap.add_argument("--part", type=int, default=0)
    args = ap.parse_args()
    if not 0 <= args.part < args.parts <= 465:
        ap.error("expected 0 <= part < parts <= 465")
    data = catalog()
    assert len(data) == 465
    result = dict(arm=args.arm, part=args.part, parts=args.parts, cases=[])
    with tempfile.TemporaryDirectory() as name:
        prepare(args.source.resolve(), Path(name), args.arm)
        sys.path.insert(0, name)
        from loguru import logger
        import pyomo.environ as po
        from src.model.data_placement import DataPlacementModel as cls
        logger.remove()
        result["auto"] = [automatic(po, cls, flag) for flag in (False, True)]
        for idx, d in enumerate(data[args.part::args.parts]):
            forms = [exercise(po, cls, d, flag) for flag in (False, True)]
            result["cases"].append([d["v"], d["k"], *forms])
            if idx % 3 == 0:
                gc.collect()
    print(json.dumps(result, separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main()
