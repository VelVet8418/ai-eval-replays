"""Offline CPU generation for two pinned ONNX graphs. Only answer the supplied arithmetic fixtures."""
import hashlib
import json
import os
from pathlib import Path
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

PINS=[
 ("HuggingFaceTB/SmolLM-135M-Instruct","b5f4b394abe60fe0e4d666139e57bfce520302a9",
  "c701c2872308c5e6f33f1b4137258491d56161c9272bc36b0c3a0a9b5f3f11f4",
  "75668bda11eb0d5ece137b4eb3fb2ad679f847fd19846b726369a26d92f9f28e"),
 ("HuggingFaceTB/SmolLM2-135M-Instruct","12fd25f77366fa6b3b4b768ec3050bf629380bac",
  "a7c33f9ef85d06734cc9d1f943f7e2ba57c77e769df727f4d3e217d9f672b0cc",
  "4ec77d44f62efeb38d7e044a1db318f6a939438425312dfa333b8382dbad98df")]
TOKENIZER="9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c"
SYSTEM="You are a calculator. Give just the final integer, without punctuation or other text."
OPERANDS=[(2,5),(7,8),(12,9),(35,46),(108,17),(350,230),(2,3),(4,7),(9,8),(14,6),(21,13),(25,40)]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def bank():
    rows=[]
    for i,(a,b)in enumerate(OPERANDS):
        op="+" if i<6 else "*"
        msg=[dict(role="system",content=SYSTEM),dict(role="user",content=f"What is {a} {op} {b}?")]
        examples=[dict(role="user",content="What is 11 + 2?"),dict(role="assistant",content="13"),
                  dict(role="user",content="What is 5 * 9?"),dict(role="assistant",content="45")]
        msg=msg[:1]+examples+msg[1:]
        rows.append(dict(messages=msg,gold=str(a+b if i<6 else a*b),eval_type="exact"))
    return rows


class Model:
    def __init__(self,base,index,threads=2):
        model,revision,weights,config=PINS[index]
        path=Path(base)/revision
        assert sha(path/"tokenizer.json")==TOKENIZER and sha(path/"tokenizer_config.json")==config
        source=path/"model_int8.onnx"
        assert sha(source)==weights
        self.tokenizer=Tokenizer.from_file(str(path/"tokenizer.json"))
        self.eos=self.tokenizer.token_to_id("<|im_end|>")
        assert self.eos==2
        self.tag=revision
        self.index=index
        options=ort.SessionOptions()
        options.intra_op_num_threads=threads
        options.inter_op_num_threads=1
        options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        self.net=ort.InferenceSession(str(source),sess_options=options,providers=["CPUExecutionProvider"])
        assert self.net.get_providers()==["CPUExecutionProvider"]
        self.keys=[v.name for v in self.net.get_inputs()[3:]]
        assert len(self.keys)==60
        assert [v.name for v in self.net.get_outputs()[1:]]==[k.replace("past_key_values","present") for k in self.keys]

    def encode(self,msg):
        # Both model cards specify the same format when an explicit system turn is present.
        assert msg and msg[0]["role"]=="system"
        prompt="".join("<|im_start|>"+r["role"]+"\n"+r["content"]+"<|im_end|>\n"for r in msg)
        return self.tokenizer.encode(prompt+"<|im_start|>assistant\n",add_special_tokens=False).ids

    def generate(self,prompt,limit):
        assert len(prompt)+limit<=2048 and 0<limit<=64
        past=[np.empty((1,3,0,64),dtype=np.float32)for _ in self.keys]
        start=0
        current=prompt
        generated=[]
        for _ in range(limit):
            stop=start+len(current)
            inputs={"input_ids":np.asarray([current],dtype=np.int64),
                    "attention_mask":np.ones((1,stop),dtype=np.int64),
                    "position_ids":np.arange(start,stop,dtype=np.int64)[None,:],**dict(zip(self.keys,past))}
            logits,*past=self.net.run(None,inputs)
            assert np.isfinite(logits[0,-1]).all() and past[0].shape[2]==stop
            tok=int(np.argmax(logits[0,-1]))
            generated.append(tok)
            if tok==self.eos:
                break
            current=[tok]
            start=stop
        answer=self.tokenizer.decode(generated,skip_special_tokens=True)
        return dict(tokens=generated,text=answer,finish="stop"if generated[-1]==self.eos else "length")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self,obj,status=200):
        b=json.dumps(obj,separators=(",",":")).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        s=self.server
        if self.path!="/v1/models":
            return self.send({},404)
        s.listed+=1
        self.send({"object":"list","data":[{"id":s.alias,"object":"model","max_model_len":2048}]})

    def do_POST(self):
        s=self.server
        if self.path not in ("/v1/chat/completions","/tokenize"):
            return self.send({},404)
        try:
            length=int(self.headers["Content-Length"])
            if not 0<length<12000:
                return self.send({},400)
            o=json.loads(self.rfile.read(length))
            model=s.model
            if self.path=="/tokenize":
                if "messages" in o:
                    ids=model.encode(o["messages"])
                else:
                    ids=model.tokenizer.encode(o["prompt"],add_special_tokens=False).ids
                s.counted+=1
                return self.send(dict(count=len(ids),tokens=ids,max_model_len=2048))
            assert o["model"]==s.alias and not o.get("stream")
            rows=bank()
            idx=[row["messages"] for row in rows].index(o["messages"])
            limit=o.get("max_tokens",o.get("max_completion_tokens"))
            assert limit==32 and o.get("temperature",0)==0
            ids=model.encode(o["messages"])
            with s.lock:
                gen=model.generate(ids,limit)
                s.answered.append(dict(idx=idx,model=model.index,prompt=ids,**gen))
            msg=dict(role="assistant",content=gen["text"])
            self.send(dict(id=f"chatcmpl-{idx}",object="chat.completion",created=1,model=s.alias,
                choices=[dict(index=0,message=msg,finish_reason=gen["finish"])],
                usage=dict(prompt_tokens=len(ids),completion_tokens=len(gen["tokens"]),total_tokens=len(ids)+len(gen["tokens"]))))
        except Exception as e:
            s.errors.append([type(e).__name__,str(e)[:150],self.path,list(o) if "o" in locals() else []])
            self.send({"error":"fixture mismatch"},400)
