# Can a missing row reverse a pairwise ranking?

> [Try three input formats](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/reading/confirmation/) or [inspect the new 648-request comparison](reading/confirmation/). These synthetic reading tasks are separate from the report comparisons below.

**No strict reversal occurred with the original paths or any of the six shared file orders.** When each side could choose its own order, eight comparisons reversed at *k* = 1. All eight involve the same anonymous group pair and the same metric. None involve a medal metric.

[Try the interactive comparison](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/) · [Offline page](index.html) · [Native cross-check](NATIVE.md) · [Input histograms](../patterns.csv) · [Assembly rules and original reports](../README.md) · [Exact counts](result.json) · [Offline verifier](verify.py) · [2,304 synthetic table readings](reading/) · [中文摘要](#中文摘要)

## Where the eight reversals come from

The [21 public reports](../../inputs.json) form seven groups of three files. File labels 1, 2 and 3 follow sorted paths within each group. Assign E02's files in order **213** and E06's in **123**. Hold these assignments fixed while switching the scoring rule. For the first position of `above_median`, the denominator is 75 competitions.

| Rule | E02 | E06 | Higher total |
|---|---:|---:|---|
| Occurrence | 49 | 47 | E02 |
| File | 46 | 47 | E06 |

E02 has 46 tasks with pattern `111`, two with `1--` and one with `1-0`. In order 213, all three of those last successes follow a missing entry. Occurrence takes the first observed value per task. File keeps a zero in each missing slot. The other E02 orders that reverse the comparison are 231, 312 and 321, each moving from 48 to 46. E06 stays at 47 for orders 123 and 132. Four choices times two yield the eight reversals.

## All anonymous group comparisons

Compare each of 21 unordered group pairs on each of seven metrics. Path order uses 123 for all groups. Shared applies each permutation to every group. Independent allows all 36 pairs of permutations for each group pair. Each scope contains the preceding one, so do not sum them. Assignments change the contents under sorted filenames. Reordering command-line arguments alone does not implement these assignments.

A **flip** requires opposite nonzero signs for the two score differences. A **split** starts tied under occurrence and becomes strict under file. **Created** means a strict difference becomes a tie. The last two columns preserve a strict order or a tie. These categories partition each row.

| Scope | k | Comparisons | Flip | Split | Created | Same strict | Still tied |
|---|---:|---:|---:|---:|---:|---:|---:|
| Path | 1 | 147 | 0 | 3 | 0 | 121 | 23 |
| Path | 2 | 147 | 0 | 3 | 0 | 135 | 9 |
| Path | 3 | 147 | 0 | 0 | 0 | 142 | 5 |
| Shared | 1 | 882 | 0 | 10 | 1 | 738 | 133 |
| Shared | 2 | 882 | 0 | 16 | 0 | 794 | 72 |
| Shared | 3 | 882 | 0 | 0 | 0 | 852 | 30 |
| Independent | 1 | 5,292 | 8 | 58 | 6 | 4,446 | 774 |
| Independent | 2 | 5,292 | 0 | 84 | 4 | 4,812 | 392 |
| Independent | 3 | 5,292 | 0 | 0 | 0 | 5,112 | 180 |

Each comparison uses unrounded success totals. Both groups have the same denominator, 75 × *k*. Missing entries are padded, and observed failures take a slot under both rules. Groups are anonymous. These hypothetical assignments reuse the same reports and do not establish a change in any published leaderboard. The two scoring rules model different meanings of a run. Neither describes a change between two PR revisions.

## Exact counts on a separate synthetic grid

Each of 12 cells across three files and four tasks has three states, missing, observed failure or success. All 531,441 matrices are equally weighted before selection. For each *k*, keep a matrix only if at least one task has at least *k* observations. Both sides must qualify. Each pair consists of **different ordered matrices**. Reversing a pair counts separately. The denominator for each score is 4 × *k*.

| k | Eligible matrices | Ordered pairs | Flip | Split | Created | Same strict | Still tied |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 531,440 | 282,427,942,160 | 12,040,745,472 | 42,056,236,512 | 47,461,418,752 | 145,638,950,526 | 35,230,590,898 |
| 2 | 529,040 | 279,882,792,560 | 10,645,076,048 | 33,274,568,688 | 36,638,925,284 | 177,298,422,718 | 22,025,799,822 |
| 3 | 401,120 | 160,896,853,280 | 0 | 0 | 0 | 132,973,166,380 | 27,923,686,900 |

The verifier combines the 27 one-task patterns four times. Its state tracks both success totals and whether any task has reached *k* observations. After selection there are only 15, 35 and 13 distinct score pairs for the three prefixes. For bins of sizes *a* and *b*, count *a × b* pairs across bins and *a × (a − 1)* inside one bin. This calculates exact multiplicities without iterating over hundreds of billions of pairs. At *k* = 3 every success is retained under either rule. The grid does not estimate real-world frequency.

## Reproduce offline

From this directory with Python 3.12 and the parent `patterns.csv` in place, run the following commands. The first verifies the pinned histogram and every saved field. The second prints recomputed JSON without reading the saved result. Use `--patterns PATH` for a different location of the same histogram.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 verify.py --emit
~~~

In `result.json`, each joint row stores occurrence total, file total and multiplicity. Each report flip lists metric, left group, right group, left order, right order, left occurrence and file totals, then right occurrence and file totals. No upstream code runs. OpenAI Codex assisted with the independent calculation and documentation.

## 中文摘要

另有[读表实验](reading/)，以相同的合成题比较四种输入格式和两档输出上限。它与本页的公开报告统计独立。

按原始路径或七组共用同一种排列，三个前缀长度都没有严格排名翻转。每组分别选顺序时，第一轮的 5,292 次比较中有 8 次翻转，都来自 E02 与 E06 的同一个指标。原路径下，第一轮和前两轮各有 3 次平局被拆开。这里比较的是两种缺失值处理规则，不能据此宣称公开榜单发生变化。合成部分对 531,441 个矩阵的分数分布做精确加权，排除自身配对，并将严格翻转、平局拆开与形成平局分别统计。
