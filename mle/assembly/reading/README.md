# Can a reader tell which missing-row rule applies?

**142 of 144 prompts matched the expected one-character answer** in one application run with `glm-5.3-flash`. Two plain prompts returned invalid answer formats with a length-limit finish. Every valid answer matched its reference. All 144 prompts eventually received HTTP 200. One HTTP 429 required a retry, bringing the total to **145 attempts**.

[Question generator](plan.py) · [Normalized observations](records.csv) · [Offline verifier](verify.py) · [中文摘要](#中文摘要)

## What a question means

A synthetic matrix contains three files in sorted order and four tasks in columns. Each cell is a success (`1`), an observed failure (`0`) or an absent record (`-`). Take the first *k* positions of each task, then sum successes over all tasks.

- Under the **occurrence rule**, a missing cell consumes no position. An observed failure consumes one. Fill empty positions at the end with zero.
- Under the **file rule**, a missing cell consumes a position and scores zero.
- When **unspecified**, return the shared total if the rules agree and `?` if they disagree.

For example, take *k* = 1 with these three files.

```text
A B C D
0 1 0 -
1 0 - 1
0 1 - -
```

The occurrence rule counts one success in B and one in D. The file rule counts B alone. The expected answers are `2`, `1` and `?` respectively. This task asks the model to follow a stated rule. It cannot establish which rule a real experiment needs.

## One observed run

Each variant received 24 prompts per rule. The checklist added a reminder to consider the columns individually and compare both totals. Both variants had the same output constraint. The runner requested a limit of 2,304 tokens per call and kept the first HTTP 200 for each prompt. Only a failed request was retried.

| Rule | Plain correct | Checklist correct | Invalid responses |
|---|---:|---:|---:|
| Occurrence | 24/24 | 24/24 | 0 |
| File | 23/24 | 24/24 | 1 |
| Unspecified | 23/24 | 24/24 | 1 |
| **Total** | **70/72** | **72/72** | **2** |

Of 72 matched matrix–rule pairs, 70 were correct under both prompts, two under the checklist alone, zero under plain alone and zero under neither. Both misses used *k* = 2 on different matrices where the rules disagreed. Both finished with `length`. The observation cannot tell us whether a longer generation would have produced a correct answer. Invalid answers remain in the denominator. HTTP failures are counted separately.

The 144 prompts reuse **24 distinct matrices**. The generator fixes column A to 0, 1, 0 and enumerates the remaining nine cells. It filters for distinct rows, two to four missing cells, a recorded value in each column, at least one recorded value among B–D in each row and a missing cell followed by a recorded value in its column. Within each combination of *k* ∈ {1, 2} and agreement or disagreement, it takes six matrices in digest order. Each matrix appears with all three rules and both instructions.

This is a single run on a deliberately balanced synthetic set. The prompts share data, so 144 observations do not represent 144 independent experiments. The paired counts are descriptive. They do not establish a reliable benefit from the checklist or a comparison across models. This study measures instruction following, with no competition data or leaderboard scores in the questions.

## Verify without an API key

Run from the repository root with Python 3.10 or newer. No network access or third-party packages are needed.

```sh
python -I -B -S -X utf8 mle/assembly/reading/verify.py
```

The command emits one JSON line. The verifier regenerates the prompt set, checks a fixed digest of the set, reads each matrix and rule from the rendered text and independently scores the answer. For each success it compares the number of earlier observed cells in its column with *k* for occurrence order, or the number of earlier files with *k* for file order. This rank calculation checks the generator's prefix calculation. The verifier also checks complete prompt pairs, the normalized CSV digest and the table above.

Each CSV row represents one eventual HTTP 200. The digest is SHA-256 over the UTF-8 encoding of the system text, one LF and the user prompt. `answer_class` stores a normalized single digit as `number_N`, the question mark as `ambiguous` and anything else as `invalid`, after stripping outer whitespace. `finish` is the completion status. `failed_statuses` contains earlier failed HTTP statuses for that digest, or an empty field on first-attempt success. The verifier re-scores the recorded classes. It cannot authenticate the service, recover discarded text or guarantee the same output from another call.

## 中文摘要

这次使用 `glm-5.3-flash`，以 24 个合成矩阵、3 种规则和 2 种提示生成 144 道题。共请求 145 次，其中一次 HTTP 429 重试成功。144 个成功响应中，普通提示答对 70/72，清单提示答对 72/72。两次未通过均因长度限制结束，格式无效，计入未答对。所有格式有效的答案都与独立计算结果一致。

同一矩阵重复用于六道题。这组数据只描述一次应用测量，不能据此判定清单提示稳定更优，也不用于模型排名或推断比赛榜单。上方命令可离线复算，无需 API 密钥。
