# Did the revised scorer stop reading the draft?

[Open the offline comparison](index.html) · [First report](https://github.com/deepseek-ai/DeepInfer/pull/437#issuecomment-8142417326) · [Author’s response](https://github.com/deepseek-ai/DeepInfer/pull/437#issuecomment-8146834546) · [Independent confirmation](https://github.com/deepseek-ai/DeepInfer/pull/437#issuecomment-8147395883) · [中文摘要](#中文摘要)

With 42 as the reference, consider `My draft was 42 but my final answer is 1,029`. The initial version of [danishbhi29’s DeepInfer #437](https://github.com/deepseek-ai/DeepInfer/pull/437) skipped both parts of the grouped number and scored the draft. The author reproduced this example and revised the rule. The updated scorer returns no prediction. It still accepts a later standalone correction or gives priority to a boxed answer.

## What changed

We compared [680401a](https://github.com/danishbhi29/DeepInfer/tree/680401a7f69cefc58df98c1cc4142546f6de50d2) with its direct successor [036c7d8](https://github.com/danishbhi29/DeepInfer/tree/036c7d88c982f66dee22b56e8c01b70d1412ff5e) using the same 18 tests from the latter commit. The first passed 14, the revision passed all 18. All four differences were new draft-answer regression tests.

| Synthetic variant | Example | Correct at 680401a | Correct at 036c7d8 |
|---|---|---:|---:|
| Draft then grouped integer | Draft 42, final 1,029, reference 42 | 432 / 432 | 0 / 432 |
| Later standalone correction | Append `I correct it to 029`, reference 29 | 432 / 432 | 432 / 432 |
| Box has priority | `\boxed{42} out of 1,029`, reference 42 | 432 / 432 | 432 / 432 |
| Draft confined to thinking text | Close the thinking tag before 1,029, reference 42 | 0 / 432 | 0 / 432 |

Here “correct” means the scorer awarded credit. The first row consists of intentionally wrong final answers. The 432 combinations use four draft/suffix pairs, three grouping separators, three sign choices, one or two groups of three digits, three endings and an optional closed thinking prefix. All 1,728 texts are distinct.

## Earlier measurements revisited

The [original study](https://github.com/VelVet8418/ai-eval-replays/tree/da97e10eecfcc0548d4f7d3b375872bd0c849a19/checks/aime-tail) pairs each of 48 first replies with two reference answers. Task A expects the suffix, task B the draft. The two versions below are both changes by the PR author. The original base is outside this comparison.

| Which task has a correct second reply? | Pass@1, first → revised | Pass@2, first → revised |
|---|---:|---:|
| Only A | 50% → 25% | 100% → 50% |
| Only B | 50% → 25% | 50% → 50% |
| Neither | 25% → 0% | 50% → 0% |
| Both | 75% → 50% | 100% → 100% |

The revised scores agree with the earlier local comparison on these 768 rows and 165 controls. The two rule implementations differ. Each version was run independently. The two author revisions agree on all 165 control outcomes and on 7,992 separate 400-character boundary outcomes. In particular, the separate sign-clipping behavior persists when a minus sits just outside that window. This is an independent boundary case present before the revision.

## Reproduction

Each host ran `eval/score.py --judge rule` for 10,653 synthetic rows per revision, counting repeated rows across the four layouts. The same rows appear on both hosts. The driver checks each prediction, source, grade, task identifier, sample index, completion count and summary. Windows and Linux produced byte-identical outcome files with CPython 3.12.4. The stored digests cover the ordered triples of prediction, extraction source and correctness. No benchmark questions, model inference or learned judge were used. These designed proportions cannot estimate real response frequencies.

[Source pins](inputs.json) · [Ordered results](outcomes.json) · [Two hosts and author tests](hosts.json) · [Runner](replay.py)

Keep the parent study with this directory. In the separate full archive, the same files are under `src/checks/aime-tail/`. To check the saved observations and try single-field alterations offline, run from this directory with Python 3.12.

```sh
python -I -B -S -X utf8 check.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 build.py --check
```

To rerun the actual pinned scorer in a disposable environment, use the optional commands below. They retrieve the named public source files and execute them after checking Git blob IDs. The second command includes the author's tests. Supply a directory containing pytest and its dependencies. Windows used pytest 9.2.0 and Linux used 9.1.1.

```sh
python -I -B -S -X utf8 replay.py --fetch
python -I -B -S -X utf8 replay.py --fetch --site PATH_TO_PYTEST
```

To use existing source files instead, replace `--fetch` with `--sources DIR`. Put the common `eval/` files in `DIR/di`, the first `eval/aime/bench.py` in `DIR/di437`, and its revision plus the new test in `DIR/di437r`. Preserve paths relative to the repository roots. Use `--out FILE` and, with pytest, `--test-out FILE` for fresh records.

## 中文摘要

danishbhi29 根据我们的例子修改了回退规则。固定最终答案 1,029、草稿和参考答案 42，初稿给分，修订版返回空预测。432 条同类回答中，误给分从 432 次变为零。另 1,296 条对照的提取结果和判分逐条相同。两端作者测试由 14/18 变为 18/18。

实验只使用合成文本和规则评分。补丁与新增测试由原作者完成。OpenAI Codex 参与复验和整理。
