# Three changes accepted in Google DeepMind gbench

[Three pull requests](https://github.com/google-deepmind/gbench/pulls?q=is%3Apr+is%3Amerged+author%3AVelVet8418) were merged under the GitHub account VelVet8418. All four changed files matched the corresponding PR head byte for byte at each merge. [Merge records](receipts.json) and [raw file digests](live.json) preserve that comparison. Later upstream edits are recorded separately.

| Change | Review | Commit on main | Verified effect |
|---|---|---|---|
| [#142](https://github.com/google-deepmind/gbench/pull/142) | [Approval](https://github.com/google-deepmind/gbench/pull/142#pullrequestreview-6484884565) | [e235c2c](https://github.com/google-deepmind/gbench/commit/e235c2c480257d83eafb92facbb4db668044b9b0) | The [Windows fixture](../windows.md) writes explicit LF and CRLF bytes. |
| [#165](https://github.com/google-deepmind/gbench/pull/165) | [Assessment](https://github.com/google-deepmind/gbench/pull/165#issuecomment-8037062543) · [Approval](https://github.com/google-deepmind/gbench/pull/165#pullrequestreview-6497815426) | [b34e567](https://github.com/google-deepmind/gbench/commit/b34e567e0cec461a46f2139594c7089b3dd08f31) | [Non-finite histogram counts](../itl/) are rejected. Stress records use ITL method 4. |
| [#173](https://github.com/google-deepmind/gbench/pull/173) | [Assessment](https://github.com/google-deepmind/gbench/pull/173#issuecomment-8037088144) · [Approval](https://github.com/google-deepmind/gbench/pull/173#pullrequestreview-6497825181) | [dcfbbc3](https://github.com/google-deepmind/gbench/commit/dcfbbc329e24d92ca7099812cf21c8e2f7ffe36e) | The [timing test](../clock/END_TO_END.md) checks client percentiles against observed gaps and the server bucket against the stub configuration. Only a test changed. |

## What ran after the merges

We used unchanged upstream source on Windows and Linux. The [Windows](windows.json) and [Linux](linux.json) records agree on every test name, outcome and test file SHA-256 for the following runs. All selected tests passed with zero skips. The rows overlap.

| Revision | Perf method | Stress | Scaffold inputs | Perf stubs | Passed per host |
|---|---:|---:|---:|---:|---:|
| #165 merge | 33 | 85 | 98 | Unselected | 216 |
| #173 merge | 33 | 85 | 98 | 19 | 235 |
| [8d4657f](https://github.com/google-deepmind/gbench/commit/8d4657fc9563bcdb2113f7fd8a6a450f21f0b2c6) | 33 | 85 | 99 | 19 | 236 |

The #173 commit has #165 as its direct parent. The [next three commits](https://github.com/google-deepmind/gbench/compare/dcfbbc329e24d92ca7099812cf21c8e2f7ffe36e...8d4657fc9563bcdb2113f7fd8a6a450f21f0b2c6) include [#168](https://github.com/google-deepmind/gbench/pull/168). Among the [six files checked](files.json), the method implementation and scaffold test changed. The sole new test covers SpecDec versioning. [Commit and blob IDs](sources.json) distinguish those changes from the accepted PRs.

All four non-finite count cases passed in each row. Both hosts observed `itl_metric=4` for stress and no such component for serving. Windows also checked its absence for SpecDec at the last revision. The two timing cases each assert 300 completed local stub requests. They use loopback HTTP, with no external model or GPU benchmark. A passed run cannot establish a flake rate.

**First Linux attempt at 8d4657f.** The first three files passed 217/217. The stub file reported 17 passes and two failures despite a zero driver process exit code. The [diagnostic record](driver.json) retains both failed node names, the test return code and a later incomplete recorder attempt. A separate child-import probe showed that the original driver could re-enter pytest while starting a worker. We intercepted the nested test call. Adding only a main guard to the driver let both timer cases pass. The full run above used that guard and recorded worker exits. No upstream code was changed. The original failure traceback is unavailable, so the precise failing assertion remains unknown.

## Upstream CI

Each PR recorded 12 successful and four skipped checks. These are results for the submitted heads. The following [eight job records](receipts.json) include separate pytest sessions. The first count is the primary session and the second is the additional session. Do not sum these with the local runs.

| PR | Python 3.11 | Python 3.12 | macOS | Windows |
|---|---:|---:|---:|---:|
| #165 | [11,608 / 5](https://github.com/google-deepmind/gbench/actions/runs/51504249212/job/159519224458) | [11,608 / 5](https://github.com/google-deepmind/gbench/actions/runs/51504249212/job/159519224899) | [401 / 15](https://github.com/google-deepmind/gbench/actions/runs/51504249212/job/159519224850) | [258 / 17](https://github.com/google-deepmind/gbench/actions/runs/51504249212/job/159519225035) |
| #173 | [11,604 / 5](https://github.com/google-deepmind/gbench/actions/runs/51545084931/job/159519697140) | [11,604 / 5](https://github.com/google-deepmind/gbench/actions/runs/51545084931/job/159519696956) | [401 / 15](https://github.com/google-deepmind/gbench/actions/runs/51545084931/job/159519696992) | [258 / 17](https://github.com/google-deepmind/gbench/actions/runs/51545084931/job/159519696974) |

Each Python primary session had 123 skips and two expected failures. The macOS and Windows primary sessions had two and one skips respectively, each with two expected failures. The Windows second sessions deselected two tests. No full CI rerun was attempted locally.

## Reproduce

From this repository's root, the first two commands use Python 3.11+ and the standard library offline. They check the recorded evidence and reject 16 deliberate edits. The last two commands optionally fetch public GitHub data and do not execute upstream source. They require network access and can encounter GitHub rate limits.

~~~sh
python -I -B -S -X utf8 gbench/merged/verify.py
python -I -B -S -X utf8 gbench/merged/test_offline.py
python -I -B -S -X utf8 gbench/merged/fetch.py --online
python -I -B -S -X utf8 gbench/merged/sources.py --online
~~~

For native runs, use a clean checkout of each pinned upstream revision and its test dependencies. Both systems used CPython 3.12.4, NumPy 2.5.5, aiohttp 3.14.5 and PyArrow 27.0.0. Windows used pytest 9.2.0 with pytest-asyncio 1.5.0. Linux used pytest 8.2.1 with pytest-asyncio 1.4.0. Set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` in your environment and run these commands in the checkout. Omit the second command at b34e567 to match the selection. If invoking pytest from a custom Python file, guard the entry point with `if __name__ == "__main__"` for spawned subprocesses.

~~~sh
python -B -m pytest -q -rs -p no:cacheprovider -p pytest_asyncio.plugin -o asyncio_default_fixture_loop_scope=function --tb=line tests/test_perf_method.py tests/test_stress.py tests/test_scaffold_runner_inputs.py
python -B -m pytest -q -rs -p no:cacheprovider -p pytest_asyncio.plugin -o asyncio_default_fixture_loop_scope=function --tb=line tests/test_perf_stubs.py
~~~

OpenAI Codex assisted the experiments and verification. [Source notices](../../NOTICE.md) · [Earlier local compatibility check](../compat/) · [Independent check of another contributor's doctor command](../../checks/doctor/metadata/isolation/).

## 中文摘要

Google DeepMind 已合入三份 gbench 改动。两台机器分别读取每份 PR 和合入提交，四个改动文件在各自合入时与投稿版逐字节一致。后续主线中两个相关文件已被其他改动更新。

两端在三个固定版本各通过 216、235、236 项测试，逐项核对了名称、结果和测试文件摘要。三行覆盖范围重叠。Linux 首轮的两项失败和一次未形成报告的尝试都已保留。测试入口加保护后，两项单跑和完整复测均通过。首轮缺少错误栈，无法断言当时失败的具体位置。计时测试使用本机模拟服务，没有测量真实模型吞吐。
