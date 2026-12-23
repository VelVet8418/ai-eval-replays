# Can the intake checker read a report assembled by gbench?

This offline replay exercises the stress report format at gbench commit `e65c86906ed90825f182f5f43b2f4d5ba5f3837e`. Every input is synthetic. No serving process, GPU, benchmark CLI, HTTP request or model output is involved.

Use Python 3.10+ with the standard library. Point GBENCH at a local [gbench source tree](https://github.com/google-deepmind/gbench/tree/e65c86906ed90825f182f5f43b2f4d5ba5f3837e) and HARDWARE at the directory containing check.py. The replay checks the LF-normalized SHA-256 of each of the five files before use. It creates temporary JSON files in the system temporary directory and removes them on exit.

~~~sh
python -I -B -S native_replay.py "$GBENCH" "$HARDWARE" --require-formatted
python -I -B -S "$HARDWARE/test_check.py"
~~~

The script extracts selected Python definitions and the sweep-to-report section of `StressTestRunner.run` from the five pinned source files. It uses the upstream payload checks, cumulative histogram delta and gate, point verdicts, three sweeps, median bracket selection, certification search, method stamp and final report assembly. Each run produces six sweep points plus two final certification points. The certification history has three entries. A short cohort initially makes one probe inconclusive, and a retry at the same rate passes. A single final point remains for that rate.

| Synthetic case | What the intake checker should see |
|---|---|
| A | Four server-gated passes, with prefix hits exactly at the template allowance |
| B | Four per-token client passes after an indeterminate server gate, with negative template calibration and zero hits |
| C | Four server-gated passes with a formatted high-precision bucket label |

The script checks A and B together using the original JSON bytes and matching sidecars. Case C is a separate format regression. The pinned `analysis/perf_method.py` stores the numeric P99 as the unrounded upper edge in milliseconds and uses `_fmt_edge_ms` for histogram keys. An input edge of 0.0123456789 seconds produces a numeric P99 of 12.3456789 ms and a key of `12.3457`. An exact numeric comparison alone rejected this report. The updated check accepts the original edge or its prescribed rendering. Three additional synthetic tests accept formatted keys and reject neighboring keys. Omitting `--require-formatted` allows the earlier checker to print its expected diagnostic for C. This constructed example establishes a serialization difference. It gives no evidence about which buckets a deployed server exposes.

The measurement callback supplies artificial timing summaries, request records, counters and per-token values. The clock, drain, workload setup, payload identity, server stamp, knee statistics and persistence are simulated or omitted. The sample-size calculation uses Python's scalar ceil in place of NumPy's ceil. The script loads only selected upstream code and supplies the tail-validity helper directly. It cannot validate real scheduling, telemetry collection, resource budgets, performance or end-to-end CLI behavior.
