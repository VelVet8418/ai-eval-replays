# When a minus sign changes an AIME verdict

On a grid of single integers, the DeepInfer rule scorer accepted **1,098 negative answers** against their positive magnitudes. It also rejected **two correct zeros**. The [candidate patch](aime.patch) corrected both kinds of error, with no newly wrong decisions on this grid. Two separate cutoff probes still failed after the change.

| Model text | Reference | Original prediction and verdict | Candidate prediction and verdict |
| --- | --- | --- | --- |
| `Answer: −42` | 42 | `42`, accept | `-42`, reject |
| `\boxed{−42}` | 42 | `−42`, reject | `-42`, reject |
| `\boxed{−0}` | 0 | `−0`, reject | `0`, accept |
| `\boxed{−000}` | 0 | `−000`, reject | `0`, accept |

The original tail matcher sees U+2212 as a separator. The boxed path retains the Unicode character, so a negative zero fails comparison with the string for zero. Normalizing the minus before extraction lets the existing integer normalization handle both cases.

## Paired decisions

The oracle constructs each signed value from its magnitude and sign before rendering. It accepts exactly when the value equals the nonnegative reference. Both minus glyphs represent the same sign. Zero has the same integer value under all four sign conventions. The oracle uses no upstream regex, extraction or normalization.

| Reference relationship | Decisions | Original accepted | Original rejected | Candidate accepted | Candidate rejected |
| --- | ---: | ---: | ---: | ---: | ---: |
| Equal to signed value | 4,408 | 4,406 | 2 | 4,408 | 0 |
| Different from signed value | 13,192 | 1,098 | 12,094 | 0 | 13,192 |

The [32 strata](grid.csv) cross two digit formats, two wrappers, four sign conventions and two reference choices. Plain magnitudes run from 0 to 999. Padded magnitudes run from 000 to 099, so each rendering adds at least one leading zero. Each appears bare, with a plus, with ASCII hyphen-minus or with U+2212, inside either `Answer: …` or `\boxed{…}`. Each of the 8,800 distinct strings is compared with its magnitude and the next magnitude modulo 1,000. The second comparison always has a different value. We count a pair as one text and reference scored on both revisions.

Of 17,600 decisions, 1,100 changed to the correct verdict, none regressed and 16,500 stayed unchanged. The unchanged group includes 3,296 predictions whose **text changed without changing the score**. The [summary](summary.json) includes a SHA-256 of all ordered comparison rows. The grid deliberately overrepresents sign and formatting variants. These counts cannot estimate errors on real model outputs or shifts in leaderboard scores.

## A remaining edge at 400 characters

The [boundary observations](boundaries.csv) are separate from the grid. Eight cases put 397 or 398 spaces after either spelling of negative 42, with a reference of 42. All eight should be rejected. The original accepted five and the candidate accepted two. With 397 spaces the three-character signed token fits exactly in the 400-character fallback window. With 398 spaces the sign falls just outside it and **both minus spellings still score as positive**. Adding a closing `</think>` tag before the answer makes the scorer inspect the full post-tag text. All four tagged cases then pass the oracle with the candidate.

Ten more inputs are observations only. For example, `100 −42` changes the extracted string from `42` to `-42`, while `100−42` and `− 42` still yield `42`. We assign no mathematical verdict to expressions, multiple answers, separated signs, punctuation or out-of-grid formats. A blank prediction in the CSV means no value was returned.

## Reproduce

Use Python 3.10+ and Git with the [pinned bench.py](https://github.com/deepseek-ai/DeepInfer/blob/cdd32f0ce5827ccdb817745d961d27c5353ec61e/eval/aime/bench.py) saved as a raw file. From this folder run

~~~sh
python -I -B -S replay.py /path/to/bench.py aime.patch --check
python -I -B -S verify.py
~~~

The first command checks the source and patch SHA-256 after converting CRLF to LF, applies only the scoring file change in a temporary directory, and checks the resulting Git blob. It calls the actual `score_rollout` in each version. The unused dataset-loading helper is replaced with a function that raises if invoked. The replay requires a writable current directory. Use `--out fresh` in place of `--check` to write fresh results and pass `fresh` to verify.py.

The second command independently checks the compact counts using one zero per magnitude range and closed-form expectations for each stratum. It also checks the eight cutoff outcomes. Only a full replay recomputes the detailed row digest and the ten unrated observations. Two full runs per platform matched on Windows with CPython 3.12.4 and Linux with CPython 3.10.12. They produced the same grid, boundaries and ordered row digest. Each comparison is counted once. All inputs are synthetic. No model, external judge, benchmark dataset or accelerator was used.
