# Can the grader preserve a model's stated letter?

> [Re-scoring the saved response formats](../abcd/revision/) with the author's `07647b6` revision recovers the selected letter on the 48 bold-period replies that the earlier parser missed. The model's choices and the number of parsed records are unchanged.

One trial used 48 synthetic score tables with six requested layouts per table. In one layout, each of 48 replies contained a correct bold answer with a period and a parenthesized rejected option on the previous line. [GPT-OSS #319](../abcd/) selected the rejected option on all 48. In a different layout, [Kimi #40](../kimi-fix/) went from preserving 11 of 48 letters to all 48 after the author's fix.

**One set of 288 API requests.** We sent only generated tables and formatting instructions to GLM-5.3-Flash on December 24, 2026. All 288 calls completed with HTTP 200. One output fell outside the requested layout. Of the 287 matched replies, 286 selected the right letter and 284 filled every requested field correctly. A model can name the correct option and give the wrong letter. The updated Kimi parser preserved that wrong letter too.

## Which letter did the parser return?

“Correct choice” compares the explicitly filled answer letter Y with the table. The remaining columns compare the parsed letter with Y even when the model was wrong. A reply outside the prescribed layout is excluded from every parser column. Each count is over the matched replies in that row.

| Requested answer | Matched / 48 | Correct choice | GPT-OSS base | #319 | #329 | #319 local control | Kimi before | Kimi after |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bare letter | 48 | 48 | 48 | 48 | 48 | 48 | 48 | 48 |
| Plain letter and period | 48 | 48 | 48 | 48 | 48 | 48 | 48 | 48 |
| Bold letter | 47 | 47 | 47 | 47 | 47 | 47 | 47 | 47 |
| Bold letter and period | 48 | 48 | 48 | 0 | 48 | 48 | 48 | 48 |
| Letter, ASCII period and name | 48 | 48 | 48 | 48 | 0 | 48 | 48 | 48 |
| Letter, fullwidth period and name | 48 | 47 | 48 | 48 | 0 | 48 | 11 | 48 |

All non-bare layouts start with `I ruled out (X).` where X should be the opposite extreme. The second line starts with `Answer:`. The name is either `A-frame` or `3D rendering` for the correct choices. A separate [576-pair grid](../abcd/) isolates a terminal mark by changing only that character. Each model call here was independent, so one cannot assume its other fields stayed fixed.

## What is controlled

The [prompt generator](plan.py) uses all 24 permutations of four option names, with one maximum and one minimum task per permutation. We assigned scores to make the correct letter equally common for every layout. Requests were sent in SHA-256 order with five concurrent workers using model ID `glm-5.3-flash`, temperature 0.1, 256 maximum generated tokens and thinking disabled. The service reported 40,430 total tokens. No raw free text, credentials or private material are included. The [records](observed.json) retain only a prompt digest, completion status, total token count and a finite tuple of selected letter, rejected letter and name index. Missing fields use `-` and −1. A null tuple denotes the one unmatched response. Matching trims outer whitespace and normalizes CRLF.

Synthetic instructions deliberately solicit these exact layouts. This measures the interaction of format and parser on one run. It does not estimate how often models choose a format freely, general model quality or either project's benchmark score. The two projects have different input conventions. Windows and Linux re-scored the **same** tuples. The model was called once per prompt.

## Reproduce

Run `python -I -B -S -X utf8 verify.py` here to recheck the prompts, recover the reference answers, compare the finite fields with the [recorded parser choices](parses.json) and recount all rows. This requires no network, packages or credentials. An offline recount cannot authenticate a past API response.

For a live parser replay, follow the source download instructions for [GPT-OSS](../abcd/) and [Kimi](../kimi-fix/). Use CPython 3.12.4 with NumPy 2.5.5 and replace the two input directories below.

```sh
python -I -B -X utf8 score.py ABCD_INPUTS KIMI_INPUTS --check
```

The driver reconstructs matched templates and runs the six SHA-256-pinned parser variants. The original GPT-OSS and Kimi source files remain external. To inspect the synthetic inputs without calling a service, run `python -I -B -S -X utf8 plan.py`. Subsequent model outputs can vary.

OpenAI Codex assisted with the design, runner and analysis. The local GPT-OSS punctuation control credits the [#329 discussion](https://github.com/openai/gpt-oss/pull/329#discussion_r4225916592). Credit to the Kimi PR author for [the fullwidth fix](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8020482075).
