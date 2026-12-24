# When does Live Translate stop sending audio?

[Cookbook #1700 merged](https://github.com/google-gemini/cookbook/commit/ea5c6bda446263bdba48d19d499cb85cc98c47ff) on December 24, 2026. The script at the merge and the reviewed head are byte-identical (11,557 bytes). The 5,551,867-byte notebook did not change between the merge parent and the merge. We retrieved the full blobs and checked the SHA-256 values against [the harness](replay.py). Below, “upstream” means the earlier comparison base and “proposed” identifies the script now in that merge.

A [collaborator's test of Cookbook #1700](https://github.com/google-gemini/cookbook/pull/1700#issuecomment-8028792917) pointed out two differences worth isolating. The proposed script stops after a receive exception. The notebook still has its own implementation. This replay compares their control flow with the upstream script, using a four-chunk synthetic input.

| Mock scenario | Upstream script | Proposed script | Upstream notebook |
|---|---|---|---|
| One empty response, then wait for cancellation | 4 sent | 4 sent, returns 0 | 4 sent, requests display |
| Receiver ends normally after the first send | 4 sent | 4 sent, returns 0 | 4 sent, requests display |
| Receiver raises after the first send | 4 sent | 1 sent, returns 1 | 4 sent, requests display |
| Decoder status 8 before any PCM | 0 sent, reports finished | 0 sent, returns 1 | 0 sent, reports finished and requests display |

The first send releases the receiver. In the two early-ending cases the next read waits for the receiver task to finish. The upstream receiver prints the exception and returns. The proposed receiver re-raises it, so the task group cancels the producer. A clean end to the iterator still lets the producer finish. The one-chunk observation depends on this ordering. An actual connection can have more data in flight.

The notebook prints “Translation complete!” and asks to display the output in all four cases, including both failures. Its nested receiver writes to a WAV file in ordinary use. No write was attempted in these fixtures. The proposed script changes only the Python file. The unchanged notebook would need to guard its success message and display on failures. The [reviewed script](../review/) is the only change in the PR.

## Check the saved results

From this directory, use Python 3.11 or newer. The check uses the standard library and prints the [12 checked records](results.json). It requires neither Git nor network access.

~~~sh
python -I -B -S replay.py
~~~

The default mode reconstructs expected fields for all 12 records, including the ordered chunk identifiers. It does not execute upstream code. A null return in the table data means the async function returned None. No CLI or notebook process exit was measured.

## Replay the pinned functions

For a fresh execution, provide a local Git checkout of [google-gemini/cookbook](https://github.com/google-gemini/cookbook) containing both commits below. A recent Git with the --no-lazy-fetch option is needed for this mode. No branch change is required. If the PR object is missing, the optional fetch below uses the public GitHub repository and may require network access.

~~~sh
git -C /path/to/cookbook fetch https://github.com/google-gemini/cookbook.git bcb2e20985206ac87c1129e80a0243212f5fc08f
python -I -B -S replay.py --checkout /path/to/cookbook
~~~

- [Upstream script](https://github.com/google-gemini/cookbook/blob/3c8f9769f55612be1e42df947656412570511fb1/quickstarts/Get_started_LiveTranslate.py) and [notebook](https://github.com/google-gemini/cookbook/blob/3c8f9769f55612be1e42df947656412570511fb1/quickstarts/Get_started_LiveTranslate.ipynb) at the PR base. Their Git blobs also matched [main on December 24, 2026](https://github.com/google-gemini/cookbook/commit/3ea735d06232f83e2da82f73d3ace15be60074dd).
- [Proposed script](https://github.com/google-gemini/cookbook/blob/bcb2e20985206ac87c1129e80a0243212f5fc08f/quickstarts/Get_started_LiveTranslate.py) at the reviewed revision.
- [Harness](replay.py) pins two SHA-256 values per target, first for the complete Git blob contents and then for the selected function text. Notebook cells 16, 18 and 20 use zero-based indices. Only stream_audio_url, send_realtime and run_audio_translation are compiled from the notebook, including the nested receiver. The automatic call and all other top-level statements are excluded. No upstream source is included here.

The mocks replace the connection, audio, player, file and display objects, decoder process and timed sleeps. The real asyncio task group and queues coordinate the selected helpers. The test uses no keys, real service, media, output files or audio devices. It checks neither audio correctness nor real-time performance.

## Repeatability

OpenAI Codex assisted with this independent test. Windows and Linux each ran five fresh Python 3.12.4 processes with the same hash-checked function excerpts. All ten outputs matched. Windows also tested the direct checkout path. The repeated runs cover the same twelve cases. With LF line endings and a final newline, the SHA-256 of each JSON output was abb530c32d356db3596c3b95d5b385436fe74cefb4eda9e0a19487976f75cc1f.
