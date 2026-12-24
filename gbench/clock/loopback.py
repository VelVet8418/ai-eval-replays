"""Measure a pinned gbench test stub on local loopback. No model or external service."""
import argparse
import asyncio
import hashlib
import json
import math
import platform
import sys
import tempfile
import time
from pathlib import Path
from types import ModuleType

REV = "40cbfde81db9009ffd22c18804799c86faefae25"
DIGEST = "a647cfef4254fe2974ef7faf4dd83811d886c5d0599dc10247211611b4df75df"


def local_only(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"}:
        if event == "socket.getaddrinfo":
            host = args[0]
        else:
            address = args[1]
            host = address[0] if isinstance(address, tuple) else None
        if host not in ("127.0.0.1", b"127.0.0.1"):
            raise RuntimeError("Only IPv4 loopback allowed")


def percentile(data, p):
    row = sorted(data)
    q = p / 100 * (len(row) - 1)
    k = int(q)
    return round(row[k] + (q-k)*(row[math.ceil(q)]-row[k]), 6)


def describe(data):
    return dict(zip(("min", "p50", "p90", "p99", "max"),
                    [percentile(data, q) for q in (0, 50, 90, 99, 100)]))


def build(stub_path, folder, mode):
    source = stub_path.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(source).hexdigest() == DIGEST
    path = folder / "local_stub.py"
    path.write_bytes(source)
    code = path.read_text(encoding="utf8")
    if mode != "unmodified":
        anchor = "await asyncio.sleep(gap_s)"
        assert code.count(anchor) == 1
        code = code.replace(anchor, "await self.observe_gap(gap_s)")
    module = ModuleType("local_stub")
    exec(compile(code, "local_stub.py", "exec"), module.__dict__)
    return module.StubServer(prefill_ms=5, per_token_ms=2, chunk_tokens=4, spec_decode=False)


async def run_group(source, mode, wake_ms, requests):
    import aiohttp
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
        stub = build(source, Path(tmp), mode)
    waited, first_return, extra = [], [], []
    async def observe_gap(delay):
        assert delay == .008
        start = time.perf_counter_ns()
        deadline = time.perf_counter() + delay
        await asyncio.sleep(delay)
        initial = time.perf_counter_ns()
        retries = 0
        if mode in ("deadline", "thread_after_early"):
            while (remaining := deadline - time.perf_counter()) > 0:
                # Yield to the loop on every retry. The fallback avoids repeated
                # immediate callbacks when the event loop is already very busy.
                if mode == "deadline" and retries < 2:
                    await asyncio.sleep(remaining)
                else:
                    await asyncio.to_thread(time.sleep, remaining)
                retries += 1
        waited.append(time.perf_counter_ns() - start)
        first_return.append(initial - start)
        extra.append(retries)

    stub.observe_gap = observe_gap
    arrivals, wall = [], []
    wake_calls = 0
    async def wake():
        nonlocal wake_calls
        while True:
            await asyncio.sleep(wake_ms / 1000)
            wake_calls += 1

    payload = {"model": "stub", "messages": [{"role": "user", "content": "x"}],
               "stream": True, "stream_options": {"include_usage": True},
               "max_tokens": 33, "ignore_eos": True}
    base = stub.start()
    future = None
    t0, cpu0 = time.perf_counter(), time.process_time()
    try:
        assert base.startswith("http://127.0.0.1:")
        if wake_ms:
            future = asyncio.run_coroutine_threadsafe(wake(), stub._loop)
        async with aiohttp.ClientSession(trust_env=False, timeout=aiohttp.ClientTimeout(total=8)) as session:
            for _ in range(requests):
                recv, epoch, sizes = [], [], []
                async with session.post(base+"/chat/completions", json=payload,
                                        allow_redirects=False) as response:
                    assert response.status == 200
                    async for raw in response.content:
                        line = raw.decode().strip()
                        if not line.startswith("data:") or line.endswith("[DONE]"):
                            continue
                        choices = json.loads(line[5:])["choices"]
                        if choices:
                            text = choices[0]["delta"]["content"]
                            epoch.append(time.time())
                            recv.append(time.perf_counter_ns())
                            sizes.append(len(text)//4)
                assert sizes == [1] + [4]*8
                arrivals.extend(b-a for a,b in zip(recv,recv[1:]))
                wall.extend(round((b-a)*1e9) for a,b in zip(epoch,epoch[1:]))
        assert stub.requests_seen == requests
        assert stub.itl_count == requests*32 and stub.itl_buckets[:2] == [0, requests*32]
        assert mode == "unmodified" or len(waited) == requests*8
    finally:
        if future is not None:
            future.cancel()
        stub.stop()
    dur = time.perf_counter()-t0
    cpu = time.process_time()-cpu0
    result = dict(mode=mode, wake_target_ms=wake_ms, wake_count=wake_calls,
                  requests=requests, gap_count=len(arrivals), server_bucket_ms=[1,5],
                  elapsed_s=round(dur,6), process_cpu_s=round(cpu,6),
                  arrival_ms=describe([n/1e6 for n in arrivals]),
                  client_token_ms=describe([n/4e6 for n in wall for _ in range(4)]),
                  hires_token_ms=describe([n/4e6 for n in arrivals for _ in range(4)]),
                  samples_ns=dict(arrival=arrivals, client_wall=wall))
    result["matches_test_bounds"] = .8 <= result["client_token_ms"]["p99"] <= 6.25
    if waited:
        result.update(wait_ms=describe([n/1e6 for n in waited]),
                      first_wait_ms=describe([n/1e6 for n in first_return]),
                      below_8ms=sum(n<8000000 for n in waited),
                      below_3_2ms=sum(n<3200000 for n in waited),
                      retry_max=max(extra), retry_total=sum(extra))
        result["samples_ns"].update(server_wait=waited, first_return=first_return)
    print(mode, wake_ms, result["client_token_ms"], result.get("wait_ms"), file=sys.stderr, flush=True)
    return result


async def main(args):
    import aiohttp
    source = args.upstream / "tests/perf_http_stub.py"
    data = dict(revision=REV, stub_sha256=DIGEST, platform=platform.system(),
                python=platform.python_version(), aiohttp=aiohttp.__version__,
                clocks={k:vars(time.get_clock_info(k)) for k in ("time","monotonic","perf_counter")},
                planned_chunk_ms=8, tokens_per_chunk=4, requests_in_flight=1,
                loop=type(asyncio.get_running_loop()).__name__, groups=[])
    for wake in args.wake:
        for mode in args.modes:
            data["groups"].append(await run_group(source,mode,wake,args.requests))
    print(json.dumps(data, separators=(",",":"), allow_nan=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("upstream",type=Path)
    parser.add_argument("--requests",type=int,default=24,choices=range(2,65))
    parser.add_argument("--wake",type=int,nargs="+",default=[0,2],choices=(0,1,2,4))
    parser.add_argument("--modes", nargs="+", choices=("unmodified","observed","deadline","thread_after_early"),
                        default=["unmodified","observed","deadline","thread_after_early"])
    opts = parser.parse_args()
    sys.addaudithook(local_only)
    asyncio.run(main(opts))
