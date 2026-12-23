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
                 prompt_len_mismatch=0, cache_reuse_suspect=[], spec_decode_active=False)
    fail = dict(point, request_rate_qps=2, verdict="fail", passed=False, p99_ttft_ms=1001)
    probe = dict(point, certification_probe=True, completed=1200, failed=0,
                 steady_n=1099, cohort_n=1099, request_rate_qps=1.3)
    upper = dict(probe, request_rate_qps=1.5, verdict="fail", passed=False, p99_ttft_ms=1001)
    result = dict(check.PROTOCOL, slo_met=True, model=meta["model"], format=meta["format"],
                  payload_seed=83, payload_salt="synthetic-A", methodology_components=check.COMPONENTS.copy(),
                  methodology_version=".".join(k + str(v) for k, v in sorted(check.COMPONENTS.items())),
                  sweep_points_all_reps=[copy.deepcopy([point, fail]) for _ in range(3)],
                  certification=dict(outcome="certified", mode="auto", budget_min=30, certified=True,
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
    print("SYNTHETIC ONLY | server + client fallback accepted |",
          len(tests), "invalid single runs held | 4 mismatched pairs held | altered file held")


if __name__ == "__main__":
    run()
