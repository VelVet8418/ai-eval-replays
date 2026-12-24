# When a passing test bypasses its own fixture

A [gbench reviewer](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8037207740) raised a test isolation question after the [PR author fixed the optional dependency check](../revision/). The installed command now works. Two separate tests depend on the layout in different ways. This study pins [c6740f0](https://github.com/google-deepmind/gbench/commit/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e), including its original tests.

| Files visible to the test | Full file, each OS | Does the missing-dependency test use its project fixture? | Packages it asks about |
|---|---:|---|---:|
| Neither | 15/16 | Yes | 1 |
| Project file only | 16/16 | Yes | 1 |
| Installed metadata only | 15/16 | No | 10 |
| Both | 16/16 | No | 10 |

**The failing test** reads the project name from [pyproject.toml](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/tests/test_doctor.py#L20-L24). It fails with a missing name if the file is absent.

**The passing test** replaces [the fallback project reader](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/tests/test_doctor.py#L156-L166) with a one-package list containing pandas. It treats every package as missing and checks for a pandas message. The [production reader](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/gbench/doctor.py#L54-L69) consults installed metadata first. That list already contains pandas.

- [Linux calls](linux.json) show that the installed cases never invoked the fallback. Two real layouts, four combinations and a synthetic case were run separately. The source checkout used for building also had egg-info, so it was kept separate.
- In [Windows controls](windows.json), changing the fixture to a fictitious package still passed in both layouts containing the real distribution metadata. Both failed without the distribution. [Input hashes](inputs.json) tie the run to the prior wheel and the unmodified test. All 378 package files matched the checkout.
- Removing **only the pandas declaration** from a disposable metadata copy made the target test fail on each host. This artificial case diagnoses the test's dependence on the installed list.
- In separate copies of the test, intercepting the distribution query instead gave the test exactly one package. That focused case passed in six Windows and seven Linux layouts. A deliberately wrong distribution fixture failed in all six Windows layouts. The project-name test remains a separate issue.

## The documentation failure

[Python 3.11](https://github.com/google-deepmind/gbench/actions/runs/51553296440/job/159522158566) and [3.12](https://github.com/google-deepmind/gbench/actions/runs/51553296440/job/159522158549) each reported 11,619 passed, one failed, 123 skipped and two expected failures in their main pytest session. The [upstream diagnosis](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8038059170) concerns four lines in [the smoke guide](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/docs/smoke.md#L27-L30). [Extracted job counts](jobs.json) are kept separate from local runs.

Both hosts reproduced the failure of the [general documentation check](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/tests/test_shard_harness_suites.py#L99-L117). The identically named test scoped to 14 specific suite documents passed all 14 cases. The general check recognizes an evaluation selection and expects a token budget. The [CLI dispatcher](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/gbench/cli.py#L2664-L2669) returns directly through the diagnostic command.

| Argument to `gbench --doctor --evals` | Suites listed on each host | Exit on each host |
|---|---:|---:|
| safety | 20 | 0 |
| audio | 4 | 0 |
| pt | 18 | 0 |
| all | 111 | 0 |

The [Windows tests](pytest-windows.json), [plain Windows commands](plain-windows.json), [Windows command traces](cli-windows.json) and [Linux results](docs-linux.json) used Python 3.12.4 and pytest 8.4.2. The traced Windows environment included tree-sitter-python 0.21.0. The Linux installation did not include it. The earlier [core-only wheel checks](../revision/) ran the bare diagnostic separately on both hosts. The initial Linux trace retains only counts and the first three names for each command. Those agree with Windows. The recorded calls reached diagnostic suite resolution. No benchmark entry or outbound connection was observed by the Python hooks. Each invocation used a local ephemeral bind during urllib3's IPv6 check. [Blocking that bind on Windows](bind-windows.json) preserved the names and return codes. Two Windows traces contained a subprocess event of undetermined origin. These are process-level observations with limited coverage.

### Clean installs on both hosts

To compare every name, we then installed the cached full wheels in two fresh environments with core dependencies only. [Windows](core-windows.json) had 43 distributions and [Linux](core-linux.json) had 42. The common packages had identical versions. Windows also installed colorama. Both `uv pip check` runs returned 0. Neither the distribution nor the import for tree-sitter-python was present. On both systems the bare diagnostic and all four selections passed, with no stderr and no results directory. All 153 entries in the four lists matched in order across hosts and against the earlier Windows trace. The lists overlap, so 153 counts entries across invocations.

### The next revision

The [author reported a follow-up](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8038802860). [662b2ca](https://github.com/google-deepmind/gbench/compare/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e...662b2cad1797d18f0dcb0ffa7e5d4d55ec123cde) changed two files. We crossed the guide and scanner from the two commits in disposable copies on [Windows](new-windows.json) and [Linux](new-linux.json). The diagonal cases use the original pairings. The other two cases swap just one file.

| Smoke guide | Documentation scanner | Passed per OS | Lines flagged |
|---|---|---:|---|
| Earlier | Earlier | 14/15 | 27–30 |
| Revised | Earlier | 14/15 | 30–33 |
| Earlier | Revised | 15/15 | None |
| Revised | Revised | 15/15 | None |

Moving the paragraph changed only the line numbers. The revised scanner exempts the diagnostic command. It passed with both guides. All 16 doctor tests also passed on both systems with the revised source tree and project configuration present. The four selections reuse the same 15 tests. These checks cover 31 distinct nodes per host. The CLI, doctor implementation and test for missing dependencies are unchanged between these two revisions. These are targeted local results. Follow the [upstream PR](https://github.com/google-deepmind/gbench/pull/145) for CI status.

## Reproduce the checks

Run these from the repository root on Python 3.11 or newer with the standard library. The first command prints six rows. The four booleans are the original pandas assertion, the deliberately wrong fallback, the isolated distribution fixture and its deliberately wrong counterpart.

~~~sh
python -I -B -S -X utf8 checks/doctor/metadata/isolation/replay.py
python -I -B -S -X utf8 checks/doctor/metadata/isolation/verify.py
python -I -B -S -X utf8 checks/doctor/metadata/isolation/docs.py
python -I -B -S -X utf8 checks/doctor/metadata/isolation/test_offline.py
python -I -B -S -X utf8 checks/doctor/metadata/isolation/revision.py
~~~

The replay restores the exact revised doctor source from [the earlier snapshot](../doctor.base) and verifies the result before executing it. It runs the real dependency reader against temporary metadata assembled from the [65 recorded declarations](../revision/results.json), a minimal project file when present, and controlled version lookups. It reproduces the two relevant assertions. The remaining tests and CLI observations are checked from records. The fourth command checks that 37 edits to those records or the probes are detected. The final command validates the four pairings and 16 doctor tests and rejects seven additional edits.

To repeat the native documentation check independently, build the [pinned wheel](../revision/) and install its core dependencies and pytest 8.4.2 in an isolated environment. From a clean copy of the pinned source run the following. Disable third-party pytest plugin autoload. This independent procedure uses the Linux `--noconftest` option. The original Windows pytest run included conftest. One failure and 14 passes are expected at this revision. Run the four commands from the table outside the checkout using the installed CLI.

~~~sh
python -I -B -m pytest --noconftest -p no:cacheprovider -q tests/test_shard_harness_suites.py::test_every_documented_eval_command_passes_max_output_tokens tests/test_shard_agentic_suites.py::test_every_documented_eval_command_passes_max_output_tokens
~~~

[Google LLC license](../GBENCH-LICENSE) · [Notice](../../../../licenses/NOTICE-gbench.txt) · [Earlier installed-wheel report](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317). OpenAI Codex assisted this independent check. The upstream author owns the CLI and conditional-extra fix. No model serving or GPU benchmark was run.

## 中文摘要

这三个现象分别有独立证据。原作者修复了可选依赖误报，安装版在两端只装核心依赖时都能通过。源码配置缺失会让一项旧测试读不到项目名。另一项缺包测试即便通过，也可能使用真实安装清单里的十项依赖，跳过它自己设置的单项输入。六种文件布局和四种输入可以离线重放。

另一个失败来自文档测试。两个系统都复现了四条例子被判缺少输出上限的结果。两个全新的纯核心安装环境分别运行了裸诊断和四条带套件选择的命令，均退出 0。四张列表合计 153 个条目，按顺序逐项一致。列表之间有重叠。作者随后在 662b2ca 修改文档和扫描器。两端交叉验证发现，只换文档仍有一项失败，换新扫描器后两版文档都通过 15/15。源码下的诊断模块也通过 16/16。
