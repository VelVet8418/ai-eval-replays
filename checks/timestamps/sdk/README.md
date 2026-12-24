# Claude Agent SDK Python #1691 · session timestamps across operating systems

[PR #1691](https://github.com/anthropics/claude-agent-sdk-python/pull/1691) handles ISO dates that parse but fail during local epoch conversion. The [earlier function-level experiment](../README.md) tested the conversion helper and JSONL tail reader. This follow-up imports the Python SDK from pinned source and exercises the lite reader and both summary paths. All transcripts are synthetic.

## What changed

The [shared parser](https://github.com/anthropics/claude-agent-sdk-python/blob/b07a3318573d2cc810dc2851cb4100fc50013eeb/src/claude_agent_sdk/_internal/sessions.py#L492-L502) also handles `OSError` and `OverflowError`. The [tail reader](https://github.com/anthropics/claude-agent-sdk-python/blob/b07a3318573d2cc810dc2851cb4100fc50013eeb/src/claude_agent_sdk/_internal/sessions.py#L1836-L1839) preserves a valid zero. On both Windows and Linux, the two tests injecting platform exceptions failed on the base and passed with the change. The test for epoch zero passed in every tree.

| Source | Two upstream files, Windows | Two upstream files, Linux | Three new cases in isolation, each host |
|---|---:|---:|---:|
| [Base a1ee244](https://github.com/anthropics/claude-agent-sdk-python/tree/a1ee24436e8d3e16ef8ae070d48df18142621372) | 185/185 | 185/185 | 1/3 |
| [PR b07a331](https://github.com/anthropics/claude-agent-sdk-python/tree/b07a3318573d2cc810dc2851cb4100fc50013eeb) | 188/188 | 188/188 | 3/3 |
| [Main snapshot 6194733](https://github.com/anthropics/claude-agent-sdk-python/tree/6194733ee06e0a032d1c34afaafe0363d23aeb1e) | 185/185 | 185/185 | 1/3 |
| Main snapshot with the three PR files | 188/188 | 188/188 | 3/3 |

Each tree ran its own `tests/test_session_summary.py` and `tests/test_sessions.py` with the upstream asyncio and trio fixture. A separate run used the [same three PR cases](https://github.com/anthropics/claude-agent-sdk-python/blob/b07a3318573d2cc810dc2851cb4100fc50013eeb/tests/test_session_summary.py#L59-L91) against each source tree. These runs overlap. The three changed files were byte-identical on base and main, so the combination replaces exactly those files. This comparison covers selected SDK modules and tests. It excludes full repository CI, the CLI, persistent user data and live model calls.

## Native behavior

Each tree had **31 inputs on each host**. Native runs used CPython 3.12.4 and the machine's own local time conversion. Only the fallback clock in the sessions module was fixed at 123 seconds. The three targeted pytest cases above use their own patches.

- Of 13 January 1 midnights without time zones, 8 raised `OSError` on the Windows base. Each took the fallback with the PR. The other 5 were unchanged. Linux retained all 13 prior results, including an existing fallback for year 1. Platform, time zone and interpreter affect these boundaries.
- The 13 UTC dates and two equivalent offset forms of epoch zero matched integer arithmetic on both hosts. For example, the Windows base raised on local `1970-01-01T00:00:00` and Linux returned −28,800,000 ms. Adding `Z` produced exactly 0 on both hosts in every tree.
- A malformed date, an impossible leap day and an empty string exercised existing fallback behavior. After a failed first date, the [lite reader](https://github.com/anthropics/claude-agent-sdk-python/blob/b07a3318573d2cc810dc2851cb4100fc50013eeb/src/claude_agent_sdk/_internal/sessions.py#L570) returns no creation time even if a later record has a valid timestamp. The [in-memory fold](https://github.com/anthropics/claude-agent-sdk-python/blob/b07a3318573d2cc810dc2851cb4100fc50013eeb/src/claude_agent_sdk/_internal/session_summary.py#L129-L154) uses the first parseable timestamp. This distinction already existed for malformed dates.

[Results](results.json) retain seven observations per input. Columns 1–3 give the lite creation time, tail mtime and folded creation time for a single record. Columns 4–7 give the lite creation time, batch fold, incremental fold and tail mtime after appending `2024-01-01T00:00:00Z`. For `bad-date` the row is `[null, 123000, null, null, 1704067200000, 1704067200000, 1704067200000]`. Numbers are milliseconds. An exception name denotes a raised error. The same selected examples are repeated across trees and hosts. Their counts cannot estimate production frequency.

## Verify the records offline

Run both examples from `checks/timestamps/sdk`. From the repository root, prefix both script names with `checks/timestamps/sdk/`. Both commands use only the standard library. The first checks the [manifest](sources.json), paired outcomes, expected test IDs and recorded data digests. The second rejects 14 deliberate edits and three invalid invocations.

```sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_offline.py
```

## Optional SDK rerun

Run the following commands from `checks/timestamps/sdk`. Use a fresh directory outside the repository for each command’s output. Replace the example paths below with your own. The parent directory must exist. The first command downloads three fixed GitHub archives, checks the commit IDs in their ZIP comments, matches 32 selected files per commit against SHA-256 pins and checks three Git blob IDs. It prepares a fourth tree by applying the changed files to main. No SDK code runs in this step.

```sh
python -I -B -S -X utf8 replay.py ../../../../sdk-inputs --fetch
```

For the second step use a clean CPython 3.12 virtual environment with the test dependencies. These example versions match the Linux run. Windows used pytest 9.1.1, trio 0.32.0 and mcp 2.3.0. Both used AnyIO 4.16.0. The dependency list leaves transitive versions open. Review the pinned upstream code before running it.

```sh
python -m pip install pytest==9.2.0 "anyio[trio]==4.16.0" trio==0.35.0 mcp==2.4.1 "sniffio>=1" "jsonschema>=4.20"
python -I -B -X utf8 replay.py ../../../../sdk-run --inputs ../../../../sdk-inputs --run
```

The wrapper copies verified inputs into a new directory, uses a fresh interpreter for each exercise, and saves local logs and an `observed.json` there on success. It leaves existing inputs unchanged. Use `--jobs 2` to run two trees concurrently. The runner allows local date boundaries to vary. The expected failures on base and main are checked explicitly. No other pytest failures or skips are expected. The wrapper reproduced the saved host records exactly on Windows and Linux with the respective dependencies above.

SDK sources are excluded. [Upstream license](https://github.com/anthropics/claude-agent-sdk-python/blob/a1ee24436e8d3e16ef8ae070d48df18142621372/LICENSE). OpenAI Codex assisted with the fixtures, checks and report. This experiment carries no approval or endorsement.
