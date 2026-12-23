"""Offline paired histogram mutation experiment. Only pinned inputs execute."""
import ast
import collections
import hashlib
import json
import logging
import os
import platform
import random
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

SEED = 20261223
REV = "e65c86906ed90825f182f5f43b2f4d5ba5f3837e"
PINS = [
    "e16dfacd7a3adc5746082e9bf83c9fd145d8ed76ad3a5e143e544ddb1bad1823",
    "f1e4bba0ba67b5793d0d5edcf6badb6c67c0835ee97062515167415ac0adb612",
    "8ebad9e3a0ad4d46083fd6609b9a0ec733d1308d4f2ed06720c1b8f5c9025d8b",
    "36a2cb0876c35833f687438c7e6f7284c4a09784e68fc9eca8cee13137bec83a",
]
CHANNELS = ["client_per_token", "client_inter_chunk", "tpot"]
GAPS = [9.999, 10.0, 10.001]


def pinned(path, index):
    raw = Path(path).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != PINS[index]:
        raise ValueError("Unexpected input at index " + str(index))
    return raw


def load(perf, stress, patch):
    before, runner, diff = [pinned(p, i) for i, p in enumerate((perf, stress, patch))]
    target = "gbench/analysis/perf_method.py"
    with tempfile.TemporaryDirectory(dir=".") as work:
        file = Path(work) / target
        file.parent.mkdir(parents=True)
        file.write_bytes(before)
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index",
                        "--include=" + target, "-"], input=diff, cwd=work, check=True,
                       env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path.cwd())))
        after = pinned(file, 3)
    cls = next(n for n in ast.parse(runner).body
               if isinstance(n, ast.ClassDef) and n.name == "StressTestRunner")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_test_rate")
    for source in (before, after):
        env = dict(logger=logging.getLogger("replay"), SATURATED="SATURATED")
        exec(compile(source, "perf_method.py", "exec"), env)
        exec(compile(ast.Module(body=[method], type_ignores=[]), "stress.py", "exec",
                     flags=__import__("__future__").annotations.compiler_flag), env)
        yield env


def samples():
    rng = random.Random(SEED)
    for index in range(24):
        mode = ("PASS", "FAIL", "INDETERMINATE")[index % 3]
        middle = "0.008" if mode == "INDETERMINATE" else "0.010"
        edges = ["0.002", middle, "0.015", "0.050", "+Inf", "total"]
        total = rng.randrange(201, 3001)
        cut = (99 * total + 99) // 100
        mid = cut if mode == "PASS" else cut - 1
        start = sorted(rng.sample(range(30, 1200), 5))
        start.append(start[-1])
        delta = [rng.randrange(1, mid), mid, cut, rng.randint(cut, total), total, total]
        end = [a + b for a, b in zip(start, delta)]

        def render(row):
            prefix = "vllm:inter_token_latency_seconds_"
            return "\n".join(prefix + ("count" if edge == "total" else 'bucket{le="' + edge + '"}')
                              + " " + str(value) for edge, value in zip(edges, row) if value is not None)

        def case(group, tag, i=None, field=None, value=None):
            rows = [start.copy(), end.copy()]
            if i == "both":
                for row in rows:
                    row[field] = value
            elif i is not None:
                rows[i][field] = value
            return index, mode, group, tag, tuple(map(render, rows))

        yield case("healthy", "clean")
        for side in range(2):
            for field in range(6):
                for bad in ("NaN", "+Inf", "-Inf"):
                    yield case("nonfinite", f"{side}/{field}/{bad}", side, field, bad)
        yield case("integrity", "missing_edge", 1, 2, None)
        yield case("integrity", "missing_count", 0, 5, None)
        yield case("integrity", "negative_delta", 1, 0, start[0] - 1)
        yield case("integrity", "nonmonotone", 1, 2, start[2] + mid - 1)
        yield case("integrity", "overflow_mismatch", 1, 4, end[4] - 1)
        yield case("integrity", "above_total", 1, 3, start[3] + total + 1)
        yield case("blind_spot", "no_overflow_both", "both", 4, None)


def server(env, pair):
    parsed = [env["parse_metrics"](text).get("itl") for text in pair]
    delta = env["hist_delta"](*parsed)
    if delta is None:
        return {"itl_gate_outcome": None}
    result = env["hist_itl_gate"](*delta, 10.0)
    result["itl_gate_outcome"] = result.pop("outcome")
    return result


def decide(env, gate, channel, gap, bound):
    # Other available measurements contradict the selected one to test priority.
    opposite = 20 if gap <= 10 else 5
    stats = dict(gate, completed=200, steady_n=200, completion_fraction=1.0,
                 achieved_qps=2, p99_ttft_ms=5, client_bound=bound,
                 p99_itl_per_token_ms=gap if channel == CHANNELS[0] else None,
                 p99_itl_ms=[opposite, gap, 0][CHANNELS.index(channel)],
                 p99_tpot_ms=gap if channel == CHANNELS[2] else opposite)
    stub = SimpleNamespace(_tested_rates={}, _probe_e2e_ms=None, _point_seq=0,
                           _probe_prompts=lambda *a: 200, _measure_rate_point=lambda *a, **kw: stats,
                           KEEP_UP_FRAC=.9, MAX_FAILURE_FRAC=.02, _min_steady=15,
                           ttft_threshold_ms=100, tpot_threshold_ms=10)
    passed = env["_test_rate"](stub, 2.0, None, None)[0]
    point = stub._tested_rates[2.0]
    assert passed == (point["verdict"] == "pass")
    return point["itl_slo_source"], point["verdict"]


def experiment(envs, emit=None):
    summary = collections.defaultdict(collections.Counter)
    digest = hashlib.sha256()
    seen = set()
    for index, mode, group, tag, pair in samples():
        assert pair not in seen
        seen.add(pair)
        old, new = [server(env, pair) for env in envs]
        counts = summary[group]
        counts["pairs"] += 1
        for label, gate in (("before", old), ("after", new)):
            counts[label + "_rejected"] += int(gate["itl_gate_outcome"] is None)
        if group in ("healthy", "blind_spot"):
            assert old == new and new["itl_gate_outcome"] == mode
        else:
            assert new["itl_gate_outcome"] is None
            if group == "integrity":
                assert old == new
        for channel in CHANNELS:
            for gap in GAPS:
                for bound in (False, True):
                    a, b = [decide(env, gate, channel, gap, bound)
                            for env, gate in zip(envs, (old, new))]
                    decisive = group in ("healthy", "blind_spot") and mode != "INDETERMINATE"
                    expected_source = "server" if decisive else channel
                    if group in ("healthy", "blind_spot") and not decisive:
                        expected_source += " (server indeterminate)"
                    ok = mode == "PASS" if decisive else gap <= 10
                    assert b == (expected_source, "inconclusive" if bound else "pass" if ok else "fail")
                    if group != "nonfinite":
                        assert a == b
                    counts["decisions"] += 1
                    counts["source_changed"] += int(a[0] != b[0])
                    counts["server_to_client"] += int(a[0] == "server" and b[0] != "server")
                    counts["pass_to_fail"] += int((a[1], b[1]) == ("pass", "fail"))
                    counts["fail_to_pass"] += int((a[1], b[1]) == ("fail", "pass"))
                    counts["after_" + b[1]] += 1
                    if bound:
                        assert a[1] == b[1] == "inconclusive"
                    row = [index, mode, group, tag, pair, old["itl_gate_outcome"],
                           new["itl_gate_outcome"], channel, gap, bound, a, b]
                    record = (json.dumps(row, separators=(",", ":")) + "\n").encode()
                    digest.update(record)
                    if emit is not None:
                        emit(record)
    return dict(groups=dict(summary), rows_sha256=digest.hexdigest(), unique_pairs=len(seen))


def main(paths):
    if not __debug__ or len(paths) != 3:
        raise SystemExit("Run without -O: python replay.py perf_method.py stress.py gbench.patch")
    envs = list(load(*paths))
    first = experiment(envs)
    assert first == experiment(envs)
    print(json.dumps(dict(os=platform.system(), python=platform.python_version(),
                          seed=SEED, revision=REV, repeats=2, **first), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
