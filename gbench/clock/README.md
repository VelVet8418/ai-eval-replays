# Why an 8 ms stub timer can miss its own latency bucket

[Submitted test change #173](https://github.com/google-deepmind/gbench/pull/173) · [End-to-end evidence and four fault injections](END_TO_END.md) · [Test diff](stub-clock.patch)

On one Windows host the unmodified gbench stub produced a per-token P99 below the [test's 0.8 ms lower bound](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/tests/test_perf_stubs.py#L245-L252) in **4 of 4** serial loopback groups. On one Linux host **0 of 4** fell below it. Every group recorded the same server bucket of (1, 5] ms. Both hosts used CPython 3.12.4 and aiohttp 3.14.5. A single active request was enough to exhibit the discrepancy.

The [stub](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/tests/perf_http_stub.py#L123-L143) records a planned 8 ms divided by four engine steps. The [client](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/gbench/runners/stress.py#L167-L187) times actual arrivals. An early wake can shorten a real wait without changing the bucket. The [per-token helper](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/gbench/analysis/perf_method.py#L380-L387) divides each gap by the later chunk size and repeats the value once per token. P99 interpolation is applied **after** repetition. Dividing an already interpolated chunk P99 by four can change the result.

## One ready callback

The reported monotonic clock resolutions were 15.625 ms on Windows and 1 ns on Linux. CPython's [event loop](https://github.com/python/cpython/blob/v3.12.4/Lib/asyncio/base_events.py#L1954-L1964) can move a timer to the ready queue when its deadline is less than one clock resolution ahead after polling. In a timer-only ABBA control, each group ran 32 consecutive 8 ms sleeps. Condition B added a single list append with call_soon immediately before each sleep. No HTTP requests ran during this control.

| Host | Idle A medians (ms) | Ready B medians (ms) | Idle waits < 3.2 ms | Ready waits < 3.2 ms |
|---|---:|---:|---:|---:|
| [Windows](windows-ready.json) | 15.543, 15.471 | 0.026, 0.026 | 0/64 | 64/64 |
| [Linux](linux-ready.json) | 8.093, 8.074 | 8.088, 8.094 | 0/64 | 0/64 |

3.2 ms is four times the test's per-token lower bound. These observations and the [virtual polling control](probe.py) establish a sufficient mechanism on the tested interpreter. They do not identify the event that woke any specific HTTP request.

## Real loopback measurements

Each request streamed 1 + 8 × 4 tokens with speculative decoding off. A group ran 24 or 32 serial requests, producing 192 or 256 gaps. Each cell shows **client P99 per token in ms** with no companion timer / with a companion timer targeting a 2 ms wake interval. The companion itself can wake early. Each number comes from a separate group. No warmup requests were discarded.

| Stub variant | [Windows 24](windows.json) | [Linux 24](linux.json) | [Windows 32](windows-control.json) | [Linux 32](linux-control.json) |
|---|---:|---:|---:|---:|
| Unmodified | 0.424 / 0.446 | 2.057 / 2.139 | 0.672 / 0.478 | 2.071 / 2.153 |
| Timed await, same delay | 0.399 / 0.588 | 2.059 / 2.146 | 0.834 / 0.403 | 2.074 / 2.144 |
| Deadline plus up to two extra loop sleeps | 6.629 / 6.463 | 2.055 / 2.146 | — | — |
| Deadline plus worker sleep after early return | — | — | 4.006 / 3.334 | 2.064 / 2.153 |

- In the four timed original groups, perf_counter_ns measured **896/896** waits shorter than 3.2 ms on Windows and **0/896** on Linux. One instrumented Windows group still reached a client P99 of 0.834 ms. Client arrival gaps include dispatch, transport and parsing in addition to the wait.
- In the four deadline groups per host, all 896 waits per host lasted at least 8 ms. Both variants rechecked perf_counter after the original await. The first allowed two more asynchronous sleeps before handing any remainder to a worker thread. Both Windows groups overshot the 6.25 ms client upper bound. The second handed the remainder to a worker immediately and passed both groups here. Linux needed no retries in either case. Thread scheduling adds overhead and these results do not guarantee a reliable timing threshold.
- A more direct fixture test could check the server bucket against its configured 2 ms and exercise client conversion with deterministic arrivals. The pinned production code was left unchanged. These data cannot establish a regression in histogram validation.

## Audit saved evidence offline

Run from this directory with Python 3.12 and assertions enabled. The standard-library audit verifies six LF-normalized digests and independently recomputes quantiles using statistics.quantiles with inclusive interpolation. It recalculates timing bounds and counts from nanosecond deltas. SHA-256 of the single JSON output line including its LF is `cd61879f4ba3a7a3e7d8590c9512b1b183e50d727d858c228679ba05b8f5ba68`.

~~~sh
python -I -B -S audit.py
~~~

The recorded clock readings use time.time for client timing, with perf_counter_ns for a second client reading and for instrumented server waits. The high-resolution client readings gave the same four original threshold outcomes per host. Elapsed time covers requests through shutdown after startup. Process CPU includes the client's and stub's threads. The server bucket and retry counters were recorded during measurement. The audit does not reconstruct event traces or rerun a server.

## Collect fresh data

The first two commands use only the standard library. The virtual probe relies on CPython event loop internals. For loopback, provide a writable script directory and an environment with aiohttp 3.14.5. Replace UPSTREAM with the checkout at 40cbfde81db9009ffd22c18804799c86faefae25. Only tests/perf_http_stub.py is read, checked against its normalized SHA-256 and loaded from a temporary copy. Each server is bound to 127.0.0.1 and stopped before starting another. The commands below keep the saved measurements intact.

~~~sh
python -I -B -S ready_control.py > new-ready.json
python -I -B -S probe.py
python -I -B -X utf8 loopback.py UPSTREAM --requests 24 --wake 0 2 --modes unmodified observed deadline > new-first.json
python -I -B -X utf8 loopback.py UPSTREAM --requests 32 --wake 0 2 --modes unmodified observed thread_after_early > new-second.json
~~~

This is a diagnostic for a test fixture. It uses a direct aiohttp client and every received gap, without the benchmark's multiprocessing scheduler or steady-cohort selection. Hosts, loop implementations and workloads differ. These timings do not measure production performance or isolate an operating-system effect. Prepared with OpenAI Codex.
