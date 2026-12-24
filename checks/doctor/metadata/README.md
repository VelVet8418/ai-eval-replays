# gbench doctor — dependency metadata and version boundaries

**Merged on December 24, 2026** · [We rebuilt Jass-pvt’s merged change](merged/) on Windows and Linux. All 20 diagnostic commands passed. The earlier snapshots below document the original installation failure.

An offline study of [google-deepmind/gbench #145](https://github.com/google-deepmind/gbench/pull/145) at [52a0e43](https://github.com/google-deepmind/gbench/blob/52a0e4310a22c6a943dd055ebacbc84b39531984/gbench/doctor.py). The PR was open when checked on 2026-12-24. [The maintainer](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8010793431) asked to land it before considering separate version-checking work. No changes to the PR are proposed here. Presence checking is the scope of this snapshot.

**Update at [c6740f0](revision/).** The PR author's new filter selected ten requirements from the same 65 declarations. Both installed CLIs passed with core dependencies alone. All observations below refer to the original 52a0e43 experiment.

The [full wheel and CLI experiment](WHOLE.md) independently checks the installed-path finding in two fresh environments. The [upstream comment](https://github.com/google-deepmind/gbench/pull/145#issuecomment-8027025317) covers the optional dependency only. The synthetic matrix below also covers version boundaries and a source fallback.

## Installed metadata selects one additional dependency

The [project declaration](https://github.com/google-deepmind/gbench/blob/52a0e4310a22c6a943dd055ebacbc84b39531984/pyproject.toml) lists ten core requirements. A local build with setuptools 80.9.0 produced 65 Requires-Dist entries. With no extras selected, packaging 26.4 evaluated ten as applicable. The source fallback returned ten entries. The installed path returned eleven.

The additional entry was `tree-sitter-python==0.21.0`. Its marker starts with parenthesized machine checks and ends with `and extra == "evals"`. The current installed-path filter checks for `extra ==` immediately after the semicolon. Without that extra, the full marker evaluates false on both hosts.

| Installed package records supplied | Installed gbench metadata | Source fallback |
| --- | --- | --- |
| Ten core records including Pydantic 2.14.4 | False, missing tree-sitter-python | True |
| Same ten plus tree-sitter-python 0.21.0 | True | True |

These are the actual return values of `_check_core_dependencies()`. The source and installed paths used the same controlled package inventory. This isolates the declaration format from any other machine state. A different build backend could emit different marker ordering.

## Version cases

Each platform ran ten cases through each path, plus the two optional-absent controls above. The optional-present rows above already occur in the matrix. Windows and Linux matched on all 22 records. The nine other core packages had fixed synthetic metadata. Keeping tree-sitter-python present during this matrix isolates version behavior.

| Pydantic case | Doctor output for Pydantic | Reference condition |
| --- | --- | --- |
| Missing | Missing | Active, unsatisfied |
| 1.10.9 | Present | Below 2 |
| 2.0.0 | Present | Inclusive lower bound |
| 2.14.4 | Present | Inside range |
| 3.0 | Present | Exclusive upper bound |
| Unparseable version | Present | Unknown |
| 2.5 excluded via !=2.5 | Present | Excluded |
| 2.6 under the same exclusion | Present | Satisfies |
| Missing with Python >= 3.11 marker | Missing | Active, unsatisfied |
| Missing with Python < 3.11 marker | Missing | Inapplicable |

The first six keep the actual Pydantic requirement `>=2,<3`. Only the last four substitute synthetic requirements. The reference uses packaging's Requirement, marker evaluation with an empty extra, and Version and SpecifierSet for PEP 440. The status field uses `detected` for a determinate comparison including a missing active package, `unknown` for an unparseable version and `not_applicable` for an inactive marker. The separate `satisfies` field is null for the latter two. The current checker reports presence for all three installed but unsatisfied examples on both paths. They illustrate future scope.

## Reproduce

From this directory, inspect the pinned [doctor source](doctor.base), [declarations](declarations.json), and [recorded results](results.json). Then use Python 3.12 to rerun the real checker against reconstructed metadata without installing anything.

~~~sh
python -I -B -S verify.py
~~~

The verifier checks source and declaration digests and replays both hosts' expected rows using the standard library. It executes the pinned module under a temporary name and calls its actual dependency functions. Physical METADATA and pyproject.toml fixtures are isolated from the host's package list. Only the ten reference outcomes are fixed examples in this replay. It does not implement a general PEP 440 parser.

To repeat the comparison with packaging, use a fresh CPython 3.12 environment and a POSIX shell. Run from this directory. Fetching the public source and dependencies needs network access. The collection itself reads local files.

~~~sh
set -eu
work=$(mktemp -d)
rev=52a0e4310a22c6a943dd055ebacbc84b39531984
git init -q "$work/repo"
git -C "$work/repo" fetch --depth=1 https://github.com/google-deepmind/gbench.git "$rev"
test "$(git -C "$work/repo" rev-parse FETCH_HEAD)" = "$rev"
git -C "$work/repo" checkout --detach "$rev"
python -m pip install setuptools==80.9.0
python -m pip install --no-build-isolation --no-deps --target "$work/install" "$work/repo"
python -m pip install --only-binary=:all: --no-deps --target "$work/deps" packaging==26.4 pydantic==2.14.4
python -I -B -S collect.py "$work/install" "$work/repo/pyproject.toml" "$work/deps"
~~~

The recorded experiment built a reduced local wheel from the pinned project's unmodified pyproject.toml, README, license, package initializer and doctor module. Its sole purposes were generating genuine distribution metadata and installing the checker. Both systems installed the same wheel and read the same 65 requirements. The original source declarations and an isolated copy of the installed gbench distribution metadata were used for the original cases. Pydantic 2.14.4 was read from a real package metadata directory. All other package states are simulated. No package under test is imported, no accelerator or suite checks run, and no conclusion about the whole CLI or dependency resolution is claimed. Only the doctor module itself is executed. See [Apache 2.0 license](GBENCH-LICENSE). OpenAI Codex assisted with the study.

## 中文摘要

这是 #145 合并前的独立预备实验。维护者希望先合入原作者的 PR，再分项考虑版本诊断。已在原讨论中补充一条[完整安装复现](WHOLE.md)，只涉及可选依赖的筛选。版本诊断保留为独立实验，未提交补丁。

在 Windows 和 Linux 上，10 个版本场景分别走安装元数据与源码回退两条路径，另加 2 个缺少可选包的对照。每个平台 22 个结果逐项一致。当前函数检查包是否存在。真实声明的下限之外、上限处，以及模拟的排除版本均会显示已安装。版本范围判断属于后续工作。

独立的标记对照显示，未启用 evals 时，packaging 判定有 10 条适用，源码路径也选 10 条。安装元数据路径选出 11 条，多出的 tree-sitter-python 使用机器架构与可选依赖组合条件。仅移除该包的模拟记录，安装路径返回 False，源码路径仍返回 True。上述 22 个场景仅测试依赖函数。另一次完整安装运行了 CLI，未执行上游测试套件。运行上方标准库命令可离线复核。
