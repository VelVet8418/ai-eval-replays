# Same Pass@1, different tasks

[Try the paired example](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/?lang=en) · [Standalone HTML](index.html) · [Review note](https://github.com/deepseek-ai/DeepInfer/pull/437#issuecomment-8142417326) · [中文摘要](#中文摘要)

Take the reply `My draft was 42 but my final answer is 1,029`. The reference is 42. The [base rule scorer](https://github.com/deepseek-ai/DeepInfer/tree/cdd32f0ce5827ccdb817745d961d27c5353ec61e) extracts 29. [danishbhi29's proposal](https://github.com/deepseek-ai/DeepInfer/pull/437) at [680401a](https://github.com/danishbhi29/DeepInfer/tree/680401a7f69cefc58df98c1cc4142546f6de50d2) correctly avoids both parts of the grouped integer. It then finds the earlier 42 and awards credit. This describes the first proposal.

**Update** · [The author reproduced this case and changed the rule](https://github.com/deepseek-ai/DeepInfer/pull/437#issuecomment-8146834546). At `036c7d8` the draft receives no credit. [Compare both PR versions](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/revision/?lang=en) or [inspect the 1,728 follow-up cases](revision/). The original scores below stay pinned to `680401a`.

## Why the aggregate can hide the change

For each of 48 first replies, construct two tasks with different references. Task A expects the last three digits. Task B expects the earlier draft. Include both signs, three comma formats, four draft/suffix pairs and an optional thinking prefix. Give each task one more boxed reply. The four experiments change only which second replies are correct.

| Correct second reply | Pass@1, both | Base Pass@2 | Proposal Pass@2 |
|---|---:|---:|---:|
| A only | 50% | 50% | 100% |
| B only | 50% | 100% | 50% |
| Neither | 25% | 50% | 50% |
| Both | 75% | 100% | 100% |

In **every** layout 48 first replies gain credit and 48 lose it. Pass@1 averages the two samples per task. Pass@2 counts tasks with at least one correct sample. When the two successes fall on the same task, they cover fewer tasks. These are deliberately paired inputs. The percentages describe this construction only.

The proposal also removes 63 credits in 165 separate controls. The base passes 5 of the author's 12 tests and the proposal passes all 12. A local comparison stops the fallback when a complete comma-grouped value ends the reply. It passes all 12 tests and keeps the proposal's 165 control grades. This narrow comparison is an experimental policy, separate from the author's code. An out-of-range number at the end need not be an intended answer.

## A separate one-character boundary

With no box or closing thinking tag, the fallback searches a 400-character tail. Put `-42` before a suffix that contains no digits. Moving the start by one character changes the meaning.

| Fallback begins at | Base extracts | Proposal extracts | Local sign control |
|---|---|---|---|
| `-42…` | −42 | −42 | −42 |
| `42…` with the minus just outside | 42 | 42 | −42 |
| `2…` with the 4 just outside | 2 | no value | no value |

Repeat for **every integer 1 through 999** as the positive reference. When the minus lies one character before the search window, both upstream versions award credit to all 999 negative answers. A separate local change includes that adjacent minus and removes those 999 credits. The seven remaining groups have unchanged correctness against the proposal. They cover a visible minus, a clipped first digit, a positive value, a box, a closed thinking prefix, a later correction and a value fully outside the window. This control does not settle the semantics of subtraction or punctuation in arbitrary text.

[Design and rerun](window.py) · [Counts, example 42 and ordered digests](window.json) · [Independent predictions](window_check.py) · [Two receipts](window-hosts.json)

## What ran

Windows and Linux used CPython 3.12.4 and the actual `eval/score.py --judge rule` entry point in disposable source trees. Samples were split into two reversed rank files. The driver checked the saved `scored.jsonl` by task and sample ID, the extraction source, the grade, coverage and `summary.json`. Four layouts of 192 rows plus 165 controls give 933 rows per version. The separate boundary run has 7,992 distinct synthetic replies per version. Each experiment uses three versions and its own local control.

[Inputs](inputs.json) · [Paired design](cases.py) · [Saved grades](observed.json) · [Host and author-test records](hosts.json) · [Test blob](tests.json)

No benchmark questions, model calls, learned judges or real response frequencies were used. The two hosts agree on the ordered observations. Agreement here says nothing about the prevalence of the texts in a model run.

## Reproduce

From this directory, the offline checks require only Python 3.12.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 build.py --check
```

These optional commands download the specified source files, match their Git blobs and execute them in temporary directories. Use a trusted, disposable environment.

```sh
python -I -B -S -X utf8 rerun.py --fetch
python -I -B -S -X utf8 window.py --fetch
```

For local sources, substitute `--sources DIR` with the two snapshots in `DIR/di` and `DIR/di437`. Use `--out FILE` for a new record. To repeat the author's tests as well, include the test file in the second tree and run `python -I -B -X utf8 author_tests.py DIR tests-new.json` in an environment with pytest 9.2.0 on Windows or 9.1.1 on Linux. A final argument can point to a separate directory containing pytest and its dependencies.

## 中文摘要

**后续修订**　上表和原演示固定在 `680401a`。作者确认了例子并在 `036c7d8` 修改规则。修订后的 432 个变体均不再给草稿计分。[切换回答形式](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/revision/?lang=zh) · [复验](revision/)

同一句回答先提到草稿 42，末尾却写 1,029。原版取到 29，提案避开千位数后又找回 42。把同一句回答配给两种参考答案时，每组都有 48 次获得分数、48 次失去分数，单次通过率相同。如果只调换第二次答对的是哪道题，两次机会的通过率就可能从 50% 升至 100%，也可能反过来。

另一个独立现象出现在最后 400 个字符的边界。让负号刚好落到窗口外，原版和提案都会把 999 个负数当成对应的正数给分。这是人工构造的边界实验。两种本地对照都没有提交到上游。

[查看成对的回答](https://velvet8418.github.io/ai-eval-replays/checks/aime-tail/?lang=zh) · [回到总览](../../README.md)
