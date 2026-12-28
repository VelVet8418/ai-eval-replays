# What changed in the merged Cookbook code?

These are independent replays of **two changes by jbeckwith-oai**. Each comparison uses the first parent of a merge and the merge itself. We ran the merged regression tests on both sides. Earlier independent checks examined proposals discussed on the issues. Keep those revisions separate.

| Public change | Original discussion | Parent → merge | Selected tests |
|---|---|---|---:|
| [#3901](https://github.com/openai/openai-cookbook/pull/3901) | [#3849, himanshu748](https://github.com/openai/openai-cookbook/issues/3849) | [b41f750 → 6ccee23](https://github.com/openai/openai-cookbook/compare/b41f75064b679d691839a10396df4c60b5737bdb...6ccee23cc6c2e1f8ca86a635e866169d737b0ee4) | 136/143 → 143/143 |
| [#3902](https://github.com/openai/openai-cookbook/pull/3902) | [#3888, gopichandchalla16](https://github.com/openai/openai-cookbook/issues/3888) | [f9e0c97 → 19c68d5](https://github.com/openai/openai-cookbook/compare/f9e0c972cae7eb08b7e15040f15623aa15f11b30...19c68d579456cae850b6ae700333d35a9bd542cd) | 41/49 → 49/49 |

[Source files and pins](inputs.json) · [Two-host receipts](hosts.json) · [中文摘要](#中文摘要)

## How many simulations failed?

Four CSV rows can describe fewer than four simulations. If two failed rows belong to the same simulation, the failed simulation count should be one. The probe varies six layouts, all 16 failure patterns, number versus text representations and the presence of the optional simulation count. It keeps all counts consistent or changes exactly one count.

| CSV and summary | Pairs | Rejected by parent | Rejected by merge |
|---|---:|---:|---:|
| Consistent | 320 | 0 | 0 |
| Wrong number of rows | 256 | 256 | 256 |
| Other inconsistent counts | 512 | 0 | 512 |

The 1,088 cases include 22 in-process CLI calls. The same 320 valid pairs survived and all 768 discrepancies were detected on both hosts. [Case generator](counter_grid.py) · [Decisions](rt.json) · [Earlier proposal](../realtime-counts/)

## Which names should compare equal?

The earlier report used different revisions and 16 examples. The merged-code check uses 20 examples. Each has three independently varied values in a generated argument, an execution record and a saved state. The matching function also ran on canonical equivalents and on separate sets of letters with distinct marks.

| Check | Parent | Merge |
|---|---:|---:|
| Canonically equivalent pairs treated as equal | 2,004 / 16,310 | 16,310 / 16,310 |
| Distinct mark pairs kept separate | 0 / 60 | 60 / 60 |
| Single-turn tasks marked complete | 100 / 160 | 106 / 160 |

The net gain of six hides **30 gains and 24 losses**. Another 76 passed on both sides and 30 failed on both. For instance, the revised grader unifies two ways of writing an accented letter while keeping `दिन` and `दीन` distinct. The tool parameter, execution and state checks are recorded separately. These deliberately varied examples do not measure population accuracy.

The corpus includes distinct unordered pairs from the first three columns of [Unicode 15.0 NormalizationTest](https://www.unicode.org/Public/15.0.0/ucd/NormalizationTest.txt). The six mark grids contain five variants each. The Telugu and Devanagari examples trace to the original issue. TheOutlandsDev raised the variation selector case. The 20 examples also run through required and prohibited tool checks in multi-turn mode. The deterministic procedure grade includes its own completion rule.

[Examples](examples.json) · [Runner](word_grid.py) · [Decisions](du.json) · [Earlier proposal and Unicode experiment](../duplex-arguments/)

## Reproduce

The offline verifier checks input fingerprints, test identities, ordered decisions, the field counts, normalization and all synthetic outcomes. The corpus decisions are checked against their recorded digests. A fresh corpus replay requires the external file. Run the following in this directory with CPython 3.12.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

The optional reruns execute upstream Python code. Use a disposable CPython 3.12.4 environment and two fresh dependency directories.

```sh
python -m pip install --only-binary=:all: --no-deps --target site-counter -r counter-requirements.txt
python -I -B -S -X utf8 rerun.py rt --fetch --site site-counter
python -m pip install --only-binary=:all: --no-deps --target site-word -r word-requirements.txt
python -I -B -S -X utf8 rerun.py du --fetch --site site-word
```

The loader checks each Git file object and the Unicode file digest before the tests. For local sources use `--sources DIR` instead of `--fetch`. The expected layouts are `DIR/rtbefore`, `DIR/rtafter`, `DIR/dubefore` and `DIR/duafter`, each with the repository-relative paths from the manifest. Place the Unicode file at `DIR/NormalizationTest-15.0.0.txt`. To save new observations use `--out FILE`.

The checks cover the specified grader and validator paths on Windows and Linux. No model, audio, paid API, competition entry or external service ran during grading.

## 中文摘要

这两份补丁由 jbeckwith-oai 提交。我们分别取合并前后的版本，用合并后的同一批测试做复验。第一份保留了 320 份正确汇总，额外识别出 512 份错误汇总。第二份在 160 个单轮构造样例中新增 30 次通过、减少 24 次通过。两端记录一致。这里统计的是独立复验，个人合入数没有增加。

[回到总览](../../README.md)
