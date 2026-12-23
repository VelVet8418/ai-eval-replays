"""Replay the certification budget only. All timings and verdicts are synthetic.

Pass --source /path/to/gbench to compare with the hash-pinned search.
Without it, use Python 3.10+ to check every row from the explicit schedule.
"""
import argparse
from collections import Counter
import csv
import io
import itertools
import json
import math
from pathlib import Path
import runpy
from types import SimpleNamespace as NS

HERE = Path(__file__).resolve().parent
OUT = HERE / "budget.csv"
KEYS = ("lo_qps", "threshold_eighths", "latency_s", "retry_first", "elapsed_factor", "budget_min")
GRID = ((.25, .5, 1, 2, 4, 8, 16), (1, 3, 5, 7), (.25, 1, 4), (0, 1), (1, 1.1, 1.5), (15, 30, 60))


def estimate(q, latency):
    # On this domain 60q and the 1,099-cohort allowance dominate the small
    # startup and warm-up terms. The pre-probe drain assumption is 2 seconds.
    n = max(round(60 * q), 1373 + int(q * latency))
    return n, (n / q + 3 * latency + 2) / 60


def planned(lo, eighths, latency, retry_first, factor, budget):
    # In a consistent 2:1 bracket, two rounded geometric midpoints are enough
    # for these seven starting rates. If neither passes, recheck the sweep pass.
    mid = float(format(lo * math.sqrt(2), ".4g"))
    upper_half = eighths >= 5
    next_rate = float(format(math.sqrt(mid * lo * (2 if upper_half else 1)), ".4g"))
    queue = [(mid, "pass" if upper_half else "fail"),
             (next_rate, "pass" if eighths in (3, 7) else "fail")]
    if eighths == 1:
        queue.append((float(lo), "pass"))
    if retry_first:
        queue.insert(0, (mid, "inconclusive"))
    probes, elapsed = [], 0.0
    for q, status in queue:
        _, cost = estimate(q, latency)
        if elapsed + cost > budget:
            break
        probes.append((q, status))
        elapsed += factor * cost
    return probes, elapsed


def native(pair, lo, eighths, latency, retry_first, factor, budget):
    cls, ns = pair
    r = cls()
    now = 0.0
    ns["time"] = NS(time=lambda: now)
    r.config = NS(stress_certify="auto", stress_certify_budget=budget)
    r.max_qps = 32
    r._min_prompts, r._min_steady = r.MIN_PROMPTS, r.MIN_STEADY
    r._probe_e2e_ms = 1000 * latency
    threshold = lo * 2**(eighths / 8)
    calls = []

    def measure(q, model, fmt, min_n=None, cache=None):
        nonlocal now
        assert min_n == 1099
        n, cost = estimate(q, latency)
        assert r._probe_prompts(q, min_n, latency) == n
        assert abs(r._probe_cost_min(q, min_n, latency) - cost) < 1e-10
        now += 60 * factor * cost
        status = ("inconclusive" if retry_first and not calls
                  else "pass" if q < threshold else "fail")
        calls.append((q, status))
        cache[q] = dict(request_rate_qps=q, verdict=status)
        return status

    r._point_verdict = measure
    result = r._certify_knee(None, None, {"pass": lo, "fail": 2*lo}, consistent=True)
    assert result["probes"] == [dict(rate=q, verdict=s) for q, s in calls]
    assert result["mode"] == "auto" and result["n_per_probe"] == 1099
    assert result["stop_ratio"] == 1.19 and result["spent_min"] == round(now / 60, 1)
    return result, calls, now / 60


def record(cfg, pair):
    lo, eighths, latency, retry, factor, budget = cfg
    probes, elapsed = planned(*cfg)
    passed = [q for q, v in probes if v == "pass"]
    failed = [q for q, v in probes if v == "fail"]
    lower = max(passed, default=None)
    upper = min(failed, default=2*lo) if passed else None
    interval = [lower, upper] if passed else None
    if pair:
        result, calls, duration = native(pair, *cfg)
        assert calls == probes and abs(duration - elapsed) < 1e-9, (cfg, calls, probes)
        assert result["certified"] == bool(passed) and result["value"] == lower
        assert result.get("interval") == interval
        assert result["outcome"] == ("certified" if passed else "unverified")
    # Require both endpoints from certification, excluding a sweep-only failure.
    status = ("no_start" if not probes else "no_pass" if not passed else
              "wide" if upper / lower > 1.19 + 1e-9 else
              "sweep_upper" if not failed else "two_endpoints")
    return dict(zip(KEYS, cfg, strict=True), attempts=len(probes),
                trace=" ".join(f"{q:g}/{v}" for q, v in probes),
                elapsed_min=f"{elapsed:.6f}", overrun=int(elapsed > budget),
                certified=int(bool(passed)), lower=lower, upper=upper, status=status)


def study(pair):
    rows = [record(cfg, pair) for cfg in itertools.product(*GRID)]
    assert len(rows) == 1512
    text = io.StringIO()
    writer = csv.DictWriter(text, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    counts = {}
    for b in GRID[-1]:
        arm = [r for r in rows if r["budget_min"] == b]
        counts[b] = dict(rows=len(arm), attempts=sum(r["attempts"] for r in arm),
                         certified=sum(r["certified"] for r in arm), overrun=sum(r["overrun"] for r in arm),
                         categories=dict(Counter(r["status"] for r in arm)))
    return text.getvalue().encode("utf8"), counts


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, help="pinned gbench tree, for native comparison")
    p.add_argument("--save", type=Path, help="new CSV filename, requires --source")
    args = p.parse_args()
    if args.save and not args.source:
        p.error("Only write new records after the native comparison")
    pair = None
    if args.source:
        lib = runpy.run_path(str(HERE / "native_replay.py"))
        pair = lib["functions"](args.source)
    blob, counts = study(pair)
    if args.save:
        with args.save.open("xb") as f:
            f.write(blob)
    else:
        assert OUT.read_bytes().replace(b"\r\n", b"\n") == blob
    for q, n, target in [(.3536,1373,64.80), (.5,1373,45.85), (1,1374,22.98),
                          (2,1375,11.54), (32,1920,1.08)]:
        prompts, cost = estimate(q, 1)
        assert (prompts, round(cost, 2)) == (n, target)
        if pair:
            r = pair[0]()
            r._min_prompts, r._min_steady = r.MIN_PROMPTS, r.MIN_STEADY
            assert r._probe_prompts(q, 1099, 1) == n
            assert round(r._probe_cost_min(q, 1099, 1), 2) == target
    print(json.dumps(dict(synthetic=True, native=bool(pair), budgets=counts), sort_keys=True))


if __name__ == "__main__":
    main()
