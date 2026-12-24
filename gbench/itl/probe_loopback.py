# -*- coding: utf-8 -*-
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Run inside gbench tests/ via pytest -q -s tests/probe_loopback.py."""
import json
import math
import os

from perf_http_stub import StubServer
from test_stress import _fake_attempts
from gbench.core.config import BenchmarkConfig
from gbench.runners.stress import StressTestRunner


def test_loopback(monkeypatch):
    """Exercise the HTTP sampler, cohort selection and rate gate with scripted observations."""
    variant = os.environ.get("GBENCH_ITL_VARIANT")
    if variant not in ("baseline", "candidate"):
        raise ValueError("Set GBENCH_ITL_VARIANT to baseline or candidate.")
    stub = StubServer()
    cfg = BenchmarkConfig()
    cfg.remote_endpoint = stub.start()
    try:
        for fast, gap in ((99, 40.0), (98, 5.0)):
            for malformed in (False, True):
                runner = StressTestRunner(cfg, tpot_threshold_ms=10)
                _fake_attempts(runner, [0.5], monkeypatch)
                attempt = runner._run_attempt(None, None, 2.0, 100, 0)
                for rec in attempt["records"]:
                    rec["itls"] = [gap]
                stub.itl_buckets[:] = [0.0] * len(stub.itl_buckets)
                stub.itl_count = 0.0
                before = runner._metrics_snapshot()
                for i in range(100):
                    stub._observe_itl(0.010 if i < fast else 0.040)
                if malformed:
                    stub.itl_buckets[-1] = float("nan")
                after = runner._metrics_snapshot()
                assert before["itl"][1] == 0 and after["itl"][1] == 100
                assert before["itl"][0][math.inf] == 0
                assert after["itl"][0][0.01] == fast
                overflow = after["itl"][0][math.inf]
                if malformed:
                    assert math.isnan(overflow)
                else:
                    assert overflow == 100
                snaps = [(1000.5, 1000.5, before), (1050.0, 1050.0, after)]
                cohort = runner._cohort_metrics(attempt["records"], 2.0, attempt["t0"],
                                                attempt["offsets"], snaps, [])
                monkeypatch.setattr(runner, "_measure_rate_point", lambda *a, **kw: cohort)
                passed, *_ = runner._test_rate(2.0, None, None)
                point = runner._tested_rates[2.0]
                record = dict(fast=fast, gap_ms=gap, malformed=malformed, source=point["itl_slo_source"],
                              verdict=point["verdict"], server=cohort["itl_gate_outcome"])
                print("PROBE", json.dumps(record, sort_keys=True))
                # Expected outcomes are determined by the fixture and the requested version.
                fallback = malformed and variant == "candidate"
                expected_gate = None if fallback else ("PASS" if fast == 99 else "FAIL")
                expected_pass = gap <= 10 if fallback else fast == 99
                assert record["server"] == expected_gate
                assert record["source"] == ("client_inter_chunk" if fallback else "server")
                assert record["verdict"] == ("pass" if expected_pass else "fail")
                assert passed == expected_pass
                assert point["itl_gated_ms"] == (gap if fallback else (10.0 if fast == 99 else 40.0))
    finally:
        stub.stop()
