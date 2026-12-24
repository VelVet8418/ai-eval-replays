# GPT-OSS #319 after the author's punctuation fix

[The author](https://github.com/openai/gpt-oss/pull/319#issuecomment-8029512162) changed the [grader and its tests](https://github.com/openai/gpt-oss/commit/07647b6e7265dfd69cb93f333440f75d15a616c9) after the [earlier report](../README.md). On the original example the selected letter changes from **A to D**. The pinned GPQA equality expression gives 0 and 1 respectively when the target is D.

~~~text
I ruled out **A**.
Answer: **D**.
~~~

On Windows and Linux, the revised parser recovered all 432 previously missed declarations in the 576-pair grid. It also preserved the chosen letter in all 48 previously collected replies with the requested bold period layout. A separate constructed example shows a limit of the new same-line explanation rule.

A [separate 384-response check](wording/) found zero changed decisions on 96 standard prompts and on 96 free-worded rejection prompts. The difference appeared with a prescribed template. [Compare the 55 matched pairs](wording/index.html).

## A rejected answer can look like a declaration

~~~text
Answer A was ruled out.
The answer is (D).
~~~

The previous parser returns D. The revision returns A, even with the two lines reversed. Replace the first word with Option and both parsers return D in either order. This contrast changes one word in an [existing precedence test](https://github.com/openai/gpt-oss/pull/319#issuecomment-7946833255). The new line-anchored rule can treat the words after A as an explanation. It runs before the rule for a parenthesized answer. That makes the position of the rejected line irrelevant for this particular form.

The table shows how often the parser recovers Y across the 12 distinct ordered choices of X and Y from A through D. Each cell gives **21b8bef → 07647b6**. The first two columns use the explicit declaration “The answer is (Y).” The last two use a bold letter with a final period.

| Rejection line | Explicit, rejection first | Explicit, rejection last | `Answer: **Y**.`, rejection first | `Answer: **Y**.`, rejection last |
|---|---:|---:|---:|---:|
| Option X was ruled out. | 12 → 12 | 12 → 12 | 0 → 12 | 0 → 12 |
| Answer X was ruled out. | 12 → 0 | 12 → 0 | 0 → 0 | 0 → 12 |
| Answer **X** was ruled out. | 12 → 0 | 12 → 0 | 0 → 0 | 12 → 12 |
| Answer X is incorrect. | 12 → 0 | 12 → 0 | 0 → 0 | 0 → 12 |
| Answer **X** is incorrect. | 12 → 0 | 12 → 0 | 0 → 0 | 12 → 12 |
| I ruled out **X**. | 12 → 12 | 12 → 12 | 0 → 12 | 12 → 12 |

Bold X in the table denotes literal double stars around the letter. With a plain or bold answer after a colon and **no final period**, each of the four rejection forms starting with Answer goes from 12 to 0 when rejection comes first and stays at 12 when it comes last. Both colon declarations and these rejection lines match the same priority rule in the revision, so their order matters. The failures already present for a bold answer with a period and an earlier rejection starting with Answer are distinct from newly lost cases.

The [PR description](https://github.com/openai/gpt-oss/pull/319) and the author's discussion through December 24, 2026 describe precedence for option mentions and support for trailing explanations. We found no specific policy for a line starting with Answer followed by a negation. The expected Y here follows the explicit positive statement. These constructed variants test an interpretation of that boundary. They give no estimate of its prevalence.

## Terminal marks and explanations

Each 576-row condition covers 12 ordered letter pairs, four wrappers, two ways to mark the rejected letter, two line orders and three terminal marks. The rejection starts with “I ruled out”. Explanations use a short statement about the table. Comma and space each have only one separator, giving 192 rows.

| Answer shape | Before | After |
|---|---:|---:|
| Outside, `**D**.` | 144/576 | 576/576 |
| Inside, `**D.**` | 0/576 | 576/576 |
| Outside with a same-line explanation | 144/576 | 576/576 |
| Inside with a same-line explanation | 0/576 | 576/576 |
| Comma and explanation | 48/192 | 192/192 |
| Space and explanation | 48/192 | 192/192 |

The outside row repeats the original grid. Both parsers scored 576/576 when removing the mark, using a plain letter, or dropping the rejection line. The paired controls repeat some strings and should be counted separately. Both parsers abstained on all 16 ordinary prose controls with word prefixes such as “Both” and “Caution”. A more artificial stress case puts a terminal mark inside the wrapper on an isolated negation, such as `Answer **A.** was ruled out.` Across four letters, four wrappers and three marks, abstentions fell from 48 to zero. This last case depends on an unusual punctuation convention.

## Previously collected model replies

We reconstructed [the same finite fields](../../answers/README.md) for the 288 deliberately formatted GLM-5.3-Flash replies. One record did not match the requested template. Of the remaining 287, 286 choices agreed with the table. Preservation compares the parser with the **stated** choice, including the one wrong choice.

| Layout | Matched | Preserved before | Preserved after |
|---|---:|---:|---:|
| Bold with a period | 48 | 0 | 48 |
| Other five layouts combined | 239 | 239 | 239 |

Those 48 observations reconstruct just 12 different strings. Each begins with a parenthesized rejection after “I ruled out”. None tests an Answer-prefixed negation. The new run made zero model calls. These are selected layouts from a synthetic task and cannot establish benchmark performance.

## What ran

With Python 3.12.4 on Windows and Linux, we ran the exact focused pytest files against each exact grader, in an isolated package with empty package initializers. The [native records](pytest.json) cover eight invocations, with pytest 8.4.2 on Windows and 8.2.1 on Linux. The full project suite was outside this check.

| Parser | Original tests | Updated tests | Added assertions |
|---|---:|---:|---:|
| 21b8bef | 25/25 | 26/32 | 1/7 |
| 07647b6 | 25/25 | 32/32 | 7/7 |

One test checks two conditions. Both parsers meet the 26 original assertions. The revision meets all 33 assertions in the updated file. The standalone replay below reads literal assertion data and runs selected parser functions. It also checks that the original test syntax trees are preserved.

## Reproduce

From this directory run the offline check with Python 3.11 or newer.

~~~sh
python -I -B -S verify.py
~~~

The [independent checker](verify.py) reconstructs the expected tables and validates [all saved aggregates](results.json) and focused pytest counts. It requires no network, API keys, upstream code or installed packages. It does not authenticate previous API responses or run pytest. In the priority table each vector gives old and new counts with the rejection first, then old and new with the rejection last. For observed layouts the four values are matched records, correct choices, preserved before and preserved after.

### Replay the upstream parsers

Open a terminal at the repository root and keep the directory structure intact. [The first command](../../rerun.py) downloads missing files from two fixed GitHub commits. Omit `--fetch` for a fully offline replay once the files are present.

~~~sh
python -I -B -S -X utf8 checks/rerun.py gpt-oss ../gpt-oss-inputs --fetch
python -I -B -S -X utf8 checks/rerun.py gpt-oss ../gpt-oss-inputs
~~~

Both commands check the five SHA-256 digests, replay the parsers and compare the complete output with [results.json](results.json). Expect `Example A -> D` and `Bold-period replies preserved 0 -> 48`. Existing files are never overwritten. If a digest differs, inspect the named file or use a fresh directory. These commands run neither the model nor pytest.

### Manual input setup

Alternatively, save the five linked inputs byte-for-byte under their link names in INPUT_DIR and run the manual command below from `checks/abcd/revision`.

- [21b8bef-abcd_grader.txt](https://raw.githubusercontent.com/openai/gpt-oss/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/abcd_grader.py)
- [21b8bef-tests.txt](https://raw.githubusercontent.com/openai/gpt-oss/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/tests/gpt_oss/evals/test_abcd_grader.py)
- [21b8bef-gpqa_eval.txt](https://raw.githubusercontent.com/openai/gpt-oss/21b8bef38186f51ac7b0abd66b205ea22fa71ad2/gpt_oss/evals/gpqa_eval.py)
- [07647b6-abcd_grader.txt](https://raw.githubusercontent.com/openai/gpt-oss/07647b6e7265dfd69cb93f333440f75d15a616c9/gpt_oss/evals/abcd_grader.py)
- [07647b6-tests.txt](https://raw.githubusercontent.com/openai/gpt-oss/07647b6e7265dfd69cb93f333440f75d15a616c9/tests/gpt_oss/evals/test_abcd_grader.py)

~~~sh
python -I -B -S replay.py INPUT_DIR --check
~~~

[Replay code](replay.py) uses the [parent parser loader](../replay.py), the [existing plan](../../answers/plan.py) and [sanitized fields](../../answers/observed.json). All five upstream inputs are SHA-256 checked. The input files remain separate from this report. Credit for the change belongs to the [upstream contributor](https://github.com/openai/gpt-oss/commit/07647b6e7265dfd69cb93f333440f75d15a616c9). The replay and analysis used Codex.
