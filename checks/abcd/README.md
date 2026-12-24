# GPT-OSS #319 · a period can change the extracted letter

> **Revision update.** [The author fixed the terminal-mark example](https://github.com/openai/gpt-oss/pull/319#issuecomment-8029512162) in `07647b6`. [See the new two-host results](revision/) for the original 576 pairs, the real response formats and a separate boundary involving negation. The comparisons below preserve the earlier snapshot.

A [change to the ABCD grader](https://github.com/openai/gpt-oss/pull/319) stops a prose prefix from being taken as an answer. In a response with just one explicit answer, adding a period after a bold letter can make the parser select the option the writer ruled out.

```text
I ruled out **A**.
Answer: **D**.
```

| Change to the example | Base 7b58334 | #319 21b8bef |
|---|---|---|
| As written | D | A |
| Remove the final period | D | D |
| Remove the first line | D | D |
| Keep the period and remove the bold formatting from D | D | D |

With gold D, the [GPQA scoring expression](https://github.com/openai/gpt-oss/blob/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/gpqa_eval.py#L82-L83) gives the first row 1 on the base and 0 on #319. This involves no self-correction or competing answer declarations.

The recorded parser and scoring checks matched on CPython 3.12.4 on Windows and Linux. Counts describe the synthetic inputs once across hosts.

## Mechanism

The [line-anchored pattern](https://github.com/openai/gpt-oss/blob/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/abcd_grader.py#L19-L37) expects whitespace or the end of the line after the closing marker. The period prevents that match. The generic Answer pattern cannot cross the opening stars. The [Markdown fallback](https://github.com/openai/gpt-oss/blob/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/abcd_grader.py#L50-L56) sees A first. If the rejected letter is parenthesized, the bracket pattern wins even when the answer comes first.

## Paired controls

Each row covers all 12 ordered pairs of distinct answer and rejected letters, four wrappers (`*`, `**`, `_`, `__`) and three terminal marks (`.`, `!`, `?`). The rejected letter gets either the same wrapper as the answer or parentheses. Only the terminal mark changes between paired inputs. Scores count how often the declared letter was recovered.

| Rejected letter and line order | Base with mark | #319 without mark | #319 with mark | #329 with mark | Local variant with mark |
|---|---:|---:|---:|---:|---:|
| Wrapped, reasoning first | 144 | 144 | 0 | 144 | 144 |
| Wrapped, answer first | 144 | 144 | 144 | 144 | 144 |
| Parenthesized, reasoning first | 144 | 144 | 0 | 144 | 144 |
| Parenthesized, answer first | 144 | 144 | 0 | 144 | 144 |
| Total | 576 | 576 | 144 | 576 | 576 |

All 432 changes on #319 selected the rejected letter. Removing the reason or using a plain answer letter restored every matched control. Some controls repeat across conditions, so the counts are paired comparisons. The deliberately selected inputs give no estimate of frequency in model outputs.

[PR #329](https://github.com/openai/gpt-oss/pull/329) independently handled [terminal punctuation after a Markdown label](https://github.com/openai/gpt-oss/pull/329#discussion_r4225916592). The local variant follows that idea on #319, changing only its line-anchored pattern to allow one terminal period, exclamation mark or question mark after the optional closing wrapper. This retains the end anchor. The check is about the interaction with a separate rejected letter in the reasoning.

| Parser | #319 cases matching | #319 individual assertions matching |
|---|---:|---:|
| Base | 8 / 25 | 9 / 26 |
| #319 | 25 / 25 | 26 / 26 |
| #329 | 18 / 25 | 19 / 26 |
| #319 with local punctuation change | 25 / 25 | 26 / 26 |

One upstream test contains two assertions. The checker reads the literal fixtures and expectations from the #319 test source. It runs the selected parser definitions directly, without invoking pytest. The test cases express #319's intended behavior. They do not define a comprehensive ranking of the two PRs.

## Reproduce

Save these five files without changing bytes in a separate input folder. Use each link label as the filename.

- [7b58334-abcd_grader.txt](https://raw.githubusercontent.com/openai/gpt-oss/7b583341fe16729127f6d5b94a7b09ccae97e1a1/gpt_oss/evals/abcd_grader.py)
- [21b8bef-abcd_grader.txt](https://raw.githubusercontent.com/openai/gpt-oss/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/abcd_grader.py)
- [d91e86c-abcd_grader.txt](https://raw.githubusercontent.com/openai/gpt-oss/d91e86ce6fd351dd11d5df9f882bcbba812c4171/gpt_oss/evals/abcd_grader.py)
- [21b8bef-tests.txt](https://raw.githubusercontent.com/openai/gpt-oss/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/tests/gpt_oss/evals/test_abcd_grader.py)
- [21b8bef-gpqa_eval.txt](https://raw.githubusercontent.com/openai/gpt-oss/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/gpqa_eval.py)

Run from this directory with CPython 3.12. Replace INPUT_DIR with your input folder.

```sh
python -I -B -S replay.py INPUT_DIR --check
```

The [checker](replay.py) verifies SHA-256 hashes, extracts the reviewed pattern lists, parser functions and scoring expression from the syntax trees and compares all aggregates with [results.json](results.json). No upstream module initialization, model inference, benchmark dataset or network connection is needed for the replay.

## Attribution

[OpenAI GPT-OSS](https://github.com/openai/gpt-oss) and contributors, [Apache License 2.0](https://github.com/openai/gpt-oss/blob/7b583341fe16729127f6d5b94a7b09ccae97e1a1/LICENSE). Source modules and test files are excluded from this bundle. Credit to the [earlier precedence report](https://github.com/openai/gpt-oss/pull/319#issuecomment-7927479936), [author's follow-up](https://github.com/openai/gpt-oss/pull/319#issuecomment-7946833255) and [punctuation work on #329](https://github.com/openai/gpt-oss/pull/329#issuecomment-6091247973). This independent replay and report used OpenAI Codex.
