# Faster peer counts for an assigned 3FS placement

[中文](README.zh-CN.md) · [Compare all 356 pairs](https://velvet8418.github.io/ai-eval-replays/3fs/traffic/) · [Offline page](index.html) · [Raw nanoseconds](timings.csv) · [Summary](summary.csv) · [Patch with tests](traffic.patch) · [3FS license](../NOTICE-3FS.txt)

**Validation took about 32 seconds instead of 73** for the [127-disk example](../scale/) in two Linux runs. The measured call builds a feasibility model and validates an existing assignment. Neither arm ran a search, exported a solver matrix or recovered data on a cluster.

## What changed

The [pinned 3FS code](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) computes a sum of products for every ordered pair of different disks. It calls `po.value` twice per group per pair. The candidate reads exact binary cells into a Python integer per disk. A set bit means membership in a group. `(left & right).bit_count()` gives the number of shared groups. The masks are local to one call. A later change to the model is visible on the next call.

For 127 disks and 889 groups the loop counts imply 28,451,556 reads versus 112,903 on the fast path. This is a count of calls to `po.value`. Bit operations on a large integer also have a cost. The return value keeps insertion order and the original numeric types. Even a floating zero in one row makes all incident counts floats. The fast path accepts only built-in `int` and `float` values equal to 0 or 1. Fractions, near-binary values, other numeric types and missing values restart the original calculation in its original order.

## What was timed

Each row is a separate set of ordered pairs of runs, with one warm-up per arm excluded. Odd pairs run the baseline first and even pairs run the candidate first. The examples are supplied EC layouts. Both hosts used Python 3.12.4 and Pyomo 6.8.0.

| 127 disks · Linux | Pairs | Baseline s | Candidate s | Paired wall ratio | Paired CPU ratio |
|---|---:|---:|---:|---:|---:|
| 1 · Validate assignment | 4 | 73.011 | 32.038 | 2.29× | 2.31× |
| 2 · Validate assignment | 4 | 73.860 | 31.723 | 2.32× | 2.32× |
| 1 · Count peers | 6 | 20.165 | 0.105 | 196.67× | 191.50× |
| 2 · Count peers | 6 | 25.888 | 0.104 | 236.79× | 196.18× |

Seconds are the wall-time medians of the two arms separately. Ratios are medians of **baseline time divided by candidate time within each pair**. The two statistics answer different questions. The [raw data](timings.csv) also contain process CPU times. No CPU ratio is reported for a series if its process clock ever returned zero.

- `validation` times `validate_incidence`, including shape checks, model construction, seeding, fitting and solution checks. It counts peers twice. A final independent comparison with the original membership and expected traffic runs **outside** the timer.
- `method` times only `get_peer_traffic` on the same already built and assigned model. The Python placement object constructor, garbage collection before each measurement and the result comparisons are outside both timers.
- Linux used a shared CPU host. The two large plans ran concurrently in batch 1 and sequentially in batch 2. Other jobs still ran during both. The first baseline method call measured in batch 2 took 53.47 seconds of wall time and 21.42 seconds of process CPU time. The resulting 522.26× wall ratio is one observation. CPU medians and the two validation series give a more useful view of the effect.
- The seven smaller examples span 5 to 32 disks and include a 496-group case. They ran in both batches on Linux (up to two jobs) and Windows (one job). Windows has no 127-disk timing here. Of 356 measured pairs, 352 favored the candidate. All four slower pairs were five-disk validations on Windows. The slowest relative result was 0.57×. The pairs reuse inputs, so this tally gives no estimate of the chance of improvement in production.

## Correctness and limits

[Recorded checks](checks.json) and [the offline audit](verify.py) cover 465 layouts with 393,343 cells and 245,520 ordered peer counts per grid run. For four shapes the instrumented read count fell from 69,236 to 1,261. Another 4,096 assignments exhaust all mixes of `0`, `1`, `0.0` and `1.0` on a 3×2 matrix. Comparisons include value type, dictionary order and serialized bytes.

[File checks](outputs.py) exercise 36 combinations of EC/CR, product/linearized model, objective settings and value types on a five-disk example. Each host matched **72 pairs of files** from the native writer in fresh directories. No saved file is deserialized. In a 5×5 exact binary matrix, 200 reads fall to 25. If the first or last cell is just below 1, the fallback instead takes 201 or 225 reads. The checks preserve the arithmetic and the first missing-value error.

On each host, two of three new test methods failed on the baseline because repeated reads exceeded the new target. All three passed after the change. The full patched suite passed 94 tests on Linux and 93 on Windows, which excluded `test_blocksdesign_r.py`. Between batches only the test file's run instruction and the patch digest in the driver changed. The offline audit reconstructs the first input hashes. The timed model bytes stayed identical across batches.

This candidate is independent of [the fitted-bounds fix](../bounds/) and [3FS #539](https://github.com/deepseek-ai/3FS/pull/539). The measured validation routine can still return stale Pyomo bounds with this change alone. [Separate compatibility checks](../compat/) cover the three changes together. The timing measurements here use just the peer-count change.

## Reproduce

In this directory in a complete copy of the lab, Python 3.10+ can recount the grid and rebuild all timing summaries offline.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 verify.py --summary
~~~

To repeat the actual experiment, point `BASE` to a clean copy of the pinned checkout and activate its placement dependencies. The following POSIX shell commands use temporary copies. Allow several minutes and enough memory for the large cases. Each command prints one JSON report.

~~~sh
python -B -X utf8 outputs.py "$BASE"
for plan in grid method validation large-method large-validation
do
  python -B -X utf8 replay.py "$BASE" "$plan"
done
~~~

To run the new regression tests directly, apply [traffic.patch](traffic.patch) at the root of a fresh checkout and run `python -m pytest -q tests/test_peer_traffic.py` from `deploy/data_placement`. The lab scripts above expect a clean source tree.

[Separate reading exercise](reading/) · One model judged 24 synthetic claims against two explanations. This evaluates wording and format compliance only.
