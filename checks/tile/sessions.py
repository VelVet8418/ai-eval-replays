"""Exercise the full pinned benchmark plugin via isolated pytest subprocesses."""
from pathlib import Path
import argparse
import concurrent.futures
from hashlib import sha256
import itertools
import json
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PLUGIN = "tile_kernels/testing/pytest/benchmark.py"
PINS = {
    PLUGIN: "349da4bf17917ef015f9e9a9796a751bfbbb268055b1a3d6071bbfc91a8e9d1e",
    "tile_kernels/testing/bench.py": "c7a72e2c58dac5323ad70aa9938b1ba6a320ae6077c3ce93979e5e12649c5677",
    "tile_kernels/testing/pytest/common.py": "56fc955a225d436a333984ac3f52e416ba169a27e100fb509fe5e99dc43b1cc3",
}
FIX = "5f1a91086e703354f388ac163d4b653b679bea18ad868661cffc9e94ef0ea7af"
TESTS = "398434d0f5653530025e509440d4d5614ede9bc4b0af3ac05c04dd0d6b8908e2"
WARN = "76eec1a986ca1294ae44bed5964ccf378265eb6a1c985279c8ee6c8240aa10b1"
# Baseline, raw duration, expected summary flag, original warning.
CASES = [(20, 21.004, False, True), (15, 15.799, True, False), (20, 21., False, False),
         (20, 21.01, True, True), (20, 15., False, False), (None, 21., False, False),
         (15, 15.8, True, True), (20, 20.99, False, False)]
MODES = ("regression", "none", "missing", "missing-regression")
STARTUP = """
import sys, pathlib
if sys.argv[1] != '-':
    sys.path.insert(0, sys.argv[1])
sys.path.insert(0, str(pathlib.Path.cwd()))
import pytest
if pytest.__version__ != '9.1.1':
    raise RuntimeError('Use pytest 9.1.1')
raise SystemExit(pytest.main(sys.argv[2:]))
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def safe_read(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() == digest, path.name)
    return raw


def write(work, name, data):
    path = work / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def attempt(task):
    case, mode, fixed = task
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        for rel, digest in PINS.items():
            raw = safe_read(args.inputs / (rel.replace("/", "_") + ".txt"), digest)
            write(work, rel, raw)
        for rel in ("tile_kernels", "tile_kernels/testing", "tile_kernels/testing/pytest",
                    "tilelang", "tilelang/profiler"):
            write(work, rel + "/__init__.py", b"")
        stub = b"(*args, **kwargs):\n    raise RuntimeError('Unexpected accelerator call')\n"
        write(work, "tile_kernels/config.py", b"def is_ascend" + stub)
        write(work, "tilelang/profiler/bench.py", b"def do_bench" + stub)
        for name, digest, needed in (("warning.patch", WARN, fixed), ("tests.patch", TESTS, case < 0)):
            if needed:
                diff = safe_read(args.changes / name, digest)
                subprocess.run(["git", "apply", "--no-index", "-"], input=diff,
                               cwd=work, check=True, capture_output=True, timeout=15)
        safe_read(work / PLUGIN, FIX if fixed else PINS[PLUGIN])
        env = {key: v for key, v in os.environ.items()
               if key.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TMP", "TEMP", "TMPDIR"}}
        env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", TK_TESTS_DIR=str(work), TK_BENCHMARK_FAIL_MODE=mode,
                   TK_BENCHMARK_BASELINES_DIR=str(work / "baseline"))
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", "-c", STARTUP, args.deps, "-q", "--tb=short",
               "--color=no", "-p", "no:cacheprovider", "-p", "tile_kernels.testing.pytest.benchmark"]
        if case < 0:
            cmd.append("tests/testing/test_benchmark_warning.py")
        else:
            base, raw, classified, old = CASES[case]
            if base is not None:
                row = dict(kernel="demo", operation="step", params={}, param_id=None, time_us=base)
                write(work, "baseline/test_case.jsonl", json.dumps(row).encode() + b"\n")
            code = ("import pytest\n@pytest.mark.benchmark\ndef test_step(benchmark_record):\n"
                    "    benchmark_record(kernel='demo', operation='step', params={}, time_us=" + repr(raw) + ")\n")
            write(work, "test_case.py", code.encode())
            cmd.extend(["--run-benchmark", "--benchmark-output", "record.jsonl", "test_case.py"])
        proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=100)
        log = (proc.stdout + proc.stderr).decode("utf-8", errors="replace")
        if case < 0:
            require(proc.returncode == int(not fixed) and
                    ("4 passed" if fixed else "2 failed, 2 passed") in log, log[-1100:])
            return dict(fixed=fixed, passed=(4 if fixed else 2), failed=(0 if fixed else 2))
        expect_exit = int((base is None and mode in ("missing", "missing-regression")) or
                          (classified and mode in ("regression", "missing-regression")))
        require(proc.returncode == expect_exit and "1 passed" in log, log[-1400:])
        warned = "PERFORMANCE REGRESSION:" in log
        summary = "!! REGRESSIONS DETECTED !!" in log
        require(summary == classified and warned == (classified if fixed else old), log[-1400:])
        saved = json.loads((work / "record.jsonl").read_bytes())
        require(saved == dict(kernel="demo", operation="step", param_id=None, params={},
                              source_file="test_case.py", time_us=round(raw, 2)), saved)
        return dict(case=case, mode=mode, fixed=fixed, warned=warned, classified=summary,
                    exit=proc.returncode, record=saved)


def main():
    jobs = list(itertools.product(range(len(CASES)), MODES, [False, True]))
    jobs += [(-1, "regression", False), (-1, "regression", True)]
    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        result = list(pool.map(attempt, jobs))
    for a, b in zip(result[:-2:2], result[1:-2:2]):
        require(all(a[k] == b[k] for k in ("case", "mode", "classified", "record", "exit")), "Pair")
    if args.check:
        require(result == json.loads((HERE / "sessions.json").read_bytes()), "Recorded results differ")
    print(json.dumps(result, indent=1, sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("inputs", type=Path)
    cli.add_argument("changes", type=Path)
    cli.add_argument("--deps", default="-", help="Optional absolute pytest package directory")
    cli.add_argument("--workers", type=int, default=3)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    main()
