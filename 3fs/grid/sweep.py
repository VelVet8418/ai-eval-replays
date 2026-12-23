"""Run the EC width-two grid from a pinned local 3FS Git tree."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import csv
import hashlib
import io
import os
import pickle
import re
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from benchmark import TREE, OLD, NEW, SEED, inspect_matrix, check


def schedule():
    for v in range(3, 7):
        for r in range(1, v + 1):
            if (v * r) % 2:
                continue
            for lb in (0, 1):
                for relax in (1, 0):
                    for solver in ("cbc", "appsi_highs"):
                        for version in ("base", "patched"):
                            yield v, r, lb, relax, solver, version


def run_one(case, tree, deps):
    v, r, lb, relax, solver, version = case
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        scratch = Path(tmp).resolve()
        env = {k: value for k, value in os.environ.items() if k.upper() in
               ("PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "LANG")}
        env.update({k: str(scratch) for k in ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "XDG_CACHE_HOME")})
        env.update({k: "1" for k in ("PYTHONUTF8", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE",
                                    "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
                                    "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")})
        if deps:
            env["PYTHONPATH"] = str(deps)
        with zipfile.ZipFile(io.BytesIO(tree)) as archive:
            archive.extractall(scratch)
        path = scratch / "src/model/data_placement.py"
        raw = path.read_bytes()
        check(hashlib.sha256(raw).hexdigest() ==
              "b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80", "upstream file")
        if version == "patched":
            raw = raw.replace(OLD, NEW)
            check(hashlib.sha256(raw).hexdigest() ==
                  "2c5ba28151b0263f6e6f4c632818276cd2f20115cb3df5f9a90ac8c6fa41ab1b", "one-line change")
            path.write_bytes(raw)
        # Omit -solver for CBC and -lb for 1. Require the CLI log to confirm both defaults.
        dest = scratch / "fresh"
        args = ["-type", "EC", "-v", v, "-k", 2, "-r", r, "-j", 1, "-par", 1,
                "-T", 12, "-seed", SEED, "-o", dest]
        if solver != "cbc":
            args += ["-solver", solver]
        if not lb:
            args += ["-lb", 0]
        if relax:
            args += ["-relax"]
        check(not dest.exists(), "output must be new")
        p = subprocess.run([sys.executable, "-B", "-m", "src.model.data_placement", *map(str, args)],
                           env=env, cwd=scratch, capture_output=True, timeout=225)
        log = (p.stderr + b"\n" + p.stdout).decode("utf8", "replace")
        found = re.findall(r"solving model with (\w+) #(\d+):[^\n]*?lb=(\d+),ub=(\d+)", log)
        errors = re.findall(r"cannot find solution for current params: (infeasible|timeout|solver killed by wall-clock backstop)", log)
        matrices = list(dest.glob("*/incidence_matrix.pickle"))
        if not found or len(found) != len(errors) + len(matrices):
            print(case, p.returncode, found, errors, len(matrices), file=sys.stderr)
            print(p.stderr.decode("utf8", "replace")[-850:].replace(str(scratch), "<temporary>"), file=sys.stderr)
            raise RuntimeError("unrecognized CLI outcome")
        check(all(s == solver and int(i) == n for n, (s, i, *_) in enumerate(found)), "solver or attempt")
        check(found[0][-2:] == (str(lb), "0"), "initial bounds")
        trace = "".join({"infeasible": "I", "timeout": "T"}.get(x, "W") for x in errors)
        edges = ""
        exc = "-"
        if matrices:
            check(len(matrices) == 1 and p.returncode == 0, "unexpected matrix count or status")
            file = matrices[0]
            inspect_matrix(file, v, 2, r, *map(int, found[-1][-2:]))
            # Only read our own fresh local subprocess artifact.
            data = pickle.loads(file.read_bytes())
            groups = [sorted(d for d, g in data if g == group) for group in range(1, v*r//2 + 1)]
            edges = " ".join(f"{a}-{b}" for a, b in sorted(groups))
            trace += "F" if "using best incumbent" in log else "S"
        elif p.returncode:
            exc = "InfeasibleModel" if errors[-1] == "infeasible" else "SolverTimeout"
            check(exc + ":" in log, "terminal exception")
        return dict(nodes=v, degree=r, lb=lb, relax=relax, solver=solver, version=version,
                    bounds=" ".join(f"{a}:{b}" for _, _, a, b in found), trace=trace,
                    exit=p.returncode, exception=exc, edges=edges)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--deps", type=Path)
    p.add_argument("--jobs", type=int, default=1, choices=range(1, 5))
    p.add_argument("--smoke", action="store_true", help="first 8 rows only")
    o = p.parse_args()
    deps = o.deps.resolve() if o.deps else None
    tree = subprocess.check_output(["git", "-C", str(o.repo.resolve()), "-c", "core.autocrlf=false",
                                    "archive", "--format=zip", TREE])
    cases = list(schedule())
    if o.smoke:
        cases = cases[:8]
    with o.out.open("x", encoding="utf8", newline="") as f, ThreadPoolExecutor(o.jobs) as pool:
        for i, row in enumerate(pool.map(lambda c: run_one(c, tree, deps), cases), 1):
            if i == 1:
                writer = csv.DictWriter(f, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            f.flush()
            if i % 8 == 0:
                print(i, "of", len(cases), "CLI runs recorded", flush=True)


if __name__ == "__main__":
    main()
