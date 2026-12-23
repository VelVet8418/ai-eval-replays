"""Replay exported files through the pinned vnext 3FS reader. Requires model dependencies."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def replay(tmp):
    from loguru import logger
    import pyomo
    from src.model.data_placement import DataPlacementModel as Model
    from src.model.placement.incidence import validate_shape, peer_traffic
    logger.remove()
    results = []
    for record in csv.DictReader((HERE / "catalog.csv").read_text("ascii").splitlines()):
        v, r, b = (int(record[key]) for key in ("v", "r", "b"))
        model = Model("EC", v, 5, num_targets_per_disk=r if record["mode"] == "manual" else None)
        assert (model.v, model.r, model.b, model.k, model.λ) == (v, r, b, 5, int(record["hi"]))
        try:
            Model("CR", v, 5)
        except ValueError as exc:
            assert "cannot find valid params" in str(exc)
        else:
            raise AssertionError("CR default changed")
        path = tmp / f"{v}-{r}.txt"
        obj = path.with_suffix(".json")
        cmd = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(HERE / "catalog.py"),
               "export", str(v), "--matrix", str(path), "--json", str(obj)]
        if record["mode"] == "manual":
            cmd += ["--degree", str(r)]
        out = subprocess.check_output(cmd, text=True)
        assert list(csv.DictReader(out.splitlines())) == [record]
        assert sha256(path.read_bytes()).hexdigest() == record["matrix_sha256"]
        groups = json.loads(obj.read_bytes())["groups"]
        expected = {(d+1, j): True for j, g in enumerate(groups, 1) for d in g}
        parsed = Model.load_incidence_matrix_from_txt(str(path))
        assert parsed == expected
        validate_shape(parsed, v, b, r, 5)
        traffic = peer_traffic(parsed, v)
        assert Counter(traffic.values()) == {i: 2*int(record[key])
            for i, key in enumerate(("zero", "once", "twice")) if int(record[key])}
        results.append(dict(v=v, r=r, b=b, entries=len(parsed), ordered_pairs=len(traffic),
                            matrix_sha256=record["matrix_sha256"]))
    assert len(results) == len({(c["v"], c["r"]) for c in results}) == 12
    return dict(python=platform.python_version(), pyomo=pyomo.__version__, cases=results,
                model_sha256=sha256((tmp / "src/model/data_placement.py").read_bytes()).hexdigest())


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        runpy.run_path(str(HERE / "native.py"))["prepare"](args.source.resolve(), tmp, "vnext")
        sys.path.insert(0, folder)
        print(json.dumps(replay(tmp), indent=2))


if __name__ == "__main__":
    main()
