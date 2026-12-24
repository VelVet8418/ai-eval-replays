# DeepInfer #424 and the first rounding step

[DeepInfer #424](https://github.com/deepseek-ai/DeepInfer/pull/424) uses integer arithmetic for the last scaling step. The [author's test](https://github.com/deepseek-ai/DeepInfer/blob/4e00dd970360598045b2b04e6b036fda41e64f7b/tests/ve/test_image_processor.py#L62-L106) first takes the floating-point limits, then checks the final scale with fractions. The proposed code matched that convention on every input in this replay.

What if the first limits also use exact floors? Across **144,662 distinct synthetic inputs**, 278 layouts changed. All layouts from both conventions respected their token caps. The [earlier question](https://github.com/deepseek-ai/DeepInfer/pull/424#issuecomment-8020422874) concerns which convention the project wants. This experiment gives no evidence about image quality, model accuracy or production frequency.

## A layout can change without changing the token count

| Width × height | Cap | ViT grid in #424 | Grid with exact limits | Tokens in #424 | Tokens with exact limits |
|---|---:|---|---|---:|---:|
| 3,042 × 1,083 | 4,096 | 207 × 74 | 212 × 75 | 3,887 | 4,068 |
| 1,540 × 511 | 1,024 | 108 × 35 | 108 × 36 | 992 | 992 |

Both examples use 14-pixel patches and downsampling by 2. In the first, the computed height limit is 37.99999999999999. The exact root is 38 because 38 × (38 × 3042 + 1083) equals 4094 × 1083. In the second, both 35 and 36 rows downsample to 18. A token-only check would miss the change.

Of the original 566 exact-root cases, 30 had an initial floor one unit low, 11 for width and 19 for height. The other axis still determined the same scale in 14 cases. The remaining 16 layouts changed, six from width and ten from height. In all 16 cases the floating-point limit was the representable number immediately below the integer. Twelve changed token counts and four changed only the visual grid.

## Two ways to choose the bounds

Let W and H be the input dimensions and B the cap minus two for the image delimiters. The continuous grid satisfies y/x = H/W and y(x+1) = B, including one newline per row. For exact initial floors, choose the largest nonnegative integers x and y independently satisfying

~~~text
x(x+1)H ≤ BW
y(yW+H) ≤ BH
~~~

The [independent check](verify.py) uses integer binary searches and exact rational scaling. It also repeats the scaling with the initial floating-point limits from #424. The [source replay](replay.py) runs the actual PR geometry and a local comparison that replaces only the initial bounds and their extreme-aspect branch tests with integer square roots. It retains the PR's cross multiplication, final integer division and minimum patch guard. Each implementation matched its corresponding reference for all seven layout fields. No local variant was submitted upstream.

| Group | Inputs | Different grids | More tokens with exact limits | Same tokens, different grid |
|---|---:|---:|---:|---:|
| Original roots | 566 | 16 | 12 | 4 |
| Adjacent pixels | 2,262 | 0 | 0 | 0 |
| Regular grid | 49,152 | 12 | 12 | 0 |
| Additional roots | 9,959 | 250 | 210 | 40 |
| Additional adjacent pixels | 39,826 | 0 | 0 | 0 |
| Fixed dimensions | 43,264 | 0 | 0 | 0 |

The 145,029 rows include 367 repeated inputs across groups. Deduplication uses width, height, patch size, downsampling and cap. On the regular grid, the [base revision](https://github.com/deepseek-ai/DeepInfer/blob/cdd32f0ce5827ccdb817745d961d27c5353ec61e/deepinfer/ve/processor/image_processor.py) differed from the exact-limit reference in 1,379 cases, the [PR revision](https://github.com/deepseek-ai/DeepInfer/blob/4e00dd970360598045b2b04e6b036fda41e64f7b/deepinfer/ve/processor/image_processor.py) in 12.

- The original grid uses both axes from 64 to 8,192 in steps of 64. It shares patch size 14, downsampling 2 and caps 1,024, 2,048 and 4,096 with the original roots.
- For each integer i from 1 to B−1, the root generator tries height-to-width ratios B/(i(i+1)) and i²/(B−i). It takes the smallest integer multiple of the reduced dimensions that triggers resizing. Original ratios range from 1/8 to 8 with both sides at most 8,192.
- Additional roots use ratios from 1/32 to 32 and sides up to 32,768. Patch size and downsampling pairs are (14,1), (16,2), (14,3), (16,4). Caps are 6, 32, 64, 128, 256, 512, 1,000, 4,095, 8,192 and 16,384. Neighbor sets change one axis by one pixel, remove roots and duplicates, and keep positive dimensions.
- The fixed grid crosses 26 lengths per axis with two patch sizes, four downsampling factors and eight caps. The complete lists are in the datasets function.

## Reproduce offline

From this directory, use Python 3.11 or later. The [record](results.json) and checker need only the standard library.

~~~sh
python -I -B -S verify.py
~~~

This reconstructs both mathematical references, all counts and row digests, checks the 16 changed original roots and validates the recorded source-test totals. The historical base result and upstream assertions require the separate source replay for fresh execution. In changed_roots each row gives cap, W, H, affected axis, two exact bounds, then width in patches, height in patches and token count for #424 and the same three fields for the local comparison. Missing counters mean zero.

## Reproduce with pinned upstream functions

For a complete repository checkout or source ZIP, run these commands at its root. [The first run](../../rerun.py) downloads only missing inputs from the pinned commits. The second run uses only local files. Both replay the selected upstream functions and compare the entire JSON record.

~~~sh
python -I -B -S -X utf8 checks/rerun.py deepinfer ../deepinfer-inputs --fetch
python -I -B -S -X utf8 checks/rerun.py deepinfer ../deepinfer-inputs
~~~

Alternatively, save the four linked files byte-for-byte in a separate directory under the names shown. Run the manual command below from the study directory. The replay verifies SHA-256 in its pins table. No third-party packages, test runner, models or images are needed.

- [base.txt](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/cdd32f0ce5827ccdb817745d961d27c5353ec61e/deepinfer/ve/processor/image_processor.py) at cdd32f0ce5827ccdb817745d961d27c5353ec61e
- [head.txt](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/4e00dd970360598045b2b04e6b036fda41e64f7b/deepinfer/ve/processor/image_processor.py) and [tests.txt](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/4e00dd970360598045b2b04e6b036fda41e64f7b/tests/ve/test_image_processor.py) at 4e00dd970360598045b2b04e6b036fda41e64f7b
- [golden.txt](https://raw.githubusercontent.com/deepseek-ai/DeepInfer/a79e564b4e479554bd0158d7c23c2cf15f686890/tests/ve/test_image_layout_golden.py) from [#114](https://github.com/deepseek-ai/DeepInfer/pull/114) at a79e564b4e479554bd0158d7c23c2cf15f686890

~~~sh
python -I -B -S replay.py INPUT_DIR --check
~~~

Each version under comparison passed 115 selected assertions over 18 geometry scenarios. These include 35 dimension and cap checks before the first tensor call, 20 assertions in the four rational-scaling cases, 56 in eight golden cases and four in the optional-settings test. Tensor construction, image processing and device integration were excluded. The separate floating-point minimum-pixel adjustment remains unchanged.

Windows and Linux used CPython 3.12.4. The emitted JSON with LF endings and a final newline has SHA-256 3919ef0d8a056293e26180d92f27f4b92588ad7434b97cab835ab9108aef06dd. The tests and implementation belong to the linked DeepInfer contributors. Codex assisted with the independent comparison.
