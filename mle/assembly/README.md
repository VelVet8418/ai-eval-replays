# Which report supplies the first result?

**Follow-up** · [The PR author confirmed the path-order correction](https://github.com/openai/mle-bench/pull/169#issuecomment-8069838305) and noted that a file can span several seeds. [Five reports, nineteen complete positions](multiseed/) tests that case and includes six standalone regression examples.

**The order of the files explains two different answers for the same 21 reports.** With the original paths, the two-run E02 any-medal rate is **62.00% in both treatments**. Assign the same three files to names in manifest order and the rates are **61.33% and 60.67%**. This reproduces the numbers in the [PR author's follow-up](https://github.com/openai/mle-bench/pull/169#issuecomment-8019405853) using the file order they subsequently confirmed.

[Interactive matrix](https://velvet8418.github.io/ai-eval-replays/mle/assembly/) · [Offline HTML](index.html) · [Input digests](../inputs.json) · [Aggregated counts](patterns.csv) · [Native rerun](NATIVE.md) · [Independent offline check](verify.py) · [中文摘要](#中文摘要)

**[Can missing entries change a pairwise ranking?](ranking/)** All three prefixes preserved every strict direction under the original paths. With distinct file orders for the two groups, eight first-position comparisons reversed, all for a single pair on the above-median metric. [Try the file orders](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/).

## Two plausible contracts

The upstream [reader](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/experiments/aggregate_grading_reports.py#L198-L220) sorts file paths. For each competition, its [seed builder](https://github.com/openai/mle-bench/blob/3f3a50b15ed3a7362562dd3153bae373dde8f4d5/experiments/aggregate_grading_reports.py#L69-L133) takes the first *k* available rows. With `--pad-missing`, it pads at the end. A missing row consumes no slot. An observed failure consumes one.

Our control inserts an explicit zero for each absent competition **within each file**, before handing the reports to the same code. This treats one file as one run with at most one row per competition. [The prior design in #104](https://github.com/openai/mle-bench/pull/104) also permits seeds distributed across run groups. In that setting, a later file may legitimately supply the missing row. A file-based mode would need an explicit contract and duplicate-ID checks.

In the [two-report example](https://github.com/openai/mle-bench/pull/169#issuecomment-8011881157), A, C and D win in the first report. Only B wins in the second. At *k* = 1, the upstream method gives 100%. Inserting a failure for B in file one gives 75%. Both revisions reproduce this behavior.

## Reconcile the public reports

Seven groups × three files × 75 competitions give 1,575 possible cells, of which 80 are missing. E02 lacks 76 cells and E07 lacks four. Those groups have 22 and one competitions respectively with no row in any file, so both scripts raise a missing-report error without padding. We supplied reports directly, bypassing the experiment index in [#168](https://github.com/openai/mle-bench/issues/168).

The [manifest](../inputs.json) fixes membership and lists reports by digest. Call the original sorted paths 1, 2 and 3 within each group. For E02, digest order is 3, 2, 1. For E07 it is 3, 1, 2. We reproduced that ordering by assigning contents to sorted names. Swapping the original command-line arguments alone has no effect.

| Assignment | Observed rows that change slot across all groups | E02 first two success counts, upstream | Per file | Upstream vs per file |
|---|---:|---|---|---|
| Original paths | 5 | 47, 46 | 47, 46 | 62.00% vs 62.00% |
| Manifest | 6 | 45, 47 | 45, 46 | 61.33% vs 60.67% |

At three positions, both rules keep all the values within each competition. In original path order, all **49 means** and all **49 competition SEs** match. The any-medal seed SEM also matches. Two other seed SEMs change. For E02, both submission existence and validity have counts of **53, 48, 47** under occurrence order and **52, 48, 48** per file. Both have 148 positive observations. Their seed SEMs are **2.475 and 1.778 percentage points** respectively.

| Positions taken in path order | Means changed | Seed SEMs changed | Competition SDs changed |
|---:|---:|---:|---:|
| 1 | 4/49 | 0/49 | 4/49 |
| 2 | 4/49 | 4/49 | 4/49 |
| 3 | 0/49 | 2/49 | 0/49 |

Each denominator counts seven groups × seven percentage metrics. All award metrics agree in original path order at every prefix. The six possible assignments in the [extended replay](NATIVE.md) reuse the same inputs. They measure order sensitivity and do not establish a leaderboard change. The base and PR matched on all 8,064 pre-existing numeric fields in that replay.

## Exhaustive synthetic check

Three ordered files × four tasks have 12 cells. Each cell is absent, a recorded failure or a recorded success. Both pinned upstream seed builders were exercised on all **531,441 matrices** on Linux and Windows. A prefix of length *k* is available if at least one task occurs in at least *k* files. The table excludes unavailable prefixes. At length one the reported seed SEM is zero by convention.

| Positions | Available | Mean changed | Same mean, different seed SEM |
|---:|---:|---:|---:|
| 1 | 531,440 | 251,600 | 0 |
| 2 | 529,040 | 296,080 | 46,914 |
| 3 | 401,120 | 0 | 172,184 |

These counts describe the complete toy space. They cannot estimate how often real experiments have missing rows. A [separate exercise with 144 synthetic prompts](reading/) checks how one model followed explicit assembly instructions.

## Reproduce the counts

From the repository root, with Python 3.10+ and no dependencies or network, run

```sh
python -I -B -S -X utf8 mle/assembly/verify.py
python -I -B -S -X utf8 mle/assembly/reading/verify.py
```

[patterns.csv](patterns.csv) contains histograms of three-file patterns per group and metric. For example, `p-01` counts tasks absent from file one, recorded as failures in file two and successes in file three. Task names, outputs and individual scores are omitted. The verifier checks each histogram against [the earlier marginals](../marginals.csv). For the synthetic grid it independently weights 27,405 unordered multisets of four columns by their number of permutations. It compares integer totals and centered sums of squares before rounding. These checks can detect a changed summary. They do not execute upstream code.

For a fresh source run use [these instructions](NATIVE.md) to prepare the pinned scripts, dependencies and Git tree. From this directory, run

```sh
python -I -B patterns.py --repo mle-bench --check
python -I -B native_reports.py base.py head.py --repo mle-bench --check
python -I -B native_grid.py base.py head.py --workers 4 --check
```

## 中文摘要

清单按文件摘要列出分组成员，命令行按路径排序。E02 只取两次时，按清单顺序可以复现上游讨论的 61.33% 和 60.67%。保留原始路径时，两种处理的获奖率都是 62.00%。只颠倒命令行参数不会改变路径排序。

按原路径取满三次，49 个均值和 49 个按比赛计算的标准误均相同。两项运行间标准误从按文件补零的 1.778 个百分点变成按比赛依次取值的 2.475 个百分点。上游允许一次运行跨多个文件，因此按文件补零需要明确前提。这是对输入约定的敏感性复验，不能据此推断官方排名发生变化。

Independent, AI-assisted analysis, December 24, 2026. [Sources and changes](../../NOTICE.md).
