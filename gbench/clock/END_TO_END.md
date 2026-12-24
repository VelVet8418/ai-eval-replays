# Checking gbench client timing and server buckets separately

[Upstream PR #173](https://github.com/google-deepmind/gbench/pull/173) · [Offline verifier](recheck.py) · [Observations](observations.json.gz) · [Final test patch](stub-clock.patch) · [Collector](collector.py) · [中文说明](#中文说明)

Across three iterations, the original lower bound failed in 11 of 12 Windows controls and 0 of 12 Linux controls. For the submitted patch, all ten instrumented runs passed on each host, including four with client records. Every control completed all 300 requests and reported the same server bucket. A failed assertion at the end of the test is distinct from a failed HTTP request.

The [upstream test](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/tests/test_perf_stubs.py#L189-L252) compares a client measurement with a histogram of configured delays. For ordinary decoding the stub requests an 8 ms sleep, then records four 2 ms steps regardless of how long it actually slept. The server bucket is (1, 5] ms. The original test accepts client per-token P99 from 0.8 to 6.25 ms. With simulated speculative decoding the same sleep corresponds to one 8 ms step in (5, 10] ms. The proposed test checks both buckets separately and derives both client percentiles from the same observed client sample.

## Read the evidence offline

Run from the root of this repository using Python 3.12. The checker needs only the standard library.

~~~sh
python -I -B -S gbench/clock/recheck.py
~~~

The checker validates the exact schedules, patch identities, request counts, server wait counts, reported gate outcomes, bucket bounds, tokens per engine step, pytest summaries and expected fault sites. It recomputes both P99s in the paired runs. The trace-only rows contain server sleep durations and reported client metrics. They cannot reconstruct the client's full arrival distribution.

### Versions and measurements

The uncompressed observation SHA-256 is `81271c92b7dc863bc4e0e77c3e0fcef29235e204cd325a194e0ab86ba3ac1ac2`. An additional clean-environment run of the public collector on Linux passed all four paired groups. Those extra groups are outside the table.

The labels identify three iterations of the **test patch**. Only `final` is the submission version. The first two runs document how the test evolved. The separate [histogram input change](../itl/gbench-itl.patch) appears as `itl` in the schedules and is outside the submitted test diff.

| Version | Test patch SHA-256 prefix | What changed |
| --- | --- | --- |
| pilot | `541d5e847649` | Compare both client percentiles and check the configured server bucket. |
| hardened | `aacc7e35dd9c` | Require a nonempty cohort, eight gaps per row and positive chunk P99. |
| final | `1c7bd283b9a0` | Wrap the spy declaration and name the repeated-population percentile before asserting it. |

| Version and host | Control failures, base + itl | Patched trace passes | Paired passes | Waits below 3.2 ms / 33,600 | P99 of pooled waits, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot Windows | 1/2 + 2/2 | 6/6 | 4/4 | 33,568 | 1.335305 |
| Pilot Linux | 0/2 + 0/2 | 6/6 | 4/4 | 0 | 9.019695 |
| Hardened Windows | 2/2 + 2/2 | 6/6 | 4/4 | 33,575 | 1.021606 |
| Hardened Linux | 0/2 + 0/2 | 6/6 | 4/4 | 0 | 9.018335 |
| Final Windows | 2/2 + 2/2 | 6/6 | 4/4 | 33,597 | 0.901707 |
| Final Linux | 0/2 + 0/2 | 6/6 | 4/4 | 0 | 9.023720 |

The 3.2 ms reference is four times the old 0.8 ms per-token bound. A server wake-up and a client's receipt of a chunk are different events. Their timestamps were collected separately and have no request-by-request alignment. The [timer-only and serial controls](README.md) address a related question with different samples.

### What one series measures

* **Trace.** With A for the test patch alone and B for both patches, the order is base, A, B, itl, itl, B, A, base, A-spec, B-spec. The two base and two itl runs retain the original assertion. Both controls use ordinary decoding. The final two runs enable simulated speculative decoding.
* **Paired.** The order is A, B, B-spec, A-spec. A wrapper captures the arguments to the actual per-token calculation. Each retained client row has eight gaps and eight matching four-token pieces. The collector checks the piece strings before saving the durations. Pairing refers to the two percentile calculations using the same cohort.
* **Extended.** A and B each run the load, payload, sweep and stub test modules. Each recorded run has 76 passes and one skip. The payload check requires a locally available Gemma tokenizer. Its offline load was unavailable. No tokenizer download was attempted.
* **Mutation.** The harness injects one deliberate defect per ordinary A run. A successful detection means one pytest failure at the expected assertion. Each run starts from restored source bytes.

Each timed trace or paired test uses a 15-second schedule at 20 requests per second with real worker processes and local HTTP sockets. The response contains 33 synthetic tokens, one followed by eight groups of four. This yields 2,400 server waits for 300 completed requests. The [runner](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/gbench/runners/stress.py) selects a client cohort using planned send times. In both early versions the four Windows paired runs each retained 300 rows and the Linux runs each retained 299. The server count stays at 300.

For a sorted sample of size *n*, the verifier interpolates at zero-based rank 99 × (*n* − 1) / 100. For the token sample each measured gap *g* contributes four copies of *g* / 4. Repetition can move the interpolation rank relative to the original observations. On hardened Linux the largest absolute difference between the token P99 and chunk P99 divided by four was 0.000228882 ms. Replacing the repeated calculation with that shortcut failed the verifier's negative control.

### Deliberate failures

| Fault | Pilot | Hardened | Final | What the checker looks for |
| --- | ---: | ---: | ---: | --- |
| Divide by five instead of four | Comparison only | 248 | 251 | Observed / expected = 4/5 |
| Scale configured bucket observations by 0.25 | 258 | 261 | 264 | (0, 1] ms instead of (1, 5] ms |
| Replace all client gaps with zero | — | 246 | 248 | Positive chunk P99 assertion |
| Drop the last gap and piece | — | 244 | 246 | Eight-gap row assertion |

Numbers refer to the patched `tests/test_perf_stubs.py` with no timing instrumentation. The pilot kept only the last five diagnostic lines, truncating the divisor location. Its numerical comparison survived. The exported drop case omits the row dump and retains the failure location. Trace-only controls include instrumentation, so failures of the old bound appear at line 255.

## Recollect the final version

Use a fresh CPython 3.12 environment and Git. Run these commands in a POSIX shell from this repository's root. Source acquisition and dependency installation need network access. The collector restricts the workload to loopback. Use fresh output paths each time.

~~~sh
rev=40cbfde81db9009ffd22c18804799c86faefae25
work=$(mktemp -d)
git clone https://github.com/google-deepmind/gbench.git "$work/upstream"
git -C "$work/upstream" checkout --detach "$rev"
git -C "$work/upstream" archive --format=zip --output="$work/source.zip" "$rev" \
  gbench tests conftest.py pyproject.toml README.md LICENSE
python -m pip install "$work/upstream" pytest pytest-asyncio numpy==2.5.5 aiohttp==3.14.5
for mode in trace paired extended mutation
do
  python -I -B gbench/clock/collector.py "$work/source.zip" "$mode" "$work/$mode.json" || exit 1
done
~~~

The collector checks a sorted archive-content manifest, extracts into a temporary directory and applies the selected patches to fresh copies. Keep Python assertions enabled. The collector needs installed site packages, so omit `-S` when collecting. The recorded environments used CPython 3.12.4, NumPy 2.5.5, aiohttp 3.14.5 and pytest 9.2.0 on Windows or 8.2.1 on Linux. The recipe leaves other dependencies open. New timing values and the number of control failures can vary. The four JSON outputs describe one machine and the final version only. Review and redact diagnostic lines before sharing a new local capture.

This study measures a CPU-only loopback stub, one machine per operating system. It cannot quantify GPU performance, production serving latency or an operating-system-wide failure probability. Test counts include repeated runs of the same cases. OpenAI Codex assisted with the patch, experiments and analysis.

## 中文说明

[已提交的 #173](https://github.com/google-deepmind/gbench/pull/173) 只改一份测试文件。三轮中旧断言在 Windows 的 12 次对照里失败 11 次，Linux 为 0 次。最终版在两端各通过 10 次带测量的测试，另有 4 种故障均在预期断言处被检出。

原测试使用服务端的配置值约束客户端实测的逐词延迟。普通模式下，桩服务计划等待 8 毫秒，按 4 个引擎步骤把每个 2 毫秒计入 (1, 5] 毫秒桶。模拟推测解码时，整段 8 毫秒计入 (5, 10] 毫秒桶。机器实际唤醒和客户端收到分块的时刻都会变化。最终提交版本分别验证服务端分桶和客户端实测 P99。

在仓库根目录运行上方 `python -I -B -S gbench/clock/recheck.py` 即可离线复核。前两轮 Windows 对照组分别有 3/4、4/4 次未通过原有断言，同期 Linux 对照组均为 0/4。每次都完成了 300 个请求。每次采集 2,400 个服务端等待时长，客户端按计划发送时间筛选样本。前两轮 Windows 的配对样本每次保留 300 行，Linux 保留 299 行，每行 8 个间隔。复核器将每个间隔除以 4 并重复 4 次，再做线性插值计算逐词 P99。

`pilot` 和 `hardened` 是两轮候选，`final` 对应提交版本。故意注入错误的测试必须在预期位置失败。第一轮只检查错误除数和分桶，第二轮起另查全零间隔和漏项。扩展测试每次 76 项通过，1 项因无法离线加载 Gemma 分词器而跳过。上方采集命令仅重跑最终版本。测量使用两台机器的 CPU 和本机回环连接，不代表 GPU 推理能力或真实线上服务延迟。
