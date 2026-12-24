# Native audio queue replay for Gemini Cookbook #1646

An independent offline CPU check of [Gemini Cookbook #1646](https://github.com/google-gemini/cookbook/pull/1646) and the [multipart review](https://github.com/google-gemini/cookbook/pull/1646#pullrequestreview-6313094351). OpenAI Codex assisted in designing, implementing and analyzing this experiment. No test code was added to the Cookbook.

## What changed

On google-genai 3.2.0, LiveServerMessage.data concatenates the inline byte payloads of an event. The head preserved every audio byte in order before interruption or turn completion in all 252 cases. The distinction is how much one queue read hands to the consumer. A queue flush cannot retrieve bytes already taken by that consumer.

| Reviewed receiver | Final queue matched / 252 | Nonempty queue immediately after interruption / 168 | Transcriptions printed / 84 |
|---|---:|---:|---:|
| Native audio main 3ea735d, also PR base | 84 | 120 | 0 |
| Native audio PR head 1912175 | 252 | 0 | 0 |
| General Live API example 3ea735d | 252 | 0 | 84 |

The main receiver empties the queue at every turn boundary. Its 84 matching outcomes all expected an empty queue after interruption with no following turn. The head and general example clear on interruption and retain queued audio on normal completion.

In all 36 cases with multiple audio parts in one event and one dequeue before interruption, the head handed off 2, 4 or 8 times as many bytes as the general example. With eight parts of 960 bytes each, this was 7,680 versus 960 bytes. Sending those parts as eight separate events made both read 960 bytes. These are deterministic queue measurements. They do not measure playback latency, audio quality or a real server's event distribution.

## Method and limits

Each run uses actual google.genai.types.LiveServerMessage fixtures and a local asyncio.Queue. A deterministic async iterator stands in for transport. No client, credentials, model, microphone, sound device, wall-clock scheduling or network are required. The driver advances immediate coroutines without an event loop. It never executes either complete quickstart.

The matrix uses one single-part layout and three multipart lengths (2, 4, 8) grouped in a single event or split across events. Multiply these seven layouts by two byte counts per part (2, 960), three field combinations (audio, audio plus model text, audio plus output transcription), three endings (normal, interruption before a read, interruption after one read), and optional next-turn audio. A no-content event precedes every trace. The expected queue keeps all normal audio, drops unconsumed interrupted audio and appends any next-turn payload.

The synthetic mixed text and transcription cases probe field handling in isolation. They make no claim that an AUDIO-only model produces model text or that transcription is enabled in the native example. None of the three receivers printed model text from these mixed events. The general example separately reads output_transcription. Eager inspection of mixed SDK properties may emit non-data and non-text warnings. Version 3.2.0 may also issue Python syntax warnings in its own docstrings.

## Reproduce

The Windows and Linux runs used Python 3.12.4 and matched on all 252 row records. For a dependency-free check of the saved evidence, run the verifier with Python 3.12. It verifies the file digest, complete coordinates, counts and expected fields.

~~~sh
python -I -B verify.py
~~~

For an actual SDK replay, use a fresh Python 3.12 environment. When installing offline, supply a wheel directory via --no-index and --find-links. The replay itself is offline.

~~~sh
python -m pip install --only-binary=:all: -r requirements.txt
python -I -B -X utf8 run.py
python -I -B verify.py
~~~

The runner writes results.json without changing windows.json. The verifier compares every replay row with the saved results. Two Windows runs produced byte-identical JSON. The saved traces retain lengths, queue counts, print flags and exact byte comparison outcomes. To repeat the underlying byte comparisons, execute run.py.

## Source and license

The three text files contain reviewed receive_audio excerpts from Google LLC, dedented for method-level execution, retaining the original notices. See GOOGLE-LICENSE for Apache 2.0 terms. The runner checks each SHA-256 pin before loading an excerpt.

- [Native main](https://github.com/google-gemini/cookbook/blob/3ea735d06232f83e2da82f73d3ace15be60074dd/quickstarts/Get_started_LiveAPI_NativeAudio.py#L124-L140) has the same receive_audio body as [the PR base](https://github.com/google-gemini/cookbook/blob/191f405533405ca6febae32b4e5a9f41477edbb7/quickstarts/Get_started_LiveAPI_NativeAudio.py#L124-L140).
- [Native head](https://github.com/google-gemini/cookbook/blob/19121755c1d0d465fc9a5379935a8ae5a0922abe/quickstarts/Get_started_LiveAPI_NativeAudio.py#L124-L138)
- [General receiver](https://github.com/google-gemini/cookbook/blob/3ea735d06232f83e2da82f73d3ace15be60074dd/quickstarts/Get_started_LiveAPI.py#L177-L208)

The PR branch predates the native quickstart's dependency and model changes. We used main's stated minimum google-genai version for all three methods. The general receiver is a comparison implementation from a different script, not a merged revision of the PR.
