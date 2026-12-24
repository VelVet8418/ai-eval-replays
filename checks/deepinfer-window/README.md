# DeepInfer #361 · Shared intervals and caller receipts

[tteon proposed the 5 versus 9 example](https://github.com/deepseek-ai/DeepInfer/pull/361#issuecomment-7904264076). [PR author AEGO-WRJ welcomed a follow-up](https://github.com/deepseek-ai/DeepInfer/pull/361#issuecomment-7921822287) that keeps the shared window unchanged. This independent CPU replay adds a case with two usable but disjoint intervals and a set of local negative controls. No upstream defect or hardware performance claim follows from these examples.

## Three calls to the upstream function

The [pinned metric](https://github.com/deepseek-ai/DeepInfer/blob/030e462e2871abc62d9f6090825e868c784004ec/examples/_decode_metrics.py#L11-L40) counts a step if every driver retained its predecessor and the current step is flush-free on each driver. The [benchmark](https://github.com/deepseek-ai/DeepInfer/blob/030e462e2871abc62d9f6090825e868c784004ec/examples/benchmark.py#L453-L458) filters the rows it records. We supply those retained rows explicitly. The [upstream tests](https://github.com/deepseek-ai/DeepInfer/blob/030e462e2871abc62d9f6090825e868c784004ec/tests/test_measured_decode.py) already cover an empty driver, gaps and span timing.

| Step | A emitted IDs | B emitted IDs |
|---|---|---|
| 10 | anchor | anchor |
| 11 | 101, 102, 103 | 201, 202 |
| 12 | 104, finishes | 203, 204 |
| 13 | — | 205, finishes |

| Synthetic recording | A retained | B retained | Metric result |
|---|---|---|---|
| Shared | 10, 11 | 10, 11, 12 | Step 11, 5 tokens, 0.25 synthetic seconds |
| B starts later | 10, 11 | 11, 12 | Empty dictionary |
| A flushes at 11 | 10, 11 | 10, 11, 12 | Empty dictionary |

In the staggered case both drivers retain step 11, but B has no predecessor for that step. Its usable interval ends at 12, after A stopped recording. An empty dictionary means no common measurement. The separate caller transcript still contains nine IDs. The single caller clock runs from the first submission at 100 ms to the last completion at 1,100 ms. The two driver clocks have independent origins. All timestamps are synthetic.

## Independent caller-side controls

The original metric takes counts and timestamps only. A local comparator checks ordered IDs per request, including the last output of each. It accepts the clean transcript. All nine IDs are distinct. Only the simulated caller copy changes in each trial.

| Operation | Within one request | Across requests | Rejected by ordered comparison | Global histogram changed |
|---|---:|---:|---:|---:|
| Exchange two slots | 16 | 20 | 36 / 36 | 0 |
| Replace one slot with another existing ID | 32 | 40 | 72 / 72 | 72 |

All 108 preserve both lengths and total count. Swapping final IDs 104 and 205 even preserves the global histogram. Replacing 104 with 103 loses one token ID and duplicates another. A final slot was changed in 15 swaps and 16 replacements. With repeated identical IDs an exchange can leave the sequence unchanged, so this fixture establishes no general detection rate.

## Reproduce

Run `python -I -B -S verify.py` in this directory for the independent offline check. It derives window eligibility and combinatorial counts without executing upstream code. Four in-memory changes must be rejected. To rerun the upstream calculation, save the [raw file](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/030e462e2871abc62d9f6090825e868c784004ec/examples/_decode_metrics.py) unchanged with LF endings as `_decode_metrics.py`, then run the following in a POSIX shell.

```sh
python -I -B -S replay.py _decode_metrics.py > observed.json
cmp observed.json results.json
```

The runner checks the source hash and compiles only DecodeStep and measured_decode_metrics. It skips package startup and distributed collection. No engine, scheduler, accelerator, external inference or real throughput was measured. The JSON omits the computed per-device rate. Windows and Linux CPython 3.12.4 gave identical [results](results.json) after LF normalization. The runner and report were prepared with AI assistance for VelVet8418. No message or patch was sent to the upstream project.

## 中文摘要

原例由 tteon 提出，作者 AEGO-WRJ 欢迎保留共享窗口定义，另测调用方收到的 ID。我们用同一条合成记录复验三种窗口。原函数在共同区间计 5 个 token，调用方完整记录为 9 个。两端即使各有有效区间，只要区间终点不同且没有共同区间，函数就返回空字典。不要把空字典解释成吞吐为零。

本地另做 36 种交换和 72 种漏项加重复。108 项都保持每个请求的长度，36 项交换连全局频数都保持不变。按请求核对有序 ID 能识别这些人为改动。样例使用互不相同的 ID。它检验的是本地对照程序，不表明上游曾丢失或错发 token。两台主机都只运行了 CPU 合成实验，未测试实际推理、GPU 或带宽。
