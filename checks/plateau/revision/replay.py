"""Optional JAX CPU replay. Use --source for offline inputs or --fetch for the fixed revision."""
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
import argparse
import itertools
import math
import platform
import struct
import sys
import types
import unittest
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from records import (PLATEAU, REVISION, SOURCES, canonical, inputs, native_summary, read,
                     require, sha)

FORMAT = {"bfloat16": (">f", 2, 0x7f7f), "float16": (">e", 2, 0x7bff),
          "float32": (">f", 4, 0x7f7fffff), "float64": (">d", 8, 0x7fefffffffffffff)}


def load_sources(directory):
    files = {}
    for name, checksum in SOURCES.items():
        if directory is None:
            url = ("https://raw.githubusercontent.com/google-deepmind/optax/" +
                   REVISION + "/optax/contrib/" + name)
            with urllib.request.urlopen(url, timeout=45) as response:
                raw = response.read(100_000)
        else:
            raw = (directory / name).read_bytes()
        require(sha(raw) == checksum, "Changed upstream file " + name)
        files[name] = raw.decode()
    return files


def decode(dt, rank):
    fmt, size, top = FORMAT[dt]
    require(abs(rank) <= top, "Nonfinite rank")
    bits = abs(rank).to_bytes(size, "big") + (b"\x00\x00" if dt == "bfloat16" else b"")
    return (-1 if rank < 0 else 1) * struct.unpack(fmt, bits)[0]


def nearest(dt, t):
    lo, hi = 0, FORMAT[dt][2]
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if Fraction(decode(dt, mid)) <= abs(t):
            lo = mid
        else:
            hi = mid
    rank = min((lo, hi), key=lambda r: (abs(Fraction(decode(dt, r)) - abs(t)), r % 2))
    return -rank if t < 0 else rank


def points(dt, tol, a, offsets):
    cutoff = Fraction(a) - abs(Fraction(a)) * Fraction(float(tol))
    center = nearest(dt, cutoff)
    for off in offsets:
        b = decode(dt, center + off)
        rel = "lt" if Fraction(b) < cutoff else "eq" if Fraction(b) == cutoff else "gt"
        yield dict(a=a, b=b, offset=off, relation=rel, threshold=str(cutoff),
                   expected=[b, 1., 1.] if rel == "lt" else [float(a), .5, .5])


def trace_boundary(plan, methods, probe):
    def triple(result):
        delta, state = result
        require(delta.dtype == state.best_value.dtype == dt, "update dtype")
        best = float(state.best_value)
        return [best if math.isfinite(best) else str(best), float(state.scale), float(delta)]

    jax, jnp = probe.jax, probe.jnp
    for dtype, tol, mode in itertools.product(plan["dtypes"], plan["rtol"], plan["modes"]):
        dt = getattr(jnp, dtype)
        one = jnp.asarray(1, dt)
        tx = {k: methods[k](factor=.5, patience=1, rtol=float(tol), atol=0.) for k in plan["variants"]}
        calls = {k: jax.jit(t.update) if mode == "jit" else t.update for k, t in tx.items()}
        for a in plan["first"]:
            first = {k: calls[k](one, t.init(one), value=jnp.asarray(a, dt)) for k, t in tx.items()}
            for p in points(dtype, tol, a, plan["offset"]):
                metric = jnp.asarray(p["b"], dt)
                require(float(metric) == p["b"], "metric cast")
                yield dict(dtype=dtype, rtol=tol, mode=mode, **p,
                           initial={k: triple(v) for k, v in first.items()},
                           final={k: triple(calls[k](one, v[1], value=metric)) for k, v in first.items()})
        print(dtype, tol, mode, flush=True)


def focused(sources, test):
    import optax.contrib
    result = {}
    for name, source in sources.items():
        mod = types.ModuleType("candidate")
        exec(compile(source, "<reviewed scheduler>", "exec"), mod.__dict__)
        with patch.object(optax.contrib, "_reduce_on_plateau", mod):
            tests = types.ModuleType("native")
            with patch.dict(sys.modules, {"native": tests}):
                exec(compile(test, "<reviewed tests>", "exec"), tests.__dict__)
                require(tests._reduce_on_plateau is mod, "test target")
                suite = unittest.defaultTestLoader.loadTestsFromModule(tests)
                names = [c.id() for group in suite for c in group]
                observed = unittest.TestResult()
                suite.run(observed)
                require(not observed.errors and not observed.skipped and observed.testsRun == 14,
                        "native errors, skips or missing tests")
                result[name] = native_summary(names, [c.id() for c, _ in observed.failures])
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source", type=Path, help="path to the revised contrib directory")
    group.add_argument("--fetch", action="store_true", help="read both pinned files from GitHub")
    parser.add_argument("--part", choices=["all", "fixed", "neighbours", "native", "example"],
                        default="all")
    args = parser.parse_args()
    require(__debug__, "Enable assertions")
    plan, _ = inputs()
    files = load_sources(args.source)
    sys.path.insert(0, str(PLATEAU))
    import probe
    import run
    require(probe.jax.default_backend() == "cpu" and probe.jax.config.x64_enabled, "CPU with x64")
    print(platform.system(), platform.python_version(), "JAX", probe.jax.__version__,
          "Optax", probe.optax.__version__, "NumPy", probe.np.__version__)
    sources = dict(base=probe.reviewed("base"), head=probe.reviewed("head"),
                   updated=files["_reduce_on_plateau.py"])
    ref = read("Linux")
    if args.part == "example":
        for mode in ("direct", "jit"):
            for key, src in sources.items():
                value = probe.trial(probe.build(src), probe.jnp.bfloat16, .1, mode, [-3., -3.3125])
                print(mode, key, value)
                row, = (r for r in ref["neighbours"] if r["dtype"] == "bfloat16" and
                        r["rtol"] == "0.1" and r["mode"] == mode and r["a"] == -3 and r["b"] == -3.3125)
                require(value == row["final"][key], "example result")
        return
    if args.part in ("all", "fixed"):
        run.variants = lambda: {k: probe.build(v) for k, v in sources.items()}
        require(canonical(list(run.run())) == canonical(ref["fixed"]), "original replay")
        print("All 448 original records agree.")
    if args.part in ("all", "neighbours"):
        methods = probe.variants()
        methods["updated"] = probe.build(sources["updated"])
        actual = list(trace_boundary(plan, methods, probe))
        require(canonical(actual) == canonical(ref["neighbours"]), "neighbour replay")
        print("All 1,344 threshold records agree.")
    if args.part in ("all", "native"):
        observed = focused(sources, files["_reduce_on_plateau_test.py"])
        require(observed == ref["native"], "individual test outcomes")
        print("All 42 focused test outcomes agree, including four expected historical failures.")


if __name__ == "__main__":
    main()
