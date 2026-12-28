# Can a wrong submission earn 1.0 by changing the row order?

[Try the 24 × 24 grid](https://velvet8418.github.io/ai-eval-replays/checks/uw-order/?lang=en) · [Standalone HTML](index.html) · [Independent report on PR #182](https://github.com/openai/mle-bench/pull/182#issuecomment-8143733908) · [中文摘要](#中文摘要)

Yes, in **24 of 576** row orders on the original UW-Madison grader with these four synthetic masks. The same 24/576 rate applies to a completely correct prediction. [Anuja-Khatri reported the row alignment issue](https://github.com/openai/mle-bench/issues/160). [prateekkumbar4546 proposed matching on `(id, class)`](https://github.com/openai/mle-bench/pull/182). TheOutlandsDev suggested an additional mixed-size check there. This independent experiment holds image size fixed and varies the order on both sides.

## Change the order, keep the prediction

Take one case-day with two 4 × 4 slices. Each slice has two classes, `large_bowel` then `stomach`. The four run-length encodings are `2 1`, `4 1`, `10 1` and `13 1`. Fit exactly one pixel per key. Keep the keys and optionally swap the two predicted masks on either the first slice or both slices. Independently permute the answer rows and the submission rows. The public `Grader` scores all 24 × 24 combinations for each prediction on both versions.

| Prediction | Base gives 0.6 | 0.7 | 0.8 | 1.0 | Patched, all 576 |
|---|---:|---:|---:|---:|---:|
| All correct | 216 | 192 | 144 | 24 | 1.0 |
| Swap the two classes on slice 1 | 216 | 192 | 144 | 24 | 0.8 |
| Swap the classes on both slices | 216 | 192 | 144 | 24 | 0.6 |

A minimal false positive uses reference keys `A B C D` and submission keys `B A D C`, with both class pairs swapped. The pixel sequence is identical by position. All four keys have the wrong prediction. Choose **Swap on both** and **Find a 1.0** to inspect one such pair.

The slice unions remain identical for this construction. The Hausdorff part contributes 0.6 and each matching pixel adds 0.1 through Dice. Four distinct matches, two matches, one match and zero matches have 1, 6, 8 and 9 relative permutations respectively. Each appears once for each of 24 answer orders. This calculation is specific to these masks.

## Invalid submissions and platform differences

For each of 24 initially matching orders, change one of four rows. Repeat for a missing class, an unknown class, a duplicate key and an extra row. The base gave 1.0 to all 384 malformed submissions. The proposal rejected all 384. Windows and Linux agreed on every grade and validation decision.

The 11 tests from the proposal passed on both patched runs. The base passed 1/11 on Windows and 2/11 on Linux. The extra Linux pass was `test_grading_does_not_mutate_inputs`. With NumPy 1.26.4 the default integer width was 32 bits on this Windows host and 64 bits on Linux. [Six controls per version](frames.py) start the dimension columns as `int64`, `int32` or nullable `Int64`, each with and without an empty mask. The base casts dimensions to the platform type and can fill missing mask values in place. The proposal preserved the input tables.

[Source pins](sources.json) · [Windows grades](observations.json) · [Linux grades](observations-Linux.json) · [Windows tables](frames.json) · [Linux tables](frames-Linux.json) · [Checksums](hosts.json)

## Reproduce

Run from this directory. The first three commands need only Python 3.12 and the files in this folder.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 build.py --check
```

The replay below executes pinned third-party code. Use a trusted disposable environment and a fresh package directory. The saved runs used CPython 3.12.4, pandas 2.2.3, NumPy 1.26.4 and SciPy 1.14.1.

```sh
python -m pip install --only-binary=:all: --no-deps --target site-uw -r requirements.txt
python -I -B -S -X utf8 rerun.py --fetch --site site-uw
python -I -B -S -X utf8 rerun.py --fetch --site site-uw --frames
```

The source loader compares each file with its pinned Git blob. Supply `--sources DIR` instead of `--fetch` for a local copy. Put [3f3a50b](https://github.com/openai/mle-bench/tree/3f3a50b15ed3a7362562dd3153bae373dde8f4d5) under `DIR/mle` and [d0ab636](https://github.com/prateekkumbar4546/mle-bench/tree/d0ab636cc2cd69f2f885d0bdcd6669522a8f8e05) under `DIR/mle182`. Both versions use the same proposal test file. Use `--out FILE` to save fresh results without comparing host versions.

These are synthetic scoring checks. No competition data, patient images, medical inference or model calls were involved.

## 中文摘要

把两张切片上的类别全部互换，预测就错了四行。只要再把提交行序排成 B、A、D、C，原版就可能按位置把四行全部判对。参考答案和提交各有 24 种排列，原版在其中 24 对上给出满分。作者的提案按切片编号和类别配对，同一预测在全部 576 对上都得到 0.6 分。只换第一片得 0.8，全对得 1.0。两端分数和异常判定一致，原版的输入表改写测试存在平台差异。

[试着换行](https://velvet8418.github.io/ai-eval-replays/checks/uw-order/?lang=zh) · [回到总览](../../README.md)
