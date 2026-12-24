"""Audit saved loopback and timer records offline. Python standard library only."""
import hashlib
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
HASHES = {
    "windows.json": "1e5fb3fb3f2b4a866daadd814992240d38c25333ec87db5c0af33bb5074e9352",
    "windows-control.json": "0bb5a8524c67663e432399333601c1facb258a7273765bfaefbd94ee889a8ae1",
    "windows-ready.json": "6feb97413a587b458a0aac18f51782a75c41040f14eb3570b587d08c56180693",
    "linux.json": "9021c9514c0b2bbc640135f52d3059a9d5da32b19fe0a1bcb71711397f432432",
    "linux-control.json": "5b588f6858dc2af3a3f70f3f9e4b3d65dc513c96ec44e0f4422ea3707361a0b8",
    "linux-ready.json": "f8adbefe3387885f4f9125d34794e7b5e4bc0af69bfec7171c5fdef49f078902",
}


def load(host, suffix):
    name = host.lower() + suffix + ".json"
    raw = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == HASHES[name], name
    obj = json.loads(raw)
    assert obj["platform"] == host and obj["python"] == "3.12.4"
    return obj


def stats(values):
    q = statistics.quantiles(values, n=100, method="inclusive")
    return dict(zip(("min", "p50", "p90", "p99", "max"),
                    (min(values), q[49], q[89], q[98], max(values))))


def match(reported, values):
    actual = stats(values)
    assert reported.keys() == actual.keys()
    for k in reported:
        assert abs(reported[k]-actual[k]) < 5.01e-7, (reported, actual)
    return actual


def group(g, num):
    raw = g["samples_ns"]
    assert g["gap_count"] == 8*num and g["requests"] == num
    assert g["server_bucket_ms"] == [1, 5]
    assert (g["wake_count"] > 0) == bool(g["wake_target_ms"])
    assert g["elapsed_s"] > 0 and g["process_cpu_s"] >= 0
    assert all(len(s) == 8*num and all(type(x) is int for x in s) for s in raw.values())
    assert min(raw["arrival"]) >= 0
    match(g["arrival_ms"], [x/1e6 for x in raw["arrival"]])
    for k, key in [("arrival", "hires_token_ms"), ("client_wall", "client_token_ms")]:
        # Recreate token-weighted interpolation, not the P99 of chunk gaps / 4.
        result = match(g[key], [v/4e6 for v in raw[k] for _ in range(4)])
    if g["mode"] != "unmodified":
        wait = raw["server_wait"]
        match(g["wait_ms"], [x/1e6 for x in wait])
        match(g["first_wait_ms"], [x/1e6 for x in raw["first_return"]])
        assert g["below_8ms"] == sum(x < 8000000 for x in wait)
        assert g["below_3_2ms"] == sum(x < 3200000 for x in wait)
        assert all(x >= y >= 0 for x, y in zip(wait, raw["first_return"]))
        assert 0 <= g["retry_max"] <= g["retry_total"] <= g["retry_max"] * len(wait)
    p99 = result["p99"]
    assert g["matches_test_bounds"] == (.8 <= p99 <= 6.25)
    return g["client_token_ms"]["p99"]  # Preserve the recorder's tie rounding.


def verify(host):
    ready = load(host, "-ready")
    assert ready["plan_ms"] == 8
    groups = ready["groups"]
    assert [g["ready"] for g in groups] == [False, True, True, False]
    for g in groups:
        assert len(g["waits_ns"]) == 32
        assert statistics.median(g["waits_ns"])/1e6 == g["median_ms"]
        assert sum(v < 3200000 for v in g["waits_ns"]) == g["below_3_2ms"]
    timer = [sum(g["below_3_2ms"] for g in groups if g["ready"] == active)
             for active in (False, True)]
    original, observed, correction, hires = [], [], [], []
    early = total = corrected = fixed_early = 0
    for suffix, num, variant in [("", 24, "deadline"), ("-control", 32, "thread_after_early")]:
        data = load(host, suffix)
        assert data["revision"] == "40cbfde81db9009ffd22c18804799c86faefae25"
        assert data["stub_sha256"] == "a647cfef4254fe2974ef7faf4dd83811d886c5d0599dc10247211611b4df75df"
        assert data["loop"] == ready["loop"] and data["clocks"]["monotonic"] == ready["clock"]
        assert data["aiohttp"] == "3.14.5"
        assert (data["planned_chunk_ms"], data["tokens_per_chunk"], data["requests_in_flight"]) == (8,4,1)
        groups = data["groups"]
        assert [g["mode"] for g in groups] == ["unmodified", "observed", variant]*2
        assert [g["wake_target_ms"] for g in groups] == [0]*3+[2]*3
        for g in groups:
            p99 = group(g, num)
            if g["mode"] == "unmodified":
                original.append(p99)
                hires.append(g["hires_token_ms"]["p99"])
            elif g["mode"] == "observed":
                observed.append(p99)
                total += g["gap_count"]
                early += g["below_3_2ms"]
            else:
                correction.append(p99)
                corrected += g["gap_count"]
                fixed_early += g["below_8ms"]
    win = host == "Windows"
    assert total == corrected == 896 and fixed_early == 0
    assert early == (896 if win else 0)
    assert timer == [0, 64 if win else 0]
    assert all(x < .8 if win else .8 <= x <= 6.25 for x in original + hires)
    assert all(x > 6.25 if win else .8 <= x <= 6.25 for x in correction[:2])
    assert all(.8 <= x <= 6.25 for x in correction[2:])
    return dict(original_p99_ms=original, original_hires_p99_ms=hires,
                observed_p99_ms=observed, corrected_p99_ms=correction,
                observed_waits=total, observed_below_3_2ms=early,
                corrected_waits=corrected, corrected_below_8ms=fixed_early,
                idle_ready_below_3_2ms=timer)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    print(json.dumps({host: verify(host) for host in ("Windows", "Linux")}, sort_keys=True))
