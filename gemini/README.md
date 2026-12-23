# Live Translate CLI · real FFmpeg, synthetic audio

**After code review** · [Six additional exception paths and 192 instrumented launches](review/). The table here retains the first revision for comparison. The cumulative revision reproduced both CSVs byte for byte.

[Gemini Cookbook #1700](https://github.com/google-gemini/cookbook/pull/1700) · [Windows](cases.csv) · [Linux](linux.csv) · [Reproduction metadata](../replication.json)

CPython 3.12.4 with FFmpeg 9.0.2 on Windows and 7.0.2 on Linux agreed on all 34 PCM digests, byte counts, CLI exit statuses and completion flags. The direct decoder reported 3199971767 on Windows and 183 on Linux for the empty WAV, missing header and missing M4A index. Both mean failure here. An initial Linux run logged one asyncio child-process warning outside the CSV. Three additional runs with diagnostics reproduced the same CSV digest without that warning. The cause is unresolved.

[Candidate patch](gemini.patch) · [Pinned input files](../patches.json)

**28 valid files produced byte-identical audio** across the baseline, the candidate and a direct FFmpeg decode. Each path yielded 124,160 PCM bytes across those files. Four damaged inputs made FFmpeg fail. On those four the candidate reported the FFmpeg status, dropped the normal completion message and exited with code 1. The baseline reported successful completion and exited with code 0.

| Inputs | Cases | Direct FFmpeg exit on Windows | Baseline → candidate CLI | PCM bytes per case |
|---|---:|---:|---|---:|
| WAV, FLAC and ALAC in M4A | 28 | 0 | 0 → 0 | 1,280 / 3,200 / 7,360 |
| Empty WAV, non-audio bytes, truncated M4A | 3 | 3199971767 | 0 → 1 | 0 |
| Truncated FLAC | 1 | 69 | 0 → 1 | 0 |
| WAV header alone | 1 | 0 | 0 → 0 | 0 |
| WAV with half its PCM payload | 1 | 0 | 0 → 0 | 3,680 |

**Two damaged WAVs still looked successful.** FFmpeg returned zero for a header without samples and for half the advertised signal. The patch propagates nonzero decoder exits. It cannot certify complete audio from an exit code alone.

## Reproduce

Recorded on Windows with CPython 3.12.4 and FFmpeg 9.0.2-essentials_build-www.gyan.dev. Use Python 3.11+, Git and FFmpeg with FLAC and ALAC encoders on PATH. Supply the [original Python file at 3c8f9769](https://github.com/google-gemini/cookbook/blob/3c8f9769f55612be1e42df947656412570511fb1/quickstarts/Get_started_LiveTranslate.py) and the accompanying gemini.patch as raw bytes. Preserve their original line endings. Run in a writable directory.

```sh
python -I -B -S matrix.py Get_started_LiveTranslate.py gemini.patch > rerun.csv
```

The script verifies both SHA-256 digests, including `b084b8c706362ad9d19c02d8397191080707cd11f45de8dc66caea2c306b35bd` for the patch, applies it in a temporary directory and checks the resulting Git blob. Keep assertions enabled. Two independent fixture builds and runs must agree before CSV output. [Recorded cases](cases.csv) count each fixture once. The FFmpeg status column comes from a separate direct decode with the same output arguments. The candidate's error message must match each nonzero status. Windows may represent negative statuses as unsigned integers. Decoder versions and resampling implementations can change the exact statuses and hashes.

## Scope

The 24 WAV files combine 8, 16, 44.1 and 48 kHz, mono and stereo, and 40, 100 and 230 ms. The deterministic integer ramps differ by channel. Both 230 ms 44.1 kHz inputs are also encoded to FLAC and ALAC. The script checks equality across those lossless containers and checks the duration-derived output size at 16 kHz mono signed 16-bit PCM. The damaged files are generated locally.

Both CLI entry points run in-process with real FFmpeg children. A simulated session collects every submitted chunk and a stub audio device discards playback. The four-second translation grace period is skipped, with stream pacing retained. CLI status reflects SystemExit or normal return. Each shared PCM hash follows an exact three-way byte comparison. Chunk boundaries, human listening quality, live translation, network failures and device performance are outside this test. No cloud calls, credentials or audio hardware are needed.
