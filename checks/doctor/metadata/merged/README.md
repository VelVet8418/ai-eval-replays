# Does gbench doctor still work after the merge?

**Yes, on both tested systems.** With core dependencies alone, a complete wheel from [the merged source](https://github.com/google-deepmind/gbench/commit/85b642efa53cd3504447aae082be29f79d72c954) passed all five diagnostic commands on Windows and Linux. Adding only `tree-sitter-python==0.21.0` with `--no-deps` left the outcome and suite order unchanged.

**Credit** · Jass-pvt authored [gbench #145](https://github.com/google-deepmind/gbench/pull/145), including the fix and regression test. VelVet8418 contributed [one installed-wheel reproduction](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317), [acknowledged by a project member](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8037207740), and independently tested the result. OpenAI Codex assisted with the reproduction and verification. These are separate contributions.

## What changed for users

| Source | Core only, CLI exit | After adding the optional package | Core requirements selected |
|---|---:|---:|---:|
| [Original report](../WHOLE.md) | 1 | 0 | 11 |
| [Author’s fix](../revision/) | 0 | 0 | 10 |
| [Merged code](results.json) | 0 | 0 | 10 |

Both hosts gave the exits above for `gbench --doctor`. The package manager’s dependency check passed even in the original failing case. The optional dependency has a platform condition before its extra marker. The original filter missed that marker.

| System | Distributions, core → control | Installed CLI, core | Installed CLI, control | Separate source tests |
|---|---:|---:|---:|---:|
| Windows | 43 → 44 | 5/5 | 5/5 | 16/16 |
| Linux | 42 → 43 | 5/5 | 5/5 | 16/16 |

We built complete wheels independently with CPython 3.12.4, setuptools 80.9.0 and wheel 0.45.1. Each fresh runtime installed a wheel with the same pinned package versions used for that host in the earlier study. We ran `uv pip check` with uv 0.9.21, called the core dependency check and ran these five commands outside the source tree. We repeated them after adding the one package.

~~~sh
gbench --doctor
gbench --doctor --evals safety
gbench --doctor --evals audio
gbench --doctor --evals pt
gbench --doctor --evals all
~~~

All 20 invocations exited 0 and reported PASS. Bare doctor printed no list. The four presets selected 20, 4, 18 and 111 suites in the same order as [the earlier diagnostics](../isolation/). Overlap leaves 133 distinct names across 153 positions. These commands select suites. They run no model evaluations or GPU workloads.

We also ran the original `tests/test_doctor.py` against source with pytest 8.4.2 in separate test environments. The earlier [15/16 installed-layout observation](../revision/) is a different experiment. This run covers the installed CLI and the source tests.

## Which revision landed?

[Approval](https://github.com/google-deepmind/gbench/pull/145#pullrequestreview-6497876983) referred to `c6740f0`. The [final PR revision](https://github.com/google-deepmind/gbench/commit/662b2cad1797d18f0dcb0ffa7e5d4d55ec123cde) was `662b2ca`. The merge landed at 18:32:53 UTC on December 24, 2026. We compared the branch with its common ancestor and the merge with its first parent. Both comparisons changed the same six paths.

* The two added files, `gbench/doctor.py` and `tests/test_doctor.py`, matched the approved revision byte for byte.
* Replaying the other four paths with `git merge-file --stdout` reproduced the landed bytes. Three paths differed from the final PR revision because main had also changed.
* A seventh path, `pyproject.toml`, matched the first parent. The four new optional declarations came from main. The 65 earlier requirements remained in order, giving 69 in all, with ten core requirements.

The Windows wheel’s METADATA had 297 CRLF line breaks. Converting those to LF reduced 26,572 bytes to 26,275 and reproduced the Linux METADATA digest. The two complete wheel hashes differ.

## Check the evidence

Keep the whole repository together. From its root run the standard-library checks with Python 3.11 or newer.

~~~sh
python -I -B -S -X utf8 checks/doctor/metadata/merged/verify.py
python -I -B -S -X utf8 checks/doctor/metadata/merged/test_offline.py
~~~

The first command checks the [record](results.json) against neighboring revision and isolation records. The second changes copies in memory after the file digest check. It rejects 41 edits, including four where all environments agree on a wrong result. Neither command rebuilds the wheels or contacts GitHub.

For an independent check, supply the [pinned GitHub source ZIP](https://codeload.github.com/google-deepmind/gbench/zip/85b642efa53cd3504447aae082be29f79d72c954) as `source.zip`. An optional local wheel can be checked with the second command. The upstream artifacts are supplied separately.

~~~sh
python -I -B -S -X utf8 checks/doctor/metadata/merged/artifacts.py source.zip
python -I -B -S -X utf8 checks/doctor/metadata/merged/artifacts.py source.zip --wheel gbench-0.7.1-py3-none-any.whl
~~~

[The artifact checker](artifacts.py) reconstructs the Git tree from 1,144 source files and their modes, then checks the six paths and the packaging control. A ZIP digest change from recompression is informational when the commit comment and tree still match. For wheels the checker compares the 318 Python sources under `gbench/`, all ordered requirement headers and both METADATA digests. Its scope excludes other wheel data, the RECORD manifest and whole-wheel identity. It reads the archives without running their contents.

## 中文摘要

Jass-pvt 提交并修复了 [#145](https://github.com/google-deepmind/gbench/pull/145)。VelVet8418 提供了一条安装复现，并在合入后独立重建和验证，使用了 OpenAI Codex 协助。仅装核心依赖时，早期版本误报缺少可选包，修复后和最终合入版本在两端都返回 0。

Windows 和 Linux 各测两种安装状态，每种运行五次诊断，合计 20 次全部通过。四个预设的 153 个位置对应 133 个不同名称，两端与获批版顺序一致。源码测试每端通过 16 项。这里核验的是安装、依赖和诊断输出，未运行模型评测或 GPU 任务。上方两条离线命令需要保留相邻目录，另可提供源码 ZIP 和 wheel 核对原始文件。
