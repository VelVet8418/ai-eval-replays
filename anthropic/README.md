# Why does 8/12 beat 10/12?

Anthropic's skill-creator optimizer ranks descriptions by how many queries pass. Its HTML report highlights the right winner, but the Train and Test columns count correct attempts. **The two rankings can reverse.** The local [display patch](report.patch) names both measures and keeps the optimizer unchanged.

| Description | Correct attempts on each held-out query | Queries passed | Original Test cell | Selected |
| --- | --- | ---: | ---: | --- |
| A | 2, 2, 2, 2 | 4/4 | 8/12 | Yes |
| B | 3, 3, 3, 1 | 3/4 | 10/12 | No |

At the default three attempts and 0.5 trigger threshold, two correct attempts suffice for each query. B makes fewer mistakes overall, but two of them fall on the same query. The report says A won with 4/4 and shows 8/12 beside A. The proposal prints both fractions in each cell, with units.

## 8/12 为什么赢了 10/12？

Anthropic 的 skill-creator 优化器按通过的题数选优，HTML 报表里的训练集和测试集列却按答对的尝试次数计算。上表中，A 的四道题每题都答对两次，因此四题全过。B 共答对十次，但最后一题只答对一次，所以只有三题通过。**选优和高亮都正确，表格缺少计数单位，容易让人误读排名。** 本地补丁同时展示通过题数和正确尝试次数，保留原有选优规则和逐题结果。

每题尝试三次时，四道题有 256 种正确次数向量。排除自身配对和反向重复后，32,640 对中有 504 对严格反向。这里把每个次数向量等权计入。真实任务中的发生概率未知。全部结果来自本地预设布尔值，未调用模型。可单独运行 verify.py 复核表格，或用上游三个脚本运行 replay.py。

## What was counted

The upstream split puts two positive and two negative queries in the held-out set from ten synthetic queries. The six training queries always fail so a second iteration can run. For positive queries the trigger rate must be at least 0.5. For negatives it must be below 0.5. This matters for even trial counts. Each coordinate records correct attempts, including correct non-triggers on negatives.

| Attempts per query | Count vectors | Unordered pairs | Same strict ranking | Opposite strict ranking | Queries tie only | Attempts tie only | Both tie |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 16 | 120 | 93 | 0 | 0 | 0 | 27 |
| 2 | 81 | 3,240 | 2,030 | 56 | 641 | 234 | 279 |
| 3 | 256 | 32,640 | 21,708 | 504 | 6,510 | 1,596 | 2,322 |
| 5 | 1,296 | 839,160 | 557,001 | 23,940 | 190,890 | 29,232 | 38,097 |

[Grid](grid.csv) contains one real scoring and rendering pass per vector. [Summary](summary.csv) compares distinct vectors within each stratum arithmetically. All vectors have equal weight, irrespective of how many attempt sequences produce each count. These counts cannot estimate incidence in use. [Examples](examples.csv) separately exercise two full iterations, reversing A and B, testing a query tie and checking a clear win. A query tie retains the earlier iteration.

## Reproduce offline

Use Python 3.10+ with assertions enabled. To verify the CSVs alone, run the first command. The second also needs the LF copies of the following files from [anthropics/skills at 719bc4d7](https://github.com/anthropics/skills/tree/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/scripts) in one directory. The replay checks their SHA-256 digests before execution.

~~~sh
python -I -B -S verify.py
python -I -B -S replay.py /path/to/skills/skill-creator/scripts --check
~~~

- [run_eval.py](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/scripts/run_eval.py#L183-L258) receives completed local futures in submission order. The worker never executes. The original scorer computes triggers, thresholds and query outcomes.
- [run_loop.py](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/scripts/run_loop.py#L216-L240) performs the split, builds history and selects the winner. The project location, skill metadata and description improvement are fixed locally.
- [generate_report.py](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/scripts/generate_report.py#L205-L264) renders the original and the in-memory proposal. Checks cover the summary, both columns, highlight, unchanged query cells and unchanged input. The replay compares the generated diff with the saved patch. Omit --check to regenerate the four output files.

Windows and Linux independently reproduced all three tables and the patch from the same scripts. The patch was also applied in a disposable copy. An offline Chromium check of the first example at 360 and 1,366 pixels confirmed both fractions, the selected row and the query marks after removing external font links. No live Claude session, external judge or hosted service was used. This study covers completed runs with a held-out set. It makes no claim about model performance, failed workers or empty histories.

The [Apache 2.0 license](LICENSE-Anthropic.txt) accompanies the proposed changes and minimal upstream context. The upstream scripts are supplied separately. Related proposals reviewed include [#1675](https://github.com/anthropics/skills/pull/1675) on unused score variables, [#1926](https://github.com/anthropics/skills/pull/1926) on worker failures and [#2124](https://github.com/anthropics/skills/pull/2124) on empty histories. None of those diffs labeled the two measures in each row. This is an independent local proposal.
