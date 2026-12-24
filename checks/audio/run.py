"""Offline queue tests for three reviewed Gemini Cookbook receive_audio methods."""
import asyncio
import hashlib
import importlib.metadata
import itertools
import json
import os
from pathlib import Path
import platform
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
for key in list(os.environ):
    if key.upper() not in {"SYSTEMROOT","WINDIR","COMSPEC","PROCESSOR_ARCHITECTURE","TMP","TEMP","TMPDIR"}:
        del os.environ[key]


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
        raise RuntimeError(event)


sys.addaudithook(offline)
from google.genai import types as t

PINS = {
    "main":"43ac5329578d854bd73ae44aa31c8454b6581f002c573e805463076feac0461c",
    "head":"2c23c9d40475428a899187a8882802f13fa609b4f0a24cc325d6dc3757a01869",
    "reference":"05fa36a27229202c8ea6aef6d15b3c9da8a7ce80fc32a9930e97856d571c03e4",
}


class EndOfFixtures(Exception):
    pass


def receivers():
    for name, pin in PINS.items():
        source=(HERE/(name+".txt")).read_bytes()
        if hashlib.sha256(source).hexdigest()!=pin:
            raise ValueError("Source does not match the reviewed method")
        output=[]
        scope={"asyncio":asyncio, "print":lambda message, end, out=output:out.append(message)}
        exec(compile(source,"<reviewed receive_audio>", "exec"),scope)
        yield name,scope["receive_audio"],output


def event(payloads, kind="audio"):
    parts=[t.Part.from_bytes(data=p,mime_type="audio/pcm;rate=24000") for p in payloads]
    if kind=="mixed":
        parts.insert(1,t.Part.from_text(text="CAPTION"))
    sc=t.LiveServerContent(model_turn=t.Content(parts=parts))
    if kind=="transcript":
        sc.output_transcription=t.Transcription(text="TRANSCRIPT")
    msg=t.LiveServerMessage(server_content=sc)
    assert msg.data==b"".join(payloads)
    if kind=="mixed":
        assert msg.text=="CAPTION"
    return msg


def control(**kwargs):
    return t.LiveServerMessage(server_content=t.LiveServerContent(**kwargs))


def snapshot(q):
    size=q.qsize()
    parts=[q.get_nowait() for _ in range(size)]
    for part in parts:
        q.put_nowait(part)
        q.task_done()
    return parts


async def trial(receiver, output, data_events, expected, stop, next_turn):
    q=asyncio.Queue()
    output.clear()
    result={}
    turns=0
    async def receive():
        nonlocal turns
        turns+=1
        if turns==1:
            yield t.LiveServerMessage()
            for item in data_events:
                yield item
            queued=snapshot(q)
            assert b"".join(queued)==expected
            result["entries"]=len(queued)
            result["dequeued"]=0
            if stop=="after_one":
                result["dequeued"]=len(q.get_nowait())
            if stop!="normal":
                yield control(interrupted=True)
                result["pending_on_interrupt"]=sum(map(len,snapshot(q)))
            yield control(turn_complete=True)
        elif turns==2 and next_turn:
            yield event([b"NN"])
            yield control(turn_complete=True)
        else:
            raise EndOfFixtures
    try:
        await receiver(SimpleNamespace(session=SimpleNamespace(receive=receive),audio_in_queue=q))
        raise RuntimeError("Receiver stopped before all fixtures")
    except EndOfFixtures:
        pass
    remainder=b"".join(snapshot(q))
    target=(expected if stop=="normal" else b"")+(b"NN" if next_turn else b"")
    result["final_bytes"]=len(remainder)
    result["queue_matches"]=remainder==target
    result["text"]="CAPTION" in "".join(output)
    result["transcript"]="TRANSCRIPT" in "".join(output)
    return result


async def main():
    methods=list(receivers())
    rows=[]
    patterns=[(1,"one")]+[(n,mode)for n in (2,4,8)for mode in ("one","split")]
    for (n,group), size,kind,stop,follow in itertools.product(patterns,(2,960),("audio","mixed","transcript"),
                                                              ("normal","before_read","after_one"),(False,True)):
        payloads=[bytes([a+1])*size for a in range(n)]
        data_events=[event(payloads,kind)] if group=="one" else [
            event([p], kind if i==0 else "audio") for i,p in enumerate(payloads)]
        row=dict(parts=n,group=group,size=size,kind=kind,stop=stop,follow=follow)
        for name,receiver,output in methods:
            row[name]=await trial(receiver,output,data_events,b"".join(payloads),stop,follow)
        rows.append(row)
    assert len(rows)==252
    env=dict(python=platform.python_version(),os=platform.system(),google_genai=importlib.metadata.version("google-genai"))
    for k in PINS:
        print(k, "final queue matches",sum(r[k]["queue_matches"] for r in rows),
              "transcripts",sum(r[k]["transcript"] for r in rows),
              "mixed text",sum(r[k]["text"] for r in rows))
    print("Head read larger than reference:",sum(r["head"]["dequeued"]>r["reference"]["dequeued"] for r in rows))
    (HERE/"results.json").write_bytes(json.dumps(dict(env=env,rows=rows),separators=(",",":")).encode())


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be active")
    # Synthetic iterators never block. Drive the coroutine without an event
    # loop, avoiding even the Windows loopback socket pair used by asyncio.run.
    task=main()
    try:
        task.send(None)
    except StopIteration:
        pass
    else:
        task.close()
        raise RuntimeError("Unexpected asynchronous I/O")
