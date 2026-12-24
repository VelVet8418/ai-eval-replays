# A fresh test of table reading under two missing-value rules

On 108 new synthetic pairs, raw rows produced **25** fully correct pairs and precomputed per-task prefixes produced **69**. A shorter, exploratory bit-string representation produced **76**. One pair earns credit only when both rules are correct in both orientations. The 648 successful requests cover three formats, two orientations and 108 pairs.

[Explore all three conditions](index.html) in a standalone bilingual page. Compare the two orientations of one pair, inspect the exact synthetic input and check the saved answer letters. The page covers 2,376 held-out responses across the earlier two limits and the fresh sample. The earlier development responses are excluded. [Rebuild the page](build.py) from this folder with `python -I -B -S -X utf8 build.py --check` to compare it with the recorded data.

## What changed

The earlier experiment selected prefixes on development data. This run fixes that choice and tests it on new inputs without another selection. The deterministic [generator](plan.py) excludes all 288 earlier source matrices, yields 216 new ones, and also excludes repeated unordered pairs of prepared prefixes. It regenerates the earlier tables locally. There are six fresh pairs per stratum across 18 combinations of prefix length and ordered outcome. These proportions are synthetic.

Each side has three files and four tasks. A cell is one, zero or missing. Occurrence removes missing entries independently per task, then pads on the right with zeros. File replaces missing entries with zeros in place. Under each rule, count all ones in the first one or two slots per task and compare sides. The answer must contain two uppercase letters from L, R and T in rule order. A stopped two-letter answer is valid after trimming whitespace. Truncation and invalid answers count as incorrect.

Rows and prefixes retain the earlier templates. Prefixes applies both missing-value rules in code before the reader counts. Bits concatenates the same selected slots without task boundaries and shortens the instructions. It supplies no scores or answers. This change combines formatting and instruction length. The comparison covers the entire intervention. A deterministic counter can solve all pairs directly.

## Outcomes

| Format | Both correct / 108 | Exact / 216 | Swap consistent / 108 | Valid / 216 | Truncated | Input tokens | Output tokens | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rows | 25 | 104 | 31 | 211 | 1 | 47,710 | 125,969 | 173,679 |
| Prefixes | 69 | 170 | 70 | 214 | 0 | 57,672 | 11,233 | 68,905 |
| Bits | 76 | 181 | 77 | 216 | 0 | 27,348 | 8,211 | 35,559 |

| Contrast | Wins / losses / tied | Difference, pp | Paired 95% interval, pp | Two-sided sign test |
|---|---:|---:|---:|---:|
| Prefixes minus rows | 55 / 11 / 42 | +40.74 | +29.63 to +50.93 | 3.601e-08 |
| Bits minus prefixes | 24 / 17 / 67 | +6.48 | -3.70 to +16.67 | 0.3489 |

The primary comparison is prefixes minus rows. It favors prefixes on the fresh inputs. The earlier high-budget comparison had a smaller difference of 17 pairs on a separate 108-pair sample. The present difference is 44 pairs. The direction recurred, while the effect size varied. Bits minus prefixes is exploratory. The resampling unit is one pair. Each of 20,000 bootstrap samples draws six pairs with replacement inside each stratum, with seed 20261224. Intervals are descriptive percentile intervals. Exact sign tests use discordant pairs without adjustment across contrasts. The interval for bits versus prefixes includes zero. These data establish neither higher accuracy for bits nor equivalence. Swap consistency includes consistently wrong answers.

Prefixes used 60.3% fewer total reported tokens than rows. Bits used 26.9% fewer output tokens and 48.4% fewer total tokens than prefixes. These are usage comparisons for this request sample only.

## Collection and scope

On December 24, 2026, we requested glm-5.3-flash, temperature 0.1, thinking disabled and an output cap of 2,304 tokens. The [protocol](protocol.md) and [prompt fingerprint](freeze.json) were frozen at 10:16:27.769 UTC, before the first request at 10:17:29.545 UTC. According to the [collection timeline](timeline.json), the final response arrived at 10:54:13.219 UTC. These are locally recorded times. Requests followed prompt-digest order with concurrent workers and backoff.

Incremental usage for this run was 683 attempts, including 35 with no recorded HTTP status, and 648 successful responses reporting 132,730 input and 145,413 output tokens (278,143 total). A zero in the previous field denotes a request without an HTTP status. Its provider-side processing and cost are unknown. We kept the first successful response for each prompt. No invalid or truncated answer was retried. A contingency for a separate transport follow-up was recorded during collection. Its trigger was never reached. All responses came from the original capped run. No original report content or personal data was sent.

One model and a balanced diagnostic cannot establish general model quality, real ranking error rates, or production costs. Provider-side behavior can change. OpenAI Codex assisted with the experiment, analysis and report.

## Check offline

From this directory use Python 3.12 and its standard library.

~~~sh
python -I -B -S -X utf8 plan.py
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 oracle.py
~~~

The [verifier](verify.py) regenerates the plan, checks disjointness, scores the matrices with a separate row counter, verifies the bit strings and recomputes [the complete results](result.json) from [finite labels](labels.json.gz). The uncompressed label SHA-256 is d1b5efafefe21d77d01442d7e3cde43db1bec88902383f3cd0c780f9285b9659. No response prose was retained, so the parser cannot be rerun on raw model text. A [second scorer](oracle.py) independently derives reference labels from individual cells, recomputes the pair differences and uses a separate implementation of bootstrap sampling and interpolation. Both scorers agreed on Windows and Linux.
