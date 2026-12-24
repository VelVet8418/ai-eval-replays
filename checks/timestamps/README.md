# Claude Agent SDK for Python · native timestamp range and millisecond ties

[Anthropic PR #1691](https://github.com/anthropics/claude-agent-sdk-python/pull/1691) catches failures converting local timestamps outside the platform's supported range. This independent CPU replay tests the conversion helper and JSONL tail reader with synthetic timestamp strings. The local-time conversion is real. Only the fallback clock is frozen at 123 seconds.

The [SDK follow-up](sdk/) imports pinned versions of the package. It covers four source trees, the two upstream session test files and a second record after a failed timestamp. The three new cases went from 1/3 to 3/3 on each system. A malformed first date already produced different creation times in the lite reader and the in-memory fold.

## Native range

On Windows with CPython 3.12.4, **8 of 13** timezone-naive inputs raised OSError on the base in both paths. The proposed change returned None in the helper and 123000 in the tail reader for all eight. All five previously successful local conversions stayed unchanged. **13 of 13** corresponding UTC timestamps retained the exact expected epoch value in both paths and both revisions.

| Input on this Windows host | Base helper / tail | PR helper / tail |
|---|---|---|
| 1970-01-01T00:00:00 | OSError / OSError | None / 123000 |
| 1970-01-01T00:00:00Z | 0 / 0 | 0 / 0 |
| 3001-01-01T00:00:00 | 32535187200000 / 32535187200000 | unchanged |
| 3002-01-01T00:00:00 | OSError / OSError | None / 123000 |
| 3002-01-01T00:00:00Z | 32566752000000 / 32566752000000 | unchanged |

The native cases use January 1 at midnight for each of 13 selected years. Host timezone and platform determine local conversions. The observed local midnight in 2026 corresponded to UTC+08:00. Treat the selected years as samples. They do not establish the exact platform limits. The [recorded output](windows.json) lists each result as a pair in helper, tail order.

On the [Linux host](linux.json), none of the 13 local results changed across revisions. The same local midnight in 1970 gave −28,800,000 ms on both paths, while the UTC form gave zero. The first year already triggered the fallback on this host. All 13 explicit UTC inputs agreed with Windows. The two hosts gave identical results on the separate precision grid below.

## Separate finding · two distinct milliseconds can map to one value

An exact UTC input of `2004-01-10T13:37:04.001Z` represents 1073741824001 ms. Both revisions returned 1073741824000, identical to the preceding millisecond. Converting the epoch to floating-point seconds, multiplying by 1000 and truncating to an integer loses a millisecond for this input. This behavior predates #1691.

We generated 1,000 whole milliseconds in each of eight selected seconds. Each instant had three equivalent representations (Z, +05:30 and −07:00). Both functions agreed across all offsets and both revisions. **504 of 8,000 distinct instants** differed by one millisecond from integer arithmetic. Each tie below counts two successive instants with the same output within one second.

| UTC second | Off by 1 ms | Adjacent ties |
|---|---:|---:|
| 1969-12-31 23:59:58 | 12 | 11 |
| 1970-01-01 00:00:00 | 0 | 0 |
| 1970-01-01 00:00:01 | 12 | 12 |
| 2004-01-10 13:37:03 | 0 | 0 |
| 2004-01-10 13:37:04 | 240 | 240 |
| 2026-01-01 00:00:00 | 0 | 0 |
| 2038-01-19 03:14:07 | 0 | 0 |
| 2038-01-19 03:14:08 | 240 | 152 |

The sample deliberately includes seconds on either side of 2³⁰ and 2³¹ Unix seconds. Frequencies apply only to these fixtures. The harness measures neither production frequency nor downstream ordering.

## Reproduce

Save these upstream files byte-for-byte to a separate input directory using the filenames below.

- [a1ee244-session_summary.txt](https://raw.githubusercontent.com/anthropics/claude-agent-sdk-python/a1ee24436e8d3e16ef8ae070d48df18142621372/src/claude_agent_sdk/_internal/session_summary.py)
- [a1ee244-sessions.txt](https://raw.githubusercontent.com/anthropics/claude-agent-sdk-python/a1ee24436e8d3e16ef8ae070d48df18142621372/src/claude_agent_sdk/_internal/sessions.py)
- [b07a331-sessions.txt](https://raw.githubusercontent.com/anthropics/claude-agent-sdk-python/b07a3318573d2cc810dc2851cb4100fc50013eeb/src/claude_agent_sdk/_internal/sessions.py)

Run with Python 3.12 and the standard library. Replace INPUT_DIR with the directory containing those three source files.

```sh
python -I -B -S replay.py INPUT_DIR --check
```

The [checker](replay.py) verifies SHA-256 digests and extracts the reviewed definitions of `_iso_to_epoch_ms` and `_mtime_from_jsonl_tail` by syntax tree. It checks the platform-dependent fallback and UTC invariants in each run and compares precision results with windows.json. Neither the full SDK nor a live CLI is run. All JSONL records are constructed in memory. No user sessions, model services or credentials are involved.

## Attribution

Source modules © 2025 Anthropic, PBC, [MIT license](https://github.com/anthropics/claude-agent-sdk-python/blob/a1ee24436e8d3e16ef8ae070d48df18142621372/LICENSE). Upstream source files are excluded from this bundle. [Previous independent review](https://github.com/anthropics/claude-agent-sdk-python/pull/1691#pullrequestreview-6462144471) covered epoch zero, offsets and simulated platform exceptions. This independent follow-up used OpenAI Codex to generate and check the fixtures and prepare the report.
