# Full wheel reproduction of an optional dependency in the core check

At [gbench PR #145 head 52a0e43](https://github.com/google-deepmind/gbench/blob/52a0e4310a22c6a943dd055ebacbc84b39531984/gbench/doctor.py#L52-L92), installing the full wheel without extras produced a clean `uv pip check` but `gbench --doctor` exited with status 1. The [upstream report](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317) covers this installation behavior. Both systems gave the same single failure.

[Follow-up at c6740f0](revision/). The PR author changed the marker filter and added a regression test. The revised CLI passed in the core-only configuration on both hosts. The installation steps below reproduce the historical failure.

~~~text
[FAIL] tree-sitter-python is not installed.
~~~

Installing just `tree-sitter-python==0.21.0` changed the exit to 0. That single package addition was an experimental control. The project declares this dependency under the optional evals extra.

| Host | Installed distributions | Core checker | uv pip check | gbench --doctor | Wheel bytes |
| --- | ---: | --- | --- | --- | ---: |
| Windows | 43 → 44 | False → True | 0 → 0 | 1 → 0 | 6,004,058 |
| Linux | 42 → 43 | False → True | 0 → 0 | 1 → 0 | 6,004,023 |

Both machines used CPython 3.12.4, uv 0.9.21, setuptools 80.9.0 and wheel 0.45.1. Each independently built `gbench-0.7.1-py3-none-any.whl` from a complete LF-normalized Git archive. Both wheels contained 385 files. Their bytes differed, but their lists of 65 Requires-Dist entries matched [the saved declarations](declarations.json) exactly. The ten ordinary core requirements were installed. The extra Windows package was colorama.

## Why the extra is selected

The [original review](https://github.com/google-deepmind/gbench/pull/145#pullrequestreview-6484938544) asks for installed package metadata with extras filtered out. At this revision, the filter checks for `extra ==` immediately after the semicolon. One wheel entry instead starts with a parenthesized platform expression.

~~~text
tree-sitter-python==0.21.0; (platform_machine != "ARM64" and platform_machine != "aarch64" and platform_machine != "arm64") and extra == "evals"
~~~

With no extras, the final conjunct is false regardless of the platform. The filter retains this entry, yielding eleven selections. The separate [metadata study](README.md) evaluated all markers using packaging 26.4 and selected ten. This is independent of possible future work on dependency version bounds.

## Offline verification

From this directory, run the standard-library check below. It checks saved inventory differences, dependency selection, function output, CLI failure messages and exit codes against [whole.json](whole.json). The archive contains sanitized records, not wheel binaries. Wheel hashes identify these builds and need not match a later rebuild.

~~~sh
python -I -B -S verify_whole.py
~~~

## Repeat with a fresh install

Use Git, uv and Python 3.12 in a POSIX shell. Review the pinned source first. Network access is needed for source and wheel downloads. Build and runtime environments are separate. Run from outside the source tree.

~~~sh
set -eu
work=$(mktemp -d)
cd "$work"
rev=52a0e4310a22c6a943dd055ebacbc84b39531984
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
  result=0
  runtime/bin/gbench --doctor || result=$?
  echo "doctor exit $result"
  test "$result" = "$1"
}
check_doctor 1
uv pip install --python runtime/bin/python --only-binary :all: --no-deps tree-sitter-python==0.21.0
check_doctor 0
~~~

This fetch names the historical commit because the PR has moved. Verify that the fetched object matches the pinned ID. If the server disallows fetching that object, use a trusted checkout containing it. On Windows use the virtual environments' Scripts directories and executable names. Transitive package versions are recorded in the JSON and can change on a fresh resolution. The console command ran outside the checkout with an isolated home directory and no torch installation. No source changes, test doubles, extras, accelerator workloads or full upstream tests were used in this experiment. It applies to this PR snapshot and packaging configuration. OpenAI Codex assisted with the experiment and report.

## 中文摘要

使用 #145 的完整源码归档，在 Windows 与 Linux 分别独立构建 wheel。两个运行环境都只安装核心依赖，`uv pip check` 都返回 0，但实际运行 `gbench --doctor` 均返回 1。唯一失败项是仅在 evals 可选组中声明的 tree-sitter-python。只加装该包的 0.21.0 版本，两个环境都改为返回 0。该操作只用于验证差异来源。

两端的 65 条依赖声明相同，当前过滤逻辑保留 11 项。涉及平台和可选组的组合条件没有被过滤，未启用额外功能时实际适用 10 项。此结果仅对应测试快照和构建工具组合，与版本范围校验的后续需求分开。没有执行完整上游测试或任何推理任务。
