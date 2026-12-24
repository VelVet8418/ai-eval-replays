"""Independently check the archived gbench loopback runs using the standard library."""
import gzip
import hashlib
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PATCHES = {
    "pilot": "541d5e84764953a618d5a95babedb3cbb4a997286c325a9b9d0c18d94cf30d50",
    "hardened": "aacc7e35dd9c015b19df789d180ed3e4bbbc5354c3757f5145920050e8d120cc",
    "final": "1c7bd283b9a0c6c00b6c9a675d24c7788a65ca3aa756008c74e3fada17b5ddd8",
}
# Pilot retained just the last five diagnostics. Its divisor location was truncated.
FAILURE_LINES = {
    "pilot": {"divisor": None, "bucket": 258},
    "hardened": {"divisor": 248, "bucket": 261, "zero": 246, "drop": 244},
    "final": {"divisor": 251, "bucket": 264, "zero": 248, "drop": 246},
}
CONTROL = ("base", "itl")
A = "stub-clock"
B = "itl+stub-clock"
TRACE = ["base", A, B, "itl", "itl", B, A, "base", A + "+spec", B + "+spec"]
PAIRED = [A, B, B + "+spec", A + "+spec"]
VERSIONS = {"Windows": "3.12.4 9.2.0 2.5.5 3.14.5", "Linux": "3.12.4 8.2.1 2.5.5 3.14.5"}
COMMON = {"key", "wall", "exit", "summary", "details", "packages"}
METRICS = {
    "completed", "failed", "sent_n", "p99_itl_ms", "p99_itl_per_token_ms",
    "p99_itl_server_bucket", "p99_itl_server_ms", "tokens_per_engine_step", "itl_gate_outcome",
}
TEST = "test_stress_point_end_to_end_against_the_stub"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def p99(values):
    """Linear interpolation at the 99th percentile, with an integer rank numerator."""
    data = sorted(values)
    left, remainder = divmod((len(data) - 1) * 99, 100)
    right = left + bool(remainder)
    return (data[left] * (100 - remainder) + data[right] * remainder) / 100


def paired_metrics(row):
    matrix = row["client_ms"]
    require(type(matrix) is list and 0 < len(matrix) <= 300, "client cohort")
    require(all(type(rec) is list and len(rec) == 8 for rec in matrix), "eight gaps per client")
    gaps = [g for rec in matrix for g in rec]
    require(all(number(g) and g >= 0 for g in gaps), "invalid client gap")
    chunk = p99(gaps)
    token = p99([g / 4 for g in gaps for _ in range(4)])
    require(chunk > 0 and token > 0, "zero P99")
    for key, expected in (("p99_itl_ms", chunk), ("p99_itl_per_token_ms", token)):
        require(math.isclose(row["metric"][key], expected, rel_tol=1e-10, abs_tol=1e-12), key)
    return len(matrix), token, abs(token - chunk / 4)


def check_metric(row):
    delays = row["delay_ns"]
    require(type(delays) is list and len(delays) == 300 * 8, "server delay count")
    require(all(type(d) is int and d > 0 for d in delays), "invalid delay")
    spec = row["key"].endswith("+spec")
    require(row["spec"] is spec, "spec flag")
    metric = row["metric"]
    require(set(metric) == METRICS, "metric fields")
    for k, v in (("completed", 300), ("sent_n", 300), ("failed", 0)):
        require(type(metric[k]) is int and metric[k] == v, k)
    require(metric["itl_gate_outcome"] == "PASS", "gate")
    steps = 1 if spec else 4
    step_ms = 8 / steps
    edges = (0, 1, 5, 10)
    lower, upper = next((a, b) for a, b in zip(edges, edges[1:]) if a < step_ms <= b)
    require(metric["p99_itl_server_bucket"] == f"({lower},{upper}]ms", "server bucket")
    require(metric["p99_itl_server_ms"] == upper, "bucket upper edge")
    tokens = metric["tokens_per_engine_step"]
    require(number(tokens) and abs(tokens - 4 / steps) <= 0.02 * (4 / steps), "engine-step tokens")
    chunk, token = metric["p99_itl_ms"], metric["p99_itl_per_token_ms"]
    require(number(chunk) and number(token) and chunk > 0 and token > 0, "positive P99")
    if row["key"] in CONTROL:
        require(token < chunk / 2, "control chunk bound")
        return not (lower * 0.8 <= token <= upper * 1.25)
    return False


def failure_details(row, location):
    details = row["details"]
    actual = [x for x in details if x.startswith("tests/")]
    expected = [] if location is None else [f"tests/test_perf_stubs.py:{location}: in {TEST}"]
    require(actual == expected, f"failure site {expected}")
    return "\n".join(details)


def mutation(row, stage):
    kind = row["key"].split("+")[-1]
    details = failure_details(row, FAILURE_LINES[stage][kind])
    if kind == "divisor":
        values = re.search(r"E   assert ([0-9.e+-]+) == ([0-9.e+-]+) ", details)
        require(values, "missing divisor comparison")
        actual, wanted = map(float, values.groups())
        require(actual > 0 and math.isclose(actual, wanted * 4 / 5, rel_tol=1e-10), "wrong divisor")
        if stage == "pilot":
            require(f"Obtained: {actual}" in details and f"Expected: {wanted}" in details, "pilot comparison")
    elif kind == "bucket":
        require("('(0,1]ms', 1.0) == ('(1,5]ms', 5.0)" in details, "bucket mutation")
    elif kind == "zero":
        require("assert 0.0 > 0" in details, "zero mutation")
    # The exporter removes the dropped-row dump. The retained location identifies the length check.


def verify_host(stage, host, runs):
    schedule = {
        "trace": TRACE, "paired": PAIRED, "extended": [A, B],
        "mutation": [A + "+" + key for key in FAILURE_LINES[stage]],
    }
    require(set(runs) == set(schedule), "missing series")
    failed = dict.fromkeys(CONTROL, 0)
    waits, paired, controls, patched = [], [], [], []
    for mode, keys in schedule.items():
        require([r["key"] for r in runs[mode]] == keys, mode + " schedule")
        for index, row in enumerate(runs[mode]):
            try:
                fields = set(COMMON)
                if mode in ("trace", "paired"):
                    fields.update(("metric", "delay_ns", "spec"))
                if mode == "paired":
                    fields.add("client_ms")
                require(set(row) == fields, "fields")
                require(row["packages"] == VERSIONS[host], "versions")
                require(number(row["wall"]) and row["wall"] > 0, "wall time")
                require(type(row["details"]) is list and all(type(s) is str for s in row["details"]), "diagnostics")
                fail = mode == "mutation"
                if mode in ("trace", "paired"):
                    fail = check_metric(row)
                    waits.extend(row["delay_ns"])
                    if mode == "paired":
                        paired.append(paired_metrics(row))
                    elif row["key"] in CONTROL:
                        token = row["metric"]["p99_itl_per_token_ms"]
                        controls.append(token)
                        failed[row["key"]] += fail
                        if fail:
                            details = failure_details(row, 255)
                            require(str(token) in details and "assert " in details, "control comparison")
                            if token < 0.8:
                                require("(1.0 * 0.8) <=" in details, "control lower bound")
                    else:
                        patched.append(row["metric"]["p99_itl_per_token_ms"])
                elif mode == "mutation":
                    mutation(row, stage)
                require(type(row["exit"]) is int and row["exit"] == int(fail), "exit")
                if not fail:
                    require(row["details"] == [], "unexpected failure details")
                expected = "76 passed, 1 skipped" if mode == "extended" else ("1 failed" if fail else "1 passed")
                require(re.fullmatch(re.escape(expected) + r" in \d+(\.\d+)?s", row["summary"]), "pytest summary")
            except (KeyError, ValueError, TypeError) as error:
                raise ValueError(f"{stage}/{host}/{mode}[{index}] {row['key']}: {error}") from error
    print(
        f"{stage:8} {host:7} | control failures base={failed['base']}/2 itl={failed['itl']}/2 "
        f"range={min(controls):.6f}..{max(controls):.6f}ms | patched trace={len(patched)}/6 "
        f"paired={len(paired)}/4 rows={','.join(str(p[0]) for p in paired)} "
        f"token P99={','.join(f'{p[1]:.6f}' for p in paired)}ms "
        f"max_abs_delta_vs_chunk_over_4={max(p[2] for p in paired):.9g}ms | "
        f"waits<3.2ms={sum(v < 3_200_000 for v in waits)}/{len(waits)} "
        f"wait P99={p99(waits) / 1e6:.6f}ms | mutations={len(schedule['mutation'])} caught "
        "extended=2x(76 passed,1 skipped)"
    )


def verify_stage(stage, record):
    require(set(record) == {"patch", *VERSIONS}, stage + " platforms")
    require(record["patch"] == PATCHES[stage], stage + " patch")
    for host in VERSIONS:
        verify_host(stage, host, record[host])


def main():
    require(hashlib.sha256((HERE / "stub-clock.patch").read_bytes()).hexdigest() == PATCHES["final"],
            "final patch bytes")
    archive = gzip.decompress((HERE / "observations.json.gz").read_bytes())
    require(hashlib.sha256(archive).hexdigest() ==
            "81271c92b7dc863bc4e0e77c3e0fcef29235e204cd325a194e0ab86ba3ac1ac2", "observation bytes")
    data = json.loads(archive)
    require(set(data) == set(PATCHES), "expected pilot, hardened and final")
    for stage in PATCHES:
        verify_stage(stage, data[stage])
    print("OK: 84 timed tests, 25200 completed requests, 201600 server waits, 24 paired cohorts")


if __name__ == "__main__":
    main()
