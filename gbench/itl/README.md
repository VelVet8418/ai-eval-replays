# Can a NaN count decide a stress benchmark?

At a 10 ms P99 target, [gbench 40cbfde8](https://github.com/google-deepmind/gbench/tree/40cbfde81db9009ffd22c18804799c86faefae25) accepted a server histogram whose overflow bucket held a NaN count. In two scripted examples, falling back to client measurements reversed the verdict in opposite directions.

[Candidate patch](gbench-itl.patch) · [HTTP records](checks.json) · [Linux grid](linux.json) · [Windows grid](windows.json) · [Earlier study](../) · [中文摘要](#中文摘要)

A [separate timer study](../clock/) reproduces a noisy client-side assertion both with and without this change. Its suggested test change is separate from PR #165. Neither experiment ran a real model server.

## Four local HTTP comparisons

[The probe](probe_loopback.py) reads two `/metrics` snapshots from the upstream loopback stub. It feeds them and synthetic request records through the stress runner's cohort and rate checks. Each row uses 100 scripted server observations. The `+Inf` bucket edge is valid. Its **count** is the field we vary.

| Within 10 ms | Client gap | Overflow count | Baseline | Candidate |
|---|---:|---:|---|---|
| 99 / 100 | 40 ms | 100 | Server pass | Server pass |
| 99 / 100 | 40 ms | NaN | Server pass | Client fail |
| 98 / 100 | 5 ms | 100 | Server fail | Server fail |
| 98 / 100 | 5 ms | NaN | Server fail | Client pass |

[The consistency check](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/gbench/analysis/perf_method.py#L89-L121) compares an absolute difference with a tolerance. A NaN difference never exceeds it. The candidate checks the total and every bucket delta for finiteness. Invalid histograms now use the [existing fallback](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/gbench/runners/stress.py#L1654-L1674). The stress methodology component `itl_metric` advances from 3 to 4, splitting the stress comparison history even for clean runs. The serving version stays unchanged.

## Recheck on the newer snapshot

Linux and Windows reproduced the [same 19,008 paired decisions](../decisions.jsonl.gz) from 1,056 pairs of synthetic scrapes. The two upstream modules used by the grid are unchanged from the earlier study. The smaller patch retains the same production change and adds four regression cases. Count each combination once across revisions, systems and repetitions.

- Of 864 pairs with non-finite counts, the baseline rejected 576 and the candidate rejected all 864. In the 15,552 related decisions, 192 changed from pass to fail and 384 changed from fail to pass.
- All 24 healthy pairs and 144 existing integrity controls retained their decisions. Both versions accepted all 24 pairs lacking an overflow bucket on both sides.
- The grid uses the upstream parser and gate with the extracted `_test_rate` method and scripted statistics. These counts describe the grid alone. No model inference, GPU benchmark or estimate of production frequency is involved.

## Reproduce

From the root of this repository, Python 3.10+ can recount the shared archive and check both recorded grid summaries, patch and script hashes, and the expected outcomes of each HTTP control. This reads local evidence only.

```sh
python -I -B -S -X utf8 gbench/itl/verify.py
```

For a fresh grid replay, point `GB` at a clean gbench checkout at `40cbfde81db9009ffd22c18804799c86faefae25`. Git applies the production hunk to a temporary copy. Compare `rows_sha256` and `groups` with the recorded summaries.

```sh
GB=/absolute/path/to/gbench
python -I -B -S -X utf8 gbench/itl/replay.py \
  "$GB/gbench/analysis/perf_method.py" "$GB/gbench/runners/stress.py" \
  gbench/itl/gbench-itl.patch
```

For the HTTP probe and targeted tests, use a disposable checkout with [upstream test dependencies](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/CONTRIBUTING.md) installed, including SciPy and aiohttp. The following commands modify that checkout. The probe requires the expected version in advance. On Windows, switching the two version labels caused both runs to fail as expected.

```sh
STUDY="$PWD/gbench/itl"
cp "$STUDY/probe_loopback.py" "$GB/tests/"
cd "$GB"
python -m pytest -q tests/test_perf_method.py tests/test_stress.py tests/test_scaffold_runner_inputs.py
GBENCH_ITL_VARIANT=baseline python -m pytest -q -s tests/probe_loopback.py
git apply "$STUDY/gbench-itl.patch"
GBENCH_ITL_VARIANT=candidate python -m pytest -q -s tests/probe_loopback.py
python -m pytest -q tests/test_perf_method.py tests/test_stress.py tests/test_scaffold_runner_inputs.py
```

On Linux and Windows with Python 3.12.4, the three files passed 212 tests on the baseline and 216 after the patch. The four HTTP pairs also matched across platforms. To see the four failures independently, run these commands in a second clean checkout with `STUDY` set as above.

```sh
git apply --include=tests/test_perf_method.py "$STUDY/gbench-itl.patch"
python -m pytest -q tests/test_perf_method.py -k nonfinite_histogram_counts_are_refused
```

## 中文摘要

在 10 毫秒的 P99 阈值下，服务端溢出桶的计数为 NaN 时，原版仍会采用该直方图。候选补丁改用已有的客户端回退逻辑。通过本地 HTTP 读取指标的四组对照中，两组正常输入结果不变，两组异常输入分别由通过转为失败、由失败转为通过。

Linux 和 Windows 各自通过 212 个原有测试，新增四例在原版全部失败，修改后 216 项全部通过。两端复现了相同的 19,008 个配对判定。864 对含非有限计数的快照中，被拒绝的直方图从 576 对增至 864 对。双侧都缺溢出桶的 24 对仍被接受。请求记录和指标为合成输入，不能据此估计线上影响比例。该候选会更新压力测试方法版本，与已合入的 JSONL 测试修复 [#142](https://github.com/google-deepmind/gbench/pull/142) 分开记录。

[Source notice](https://github.com/google-deepmind/gbench/blob/40cbfde81db9009ffd22c18804799c86faefae25/NOTICE) · [Apache License 2.0](../../licenses/Apache-2.0.txt) · [Sources and changes](../../NOTICE.md). Original gbench code copyright Google LLC. Independent, AI-assisted replay and candidate changes, December 24, 2026. No upstream acceptance is claimed for this patch.
