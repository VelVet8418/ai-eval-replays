# Streamed text and token score visibility

A synthetic, offline CPU check of [xai-sdk-python #279](https://github.com/xai-org/xai-sdk-python/pull/279) and [#286](https://github.com/xai-org/xai-sdk-python/pull/286) on 2026-12-24. OpenAI Codex assisted with the experiment and analysis.

## A score can disappear and reappear

The [recovery check](recovery.py) selects 144 prefix records from the existing traces. The third chunk restores the role without adding a score. With #279 and a score only on the first chunk, the public score count goes from 1 to 0 and back to 1 while the raw count stays 1. Repeating the role on the middle chunk keeps that score visible. This is a local control for [issue #283](https://github.com/xai-org/xai-sdk-python/issues/283). Whether the service sends this pattern remains unconfirmed.

## Conditional finding

[Issue #283](https://github.com/xai-org/xai-sdk-python/issues/283) explicitly asks whether a later delta may omit its role. That wire behavior is unconfirmed. The experiment assumes an initial assistant role persists when subsequent deltas omit it. All inputs are local protobuf fixtures. The figures below are coverage counts for that assumption. They say nothing about how often such inputs occur in production.

Consider two scored chunks containing a then b. Only the first carries ROLE_ASSISTANT. With #279 alone the stored output contains both scores after the second chunk, but Response.logprobs exposes none. The default role overwrites the first role, so the assistant-only filter returns an empty output. With #286 alone, Response.content stays visible as ab but the scores are absent. Combining just the two method edits in memory yields ab and both scores. Neither PR alone claims to fix both behaviors.

| Implementation | Passing prefixes / 768 | Final reads / 256 | All three reads / 256 |
|---|---:|---:|---:|
| Base 884ba42 | 176 | 16 | 8 |
| #279 only | 512 | 128 | 64 |
| #286 only | 224 | 32 | 32 |
| Local composition | 768 | 256 | 256 |

On #279 alone, 208 prefixes had one or more stored scores but an empty public score list. With a repeated assistant role on every chunk, #279 passed every prefix. The composition is a local experiment only. No merged revision was assumed.

## Reproduce

All 768 observations matched on Windows and Linux with CPython 3.12.4. Each host used xai-sdk 1.21.0 and protobuf 7.37.1. The verifier needs only the standard library to check the saved JSON digest, coordinates, score counts, public visibility and totals.

~~~sh
python -I -B verify.py
~~~

Use a clean environment for the live CPU replay. For offline installation, supply a local wheel directory using --no-index and --find-links. Once dependencies are installed the script needs no network. It never creates an SDK client or opens a stream.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B -X utf8 run.py
python -I -B verify.py
~~~

The live run writes results.json and leaves windows.json intact. The verifier compares all live rows with the saved observations. Two Windows runs produced byte-identical JSON.

## Coverage and provenance

Each stream contains three chunks for one output index (0 or 2), read via the matching fixed index or automatic selection. Two texts (abc and 数据🧪) × four patterns of subsequent role presence × eight patterns of score presence × two indices × two views give 256 streams. The first role is always assistant. Bit zero refers to the second chunk in role_mask and the first chunk in score_mask. The automatic and fixed views exercise the same synthetic stream with different read settings. Prefixes are correlated and can repeat.

Every read checks public role and text, expected score count and raw score count. Each JSON entry stores these four observations in that order, the first two as match booleans. The runner also checks protobuf score equality with token bytes, top alternatives, unchanged source chunks, repeated reads and output slots preceding a sparse index. Rerun the SDK harness to check these full protobuf properties. The exercise is limited to Response.process_chunk and accessors. It does not run sync or async transport or multi-output stream_batch.

The released xai-sdk 1.21.0 supplies Response and protobuf types. The base method and eight associated methods were compared with pinned upstream sources. The harness checks source hashes and substitutes only reviewed copies of process_chunk. The two method files are unchanged excerpts from the linked Apache-2.0 sources. See XAI-LICENSE.

- [Base](https://github.com/xai-org/xai-sdk-python/blob/884ba42c74408c37eddcc8092e0299dbd8dd38ac/src/xai_sdk/chat.py#L1281-L1321)
- [Score accumulation](https://github.com/xai-org/xai-sdk-python/blob/03962e682338943d9514c715e0af1b8b27288404/src/xai_sdk/chat.py#L1281-L1325)
- [Role preservation](https://github.com/xai-org/xai-sdk-python/blob/bd417e194eff96254fe45b859b20c3720580594e/src/xai_sdk/chat.py#L1281-L1324)
- [Assistant filter](https://github.com/xai-org/xai-sdk-python/blob/884ba42c74408c37eddcc8092e0299dbd8dd38ac/src/xai_sdk/chat.py#L1342-L1354)
