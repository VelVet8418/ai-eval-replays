"""Offline Response.process_chunk composition check for XAI Python SDK #279 and #286."""
import ast
import hashlib
from importlib.metadata import version
import inspect
import itertools
import json
import os
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parent
for key in list(os.environ):
    if key.upper() not in {"SYSTEMROOT", "WINDIR", "COMSPEC", "PROCESSOR_ARCHITECTURE", "TMP", "TEMP", "TMPDIR"}:
        del os.environ[key]


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
        raise RuntimeError(event)


sys.addaudithook(offline)
from xai_sdk import chat
from xai_sdk.proto import chat_pb2 as pb


def pin(text, digest):
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError("Reviewed code differs from expected snapshot")
    return text


def implementations():
    source = inspect.getsource(chat)
    keys = {"_ResponseProtoDecorator": {"__init__", "_sync_buffers_to_proto", "proto", "process_chunk"},
            "Response": {"__init__", "_get_output", "content", "role", "logprobs"}}
    methods = {t.name+"."+f.name:ast.get_source_segment(source,f)
               for t in ast.parse(source).body if isinstance(t,ast.ClassDef) and t.name in keys
               for f in t.body if isinstance(f,ast.FunctionDef) and f.name in keys[t.name]}
    base = pin(methods.pop("_ResponseProtoDecorator.process_chunk"),
               "f0e3d3902ff832ce2478049762a7edf7b052fbcd67a38a0b2b6fb0c86f6c1bd6")
    pin(json.dumps(methods,sort_keys=True),"a227e9393009e37735c66b031a13f2caaae46b63f24bc6b0ffeeec55ff529ccc")
    scores = pin((ROOT/"method-279.txt").read_text("utf8"),
                 "ab15c99d9c8a785c3d7b6ee1b994275799317f53308c0eba6c05dc24acbbe1c1")
    role = pin((ROOT/"method-286.txt").read_text("utf8"),
               "d025ddc7e6c51c85c2da10e2ed377d0ec604616fea51df6754202264630f5f09")
    if not scores.startswith(base):
        raise ValueError("Unexpected append")
    both = pin(role+scores[len(base):],"7746c619170176ebe9b37744a70cfd7be30c5cebd4a51e9802f138100b839bf1")
    result = {"base":chat.Response}
    for label,body in (("279",scores),("286",role),("combined",both)):
        scope = {"chat_pb2":pb}
        exec(compile(body, "<reviewed process_chunk>", "exec"), scope)
        result[label] = type("Replay_"+label,(chat.Response,),{"process_chunk":scope["process_chunk"]})
    return result


def synthetic(index, token, seq, role, scored):
    delta = pb.Delta(content=token)
    if role:
        delta.role = pb.ROLE_ASSISTANT
    output = pb.CompletionOutputChunk(index=index,delta=delta)
    if scored:
        alt = f"alt{seq}"
        score = pb.LogProb(token=token, logprob=-seq-0.25, bytes=token.encode(),
                           top_logprobs=[pb.TopLogProb(token=alt, logprob=-seq-1.25, bytes=alt.encode())])
        output.logprobs.content.append(score)
    return pb.GetChatCompletionChunk(outputs=[output])


def replay():
    variants = implementations()
    for index, view, text, roles, scores in itertools.product((0,2), ("fixed","auto"), ("abc","数据🧪"),range(4),range(8)):
        streams = {k:cls(pb.GetChatCompletionResponse(),index if view=="fixed" else None)
                   for k,cls in variants.items()}
        expected = pb.LogProbs()
        for pos,token in enumerate(text):
            keep = pos == 0 or bool(roles & (1 << (pos-1)))
            chunk = synthetic(index,token,pos,keep,bool(scores & (1 << pos)))
            original = chunk.SerializeToString(deterministic=True)
            expected.content.extend(chunk.outputs[0].logprobs.content)
            row = dict(index=index,view=view,text=text,role_mask=roles,score_mask=scores,prefix=pos+1,
                       expected_tokens=len(expected.content))
            for key,stream in streams.items():
                stream.process_chunk(chunk)
                # Public reads happen before the direct protobuf inspection.
                tokens = stream.logprobs
                visible = stream.content
                role = stream.role
                raw = stream.proto.outputs[index]
                assert raw.index==index and raw.message.content==text[:pos+1]
                assert all(not o.message.content and not o.logprobs.content for o in stream.proto.outputs[:index])
                assert original==chunk.SerializeToString(deterministic=True)
                assert tokens==stream.logprobs and visible==stream.content and role==stream.role
                assert raw.logprobs == (expected if key in ("279","combined") else pb.LogProbs())
                assert tokens==expected or not tokens.content
                assert visible==text[:pos+1] or visible==""
                assert role in ("ROLE_ASSISTANT","INVALID_ROLE")
                row[key] = [role=="ROLE_ASSISTANT",visible==text[:pos+1],len(tokens.content),len(raw.logprobs.content)]
            yield row


def count(rows, key):
    passes = []
    for row in rows:
        assistant, text, n, raw = row[key]
        passes.append(assistant and text and n == raw == row["expected_tokens"])
    return {"prefixes":sum(passes), "final":sum(passes[2::3]),
            "streams":sum(all(passes[i:i+3]) for i in range(0,len(passes),3))}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be active")
    rows = list(replay())
    summary = {k:count(rows,k) for k in ("base","279","286","combined")}
    assert len(rows)==768 and summary["combined"]["prefixes"]==768
    print(summary)
    print("279 scored prefixes hidden",sum(r["279"][3]>0 and r["279"][2]==0 for r in rows))
    report = dict(python=platform.python_version(), system=platform.system(), xai_sdk=version("xai-sdk"),
                  protobuf=version("protobuf"))
    (ROOT/"results.json").write_bytes(json.dumps(dict(env=report,summary=summary,rows=rows),
                                                separators=(",",":"),ensure_ascii=False).encode())
