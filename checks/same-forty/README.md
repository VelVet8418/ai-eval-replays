# Same 40 questions. A different verdict?

[Explore in English](https://velvet8418.github.io/ai-eval-replays/checks/same-forty/?lang=en) · [中文交互](https://velvet8418.github.io/ai-eval-replays/checks/same-forty/?lang=zh) · [中文说明](#中文说明) · [Download the single file](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/checks/same-forty/index.html)

A gets 34 of 40 questions right. B gets all 40 right. Leave their answers alone. In a second group, change one unscored response into an actual wrong answer. The primary scores in **both** groups stay fixed. Why can the verdict change?

Try [six wrong](https://velvet8418.github.io/ai-eval-replays/checks/same-forty/?lang=en&case=6.12.6.0) and press the plus button once. The second group goes from six actual errors to seven. The first group's exact two-sided McNemar p stays 0.03125 and its 95% interval for B minus A stays [1.81, 26.76] percentage points.

| Second group, A versus an all-correct B | Primary adjusted p for the first group | Adjusted p on jointly scored questions | Recorded baseline verdict | Recorded candidate verdict |
|---|---:|---:|---|---|
| All correct | 0.0625 | 0.0625 | Inconclusive | Inconclusive |
| 12 unscored | 0.03125 | 0.0625 | B higher | Inconclusive |
| 6 wrong and 6 unscored | 0.03125 | 0.0625 | B higher | Inconclusive |
| 7 wrong and 5 unscored | 0.03125 | 0.03125 | B higher | B higher |
| 12 wrong | 0.03125 | 0.03125 | B higher | B higher |

When all disagreements favor one side, the raw p for six wins is 2/64. The smaller of two p-values is doubled under Holm adjustment and capped at 1. The other adjusted p is the larger of its own raw p and that first adjustment. In the primary analysis, twelve missing scores count as zeros, so the other group's p is only 2/4096. When only jointly scored pairs count, six true errors give a tie in raw p-values. Seven put the other group first again.

## What was measured

The [baseline comparison](https://github.com/google-deepmind/gbench/blob/2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee/gbench/compare.py) recomputes the multiple-test adjustment but skips the second verdict check on rows whose own scores are complete. A local candidate asks whether the same side wins in both passes on **every** comparable row. It keeps the original family of tests. If a group has no jointly scored pairs, that group's recheck p is set to 1. This choice is a proposal. A win requires adjusted p below 0.05 and a 95% interval excluding zero.

The recorded primary scores, intervals and primary adjusted p-values agree between versions. The recheck column is calculated independently by this replay. Its number is not a replacement for the saved primary `p_holm`. Both displayed decisions come from the recorded results.

- Five first-group margins (5 through 9), with both A/B orders.
- In the second group, 0 through 20 zeros with every possible split into real errors and unscored replies. There are 231 such splits. Two more settings use the first group alone or include a second group with no joint scores.
- 5 × (231 + 2) × 2 = **2,330 settings per version**. Exactly 198 first-group wins became inconclusive, 99 in each direction. Another 1,610 wins and 522 inconclusive decisions held. Every change involved six first-group wins. In the ordinary two-group design, a change also required at least seven zeros in the other group and fewer than seven genuine errors. The no-joint-score case changed in both directions too.
- Each setting uses synthetic replies. The design concentrates on the threshold. These counts cannot estimate error rates on real workloads. Inconclusive results do not establish equality.

Two model labels use the same `custom_jsonl` evaluator. The [upstream test fixture](https://github.com/google-deepmind/gbench/blob/2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee/tests/test_compare_runs.py) generates 239 distinct input profiles per version and runtime using local replies and simulated request failures. Each comparison invokes the Python API and the CLI entry point, checks the saved JSON against the API result, and checks the printed table against the formatter. No model service, GPU, judge or container is needed.

## Offline checks

Use Python 3.11 or newer in this directory. These commands use only the standard library.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_records.py
python -I -B -S -X utf8 build.py --check
~~~

`observations.json` contains the selected fields from both runs and a digest pair for each runtime. The full table comes from Linux Python 3.12.4. Linux Python 3.11.14 and Windows Python 3.12.4 gave matching streams of selected fields. The Linux runs used pytest 9.1.1 and Windows used pytest 9.2.0. Host-specific paths, logs, timings and prompts are omitted.

`verify.py` reconstructs the paired counts, exact p-values and intervals. It computes each adjusted p by testing the singleton and its intersection with the other hypothesis. It checks the observed verdicts, explanations, field streams and runtime digests. `test_records.py` alters every focus row and each present second row in turn, then checks incomplete, malformed and inconsistent records. `build.py` regenerates the single file. Omit `--check` to write it.

Open `index.html` directly in a browser with JavaScript enabled. It makes no background network requests. On the hosted page, the URL stores the language and four integers in the order `wins.zeros.wrong.swap`. A zero count of −1 means a single group and −2 means disjoint scoring. Downloads include a schema and the SHA-256 of the full observations. The exported replay is a projection of those observations.

## Repeating the baseline with gbench

In a separate checkout of [gbench at 2bbf4a3](https://github.com/google-deepmind/gbench/tree/2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee), use the project's test environment with LF line endings. Run the probe from that checkout, replacing the paths below. The output path must be new. Run without Python optimization. The probe uses the pinned fixture's private interface. A quick `--small` run after the output path exercises 48 settings and does not produce a full verification file.

~~~sh
python -B /path/to/same-forty/forty_probe.py /path/to/new-baseline.json
python -I -B -S -X utf8 /path/to/same-forty/verify.py --compare base /path/to/new-baseline.json
~~~

The candidate is local. Its recorded run can be checked without installing gbench. A separate source-level rerun of that version would need the exact candidate checkout. The checker also accepts `--compare candidate` with a matching full probe output. The reference implementation in `verify.py` uses only the stated rule and generated counts.

| SHA-256 | Baseline | Local candidate |
|---|---|---|
| Comparison module | `64ed7b0e214a61699d69471c7e41af8cdaae8f800bf29c0041837782b5e409f2` | `21e83c82a474cccdc6151ec9fecafb3ed3a2cddbc85d3aa57f703aa93522ab80` |
| Fixture file | `51ad60c2b1456c51969eba23fcc400a60271fcac7da94cb8c0c310a518c350f3` | `cb6f62ceaece05f49d5067b277cb7e3bec7db0d7bf93154499a775d54d05ce5a` |

## 中文说明

打开 [6 道错答的记录](https://velvet8418.github.io/ai-eval-replays/checks/same-forty/?lang=zh&case=6.12.6.0)，点一次加号。目标组仍是 A 答对 34 道、B 答对 40 道，另一组仍有 12 道计零。只把其中一次未评分改为真实错答，候选结论就从无明确差异变成 B 更高。

原因在两组一起做的 Holm 校正。目标组有 6 题只有 B 答对。若只保留双方都得到评分的题，另一组有 6 道错答时两组并列，目标组校正 p 为 0.0625。另一组有 7 道错答时，它的原始 p 更小，目标组校正 p 降到 0.03125。候选要求两次计算都指向同一方。无共同评分题时仍保留该组，用 p = 1 复核，这条规则还需要讨论。

每个版本、每个运行环境都执行了 2,330 组配对比较，合成数据覆盖两种 A/B 顺序。198 个目标组判决改变，1,610 个保留胜出，522 个仍无明确差异。样本集中在判定门槛附近，不能估计实际模型的误判率。页面展示的是本地候选，两个版本保存的主分析分数、区间与校正 p 都相同。复核列的校正 p 另由本页独立计算。

可直接打开 `index.html`，按方向键调节滑块，切换语言或下载记录。上面的三条离线命令依次核对统计结果、拒绝被改坏的数据、检查网页是否能从原始材料逐字节重建。原版探针需要另备指定版本的上游测试环境。这里未附本地候选补丁，也未调用真实模型或容器。

OpenAI Codex assisted with the implementation, tests and writing. OpenAI Codex 协助实现、复验和撰写。
