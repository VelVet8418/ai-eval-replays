"""Exercise two pinned CLI revisions without contacting a model or opening a device."""
import asyncio
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch

BEFORE = "70db3e3270091484eda529856407ad60db0fb94bd13ba6352c3ee639d786e075"
AFTER = "182547a45b097c3ff27c8948952cfa4ffe2cb849cb7456d346bb0b8517c61f4a"
NAMES = ("success", "missing_executable", "connect", "send", "receive", "close",
         "device", "decoder", "decoder_and_close")


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def child(script, digest, mode):
    raw = script.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest and digest in (BEFORE, AFTER), "input bytes")
    state = dict(sent=0, absent=False)

    async def send(audio):
        if mode == "send":
            raise RuntimeError("offline send failed")
        state["sent"] += len(audio.data)

    async def receive():
        if mode == "receive":
            raise RuntimeError("offline receive failed")
        await asyncio.Event().wait()
        yield None

    @contextlib.asynccontextmanager
    async def connect(**kwargs):
        if mode == "connect":
            raise RuntimeError("offline connection failed")
        yield NS(send_realtime_input=send, receive=receive)
        if mode in ("close", "decoder_and_close"):
            raise RuntimeError("offline session close failed")

    class Device:
        def open(self, **kwargs):
            if mode == "device":
                raise OSError("offline device failed")
            return NS(write=lambda data: None, stop_stream=lambda: None, close=lambda: None)
        def terminate(self):
            pass

    class Process:
        def __init__(self):
            self.returncode = None
            self.stdout = self
            self.first = True
        async def read(self, size):
            if self.first:
                self.first = False
                return bytes(3200)
            return b""
        async def wait(self):
            self.returncode = 9 if mode in ("decoder", "decoder_and_close") else 0
            return self.returncode
        def kill(self):
            self.returncode = -9
        async def communicate(self):
            return b"", b""

    native = asyncio.create_subprocess_exec
    async def start(name, *args, **kwargs):
        check(name == "ffmpeg", "expected decoder")
        if mode == "missing_executable":
            # Real OS spawn failure at a new, deliberately absent absolute path.
            with tempfile.TemporaryDirectory() as d:
                try:
                    return await native(str(Path(d)/"no-such-ffmpeg"), *args, **kwargs)
                except FileNotFoundError:
                    state["absent"] = True
                    raise
        return Process()

    api = NS(Client=lambda **kw: NS(aio=NS(live=NS(connect=connect))),
             types=NS(Blob=NS, Modality=NS(AUDIO="AUDIO"), LiveConnectConfig=NS,
                      TranslationConfig=NS, AudioTranscriptionConfig=NS))
    mods = {"google": NS(genai=api), "google.genai": api, "pyaudio": NS(paInt16=8, PyAudio=Device)}
    original = asyncio.sleep
    async def sleep(seconds, *args, **kwargs):
        return await original(0 if seconds == 4 else seconds, *args, **kwargs)
    result, captured = None, io.StringIO()
    with patch.dict(sys.modules, mods), patch.object(asyncio, "create_subprocess_exec", start), \
            patch.object(asyncio, "sleep", sleep), patch.object(sys, "argv", [str(script), "--url", "local"]), \
            contextlib.redirect_stdout(captured):
        try:
            exec(compile(raw, "LiveTranslate.py", "exec"), {"__name__": "__main__"})
        except SystemExit as e:
            result = e.code
    out = captured.getvalue()
    check(state["absent"] == (mode == "missing_executable"), mode + " missing executable")
    check(("Receiving loop encountered error:" in out) == (mode == "receive"), mode + " receive")
    check(("ffmpeg exited with status 9" in out) == mode.startswith("decoder"), mode + " decoder")
    check(("Live session error:" in out) == (mode in ("connect", "send", "device", "close",
          "missing_executable", "decoder_and_close") or (mode == "receive" and digest == AFTER)), mode)
    if mode == "success":
        check("Audio stream finished." in out and state["sent"] == 3200, "successful playback")
    if digest == AFTER:
        check(type(result) is int and result == int(mode != "success"), mode + " explicit status")
    else:
        check(result == (1 if mode.startswith("decoder") else None), mode + " original status")
    print(json.dumps({"status": result or 0, "explicit": result is not None}))


def main(paths):
    runs = []
    for script, digest in zip(paths, (BEFORE, AFTER), strict=True):
        results = {}
        for mode in NAMES:
            p = subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", __file__,
                                "--case", str(Path(script).resolve()), digest, mode],
                               capture_output=True, timeout=20)
            if p.returncode:
                raise RuntimeError((mode, p.stderr.decode("utf8", "replace")[-700:]))
            results[mode] = json.loads(p.stdout)
        runs.append(results)
    print(json.dumps(dict(passed=True, cases=len(NAMES), before=runs[0], after=runs[1]), indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--case"]:
        child(Path(sys.argv[2]), *sys.argv[3:])
    else:
        main(sys.argv[1:])
