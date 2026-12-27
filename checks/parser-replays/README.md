# Which answer reaches the scorer?

**Follow-up** · [Real Inspect AI types and log read-back](inspect/) reproduce all 1,440 earlier OCR decisions per version. In a 144-row subset 58 grades lost credit. That separate run uses a generated image and a fixed mock response. Independent discussion notes were posted on [DeepInfer #436](https://github.com/deepseek-ai/DeepInfer/pull/436#issuecomment-8114505270) and [GPT-OSS #369](https://github.com/openai/gpt-oss/pull/369#issuecomment-8114507822).

Independent replays of four proposals from other contributors, 27 December 2026. Both hosts produced the same ordered records. Windows and Linux each ran the same inputs, so the comparison below counts each design row once. All prompts, replies and reference values are synthetic. The original lightweight comparisons below used no live model, external judge, benchmark dataset or image.

[DeepInfer](#deepinfer-hle) · [GPT-OSS](#gpt-oss-aime) · [Kimi Vendor Verifier](#kimi-vendor-verifier-ocrbench) · [Reproduce](#reproduce) · [中文摘要](#中文摘要)

## DeepInfer HLE

[hao9638422’s #314](https://github.com/deepseek-ai/DeepInfer/pull/314) keeps extraction on the answer line. [jackgogo360’s #436](https://github.com/deepseek-ai/DeepInfer/pull/436) limits the search to the suffix after the last closing thought tag, then stops at the next opening tag. I ran both authors’ test files on four versions of the same module.

| Extractor on the cdd32f0 scoring harness | #314 tests | #436 tests | Differences from the last visible answer |
|---|---:|---:|---:|
| [Unmodified](hle-base.json) | 15 / 23 | 3 / 8 | 164 / 384 |
| [#314](hle-line.json) | 23 / 23 | 3 / 8 | 112 / 384 |
| [#436](hle-head.json) | 15 / 23 | 8 / 8 | 96 / 384 |
| [Local combination](hle-both.json) | 23 / 23 | 8 / 8 | 72 / 384 |

The two proposals started on different commits with the same original `eval/hle/bench.py` blob. I kept the other modules at [cdd32f0](https://github.com/deepseek-ai/DeepInfer/tree/cdd32f0ce5827ccdb817745d961d27c5353ec61e). The fourth row uses the #314 line pattern inside the #436 window. This is a local composition, with no claim about a Git merge or upstream acceptance.

**An interpretation worth checking.** With `Answer: 42` followed by an open thinking block, #436 keeps 42. Adding only the closing line below changes the prediction to `None`, even though the thought contains no answer.

~~~text
Answer: 42
<think>
checking
</think>
~~~

For this example the original extractor returns 42. The official HLE judging path passes an empty string to the judge on **both** versions because it independently takes text after the last closing tag. The open version instead sends the entire string, including the open tag. An answer outside every block and an answer in the final suffix describe two different policies. The count in the right column uses the former, with an empty final field treated as missing. It measures a difference in interpretation. It cannot tell us which policy an evaluator should use.

The 384 completed cases cover 12 layouts, two field labels, four answer forms, optional confidence and two line endings. There are 376 distinct strings. All 72 remaining differences in the combination are nonempty answers preceding a closed block, split evenly across three layouts. Three extra length-stop controls were withheld from the judge. The real `score_run` writes `scored.jsonl` and `summary.json`. The substitute judge records each submitted string and always returns false. Its scores and agreement numbers are plumbing controls. HLE rule-only judging was also checked and refused. The recorded row fields are prediction, initial rule match, saved rule match, judge input (null for withheld), and the fixed final verdict.

## GPT-OSS AIME

[officialhawk299-arch’s #369](https://github.com/openai/gpt-oss/pull/369) retains a complete boxed answer instead of keeping the last comma-separated fragment. I replaced the two dataset reads with synthetic tables and supplied a fixed sampler to `AIME25Eval.__call__`. The upstream question formatter, integer conversion, aggregate report and Jinja rendering ran on each host. The replay reads each sample’s extracted integer and score back from its HTML.

| Case | [2770201](aime-base.json) | [80e0bfb](aime-head.json) |
|---|---:|---:|
| Author’s extraction tests | 4 / 7 passed | 7 / 7 passed |
| Valid integer boxes | 64 credited | 64 credited |
| Comma prefix, text prefix or three-value list ending in the gold integer | 192 credited | 0 credited |
| Other 304 controls | 76 credited | 76 credited |
| Total | 332 / 560 | 140 / 560 |

**192 scores changed** and the other 368 were identical. The 560 design rows contain 472 distinct response and reference pairs. Padding a three-digit reference produces the same string. Deduplicating leaves 168 different pairs with changed grades. The raw extracted string changed on another 64 trailing-comma rows that scored zero either way. The counts refer to deliberately chosen formatting cases and have no interpretation as model accuracy.

For a reference of 42, `\boxed{wrong, 42}` went from full credit to zero. Both versions still award credit to `wrong,42` without a box through the existing last-integer fallback. Python integer conversion also accepts `4_2`. An empty box can fall back to an earlier integer. These controls are outside the proposed comma change. Each saved row holds the raw extraction, rendered integer or null, and rendered grade.

## Kimi Vendor Verifier OCRBench

[cdzdd’s #48](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/48) treats a scalar answer as one string and skips blank aliases. I executed the original match function and scorer body with lightweight score, state and target objects. The loader selects those two definitions via the Python syntax tree and omits registration decorators. It exercises the asynchronous scorer directly without Inspect AI, an image model or data loading.

The grid pairs five references with 12 predictions, two categories, six alias formats and two sources (metadata versus a serialized target). All **735** changed grades went from credited to uncredited. Both versions accepted 112 cases and rejected 593 in common. On the proposal, the scalar, single-element, leading-blank and trailing-blank forms each gave the same 14 positive results through each input path. Empty lists and all-blank references matched nothing. Matching remains substring-based. [Original](ocr-base.json) · [Proposal](ocr-head.json)

## Reproduce

[Design in row order](design.py) · [Probes](probe.py) · [Source identities](sources.json) · [Observed host hashes](hosts.json) · [Pinned packages](requirements.txt)

Check the saved results offline from this directory with Python 3.12. The second command exercises 620 altered records and expected failure cases. The checks reconstruct matches and denominators before comparing totals.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
~~~

For native reruns, use a disposable Python 3.12 environment. Install the listed dependencies there. They reproduce the harness used here. The project’s full runtime is unnecessary. The reader supplies public source files according to `sources.json` or opts in to downloading those pinned files. The helper checks Git blob IDs before loading code. An optional `--study hle`, `--study aime` or `--study ocr` restricts the replay. The OCR-only check needs the standard library. A trusted installed package directory can be passed using `--site DIR`.

~~~sh
python -m pip install -r requirements.txt
python -I -B -X utf8 rerun.py --sources /path/to/sources
python -I -B -X utf8 rerun.py --fetch
~~~

The initial Windows OCR harness used `asyncio.run`, which needed a loopback socket pair and stopped under the no-network guard. The final version advances the non-suspending coroutine directly and rejects unexpected suspension. Both hosts reran all versions. No network guard was relaxed. The upstream tests use pytest with plugin autoload and project conftest files disabled. Results include failed tests on earlier implementations by design.

## 中文摘要

DeepInfer 两位原作者分别处理空答案跨行和思考段内的草稿。把两种规则在本地组合后，作者的 31 项测试全过。另造 384 行完整输入，其中 72 行按「思考段外最后一个答案」和「最后一个闭合标签之后的答案」会得出不同结果。最终裁判另有取文本的步骤，实验只记录其输入，无法推断真实裁判的分数。

GPT-OSS 实际评分报告里有 192 行从得分变为零，去重后涉及 168 对不同的回答与参考答案。其余 368 行得分不变。其中 64 行末尾有逗号，提取文本变了，得分仍是零。Kimi 的 1,440 行轻量复验中，735 行不再误给分。以上补丁及原有测试均归各自作者，独立构造和复验使用了 OpenAI Codex。

[Sources and terms](../../NOTICE.md)
