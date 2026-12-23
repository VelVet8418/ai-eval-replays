"""Offline contract replay with selected functions from a pinned gbench source tree."""
import argparse
import ast
import hashlib
import json
import logging
import math
from pathlib import Path
import sys
import tempfile
import textwrap
from types import SimpleNamespace as NS

REV = "e65c86906ed90825f182f5f43b2f4d5ba5f3837e"


PINS = {
    "analysis/statistics": "68900c8b53db115dd70a2d864380459abbb914cd11dcb4a6b51a737c9a82a98c",
    "analysis/perf_method": "e16dfacd7a3adc5746082e9bf83c9fd145d8ed76ad3a5e143e544ddb1bad1823",
    "analysis/perf_sweep": "c24276ddb2767a05bafa90e5a158a5cd91b390a246e76f9fe8754915da223a32",
    "analysis/perf_load": "678be3899af5d9be9b171fee66743deee7d35cae05fcf65c03daf694d298fc70",
    "runners/stress": "f1e4bba0ba67b5793d0d5edcf6badb6c67c0835ee97062515167415ac0adb612"
}


def functions(repo):
    ns = dict(math=math, np=NS(ceil=math.ceil), logger=logging.getLogger("synthetic"), time=NS(time=lambda: 0),
              _knee_stats=lambda knees: {"reps": len(knees)})
    def read(path):
        raw = (repo / "gbench" / (path + ".py")).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != PINS[path]:
            raise ValueError("Unexpected source contents for " + path)
        return raw.decode("utf8")
    def load(path, names):
        source = read(path)
        tree = ast.parse(source)
        selected = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in names.split():
                if node.name == "_certify_n":
                    # tail_validity was loaded separately from the same commit.
                    node.body = [n for n in node.body if not isinstance(n, ast.ImportFrom)]
                selected.append(node)
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.col_offset in (0, 4):
                target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0]
                if isinstance(target, ast.Name) and target.id in names.split():
                    selected.append(node)
        exec("from __future__ import annotations\n" + "\n".join(map(ast.unparse, selected)), ns)
        assert set(names.split()) <= ns.keys()
        return source

    load("analysis/statistics", "tail_validity")
    load("analysis/perf_method", "METHODOLOGY_COMPONENTS PILLAR_COMPONENTS methodology_record "
         "hist_delta hist_quantile_bucket _fmt_edge_ms bucket_label hist_itl_gate counter_delta bucket_index")
    load("analysis/perf_sweep", "GRID_STEP summarize_brackets drain_gap_s")
    load("analysis/perf_load", "request_count SATURATED NOT_DETECTED QG_ALPHA QG_BATCHES QG_MATERIAL_SLOPE")
    methods = ("_payload_checks _payload_record _payload_rollup _test_rate _point _point_verdict "
               "_sweep_once _sweep_start_qps _min_down_qps _certify_knee _certify_n _probe_prompts "
               "_probe_cost_min _prompt_cap")
    constants = ("MIN_DOWN_QPS KEEP_UP_FRAC MAX_FAILURE_FRAC MEASURE_ARRIVAL_S CERTIFY_PERCENTILE "
                 "CERTIFY_STOP_RATIO CLIENT_SENT_FRAC CLIENT_LAG_SLOPE_MS_PER_S CLIENT_LAG_P99_MS "
                 "CLIENT_LAG_P99_SLO_FRAC MIN_STEADY MIN_PROMPTS")
    src = load("runners/stress", methods + " " + constants + " _sig certify_settings")
    # Run only the sweep-to-report section. Exclude startup, persistence and cleanup.
    report = src[src.index("            reps = max(1, self._reps)"):src.index("            # Save result", src.index("            reps = max(1, self._reps)"))]
    exec("def aggregate(self, model, format, multimodal=False):\n" +
         textwrap.indent(textwrap.dedent(report), "    ") + "    return final_result", ns)
    attrs = {k: ns[k] for k in (methods + " " + constants).split()}
    return type("Replay", (), attrs), ns


def make_result(cls, ns, tag, edge):
    r = cls()
    r.__dict__.update(config=NS(remote_endpoint=True, stress_certify="auto", stress_certify_budget=30),
        _reps=3, _num_client_procs=1, _min_steady=r.MIN_STEADY, _min_prompts=r.MIN_PROMPTS,
        initial_qps=4, max_qps=32, _probe_e2e_ms=None, _multimodal=False, _tokenizer=object(),
        _point_log=[], _prompt_overhead=5 if tag == "A" else -1, _prompt_reuse=False,
        _payloads=NS(record=lambda: dict(payload_seed=83, payload_salt="sample-" + tag)),
        _request_extras=lambda *args: {}, _real_dataset=lambda: False, _ensure_drained=lambda: None,
        _workload_shape=lambda: ("random", 128, 128), _serving_runner=NS(_stamp_server=lambda *args: None),
        ttft_threshold_ms=1000, tpot_threshold_ms=100)
    retry = True

    def measure(model, fmt, q, n, min_n=None):
        nonlocal retry
        records = [dict(idx=i, send=i, prompt_tokens=128 + r._prompt_overhead) for i in range(n)]
        hits = n * max(0, r._prompt_overhead)
        payload = r._payload_checks(records, [{"planned": 128}] * n,
                                    {"prefix_cache_hits": 0}, {"prefix_cache_hits": hits})
        buckets = {.01: 50, edge: 99, math.inf: 100}
        delta = ns["hist_delta"]((dict.fromkeys(buckets, 0), 0), (buckets, 100))
        gate = ns["hist_itl_gate"](*delta, 100)
        gate["itl_gate_outcome"] = gate.pop("outcome")
        short = retry and min_n and q < 5.3
        if short:
            retry = False
        cohort = min_n - 1 if short else n - 5
        return dict(payload, **gate, sent_n=n, completed=n, failed=0, steady_n=cohort,
                    cohort_n=cohort, p99_ttft_ms=1000 if q < 5.3 else 1001, p99_itl_per_token_ms=40,
                    contaminated=False, client_bound=False, completion_fraction=.99,
                    spec_decode_active=False, saturation=ns["NOT_DETECTED"])

    r._measure_rate_point = measure
    result = ns["aggregate"](r, NS(short_name="synthetic"), NS(value="synthetic"))
    probes = result["certification"]["probes"]
    assert [p["verdict"] for p in probes] == ["fail", "inconclusive", "pass"]
    assert len(result["certification_points"]) == 2 and len(result["sweep_points_all_reps"]) == 3
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gbench", type=Path)
    parser.add_argument("hardware", type=Path)
    parser.add_argument("--require-formatted", action="store_true",
                        help="also require acceptance of the high-precision histogram case")
    args = parser.parse_args()
    sys.path.insert(0, str(args.hardware.resolve()))
    import check
    assert check.REV == REV
    cls, ns = functions(args.gbench)
    print("SYNTHETIC ONLY | pinned native aggregation | no server or GPU")
    with tempfile.TemporaryDirectory() as tmp:
        pairs = []
        for tag, edge in (("A", .1), ("B", .125), ("C", .0123456789)):
            result = make_result(cls, ns, tag, edge)
            point = result["certification_points"][0]
            assert point["verdict"] == "pass"
            kind = "client_per_token (server indeterminate)" if tag == "B" else "server"
            assert point["itl_slo_source"] == kind
            if tag == "C":
                assert "12.3457" in point["itl_hist_delta_ms"]
                assert point["p99_itl_server_ms"] == edge * 1000
            raw = json.dumps(result, allow_nan=False).encode()
            meta = dict.fromkeys(check.TEXT, "synthetic")
            meta.update(check.FIXED, kind="synthetic", run_id="fake-" + tag, vram_gib=1,
                        power_limit_w=1, server_config_sha256="0" * 64,
                        result_sha256=hashlib.sha256(raw).hexdigest())
            side, data = Path(tmp) / (tag + ".meta.json"), Path(tmp) / (tag + ".json")
            side.write_text(json.dumps(meta), encoding="utf8")
            data.write_bytes(raw)
            pair = check.load(side, data)
            try:
                report = check.inspect(*pair)
                assert report["passing_point_sources"] == {kind: 4}
                print(tag, report)
            except ValueError as exc:
                if (tag != "C" or args.require_formatted
                        or str(exc) != "P99 bucket does not match the gated value"):
                    raise
                print(tag, "HOLD", exc)
                continue
            pairs.append(pair)
        print("paired reports", len(check.compare(pairs[:2])))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main()
