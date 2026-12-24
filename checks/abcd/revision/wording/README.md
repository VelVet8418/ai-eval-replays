# Does the wording of a rejection affect a multiple-choice grade?

[Compare 55 paired examples](index.html) · [Protocol](protocol.md) · [Saved counts](results.json) · [Author’s punctuation change](../README.md)

On 96 new number questions, switching from [21b8bef](https://github.com/openai/gpt-oss/commit/21b8bef38186f51ac7b0abd66b205ea22fa71ad2) to [07647b6](https://github.com/openai/gpt-oss/commit/07647b6e7265dfd69cb93f333440f75d15a616c9) changed **zero decisions** with the standard question format. Asking for one rejection sentence in the model’s own words also produced zero changes on the 96 questions. **The difference appeared under a deliberately prescribed wording.** These questions are synthetic. No GPQA questions, GPT-OSS completions or official benchmark runs were used.

## What changed

The same 96 questions appear in each row. The two parsers score the very same response within a row. “Score” means the extracted letter matches the known answer to the numerical question. It combines the model’s choice and the parser’s behavior.

| Output request | Responses | Score before → after | Changed | Points lost / gained | Narrow trigger |
|---|---:|---:|---:|---:|---:|
| Standard question format | 96 | 95 → 95 | 0 | 0 / 0 | 0 |
| Rule out a choice, free wording | 96 | 35 → 35 | 0 | 0 / 0 | 0 |
| Prescribed rejection starting with Option | 96 | 95 → 95 | 0 | 0 / 0 | 0 |
| Prescribed rejection starting with Answer | 96 | 95 → 8 | 89 | 88 / 1 | 94 |

“Narrow trigger” requires a standalone line like `Answer A was ruled out.` with one uppercase option letter. No broader search for negations was conducted. One Open response produced no extracted letter in either version. The 35 points in that row cannot tell us how often the model chose the wrong answer, how often a grader lost it, or which other phrasings appeared. The free-form text was deliberately discarded. Zero observed switches in the first two rows provide no population estimate.

## Holding the two letters constant

Two calls for the same question can produce different answers. The last two rows are therefore not by themselves a one-word comparison. We used the [predefined matched subset](protocol.md) and kept only pairs that followed both requested layouts with the same distinct X and Y. That leaves **55 questions and 12 distinct ordered letter pairs**. All 55 stated answers were correct, and 54 of their rejected letters matched the requested worst choice.

For example, the following illustrative controlled templates have identical positive answers.

~~~text
Option A was ruled out.
The answer is (D).
~~~

~~~text
Answer A was ruled out.
The answer is (D).
~~~

| Preserved the stated letter Y | 21b8bef | 07647b6 |
|---|---:|---:|
| Option, same 55 questions | 55 | 55 |
| Answer, same 55 questions | 55 | 0 |

The newer rule can treat words following an Answer-prefixed letter as its explanation. That rule runs before the one for a parenthesized answer. The [earlier punctuation fix](../) still recovers all 432 originally missed declarations. Whether a line beginning with Answer and explicitly rejecting a choice should count as a declaration is an interpretation for the project.

Across all 96 exact Option replies, 95 stated answers were correct and both parsers preserved all 96. Replacing only Option with Answer in those reconstructed strings drops preservation on the revised parser to zero. Of the 94 exact Answer replies, 93 stated answers were correct. The older parser preserved 94 and the revision preserved five, all five with X equal to Y. Replacing only Answer with Option restores preservation to 94. The other two responses remain in the 96-response comparison. The substitutions are deterministic replays, not extra model calls.

## Collection and scope

We pinned [the prompt generator](plan.py) and [protocol](protocol.md) locally before the first request. The [hashes](freeze.json) and [timestamps](timeline.json) document the order. These are local records, not an independent preregistration. Each of four elementary numerical tasks uses the 24 option orderings once. Each ordered pair of best and worst options appears eight times. All arms share the user-message format from the [pinned GPQA formatter](https://github.com/openai/gpt-oss/blob/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/gpqa_eval.py). The last two arms exchange one word inside the requested format.

GLM-5.3-Flash returned 384 HTTP 200 responses in 385 attempts on December 24, 2026. One attempt had no recorded HTTP status. No responses were truncated. Total reported tokens were 34,460 input and 16,517 output. Temperature was 0.1 with thinking disabled and a 256-token output limit. This experiment is separate from the [earlier 288-reply study](../../../answers/).

[Finite labels](labels.json) preserve the decisions for every request. Of 384 replies, 222 can be reconstructed in normalized form from a closed list of formats. These include 32 in Standard, none in Open, 96 in Option and 94 in Answer. For those formats we checked that both original parser decisions matched the normalized text at collection time. The remaining 162 lack a reconstructible format. Historical network transactions and the discarded text cannot be recovered from these files.

## Reproduce

Use Python 3.11 or newer. From the **repository root** this single offline command runs both scorers and checks their full output against [the saved result](results.json). It exits with an error on disagreement.

~~~sh
python -I -B -S -X utf8 checks/abcd/revision/wording/verify.py --cross-check
~~~

For a detailed comparison, start in **`checks/abcd/revision/wording`**. The two commands below print JSON independently. Compare the output as well as the exit codes. The independent scorer does not read the saved result. [The main verifier](verify.py) replays the plan, binds the observation digest and counts choices. [An independent verifier](oracle.py) reconstructs the orderings and gold choices without importing the plan.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 oracle.py
~~~

For a source replay, run the following from the **repository root**. The first command retrieves five SHA-256-pinned files and checks the earlier comparison. The second checks the original formatter, executes both upstream parsers on the 222 reconstructed responses, then tests the word substitutions on the controlled formats. It never sends model requests. Omit `--fetch` with an existing source directory.

~~~sh
python -I -B -S -X utf8 checks/rerun.py gpt-oss ../gpt-oss-inputs --fetch
python -I -B -S -X utf8 checks/abcd/revision/wording/verify.py --inputs ../gpt-oss-inputs
~~~

The upstream changes belong to their authors. Codex assisted with study design, execution, verification and writing.
