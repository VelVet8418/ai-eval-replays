# When should gbench trust a server histogram?

**[v0.8.0 and three new submissions](v080/)** · [Try a missing trace](https://velvet8418.github.io/ai-eval-replays/gbench/v080/) · [Accepted changes #217 and #218](accepted/) · [Earlier accepted changes](merged/)

**[Replay on 40cbfde8](itl/)**. Two HTTP examples show how a NaN overflow count can reverse the verdict in either direction. The smaller patch has four new regression cases and 216 passing tests on each system. The [merged JSONL fixture fix](windows.md) covers a separate test.

[Integration with SpecDec and the timing tests](compat/) · [Candidate patch](gbench.patch) · [Compact input and output rows](decisions.jsonl.gz) · [Separate Windows test](windows.md)

On a deterministic synthetic grid, the candidate patch rejected **864 of 864** histogram pairs with a non-finite count. The pinned baseline rejected **576**. Of 15,552 paired decisions in that group, **192** went from pass to fail and **384** from fail to pass. Switching to the client can move the verdict either way.

| Input family | Unique scrape pairs | Rejected before → after | Paired decisions | Verdict changes |
|---|---:|---:|---:|---:|
| Healthy | 24 | 0 → 0 | 432 | 0 |
| Non-finite count | 864 | 576 → 864 | 15,552 | 576 |
| Existing integrity checks | 144 | 144 → 144 | 2,592 | 0 |
| Overflow bucket absent in both scrapes | 24 | 0 → 0 | 432 | 0 |
| Total | 1,056 | 720 → 1,008 | 19,008 | 576 |

Rejection means the histogram delta is unavailable. The client can still satisfy the latency objective. In 2,304 decisions the source moved from a decisive server result to a client measurement. Another 2,880 changed only the source label from a client fallback marked “server indeterminate” to the same client channel without that suffix. All 9,504 client-bound controls stayed inconclusive. Both versions accepted every pair missing the overflow bucket on both sides, a limit of this patch's coverage.

## Reproduce offline

Use Python 3.10+ and Git. Supply a clean [gbench checkout at e65c8690](https://github.com/google-deepmind/gbench/tree/e65c86906ed90825f182f5f43b2f4d5ba5f3837e) and the accompanying candidate gbench.patch. From a writable directory, substitute the three input paths as appropriate.

```sh
python -I -B -S replay.py /path/to/gbench/gbench/analysis/perf_method.py /path/to/gbench/gbench/runners/stress.py /path/to/gbench.patch
```

The script checks SHA-256 of all three inputs and the patched module after normalizing CRLF. The patch digest is `8ebad9e3a0ad4d46083fd6609b9a0ec733d1308d4f2ed06720c1b8f5c9025d8b`. Git applies only the analysis module in a temporary directory. No package installation or network calls are needed. Run without Python optimization so assertions remain enabled.

[Windows 3.12.4](windows.json) and [Linux 3.10.12](linux.json) identify the Python versions. Each report covers two matching runs with seed 20261223. Compare the groups and rows_sha256 fields across systems. Both yielded `d2b3ed3ceed57bd00ad1eb191d5d04ea1c4c31f434be0b703e5bd57186f658fd` over ordered inputs, gate outcomes, source labels and verdicts. The table counts each paired scenario once across repetitions and platforms.

## What the grid measures

- Each of 24 nonzero starting histograms has four finite edges and a +Inf edge. The interval adds 201–3,000 observations. Integer ranks place eight baselines in each of PASS, FAIL and INDETERMINATE at the 10 ms P99 objective.
- Each baseline gets 36 single-field mutations across two snapshots, five bucket counts plus the total, and NaN or either signed infinity. Six separate controls exercise missing edges, missing totals, negative or decreasing deltas, overflow mismatch and counts above the total. One additional pair drops both overflow buckets.
- Each pair runs with per-token gap, inter-chunk gap or time per output token, each at 9.999, 10 and 10.001 ms, with and without a load generator that falls behind. Lower-priority measurements disagree when available. Assertions check fallback priority, inclusive equality and final verdict against the constructed cases.
- The pinned parse_metrics, hist_delta and hist_itl_gate functions consume synthetic Prometheus text. The harness passes their outputs to the complete StressTestRunner._test_rate method extracted by Python AST. It substitutes summary statistics for measurement, sets the other gates to passing values and disables speculative decoding. It bypasses cohort construction, actual tokenization and request scheduling.

These are dependent, deliberately balanced cases. The observed frequencies describe this grid alone. They provide no estimate of live telemetry prevalence, model throughput, GPU performance or the fraction of production runs affected. This is an independent offline experiment with no upstream endorsement.

## Inspect a disagreement

The gzip file contains the exact 19,008 lines used for the cross-platform digest, including unchanged rows. Each line is a JSON array in this order.

1. Starting histogram index, unmutated gate, family, change label and two metric scrapes.
2. Baseline server gate and candidate server gate. A null gate means the histogram was rejected.
3. Client channel, observed gap in milliseconds and whether the load generator fell behind.
4. Baseline and candidate decisions, each a pair of measurement source and verdict.

One input can produce several different decisions. Counts by verdict refer to the combinations of input, channel, gap and load generator state. The candidate changes stress ITL methodology from 3 to 4, including for valid runs. Whether to split the comparison history is a question for maintainers. The tests do not show a benefit from a version split.

Extra Windows checks are documented [separately](windows.md). No full-project CI result is claimed.
