"""Offline control-flow probe. Only selected pinned function definitions are compiled."""
import ast, asyncio, contextlib, hashlib, io, json, subprocess, sys
from types import SimpleNamespace as NS

BASE = "3c8f9769f55612be1e42df947656412570511fb1"
PR = "bcb2e20985206ac87c1129e80a0243212f5fc08f"
from pathlib import Path

INPUTS = {
    "main": [
        "7148c40643ff9c4263bb5793a42fcc0ea2f1f18e56afe013022d06c77e120eba",
        "61992049a1bf0b6d95a310a6b09cdbffe7213cc7b6907eaf7893d90983d19781"
    ],
    "pr": [
        "182547a45b097c3ff27c8948952cfa4ffe2cb849cb7456d346bb0b8517c61f4a",
        "fdaedd280f4207267e481269fd290cb1234e48f2e3266ae12bcf97a4a248aa1c"
    ],
    "notebook": [
        "8f4ee79d7117d0f5e88ba78c2e512b8709e68e80861822a7fd221b34753a4b1a",
        "5813836f25946727ca7d16498d72fe4a43ea584a6b02ee888fcd77c5a6fd0d9d"
    ]
}
NAMES = ("run","run_audio_translation","receive_responses","stream_audio_url","send_realtime")
CASES = ("success","clean_end","receive_error","decoder_8")

def select(target, raw):
    if hashlib.sha256(raw).hexdigest() != INPUTS[target][0]:
        raise ValueError("Unexpected source")
    if target == "notebook":
        cells = json.loads(raw)["cells"]
        source = "\n".join("".join(cells[i]["source"]) for i in (16,18,20))
    else:
        source = raw.decode()
    lines = source.splitlines(keepends=True)
    funcs = [f for f in ast.parse(source).body if isinstance(f, ast.AsyncFunctionDef)
             and f.name in NAMES]
    return "\n".join("".join(lines[f.lineno-1:f.end_lineno]).rstrip() for f in funcs).encode()

def checkout(target, directory):
    ext = "ipynb" if target == "notebook" else "py"
    name = "quickstarts/Get_started_LiveTranslate." + ext
    rev = PR if target == "pr" else BASE
    raw = subprocess.check_output(["git","--no-lazy-fetch","-C",directory,"show",rev+":"+name])
    return select(target, raw)

def load(target, directory, extracted):
    selected = ((Path(directory)/(target+".txt")).read_bytes() if extracted else checkout(target,directory))
    if hashlib.sha256(selected).hexdigest() != INPUTS[target][1]:
        raise ValueError("Unexpected selected functions")
    tree = ast.parse(selected)
    expected = ({"stream_audio_url","send_realtime","run_audio_translation"} if target=="notebook"
                else {"stream_audio_url","send_realtime","receive_responses","run"})
    if any(not isinstance(node,ast.AsyncFunctionDef) for node in tree.body) or {node.name for node in tree.body} != expected:
        raise ValueError("Unexpected function set")
    return compile(tree,target,"exec")

async def probe(code, target, case):
    nb = target == "notebook"
    log = io.StringIO()
    first, released = asyncio.Event(), asyncio.Event()
    sent, played = [], []
    chunks = 0 if case == "decoder_8" else 4
    class Child:
        returncode = None
        reads = 0
        async def read(self,n):
            if self.reads == 1:
                await released.wait()
            if self.reads == chunks:
                self.returncode = 8 if not chunks else 0
                return b""
            self.reads += 1
            return bytes([self.reads])*n
        async def wait(self):
            return self.returncode
        def kill(self):
            self.returncode = -9
        terminate = kill
        async def communicate(self):
            return b"",b""
    child = Child()
    child.stdout = child
    async def spawn(*args,**kwargs):
        return child
    async def sleep(t):
        await asyncio.sleep(0)
    async def send_realtime_input(audio):
        sent.append(audio.data[0])
        first.set()
    async def receive():
        await first.wait()
        asyncio.current_task().add_done_callback(lambda _: released.set())
        if case == "success":
            released.set()
        if case == "receive_error":
            raise RuntimeError("synthetic receive failure")
        if case == "clean_end":
            return
        yield NS(server_content=None)
        await asyncio.Event().wait()
    @contextlib.asynccontextmanager
    async def connect(**kwargs):
        yield NS(receive=receive,send_realtime_input=send_realtime_input)
    async def play(queue):
        await asyncio.Event().wait()
    client = NS(aio=NS(live=NS(connect=connect)))
    scope = dict(asyncio=NS(**(vars(asyncio)|dict(sleep=sleep,create_subprocess_exec=spawn))),
                 types=NS(Modality=NS(AUDIO="audio"),LiveConnectConfig=NS,TranslationConfig=NS,
                          AudioTranscriptionConfig=NS,Blob=NS),
                 genai=NS(Client=lambda **kw:client),client=client,MODEL="mock",
                 wave_file=lambda name:contextlib.nullcontext(),Audio=NS,display=played.append,
                 CHUNK_SIZE=1600,SEND_SAMPLE_RATE=16000,CHANNELS=1,
                 play_audio=play,play_original_audio=play)
    exec(code,scope)
    with contextlib.redirect_stdout(log):
        result = await (scope["run_audio_translation"]("mock","es") if nb else scope["run"]("mock","es",0))
    output = log.getvalue()
    row = dict(target=target,case=case,sent=sent,run_return=result,
               receiver_error="Receiving loop encountered error" in output,
               session_error="Live session error" in output,
               stream_finished="Audio stream finished" in output,
               translation_complete="Translation complete!" in output,display_requested=bool(played))
    fail = target == "pr" and case in ("receive_error","decoder_8")
    assert result == (int(fail) if target == "pr" else None),row
    assert sent == ([1] if fail and chunks else list(range(1,chunks+1))),row
    assert row["receiver_error"] == (case == "receive_error"), row
    assert row["session_error"] == (fail and bool(chunks)),row
    assert row["stream_finished"] == (not fail),row
    assert row["translation_complete"] == row["display_requested"] == nb,row
    return row

def check(rows):
    expected = []
    for target in INPUTS:
        for case in CASES:
            nb = target == "notebook"
            error = case == "receive_error"
            bad = case == "decoder_8"
            fail = target == "pr" and (bad or error)
            expected.append(dict(target=target,case=case,
                sent=[] if bad else ([1] if fail else [1,2,3,4]),
                run_return=int(fail) if target == "pr" else None,
                receiver_error=error,session_error=fail and error,stream_finished=not fail,
                translation_complete=nb,display_requested=nb))
    if json.dumps(expected,sort_keys=True) != json.dumps(rows,sort_keys=True):
        raise ValueError("Unexpected control flow or result shape")

async def main():
    import argparse
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group()
    group.add_argument("--checkout", help="local Git repository with both pinned commits")
    group.add_argument("--helpers", help="directory of hash-checked function excerpts")
    args = p.parse_args()
    rows = json.loads(Path(__file__).with_name("results.json").read_text(encoding="utf8"))
    check(rows)
    if args.checkout or args.helpers:
        actual = []
        for target in INPUTS:
            code = load(target, args.checkout or args.helpers, bool(args.helpers))
            for case in CASES:
                actual.append(await asyncio.wait_for(probe(code,target,case),2))
        check(actual)
        rows = actual
    print(json.dumps(rows,indent=2))

if __name__ == "__main__":
    asyncio.run(main())
