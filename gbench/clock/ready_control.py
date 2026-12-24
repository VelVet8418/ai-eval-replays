"""Compare isolated asyncio.sleep with the same timer plus one ready callback."""
import asyncio
import json
import platform
import statistics
import time


async def run():
    loop = asyncio.get_running_loop()
    result = dict(python=platform.python_version(), platform=platform.system(),
                  clock=vars(time.get_clock_info("monotonic")), loop=type(loop).__name__,
                  plan_ms=8, groups=[])
    for ready in (False, True, True, False):
        waits = []
        callbacks = []
        for index in range(32):
            if ready:
                loop.call_soon(callbacks.append, index)
            start = time.perf_counter_ns()
            await asyncio.sleep(.008)
            waits.append(time.perf_counter_ns()-start)
        assert len(callbacks) == 32 * int(ready)
        result["groups"].append(dict(ready=ready, waits_ns=waits,
            median_ms=statistics.median(waits)/1e6, below_3_2ms=sum(t<3200000 for t in waits)))
    print(json.dumps(result, separators=(",",":")))


if __name__ == "__main__":
    asyncio.run(run())
