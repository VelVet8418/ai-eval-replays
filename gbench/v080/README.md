# What if a merge loses one answer?

[Open the experiment](https://velvet8418.github.io/ai-eval-replays/gbench/v080/?lang=en) · [Download the standalone HTML](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/gbench/v080/index.html) · [中文摘要](#中文摘要) · [Reproduction](#reproduction)

Two right answers out of four give **50%**. Assign the two hits to shard A and the two misses to B. If one miss disappears from storage, B still reports 0%. When the original merge uses the remaining records as weights, it computes 2/3. Losing a hit instead gives 1/3. Each shard still passes its own accuracy check.

| Input to the merge | [v0.8.0](https://github.com/google-deepmind/gbench/releases/tag/v0.8.0) | [#245](https://github.com/google-deepmind/gbench/pull/245) |
|---|---|---|
| All four saved | 50%, exit 0 | 50%, exit 0 |
| Q4 missing, one miss lost | 66.67%, exit 0 | Exit 2, no output |
| Q3 missing, one hit lost | 33.33%, exit 0 | Exit 2, no output |

This used the JSONL runner, scorer and command-line entry point with fixed replies. Both input orders matched. The dry run returned the same exit codes as a write and never wrote output. [Probe](trace_probe.py) · [Original](evidence/before-trace.json) · [Proposed](evidence/after-trace.json)

The study uses [2a3519e](https://github.com/google-deepmind/gbench/tree/2a3519e50b87bd4672a82cb91a6061949520ea55), the release published on 26 December 2026 UTC. Its history includes [#142, #165 and #173](../merged/) and [#217 and #218](../accepted/). The same [278 selected tests](evidence/release.json) passed on both hosts at the tag. The three proposals below were submitted separately on 27 December. The observations refer to the recorded revisions. Count each synthetic input once across Windows and Linux.

## Which records can go missing?

[PR #245](https://github.com/google-deepmind/gbench/pull/245) · [Patch](missing-traces.patch) · [Submitted revision](https://github.com/VelVet8418/gbench/commit/bf2f54e275a25faba26e7f95cecfd345710c1a3a)

For a suite using the generic path through `merge_suite`, the proposal rejects an integer `total_questions` greater than the number of saved traces. An unscored trace still counts as saved. The original accuracy checks run first. The new check cannot infer an absent count, a count stored as text or a count reduced along with the trace list. A suite defining its own `merge_shards` can count other units. A synthetic hook confirms it still controls the result.

The first grid exhausts scored, binary answers in five layouts with equal shard sizes. All 656 complete merges agreed. Of 4,928 single deletions, the original already refused 3,328. It accepted 1,600, raising the overall accuracy in 768, lowering it in 768 and leaving it unchanged in 64. The new guard rejected all 1,600.

### Unequal shards and unscored replies

This separate grid calls `merge_suite` with synthetic trace dictionaries. Every attempt is right, wrong or saved but excluded from scoring. Shards take questions in turn, keeping both attempts of the same question together. I reversed the shard order for each complete control. The check below reconstructs each metric from the answer sequence.

| Questions / shards / attempts per question | Complete | Delete one | Already refused | Newly refused | Accuracy changed on original |
|---|---:|---:|---:|---:|---:|
| 5 / 2 / 1 | 243 | 1,215 | 540 | 675 | 166 |
| 7 / 3 / 1 | 2,187 | 15,309 | 6,804 | 8,505 | 2,858 |
| 3 / 2 / 2 | 729 | 4,374 | 2,088 | 2,286 | 540 |
| Total | 3,159 | 20,898 | 9,432 | 11,466 | 3,564 |

Complete merges preserved the recorded metrics. Of 11,466 new refusals, 6,966 concern a missing unscored attempt. In the two-attempt selection, 96 deletions changed pass@2 (at least one success) and 408 changed pass^2 (both attempts successful among questions with two scored answers). These effects overlap. In **108** cases accuracy was unchanged while pass^2 became unavailable.

For example, use `00 | 0X | 0X` where `X` is saved but excluded. Only the first question has two scored attempts. Lose its first miss and accuracy stays at 0%. Now no question has two scored attempts, and the original merge changes pass^2 from 0% to null. This is one constructed failure mode. None of the grid proportions estimates the frequency of damaged runs.

[Follow-up probe](edge_probe.py) · [Independent calculation](edges.py) · [Original JSON.gz](evidence/before-edge.json.gz) · [Proposed JSON.gz](evidence/after-edge.json.gz) · [Host digests](evidence/edge-hosts.json)

The follow-up rows contain `[shards, attempts, word, complete, deletions]`. A metric list begins with total saved, scored, hits and accuracy. For two attempts it also includes pass@2, pass^2, the pass^2 denominator, unstable questions, and questions with some but fewer than two scored attempts. An `accuracy` or `count` string records which check refused that deletion.

## Which files produced a result?

[PR #246](https://github.com/google-deepmind/gbench/pull/246) · [Patch](source-index.patch) · [Submitted revision](https://github.com/VelVet8418/gbench/commit/abec81313305c874b69a065ce4d0767e1a23e7e8)

Two models can each produce a valid result file for `gsm8k`. The original `metadata.json` records only the last group under that suite name. The proposed index retains a `configurations` list when a suite repeats, with each model, format, file list and applicable shard count. A single configuration keeps the original format. Consumers reading repeated suites need to understand that list.

On each host the [102 scenarios](sources_probe.py) included writes, links, preview, the CLI, duplicate groups, filename collisions and reversed inputs. **42** wrote an index. **30** originally lost sources. The proposed index recovered all 30. Every recorded result field, output path and refusal matched the baseline. [Before](evidence/before-sources.json) · [After](evidence/after-sources.json) · [Host digests](evidence/hosts.json)

## What failed on Windows?

[PR #247](https://github.com/google-deepmind/gbench/pull/247) · [Test-only patch](mount-paths.patch) · [Submitted revision](https://github.com/VelVet8418/gbench/commit/379dee618ccecd1f73a920b96d941ed738ee5372)

Two test doubles split a Docker volume at a colon or looked only for paths beginning with a slash. The change removes the known destination suffix of the matching `-v` value. Tests cover a Windows drive with spaces and a POSIX directory containing a colon. It changes one test file. No real container, GPU or model ran in these gbench checks, and the patch makes no change to platform support.

| Selection | Windows | Linux |
|---|---|---|
| Nine regression files, release → #245 → #245 + #246 | 324 → 327 → 329 passed | 324 → 327 → 329 passed |
| Separate fixed-program file, #245 | 6 passed, 1 failed | 7 passed |
| Merge, compare and pool files, #246 | 103 passed, 11 failed, 1 skipped | 115 passed |
| Native suite file, release | 107 passed, 3 failed | 110 passed |
| Native suite file, #247 alone and all three together | 112 passed each | 112 passed each |
| Markdown and dependency checks, each proposal | 29 passed each | 29 passed each |
| Additional 17 files, release and #245 + #246 | 442 passed, 25 failed each | 454 passed, 13 failed each |
| Same 17 files, all three together | 447 passed, 22 failed | 456 passed, 13 failed |

The rows overlap. The last selection includes the native suite. Adding #247 repaired exactly three Windows failures and added two passing tests. The remaining 13 common failures comprised eight CRUXEval grading cases, two SciCode sandbox checks and three SkillsBench bridge binds blocked by the loopback-only harness. Windows also had nine paths using `os.getuid`. The earlier SciCode run lacked h5py and SymPy. Adding the locked wheels exposed the isolation prerequisite. I kept the sandbox requirement for this selection.

The fixed-program LiveCodeBench failure also appeared on unmodified Windows. The pool failures and skip matched the unmodified Windows pool file. The separate Windows client selection still had its baseline Web test failure when creating a symlink. Two expected failures are recorded separately from skips. One Git-checkout test ran only in the #246 worktree. On Linux the pair passed 408 distinct tests across the nine-file, fixed-program, pool and policy selections. The table describes selected local reruns, with no claim of full upstream CI coverage.

## Reproduction

From this directory, Python 3.12.4 can verify the saved cases offline with the standard library.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
python -I -B -S -X utf8 test_followup.py
python -I -B -S -X utf8 regressions.py --failures
python -I -B -S -X utf8 build.py --check
~~~

[Regression records](evidence/regressions.json) use a shared sorted list of 1,135 test IDs across overlapping selections. Each character in `outcomes` is P for pass, F for failure, S for skip, X for expected failure or a dot for unselected. [The verifier](regressions.py) reconstructs each run and pairs shared IDs. Windows used pytest 9.2.0 and pytest-asyncio 1.5.0. Linux used 8.4.2 and 1.4.0. The original and follow-up controls change 76 and 219 records respectively. Local hashes check consistency, without independently authenticating a remote host.

For an optional source replay, obtain the [source ZIP](https://github.com/google-deepmind/gbench/archive/2a3519e50b87bd4672a82cb91a6061949520ea55.zip). Git and a disposable Python environment with the necessary upstream dependencies are required to run the probes. Without `--run`, the helper checks the 1,339 source blobs and that the three diffs apply. With `--run` it executes the trace, unequal-shard and source-index probes before and after each change. Supply the [pinned MultiPL-E chat script](https://github.com/nuprl/MultiPL-E/blob/3025a531af7450e7df8b96fe0440e9804480bbad/dataset_builder/chat_completions.py) to include the native test file. This optional input is checked against SHA-256 `604b7afc237ae416e02c97166759b3a56667ad76bd214f6799fcd1d3cfbef29f`. More than one trusted package location may be supplied with `--site DIR`.

~~~sh
python -I -B -S -X utf8 rerun.py /path/to/gbench.zip
python -I -B -X utf8 rerun.py /path/to/gbench.zip --run
python -I -B -X utf8 rerun.py /path/to/gbench.zip --run --native-seed /path/to/chat_completions.py
~~~

The broader pytest selections are recorded separately. They also used the English `punkt_tab` files from [nltk_data](https://github.com/nltk/nltk_data/tree/550b6625bcef1f2abff2ff770a5a0d272c9c6b2a). The helper does not install dependencies or reproduce all of these selections. Read the upstream instructions before running third-party code.

## 中文摘要

[打开中文交互页](https://velvet8418.github.io/ai-eval-replays/gbench/v080/?lang=zh)　[下载可离线打开的单文件](https://github.com/VelVet8418/ai-eval-replays/raw/refs/heads/main/gbench/v080/index.html)

四题答对两题，全量得分 50%。删掉一条错题记录后，原版合并给出 66.67%，删掉一条对题则为 33.33%。两种情况下分片各自的准确率都没变。#245 在通用合并路径核对已保存条数。旧文件没有整数计数、计数也被调低或套件另有合并逻辑时，这项检查无法兜底。

第一组穷举里，原版接受了 1,600 个缺失输入，其中 1,536 次得分改变。另测不等长分片与未评分记录，20,898 次删除中原版放过 11,466 次，3,564 次改变准确率。还有 108 次准确率不变，但没有一道题保留两次有效作答，双次全对率失去分母。补丁拦下这两组中所有缺失输入，完整输入保留原有结果。实验使用固定回答与合成数据，不能据此推断真实发生率。

#246 在 42 次写入索引的场景中补全了 30 次来源遗漏。多配置读取方需要兼容新增列表。#247 只改测试替身，修复 Windows 盘符解析，双端各通过 112 项。三份叠加后，另测 17 个文件，Windows 通过 447 项、失败 22 项，Linux 通过 456 项、失败 13 项。剩余失败均已在各自基线出现。没有启动真实容器、模型或 GPU。

Independent experiments, 27 December 2026. OpenAI Codex assisted with code, tests and writing. [Upstream notice](gbench-NOTICE.txt) · [Apache 2.0](../../licenses/Apache-2.0.txt) · [Sources and changes](../../NOTICE.md)
