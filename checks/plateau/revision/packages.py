"""Verify the public Optax entry point in one complete, pinned package per process."""
from itertools import product
from pathlib import Path
import argparse
import inspect
import json
import math
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from records import HERE, canonical, pinned, require, sha

DIGEST = "a3726fec5addbba7c0bbffc4f4a683a0c54491090778902a4a6fa1c74b1779ad"
CASES = [
    ("bf16_boundary", "bfloat16", .1, -3, -3.3125),
    ("fp16_fixed", "float16", .9999, 1, 0),
    ("fp16_extreme", "float16", .99999999, 1, 0),
    ("ordinary_negative", "bfloat16", .1, -3, -4),
    ("ordinary_positive", "float16", .1, 3, 2.75),
]


def stored():
    return json.loads(pinned(HERE / "packages.json", DIGEST))


def verify_packages():
    runs = stored()
    require(set(runs) == {"base", "head", "updated"}, "package names")
    for name, run in runs.items():
        require(run["local_modules"] == 74 and run["verified_blobs"] == 132, "package source files")
        require(run["host_hashes"] == {host: sha(canonical(run["rows"])) for host in ("Linux", "Windows")},
                "package rows")
        grid = product([False, True], CASES, ["direct", "jit"])
        for row, (x64, item, mode) in zip(run["rows"], grid, strict=True):
            case, dtype, tol, a, b = item
            require((row["x64"], row["mode"], row["case"], row["dtype"], row["rtol"], row["metrics"])
                    == (x64, mode, case, dtype, tol, [a, b]), "package coordinates")
            first = [a, 1., 1.]
            if case == "fp16_extreme" and name == "base":
                first = ["inf", .5, .5]
                last = ["inf", .25, .25]
            elif (case == "bf16_boundary" and name == "updated" or
                  case == "fp16_fixed" and name == "head" or
                  case in ("fp16_extreme", "ordinary_positive")):
                last = [a, .5, .5]
            else:
                last = [b, 1., 1.]
            require((row["initial"], row["final"]) == (first, last), "package outcomes")
    return runs


def live(tree, expected):
    for key in list(os.environ):
        if key.upper() not in {"SYSTEMROOT", "WINDIR", "COMSPEC", "PROCESSOR_ARCHITECTURE", "PATH",
                               "TMPDIR", "TEMP", "TMP", "HOME", "USERPROFILE"}:
            del os.environ[key]
    os.environ.update(JAX_PLATFORMS="cpu", JAX_ENABLE_X64="false", OMP_NUM_THREADS="1")
    sys.path.insert(0, str(tree))
    import jax
    import jax.numpy as jnp
    import optax
    from optax.contrib import reduce_on_plateau

    require(jax.default_backend() == "cpu", "JAX platform")
    scheduler = tree / "optax/contrib/_reduce_on_plateau.py"
    require(Path(inspect.getfile(reduce_on_plateau)).resolve() == scheduler, "scheduler location")
    pinned(scheduler, expected["module_sha256"])

    def triple(result):
        update, state = result
        require(update.dtype == state.best_value.dtype == dt, "state dtype")
        best = float(state.best_value)
        return [best if math.isfinite(best) else str(best), float(state.scale), float(update)]

    rows = []
    for x64 in (False, True):
        jax.config.update("jax_enable_x64", x64)
        require(jax.config.x64_enabled == x64, "precision mode")
        for name, dtype, tol, a, b in CASES:
            dt = getattr(jnp, dtype)
            one = jnp.asarray(1, dt)
            for mode in ("direct", "jit"):
                tx = reduce_on_plateau(factor=.5, patience=1, atol=0., rtol=tol)
                step = jax.jit(tx.update) if mode == "jit" else tx.update
                start = step(one, tx.init(one), value=jnp.asarray(a, dt))
                end = step(one, start[1], value=jnp.asarray(b, dt))
                rows.append(dict(case=name, x64=x64, mode=mode, dtype=dtype, rtol=tol, metrics=[a, b],
                                 initial=triple(start), final=triple(end)))
    files = [Path(m.__file__).resolve() for k, m in sys.modules.items()
             if (k == "optax" or k.startswith("optax.")) and getattr(m, "__file__", None)]
    require(files and all(tree / "optax" in f.parents for f in files), "imported package paths")
    require(canonical(rows) == canonical(expected["rows"]), "package replay")
    print(expected["rev"][:7], optax.__version__, len(files), "local modules. All 20 scenarios agree.")


def replay(archive, runs):
    with zipfile.ZipFile(archive) as z:
        names = [k for k in z.namelist() if not k.endswith("/")]
        require(len(set(names)) == len(names) == 132, "file count")
        require(all(s.startswith("optax/") and "\\" not in s and ":" not in s and
                    all(p not in ("", ".", "..") for p in s.split("/")) for s in names), "source paths")
        require(sum(i.file_size for i in z.infolist()) <= 16_000_000, "package size")
        files = {k: z.read(k) for k in names}
    signature = sha(canonical({k: sha(v) for k, v in files.items()}))
    matches = [r for r in runs.values() if r["files_sha256"] == signature]
    require(len(matches) == 1, "Use a pinned LF archive of the optax directory")
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp).resolve()
        for k, v in files.items():
            path = tree / k
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(v)
        live(tree, matches[0])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="local git archive of one pinned optax/ tree")
    args = parser.parse_args()
    data = verify_packages()
    if args.archive:
        replay(args.archive, data)
    else:
        print("60 public API traces per host, three complete package trees.")
