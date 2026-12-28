# What happens when DROP gets its own answer back?

[Explore the results](https://velvet8418.github.io/ai-eval-replays/checks/drop-spans/?lang=en) · [Standalone HTML](index.html) · [Validation counts](validation-results.json) · [Synthetic checks](observed.json) · [中文摘要](#中文摘要)

The task presents two spans as one choice, for example `Paris, London`. The generic exact matcher accepts that answer. The dedicated DROP metric reads a one-element response as **one span**. In this example the dedicated matcher returns EM 0 and F1 0.33. A single span can itself contain a comma, so splitting every response also has a cost.

[Issue #1620](https://github.com/huggingface/lighteval/issues/1620) already describes the joined-answer risk. This independent check measures it on the split selected by the task. It compares [the base](https://github.com/huggingface/lighteval/tree/b97a6533bec22c4184b88526366fdf5d73d502c9) with [Roxen-AS's #1626](https://github.com/huggingface/lighteval/pull/1626) at `ba65125` and also tests [Songram-Biswas's #1642](https://github.com/huggingface/lighteval/pull/1642) at `672ebd4` on their common base. The combined comparison is a local experiment.

## The validation split

Use the pinned [lighteval/drop_harness validation file](https://huggingface.co/datasets/lighteval/drop_harness/tree/9bab3c8c1b5241e83b9e2350b1c9f3940c86fc53/data). For each row, run `drop_prompt` with the real answer fields and all validated alternatives. Set the passage and question to empty strings. No generation is involved. Pass `ModelResponse(text=[doc.choices[0]])` to the registered sample scorer. This returns the task's first answer exactly as formatted for evaluation.

| Metric and response representation | Matches out of 9,536 | One span, 8,969 | Multiple spans, 567 |
|---|---:|---:|---:|
| Original exact match, one string | 9,536 | 8,969 | 567 |
| #1626, one string | 8,977 | 8,969 | 8 |
| #1626 plus #1642, one string | 8,977 | 8,969 | 8 |
| #1626, split on comma and space | 9,515 | 8,959 | 556 |
| #1626, split at every comma and strip | 9,489 | 8,946 | 543 |
| #1626, supply the known spans separately | 9,536 | 8,969 | 567 |

All **559 losses** occur in rows with several spans in the first answer. Of 361 two-span answers, seven still receive EM. Of 107 three-span answers, one does. Every first answer with four to eight spans loses EM. Alternative references remain available to the scorer.

Relative to #1626 with a single string, splitting on `", "` recovers 548 matches and loses 10 previously accepted answers. Eleven stay unmatched. All 21 misses have that delimiter inside at least one reference span of the first answer. Splitting at every comma recovers 535 matches and loses 23. Providing known boundaries is a diagnostic upper bound. It uses information that a response parser will usually lack. These are sample counts on fixed reference-derived inputs. They cannot predict model accuracy or how often any format appears in generated answers.

[Report on #1626](https://github.com/huggingface/lighteval/pull/1626#issuecomment-8145065312) · [Separate follow-up with 144 synthetic model responses](titles/). In the follow-up, a comma-separated format produced identical text for 24 of 24 pairs of distinct lists. Explicit JSON arrays preserved all 48 ordered lists after decoding.

## Separate controls

* **Task wiring.** Take the 64 ordered lists of one to four distinct cities drawn from four. All 60 multi-span choices lose EM after the metric switch. The F1 values for two, three and four spans are 0.33, 0.17 and 0.10. Supplying separate elements restores full credit under the dedicated metric. The unrelated answer `Berlin` never earns credit. The #1626 author test passes in both configurations that use the proposed task.
* **Corpus aggregation.** The registered DROP aggregators return 1 for `[1,0,0,0]` for both EM and F1. The arithmetic mean is 0.25. See [#1395](https://github.com/huggingface/lighteval/issues/1395), [#1396](https://github.com/huggingface/lighteval/pull/1396) and [#1422](https://github.com/huggingface/lighteval/pull/1422). The validation table counts samples directly.
* **Repeated spans.** Two words yield 30 ordered lists of length one through four with repetitions. Among all 900 ordered pairs, the dedicated metric accepts 516. #1642 adds an equal-length condition and accepts 244, changing 272 decisions. F1 is unchanged. A stricter comparison that also requires identical multiplicities accepts 98. The other 146 cases illustrate a policy difference. The stricter rule is an independent control.
* **IFBench.** #1642 also changes a separate indentation checker. For three nonblank lines, enumerate all 64 indent triples from 0 to 3 spaces and all 81 placements of zero to two blank lines in the four gaps. The original accepts 65 of the 324 increasing examples. The change restores 259 and rejects all 4,860 non-increasing examples.

## Scope and reproduction

Windows and Linux used Python 3.12.4, NumPy 1.26.4 and SciPy 1.14.1. Both hosts scored the same answer-only projection prepared from the pinned Parquet file on Windows using PyArrow 19.0.1. The projection excludes question text, passages and worker identifiers. It is an external input. The recorded result files agree byte for byte on both systems. Each sequence fingerprint in the validation results covers ordered `[EM, 100 × F1]` pairs with a null second field for the generic matcher.

The runner compiles selected definitions from hash-checked files, including `Doc`, `ModelResponse`, the prompt, metric registrations, `compute_sample`, the DROP scorer and the IFBench checker. It supplies a lightweight task configuration container, base classes outside the measured logic and deferred annotations. It calls the #1626 test function directly. This is an isolated callback check. It does not run the full pipeline, generate model responses or assume the framework treats separate model completions as answer spans.

[Source manifest](inputs.json) · [Dataset pin](validation.json) · [Synthetic host checks](hosts.json) · [Validation host checks](validation-hosts.json)

The offline checks use only the Python standard library.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

The optional replay executes verified third-party code. Use a disposable Python 3.12 environment. The synthetic check needs only NumPy and SciPy. The validation check reads the external file in memory. Each command compares with the saved result by default.

```sh
python -m pip install --target site numpy==1.26.4 scipy==1.14.1 pyarrow==19.0.1
python -I -B -S -X utf8 rerun.py --fetch --site site
python -I -B -S -X utf8 validation.py --fetch --site site
```

For local files replace `--fetch` with `--sources DIR`. Under `DIR` use `bridgebase`, `bridgeproposal` and `drophead` as the roots corresponding to `inputs.json`. For validation, also place the Parquet file at `DIR/drop-hf/<path in validation.json>`. Optional `--out FILE` creates a new result. To separate Parquet loading from scoring, prepare a local copy with `validation.py --fetch --site site --prepare answers.json`, then add `--projection answers.json` to the scoring command. Keep the generated projection outside this repository.

## 中文摘要

把验证集里每题的首个参考答案按任务格式原样送回评分器，同时保留其他参考答案。切换到专用评分器后，9,536 条中有 559 条失去精确匹配，都来自首个答案含多个片段的题目。按逗号和空格切分能恢复 548 条，却会让 10 条单片段答案失分，因为片段内部也可能出现同样的标点。已知片段边界时可以恢复全部匹配。实验只比较固定答案的评分行为，不能据此推断模型正确率。

[交互复验](https://velvet8418.github.io/ai-eval-replays/checks/drop-spans/?lang=zh) · [返回总览](../../README.md)
