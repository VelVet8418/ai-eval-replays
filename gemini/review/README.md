# When a decoder succeeds but a session fails

[Gemini Cookbook #1700](https://github.com/google-gemini/cookbook/pull/1700) · [Cumulative change](submitted.patch) · [Nine outcomes](session.json) · [Platform records](results.json) · [Linux warning counts](watch-linux.json)

A [project collaborator](https://github.com/google-gemini/cookbook/pull/1700#issuecomment-8028792917) reported macOS results and asked for a review. A second collaborator [approved the change](https://github.com/google-gemini/cookbook/pull/1700#pullrequestreview-6494645842). The [merge on December 24, 2026](https://github.com/google-gemini/cookbook/commit/ea5c6bda446263bdba48d19d499cb85cc98c47ff) changed only the script. The [receiver experiment](../receiver/) separately compares an exception with a clean end of iteration in both scripts and the notebook.

Six exceptions used to let the **first PR revision** finish with status zero. The [follow-up](https://github.com/google-gemini/cookbook/pull/1700/commits/bcb2e20985206ac87c1129e80a0243212f5fc08f) returns 1 on these errors. It also propagates a receive-loop exception to the task group. This check compares the first revision with the follow-up. The real decoder comparison below instead uses the upstream base and the cumulative change.

| Session scenario | First revision | Follow-up |
|---|---:|---:|
| Successful playback, 3,200 PCM bytes sent | 0 | 0 |
| Missing FFmpeg, connection, send, receive, session close, device open | 0 each | 1 each |
| Decoder exit 9, with and without an additional close error | 1 each | 1 each |

The missing executable uses a real launch at a deliberately absent absolute path. All other interactions in [session.py](session.py) are controlled local substitutes. It runs each entry point in a separate interpreter, checks diagnostics and records implicit normal completion as zero. Both platforms gave identical JSON. This is a functional exit-status check, with no API usage.

## Playback and cancellation

The [16 focused checks](verify_review.py) passed on each host with the cumulative change. They cover real short audio and bad inputs, simulated session failures, EOF before exit, cancellation during a blocked queue put, a noisy child, a partial buffer and playback teardown. The original upstream sample timed out at the harness limit of 15 seconds after an injected send failure on both machines. Its result is recorded separately. The original has 14 probes because two stress checks only target the new cleanup path. A passed field refers to the individual probe's assertion, which in some cases explicitly expects old behavior.

For the [34 generated audio fixtures](../README.md) the cumulative revision reproduced the first revision's [Windows](../cases.csv) and [Linux](../linux.csv) CSVs byte for byte. Each file is one pass, checked against a second. Each version yielded the same 124,160 valid PCM bytes as direct FFmpeg. All four nonzero exits were visible to the caller. Truncations accepted by FFmpeg remain outside this fix.

## Intermittent Linux warning

A Linux matrix comparison emitted an asyncio unknown-child warning. A separate [instrumented run](watch.py) alternated order and matched each warning's process ID to the launch that owned it. It replayed six damaged inputs and two 40 ms controls twelve times per CLI revision. Of 96 original launches, nine logged the warning. Of 96 cumulative-revision launches, zero did. All 192 matched their expected PCM and CLI behavior. No process identifiers are published. This sample localizes the new observations only. Earlier warnings were untagged and the timing-dependent cause is unresolved.

## Reproduce

Use Python 3.11+, Git and FFmpeg. Supply a local clone of the contributor fork containing both PR commits and the base. In a **disposable copy of this directory**, export the three raw Git blobs. A POSIX shell preserves the original CRLF bytes.

~~~sh
FILE=quickstarts/Get_started_LiveTranslate.py
git -C "$REPO" show 3c8f9769f55612be1e42df947656412570511fb1:"$FILE" > upstream.py
git -C "$REPO" show d6d213b13723b93427e1731646c02e7902995ff7:"$FILE" > previous.py
git -C "$REPO" show bcb2e20985206ac87c1129e80a0243212f5fc08f:"$FILE" > candidate.py
python -I -B -S -X utf8 session.py previous.py candidate.py
python -I -B -S -X utf8 matrix.py upstream.py submitted.patch
python -I -B -S -X utf8 verify_review.py
python -I -B -S -X utf8 watch.py upstream.py
~~~

Run with assertions enabled. The three playback scripts use real local child processes and synthetic inputs. No physical device or model is needed. The warning counts can vary. The entry point, simulated session and audio collection are described in the [original study](../README.md). Apply the cumulative patch directly to the base, never on top of the first patch.
