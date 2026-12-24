# Does the negation case occur without a prescribed answer layout?

This is a fixed synthetic stress test for two versions of OpenAI GPT-OSS PR 319. It is not a GPQA run. The source template is from the pinned 21b8bef GPQA question formatter. We use 96 elementary number questions and no natural benchmark questions. One user message per separate call, no system prompt or previous answers. The four conditions share the choices and final template suffix.

1. **Standard** uses the original template without any additional output instruction.
2. **Open** asks for one rejection sentence before the answer, without prescribing the initial word, punctuation or answer layout.
3. **Option** asks for a fixed two-line rejection and a parenthesized answer.
4. **Answer** differs from Option by exactly one word in the requested format.

Each of four question types uses all 24 orderings once, with new numbers for every question. Each ordered pair of best and worst letters appears eight times. Each arm includes 96 requests. No answer from these calls will be used to change the question set, choose the arms, or retune either parser. The earlier constructed tests motivated the last two conditions. They deliberately target the suspected error. No population frequency is implied.

## Scoring fixed before collection

- Primary diagnostic for Standard and Open, separately, is the number of raw responses where the two exact upstream parsers select different letters, including a change to or from an abstention. Count losses and gains of the gold score separately. A trigger means a line matching the narrow Answer X was ruled out pattern in plan.py. Report the raw count even if zero. A change in score is not by itself evidence of a negation error.
- Report each parser's gold score out of the 96 scheduled questions per arm. Missing responses and abstentions cannot score. Also report valid response denominators separately. Compare parser output on identical raw responses, without removing formatting. Each call is independent. The two controlled arms do not necessarily produce the same model choices.
- For controlled replies, check both the requested two-line format and the letters. Report exact template counts, stated-answer correctness, letter preservation, distinct reconstructed strings, and results on the paired subset where both arms obey the requested format, choose the same X and Y, and X differs from Y. Reconstruct the complete finite template and change just its first word as a deterministic counterfactual. Evaluate both parsers for each orientation on the same letters. No free-form text is stored. Fields outside the recognized formats retain only two parser decisions and a trigger flag. These decisions cannot be recomputed from the discarded text.
- This is descriptive. Four small, deliberately balanced families are not a representative sample. No significance test or model comparison. No merging with the prior 288-format experiment.

## Transport and stopping

GLM-5.3-Flash, temperature 0.1, thinking disabled, at most 256 completion tokens. Sort by SHA-256 of UTF-8 user prompts. Up to six concurrent requests. Stop at 384 responses, 416 attempts or a 160,000 reported-token soft ceiling. Retry only absent transport status or HTTP 408, 429, 500, 502, 503, 504, at most four attempts per prompt. Back off after a transport failure and stop after two consecutive rate-limit responses. Never retry an incorrect, truncated or unrecognized HTTP 200. Log retry status separately. Keep only finite observations, timings and usage. No storing model prose or credentials. Use no external datasets.
