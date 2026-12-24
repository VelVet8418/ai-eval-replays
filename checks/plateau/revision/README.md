# Optax after the float16 regression report

[Original experiment](../README.md) · [Our report](https://github.com/google-deepmind/optax/pull/1950#issuecomment-8020857192) · [Author's response](https://github.com/google-deepmind/optax/pull/1950#issuecomment-8035260274) · [Updated scheduler](https://github.com/google-deepmind/optax/blob/b93a2528a55f33c4f22372d5071d9a203c3d0a36/optax/contrib/_reduce_on_plateau.py#L118-L130) · [Regression test](https://github.com/google-deepmind/optax/blob/b93a2528a55f33c4f22372d5071d9a203c3d0a36/optax/contrib/_reduce_on_plateau_test.py) · [Results](results.json)

**All 16 regressions from the earlier PR disappeared on the original grid.** The author changed the arithmetic for positive and negative metrics and added a float16 test. At `rtol=0.9999`, metrics 1 then 0 now leave the scale at 1. The previous revision reduced it to 0.5. The revised scheduler also retained all 154 corrections relative to the base.

| Measured on each CPU host | Base c285edb | Earlier PR 595277a | Author revision b93a252 |
|---|---:|---:|---:|
| Original grid, exact matches / 448 | 292 | 430 | 446 |
| Tests from the updated file, passed / 14 | 11 | 13 | 14 |
| Separate threshold probes, exact matches / 1,344 | 908 | 1,104 | 1,162 |

The two remaining original rows use the same input in direct and JIT mode. With float16, metrics 1 then 0 and `rtol=0.99999999`, the positive coefficient rounds to zero. The base leaves the best value at infinity and ends at scale 0.25. Both PR revisions end at 0.5. The exact reference keeps the scale at 1.

## A negative metric that still changes the decision

The following example was selected **after** inspecting the threshold sweep. The updated implementation produces `[-3.0, 0.5, 0.5]` for final best, scale and scaled unit update. The preceding PR produces `[-3.3125, 1.0, 1.0]`. Both CPUs gave the same answer under direct calls and JIT.

The example imports whichever scheduler is on the Python path. Installing the pinned helper wheel alone selects its bundled version. Use `python -I -B -X utf8 replay.py --fetch --part example` from this directory to compare the three exact revisions after following the [setup instructions](#replay-against-jax).

~~~python
import jax.numpy as jnp
from optax.contrib import reduce_on_plateau  # from the selected source revision

tx = reduce_on_plateau(factor=0.5, patience=1, rtol=0.1, atol=0.0)
one = jnp.array(1.0, jnp.bfloat16)
state = tx.init(one)
for metric in (-3.0, -3.3125):
    update, state = tx.update(one, state, value=jnp.array(metric, jnp.bfloat16))
print([float(state.best_value), float(state.scale), float(update)])
~~~

The metric falls by 0.3125, more than the requested 10% of 3. The calculation rounds twice.

1. The mathematical cutoff is about −3.3. Rounded once to bfloat16 it is −3.296875. The metric −3.3125 lies one representable step below that cutoff.
2. The coefficient `1 + rtol` becomes 1.1015625 at bfloat16 precision. Multiplication by −3 gives −3.3046875 before the second rounding. This is exactly halfway between those two adjacent values.
3. Ties-to-even gives −3.3125. Now the metric equals the computed cutoff, so strict less-than fails. Both the exact and the once-rounded references accept the improvement.

## Sensitivity to the reference

We fixed [the second grid](plan.json) before running it. For each of four dtypes, seven tolerances, eight positive or negative first values and two dispatch modes, we chose the nearest representable cutoff and its two neighbours. This gives 1,344 rows including 18 present in the original grid. Keep the grids separate. The direct and JIT executions form 672 pairs with identical recorded states.

The primary reference compares `second < first - abs(first) * rtol` using exact fractions of the supplied binary64 tolerance and the actual dtype-cast metrics. A secondary, post-hoc reference rounds the final cutoff once to the state dtype, ties to even, before comparing. The two references disagree on 164 rows.

| On the second grid | Earlier PR misses | Updated misses | Corrected | Newly missed |
|---|---:|---:|---:|---:|
| Exact comparison | 240 | 182 | 90 | 32 |
| Round cutoff once | 100 | 30 | 96 | 26 |
| Exact, negative first value only | 94 | 100 | 4 | 10 |
| Round once, negative first value only | 0 | 14 | 0 | 14 |

Of the 182 misses against the exact reference, 158 were at the nearest value and 24 at its lower neighbour. All were missed improvements. All 94 exact equalities and all 638 values strictly above the cutoff produced the expected result. **20 rows went from matching both references to missing both**, ten of them starting negative. The base had 48 initial-state failures. The earlier and updated PR had none.

A local diagnostic that widens threshold products to at least float32 matches 1,238 of the 1,344 exact outcomes. It also misses 82 outcomes with the once-rounded reference. The ranking depends on the chosen arithmetic. These inputs concentrate on rounding boundaries. They cannot tell us how often a training run would change, which precision a library should promise, or how a GPU would behave.

## Verify without dependencies

Keep this directory inside the complete repository so the earlier inputs are available. From this directory, using Python 3.11 or newer, both commands work offline. The first checks both stored runs and the [prior observations](../windows.json). The second runs 17 mutation cases in memory and checks the exact reason each case is rejected. One case changes both dispatch modes together.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
~~~

[Linux](linux.json.gz) and [Windows](windows.json.gz) each contain one compressed JSON object. The keys `fixed`, `neighbours` and `native` hold the original replay, the boundary sweep including initial states and the named test outcomes. Each triple is best, scale and scaled unit update. The verifier rebuilds coordinates using rational spacings while the live runner searches ordered bit patterns. It compares the hosts before reporting a single count. The measured plan had a final blank line, restored for its original SHA-256 check.

## Replay against JAX

We used Python 3.12.4 with [the pinned packages](../requirements.txt), JAX 0.12.2, the CPU backend and x64 enabled for the scalar probes. Install in a clean virtual environment. The commands below fetch only the two pinned upstream files into memory and verify their [SHA-256 values](records.py) before loading them. The short example needs no full Optax checkout.

~~~sh
python -m pip install --only-binary=:all: -r ../requirements.txt
python -I -B -X utf8 replay.py --fetch --part example
python -I -B -X utf8 replay.py --fetch
~~~

For offline use, pass `--source PATH` in place of `--fetch`. Point it at the directory containing the two linked upstream files, with their original names and LF endings. The optional parts are `example`, `native`, `fixed` and `neighbours`. The default compares both grids and all 42 test outcomes, including expected historical failures. The optional replay runs source code. Review it and use an isolated environment.

The scalar harness loads each scheduler with Optax 0.2.9 supplying the helper APIs. The focused comparison runs the **same updated test file** against three schedulers. Windows used the installed helper APIs and a module substitution. Linux used a fresh process with the upstream source tree at b93a252 and only the scheduler swapped for historical comparisons. The portable runner uses the installed-package approach. It also reproduced the same named outcomes on Linux. Only the focused test file was run. No accelerator, full training job or full upstream test suite was used.

## Full-package controls

We also checked five two-step inputs through the public import above. For each of the three revisions we used its **entire** `optax/` directory. All 132 files matched the selected Git objects. Each process loaded 74 Optax modules from the selected tree. On each host the 60 observations cover five inputs, three revisions, direct and JIT calls, and x64 disabled and enabled. The four executions for each input and revision agreed.

[The saved records](packages.json) include initial as well as final states. For example the base at the extreme positive tolerance already has an infinite best and a scale of 0.5 after the first input. Both PR versions establish the initial best correctly. The two ordinary controls use −3 then −4 and 3 then 2.75 at 10% tolerance. Every version accepts the former and rejects the latter.

For an optional live public-import check, use a local Git repository containing the desired Optax object. From this directory replace `PATH_TO_OPTAX` with that repository's location. Repeat with the other commit IDs listed in [packages.json](packages.json) to compare all three revisions. Choose an unused name for the ZIP in the checkout before running. The script compares the 132 paths and file hashes to the saved tree before importing anything from it. Each command uses LF files and a fresh process with the pinned JAX environment above. The commands below run one revision.

~~~sh
git -c core.autocrlf=false -C PATH_TO_OPTAX archive --format=zip --output=plateau-check.zip b93a2528a55f33c4f22372d5071d9a203c3d0a36 optax
python -I -B -X utf8 packages.py --archive PATH_TO_OPTAX/plateau-check.zip
~~~

The regular offline check covers the saved observations without a checkout.

Independent analysis with OpenAI Codex assistance. The upstream change and its new test are the PR author's work.

## 中文摘要

作者修订后，原先 448 行的精确命中从 430 提高到 446。原有 154 项修正全部保留，16 个新增误判全部消除，作者新增用例所在的测试文件通过 14/14。剩余两行是同一组极端容差在直接调用与 JIT 下的结果。

另测 1,344 行阈值邻点。新版修正了 90 行，也新增了 32 行误判。换用阈值只舍入一次的参考，两个版本各有 100 和 30 行分歧。两套参考都支持本文的负数例子。指标从 −3 降至 −3.3125 已超过 10% 的改善门槛，但新版阈值经两次舍入变为 −3.3125，严格小于不成立，学习率被减半。两组输入有 18 行重合，不能相加，也不能据此推算训练中出现的频率。
