"""Offline differential replay for the pinned Live Translate quickstart. Python 3.11+."""
import asyncio
import contextlib
import csv
import hashlib
import io
import os
import platform
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

FILE = "quickstarts/Get_started_LiveTranslate.py"
SOURCE = "7148c40643ff9c4263bb5793a42fcc0ea2f1f18e56afe013022d06c77e120eba"
PATCH = "b084b8c706362ad9d19c02d8397191080707cd11f45de8dc66caea2c306b35bd"


def verified(path, digest):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected input digest")
    return data


def load(work, source, diff):
    raw = verified(source, SOURCE)
    path = work / FILE
    path.parent.mkdir()
    path.write_bytes(raw)
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index", "-"],
                   cwd=work, input=verified(diff, PATCH), check=True,
                   env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(work.parent.resolve())))
    new = path.read_bytes()
    assert hashlib.sha1(f"blob {len(new)}\0".encode() + new).hexdigest() == "ab071c549aae42818d7fcd71e9446ef6367b54af"
    return [compile(data, FILE, "exec") for data in (raw, new)]


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", *args], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=15)


def fixtures(work):
    for rate in (8000, 16000, 44100, 48000):
        for channels in (1, 2):
            for ms in (40, 100, 230):
                path = work / f"tone_{rate}_{channels}_{ms}.wav"
                with wave.open(str(path), "wb") as wav:
                    wav.setparams((channels, 2, rate, 0, "NONE", ""))
                    wav.writeframes(b"".join(
                        struct.pack("<h", (i * (313 + c * 118)) % 24001 - 12000)
                        for i in range(rate * ms // 1000) for c in range(channels)))
                yield path, "valid", rate, channels, ms
                if rate == 44100 and ms == 230:
                    for codec, ext in (("flac", "flac"), ("alac", "m4a")):
                        dest = path.with_suffix("." + ext)
                        ffmpeg("-i", path, "-c:a", codec, dest).check_returncode()
                        yield dest, "valid", rate, channels, ms
    base = work / "tone_44100_2_230.wav"
    data = base.read_bytes()
    packed = base.with_suffix(".flac").read_bytes()
    cases = {"empty.wav": b"", "header_only.wav": data[:44],
             "missing_header.wav": b"not audio data", "half_pcm.wav": data[:44 + (len(data)-44)//8*4],
             "half_flac.flac": packed[:len(packed)//2],
             "missing_index.m4a": base.with_suffix(".m4a").read_bytes()[:256]}
    for name, content in cases.items():
        path = work / name
        path.write_bytes(content)
        yield path, "damaged", 44100 if name not in ("empty.wav", "missing_header.wav") else "", 2 if name not in ("empty.wav", "missing_header.wav") else "", ""


def run_cli(code, path):
    sent = bytearray()

    async def send(audio):
        assert audio.mime_type == "audio/pcm;rate=16000"
        sent.extend(audio.data)

    async def receive():
        await asyncio.Event().wait()
        yield None

    @contextlib.asynccontextmanager
    async def connect(**kwargs):
        yield NS(send_realtime_input=send, receive=receive)

    api = NS(Client=lambda **kwargs: NS(aio=NS(live=NS(connect=connect))),
             types=NS(Blob=NS, Modality=NS(AUDIO="AUDIO"), LiveConnectConfig=NS,
                      TranslationConfig=NS, AudioTranscriptionConfig=NS))
    device = NS(paInt16=8, PyAudio=lambda: NS(open=lambda **kw: NS(
        write=lambda data: None, stop_stream=lambda: None, close=lambda: None), terminate=lambda: None))
    modules = {"google": NS(genai=api), "google.genai": api, "pyaudio": device}
    sleep = asyncio.sleep

    async def skip_grace(seconds, *args, **kwargs):
        return await sleep(0 if seconds == 4 else seconds, *args, **kwargs)

    output = io.StringIO()
    exit_code = 0
    with patch.dict(sys.modules, modules), patch.object(asyncio, "sleep", skip_grace), \
            patch.object(sys, "argv", [FILE, "--url", str(path)]), contextlib.redirect_stdout(output):
        try:
            exec(code, {"__name__": "__main__"})
        except SystemExit as exc:
            exit_code = exc.code or 0
    log = output.getvalue()
    assert "Live session error:" not in log and "Receiving loop encountered error" not in log
    return bytes(sent), exit_code, "Audio stream finished." in log, log


def replay(work, scripts):
    outputs = {}
    for path, family, rate, channels, ms in fixtures(work):
        ref = ffmpeg("-i", path, "-f", "s16le", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", "-")
        old, new = [run_cli(code, path) for code in scripts]
        assert old[0] == new[0] == ref.stdout, path.name
        assert old[1:3] == (0, True)
        assert new[1:3] == (int(bool(ref.returncode)), ref.returncode == 0), path.name
        error = "[Error] ffmpeg exited with status "
        assert error not in old[3]
        if ref.returncode:
            assert error + str(ref.returncode) in new[3]
        else:
            assert error not in new[3]
        if family == "valid":
            assert ref.returncode == 0 and len(ref.stdout) == ms * 32 and any(ref.stdout)
            key = rate, channels, ms
            assert outputs.setdefault(key, ref.stdout) == ref.stdout
        yield dict(case=path.name, family=family, input_hz=rate, channels=channels,
                   duration_ms=ms, ffmpeg_exit=ref.returncode, baseline_exit=old[1],
                   candidate_exit=new[1], baseline_finished=int(old[2]), candidate_finished=int(new[2]),
                   pcm_bytes=len(ref.stdout), shared_pcm_sha256=hashlib.sha256(ref.stdout).hexdigest())


def main(source, diff):
    version = ffmpeg("-version").stdout.splitlines()[0].decode().split()[2]
    print(platform.system(), platform.python_version(), version, file=sys.stderr)
    def trial():
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            root = Path(tmp).resolve()
            return list(replay(root, load(root, source, diff)))

    rows = trial()
    assert rows == trial()
    assert any(r["ffmpeg_exit"] for r in rows)
    assert any(r["family"] == "damaged" and not r["ffmpeg_exit"] for r in rows)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit("Run without -O: python matrix.py Get_started_LiveTranslate.py gemini.patch")
    main(*sys.argv[1:])
