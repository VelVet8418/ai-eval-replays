"""CPython asyncio timer simulation. No socket creation or wall-clock sleeps."""
import asyncio
import json
import math
import time
from collections import Counter


class VirtualLoop(asyncio.BaseEventLoop):
    """Use CPython's real _run_once with a deterministic virtual poller."""
    def __init__(self, resolution, wake):
        super().__init__()
        self._clock_resolution = resolution
        self._selector = self
        self.now = 0.
        self.wake = wake

    def time(self):
        return self.now

    def select(self, timeout):
        assert timeout is not None
        self.now += min(self.wake, timeout)
        return []

    def _process_events(self, events):
        assert not events


async def run(loop, recheck):
    times = [loop.time()]
    for _ in range(8):
        deadline = loop.time() + .008
        await asyncio.sleep(.008)
        while recheck and loop.time() < deadline:
            await asyncio.sleep(deadline - loop.time())
        times.append(loop.time())
    return [round(1000 * (b - a), 8) for a, b in zip(times, times[1:])]


def linear_p99(values):
    data = sorted(values)
    q = .99 * (len(data)-1)
    k = int(q)
    return data[k] + (data[math.ceil(q)] - data[k]) * (q - k)


def scenario(resolution, wake, recheck=False):
    loop = VirtualLoop(resolution, wake)
    try:
        gaps = loop.run_until_complete(run(loop, recheck))
    finally:
        loop.close()
    tok = linear_p99([g / 4 for g in gaps for _ in range(4)])
    return dict(resolution_ms=resolution*1000, poll_upper_bound_ms=wake*1000,
                deadline_recheck=recheck, gaps_ms=dict(Counter(gaps)),
                token_p99_ms=tok, passes_lower_bound=tok >= 1.*.8)


if __name__ == '__main__':
    host = time.get_clock_info('monotonic')
    coarse = .015625
    runs = [scenario(coarse, .008), scenario(coarse, .002), scenario(1e-9, .002),
            scenario(coarse, .002, True), scenario(host.resolution, .002)]
    assert [r['token_p99_ms'] for r in runs[:4]] == [2., .5, 2., 2.]
    # A 98:1 mixture demonstrates the change in interpolation rank on repetition.
    gaps = [8.] * 98 + [24.]
    raw = linear_p99(gaps) / 4
    repeated = linear_p99([g/4 for g in gaps for _ in range(4)])
    assert not math.isclose(raw, repeated)
    print(json.dumps(dict(clock=host.implementation, simulated=runs,
                          interpolation=[round(raw, 6), round(repeated, 6)]), indent=2))
