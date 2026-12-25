# Two evaluation groups, one output file

[Try the filename comparison](https://velvet8418.github.io/ai-eval-replays/checks/dec25/) · [Offline HTML](index.html) · [Reproduce the checks](#reproduce-the-checks) · [中文摘要](#中文摘要)

On [gbench 9dd8118](https://github.com/google-deepmind/gbench/tree/9dd8118be0a91d43f6bff29437fd33d1ae1e8242), a merge can finish successfully, count both groups in its summary and leave a single result on disk. These two triples explain why.

| Suite | Model short name | Format | Generated filename |
| --- | --- | --- | --- |
| `gsm8k` | `base_m` | `hf` | `eval_gsm8k_base_m_hf.json` |
| `gsm8k_base` | `m` | `hf` | `eval_gsm8k_base_m_hf.json` |

Both fields can contain underscores. The boundary between the fields disappears when the filename is assembled. [PR #217](https://github.com/google-deepmind/gbench/pull/217) checks planned paths before any write or dry-run return. It reports both groups and their shared filename without changing the on-disk naming convention. [Patch](patches/merge-output-names.patch) · [submitted revision](https://github.com/google-deepmind/gbench/pull/217/commits/df2ef4a9e1fbabbd10094f53a240d5e7ef0d4bc6)

## What the sweep measured

The pinned [registry](evidence/gbench/registry.json) has 147 suite names and 15 pairs where one name starts with the other plus an underscore. For each pair I constructed model names and tested `hf` and `remote-endpoint`. Each row below covers 30 unsharded cases. The [before](evidence/gbench/matrix-before.json) and [after](evidence/gbench/matrix-after.json) runs agreed across Windows and Linux.

| Mode | Baseline | Proposed change |
| --- | --- | --- |
| Write | 2 groups counted, 1 file left | 30 refused before creating the directory |
| Dry run | 2 planned entries, 1 unique path | 30 refused before returning a plan |
| Link | 2 groups counted, 1 linked result | 30 refused before creating the directory |
| Different names | 2 files | 30 controls preserved both files byte for byte |

The 90 conflicts include previews. They are synthetic plans, so they do not estimate how often users lose files. A separate [CLI replay](evidence/gbench/before.json) includes one and two shards per group. The four new regression cases failed when only the tests were applied and passed with the change. The affected test file passed all 25 cases. [PR #29](https://github.com/google-deepmind/gbench/pull/29) touched the same files for a different reason. Both patch orders produced [identical file hashes](evidence/gbench/composition.json), with 27 selected tests passing.

## A separate Windows fixture change

Three test helpers interpolate a path into a Python string before compiling it. A Windows path containing `\U` can break the generated program. [PR #218](https://github.com/google-deepmind/gbench/pull/218) uses `as_posix()` at those three test-only sites. Four original failures became passes. All 15 selected Windows tests passed, covering one entire test file and two specific cases. The four affected Linux cases passed before and after. [Patch](patches/windows-fixture-paths.patch) · [submitted revision](https://github.com/google-deepmind/gbench/pull/218/commits/47a6dcac6776a68e34670c3fd2c73c8d36aa2403)

- Each branch passed the scoped Ruff, identifier, golden changelog and 29 policy checks. [#217 record](evidence/submission/merge.json) · [#218 record](evidence/submission/windows.json)
- The Linux selection across 11 files passed 245 tests at baseline, 249 with #217, and 251 with both changes. Windows kept every existing outcome with #217, including 14 failures and one skip among 245 tests. A separate Windows selection with both changes passed 94 and skipped one. The selections overlap.
- The package type check retained 2,411 existing diagnostics after accounting for shifted line numbers. [Comparison](evidence/gbench/type-comparison.json)
- Both PRs were open at capture on 25 December 2026. Five [workflows per PR](evidence/submission/actions-runs.json) required approval at that point. The recorded local runs do not establish a green upstream CI run. No full suite, GPU workload or live model was used for either patch.

## Independent checks

### 3FS placement after two new target commits

For [my existing #539](https://github.com/deepseek-ai/3FS/pull/539), I combined `484f321` with `20e7166` in a disposable checkout. The two intervening commits touched three files outside data placement. The 55-file placement tree matched the PR, and the submitted diff matched the diff from the new target to the trial merge. [Git comparison](evidence/fs-update/integration.json)

| Platform | New tests alone on original code | Target | Trial merge |
| --- | --- | --- | --- |
| [Linux](evidence/fs-update/linux.json) | 2 failed | 91 passed | 93 passed |
| [Windows](evidence/fs-update/windows.json) | 2 failed | 90 passed | 92 passed |

The Windows run excluded the R-dependent file. One [additional target run](evidence/fs-update/additional-run.json) passed 89 of 90. Its peer-traffic-gap case reported an aborted solver status. A subsequent full replay passed. I repeated that single case with its original 30-second solver limit, alternating target, trial merge, trial merge, target. [Windows](evidence/fs-update/focus-windows.json) passed the first three attempts and failed the last. [Linux](evidence/fs-update/focus-linux.json) passed all four. The elapsed times include setup and test overhead. This small follow-up cannot establish a change in solver reliability. The patch changes exception propagation when retries are exhausted.

### OpenAI Agents JS usage totals

[seratch's #3154](https://github.com/openai/openai-agents-js/pull/3154) merged as [c446137](https://github.com/openai/openai-agents-js/commit/c446137fe4a5a2a6996633c31e66da627eb197f2). My contribution here is an independent replay. Six paths use in-process clients. Responses and Chat each run in regular and streaming modes. Automatic compaction runs once with successful storage and once with an injected local replacement error, checking that the prior history survives. Five input variants omit the total, supply 0, 158 or 197, or omit usage entirely.

| Snapshot | Cases differing from the reference out of 30 | Responses total when omitted | Compaction aggregate when omitted |
| --- | ---: | ---: | ---: |
| [Published 0.25.0](replay/sdk-use/records.json) | 5 | 0 | 10 |
| [PR parent c555e6a](replay/sdk-use/base-records.json) | 4 | 0 | 10 |
| [PR head d8fdb89](replay/sdk-use/pr-records.json) | 0 | 158 | 168 |
| [Merge parent 9dfa15c](replay/sdk-use/main-records.json) | 4 | 0 | 10 |
| [Merged c446137](replay/sdk-use/merged-records.json) | 0 | 158 | 168 |
| [Following main commit d069ae2](replay/sdk-use/next-records.json) | 0 | 158 | 168 |

The reference follows the core `RequestUsage` fallback. It adds 105 input and 53 output tokens only when the total is missing. Compaction follows an earlier 7 + 3 token request. Explicit totals, including zero, were preserved. The extra discrepancy in 0.25.0 is streaming Chat. Every snapshot produced [byte-identical records](replay/sdk-use/linux.json) on Windows and Linux.

These intentionally incomplete provider objects exercise fallback behavior outside the ordinary required-field contract. The probe makes no live OpenAI requests and measures no billing. The source replay uses the two pinned packages, a TypeScript program emit and locked external dependencies. It does not cover hosted multi-agent usage, run a complete SDK build or perform a full type check. The `versions` field names the installed npm control packages. The `source` field identifies the source snapshot. [Revision relationships](replay/sdk-use/revisions.json)

### Can a model spot the same path?

I gave GLM-5.3-Flash 60 constructed examples in both directions, once with raw fields and once with filenames added. Each arm used 20 requests of six labels. Only a complete sequence of six valid letters counted as parsed. The deterministic filename rule supplied the reference. All 40 requests returned HTTP 200.

| Input | Correct | Wrong | Unparsed |
| --- | ---: | ---: | ---: |
| Fields | 63 | 33 | 24 |
| Fields and filenames | 81 | 27 | 12 |

Among the 84 jointly parsed pairs, both were correct on 47, only the rendered version on 21, only the raw version on 7, and both were wrong on 9. The remaining 36 pairs had a missing side. Reversed examples and six-label batches share inputs. These counts are descriptive. The program checks decide whether two paths collide. [Plan](evidence/label-study/plan.json) · [Results](evidence/label-study/result.json)

## Reproduce the checks

From this directory, Python 3.10+ can check archived results offline. Use assertions. Neither command executes third-party project code or needs a key.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

**Optional source reruns** use Git, isolated environments, network access for the initial downloads and upstream code. Use separate Python 3.12.4 environments for gbench and 3FS. The requirements files capture the Windows package versions. Installing packages may require compatible wheels. Cache inputs in a disposable copy.

```sh
python -m pip install -r replay/requirements-gbench.txt
python -I -B -S -X utf8 replay/prepare.py gbench --fetch
python -I -B -X utf8 replay/gbench/check.py --tests
```

This checks 1,327 pinned blobs, runs the CLI and registry probes, verifies both sets of submitted files and runs their selected tests. Broader recorded selections and mypy are separate. Supply `--from-dir <directory>` containing `gbench.zip` instead of `--fetch` to use a cached archive.

```sh
python -m pip install -r replay/requirements-placement.txt
python -I -B -S -X utf8 replay/placement.py --fetch --tests
python -I -B -S -X utf8 replay/placement.py --fetch --focus
```

For 3FS, use Git with `merge-tree --write-tree` and a Linux R environment for the R-specific test. Use `--repo <path>` instead of `--fetch` for a local repository with the pinned objects. Omit both test flags for a Git-only check. The strict suite comparison reports any variation in the time-limited case. The focused run reports observed outcomes.

```sh
cd replay/sdk-use
npm ci --ignore-scripts --no-audit --no-fund
python -I -B -S -X utf8 replay.py --fetch
```

Use Node 22.14.0. The SDK harness checks 266 blobs per source snapshot. Without `--fetch` it accepts five local archives in this directory. Add `--serial --limited-memory` to reduce memory pressure. No provider credentials are needed.

OpenAI Codex assisted with implementation, experiments and writing. The gbench patches include upstream context under Apache 2.0. [License](../../licenses/Apache-2.0.txt) · [Notice](gbench-NOTICE.txt) · [Source notes](../../NOTICE.md)

## 中文摘要

- [gbench #217](https://github.com/google-deepmind/gbench/pull/217) 检查合并前的输出路径，90 个冲突场景全部被拦住，30 个正常对照逐字节一致。[切换套件、格式和对照场景](https://velvet8418.github.io/ai-eval-replays/checks/dec25/)，点击“中文”即可查看。
- [gbench #218](https://github.com/google-deepmind/gbench/pull/218) 仅修复测试中的三处路径。Windows 原有 4 项语法错误消失，15 项专项测试通过。两份 PR 的本地实测和上游检查分开记录。
- 3FS #539 在新目标分支上试合并，布局子树与原投稿一致。另测发现 Windows 原版的一个限时求解用例结果波动，不能认为本补丁能消除这种波动。
- OpenAI Agents JS #3154 的修复归 seratch。独立复验覆盖 6 个版本，每版 30 组模拟输入，Windows 和 Linux 结果一致。合入提交在分项为 105、53 且总数省略时恢复 158，不涉及真实计费。
