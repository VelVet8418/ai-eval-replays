"""Replay the published SDK and unmodified, Git-verified source snapshots with offline mock clients."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os, subprocess, json, tempfile, hashlib, zipfile, sys, io, urllib.request
D=Path(__file__).resolve().parent
def read(p):return json.loads((D/p).read_bytes())
def blob(b):return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def run(name):
    env={k:v for k,v in os.environ.items() if k.upper() in ('PATH','SYSTEMROOT','WINDIR','TEMP','TMP','COMSPEC','PATHEXT')}
    with tempfile.TemporaryDirectory() as td:
        env.update(HOME=td,USERPROFILE=td,OPENAI_AGENTS_DISABLE_TRACING='1')
        cmd=['node','probe.mjs']
        if name!='npm':
            spec=read('sources.json')[name]
            sha=spec['rev']
            assert len(sha)==40 and all(c in '0123456789abcdef' for c in sha)
            cache=D/(name+'.zip')
            if cache.exists():data=cache.read_bytes()
            elif '--fetch' in sys.argv:
                with urllib.request.urlopen('https://codeload.github.com/openai/openai-agents-js/zip/'+sha,timeout=110) as stream:
                    data=stream.read(50_000_000)
            else:raise SystemExit('Provide '+cache.name+' or pass --fetch for the pinned public sources.')
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                prefix='' if 'packages/agents-core/package.json' in z.namelist() else 'openai-agents-js-'+sha+'/'
                files={}
                for p,h in spec['files'].items():
                    b=z.read(prefix+p)
                    assert blob(b)==h,p
                    files[p]=b.decode()
                if not cache.exists():
                    with zipfile.ZipFile(cache,'x',compression=zipfile.ZIP_DEFLATED) as small:
                        for p,s in files.items():small.writestr(p,s.encode())
            loc=Path(td)/'inputs.json'
            loc.write_text(json.dumps(files),encoding='utf8')
            cmd=['node','launch.mjs',str(loc)]
        if '--limited-memory' in sys.argv:
            cmd[1:1]=['--max-old-space-size=768','--disable-wasm-trap-handler']
        p=subprocess.run(cmd,cwd=D,capture_output=True,env=env,timeout=300)
        if p.returncode:raise RuntimeError(name+' '+p.stderr.decode('utf8','replace')[-1300:])
        obj=json.loads(p.stdout)
        assert len(obj['rows'])==30 and obj['connections']==0
        if name!='npm':obj.update(source=sha,files=len(files))
        dest=D/('records.json' if name=='npm' else name+'-records.json')
        if dest.exists():assert obj==read(dest),name
        elif '--record' in sys.argv:dest.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8',newline='\n')
        else:raise RuntimeError('Expected records missing')
        print(name,[(r['path'],r['aggregate'][-1],r['referenceTotal']) for r in obj['rows'] if r['kind']=='omitted'],flush=True)
        return obj
if __name__=='__main__':
    if not __debug__:raise SystemExit('Run with Python assertions enabled.')
    with ThreadPoolExecutor(1 if '--serial' in sys.argv else 2) as pool:
        list(pool.map(run,['npm',*read('sources.json')]))
