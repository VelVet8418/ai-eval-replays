"""Check an explicit 127 by 889 assignment in one pinned 3FS product model."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MODEL = "src/model/data_placement.py"
THEN = "bd168fb3f93124d53e0dbc452d68d416ffd4655ca70c6264ef3e6175b7d7b62b"
NEXT = "b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80"
MANIFEST = "6b55f51226df1b59781e1bed82cd0e4baa1c0bb17413abee4d920ea0d97b8b55"
BASIS = "d36cee094f306c787cde78d4bd8fe441d875a916c07a0b4e7a2462a4615655df"


def pinned(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == expected, path.name
    return raw


def prepare(src, target, version):
    if not (src / MODEL).is_file():
        src = src / "deploy/data_placement"
    files = {MODEL: THEN}
    if version == "vnext":
        files = json.loads(pinned(HERE.parent / "precheck/source.json", MANIFEST))
        files[MODEL] = NEXT
    for name, digest in files.items():
        if name.startswith("src/"):
            out = target / name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(pinned(src / name, digest))


def placement():
    starts = json.loads(pinned(HERE / "basis.json", BASIS))
    groups = [sorted((d+i) % 127 for d in seed) for seed in starts for i in range(127)]
    assert len(groups) == len(set(map(tuple, groups))) == 889
    assert all(len(set(g)) == len(g) == 5 for g in groups)
    degrees = Counter(d for g in groups for d in g)
    counts = Counter(pair for g in groups for pair in combinations(g, 2))
    assert degrees == {d: 35 for d in range(127)}
    assert Counter(counts[p] for p in combinations(range(127), 2)) == {1: 7112, 2: 889}
    return {(d+1, j): True for j, g in enumerate(groups, 1) for d in g}


def run(opt):
    from loguru import logger
    import pyomo.environ as po
    from src.model.data_placement import DataPlacementModel as Model
    logger.remove()
    newer = opt.version == "vnext"
    explicit = newer and opt.kind == "CR"
    if explicit:
        try:
            Model("CR", 127, 5)
        except ValueError as error:
            assert "cannot find valid params" in str(error)
        else:
            raise AssertionError("vnext CR automatic degree changed")
    model = Model(opt.kind, 127, 5, num_targets_per_disk=35 if explicit else None,
                  qlinearize=False, relax_lb=1, relax_ub=opt.ub)
    assert (model.v, model.b, model.r, model.k) == (127, 889, 35, 5)
    incidence = placement()
    obj = model.build_model(feasibility_model=True) if newer else model.build_model()
    for i, var in obj.disk_used_by_group.items():
        var.value = int(i in incidence)
    assert model.get_incidence_matrix(obj) == incidence
    variables = constraints = upper = 0
    for var in obj.component_data_objects(po.Var, active=True):
        assert var.value in (0, 1) and var.value in var.domain
        variables += 1
    for eq in obj.component_data_objects(po.Constraint, active=True):
        value = po.value(eq.body)
        if eq.lower is not None:
            assert value >= po.value(eq.lower)
        if eq.upper is not None and value > po.value(eq.upper):
            assert eq.parent_component() is obj.peer_recovery_traffic_upper_bound_eqn
            assert value == 2 and po.value(eq.upper) == 1
            upper += 1
        constraints += 1
    legacy_cr = not newer and opt.kind == "CR"
    traffic = model.check_solution(obj)
    assert tuple(traffic) == ((4445, 0.25, 0.5) if legacy_cr else (17780, 1, 2))
    assert upper == (889 if legacy_cr and opt.ub == 0 else 0)
    assert variables == 127*889 and constraints == 127+889+127*126
    return dict(version=opt.version, kind=opt.kind, explicit=explicit, q=model.λ, ub=opt.ub,
                variables=variables, constraints=constraints, raw_upper_violations=upper,
                check_solution=list(traffic), shape=[127, 889, 35, 5])


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("source", type=Path)
    ap.add_argument("version", choices=("legacy", "vnext"))
    ap.add_argument("kind", choices=("EC", "CR"))
    ap.add_argument("--ub", type=int, choices=(0, 1), default=0)
    opt = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        prepare(opt.source.resolve(), Path(tmp), opt.version)
        sys.path.insert(0, tmp)
        print(json.dumps(run(opt), sort_keys=True))


if __name__ == "__main__":
    main()
