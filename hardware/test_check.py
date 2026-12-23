"""Purely synthetic contract checks. No hardware measurements or rate estimates."""
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check


def synthetic():
    meta = dict.fromkeys(check.TEXT, "synthetic")
    meta.update(check.FIXED, kind="synthetic", run_id="fake-A", vram_gib=1,
                power_limit_w=1, server_config_sha256="0" * 64)
    # Arbitrary fixture labels. Neither host nor point represents a device.
    point = dict(request_rate_qps=1, certification_probe=False, passed=True, verdict="pass",
                 cohort_n=100, steady_n=100, completed=98, failed=2, completion_fraction=.90,
                 saturation="NOT_DETECTED", contaminated=False, client_bound=False,
                 p99_ttft_ms=1000, itl_gated_ms=100, itl_gated_limit_ms=100,
                 itl_slo_source="server", itl_gate_outcome="PASS", p99_itl_server_ms=100,
                 itl_hist_delta_ms={"10": 40, "100": 99, "inf": 100},
                 sent_n=100, prompt_len_checked=98, prefix_cache_hits=0.0,
                 prompt_len_mismatch=0, cache_reuse_suspect=[], spec_decode_active=False)
    fail = dict(point, request_rate_qps=2, verdict="fail", passed=False, p99_ttft_ms=1001)
    probe = dict(point, certification_probe=True, completed=1200, failed=0,
                 sent_n=1200, prompt_len_checked=1200, steady_n=1099, cohort_n=1099, request_rate_qps=1.3)
    upper = dict(probe, request_rate_qps=1.5, verdict="fail", passed=False, p99_ttft_ms=1001)
    result = dict(check.PROTOCOL, slo_met=True, model=meta["model"], format=meta["format"],
                  payload_seed=83, payload_salt="synthetic-A", methodology_components=check.COMPONENTS.copy(),
                  methodology_version=".".join(k + str(v) for k, v in sorted(check.COMPONENTS.items())),
                  prompt_overhead_tokens=5,
                  brackets={"brackets": [{"pass": 1, "fail": 2} for _ in range(3)]},
                  sweep_points_all_reps=[copy.deepcopy([point, fail]) for _ in range(3)],
                  certification=dict(outcome="certified", mode="auto", budget_min=30, certified=True,
                                     probes=[dict(rate=1.5, verdict="fail"),
                                             dict(rate=1.3, verdict="pass")],
                                     n_per_probe=1099, value=1.3, interval=[1.3, 1.5]),
                  max_sustainable_qps_certified=True, max_sustainable_qps=1.3,
                  certification_points=[probe, upper])
    return meta, result


def hold(fn):
    try:
        fn()
    except (ValueError, KeyError):
        return
    raise AssertionError("invalid input admitted")


def evidence_checks():
    # Rates in this fixture are arbitrary. The history is chronological, the points sorted.
    m, r = synthetic()
    b, s = synthetic()
    b["run_id"] = "fake-B"
    s["payload_salt"] = "synthetic-B"
    r["payload_seed"] = s["payload_seed"] = 84
    hold(lambda: check.compare([(m, r), (b, s)]))

    m, r = synthetic()
    r["certification"]["probes"].insert(1, dict(rate=1.3, verdict="inconclusive"))
    # A final pass after a retry and a different bracket in one repeat are allowed.
    r["sweep_points_all_reps"][0][1]["request_rate_qps"] = 1
    r["sweep_points_all_reps"][0][0]["request_rate_qps"] = .5
    r["brackets"]["brackets"][0] = {"pass": .5, "fail": 1}
    r["certification_points"][0].update(prefix_cache_hits=6000.0, prompt_len_checked=1)
    r["certification_points"][1].update(prefix_cache_hits=None, prompt_len_checked=0,
                                         prompt_len_mismatch=None, cache_reuse_suspect=None)
    check.inspect(m, r)
    m, r = synthetic()
    r["prompt_overhead_tokens"] = -1
    check.inspect(m, r)

    cases = [
        ("sweep", {"request_rate_qps": 3}),
        ("bracket", {"fail": 3}),
        ("run", {"brackets": {"brackets": []}}),
        ("history", {"verdict": "fail"}),
        ("cert", {"probes": []}),
        ("cert", {"probes": [dict(rate=1.3, verdict="pass")]}),
        ("run", {"prompt_overhead_tokens": None}),
        ("run", {"prompt_overhead_tokens": True}),
        ("pass", {"prompt_len_checked": 0}),
        ("pass", {"prompt_len_checked": True}),
        ("pass", {"prompt_len_checked": 1201}),
        ("pass", {"prompt_len_mismatch": False}),
        ("pass", {"prefix_cache_hits": None}),
        ("pass", {"prefix_cache_hits": -1.0}),
        ("pass", {"prefix_cache_hits": float("nan")}),
        ("pass", {"prefix_cache_hits": 6001.0}),
        ("pass", {"sent_n": 1201}),
        ("pass", {"sent_n": None}),
    ]
    for key, update in cases:
        m, r = synthetic()
        targets = {"sweep": r["sweep_points_all_reps"][0][0],
                   "bracket": r["brackets"]["brackets"][0],
                   "history": r["certification"]["probes"][1],
                   "cert": r["certification"], "pass": r["certification_points"][0], "run": r}
        targets[key].update(update)
        hold(lambda: check.inspect(m, r))
    print("SYNTHETIC ONLY | retry and calibration controls accepted |",
          len(cases), "inconsistent runs held | matching off-protocol seeds held")


def bucket_key_checks():
    # gbench stores formatted millisecond keys separately from numeric upper edges.
    for value, key, neighbor in [(12.3456789, "12.3457", "12.3456"),
                                 (1.0000008, "1", "1.00001"),
                                 (0.123456789, "0.123457", "0.123458")]:
        m, r = synthetic()
        point = r["certification_points"][0]
        point.update(itl_gated_ms=value, p99_itl_server_ms=value,
                     itl_hist_delta_ms={key: 99, "inf": 100})
        check.inspect(m, r)
        point["itl_hist_delta_ms"] = {neighbor: 99, "inf": 100}
        hold(lambda: check.inspect(m, r))
    print("SYNTHETIC ONLY | 3 formatted bucket keys accepted | 3 neighboring keys held")


def run():
    a, r = synthetic()
    b, s = synthetic()
    b["run_id"] = "fake-B"
    s["payload_salt"] = "synthetic-B"
    s["certification_points"][0].update(itl_slo_source="client_per_token",
        itl_gate_outcome=None, p99_itl_per_token_ms=100, itl_hist_delta_ms=None, p99_itl_server_ms=None)
    check.compare([(a, r), (b, s)])
    tests = [
        ("run", {"failed": True}), ("run", {"below_stress_floor": True}),
        ("run", {"methodology_version": "changed"}), ("run", {"reps": 2}),
        ("run", {"sweep_points_all_reps": [[], [], []]}), ("run", {"workload_output_length": 256}),
        ("run", {"max_sustainable_qps_certified": False}), ("run", {"max_sustainable_qps": 1.2}),
        ("cert", {"interval": [1.3, None]}), ("cert", {"interval": [1.3, 2]}),
        ("cert", {"outcome": "refuted"}), ("cert", {"outcome": "unverified"}),
        ("point", {"cohort_n": 1098, "steady_n": 1098}), ("point", {"client_bound": True}),
        ("point", {"p99_ttft_ms": 1001}), ("point", {"p99_ttft_ms": None}),
        ("point", {"itl_gated_ms": 101}), ("point", {"itl_gated_ms": float("nan")}),
        ("point", {"itl_hist_delta_ms": {"100": 99, "inf": float("nan")}}),
        ("point", {"itl_hist_delta_ms": {"100": 99}}),
        ("point", {"itl_hist_delta_ms": {"10": 99, "100": 99, "inf": 100}}),
        ("point", {"completion_fraction": .89}), ("point", {"contaminated": None}),
        ("point", {"contaminated": True}), ("point", {"failed": 50}),
        ("point", {"cache_reuse_suspect": ["prefix"]}), ("point", {"saturation": "SATURATED"}),
        ("point", {"spec_decode_active": True}), ("point", {"verdict": "inconclusive", "passed": False}),
        ("point", {"itl_slo_source": "client_inter_chunk"}),
        ("meta", {"gpu": ""}), ("meta", {"exclusive": False}), ("meta", {"gpu_count": 2}),
    ]
    for where, update in tests:
        m, d = synthetic()
        target = {"run": d, "cert": d["certification"], "point": d["certification_points"][0], "meta": m}
        target[where].update(update)
        hold(lambda: check.inspect(m, d))
    for mismatch in (dict(driver="changed"), dict(run_id=a["run_id"]), dict(kind="measured")):
        hold(lambda: check.compare([(a, r), (dict(b, **mismatch), s)]))
    hold(lambda: check.compare([(a, r), (b, dict(s, payload_salt=r["payload_salt"]))]))
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        raw, side = Path(tmp) / "result.json", Path(tmp) / "meta.json"
        raw.write_bytes(json.dumps(r).encode())
        a["result_sha256"] = hashlib.sha256(raw.read_bytes()).hexdigest()
        side.write_bytes(json.dumps(a).encode())
        check.inspect(*check.load(side, raw))
        raw.write_bytes(b"{}")
        hold(lambda: check.load(side, raw))
    evidence_checks()
    bucket_key_checks()
    print("SYNTHETIC ONLY | server + client fallback accepted |",
          len(tests), "invalid single runs held | 4 mismatched pairs held | altered file held")


if __name__ == "__main__":
    run()
