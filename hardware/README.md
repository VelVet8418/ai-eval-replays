# A single-GPU validation plan for gbench

**Proposed experiment only. No GPU run, device performance, throughput result or cost estimate is reported here.** The [synthetic histogram replay](../gbench/README.md) checks how a decision changes given particular inputs. It cannot tell us whether real serving telemetry contains these inputs. This pilot asks whether two independent stress runs on one fixed deployment give interpretable P99 measurements, and which source actually decides each passing point.

[Estimate whether certification fits](BUDGET.md) · With a 30-minute budget, only 196 of 504 simulated schedules reached both certification endpoints within the required ratio. Another 71 had a narrow bracket with an upper endpoint supplied only by the sweep. These counts describe fixed synthetic inputs.

## Allocation and stopping rule

Request one exclusive 80 GB class NVIDIA GPU for **up to four GPU-hours**, plus a dedicated CPU load generator on a fixed network path. Reserve the first 30 minutes for startup and telemetry checks, up to 90 minutes for each of two invocations and 30 minutes for export and teardown. This is a reservation ceiling. Stop at the deadline even if certification is unfinished. Record an incomplete run and its elapsed allocation. Never substitute zero for an absent result.

Before allocation, select one permitted, locally available instruction model that fits on the device, freeze the exact weight and tokenizer revisions and record the vLLM build and launch configuration. Use one GPU, tensor parallelism one, no speculative decoding and no other traffic. Keep precision, cache policy, memory settings, driver, power limit, client and transport fixed. Restart the server before each invocation and use gbench's own warm-up. Confirm the service exposes its metrics to the runner. Save a fresh directory for each attempt, including failures. Do not tune between attempts.

## Proposed command

Use the unmodified [gbench revision](https://github.com/google-deepmind/gbench/tree/e65c86906ed90825f182f5f43b2f4d5ba5f3837e). Set MODEL to the served model ID, TOKENIZER to its matching local tokenizer, ENDPOINT to the dedicated OpenAI-compatible service ending in /v1 and RUN_DIR to a fresh directory. These are shell variables. Clear inherited stress overrides and keep the same client software. Run this once per invocation.

~~~sh
GBENCH_PERF_SEED=83 gbench --stress-test --text-only \
  --models "$MODEL" --remote-endpoint "$ENDPOINT" --tokenizer "$TOKENIZER" \
  --dataset random --input-lengths 128 --output-lengths 128 \
  --stress-threshold 1000 --itl-slo-ms 100 --stress-reps 3 \
  --stress-client-procs 1 --stress-max-qps 32 \
  --stress-certify auto --stress-certify-budget 30 --results-dir "$RUN_DIR"
~~~

The numbers above are proposed settings. In [auto mode](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L2015-L2030), the runner checks the estimated cost before each certification probe. A first probe can exceed the entire 30-minute budget and be skipped. A probe already running can overrun its estimate. Enforce the allocation deadline separately. The QPS cap limits offered load. The tokenizer enables synthetic chat with nominal 128-token input and 128-token output target. Preserve realized lengths separately. The payload seed does not freeze the entire schedule or the run-specific salt.

Pinned definitions cover [stress switches](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/cli.py#L883-L993), [dataset and lengths](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/cli.py#L1466-L1516), [endpoint and output](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/cli.py#L1616-L1643), [payload provenance](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L903-L917) and [warm-up](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L1549-L1571).

## Save three layers of evidence

1. **Native JSON.** For a fresh results directory, locate the timestamped run directory under RUN_DIR and retain its metadata.json separately from the operator sidecar. Preserve the original [performance/stress_*_text.json](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L2258-L2272). Use [sweep_points_all_reps and certification_points](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L2686-L2763). The median sweep_points repeats data. Keep model, format, workload fields, payload_seed, payload_salt, methodology_version and methodology_components. This protocol pins [itl_metric 3](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/analysis/perf_method.py#L33-L87). A patched v4 run belongs in a separate series.
2. **Operator sidecar.** Copy [metadata.template.json](metadata.template.json) per attempt. Fill model and format from native JSON. Supply a distinct run_id, exact GPU SKU, visible VRAM in GiB, enforced power limit in watts, driver, CUDA runtime, server build, precision, immutable model and tokenizer revisions, client build and CPU, and a stable network-path label. Bind result_sha256 to the original JSON bytes. Compute server_config_sha256 over the same ordered, sanitized launch configuration file for both runs. The operator confirms isolation, settings and commit. These declarations are not inferred from the stress file.
3. **Separate collection.** Retain UTC start/end, actual GPU-hours, command and return status, server restart and warm-up logs, device partitioning, clocks, power, temperature, memory and utilization time series, client load and errors. Collect timestamped cumulative ITL buckets **and count** at both measurement boundaries, plus actual token counts and request timestamps if available. Summarized point deltas cannot reconstruct the two original scrapes or individual latencies. If sampler windows cannot be aligned, mark the histogram cause unverified. Never publish raw prompts or private endpoint details.

## Intake check

Run from this directory with Python 3.10+. The checker reads local files only.

~~~sh
python -I -B -S test_check.py
python -I -B -S check.py meta-A.json stress-A.json meta-B.json stress-B.json
~~~

One file pair checks only that attempt. Two pairs also check matching hardware and workload declarations, separate run IDs and distinct payload salts. Exit 0 means eligible for human review. Exit 1 means hold the material and investigate the diagnostic. Missing files, malformed JSON, contaminated and below-floor records, changed versions, unresolved bounds and missing telemetry stay in the attempt log.

- Confirm both reports say `measured` before using them as device evidence. The checker also accepts synthetic fixtures. Each run must use the integer [payload seed](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L442-L444) 83.
- For each [passing point](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L1636-L1791), check P99 time to first token (p99_ttft_ms) ≤ 1,000 ms and the selected inter-token latency (itl_gated_ms) ≤ 100 ms. Require at least 90% timely completion, failed / (completed + failed) ≤ 2%, no detected saturation, and observable clean cache and length checks. Keep failures and missing values visible. A failed point may lack a finite P99. The tool trusts its reported failure and checks no failure cause.
- Check [payload telemetry](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L848-L892) on each pass. Require a positive prompt_len_checked, zero mismatches and an empty cache_reuse_suspect list. The prefix_cache_hits delta must be finite, nonnegative and at most `sent_n * max(0, prompt_overhead_tokens)`. A negative calibration is allowed. A negative counter delta needs review. The allowance cannot rule out all reuse or establish full length coverage.
- Keep itl_slo_source. For a server PASS, verify cumulative bucket counts and the P99 upper edge, including the overflow count. A per-token client fallback must agree with p99_itl_per_token_ms. Raw inter-chunk and per-request TPOT fallback, unknown contamination, client-bound or inconclusive points require separate review. Never average P99s or combine sources into a single latency estimate.
- Require three nonempty sweeps with passing and failing points and a bounded [certification interval](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L1935-L1991) with observed certification pass and fail endpoints, upper/lower ≤ 1.19 and at least 1,099 cohort requests on a passing certification probe. This is deliberately stricter than [upstream lower-bound reporting](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L2152-L2175). Retain censored, refuted, budget-limited and inconclusive attempts with their original labels.
- In each [sweep](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L1875-L1927), the highest pass must be below the lowest failure. Match these endpoints to the corresponding entry in `brackets.brackets`. Repeats can disagree. In `certification.probes`, take the last verdict at each rate and compare the resulting rate-to-verdict map with `certification_points`. The [history includes retries](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L2014-L2029) while the [final points](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L2151-L2153) keep one record per rate. This comparison does not replay the search algorithm.
- Deliver both intervals, all three sweep brackets per attempt, the measured point table with latency source and failure counts, and any missing telemetry. Compare matching offered rates and sources only. Different sources or disjoint intervals trigger investigation. Two attempts cannot establish statistical superiority. The checker does not certify hardware identity, recalculate request percentiles or validate raw telemetry alignment.

**Synthetic self-test only.** The original tests cover server and per-token fallback controls, 33 invalid single-run variants, four mismatched pairs and an altered result file. Additional tests cover 18 inconsistent runs and a pair with matching off-protocol seeds. Positive controls include a successful retry, different brackets across repeats, a hit count at the allowance and a negative calibration with zero hits. All fixtures are synthetic. No full CLI, server or GPU run was performed.

### Offline format checks

[Replay native report assembly](NATIVE.md) with five hash-pinned source modules. Three synthetic reports exercise server and client decisions, certification retries and high-precision histogram labels. The updated checker accepts the rendered label for an unrounded edge. The local tests also reject three adjacent incorrect labels. These cases describe serialization at the pinned revision. No assumptions about actual vLLM bucket precision are required.

## 中文摘要

[预算推演](BUDGET.md)按 15、30、60 分钟分别模拟 504 种排程。30 分钟时有 144 种连第一个认证点都无法启动，196 种满足双端点和区间宽度要求。合成时钟只检验计划是否可执行。

这是单卡验证计划，尚无 GPU 成绩。申请独占一张 80 GB 级 GPU，最多四个 GPU 小时。固定模型、分词器、框架与负载，重启服务独立跑两次，每次三轮扫描。保存原始压力测试 JSON、硬件与版本记录、额外遥测和失败记录。检查器只判断材料能否进入人工复核。认证不足、达到限速上限、客户端跟不上和观测缺失均保留原状。现有自测全部使用合成数据，不能推断线上性能。


[原生汇总复算](NATIVE.md)用固定版源码生成三份合成报告，检查服务端判定、客户端回退、样本不足重试和高精度桶名。验收器会核对两次都使用种子 83、扫描上下界顺序、认证历史及点表、实际长度检查次数和可用的缓存计数。材料合格后仍要由人工复核。
