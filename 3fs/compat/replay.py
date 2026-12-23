"""Apply three independent 3FS changes in disposable trees and compare their outputs."""
import argparse
from contextlib import redirect_stdout
import gc
from hashlib import sha1, sha256
import io
from itertools import permutations
import json
import os
from pathlib import Path
import platform
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = Path("deploy/data_placement")
PATCHES = {"539": "relax.patch", "bounds": "bounds/bounds.patch", "traffic": "traffic/traffic.patch"}


def blob(raw):
    return sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def load():
    m = json.loads((HERE / "source.json").read_bytes())
    assert len(m["source"]) == 55
    patches = {k: (LAB / name).read_bytes().replace(b"\r\n", b"\n") for k, name in PATCHES.items()}
    assert {k: sha256(v).hexdigest() for k, v in patches.items()} == m["patches"]
    return m, patches


def inventory(folder):
    return {p.relative_to(folder).as_posix(): blob(p.read_bytes())
            for p in folder.rglob("*") if p.is_file()}


def expect(m, col):
    result = dict(m["source"])
    for name, values in m["blobs"].items():
        assert values[0] == result.get(name)
        if values[col]:
            result[name] = values[col]
    return result


def prepare(original, wd, m, patches, order):
    target = wd / ROOT
    for name, oid in m["source"].items():
        assert ".." not in Path(name).parts and not Path(name).is_absolute()
        raw = (original / name).read_bytes()
        if blob(raw) != oid:
            raw = raw.replace(b"\r\n", b"\n")
        assert blob(raw) == oid, name
        dest = target / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(raw)
    for i, name in enumerate(order):
        cmd = ["git", "-c", "core.autocrlf=false", "apply", "--no-index", "--whitespace=error", "-p1"]
        for flags in (["--check"], []):
            subprocess.run(cmd + flags + ["-"], input=patches[name], cwd=wd, check=True, timeout=60)
        if i == 0 and name == "539":
            assert inventory(target) == expect(m, 1)
        if i == 1 and "539" not in order[:2]:
            assert inventory(target) == expect(m, 2)
    assert inventory(target) == expect(m, 3)
    return target


def tests(target):
    cwd = Path.cwd()
    try:
        os.chdir(target)
        capture = io.StringIO()
        with redirect_stdout(capture):
            runpy.run_path(str(HERE / "probe.py"))
        probe = json.loads(capture.getvalue())
    finally:
        os.chdir(cwd)
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONNOUSERSITE="1")
    flags = ["--ignore=tests/test_blocksdesign_r.py"] if os.name == "nt" else []
    command = [sys.executable, "-s", "-B", "-X", "utf8", "-m", "pytest",
               "-p", "no:cacheprovider", "-q", "--tb=short", "-rs", "tests", *flags]
    p = subprocess.run(command, cwd=target, env=env, stdout=subprocess.PIPE, timeout=1800)
    text = p.stdout.decode("utf8", "replace")
    if p.returncode:
        print(text[-1500:], file=sys.stderr)
        p.check_returncode()
    passed = int(re.findall(r"(\d+) passed in ", text)[-1])
    return dict(probe=probe, passed=passed, excluded=flags)


def grid(target, part):
    sys.path.insert(0, str(target))
    import pyomo.environ as po
    from loguru import logger
    from src.model.data_placement import DataPlacementModel as model
    logger.remove()
    tool = runpy.run_path(str(LAB / "bounds/replay.py"))
    rows = tool["catalog"]()[part::2]
    ref = json.loads((LAB / "bounds/grid.json").read_bytes())[2*part+1]
    assert (ref["arm"], ref["part"], ref["parts"]) == ("fixed", part, 2)
    assert [tool["automatic"](po, model, q) for q in (False, True)] == ref["auto"]
    counts = [0, 0]
    for i, (d, expected) in enumerate(zip(rows, ref["cases"], strict=True)):
        actual = [tool["exercise"](po, model, d, q) for q in (False, True)]
        assert [d["v"], d["k"], *actual] == expected
        for which, values in enumerate(actual):
            assert values[7:9] == [0, 0]
            counts[which] += values[9]
        if i % 3 == 0:
            gc.collect()
    return dict(part=part, matched=len(rows), active=counts)


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("checkout", type=Path)
    ap.add_argument("task", choices=["orders", "tests", "grid0", "grid1"])
    args = ap.parse_args()
    original = args.checkout.resolve()
    if (original / ROOT).is_dir():
        original /= ROOT
    m, patches = load()
    result = dict(system=platform.system(), task=args.task)
    if args.task == "orders":
        result["orders"] = []
        for order in permutations(patches):
            with TemporaryDirectory() as tmp:
                prepare(original, Path(tmp), m, patches, order)
            result["orders"].append(list(order))
        result.update(checked=18, applied=18, final_files=len(expect(m, 3)))
    else:
        with TemporaryDirectory() as tmp:
            folder = prepare(original, Path(tmp), m, patches, tuple(patches))
            if args.task == "tests":
                result.update(tests(folder))
            else:
                result.update(grid(folder, int(args.task[-1])))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
