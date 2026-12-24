"""Run the pinned tests in fresh local snapshots, recording only selected counters."""
from pathlib import Path
import sys,shutil,os,platform,time,json,tempfile,subprocess,hashlib,zipfile,re
D=Path(__file__).resolve().parent
WINDOWS=os.name=='nt'
TITLE='test_stress_point_end_to_end_against_the_stub'
# Use a Python environment containing gbench's test dependencies.
EXE=Path(sys.executable)
ARCHIVE=Path(sys.argv[1]).resolve()
PATHS=[Path(s).resolve() for s in sys.path if s and Path(s).is_dir() and Path(s).name in ('site-packages','dist-packages')]
assert PATHS, "Run with -I -B in a prepared environment and leave site packages enabled."
LAUNCH="""import sys,os
def restrict(event, args):
    if event in {"socket.connect","socket.bind","socket.getaddrinfo"}:
        host=args[0] if event=="socket.getaddrinfo" else args[1][0]
        if host not in ("127.0.0.1","localhost","::1",b"127.0.0.1",b"localhost"):
            raise RuntimeError("Offline tests")
sys.addaudithook(restrict)
sys.path[:0]=[os.getcwd()]+sys.argv[1].split(os.pathsep)
import pytest, numpy, aiohttp, gbench
from pathlib import Path
assert Path.cwd() in Path(gbench.__file__).resolve().parents
print('PACKAGES',sys.version.split()[0],pytest.__version__,numpy.__version__,aiohttp.__version__)
raise SystemExit(pytest.main(sys.argv[2:]))"""
def env_for(place):
    env={k:os.environ[k]for k in (("SYSTEMROOT","WINDIR","COMSPEC") if WINDOWS else ("LANG",)) if k in os.environ}
    for key in ("USERPROFILE","HOME","TMP","TEMP","TMPDIR","LOCALAPPDATA","APPDATA","XDG_CACHE_HOME","HF_HOME"):env[key]=str(place)
    gitbin=str(Path(shutil.which('git')).parent)
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",HF_HUB_OFFLINE="1",GBENCH_SANDBOX="required",NO_PROXY="*",no_proxy="*",
        PATH=gitbin+';'+str(Path(os.environ['SYSTEMROOT'])/'System32') if WINDOWS else '/usr/bin:/bin',
        GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM="1",GIT_TERMINAL_PROMPT="0",GIT_ALLOW_PROTOCOL="file",
        OPENBLAS_NUM_THREADS="1",PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",
        PYTHONPATH=os.pathsep.join(str(p)for p in PATHS))
    return env
def alter(p,a,b):
    raw=p.read_text(encoding='utf8')
    assert raw.count(a)==1,(p,a)
    p.write_text(raw.replace(a,b),encoding='utf8',newline='\n')
def instrument(s,t):
    alter(s,'        self.requests_seen = 0','        self.delays_ns = []\n        self.requests_seen = 0')
    alter(s,'                    await asyncio.sleep(gap_s)','''                    started = time.perf_counter_ns()
                    await asyncio.sleep(gap_s)
                    self.delays_ns.append(time.perf_counter_ns() - started)''')
    mark='    assert m["completed"] == 300 and m["failed"] == 0'
    alter(t,mark,'''    print("CLOCKDATA", json.dumps({"delay_ns": stub.delays_ns, "spec": spec,
          "metric": {k:m[k] for k in ("completed","failed","sent_n","p99_itl_ms","p99_itl_per_token_ms",
                    "p99_itl_server_bucket","p99_itl_server_ms","tokens_per_engine_step","itl_gate_outcome")}}))
'''+mark)
def setup(where):
    with zipfile.ZipFile(ARCHIVE) as z:
        parts=sorted((n,hashlib.sha256(z.read(n)).hexdigest()) for n in z.namelist() if not n.endswith('/'))
        assert hashlib.sha256(json.dumps(parts,separators=(',',':')).encode()).hexdigest()=="884cb0867b20d6f216102ec51ce580e27f3501aea3489069be48fa66abf1fb9c"
        assert all(where in (where/n).resolve().parents for n in z.namelist())
        z.extractall(where)
    assert (where/'conftest.py').is_file()
    assert hashlib.sha256((where/'tests/test_perf_stubs.py').read_bytes()).hexdigest()=='ac8f84313d61dfd8e57aef3bfc726213b753b9f1db494d5a5a4f9177bf32a218'
    assert hashlib.sha256((where/'tests/perf_http_stub.py').read_bytes()).hexdigest()=='a647cfef4254fe2974ef7faf4dd83811d886c5d0599dc10247211611b4df75df'
def run_all(schedule,output,mode):
    metrics=[]
    with tempfile.TemporaryDirectory(prefix='itm24-') as tmp:
        wd=Path(tmp).resolve()
        setup(wd)
        t=wd/'tests/test_perf_stubs.py';s=wd/'tests/perf_http_stub.py'
        originals={x:x.read_bytes() for x in [s,t,wd/'gbench/analysis/perf_method.py',wd/'tests/test_perf_method.py',wd/'gbench/runners/stress.py']}
        # Restore every file this experiment can change. There is no user checkout here.
        for i,key in enumerate(schedule):
            for file,b in originals.items():file.write_bytes(b)
            with tempfile.TemporaryDirectory(prefix='itm-home-')as home:
                env=env_for(home)
                for suffix in ('itl','stub-clock'):
                    if suffix in key:
                        subprocess.run(['git','apply','--no-index',str(D/'stub-clock.patch' if suffix=='stub-clock' else D.parent/'itl/gbench-itl.patch')],cwd=wd,env=env,check=True)
                tests=['tests/test_perf_stubs.py::'+TITLE+'['+str('spec' in key)+']']
                if mode=='trace':instrument(s,t)
                if mode=='paired':
                    assert 'stub-clock' in key
                    instrument(s,t)
                    alter(t,'    print("CLOCKDATA", json.dumps({"delay_ns": stub.delays_ns, "spec": spec,','''    rows = per_token.call_args.args[0]
    assert all(len(rec["itls"]) == len(rec["itl_pieces"]) == 8 for rec in rows)
    assert all(piece == "tok " * 4 for rec in rows for piece in rec["itl_pieces"])
    print("CLOCKDATA", json.dumps({"client_ms": [rec["itls"] for rec in rows],
          "delay_ns": stub.delays_ns, "spec": spec,''')
                if mode=='complete':tests=['tests/test_perf_stubs.py']
                if mode=='extended':tests=['tests/test_perf_load.py','tests/test_perf_payload.py','tests/test_perf_sweep.py','tests/test_perf_stubs.py']
                if mode=='mutation':
                    if 'divisor' in key:
                        alter(wd/'gbench/analysis/perf_method.py','out.extend([float(g) / n] * n)','out.extend([float(g) / (n + 1)] * n)')
                    elif 'bucket' in key:
                        alter(s,'self._observe_itl(gap_s / steps)','self._observe_itl(gap_s / steps * 0.25)')
                    elif 'zero' in key:
                        alter(wd/'gbench/runners/stress.py','            gaps = r.get("itls")','            r["itls"] = [0.0] * len(r["itls"])\n            gaps = r.get("itls")')
                    elif 'drop' in key:
                        alter(wd/'gbench/runners/stress.py','            gaps = r.get("itls")','            r["itls"] = r["itls"][:-1]\n            r["itl_pieces"] = r["itl_pieces"][:-1]\n            gaps = r.get("itls")')
                    else:raise ValueError(key)
                cmd=[str(EXE),'-I','-B','-S','-X','utf8','-c',LAUNCH,os.pathsep.join(str(x) for x in PATHS),'-q','-s','-rs','-p','no:cacheprovider','-p','pytest_asyncio.plugin','-o','asyncio_default_fixture_loop_scope=function','--tb=short','--disable-warnings',*tests]
                start=time.monotonic()
                p=subprocess.run(cmd,cwd=wd,env=env,timeout=600,capture_output=True)
                elapsed=round(time.monotonic()-start,3)
                raw=(p.stdout+b'\n'+p.stderr).decode('utf8','replace').replace(str(wd),'~').replace(home,'~')
                m=re.findall(r'CLOCKDATA (.*)',raw)
                n=re.search(r'PACKAGES ([\d.\w+ -]+)',raw)
                summary=re.findall(r'(?m)^(?:\d+ (?:failed|passed|skipped|error).*?) in [\d.]+s',raw)
                fail=[line.strip()[:200] for line in raw.splitlines()if line.startswith(('E   ', 'tests/test_perf_stubs.py:',r'tests\test_perf_stubs.py:'))][:7]
                if not n or not summary or (mode in ('trace','paired') and len(m)!=1):
                    raise RuntimeError([key,(raw.replace(str(Path.home()),'~')[-1350:])])
                row=dict(key=key,wall=elapsed,packages=n.group(1),exit=p.returncode,summary=summary[-1],details=fail)
                if m:row.update(json.loads(m[0]))
                metrics.append(row)
                output.write_text(json.dumps(metrics,separators=(',',':'),ensure_ascii=True)+'\n',encoding='utf8',newline='\n')
                print(platform.system(),key,row.get('metric',{}).get('p99_itl_per_token_ms'),row['summary'],elapsed,flush=True)
    return metrics

SCHEDULES = {
    "trace": ["base","stub-clock","itl+stub-clock","itl","itl","itl+stub-clock","stub-clock","base",
              "stub-clock+spec","itl+stub-clock+spec"],
    "paired": ["stub-clock","itl+stub-clock","itl+stub-clock+spec","stub-clock+spec"],
    "extended": ["stub-clock","itl+stub-clock"],
    "mutation": ["stub-clock+divisor","stub-clock+bucket","stub-clock+zero","stub-clock+drop"],
}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Keep assertions enabled.")
    mode = sys.argv[2]
    output = Path(sys.argv[3]).resolve()
    if output.exists():
        raise FileExistsError(output)
    rows = run_all(SCHEDULES[mode], output, mode)
    if mode == "mutation":
        assert all(r["exit"] == 1 and "1 failed" in r["summary"] for r in rows)
    else:
        assert all(r["exit"] == 0 for r in rows if "stub-clock" in r["key"])
