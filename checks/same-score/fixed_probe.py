"""Four synthetic questions on a loopback service. Run from the root of a gbench checkout."""
import hashlib
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

LAUNCH = r"""
import os,sys,runpy
from pathlib import Path
def offline(event,args):
    if event in ("socket.connect","socket.bind","socket.getaddrinfo"):
        host=args[0] if event=="socket.getaddrinfo" else args[1][0]
        if host not in ("localhost","127.0.0.1","::1",b"localhost",b"127.0.0.1"):
            raise RuntimeError("Loopback only")
sys.addaudithook(offline)
sys.path[:0] = sys.argv.pop(1).split(os.pathsep)
if os.name=="nt" and any(p.endswith("pywin32_system32") for p in sys.path):
    _deplibs=os.add_dll_directory(next(p for p in sys.path if p.endswith("pywin32_system32")))
import gbench
assert Path(gbench.__file__).resolve()==Path.cwd()/"gbench/__init__.py"
runpy.run_module("gbench",run_name="__main__",alter_sys=True)
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, v, status=200):
        raw=json.dumps(v).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        s=self.server
        s.fetches.append(self.path)
        if self.path=="/v1/models":
            self.reply({"object":"list","data":[{"id":s.alias,"object":"model","max_model_len":8192}]})
        else:
            self.reply({"error":"unused"},404)

    def do_POST(self):
        s=self.server
        if self.path=="/tokenize":
            self.rfile.read(int(self.headers["Content-Length"]))
            return self.reply({"count":3,"tokens":[1,2,3],"max_model_len":8192})
        if self.path!="/v1/chat/completions":
            s.other.append(self.path)
            return self.reply({"error":"unused"},404)
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert not body.get("stream")
        q=int(body["messages"][-1]["content"])
        s.sent.append((q,body["model"]))
        ans=100+q if s.correct else 0
        msg={"role":"assistant","content":f"The final answer is {ans}."}
        self.reply({"id":"chatcmpl-local","object":"chat.completion","model":s.alias,"created":123,
            "choices":[{"index":0,"message":msg,"finish_reason":"stop"}],
            "usage":{"prompt_tokens":3,"completion_tokens":7,"total_tokens":10}})


def sha(b):
    return hashlib.sha256(b).hexdigest()


def checked(f):
    return json.loads(f.read_bytes())


def selection(server, work, top, model, mode, correct, use):
    server.alias={"fixed":"shared","automatic":model.split("/")[-1],"exact":model}[mode]
    server.correct=correct
    server.fetches,server.sent,server.other=[],[],[]
    source=work/"bank.jsonl"
    flags=["--evals-only","--remote-endpoint",f"http://127.0.0.1:{server.server_address[1]}/v1",
        "--models",model,"--tokenizer","local-tokenizer","--eval-custom-jsonl",str(source),
        "--max-output-tokens","64","--eval-concurrency","2","--results-dir",str(top)]
    if mode=="fixed":
        flags+=["--served-model-id",server.alias]
    if use:
        flags+=["--skip-existing"]
    old={p:sha(p.read_bytes()) for p in top.glob("**/eval_custom_jsonl_*.json")}
    env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR","COMSPEC","PATH") if k in os.environ}
    env.update(HF_HUB_OFFLINE="1",HF_DATASETS_OFFLINE="1",TRANSFORMERS_OFFLINE="1",NO_PROXY="*",no_proxy="*",
               OPENBLAS_NUM_THREADS="1",PYTHONUTF8="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM="1",
               GIT_ALLOW_PROTOCOL="file",GBENCH_SANDBOX="required")
    for k in ("USERPROFILE","HOME","HF_HOME","XDG_CACHE_HOME","TMPDIR","TMP","TEMP","APPDATA","LOCALAPPDATA"):
        env[k]=str(work)
    paths=list(dict.fromkeys([str(Path.cwd())]+[p for p in sys.path if p and Path(p).is_dir()]))
    args=[sys.executable,"-I","-B","-S","-X","utf8","-c",LAUNCH,os.pathsep.join(paths),*flags]
    p=subprocess.run(args,cwd=Path.cwd(),env=env,timeout=145,capture_output=True)
    log=(p.stdout+p.stderr).decode("utf8","replace")
    try:
        assert p.returncode==0,p.returncode
        [result]=[f for f in top.glob("**/eval_custom_jsonl_*.json") if old.get(f)!=sha(f.read_bytes())]
        item=checked(result)
        meta=checked(result.parent/"metadata.json")
        [cond]=meta["conditions"]
        summary=checked(result.parent/"summary.json")
        assert item["status"]=="success" and item["served_model_id"]==server.alias
        assert len(item["sample_traces"])==4
        assert server.sent==[] or sorted(server.sent)==[(q,server.alias) for q in range(4)]
        assert cond["subject"]["model"]==model
        assert cond["scaffold"]["scaffold_id"]==item["scaffold_id"] and item["scaffold_id"]
        assert item["accuracy"] in [0.0,100.0]
        assert len(server.fetches)>0 and all(u=="/v1/models" for u in server.fetches)
        assert not server.other
        with (result.parent/"eval_summary.csv").open(encoding="utf-8-sig",newline="")as f:
            rows=[r for r in csv.DictReader(f) if r["Eval Suite"]=="CUSTOM_JSONL"]
        assert rows and all(float(r["Accuracy (%)"])==item["accuracy"] for r in rows)
        assert all(r["Model"]==item["model_short"] and int(r["Questions"])==4 for r in rows)
        assert summary["total_configurations"]==summary["successful_configurations"]==1
        stored=[]
        for i,trace in enumerate(sorted(item["sample_traces"],key=lambda s:s["global_idx"])):
            assert trace["global_idx"]==i and trace["messages"][-1]["content"]==str(i)
            assert not trace.get("scoring_excluded")
            stored.append(dict(idx=i,answer=trace["response_text"],right=trace["is_correct"]))
        assert sum(t["right"] for t in stored)==item["correct_answers"]
        return dict(items=stored,status=item["status"],model=model,alias=server.alias,
                    correct=correct,skip=use,calls=len(server.sent),
                    filename=result.name,declared=cond["subject"]["subject_id"],saved=item["subject_id"],
                    requests=sorted(q for q,_ in server.sent),reused="reused_from"in item,score=item["accuracy"],
                    stamps=[item["scaffold_id"],item["run_shape"]],csv=float(rows[0]["Accuracy (%)"]),
                    successful=summary["successful_configurations"],model_label=item["model_name"])
    except Exception:
        print("Unexpected CLI output, exit code",p.returncode,flush=True)
        raise


def scenarios():
    return [("fixed","alpha/small","beta/small"),("automatic","alpha/small","beta/small"),
            ("exact","alpha/small","beta/small"),("fixed","alpha/small","alpha/small"),
            ("automatic","beta/small","alpha/small"),("fixed","alpha/small","alpha/large")]


def test():
    data=[]
    with tempfile.TemporaryDirectory()as t,ThreadingHTTPServer(("127.0.0.1",0),Handler)as srv:
        work=Path(t)
        (work/"bank.jsonl").write_bytes(b"".join(json.dumps({"prompt":str(i),"gold":100+i,
                        "eval_type":"numeric"}).encode()+b"\n" for i in range(4)))
        th=threading.Thread(target=srv.serve_forever,daemon=True)
        th.start()
        try:
            for i,(mode,x,y) in enumerate(scenarios()):
                top=work/str(i)
                top.mkdir()
                first=selection(srv,work,top,x,mode,True,False)
                second=selection(srv,work,top,y,mode,False,True)
                direct=selection(srv,work,top,y,mode,False,False)
                a,b,c=[r.pop("stamps")for r in (first,second,direct)]
                assert b==c and a[0]==c[0]
                data.append(dict(mode=mode,first=first,cached=second,direct=direct,same_shape=a[1]==c[1]))
        finally:
            srv.shutdown()
            th.join(timeout=5)
    return dict(items=data,count=len(data),cli=sha(Path("gbench/cli.py").read_bytes()),
                runner=sha(Path("gbench/runners/evals.py").read_bytes()),probe=sha(Path(__file__).read_bytes()))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    result=test()
    with Path(sys.argv[1]).open("xb")as f:
        f.write(json.dumps(result,sort_keys=True,separators=(",",":")).encode()+b"\n")
