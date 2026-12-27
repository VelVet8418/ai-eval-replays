# Five files can hold nineteen complete rounds

**One small file makes the difference between zero complete rounds and nineteen.** Four public MLE-Bench reports contain 1,474 results for the same 71 competitions. The fifth contains 80 results for the other four. Treating one file as one seed would lose the structure in this example.

[Try switching off E](https://velvet8418.github.io/ai-eval-replays/mle/assembly/multiseed/?lang=en) · [Save the single-file explorer](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/mle/assembly/multiseed/index.html) · [Six tiny regression cases](placement_cases.py) · [中文摘要](#中文摘要)

This is the five-group AIDE o1-preview example in [the original design, #104](https://github.com/openai/mle-bench/pull/104). [Lakshmi-Chakradhar-Vijayarao’s reply on #169](https://github.com/openai/mle-bench/pull/169#issuecomment-8069838305) explains why it belongs beside the [earlier case with three files per experiment](../). The competition bootstrap is their proposal. This study checks how observations reach that computation.

## Count before averaging

The aggregator sorts file paths, keeps the within-competition order and takes each competition's first available result, then its second, and so on. A complete position needs an observation for each of 75 competitions. This specifies a positional grouping. It does not recover the original identity of a missing run.

| Competitions with this pattern | A | B | C | D | E | Records per competition |
|---:|---:|---:|---:|---:|---:|---:|
| 55 | 3 | 6 | 6 | 6 | 0 | 21 |
| 7 | 2 | 6 | 6 | 6 | 0 | 20 |
| 6 | 3 | 5 | 6 | 6 | 0 | 20 |
| 4 | 0 | 0 | 0 | 0 | 20 | 20 |
| 2 | 3 | 6 | 6 | 5 | 0 | 20 |
| 1 | 3 | 4 | 6 | 6 | 0 | 19 |
| **Total records** | **206** | **418** | **426** | **424** | **80** | **1,554 total** |

Only **288** distinct file and competition cells contain a record. Collapsing each cell to one result would discard **1,266** additional observations. Without padding there are 19 complete positions, using 1,425 results. Positions 20 and 21 have 74 and 55 observations. Filling them to 75 would require one and twenty zeros respectively.

## What the choice changes

Both pinned scripts give the same existing statistics. Only the proposal adds a standard error across competitions. The first and padded rows use the normal upstream entry points. The last-19 row takes a separate trailing window per competition using the original path order. It is a descriptive control motivated by the [runs documentation](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/runs/README.md#L16-L22).

| Rule | Medal outcomes | Rate | Seed SEM in points | Proposed competition SE in points |
|---|---:|---:|---:|---:|
| First 19, original paths | 244 / 1,425 | 17.12% | 0.61 | 3.31 |
| All 21 with trailing zeros | 263 / 1,575 | 16.70% | 0.66 | 3.24 |
| Last 19 per competition | 240 / 1,425 | 16.84% | — | — |

Six of seven percentage totals changed between the two 19-position windows. Valid submissions remained at 1,186. The comparison cannot tell us which attempts failed due to hardware or which were used in a historic leaderboard entry.

Reversing the command-line arguments left every report unchanged. Reassigning file contents to the sorted names is a different operation. Across all **120 permutations**, the first 19 positions had 238–244 medals. Moving only E had no effect on the per-position totals, so [the record](observations.json) retains 24 matrices. All padded 21-position totals were invariant. These comparisons measure sensitivity to a hypothetical change in assignment.

## Why two tiny file examples matter

- If the first file has three results for A and the second has three for B, the default policy can form three full rounds, even though neither file covers both competitions.
- Suppose one file contains A1 and the next contains A0 and B1. Here 1 means a medal and 0 an observed loss. The upstream first position is A1 and B1. The same flattened stream also comes from one file containing A1 and A0 followed by a file containing B1. The seven fields do not say which A belongs with B. Recording an explicit B0 in the first file changes the first position to A1 and B0.

[Six source-level cases](placement_cases.py) exercise both cases, the path sort, missing competitions, limits and padding. They describe the current contract without choosing a policy for new submissions. Both versions passed all six on Windows and Linux.

## Verify and rerun

[The standard-library verifier](verify.py) reconstructs every nonempty subset’s minimum and maximum capacity from the histogram. It checks the ordered totals and rederives the means and seed SEMs. For a fixed set of 75 competitions the conditional standard deviation of the resampled percentage is `100 × pstdev(p) / sqrt(75)` with `p` the list of per-competition success fractions. Across seven metrics at 19 and 21 positions the largest difference from the proposal’s 10,000 draws was 0.029231 percentage points. [Negative controls](test_offline.py) alter the decoded results. The offline check cannot rederive individual scores from aggregates.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 build.py --check
~~~

The [base](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/experiments/aggregate_grading_reports.py) and [proposal](https://github.com/openai/mle-bench/blob/8d3d3a013f98d4d407fa8773fd29a737d2010786/experiments/aggregate_grading_reports.py) run on a seven-field projection. At the base revision the experiment index resolves to 300 bytes containing unresolved merge markers, as reported in [#168](https://github.com/openai/mle-bench/issues/168). The replay uses the [earlier index](https://github.com/openai/mle-bench/blob/866390e759ef4eaa3ae19fc7d3d4f3c9cd0f5631/runs/run_group_experiments.csv) to identify the five groups. All five Git LFS pointers and the split blob agree across those two trees. It checks the [object hashes](inputs.json) before using the files. It passes projections directly to `main` and makes no claim about the experiment-ID lookup.

Each host ran 28 calls to `main` across the two versions, seven settings and two argument orders. It also ran the upstream seed builders across 120 assignments, 31 nonempty subsets and three out-of-range requests per version. Windows and Linux [matched byte for byte](hosts.json). The assignment check changes the concatenation of the five already-read groups. The initial path sort uses real files.

Review third-party code before use. To repeat the [source run](rerun.py) in a clean Python 3.12.4 environment with NumPy 2.5.5 and SciPy 1.18.1, run

~~~sh
python -I -B -X utf8 rerun.py --fetch
python -I -B -X utf8 placement_cases.py /path/to/experiments/aggregate_grading_reports.py
~~~

Add `--repo /path/to/mle-bench` to read both Git trees locally if the public tree API is rate-limited. The raw scripts, mapping and reports still require network access. An optional `--prepared DIR` replaces `--fetch` for an existing local projection containing `A.json` through `E.json`, `split75.txt`, `base.py` and `head.py` with the pinned digests. Only hashes, aggregate counts, synthetic cases and independent verification code are included here.

## 中文摘要

[交互演示](https://velvet8418.github.io/ai-eval-replays/mle/assembly/multiseed/?lang=zh)里试着关掉 E。前四份报告虽然有 1,474 条记录，却只覆盖 71 场比赛。E 恰好覆盖另外 4 场。五份一起用，就能按每场的出现次序拼出 19 个完整轮次，第 20 和第 21 轮分别缺 1 条和 20 条。

原始路径下，每场取前 19 条有 244 条获奖，取后 19 条有 240 条获奖。交换文件内容所对应的路径，前 19 条的获奖总数在 238 到 244 之间。只调换命令行参数顺序不会产生这个变化。两版原有统计结果完全一致。这组复验只能说明取数方式会影响结果，不能推断真实运行编号或历史榜单应当如何调整。

Independent verification with OpenAI Codex, 27 December 2026. [Sources and terms](../../../NOTICE.md)
