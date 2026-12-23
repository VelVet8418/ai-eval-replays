# When can a certification run finish within the allocation?

[Protocol](README.md) · [1,512 synthetic schedules](budget.csv) · [Recompute](budget.py) · [Report format](NATIVE.md)

The proposed GPU run reserves 30 minutes for certification inside each 90-minute invocation. With a sweep bracket of **0.25 to 0.5 requests/s**, the first probe targets 0.3536 requests/s. At an assumed one-second latency, the pinned planner estimates **64.80 minutes** for that probe alone. Auto mode skips it. An invocation can still consume startup and sweep time without yielding a certified point.

## A pass and a bounded interval answer different questions

Consider the bracket 4 to 8 requests/s. Set latency to one second and advance a simulated clock by the planner's estimate at each probe. With a synthetic threshold at 4 × 2^(5/8), 5.657 passes and 6.727 fails. This gives two observed certification endpoints within the requested ratio. A higher threshold of 4 × 2^(7/8) makes both probes pass. The upper endpoint of 8 comes from the sweep. The same two probes take an estimated 7.64 minutes in both cases. The latter result can supply a certified lower bound while leaving the upper endpoint untested at certification sample size.

The [pinned search](https://github.com/google-deepmind/gbench/blob/e65c86906ed90825f182f5f43b2f4d5ba5f3837e/gbench/runners/stress.py#L1939-L2196) checks estimated cost before starting each probe, then charges elapsed time. The [intake protocol](check.py) further requires a certification pass and a certification failure with a ratio at most 1.19. This experiment checks that interval requirement only. Passing it says nothing about telemetry, the client, latency conformance or the rest of the intake checks.

| Certification budget | Cases | No probe started | Started, no pass | Wide after pass | Narrow, upper from sweep | Both endpoints observed and narrow |
|---|---:|---:|---:|---:|---:|---:|
| 15 min | 504 | 216 | 73 | 22 | 52 | 141 |
| 30 min | 504 | 144 | 73 | 20 | 71 | 196 |
| 60 min | 504 | 72 | 72 | 20 | 89 | 251 |

At 30 minutes, 287 cases had a certified lower bound. Just 196 met the extra endpoint rule. Counting a wide interval before checking its upper source makes the table mutually exclusive. The 15-minute and 60-minute comparisons are sensitivity checks. They leave the planned protocol unchanged. In three 15-minute cases a started probe pushed elapsed time beyond the nominal budget. An external deadline still matters.

### One probe at a time

At one second of estimated latency and two seconds of drain, each estimate below assumes a fresh budget and a minimum of 1,099 cohort requests. The planner sends more requests than the minimum cohort.

| Target requests/s | Planned requests | Estimated minutes | Can start under 30 min? |
|---:|---:|---:|---|
| 0.3536 | 1,373 | 64.80 | No |
| 0.5 | 1,373 | 45.85 | No |
| 1 | 1,374 | 22.98 | Yes |
| 2 | 1,375 | 11.54 | Yes |
| 32 | 1,920 | 1.08 | Yes |

### What was replayed

Every setting crosses seven hypothetical low endpoints (0.25, 0.5, 1, 2, 4, 8, 16) with a high endpoint twice as large. Four monotone pass thresholds are low × 2^(j/8) for j = 1, 3, 5, 7. Latency estimates are 0.25, 1 or 4 seconds. The first probe either follows the threshold or is inconclusive once. Each attempt advances the synthetic clock by 1, 1.1 or 1.5 times its estimated duration. The same 504 settings run at all three budgets. These deliberately weighted cases do not estimate a probability of success.

The native comparison loads five hash-checked gbench source files through [native_replay.py](native_replay.py). It runs the unmodified certification search on supplied consistent brackets, replacing the point verdict callback and clock. It checks every rate, probe count, outcome, time calculation and interval against a separate two-midpoint schedule for this particular grid. Both implementations matched on Windows with Python 3.12.4 and Linux with Python 3.10.12 and 3.12.4.

~~~sh
python -I -B -S budget.py
python -I -B -S budget.py --source /path/to/gbench
~~~

The first command checks the recorded CSV without any external source. The second also executes the pinned functions. No GPU, model, real server, warm-up, network, request generator or sweep was used. The decision to reserve up to four GPU-hours still depends on obtaining dedicated hardware. Keep incomplete runs and their reasons.

## 中文摘要

把相同的 504 种合成情况分别放进 15、30、60 分钟的认证预算。计划采用 30 分钟。144 种情况没有启动首个认证点，73 种启动后没有通过点，287 种取得认证下界。在这 287 种中，20 种区间仍宽，71 种只在初扫时测过失败上界，196 种有符合间距要求的两个认证端点。两端齐全只是完整验收的一个条件。这里的时间由模拟时钟产生，不能推算实际吞吐量、完成率或 GPU 成本。
