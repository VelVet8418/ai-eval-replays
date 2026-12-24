# Two CPU checks for open pull requests

These are independent, AI-assisted replays. They exercise selected functions from two fixed revisions of each project on synthetic inputs. They require no images, datasets, model servers or credentials. See the [source and attribution notes](NOTICE.md) before running them.

The recorded outcomes matched on both Windows and Linux (CPython 3.12.4). See also the [GLM-V chart answer check](chart/) for a separate string-format question.

## DeepInfer · Where an integer patch disappears

[DeepInfer #424](https://github.com/deepseek-ai/DeepInfer/pull/424) replaces the final floating-point scaling step with integer arithmetic. On a grid of **49,152** width, height and budget combinations, the number of layouts that differed from an exact-arithmetic reference fell from **1,379 to 12**. None of the grid cases matching the reference before the patch moved away from it.

[Checking the two rounding steps separately](rounding/) clarified the remaining differences. With the initial floating-point limits used by the PR tests, all 144,662 distinct inputs matched the reference for the final scaling step. Switching the initial limits to exact floors changed 278 layouts. Four of the original 16 differences changed the visual grid without changing the token count.

A separate rounding step still matters. Use width 3,042, height 1,083, patch size 14, downsample ratio 2 and a token cap of 4,096. The [initial bounds](https://github.com/deepseek-ai/DeepInfer/blob/4e00dd970360598045b2b04e6b036fda41e64f7b/deepinfer/ve/processor/image_processor.py#L96-L124) calculate a height limit of 37.99999999999999. The exact root is 38, as can be checked with integers.

```text
38 × (38 × 3042 + 1083) = 4094 × 1083
```

| Width at height 1,083 | PR grid in ViT patches | Integer reference | PR tokens | Reference tokens |
|---:|---:|---:|---:|---:|
| 3,041 | 212 × 75 | 212 × 75 | 4,068 | 4,068 |
| 3,042 | 207 × 74 | 212 × 75 | 3,887 | 4,068 |
| 3,043 | 207 × 74 | 207 × 74 | 3,887 | 3,887 |

Both revisions exhibit this boundary. Both layouts respect the cap. The reference evaluates the same geometry with exact floors. It does not claim that the resulting layout is optimal for model quality.

### How to check it

Save the [base file](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/cdd32f0ce5827ccdb817745d961d27c5353ec61e/deepinfer/ve/processor/image_processor.py) and [PR file](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/4e00dd970360598045b2b04e6b036fda41e64f7b/deepinfer/ve/processor/image_processor.py) as `deep-base.py` and `deep-pr.py` without changing bytes. Run from this directory using Python 3.10 or newer.

```sh
python -I -B -S deep_resize.py deep-base.py deep-pr.py --check
```

[Checker](deep_resize.py) · [Recorded aggregates](deep_resize.json)

The test compiles six reviewed definitions from each pinned source, including `compute_image_layout` and `solve_resize_ratio`. It omits image decoding, tensor creation, full-package imports and device execution. For a budget B equal to the token cap minus two, the exact upper bounds are the largest nonnegative integers x and y satisfying the following inequalities, evaluated independently.

```text
x × (x + 1) × height ≤ B × width
y × (y × width + height) ≤ B × height
```

The checker uses integer square roots, verifies each bound and the next integer, then scales with rational arithmetic. As a control, keeping the original floating-point bounds while applying only the rational final scaling reproduced the PR on every tested case.

| Cap | Grid disagreements, base → PR | Integer-root cases | PR disagreements on roots | PR disagreements on adjacent sizes |
|---:|---:|---:|---:|---:|
| 1,024 | 475 → 1 | 152 | 8 | 0 / 608 |
| 2,048 | 401 → 11 | 205 | 4 | 0 / 820 |
| 4,096 | 503 → 0 | 209 | 4 | 0 / 834 |

The regular grid uses all multiples of 64 from 64 through 8,192 on each axis. The targeted sweep constructs height-to-width ratios B/(i(i+1)) and i²/(B−i), for integers 1 ≤ i < B, restricted to [1/8, 8]. For each reduced ratio it takes the smallest integer scale that triggers the fallback, with both dimensions at most 8,192. Adjacent controls vary one dimension by one pixel, discard selected roots and deduplicate within each cap. The grid and boundary sets may overlap. Their frequencies describe these fixtures only.

## Kimi Vendor Verifier · Fullwidth punctuation in a repeated answer

[Pull request #40](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40) improved the MMMU-Pro parser on [four previously reported answer suffixes](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/pull/40#issuecomment-8011266796). One punctuation change can still alter how the [leading-letter check](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/blob/64679df4d160c1920b343410079859cf8eb04e8b/mmmu_pro_vision.py#L119-L159) handles them.

With options A through J, the same distractor sentence `Reject (A) and (C).` and one final answer line, the PR produces the following results.

| Final line | Separator | Parsed |
|---|---|---|
| `Answer: B. 3D rendering` | U+002E | B |
| `Answer: B． 3D rendering` | U+FF0E | C |
| `Answer: B: 3D rendering` | U+003A | B |
| `Answer: B： 3D rendering` | U+FF1A | C |

The fullwidth punctuation misses the leading-letter check. The standalone-letter check sees both B and D. The earlier parenthesized C then wins in the fallback. The official prompt asks for a bare letter after the marker. Supporting these embellished answer lines is an optional robustness choice.

### How to check it

Save the [base file](https://raw.githubusercontent.com/MoonshotAI/Kimi-Vendor-Verifier/28399351e21dfb5ed94d509c7fb1874b1fea7d20/mmmu_pro_vision.py) and [PR file](https://raw.githubusercontent.com/MoonshotAI/Kimi-Vendor-Verifier/64679df4d160c1920b343410079859cf8eb04e8b/mmmu_pro_vision.py) as `kimi-base.py` and `kimi-pr.py`. Use Python with NumPy installed.

```sh
python -I -B kimi_punctuation.py kimi-base.py kimi-pr.py --check
```

[Checker](kimi_punctuation.py) · [Recorded aggregates](kimi_punctuation.json)

| Condition | Base expected letters recovered | PR expected letters recovered |
|---|---:|---:|
| Bare letter | 720 / 720 | 720 / 720 |
| Lowercase text after ASCII punctuation | 3,600 / 3,600 | 3,600 / 3,600 |
| Lowercase text after fullwidth punctuation | 3,600 / 3,600 | 3,600 / 3,600 |
| Four selected suffixes after ASCII punctuation | 1,440 / 14,400 | 14,400 / 14,400 |
| Four selected suffixes after fullwidth punctuation | 1,440 / 14,400 | 1,440 / 14,400 |

The 720 ordered triples use distinct correct, first rejected and last rejected options from A–J. The five punctuation pairs are period, closing parenthesis, colon, comma and semicolon, each matched by Unicode compatibility normalization. For each pair, suffixes are `3D rendering`, `F-test`, `C++` and `A-frame`. Each contains exactly one capital from A–J. The 1,440 successful fullwidth cases are precisely those where that character equals the answer. The suite treats random fallback as a failure of the fixture design. None occurred.

These are controlled parser examples. They share templates and deliberately concentrate on conflicting capitals. They measure neither the prevalence of such responses nor a vendor's benchmark score.

## 中文摘要

DeepInfer 的补丁将规则网格中的布局差异从 1,379 例降到 12 例。另选的 566 个整数根边界中仍有 16 例差异，原因在补丁之前的宽高上限取整。Kimi 的解析补丁在 14,400 组配对样本中正确处理了全部半角标点。仅换成全角标点后，1,440 组仍能取到期望字母。裸字母对照全部通过。两项试验都只测固定版本中的局部函数，没有运行模型或估计真实流量下的错误率。
