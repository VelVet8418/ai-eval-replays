"""Isolate TileKernels' benchmark recorder, detector and session-finish hook."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import threading
from types import SimpleNamespace
import warnings

BASE = "349da4bf17917ef015f9e9a9796a751bfbbb268055b1a3d6071bbfc91a8e9d1e"
FIX = "5f1a91086e703354f388ac163d4b653b679bea18ad868661cffc9e94ef0ea7af"
NAMES = {"benchmark_record", "_detect_regressions", "pytest_sessionfinish", "_make_key",
         "_make_display_key", "_node_param_id", "_extra_params", "_node_params"}


def check(ok):
    if not ok:
        raise ValueError("Unexpected source or outcome")


def load(path, pin):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    check(sha256(data).hexdigest() == pin)
    source = ast.parse(data)
    functions = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in NAMES]
    check({n.name for n in functions} == NAMES)
    for n in functions:
        n.decorator_list = []
    constants = [n for n in source.body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") in {"_DEFAULT_BENCHMARK_REGRESSION_THRESHOLD",
                                                         "_DEFAULT_BENCHMARK_MIN_DELTA_US"}]
    check(len(constants) == 2)
    env = dict(os=SimpleNamespace(environ={}), warnings=warnings, print=lambda *a: None,
               _baselines_dir=lambda config: None, item_source_file=lambda node: None,
               _update_baselines=lambda config, results: None)
    exec(compile(ast.Module(constants + functions, []), pin[:7], "exec"), env)
    return env


def run(env, baseline, current, settings):
    env["os"].environ = settings
    env["_load_baselines"] = lambda folder: {"demo/step[None]": {"time_us": baseline}}
    config = SimpleNamespace(getoption=lambda *_: False, _benchmark_results=[],
                             _benchmark_results_lock=threading.Lock())
    request = SimpleNamespace(config=config, node=SimpleNamespace())
    record = env["benchmark_record"](request)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        record(kernel="demo", operation="step", params={}, time_us=current)
    check(len(caught) <= 1 and all(str(w.message).startswith("PERFORMANCE REGRESSION") for w in caught))
    session = SimpleNamespace(config=config, exitstatus=0)
    env["pytest_sessionfinish"](session, 0)
    results, _, regressions, _, missing = config._benchmark_detection
    check(not missing and len(results) == 1)
    saved = results[0]["time_us"]
    threshold = float(settings.get("TK_BENCHMARK_REGRESSION_THRESHOLD", 0.05))
    minimum = float(settings.get("TK_BENCHMARK_MIN_DELTA_US", 0.8))
    expected = saved / baseline > 1 + threshold and saved - baseline >= minimum
    check(saved == round(current, 2) and len(regressions) == session.exitstatus == int(expected))
    return {"recorded_us": saved, "warned": bool(caught), "exit": session.exitstatus}


def compare(old, new):
    output = {"examples": []}
    for base, timing in [(20, 21.004), (15, 15.799), (20, 21.0), (20, 21.01)]:
        output["examples"].append({"baseline_us": base, "raw_us": timing,
                                   "main": run(old, base, timing, {}),
                                   "patch": run(new, base, timing, {})})
    for name, ratio, minimum in (("default", 5, 800), ("custom", 10, 500)):
        settings = {} if name == "default" else {
            "TK_BENCHMARK_REGRESSION_THRESHOLD": str(ratio / 100),
            "TK_BENCHMARK_MIN_DELTA_US": str(minimum / 1000)}
        counts = Counter()
        for base in range(1, 65):
            boundary = base * 1000 + max(base * ratio * 10, minimum)
            for offset in range(-10, 11):
                time_us = (boundary + offset) / 1000
                a = run(old, base, time_us, settings)
                b = run(new, base, time_us, settings)
                check(a["recorded_us"] == b["recorded_us"] and a["exit"] == b["exit"])
                counts.update(n=1, warning_without_failure=int(a["warned"] and not a["exit"]),
                              failure_without_warning=int(a["exit"] and not a["warned"]),
                              mismatches_after=int(b["warned"] != b["exit"]),
                              unchanged_exit_codes=1)
        check(counts["mismatches_after"] == 0)
        output[name] = counts
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("base", type=Path)
    cli.add_argument("patch", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = compare(load(args.base, BASE), load(args.patch, FIX))
    if args.check:
        check(result == json.loads(Path(__file__).with_name("windows.json").read_bytes()))
    print(json.dumps(result, indent=2, sort_keys=True))
