# One punctuation mark on every XQuAD Hindi reference

[Try the ten transformations](https://velvet8418.github.io/ai-eval-replays/checks/xquad-hi/?lang=en) · [Standalone HTML](index.html) · [Review note](https://github.com/EleutherAI/lm-evaluation-harness/pull/5141#issuecomment-8144602908)

This is an independent replay of [SinghRohaan's proposal in EleutherAI #5141](https://github.com/EleutherAI/lm-evaluation-harness/pull/5141) at [28ed2c1](https://github.com/SinghRohaan/lm-evaluation-harness/tree/28ed2c112c591b74c5068920b1c615fadcf16e50), compared with [65a25f4](https://github.com/EleutherAI/lm-evaluation-harness/tree/65a25f43a712bceced763bcb2a1e31e16936253f). The input was the [public Hindi split](https://github.com/google-deepmind/xquad/blob/7d30520c717524000f0d9d2f9c10a069acd9d285/xquad.hi.json), with 1,190 IDs, 1,085 distinct reference strings and exactly one reference per question.

Append `।` (U+0964) to every reference without inserting a space. The registered base callback gives **zero exact matches** and a mean token F1 of 0.434572. The proposed Hindi callback gives **1,190 exact matches** and mean F1 of 1.0. The same result holds for `॥` (U+0965). This measures sensitivity to a formatting change. It gives no estimate of how often a language model adds that punctuation.

| Constructed response | Base exact | Proposal exact | Base mean F1 | Proposal mean F1 |
|---|---:|---:|---:|---:|
| Verbatim | 1,190 | 1,190 | 1 | 1 |
| Append `.` | 1,190 | 1,190 | 1 | 1 |
| Append `।` | 0 | 1,190 | 0.434572 | 1 |
| Append `॥` | 0 | 1,190 | 0.434572 | 1 |
| Space then `।` | 0 | 1,190 | 0.792942 | 1 |
| Wrap in curly double quotes | 0 | 1,190 | 0.213556 | 1 |
| Fixed wrong token | 0 | 0 | 0 | 0 |
| Empty string | 0 | 0 | 0 | 0 |
| Fixed wrong token followed by `।` | 0 | 0 | 0 | 0 |
| Reference, space, wrong token and `।` | 0 | 0 | 0.792942 | 0.792953 |

When attached to the last word, the mark breaks one token match. In 410 cases the original F1 drops all the way to zero. Adding a space keeps the original tokens and creates one extra token. The original exact match is zero either way. All appended marks are unconditional, including for three references that already end with one.

The proposed Hindi callback uses MLQA normalization. A local check deleting just the two signs before calling the base scorer reproduces the three danda treatments. The proposal also handles curly quotes. For one partial-answer row it keeps a token that the English article rule removes. We compared the untouched general callback in the proposed revision with the original on all 11,900 inputs. Every exact-match and F1 pair agreed.

## Scope and reproduction

Windows and Linux ran the pinned scoring functions and the seven tests in the proposal, which all passed. The runner checks the callback declarations in the task files, loads the scoring modules in isolation and substitutes only an unused dataset type annotation. The test inputs carry the answer strings in the nested XQuAD shape with a placeholder offset. It does not run task discovery, a model, the dataset loader or the full evaluation harness. A separate token-count calculation checks every score to 12 decimal places. The records include order-sensitive hashes and aggregates. No corpus text is stored in the study.

[Manifest](inputs.json) · [Design](design.py) · [Observations](observed.json) · [Host fingerprints](hosts.json) · [中文摘要](#中文摘要)

The first two commands use the standard library to verify the saved record. They do not fetch the public corpus.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

In a disposable Python 3.12.4 environment, install pytest and run the optional source replay. It downloads the listed third-party files, checks each file against its pinned Git blob, checks the data file's SHA-256 and executes the metric code with network access disabled by an audit hook during scoring.

```sh
python -m pip install --target site-hi pytest==8.4.2
python -I -B -S -X utf8 rerun.py --fetch --site site-hi
```

To use local inputs, replace `--fetch` with `--sources DIR`. Put the base and proposed harness trees in `DIR/dandabase` and `DIR/dandahead`, and the corpus file in `DIR/official-hi/xquad.hi.json`. The recorded runs used pytest 8.4.2 on Windows and 9.1.1 on Linux. Use `--out FILE` for a fresh record.

## 中文摘要

把印地语句号或双句号直接接到官方 XQuAD 印地语集每条参考答案的末尾，原版的精确匹配从 1,190 条降为 0 条。作者的提案保留了全部 1,190 条。两端原样答案和英文句点对照都满分，空回答和固定错误回答都得零分。这里逐条改写公开参考答案，只测评分函数，不能据此推断模型正确率。

[交互复验](https://velvet8418.github.io/ai-eval-replays/checks/xquad-hi/?lang=zh) · [返回总览](../../README.md)
