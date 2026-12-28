"""Run gbench in fresh processes. No outbound network or student data."""
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile
import threading
import time

if not __debug__:
    raise RuntimeError("Use normal Python assertions")
helpers=runpy.run_path(str(Path(__file__).with_name("mini_numeric_server.py")))
Model,Handler,bank,sha=[helpers[k]for k in ("Model","Handler","bank","sha")]
NAMES=["smol-v1/mini","smol-v2/mini"]

START=r"""
import sys,runpy,os
from pathlib import Path
def loopback(event,args):
    if event in ("socket.connect","socket.bind","socket.getaddrinfo"):
        host=args[0]if event=="socket.getaddrinfo"else args[1][0]
        if host not in ("127.0.0.1","localhost","::1",b"127.0.0.1",b"localhost"):
            raise RuntimeError("Local inference only")
sys.addaudithook(loopback)
paths = sys.argv.pop(1).split(os.pathsep)
sys.path[:0] = [os.getcwd(), *paths]
if any(p.endswith("pywin32_system32") for p in paths):
    _deplibs = os.add_dll_directory(next(p for p in paths if p.endswith("pywin32_system32")))
import gbench
assert Path(gbench.__file__).resolve()==Path.cwd()/"gbench/__init__.py"
runpy.run_module("gbench",run_name="__main__",alter_sys=True)
"""


def measure(server,python,where,root,models,active,mode,use):
    server.alias={"fixed":"shared","automatic":"mini","exact":NAMES[active]}[mode]
    server.answered=[]
    server.errors=[]
    server.listed=server.counted=0
    server.model=None
    server.model=models[active]
    file=where/"bank.jsonl"
    args=["--evals-only","--remote-endpoint",f"http://127.0.0.1:{server.server_port}/v1",
          "--models",NAMES[active],"--tokenizer","local-tokenizer","--eval-custom-jsonl",file,
          "--max-output-tokens","32","--eval-concurrency","1","--temperature","0","--results-dir",root]
    if mode=="fixed":
        args+=["--served-model-id",server.alias]
    if use:
        args+=["--skip-existing"]
    prev={p:sha(p) for p in root.glob("**/eval_custom_jsonl_*.json")}
    env={k:os.environ[k] for k in ("PATH","WINDIR","SYSTEMROOT","COMSPEC") if k in os.environ}
    for k in ("HOME","TMPDIR","TMP","TEMP","USERPROFILE","HF_HOME","XDG_CACHE_HOME","APPDATA","LOCALAPPDATA"):
        env[k]=str(where)
    env.update(HF_HUB_OFFLINE="1",HF_DATASETS_OFFLINE="1",TRANSFORMERS_OFFLINE="1",GBENCH_SANDBOX="required",
               PYTHONUTF8="1",OPENBLAS_NUM_THREADS="1",NO_PROXY="*",no_proxy="*",GIT_ALLOW_PROTOCOL="file",
               GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM="1")
    cmd=[python,"-I","-B","-X","utf8","-c",START]
    if os.environ.get("GBENCH_EXTRA_SITES"):
        cmd.insert(-2, "-S")
    cmd += [os.environ.get("GBENCH_EXTRA_SITES", ""), *args]
    p=subprocess.run(cmd,env=env,timeout=255,capture_output=True)
    if p.returncode or server.errors:
        print("error",p.returncode,server.errors[:1],(p.stdout+p.stderr).decode("utf8","replace")[-800:])
        raise RuntimeError("CLI failed")
    path,=[f for f in root.glob("**/eval_custom_jsonl_*.json") if prev.get(f)!=sha(f)]
    get=lambda f:json.loads(f.read_bytes())
    meta,=get(path.parent/"metadata.json")["conditions"]
    obj=get(path)
    count=get(path.parent/"summary.json")["successful_configurations"]
    taken="reused_from"in obj
    assert server.listed and len(server.answered)==(0 if taken else len(bank()))
    assert obj["status"]in ("success","completed_with_errors") and count==1
    assert obj["served_model_id"]==server.alias and meta["subject"]["model"]==NAMES[active]
    assert meta["scaffold"]["scaffold_id"]==obj["scaffold_id"] and obj["scaffold_id"]
    traces=sorted(obj["sample_traces"],key=lambda t:t["global_idx"])
    assert len(traces)==len(bank()) and not obj.get("failed_requests")
    with path.with_name("eval_summary.csv").open(encoding="utf-8-sig",newline="")as f:
        rows=[r for r in csv.DictReader(f)if r["Eval Suite"]=="CUSTOM_JSONL"]
    assert rows and all(float(r["Accuracy (%)"])==obj["accuracy"] for r in rows)
    assert all(int(r["Questions"])==len(bank())and r["Model"]=="mini" for r in rows)
    observations=sorted(server.answered,key=lambda x:x["idx"])
    compact=[]
    for k,t in enumerate(traces):
        assert t["global_idx"]==k and not t.get("scoring_excluded")
        if not taken:
            q=observations[k]
            assert q["idx"]==k and q["model"]==active
            assert q["text"].strip()==t["response_text"].strip()
        compact.append(dict(idx=k,answer=t["response_text"],right=t["is_correct"]))
    print(active,mode,use,taken,len(observations),obj["correct_answers"],obj["status"],flush=True)
    return dict(model=active,name=NAMES[active],alias=server.alias,skip=use,hit=taken,calls=len(observations),
                status=obj["status"],saved=obj["subject_id"],declared=meta["subject"]["subject_id"],
                csv=float(rows[0]["Accuracy (%)"]),score=obj["accuracy"],right=obj["correct_answers"],
                items=compact,inference=observations,shape=obj["run_shape"],scaffold=obj["scaffold_id"])


def study(python,where,trial,threads):
    from http.server import ThreadingHTTPServer
    import onnxruntime as ort
    import tokenizers
    import numpy as np
    # Bound peak memory by keeping one graph at a time on the desktop.
    class Pair:
        loaded = None
        def __getitem__(self, index):
            if self.loaded is None or self.loaded.index != index:
                self.loaded = None
                self.loaded = Model(where, index, threads)
            return self.loaded
    models=Pair()
    rows=[]
    with tempfile.TemporaryDirectory()as td,ThreadingHTTPServer(("127.0.0.1",0),Handler)as srv:
        at=Path(td)
        path=at/"bank.jsonl"
        path.write_bytes(b"".join(json.dumps(r,separators=(",",":")).encode()+b"\n"for r in bank()))
        srv.lock=threading.Lock()
        worker=threading.Thread(target=srv.serve_forever,daemon=True)
        worker.start()
        groups=[("fixed",0,1),("automatic",0,1),("fixed",1,0),("fixed",0,0),("automatic",1,1),("exact",0,1)]
        try:
            for i,(mode,a,b) in enumerate(groups[:1] if trial else groups):
                root=at/str(i)
                root.mkdir()
                r=[measure(srv,python,at,root,models,x,mode,reuse)for x,reuse in [(a,False),(b,True),(b,False)]]
                shape=[v.pop("shape")for v in r]
                scaffold=[v.pop("scaffold")for v in r]
                assert len(set(scaffold))==1 and shape[1]==shape[2]
                rows.append(dict(mode=mode,same_shape=shape[0]==shape[2],first=r[0],cached=r[1],fresh=r[2]))
        finally:
            srv.shutdown()
            worker.join(5)
        return dict(count=len(rows),groups=rows,bank=bank(),bank_sha=sha(path),models=helpers["PINS"],
                    runtime=dict(host=platform.system(),arch=platform.machine(),python=platform.python_version(),
                    ort=ort.__version__,numpy=np.__version__,tokenizers=tokenizers.__version__,threads=threads,
                    provider=models.loaded.net.get_providers()),inputs={Path(p).name:sha(p)for p in
                     ("gbench/cli.py","gbench/runners/evals.py","gbench/runners/eval_suites/custom_jsonl.py",
                      __file__,Path(__file__).with_name("mini_numeric_server.py"))})


if __name__=="__main__":
    out,python,where,scope,threads=sys.argv[1:]
    data=study(python,where,scope=="trial",int(threads))
    with Path(out).open("xb")as f:
        f.write(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
