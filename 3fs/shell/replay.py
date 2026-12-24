"""Replay the three variants from a local 3FS Git object store on Linux."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = "721c286b1c0ae99b7d2540bf40e2f954514ea707"
FIX = "484f321937d1bb0f50d278e30967e8fb473f1c4f"
CLI = "4bbaa37b0230ededea26dc528a835805be16f5cc"
PROJECT = "deploy/data_placement/"
APP = "src/model/data_placement.py"
PARSER = "src/model/placement/cli.py"


def git(*args):
    return subprocess.check_output(["git", "-C", sys.argv[1], *args])


def copy_source(directory, commit, name, digest=None):
    content = git("show", f"{commit}:{PROJECT}{name}")
    if digest and hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(name)
    target = directory / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def probe(directory, label, nodes, width, degree, lower, seconds):
    env = dict(os.environ, PYTHONPATH=str(directory), TMPDIR=str(directory), HOME=str(directory),
               XDG_CACHE_HOME=str(directory), PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    args = [sys.executable, APP, "-solver", "appsi_highs", "-type", "EC", "-v", nodes, "-k", width,
            "-r", degree, "-lb", lower, "-ub", 0, "-j", 1, "-par", 1, "-T", seconds, "-seed", 1729,
            "-o", label, "-relax"]
    shell = 'set -euo pipefail\n"$@"\nprintf "NEXT_STEP\\n"'
    result = subprocess.run(["bash", "-c", shell, "test", *map(str, args)], cwd=directory, env=env,
                            capture_output=True, timeout=45)
    log = (result.stdout + result.stderr).decode("utf-8", "replace")
    output = directory / label
    matrices = {p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in output.rglob("incidence_matrix.pickle")}
    signal = next((s for s in ("saved solution to", "maxTimeLimit", "infeasible") if s in log[-300:]), None)
    if signal is None:
        print(log[-800:], file=sys.stderr)
    return dict(exit=result.returncode, next_step="NEXT_STEP" in log,
                failed_windows=log.count("cannot find solution for current params"),
                matrices=matrices, signal=signal)


def replay(directory):
    names = git("ls-tree", "-r", "--name-only", BASE, "--", PROJECT + "src/model/").decode().splitlines()
    for name in names:
        if name.endswith(".py"):
            copy_source(directory, BASE, name.removeprefix(PROJECT))
    data = {}
    for label in ("base", "539", "539+541"):
        if label == "539":
            copy_source(directory, FIX, APP, "2c5ba28151b0263f6e6f4c632818276cd2f20115cb3df5f9a90ac8c6fa41ab1b")
        elif label == "539+541":
            copy_source(directory, CLI, PARSER, "6d01886d09a5e79b4619129e43f2a71b760fdd1ba5de48ac6e8651a7c8a1d253")
        data[label] = [probe(directory, label, 6, 3, 2, 1, t) for t in (8, 0)]
        data[label].append(probe(directory, label + "-fresh", 5, 2, 2, 0, 8))
    return data


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(replay(Path(tmp)), indent=2))
