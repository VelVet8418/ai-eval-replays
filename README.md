# AI evaluation replays

When can an automated run look successful while its result is missing or incomplete? Each study pins the source revision, changes one behavior and records what still goes wrong.

[Run the checks](#check-the-records) · [中文摘要](#中文摘要) · [Patch manifest](patches.json) · [Sources and changes](NOTICE.md)

[![DeepSeek 3FS, 14 structural pairs. Five false successes become reported failures. Seven valid matrices and two already reported failures are preserved.](3fs/placement.png)](3fs/)

**Start with [the five-node case](3fs/).** Every node can meet two peers, but the requested placement requires it to meet four. The original command tries twice, logs both failures and returns success without writing a matrix. The candidate propagates the last error. Two other cases genuinely recover on a third attempt.

## Inspect the comparisons

| Study | Paired evidence | Where the evidence stops |
|---|---|---|
| [DeepSeek 3FS](3fs/) | [32 CLI runs](3fs/results.csv) with HiGHS. Five silent failures became visible in 14 structural pairs. Seven valid matrices per version passed independent checks. | Two additional time-limit probes depend on the host. Existing output files can survive a failed rerun. |
| [DeepSpec](deepspec/) | [24 cases in four variants](deepspec/cases.csv). [#100](https://github.com/deepseek-ai/DeepSpec/pull/100) cut input reads from 33 to 27 on six clean conversions. [#101](https://github.com/deepseek-ai/DeepSpec/pull/101) allowed four repaired inputs to retry in place. | All variants still request a first line when the limit is zero or negative. Shard lookups are local substitutes. |
| [Google DeepMind gbench](gbench/) | [19,008 paired decisions](gbench/decisions.jsonl.gz) from 1,056 synthetic scrape pairs. Rejection of non-finite histograms rose from 576/864 to 864/864. Fallback changed 192 passes to failures and 384 failures to passes. | Both versions accepted 24 pairs with both overflow buckets missing. The candidate would change the stress comparison history. |
| [Gemini Cookbook](gemini/) | [34 audio files](gemini/cases.csv) through real FFmpeg. All 28 valid inputs matched direct decoding byte for byte. Four decoder errors reached the CLI after the change. | Two damaged WAVs still returned zero from FFmpeg. The model session and audio device are simulated. |

Separate [Windows fixture check](gbench/windows.md) · [DSH developer trial and dispatch example](https://github.com/VelVet8418/dsh-verdict-lab/tree/main/first-use)

## Check the records

Download the source ZIP or clone the repository. From its root, run Python 3.10+ with Git on PATH.

~~~sh
python -I -B -S -X utf8 verify.py
~~~

The audit works offline. It replays the DeepSpec cases, rebuilds gbench counts from all compressed rows, checks the 3FS traces and verifies audio records and patch digests. Each study explains how to repeat its full experiment. Pin the original file bytes when testing the Gemini diff.

**Scope** · 23 December 2026. These are independent, AI-assisted engineering studies. The inputs were constructed to exercise specific branches. Repeated runs and two platforms check reproducibility, so each scenario counts once. These measurements do not estimate incident rates, rank models or measure GPU speed. The two DeepSpec links point to existing contributions. The other diffs here are proposals for review. No upstream endorsement is implied.

## 中文摘要

先看 [3FS 第 1 组](3fs/results.csv)。五个节点中，每个节点最多和两个同伴配对，却要求覆盖四个同伴。原命令两次求解都失败，没生成矩阵，退出码仍为 0。改动只在用尽重试机会后抛出最后一次错误。另两组直到第三次才找到解，改动前后都能正常输出。

- [DeepSpec](deepspec/) 对照公开的两份 PR、共同基线和本地组合。一个避免越过正数上限继续读，另一个让失败后可以原地重试。
- [gbench](gbench/) 在 Windows、Linux 各跑两轮，逐条结果摘要一致。错误的计数可能使判定偏严，也可能使它偏松。另有一份独立的[换行测试](gbench/windows.md)。
- [Gemini](gemini/) 能把解码器报告的失败传给调用者。只看退出码仍会漏掉两个截断的 WAV。没有连接线上模型或物理音频设备。

上面的命令可离线核对数据。完整实跑方式见各项目目录。本轮聚焦 CPU 侧的结果可信度。这里的数字不能用来估算 GPU 性能或生产事故率。
