# gbench doctor after the conditional-extra fix

At [c6740f0](https://github.com/google-deepmind/gbench/commit/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e), the installed CLI passed on both hosts without tree-sitter-python. The earlier [52a0e43](https://github.com/google-deepmind/gbench/commit/52a0e4310a22c6a943dd055ebacbc84b39531984) had failed in that configuration. The [upstream change](https://github.com/google-deepmind/gbench/compare/52a0e4310a22c6a943dd055ebacbc84b39531984...c6740f09968238a8fd6b0b0f3042463a9e4f8e7e) and its regression test belong to the author of [PR #145](https://github.com/google-deepmind/gbench/pull/145). This is an independent check assisted by OpenAI Codex.

| Host | Installed distributions, core → control | Old CLI exit, core → control | Revised CLI exit, core → control | Revised wheel bytes |
|---|---:|---:|---:|---:|
| Windows | 43 → 44 | 1 → 0 | 0 → 0 | 6,004,069 |
| Linux | 42 → 43 | 1 → 0 | 0 → 0 | 6,004,035 |

All eight recorded host/revision/control combinations passed uv pip check. The only change in each control was adding tree-sitter-python 0.21.0 without dependencies. The old function selected eleven requirements and the revised one selected ten. No optional extra was requested. Each wheel contained 385 files. The two new builds retained the old per-host METADATA digest and all 65 Requires-Dist entries, including the one below.

~~~text
tree-sitter-python==0.21.0; (platform_machine != "ARM64" and platform_machine != "aarch64" and platform_machine != "arm64") and extra == "evals"
~~~

The earlier filter looked for an extra comparison immediately after the semicolon. The new filter recognizes it after the machine conditions. This exercise covers this wheel's declarations only. It does not test general marker parsing, version enforcement, or every gbench command.

The [reviewer acknowledged the installed-wheel case](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8037207740). An [independent follow-up](../isolation/) separates the project-name assertion from the passing missing-dependency test and reproduces the documentation failure on both systems.

## Recheck the saved evidence

From this directory run the standard-library checker with Python 3.12.

~~~sh
python -I -B -S verify.py
~~~

[Results](results.json) include earlier observations, the two new full builds, installed inventories, dependency checks and CLI results. The [verifier](verify.py) checks the saved digest and derives expected selections and diagnostic lines from this wheel's declaration structure. It compares the before/after inventories and exit codes. No wheel is bundled. The earlier observations are reused from the preceding experiment.

## Build and compare

We used CPython 3.12.4, uv 0.9.21, setuptools 80.9.0 and wheel 0.45.1. Each host separately built a full wheel from the same LF-normalized archive. Linux used constraints from the previous run. On Windows the download timed out. The fallback copied the previous runtime's core dependencies into a fresh environment, excluding gbench and tree-sitter-python, before installing the newly built wheel. We then repeated the Windows comparison in two additional empty environments using uv with copy mode and the previous run's version constraints. One installation downloaded missing wheels to complete the cache. The next installation used only the completed cache with --offline. Both installed the entire dependency set from wheels and neither used files from the earlier runtime. Both yielded the same complete observation record as the fallback, including inventories, installed module identity checks, diagnostics and exit codes. The table reports one result per condition. We compared installed names and versions with the earlier inventory for both host pairs. The extra Windows distribution was colorama.

To recollect with a fresh resolver use a POSIX shell with Git, uv and Python 3.12. Network access is required. Review upstream sources before running. The fetch is pinned to the reviewed commit so later PR updates do not change these inputs. A checkout already containing this commit also works. Wheel bytes can vary. Use the matching host inventory from results.json as constraints to repeat with the same dependency versions.

~~~sh
set -eu
work=$(mktemp -d)
cd "$work"
rev=c6740f09968238a8fd6b0b0f3042463a9e4f8e7e
git init -q mirror
git -C mirror fetch --depth=1 https://github.com/google-deepmind/gbench.git "$rev"
test "$(git -C mirror rev-parse FETCH_HEAD)" = "$rev"
git -C mirror -c core.autocrlf=false -c core.eol=lf archive --format=zip --output=../source.zip "$rev"
python -m zipfile -e source.zip source
uv venv --python 3.12 builder
uv venv --python 3.12 runtime
uv pip install --python builder/bin/python --only-binary :all: setuptools==80.9.0 wheel==0.45.1
(cd source && ../builder/bin/python -I -B -c "from setuptools.build_meta import build_wheel; print(build_wheel('../dist'))")
uv pip install --python runtime/bin/python --only-binary :all: dist/gbench-0.7.1-py3-none-any.whl
check_doctor() {
  uv pip check --python runtime/bin/python
  runtime/bin/python -I -B -c 'from gbench import doctor as d; print(len(d._core_dependencies()), d._check_core_dependencies())'
  runtime/bin/gbench --doctor
}
check_doctor
uv pip install --python runtime/bin/python --only-binary :all: --no-deps tree-sitter-python==0.21.0
check_doctor
~~~

On Windows use the Scripts directories and corresponding executables.

## Doctor module tests

We ran the unmodified [test file](https://github.com/google-deepmind/gbench/blob/c6740f09968238a8fd6b0b0f3042463a9e4f8e7e/tests/test_doctor.py) with pytest 8.4.2, without repository conftest files. The new conditional-extra regression passed in both layouts. The module tests used a separate pytest environment. Linux loaded the wheel without the optional control package. Windows exposed the completed control runtime to the test environment. Source-layout checks put the matching source directory first on the import path. With source imports all 16 tests passed on each host. With installed imports 15 passed and test_parse_project_metadata failed on each host. That existing test reads the project name from a source-tree pyproject.toml through the doctor module. The installed layout lacks that file. This is separate from the CLI result.

## 中文摘要

上游 #145 作者修复了平台条件后跟可选依赖标记的筛选，并新增回归测试。新提交在 Windows 和 Linux 分别构建完整 wheel，依赖声明保持一致。只安装核心依赖时，诊断选出的依赖从 11 项降至 10 项，两端命令退出码均从 1 变为 0。再单独加入 tree-sitter-python 后仍通过。Windows 首次下载超时，先复制旧环境的核心依赖进行对照，随后用两套空环境分别补齐缓存安装和完全离线安装。三次完整观测记录逐字节一致，表中每个条件只报告一次。源码布局各通过 16 项测试，安装布局各通过 15 项，另有一项旧测试依赖源码中的项目配置文件。此次只验证当前依赖表与实测环境。
