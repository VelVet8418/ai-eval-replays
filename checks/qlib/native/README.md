# Qlib large-step reports — match each peak to its own date

[Microsoft Qlib PR #2454](https://github.com/microsoft/qlib/pull/2454) · [Submitted commit](https://github.com/microsoft/qlib/commit/0700f8b8786e4e096369cbfd50314f001851e5ea) · [Independent verifier](verify.py)

[Main at 8a16503](https://github.com/microsoft/qlib/blob/8a165037314818e6d6b93dc165841e5582063a74/scripts/check_data_health.py#L135-L166) pairs the first threshold crossing with the largest absolute change. For prices 10, 16, 2 on Jan 1–3, the first breach occurs on Jan 2 (+60%). The peak is on Jan 3 (−87.5%). The original report says Jan 2 and 87.5%.

[The proposed edit](fix.patch) selects the row at the first absolute maximum by position after the existing strict threshold check. It preserves the existing date extraction, magnitude, input order and output format. [Four regression tests](tests.patch) cover rising prices, volume, a larger decline and a tie.

## Offline verification

From the **ai-eval-replays repository root**, use Python 3.12 with no package installation.

~~~sh
python -I -B -S checks/qlib/native/verify.py
~~~

The verifier reconstructs the grid with exact fractions and checks a separate floating-point model for the first crossing, first peak and threshold decisions. Of the 17,737 flags, 661 have a tied peak. The verifier also round-trips 18 CSV examples in memory, checks eight summary records, and applies both single-hunk patches to bytes in memory. It checks SHA-256 digests for the four scripts, the generated test and supporting evidence. See [main.base](main.base) and [pr2388.base](pr2388.base) for the two unmodified MIT-licensed script inputs from [8a16503](https://github.com/microsoft/qlib/blob/8a165037314818e6d6b93dc165841e5582063a74/scripts/check_data_health.py) and [566c039](https://github.com/microsoft/qlib/blob/566c0394bb4f1bd879ef1074691bb5679f63fae7/scripts/check_data_health.py).

Verification checks consistency of the saved summaries. To execute Qlib and pytest, use the [replay instructions](#reproduce) below. This directory is independent of the smaller method-only study in the parent directory. OpenAI Codex assisted with the candidate change, tests and analysis.

## 中文复验说明

在 ai-eval-replays 仓库根目录运行上方命令即可离线校验，无需安装第三方包。校验器使用精确分数重算 4,678 条合成序列在五个字段上的 23,390 个判断。17,737 个告警中有 661 个并列峰值，按输入顺序取第一个。主线与 #2388 分支原有的日期错配均为 5,647 个，应用相同补丁后均为 0。#2388 的 18 个 CSV 样例另计，含日期列和用行号代替日期的样例各 9 个，错误标签合计从 10 个降至 0。

校验器还会在内存中重建两份脚本和新增测试，核对补丁输出字节及 Windows、Linux 的八份运行汇总。本地故意修改输入、补丁、统计、平台和其他记录的 10 个副本均被拒绝。重新运行真实脚本需要依照下方说明安装依赖。每个平台使用相同样本，结果不能累加或用于估算真实行情出错率。CSV 加载逻辑及其原有的 10 项测试来自 #2388 作者，本次改动只涉及峰值行选择及四项新回归测试。

## Measured results

Both platforms returned the same counts. Each row below describes one platform. [Machine-readable output](results.json) covers Windows and Linux with CPython 3.12.4, NumPy 2.2.6 and pandas 2.3.3.

| Complete script | Pytest passed | Incorrect MultiIndex dates | Incorrect CSV date labels | Incorrect CSV row labels |
| --- | ---: | ---: | ---: | ---: |
| Main | 1/4 | 5,647 | — | — |
| Main + candidate | 4/4 | 0 | — | — |
| [PR #2388 at 566c039](https://github.com/microsoft/qlib/pull/2388) | 11/14 | 5,647 | 5 | 5 |
| PR #2388 + candidate | 14/14 | 0 | 0 | 0 |

All four variants matched the scalar reference for 23,390 decisions and all 17,737 reported magnitudes. The 5,647 errors include 1,406 in each of four price columns and 23 in volume. A four-process Linux batch took 15.299 seconds elapsed and 56.217 child CPU seconds including startup and tests. The timing describes resource use only.

The MultiIndex grid repeats 4,678 sequences across five fields. It includes every sequence of lengths 2–4 over missing, −2, 0, 1, 2, 3, 4 and 10, plus six targeted cases. A scalar loop skips adjacent pairs with missing values and 0/0, treats a nonzero move from zero as infinite, and retains the first absolute maximum. Default thresholds are 0.5 for prices and 3 for volume. Synthetic edge cases do not estimate market-data error rates.

CSV handling and ten additional tests belong to the author of #2388. Those ten passed before and after this change. Only the two #2388 variants exercised the CSV loader, since main independently fails when expanding a missing provider path. Each read nine temporary CSV files with a date column and nine without. Both groups produced seven flags apiece, all with the expected magnitudes. These files are separate from the MultiIndex grid.

## Merge checks

[Recorded merge bases and heads](merges.json) cover eight candidate heads from a scan of 241 open PRs on 2026-12-24. The scan selected PRs listing this script or changing more than 80 files. Three heads actually changed the script relative to their common ancestor with pinned main.

Each pair in the JSON gives the conflict count from `git merge-file -p LEFT ANCESTOR RIGHT` in both directions, first with the main-side variant on the left. The untouched script (`main`) merged cleanly. A draft replacing the date expression with `idxmax` (`old`) conflicted with #2024, #2346 and #2388. A draft editing the threshold block (`intermediate`) conflicted with #2024. The proposed positional selection (`new`) merged cleanly in both directions for all eight heads with byte-identical results. This checks a single file. Only main and #2388 were exercised at runtime.

## Test collection from the repository and tests directory

The [source workflow](https://github.com/microsoft/qlib/blob/8a165037314818e6d6b93dc165841e5582063a74/.github/workflows/test_qlib_from_source.yml) starts pytest in `tests/`. A draft top-level import of `scripts.check_data_health` failed collection on both systems when the repository root was absent from the search path. The revised test temporarily prepends the local scripts directory via pytest's monkeypatch fixture before importing the checker. It needs no package layout changes.

In staged trees with the repository's pyproject.toml and tests/conftest.py, direct pytest runs from `tests/` returned 1/4 on main and 4/4 with the patch. The patch also passed 4/4 from the root. Linux repeated these checks with NumPy 1.26.4 to cover the source workflow's NumPy <2 constraint. Black 25.12.0 with line length 120 accepted both changed files. The source workflow installs editable Qlib with additional dependencies. These focused runs used the wheel runtime, so the draft import failure is specific to the tested layouts.

## Reproduce

Start in `checks/qlib/native/` with a fresh Python 3.12 environment, Git and a POSIX shell. Use disposable checkouts. Review the pinned third-party code before running it.

```sh
set -eu
HERE="$(pwd)"
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip install --only-binary=:all: --no-deps pyqlib==0.9.7
git clone https://github.com/microsoft/qlib.git qlib-main
git -C qlib-main checkout --detach 8a165037314818e6d6b93dc165841e5582063a74
git -C qlib-main fetch origin refs/pull/2388/head
git -C qlib-main worktree add --detach ../qlib-pr 566c0394bb4f1bd879ef1074691bb5679f63fae7
for tree in qlib-main qlib-pr
do
  (
    cd "$tree"
    git apply --check "$HERE/tests.patch" "$HERE/fix.patch"
    git apply "$HERE/tests.patch"
    python -I -B "$HERE/replay.py"
    git apply "$HERE/fix.patch"
    python -I -B "$HERE/replay.py"
    (cd tests && python -m pytest test_check_data_health.py -m "not slow" --durations=0)
  )
done
```

The two unpatched runs expect three regression failures. Each run checks the normalized script digest and prints a JSON line. The recorded runs staged the complete script, main's `tests/conftest.py`, the four new tests and, where applicable, #2388's original test file. The runner imports the official pyqlib 0.9.7 wheel before loading the script. The new MultiIndex tests isolate provider initialization and loading. The extra CSV checks use the actual constructor and reader. The original #2388 tests use their own fixture. No market data, CLI, source extension build or full Qlib pipeline was exercised. Direct dependencies are pinned. Transitive versions may differ. See [Qlib's MIT license](QLIB-LICENSE).
