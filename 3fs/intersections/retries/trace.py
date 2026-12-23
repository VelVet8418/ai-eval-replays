"""Validate retry certificates in pinned 3FS models with an injected solve callback."""
import argparse
from collections import Counter
import gc
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
NATIVE = runpy.run_path(str(PARENT / "native.py"))
ARCHIVE = "f708ff7121f3392ce135d9375db18309ad5b45d5f36fc4c77bef88e8a2bce819"
WINDOWS = [(1, 0), (1, 1), (2, 1)]


def seed(model, po, incidence):
    instance = model.build_model(feasibility_model=True)
    cells = instance.disk_used_by_group
    pins = {i: x.value for i, x in cells.items() if x.fixed}
    v, b = model.v, model.b
    assert model.all_targets_used and len(pins) == v+b-1
    assert all(incidence.get(i, False) == val for i, val in pins.items())
    model._seed_from_incidence(instance, incidence)
    assert model.get_incidence_matrix(instance) == incidence
    assert all(cells[i].fixed and cells[i].value == val for i, val in pins.items())
    total, low, high = model.check_solution(instance)
    assert total == v*model.r*(model.k-1)
    assert max(0, model.λ-model.relax_lb) <= low <= high <= min(model.r, model.λ+model.relax_ub)
    variables = constraints = 0
    for var in instance.component_data_objects(po.Var, active=True):
        assert var.value in (0, 1) and var.value in var.domain
        assert var.lb <= var.value <= var.ub
        variables += 1
    for eq in instance.component_data_objects(po.Constraint, active=True):
        value = po.value(eq.body)
        if eq.lower is not None:
            assert po.value(eq.lower) <= value, (v, model.k, eq.name, "low")
        if eq.upper is not None:
            assert value <= po.value(eq.upper), (v, model.k, eq.name, "high")
        constraints += 1
    aux = v*(v-1)//2*b if model.qlinearize else 0
    assert variables == v*b+aux and constraints == v+b+v*(v-1)+3*aux
    return instance, dict(layouts=1, variables=variables, constraints=constraints, pins=len(pins))


def exercise(cert, linear, po, api, validate_shape, out):
    attempt, v, k = (cert[key] for key in ("attempt", "v", "k"))
    model = api.DataPlacementModel("EC", v, k, qlinearize=linear,
                                  break_disk_symmetry=True, break_group_symmetry=True)
    assert attempt in (1, 2) and attempt < 2*model.λ
    assert not model.remove_lb and not model.quadratic_obj
    assert (model.relax_lb, model.relax_ub) == WINDOWS[0]
    incidence = NATIVE["relabel"](cert["groups"], v)
    validate_shape(incidence, v, model.b, model.r, k)
    result = {}
    seen = []

    def callback(solver, threads, timelimit, output_root, verbose):
        # Exercise the real sequential scheduler and writer. This is deliberately
        # scripted, not a timing measurement or a source of exclusion proofs.
        idx = len(seen)
        assert (model.relax_lb, model.relax_ub) == WINDOWS[idx]
        assert timelimit == idx+1
        seen.append(WINDOWS[idx])
        if idx < attempt:
            raise api.InfeasibleModel("scripted earlier window")
        assert idx == attempt
        obj, counts = seed(model, po, incidence)
        result.update(counts)
        return obj

    model.solve = callback
    model.visualize_solution = lambda *a, **kw: None
    solution = model.run(solver="scripted", threads=1, auto_relax=True, parallel_windows=1,
                         init_timelimit=1, max_timelimit=3, output_root=str(out))
    assert model.get_incidence_matrix(solution) == incidence
    assert [(row["lb"], row["ub"]) for row in model.run_trace] == seen == WINDOWS[:attempt+1]
    assert [row["outcome"] for row in model.run_trace] == ["infeasible"]*attempt+["feasible"]
    for name in ("incidence_matrix.pickle", "peer_traffic_map.pickle"):
        assert (out / model.path_name / name).stat().st_size > 0
    result.update(scripted_failures=attempt, windows=len(seen), output_files=2)
    return result


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("--parts", type=int, default=1)
    parser.add_argument("--part", type=int, default=0)
    opt = parser.parse_args()
    assert 0 <= opt.part < opt.parts <= 91
    raw = (HERE / "later.jsonl").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == ARCHIVE
    cases = list(map(json.loads, raw.splitlines()))
    assert len(cases) == 91
    result = dict(part=opt.part, parts=opt.parts)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        NATIVE["prepare"](opt.source.resolve(), base)
        sys.path.insert(0, tmp)
        import pyomo.environ as po
        from loguru import logger
        from src.model import data_placement as api
        from src.model.placement.incidence import validate_shape
        logger.remove()
        for form in ("products", "linearized"):
            stats = Counter()
            for i, cert in enumerate(cases[opt.part::opt.parts]):
                out = base / form / str(i)
                stats.update(exercise(cert, form == "linearized", po, api, validate_shape, out))
                if i % 4 == 0:
                    gc.collect()
            result[form] = dict(stats)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
