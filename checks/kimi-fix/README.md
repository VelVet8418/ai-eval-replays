# Kimi Vendor Verifier #40 · follow-up on fullwidth answers

After the [paired punctuation report](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8020425172), the [PR author confirmed the example and posted a fix](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8020482075). This replay compares that change with the immediately preceding parser revision. At [4d80de0](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/commit/4d80de019a0563800faa55974549cb2d04655470) all **14,400 paired inputs** returned the expected letter on both sides. The 12,960 previous disagreements disappeared.

```text
Reject (A) and (C).
Answer: B． 3D rendering
```

The fullwidth period example changed from C to B. The equivalent ASCII form stayed B. The [updated parser](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/blob/4d80de019a0563800faa55974549cb2d04655470/mmmu_pro_vision.py#L119-L153) applies NFKC to the first line after the literal `Answer:` marker before testing the leading letter. It also accepts the ideographic comma and full stop explicitly.

## Original comparison and additional controls

The replay uses all 720 ordered triples of distinct answer, first rejected and last rejected letters from A–J. Each decorated answer uses one suffix from the [original report on conflicting capitals](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8011266796) by passionworkeer. The suffixes are `3D rendering`, `F-test`, `C++` and `A-frame`.

| Input family | Previous 64679df | Revised 4d80de0 |
|---|---:|---:|
| Bare letter | 720 / 720 | 720 / 720 |
| ASCII period, closing parenthesis, colon, comma or semicolon | 14,400 / 14,400 | 14,400 / 14,400 |
| Corresponding fullwidth marks | 1,440 / 14,400 | 14,400 / 14,400 |
| Fullwidth parentheses around the letter, e.g. `（B）` | 288 / 2,880 | 2,880 / 2,880 |
| Fullwidth letter and ASCII period, e.g. `Ｂ.` | 288 / 2,880 | 2,880 / 2,880 |
| Fullwidth letter and fullwidth period, e.g. `Ｂ．` | 288 / 2,880 | 2,880 / 2,880 |
| Ideographic comma, e.g. `B、` | 288 / 2,880 | 2,880 / 2,880 |
| Ideographic full stop, e.g. `B。` | 288 / 2,880 | 2,880 / 2,880 |

The first two punctuation rows are paired. The five additional families contribute 14,400 separate formatted inputs. Each block repeats the same underlying reasoning templates. These counts describe the fixtures only.

As a negative control we put a non-answer prefix before a single unambiguous ASCII choice. Examples include `Answer: Ａeta use B`, `Answer: Aeta use B`, `Answer: ａ. use B` and `Answer: Ｋ. use B`. They test word boundaries, lowercase forms and a letter outside the allowed options. Both revisions retained the later letter on all 720 trials per family. The out-of-range K is fixed, so this family repeats some response strings. Random fallback is configured to stop the run and was never reached.

## Upstream expectations and scope

The [focused test file](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/blob/4d80de019a0563800faa55974549cb2d04655470/kvv_selftest/test_mmmu_answer_parsing.py) has 18 earlier cases and seven new ones. Both revisions matched the 18 earlier expectations. The seven new cases went from 0 to 7 matches. This comparison uses literal cases from the file, independently of pytest. The author's broader self-test count covers more than this file. The ideographic full stop mentioned in the reply is covered separately above.

A few strings are recorded without assigning an expected answer. With the reasoning line above, `Answer： Ｂ． 3D rendering` still returns C because the fullwidth colon is inside the marker. With the standard marker, `Ⓑ.` and the Roman numeral `Ⅰ.` followed by the same suffix now produce B and I. Unicode compatibility normalization extends beyond width. Deciding which forms should represent an answer is a separate format question. These observations are excluded from the acceptance counts.

## Reproduce offline

Save the following files byte-for-byte into a separate input folder. Use the link labels as filenames.

- [64679df.txt](https://raw.githubusercontent.com/MoonshotAI/Kimi-Vendor-Verifier/64679df4d160c1920b343410079859cf8eb04e8b/mmmu_pro_vision.py)
- [4d80de0.txt](https://raw.githubusercontent.com/MoonshotAI/Kimi-Vendor-Verifier/4d80de019a0563800faa55974549cb2d04655470/mmmu_pro_vision.py)
- [cases.txt](https://raw.githubusercontent.com/MoonshotAI/Kimi-Vendor-Verifier/4d80de019a0563800faa55974549cb2d04655470/kvv_selftest/test_mmmu_answer_parsing.py)

The Windows and Linux replays matched on every saved observation and count. Both used CPython 3.12.4, Unicode 15.0.0 and NumPy 2.5.5. Use an environment containing NumPy. From this directory, replace INPUT_DIR with the folder holding the three source files.

```sh
python -I -B replay.py INPUT_DIR --check
```

The [checker](replay.py) verifies SHA-256 before extracting the reviewed regular expression and parser by syntax tree. It reads the test literals as data and compares all counts and observations with [windows.json](windows.json). No full project import, model calls, dataset, credentials or network connection are needed for the replay.

Upstream code © 2026 Moonshot AI, [MIT license](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/blob/4d80de019a0563800faa55974549cb2d04655470/LICENSE). Source files are excluded from this package. Credit to chaitanya0305 for the upstream fix. Independent, AI-assisted replay with OpenAI Codex. No benchmark scores or merge status are inferred.
