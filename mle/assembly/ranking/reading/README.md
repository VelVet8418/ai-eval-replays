# Reading a ranking table under two missing-value rules

> [Fresh confirmation](confirmation/) on 108 previously unseen pairs with the same high output limit. Fully correct pairs rose from 25 to 69 with prefixes. A separate exploratory bit-string format scored 76. [Explore the two samples](https://velvet8418.github.io/ai-eval-replays/mle/assembly/ranking/reading/confirmation/).

On 108 held-out synthetic pairs, precomputing the relevant prefixes helped a reader compare the two sides in both orientations. **At the longer output limit, 44 pairs were completely correct with raw rows and 61 with prefixes.** The direct counting algorithm can solve all 108. Use it for grading.

This is a reading experiment with one API model, `glm-5.3-flash`, on December 24, 2026. It is separate from the [exact calculation on 21 public reports](../) and from any official model rankings. No report contents went to the API. Codex assisted with the design, analysis and documentation.

## What counts as a correct pair?

Two three-file tables have four tasks each. A cell is a success, failure or missing. Compare the number of successes in the first one or two slots under both rules. **Occurrence** removes missing entries within each task, then pads on the right. **File** keeps the position and substitutes zero. For each rule, the requested letter is L, R or T for left, right or a tie.

Every source pair appears in both orientations. Credit requires all four decisions to be correct. Truncated or malformed responses receive zero credit. Swapping the answer consistently is insufficient if the original answer was wrong. The [plan](plan.py) uses 288 unique matrices. Each of 18 strata contains two development and six holdout pairs. The strata balance prefix length and the nine possible ordered outcomes. Their proportions are artificial.

Rows and checklist show the file rows. Columns transposes the table. Prefixes applies both rules in code and selects the slots before asking the model to count. The last intervention removes a reasoning step. None of the inputs supplies the scores or answer letters.

## Complete results

Each row uses 36 development pairs followed by 108 disjoint holdout pairs. All other columns after development describe the holdout only. The 216 calls for one row cover both orientations. Valid means a two-letter response with a stop finish. Tokens include input and output.

| Output cap | Input | Dev / 36 | Both correct / 108 | Consistent / 108 | Exact / 216 | Valid / 216 | Truncated | Tokens |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | Rows | 0 | 1 | 2 | 6 | 30 | 186 | 101,014 |
| 256 | Checklist | 0 | 0 | 1 | 6 | 37 | 178 | 107,777 |
| 256 | Columns | 0 | 1 | 2 | 28 | 62 | 151 | 101,961 |
| 256 | Prefixes | 22 | 64 | 66 | 161 | 210 | 2 | 68,254 |
| 2,304 | Rows | 16 | 44 | 51 | 130 | 208 | 0 | 192,540 |
| 2,304 | Checklist | 9 | 38 | 44 | 123 | 207 | 3 | 188,880 |
| 2,304 | Columns | 12 | 46 | 50 | 140 | 212 | 2 | 202,965 |
| 2,304 | Prefixes | 26 | 61 | 61 | 159 | 210 | 0 | 69,052 |

Both development selections chose prefixes. The [short selection](selection.json) and [long selection](selection-high.json) were fixed before either holdout started. The original [protocol](protocol.md) specified 256 output tokens. Five of the first six development calls hit the limit, prompting an [additional 2,304-token control](budget.md). The added control is exploratory. No successful call was replaced.

| Cap | Prefix wins / losses / same | Difference in percentage points | Paired 95% bootstrap interval | Two-sided sign test |
| ---: | --- | ---: | --- | ---: |
| 256 | 63 / 0 / 45 | +58.33 | +50.93 to +65.74 | 2.17e-19 |
| 2,304 | 37 / 20 / 51 | +15.74 | +3.70 to +27.78 | 0.0331 |

At 256, truncation dominates the raw row results. At 2,304, neither rows nor prefixes was truncated. Prefixes used 64.1% fewer reported holdout tokens and got 34 of 48 strict-reversal orientations correct, compared with 24 for rows. Raising the limit did not consistently help prefixes. Eighteen pairs improved and 21 regressed. Each budget used separate completions. Intervals use 20,000 within-stratum paired resamples. The sign tests describe paired differences, without multiplicity adjustments. They do not establish general model quality or API speed.

## Reproduce without a model call

Use Python 3.12 with the standard library. Run from this directory.

```sh
python -I -B -S -X utf8 plan.py
python -I -B -S -X utf8 verify.py
```

The first command regenerates the 1,152 distinct prompts shared by the two budgets. The verifier recomputes the reference using a row-by-row counter, checks the saved development choices, and reconstructs [all scores](result.json) from [finite labels](labels.json.gz). It compares the complete result with the saved JSON. It cannot re-parse model text because no free text is included. The decompressed label SHA-256 is `cfa9d19ec645f9b6e6b0c09cb8c77d15e3f8de122a8a97b6776e170bff0989c3`.

These two budgets produced 2,304 successful calls in 2,319 recorded attempts. Thirteen previous attempts have no HTTP status and two returned 429. A zero in `previous` means no recorded HTTP status. Successful calls reported 1,387,872 tokens. We requested temperature 0.1 and disabled thinking. Provider-side internals and costs are unknown. Failed, invalid and truncated attempts are retained in the accounting.

## 中文摘要

先用 36 对开发题选展示方式，再在 108 对独立留出题上验收。每题左右交换做两次，每次同时回答两条缺失规则，四项都正确才得分。输出上限 256 时，普通行表答对 1 对，预取前缀答对 64 对。行表有 186 次截断，差异受限额影响。追加的 2,304 上限下，两组均无截断，分别答对 44 对和 61 对。预取前缀多对 17 对，消耗的留出 token 少 64.1%。

预处理已经执行了按列删除缺失或按原位置补零的规则，模型只需计数和比较。直接编程可以全部精确算出。这组数据衡量的是合成任务中的展示方式，不代表模型排行榜或公开报告的实际错误率。两端离线重算一致。
