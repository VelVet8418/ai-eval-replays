"""Offline intake check for a narrow gbench stress pilot. No network or GPU calls."""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

REV = "e65c86906ed90825f182f5f43b2f4d5ba5f3837e"
COMPONENTS = dict(payload=3, schedule=2, gate=4, itl_metric=3, tpot_metric=2,
                  cache_telemetry=2, serving_transport=2, reporting=2)
PROTOCOL = dict(stress_test=True, multimodal=False, reps=3, workload_dataset="random",
                workload_input_length=128, workload_output_length=128,
                workload_prompt_source="synthetic_chat", num_client_procs_configured=1,
                ttft_threshold_ms=1000, itl_threshold_ms=100, keep_up_frac=0.9)
TEXT = ("gpu", "driver", "cuda", "server_build", "server_config_sha256",
        "model_revision", "tokenizer_revision", "precision", "client_build",
        "client_cpu", "network_path", "model", "format")
FIXED = dict(gbench_commit=REV, gpu_count=1, exclusive=True, speculative=False,
             tensor_parallel=1, qps_cap=32, warmup="native", certify_minutes=30)


def require(condition, why):
    if not condition:
        raise ValueError(why)


def number(value, name, zero=False):
    require(type(value) in (int, float) and math.isfinite(value)
            and (value >= 0 if zero else value > 0), name + " missing or out of range")
    return value


def fields(obj, wanted):
    for key, value in wanted.items():
        require(obj.get(key) == value and isinstance(obj[key], bool) == isinstance(value, bool),
                key + " differs from protocol")


def label(obj, key):
    x = obj.get(key)
    require(isinstance(x, str) and x.strip() and x.lower() not in ("unknown", "todo", "replace"),
            key + " missing")
    return x


def point(p, probe):
    q = number(p.get("request_rate_qps"), "request_rate_qps")
    require(q <= FIXED["qps_cap"], "rate exceeds cap")
    require(p.get("certification_probe") is probe, "probe classification")
    v = p.get("verdict")
    require(v in ("pass", "fail", "inconclusive") and p.get("passed") is (v == "pass"),
            "verdict and passed disagree")
    require(p.get("client_bound") is False and p.get("contaminated") is False
            and v != "inconclusive", "client-bound, contaminated or inconclusive")
    require(not p.get("spec_decode_active"), "speculative decoding")
    for key in ("cohort_n", "completed", "failed", "steady_n"):
        require(type(p.get(key)) is int and p[key] >= 0, key + " missing or invalid")
    total = p["completed"] + p["failed"]
    require(total > 0 and p["cohort_n"] == p["steady_n"] and p["cohort_n"] <= total,
            "invalid cohort or completion counts")
    cf = number(p.get("completion_fraction"), "completion_fraction", True)
    require(cf <= 1, "completion fraction above one")
    saturation = p.get("saturation")
    require(saturation in ("SATURATED", "NOT_DETECTED", "INDETERMINATE"), "saturation missing")
    # Retain overload failures with censored latency, never impute a missing percentile.
    if v == "fail":
        return q, v
    require(p["cohort_n"] >= (1099 if probe else 15), "short passing cohort")
    require(cf >= .90 and saturation != "SATURATED" and p["failed"] / total <= .02,
            "passing point violates completion, saturation or failure gate")
    require(number(p.get("p99_ttft_ms"), "P99 TTFT") <= 1000, "P99 TTFT above SLO")
    fields(p, {"itl_gated_limit_ms": 100})
    value = number(p.get("itl_gated_ms"), "gated ITL")
    require(value <= 100, "gated ITL above SLO")
    src = label(p, "itl_slo_source")
    gate = p["itl_gate_outcome"]
    if src == "server":
        require(gate == "PASS" and value == p.get("p99_itl_server_ms"), "server gate inconsistent")
        hist = p.get("itl_hist_delta_ms")
        require(isinstance(hist, dict) and "inf" in hist, "overflow count missing")
        prev = 0
        for edge, count in sorted(hist.items(), key=lambda kv: float(kv[0])):
            if edge != "inf":
                number(float(edge), "bucket edge", True)
            require(number(count, "bucket count", True) >= prev, "bucket count decreased")
            prev = count
        require(prev > 0, "empty histogram")
        first = min(float(k) for k, count in hist.items() if count >= .99 * prev)
        # perf_method._fmt_edge_ms rounds the histogram key but retains the full
        # numeric P99. Compare the exact key encoding, never a tolerance interval.
        encoded = f"{value:.0f}" if abs(value - round(value)) < 1e-6 else f"{value:g}"
        require(first == value or first == float(encoded),
                "P99 bucket does not match the gated value")
    else:
        require(gate in (None, "INDETERMINATE"), "client used despite a decisive server gate")
        suffix = " (server indeterminate)" if gate else ""
        require(src == "client_per_token" + suffix and value == p.get("p99_itl_per_token_ms"),
                "requires per-token client fallback")
    checked = p.get("prompt_len_checked")
    require(type(checked) is int and 0 < checked <= total, "invalid prompt length check count on pass")
    require(type(p.get("prompt_len_mismatch")) is int and p["prompt_len_mismatch"] == 0
            and p.get("cache_reuse_suspect") == [],
            "payload warning on pass")
    return q, v


def prefix_check(p, overhead):
    # The pinned text runner measures hits as a counter delta over the whole point.
    # Calibration is a signed token difference. Only the allowance is clamped to zero.
    sent = p.get("sent_n")
    require(type(sent) is int and 0 < sent <= p["completed"] + p["failed"],
            "invalid sent count on pass")
    hits = number(p.get("prefix_cache_hits"), "prefix cache hits", True)
    require(hits <= sent * max(0, overhead), "prefix hits above the template allowance")


def probe_verdicts(probes):
    # _certify_knee logs every attempt but keeps only the last point per rate.
    require(isinstance(probes, list) and probes, "missing certification probe history")
    latest = {}
    for probe in probes:
        rate = number(probe.get("rate"), "probe rate")
        verdict = probe.get("verdict")
        require(verdict in ("pass", "fail", "inconclusive"), "invalid probe verdict")
        latest[rate] = verdict
    return latest


def inspect(meta, result):
    if result.get("failed") or result.get("below_stress_floor"):
        raise ValueError("failed, contaminated or below stress floor")
    fields(meta, FIXED)
    fields(result, PROTOCOL)
    require(result.get("slo_met") is True, "no reported sustainable rate")
    require(meta.get("kind") in ("synthetic", "measured"), "kind required")
    label(meta, "run_id")
    for key in TEXT:
        label(meta, key)
    digest = meta["server_config_sha256"]
    require(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "server config digest")
    for key in ("vram_gib", "power_limit_w"):
        number(meta.get(key), key)
    fields(result, {"model": meta["model"], "format": meta["format"]})
    require(result.get("campaign") is None, "unexpected campaign")
    require(result["methodology_components"] == COMPONENTS, "methodology mismatch")
    stamp = ".".join(k + str(v) for k, v in sorted(COMPONENTS.items()))
    fields(result, dict(methodology_version=stamp))
    reps = result["sweep_points_all_reps"]
    require(isinstance(reps, list) and len(reps) == 3 and all(reps), "three nonempty sweeps required")
    brackets = result["brackets"]["brackets"]
    require(isinstance(brackets, list) and len(brackets) == len(reps), "missing sweep brackets")
    overhead = result.get("prompt_overhead_tokens")
    require(type(overhead) is int, "missing prompt overhead calibration")
    cert = result["certification"]
    require(cert.get("outcome") == "certified" and cert.get("certified") is True
            and result.get("max_sustainable_qps_certified") is True, "uncertified or refuted")
    fields(cert, dict(mode="auto", budget_min=30, n_per_probe=1099))
    low, high = cert["interval"]
    require(high is not None and not cert.get("censored_at_cap"), "censored lower bound")
    low = number(low, "certification lower")
    high = number(high, "certification upper")
    require(1 < high / low <= 1.19 + 1e-9, "unresolved certification interval")
    require(low == cert["value"] == result["max_sustainable_qps"], "headline differs from certified pass")
    sources = Counter()
    for index, series in enumerate([*reps, result["certification_points"]]):
        require(isinstance(series, list) and series, "empty point series")
        checked = {}
        for item in series:
            rate, verdict = point(item, index == 3)
            require(rate not in checked, "duplicate point within series")
            checked[rate] = verdict
            if verdict == "pass":
                prefix_check(item, overhead)
                sources[item["itl_slo_source"]] += 1
        require("pass" in checked.values(), "a repeat has no passing point")
        if index < 3:
            require("fail" in checked.values(), "unbounded sweep")
            lower = max(q for q, v in checked.items() if v == "pass")
            upper = min(q for q, v in checked.items() if v == "fail")
            require(lower < upper, "sweep pass at or above a failure")
            fields(brackets[index], {"pass": lower, "fail": upper})
        else:
            require(probe_verdicts(cert.get("probes")) == checked,
                    "certification history differs from final points")
            require(checked.get(low) == "pass" and checked.get(high) == "fail",
                    "both certification endpoints need observed verdicts")
    seed = result["payload_seed"]
    require(type(seed) is int and seed == 83, "payload seed must be 83")
    label(result, "payload_salt")
    return {"kind": meta["kind"], "run_id": meta["run_id"], "sweeps": len(reps),
            "passing_point_sources": dict(sources), "status": "reviewable"}


def compare(pairs):
    reports = [inspect(*p) for p in pairs]
    first_meta, first_result = pairs[0]
    for meta, result in pairs[1:]:
        fields(meta, {k: first_meta[k] for k in (*TEXT, "vram_gib", "power_limit_w", "kind")})
        fields(result, {"payload_seed": first_result["payload_seed"]})
    for field, values in (("run_id", [m["run_id"] for m, _ in pairs]),
                          ("payload_salt", [r["payload_salt"] for _, r in pairs])):
        require(len(values) == len(set(values)), "reused " + field)
    return reports


def load(sidecar, path):
    raw = Path(path).read_bytes()
    meta = json.loads(Path(sidecar).read_bytes())
    require(meta["result_sha256"] == hashlib.sha256(raw).hexdigest(), "result digest mismatch")
    return meta, json.loads(raw)


if __name__ == "__main__":
    if len(sys.argv) < 3 or len(sys.argv) % 2 != 1:
        raise SystemExit("python check.py metadata.json stress.json [metadata2.json stress2.json ...]")
    try:
        print(json.dumps(compare([load(*p) for p in zip(sys.argv[1::2], sys.argv[2::2])]), indent=2))
    except (KeyError, TypeError, ValueError, AttributeError, OSError, OverflowError) as error:
        print("HOLD for review:", error, file=sys.stderr)
        raise SystemExit(1)
