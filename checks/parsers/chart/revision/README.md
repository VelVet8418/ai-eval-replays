# GLM-V #299 · digit separators after the author's revision

[cdzdd's update](https://github.com/zai-org/GLM-V/pull/299/commits/779f319a9878e211b0011d08d093a85b6291962a) sent all **540** malformed comparisons in the [original replay](../README.md) back to the fallback branch. The two valid examples in the author's tests still received full credit. The implementation and its regression tests are the upstream author's work. OpenAI Codex assisted with this independent replay and report.

[Saved observations](result.json) · [Replay and offline check](verify.py) · [中文摘要](#中文摘要)

Each cell gives **full / zero / fallback** counts. Full and zero are direct numeric or exact-match results. Fallback means that a local marker received the original arguments. No online judge ran.

| Input group | Base e584620 | Earlier c354254 | Revised 779f319 |
|---|---:|---:|---:|
| Original 540 directional comparisons | 0 / 0 / 540 | 540 / 0 / 0 | 0 / 0 / 540 |
| Author's eight malformed strings, both directions | 0 / 0 / 16 | 12 / 4 / 0 | 0 / 0 / 16 |
| Author's two valid separators | 0 / 0 / 2 | 2 / 0 / 0 | 2 / 0 / 0 |
| Ten original controls | 1 / 0 / 9 | 5 / 2 / 3 | 5 / 2 / 3 |
| Additional malformed separators | 0 / 0 / 240 | 120 / 120 / 0 | 0 / 0 / 240 |
| Additional valid separators | 0 / 0 / 40 | 20 / 20 / 0 | 20 / 20 / 0 |
| Exact match of two identical malformed strings | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |

There are 849 cases per revision and 842 distinct (prediction, reference, question) tuples. Six author comparisons overlap with the original 540. One valid pair overlaps with the ten controls. The earlier revision reads `1_.0` and `1._0` as one, hence four zeros against ten across both directions. Comparing `1__0` to itself takes the exact-string shortcut before parsing in all revisions.

## Design

- For 10 through 99, add one leading or trailing underscore or two internal underscores, then swap sides. The ten controls preserve the original questions and tolerance, including 2023 versus 2024 with and without a question.
- Check the two separator tests' parameters, argument order and expectations from their syntax tree. Only the reviewed `ChartVerifier.judge` methods run. The harness sets the minimum to zero, tolerance to 0.025 and fallback on. It does not run the full pytest suite, package initialization or answer extraction.
- Insert one or two underscores at every boundary of `12.50`, `-37.25`, `+12.50e+02` and `-32.50E-02`, including both ends. Compare to the ungrouped value and twice that value in both directions. Only one underscore between digits is valid here. These synthetic cases do not measure production frequency.
- The offline oracle uses an ASCII numeric grammar and rational arithmetic. It reconstructs the earlier behavior by removing underscores and models the original strict SymPy conversion for these strings. The saved SHA-256 covers all ordered fixtures and three branch labels per case. It does not authenticate the external source files, which have separate pins.

## Reproduce

From this directory with Python 3.12, verify all group counts and the ordered digest using the standard library.

~~~sh
python -I -B -S -X utf8 verify.py
~~~

For the native replay, the original baseline needs `sympy==1.13.1`. Windows and Linux used CPython 3.12.4. Both native runs agreed on the ordered digest and the saved result. Save the four linked raw files without byte changes in an external directory, with the names shown below. Keep that directory outside the published tree.

- [chart-base.txt](https://raw.githubusercontent.com/zai-org/GLM-V/e584620b056a03545f3038cb7e7f8d83fc67fc14/glmv_reward/src/glmv_reward/verifiers/chart_verifier.py)
- [chart-pr.txt](https://raw.githubusercontent.com/zai-org/GLM-V/c354254d02d579fda6a8d047d97bfab06c51e93c/glmv_reward/src/glmv_reward/verifiers/chart_verifier.py)
- [chart_verifier.py](https://raw.githubusercontent.com/zai-org/GLM-V/779f319a9878e211b0011d08d093a85b6291962a/glmv_reward/src/glmv_reward/verifiers/chart_verifier.py)
- [test_chart_verifier.py](https://raw.githubusercontent.com/zai-org/GLM-V/779f319a9878e211b0011d08d093a85b6291962a/glmv_reward/tests/chart/test_chart_verifier.py)

~~~sh
python -I -B -X utf8 verify.py --sources /path/to/inputs
~~~

Both commands compare against the saved result. The native command also verifies all four SHA-256 pins and checks every branch against the oracle. Source files remain with the [upstream project](https://github.com/zai-org/GLM-V/blob/779f319a9878e211b0011d08d093a85b6291962a/LICENSE).

## 中文摘要

作者 cdzdd 的新提交使原有 540 条双向比较全部由直接判满转为回退。新增 240 条分隔符位置不合法的小数和科学记数法输入也全部回退。40 条合法对照维持 20 条满分、20 条零分。若两侧字符串都为 `1__0`，三版均先按完全相等判满。每版 849 条用例，去重后为 842 组输入。Windows 与 Linux 两端结果一致。仅核对判分分支，没有调用在线裁判，也没有估算实际数据中的出现频率。
