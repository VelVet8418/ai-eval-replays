# AI evaluation replays

When can an automated run look successful while its result is missing or incomplete? Each study pins the source revision, changes one behavior and records what still goes wrong.

[Open the bilingual explorer](https://velvet8418.github.io/ai-eval-replays/) · [Download the offline explorer](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/index.html) · [Run the checks](#check-the-records) · [中文摘要](#中文摘要) · [Patch manifest](patches.json) · [Sources and changes](NOTICE.md)

[![DeepSeek 3FS, 14 structural pairs. Five false successes become reported failures. Seven valid matrices and two already reported failures are preserved.](3fs/placement.png)](3fs/)

**Start with [the five-node case](3fs/).** Every node can meet two peers, but the requested placement requires it to meet four. The original command tries twice, logs both failures and returns success without writing a matrix. The candidate propagates the last error. Two other cases genuinely recover on a third attempt.

The [interactive explorer](https://velvet8418.github.io/ai-eval-replays/) puts all eight studies side by side. Open a row to inspect the values behind it, or download the HTML to use it offline in English or Chinese.

## Upstream work

| Contribution | Evidence sent |
|---|---|
| [DeepSeek 3FS #539](https://github.com/deepseek-ai/3FS/pull/539) | Report exhausted placement retries. [Two platforms](3fs/) reproduced the same CLI traces. |
| [Gemini Cookbook #1700](https://github.com/google-gemini/cookbook/pull/1700) | Surface decoder errors. [34 audio fixtures](gemini/) agreed on PCM and CLI outcomes on both platforms. |
| [DeepMind gbench #142](https://github.com/google-deepmind/gbench/pull/142) | Pin JSONL fixture bytes on Windows. The [98-test file](gbench/windows.md) covers explicit LF and CRLF. |
| [OpenAI MLE-Bench #169](https://github.com/openai/mle-bench/pull/169#issuecomment-7984185781) | Independent review of another author's PR. All 224 existing numeric fields matched. [Author's reply](https://github.com/openai/mle-bench/pull/169#issuecomment-7984509787). |

Follow those threads for review or merge status. The histogram proposal below is separate from gbench #142.

## Inspect the comparisons

| Study | Paired evidence | Where the evidence stops |
|---|---|---|
| [DeepSeek 3FS](3fs/) | [32 CLI runs](3fs/results.csv) with HiGHS. Five silent failures became visible in 14 structural pairs. Seven valid matrices per version passed independent checks. | Two additional time-limit probes depend on the host. Existing output files can survive a failed rerun. |
| [DeepSpec](deepspec/) | [24 cases in four variants](deepspec/cases.csv). [#100](https://github.com/deepseek-ai/DeepSpec/pull/100) cut input reads from 33 to 27 on six clean conversions. [#101](https://github.com/deepseek-ai/DeepSpec/pull/101) allowed four repaired inputs to retry in place. | All variants still request a first line when the limit is zero or negative. Shard lookups are local substitutes. |
| [DeepSeek DeepInfer](deepinfer/) | Among 17,600 paired integer decisions, normalizing the minus sign corrected 1,098 false accepts and 2 false rejects. No decision regressed on the grid. | The separate cutoff test still had 2 errors in 8 trials. The 8,800 distinct strings deliberately stress sign handling. |
| [OpenAI GPT-OSS](gpt-oss/) | [34 paired reports](gpt-oss/rows.jsonl). The candidate restored 12 missing scores, removed six spurious zeros and left the other 16 summaries unchanged. | The same display can still denote 0.0 or 0.0004. A custom metric named Score can still duplicate the main label. |
| [OpenAI MLE-Bench](mle/) | [21 pairs of experiment groups](mle/paired.csv) from 21 public reports. Drawing the same competitions for both sides gave a spread of 1.39–2.87 percentage points for the any-medal gap. Drawing independently gave 7.55–7.84 points. | Missing scores and the population of competitions matter. This conditional analysis cannot rank models or predict fresh runs. |
| [Google DeepMind gbench](gbench/) | [19,008 paired decisions](gbench/decisions.jsonl.gz) from 1,056 synthetic scrape pairs. Rejection of non-finite histograms rose from 576/864 to 864/864. Fallback changed 192 passes to failures and 384 failures to passes. | Both versions accepted 24 pairs with both overflow buckets missing. The candidate would change the stress comparison history. |
| [Gemini Cookbook](gemini/) | [34 audio files](gemini/cases.csv) through real FFmpeg. All 28 valid inputs matched direct decoding byte for byte. Four decoder errors reached the CLI after the change. | Two damaged WAVs still returned zero from FFmpeg. The model session and audio device are simulated. |
| [Moonshot AI Kimi](kimi/) | [35 paired BEAM schedules](kimi/runs.csv). On the 26 replacement schedules, 9 partial means were too high, 9 too low and 8 correct. The candidate matched the current-only mean in all 26. | The other 9 probe checkpoint edge cases. Both versions kept stale scores when a legacy checkpoint lacked completion IDs. The judge is a deterministic stub. |

[Single-GPU validation plan](hardware/) · [Replication records](replication.json) · [UTF-8 read-ahead experiment](deepspec/read-ahead/) · [Windows fixture check](gbench/windows.md) · [DSH developer trial and dispatch example](https://github.com/VelVet8418/dsh-verdict-lab/tree/main/first-use)

## Check the records

Download the source ZIP or clone the repository. From its root, run Python 3.10+ with Git on PATH.

~~~sh
python -I -B -S -X utf8 verify.py
~~~

The audit works offline. It checks the Kimi schedules using exact fractions and exercises the proposed GPU evidence checker with synthetic data. It replays the DeepSpec cases, rebuilds gbench counts from all compressed rows, checks the 3FS traces, independently recomputes MLE-Bench distributions and verifies audio records and patch digests. It also checks the DeepInfer grid against closed-form counts and validates the GPT-OSS table rows. Each study explains how to repeat its full experiment. To regenerate the explorer from the checked-in data, run `python -I -B -S build.py` in the root. Pin the original file bytes when testing the Gemini diff.

**Scope** · 23 December 2026. These are independent, AI-assisted engineering studies. The diagnostic inputs were constructed to exercise specific branches. The separate MLE-Bench study uses public grading reports. Repeated runs and two platforms check reproducibility, so each scenario counts once. These measurements do not estimate incident rates, rank models or measure GPU speed. The two DeepSpec links point to existing contributions. The table above identifies the three additional submissions and the independent review. Remaining candidates are local studies. No upstream endorsement is implied.

## 中文摘要

[在线查看八项研究](https://velvet8418.github.io/ai-eval-replays/)，也可[下载双语互动页](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/index.html)，用浏览器在本地打开。每项都能切换中英文，逐条看原始数值和适用范围。

先看 [3FS 第 1 组](3fs/results.csv)。五个节点中，每个节点最多和两个同伴配对，却要求覆盖四个同伴。原命令两次求解都失败，没生成矩阵，退出码仍为 0。改动只在用尽重试机会后抛出最后一次错误。另两组直到第三次才找到解，改动前后都能正常输出。

- [DeepSpec](deepspec/) 对照公开的两份 PR、共同基线和本地组合。一个避免越过正数上限继续读，另一个让失败后可以原地重试。
- [DeepInfer](deepinfer/) 对 8,800 条不同格式的整数各比对两个参考答案，纠正 1,098 次误收和 2 次误拒。另测的 8 条截断样例仍有 2 次误收。
- [OpenAI GPT-OSS](gpt-oss/) 在 34 组真实渲染对照中补回 12 处漏显的主分数，去掉 6 处把缺失值显示为零的情况，16 组保持不变。
- [OpenAI MLE-Bench](mle/) 复算了 21 份公开评分报告。固定原有三次运行，比较两个实验时，是否抽到同一组比赛会显著影响估计的波动范围。缺失项按零计与只保留双方记录都齐全的比赛，最大差异为 6.01 个百分点。两种口径覆盖的比赛不同。
- [gbench](gbench/) 在 Windows、Linux 各跑两轮，逐条结果摘要一致。错误的计数可能使判定偏严，也可能使它偏松。另有一份独立的[换行测试](gbench/windows.md)。
- [Gemini](gemini/) 能把解码器报告的失败传给调用者。只看退出码仍会漏掉两个截断的 WAV。没有连接线上模型或物理音频设备。
- [Kimi](kimi/) 的 26 组限量续跑中，原版 9 组均分偏高、9 组偏低、8 组相等。另 9 组诊断保留旧记录缺少标识时仍会混入过期分数的例子。

已向 3FS、Gemini、gbench 各提交一份修改，在 OpenAI MLE-Bench #169 公开复核了他人的提案。可在[上游记录](#upstream-work)查看进展。[单卡计划](hardware/) 提议申请一张 80 GB 级 GPU，最多四个 GPU 小时。目前只用合成记录测过校验程序。

上面的命令可离线核对数据。完整实跑方式见各项目目录。本轮聚焦 CPU 侧的结果可信度。这里的数字不能用来估算 GPU 性能或生产事故率。
