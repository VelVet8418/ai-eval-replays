# Can every result in a summary be found on disk?

[Try the filename example](https://velvet8418.github.io/ai-eval-replays/checks/dec25/) · [Inspect the records](evidence.json) · [Reproduce](#reproduce) · [中文摘要](#中文摘要)

Two distinct gbench groups can produce the same filename. Before [#217](https://github.com/google-deepmind/gbench/pull/217), merging them could report success, count both groups and leave just one file. The accepted change checks all planned output names before writing or previewing a merge.

| Suite | Model | Format | Planned file |
|---|---|---|---|
| `gsm8k` | `base_m` | `hf` | `eval_gsm8k_base_m_hf.json` |
| `gsm8k_base` | `m` | `hf` | `eval_gsm8k_base_m_hf.json` |

I replayed the same inputs against the **actual parent**, the accepted commit and a later snapshot of main. Both Windows and Linux gave the following results. The counts below refer to distinct synthetic cases, counted once across systems.

| Test | [Parent 4128344](https://github.com/google-deepmind/gbench/commit/4128344da4e89011a1d48679d0431d66ba00fc57) | [Merge 443dbc4](https://github.com/google-deepmind/gbench/commit/443dbc4b4aac1a8f2c355e1059370344509e362b) and [later main 84c603a](https://github.com/google-deepmind/gbench/commit/84c603acc3b41804df137a25e7420266986366f8) |
|---|---|---|
| Write · 30 collisions | Two groups reported, one file left | All 30 refused before creating the output directory |
| Link · 30 collisions | Two groups reported, one linked result | All 30 refused before creating the output directory |
| Dry run · 30 collisions | Two entries share one path | All 30 refused before returning a plan |
| Write · 30 distinct names | Both files preserved | Both files preserved byte for byte in all 30 controls |
| Separate CLI check · 16 cases | Four collision cases exit 0 | The same four exit 2. All 12 controls still exit 0 |

The matrix crosses 15 suite-name pairs with two formats and four modes. The CLI cases include one and two shards per group. [Original matrix](../../checks/dec25/evidence/gbench/matrix-before.json) · [Accepted behavior](../../checks/dec25/evidence/gbench/matrix-after.json) · [CLI before](../../checks/dec25/evidence/gbench/before.json) · [CLI after](../../checks/dec25/evidence/gbench/after.json)

## What changed on Windows?

Three test helpers embedded Windows paths in generated Python source. A backslash followed by `U` was parsed as a Unicode escape. [#218](https://github.com/google-deepmind/gbench/pull/218) formats those paths with forward slashes. Only test files changed. At [9dd8118](https://github.com/google-deepmind/gbench/commit/9dd8118be0a91d43f6bff29437fd33d1ae1e8242), four of 15 tests failed on Windows with a truncated escape. The same 15 passed on Linux. At [944ecbc](https://github.com/google-deepmind/gbench/commit/944ecbc8ea6c98e857b8c8164efa355748606d2f), all 15 passed on both.

| Pinned revision | Path tests | Merge test file | Four earlier test files |
|---|---|---|---|
| #218 parent | Windows 11/15, Linux 15/15 | — | — |
| #218 merge | 15/15 each | — | — |
| #217 parent | — | 21/21 each | — |
| #217 merge | 15/15 each | 25/25 each | — |
| 84c603a | 15/15 each | 25/25 each | 236/236 each |

At 84c603a the three selections have **276 distinct test IDs on each system** with no skips. A dash means the group was outside that run. Rows overlap. The 120 matrix cases, 16 CLI cases and upstream CI results are tracked separately. This study covers selected CPU tests, local stubs and synthetic inputs. It measures neither live model performance nor how often a collision occurs in practice.

## Acceptance records

| PR by VelVet8418 | Review | Accepted files | Unit Tests on the PR head |
|---|---|---|---|
| [#217](https://github.com/google-deepmind/gbench/pull/217) | [Approval](https://github.com/google-deepmind/gbench/pull/217#pullrequestreview-6511119760) | 2 of 2 match | [7 successful jobs](https://github.com/google-deepmind/gbench/actions/runs/51746245564) |
| [#218](https://github.com/google-deepmind/gbench/pull/218) | [Approval](https://github.com/google-deepmind/gbench/pull/218#pullrequestreview-6511113681) | 3 of 3 match | [7 successful jobs](https://github.com/google-deepmind/gbench/actions/runs/51746357634) |

Each head had six successful workflows, including Unit Tests. The [receipts](evidence.json) record the head, parent and accepted Git blob IDs. All five files matched their submitted versions at the respective merges. By 84c603a, two had changed again. The first three contributions have [separate records](../merged/).

## Reproduce

From this repository's root, check the saved evidence offline using Python 3.11+ and the standard library.

~~~sh
python -I -B -S -X utf8 gbench/accepted/verify.py
python -I -B -S -X utf8 gbench/accepted/test_offline.py
~~~

Both systems' observations are stored by test ID. Repeated synthetic tables use a SHA-256 digest of JSON encoded with sorted keys, ASCII escaping and compact separators. Every table matched the linked rows from the [pre-merge study](../../checks/dec25/). The offline check reconstructs the expected filenames and outcomes and checks the archived observations. The second command changes 45 records one at a time or in pairs to test the checker.

**Optional native replay.** Download one or more unmodified upstream ZIPs. These links are pinned to the five commits.

[#218 parent](https://github.com/google-deepmind/gbench/archive/9dd8118be0a91d43f6bff29437fd33d1ae1e8242.zip) · [#218 merge](https://github.com/google-deepmind/gbench/archive/944ecbc8ea6c98e857b8c8164efa355748606d2f.zip) · [#217 parent](https://github.com/google-deepmind/gbench/archive/4128344da4e89011a1d48679d0431d66ba00fc57.zip) · [#217 merge](https://github.com/google-deepmind/gbench/archive/443dbc4b4aac1a8f2c355e1059370344509e362b.zip) · [84c603a](https://github.com/google-deepmind/gbench/archive/84c603acc3b41804df137a25e7420266986366f8.zip)

Save the last ZIP as `main.zip` for this example. The first command only checks the archive's Git blob IDs. The second runs the relevant groups in a temporary copy. It executes upstream code. Use a disposable environment with gbench test dependencies, including pytest, pytest-asyncio and the web dependencies. The [earlier requirements](../../checks/dec25/replay/requirements-gbench.txt) list the base environment. The Windows run also used FastAPI 0.136.3, HTTPX 0.28.1, python-multipart 0.0.32 and Uvicorn 0.51.0. Use `--site` for an additional trusted package directory if needed.

~~~sh
python -I -B -S -X utf8 gbench/accepted/rerun.py main.zip
python -I -B -X utf8 gbench/accepted/rerun.py --run main.zip
~~~

The original environments used Python 3.12.4, with pytest 9.2.0 and pytest-asyncio 1.5.0 on Windows, 8.4.2 and 1.4.0 on Linux. The Windows parent failure depends on a path containing `\U`. A different temporary directory can change that result. The first Linux launch omitted required package paths and stopped before collecting tests. The completed run used the corrected launcher with the same upstream files.

## 中文摘要

[gbench #217](https://github.com/google-deepmind/gbench/pull/217) 已合入。两个评测组的套件名和模型名都可以带下划线，拼接后可能得到同一个文件名。旧版在 30 次写入和 30 次链接中都报告两组结果，磁盘上却只留下一份。另有 30 次预演给出重名计划。合入后，90 个冲突计划都在输出前被拦截，30 个不同名对照均完整保留了两个文件。命令行另测 16 例，涵盖每组一个或两个分片。

[#218](https://github.com/google-deepmind/gbench/pull/218) 只改了三处测试路径。合入前，Windows 在 15 项中有 4 项因路径转义失败，Linux 全部通过。合入后，两端各通过 15 项。后续主线 84c603a 上，三组选测去重后每端各通过 276 项，零跳过。两份投稿涉及的 5 个文件在各自合入时均与投稿版一致，后续有 2 个文件被其他改动更新。

[前三份 gbench 合入记录](../merged/#中文摘要) · [查看原始对照与交互演示](../../checks/dec25/#中文摘要) · [数据与复跑范围](evidence.json)

Independent study, 26 December 2026. OpenAI Codex assisted with code, experiments and writing. [Sources and changes](../../NOTICE.md).
