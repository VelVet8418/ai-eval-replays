"""Replay original and revised CLI behavior in a disposable directory. See README.md."""
import hashlib
import asyncio, contextlib, io, json, os, platform, shutil, subprocess, sys, tempfile, wave
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
FILE="quickstarts/Get_started_LiveTranslate.py"
REF="3c8f9769f55612be1e42df947656412570511fb1"
PATCH=HERE/'submitted.patch'
def dependencies(fault=""):
    if fault: print("injected",fault)
    streams=[]
    async def send_realtime_input(audio):
        if fault=="send":
            print('inject first send failure',flush=True)
            raise RuntimeError('offline send failure')
        streams.append(audio.data)
    async def receive():
        if fault=="receive":raise RuntimeError("offline receive failure")
        if False:yield
        await asyncio.Event().wait()
    @contextlib.asynccontextmanager
    async def connect(**kwargs):
        if fault=="connect":raise RuntimeError("offline connection failure")
        yield NS(send_realtime_input=send_realtime_input,receive=receive)
    api=NS(Client=lambda **kw:NS(aio=NS(live=NS(connect=connect))),types=NS(
        Blob=NS,Modality=NS(AUDIO="AUDIO"),LiveConnectConfig=NS,TranslationConfig=NS,AudioTranscriptionConfig=NS))
    audio=NS(paInt16=8,PyAudio=lambda:NS(open=lambda **kw:NS(
        write=lambda data:None,stop_stream=lambda:None,close=lambda:None),terminate=lambda:None))
    sys.modules.update({'google':NS(genai=api),'google.genai':api,'pyaudio':audio})
    return streams
def worker(path,media,fault):
    sent=dependencies(fault)
    sys.argv=[str(path),'--url',str(media)]
    try:
        exec(compile(path.read_bytes(),FILE,'exec'),{'__name__':'__main__'})
    finally:
        print('offline bytes',sum(map(len,sent)))
def check_cli(pair):
    path,media,fault=pair
    try:
        r=subprocess.run([sys.executable,'-B','-I','-u','-X','utf8',__file__,'--worker',str(path),str(media),fault],
                         capture_output=True,timeout=15 if fault=='send' else 70)
    except subprocess.TimeoutExpired as exc:
        assert path.name=='old.py' and fault=='send' and b'inject first send failure' in (exc.stdout or b''),exc
        return dict(name='send',timeout_seconds=15,passed=False,first_send_failed=True,finished=b'Audio stream finished.' in exc.stdout)
    log=(r.stdout+r.stderr).decode('utf8','replace')
    assert 'offline bytes' in log,log[-600:]
    good=media.suffix=='.wav'
    done='[Info] Audio stream finished.' in log
    named='[Error] ffmpeg exited with status' in log
    sent=int(log.split('offline bytes ')[1].splitlines()[0])
    passed=((done and r.returncode==0 and sent==3840) if good else
            (not done and r.returncode==1 and named and sent==0))
    session_error="[Error] Live session error:" in log
    if fault=='receive' and path.name!='old.py':
        passed=r.returncode==1 and session_error and "Receiving loop encountered error: offline receive failure" in log
    elif fault=='receive':
        passed=r.returncode==0 and "Receiving loop encountered error: offline receive failure" in log and done and sent==3840
    elif fault:
        passed=r.returncode==(0 if path.name=='old.py' else 1) and session_error and not named and sent==0
    assert 'Traceback' not in log,log[-800:]
    return dict(name=fault or media.stem,session_error=session_error,exit=r.returncode,finished=done,ffmpeg_cause=named,pcm_bytes=sent,passed=passed)
async def other_tests(path,probe_stress):
    dependencies()
    module={'__name__':'example'}
    exec(compile(path.read_bytes(),FILE,'exec'),module)
    stream=module['stream_audio_url']
    tests=[]
    for status in (0,7):
        class Later:
            def __init__(self):
                self.returncode=None; self.stdout=self; self.signal=False
            async def read(self,n):return b''
            async def wait(self):
                await asyncio.sleep(.01)
                if self.returncode is None:self.returncode=status
                return self.returncode
            def terminate(self):self.signal=True;self.returncode=-15
            def kill(self):self.signal=True;self.returncode=-9
            async def communicate(self):await self.wait()
        fake=Later(); log=io.StringIO(); error=None
        async def start(*a,**kw):return fake
        with patch.object(asyncio,'create_subprocess_exec',start),contextlib.redirect_stdout(log):
            try:error=await asyncio.wait_for(stream('offline',asyncio.Queue()),3)
            except RuntimeError as exc:error=str(exc)
        done='Audio stream finished.' in log.getvalue()
        tests.append(dict(name=f'EOF before exit {status}',signalled=fake.signal,finished=done,stream_status=error,
                          passed=not fake.signal and done==(status==0) and error==status))
    if probe_stress:
        class Gone:
            returncode=None
            def __init__(self):
                self.stdout=self
                self.drained=False
            async def read(self,n):
                raise asyncio.CancelledError
            def kill(self):
                self.returncode=7
                raise ProcessLookupError()
            async def communicate(self):
                self.drained=True
        gone=Gone()
        async def already_exited(*a,**kw):return gone
        cancelled=False
        with patch.object(asyncio,'create_subprocess_exec',already_exited),contextlib.redirect_stdout(io.StringIO()):
            try:await stream('offline',asyncio.Queue())
            except asyncio.CancelledError:cancelled=True
        tests.append(dict(name='cancel already exited',cancelled=cancelled,drained=gone.drained,passed=cancelled and gone.drained))
    original=asyncio.create_subprocess_exec
    for n in ([3200,1024*1024] if probe_stress else [3200]):
        ready=asyncio.Event();procs=[];log=io.StringIO()
        class Parked:
            async def put(self,_):ready.set();await asyncio.Event().wait()
        async def writer(*a,**kw):
            p=await original(sys.executable,'-I','-S','-c',
                  f'import sys,time;sys.stdout.buffer.write(b"z"*{n});sys.stdout.buffer.flush();time.sleep(35)',**kw)
            procs.append(p);return p
        cancelled=False
        with patch.object(asyncio,'create_subprocess_exec',writer),contextlib.redirect_stdout(log):
            t=asyncio.create_task(stream('offline',Parked()))
            await asyncio.wait_for(ready.wait(),20)
            await asyncio.sleep(.12)
            t.cancel()
            try:await asyncio.wait_for(t,16)
            except asyncio.CancelledError:cancelled=True
        done='Audio stream finished.' in log.getvalue()
        tests.append(dict(name=f'cancel blocked queue {n}',cancelled=cancelled,finished=done,child_reaped=procs[0].returncode is not None,
                    passed=cancelled and not done and procs[0].returncode is not None))
    async def noisy(*a,**kw):
        return await original(sys.executable,'-I','-S','-c','import sys;sys.stderr.buffer.write(b"x"*300000);sys.exit(6)',**kw)
    error=None
    with patch.object(asyncio,'create_subprocess_exec',noisy),contextlib.redirect_stdout(io.StringIO()):
        try:error=await asyncio.wait_for(stream('offline',asyncio.Queue()),20)
        except RuntimeError as e:error=str(e)
    tests.append(dict(name='stderr 300k exit 6',stream_status=error,passed=error==6))
    async def partial(*a,**kw):
        return await original(sys.executable,'-I','-S','-c','import sys;sys.stdout.buffer.write(b"z"*3200);sys.exit(9)',**kw)
    q=asyncio.Queue();error=None;log=io.StringIO()
    with patch.object(asyncio,'create_subprocess_exec',partial),contextlib.redirect_stdout(log):
        try:error=await asyncio.wait_for(stream('offline',q),20)
        except RuntimeError as e:error=str(e)
    data=b""
    while not q.empty():data+=q.get_nowait()
    done='Audio stream finished.' in log.getvalue()
    tests.append(dict(name='partial audio, then exit 9',pcm_bytes=len(data),stream_status=error,finished=done,
                      passed=data==b"z"*3200 and not done and error==9))
    for close_error in [False,True]:tests.append(await playback_probe(path,close_error))
    return tests

async def playback_probe(path, close_error):
    """Require a partial buffer to finish writing before the original playback device closes."""
    import threading
    sent=dependencies()
    events=[]
    writing=threading.Event()
    release=threading.Event()
    m={'__name__':'example'}
    exec(compile(path.read_bytes(),FILE,'exec'),m)
    class Slow:
        def __init__(self):self.original=False
        def open(self,**kw):
            self.original=kw['rate']==16000
            return self
        def record(self,e):
            if self.original:events.append(e)
        def write(self,chunk):
            if self.original:
                self.record('write starts')
                writing.set()
                if not release.wait(7):raise RuntimeError('decoder probe stalled')
                self.record('write returns')
        def stop_stream(self):self.record('stop')
        def close(self):self.record('close')
        def terminate(self):self.record('terminate')
    m['pyaudio'].PyAudio=Slow
    if close_error:
        orig=m['genai'].Client().aio.live.connect
        @contextlib.asynccontextmanager
        async def bad_close(**kw):
            async with orig(**kw) as session:yield session
            raise RuntimeError('injected Live close failure')
        m['genai'].Client=lambda **kw:NS(aio=NS(live=NS(connect=bad_close)))
    class Child:
        def __init__(self):
            self.returncode=None
            self.stdout=self
            self.started=False
        async def wait(self):return self.returncode
        async def read(self,n):
            if not self.started:
                self.started=True
                return bytes(3200)
            deadline=asyncio.get_running_loop().time()+4
            while not writing.is_set():
                if asyncio.get_running_loop().time()>deadline:raise RuntimeError('write never started')
                await asyncio.sleep(.005)
            assert 'write returns' not in events
            self.returncode=9
            events.append('decoder exit 9')
            asyncio.get_running_loop().call_later(.12,release.set)
            return b''
    async def fake_child(*a,**kw):return Child()
    log=io.StringIO()
    actual_sleep=asyncio.sleep
    async def skip_translation_grace(t):
        await actual_sleep(0 if t==4.0 else t)
    with patch.object(asyncio,'create_subprocess_exec',fake_child),patch.object(asyncio,'sleep',skip_translation_grace),contextlib.redirect_stdout(log):
        try:code=await asyncio.wait_for(m['run']('offline','es'),10)
        finally:release.set()
        await actual_sleep(.05)
    order_ok=events==['write starts','decoder exit 9','write returns','stop','close','terminate']
    s=log.getvalue()
    passed=order_ok and code==1 and sum(map(len,sent))==3200 and 'ffmpeg exited with status 9' in s and 'Audio stream finished.' not in s and ('injected Live close failure' in s)==close_error
    return dict(name='slow original playback'+(' + Live close failure' if close_error else ''),events=events,ordered=order_ok,exit=code or 0,passed=passed)

def verify():
    raw=(HERE/'upstream.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='7148c40643ff9c4263bb5793a42fcc0ea2f1f18e56afe013022d06c77e120eba'
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest()=='2b1f86c9c61f74ccfdf73e0f8fbd14fe06f53c4e2b0045ae6dacd36dd713ed36'
    ff=shutil.which("ffmpeg")
    assert ff
    env={k:os.environ[k] for k in ('SYSTEMROOT','WINDIR','COMSPEC','PATHEXT') if k in os.environ}
    env['PATH']=os.pathsep.join([str(Path(ff).parent),str(Path(shutil.which('git')).parent),str(Path(sys.executable).parent),str(Path(env.get('SYSTEMROOT','/'))/'System32'),'/usr/bin'])
    workdir=tempfile.gettempdir()
    env.update({k:workdir for k in ('HOME','USERPROFILE','TEMP','TMP')})
    os.environ.clear()
    os.environ.update(env)
    version=subprocess.check_output(['ffmpeg','-version']).decode('utf8','replace').splitlines()[0]
    result={'ref':REF,'python':platform.python_version(),'os':platform.system(),'ffmpeg':version}
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        files=[root/'sound.wav',root/'empty.bin',root/'garbage.bin',root/'missing.bin']
        with wave.open(str(files[0]),'wb') as f:
            f.setparams((1,2,16000,0,'NONE','NONE'));f.writeframes(b'\x10\x01'*1920)
        files[1].write_bytes(b'');files[2].write_bytes(b'not an audio stream'*900)
        baseline=root/'old.py'
        baseline.write_bytes(raw)
        path=root/FILE;path.parent.mkdir();path.write_bytes(raw)
        git=['git','-c','core.autocrlf=false','-c','core.whitespace=cr-at-eol','apply']
        for args in [['--check'],[],['--reverse','--check']]:
            subprocess.run(git+args+[str(PATCH)],cwd=root,check=True)
        result['apply']='check, forward and reverse check passed'
        with ThreadPoolExecutor(max_workers=2) as pool:
            for name,src in [('original',baseline),('patched',path)]:
                result[name]=list(pool.map(check_cli,[(src,f,'') for f in files]+[(src,files[0],fault) for fault in ('connect','receive','send')]))+asyncio.run(other_tests(src,name=='patched'))
        subprocess.run(git+['--reverse',str(PATCH)],cwd=root,check=True)
        assert path.read_bytes()==raw
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    assert result['original'][0]['passed']
    assert all(x['exit']==0 and x['finished'] for x in result['original'][1:4])
    assert all(x['passed'] for x in result['original'][4:6])
    assert all(x['ordered'] and x['exit']==0 for x in result['original'][-2:])
    assert len(result['patched'])==16 and all(x['passed'] for x in result['patched'])
    print('OK. 16 patched checks passed.')
if __name__=='__main__':
    if sys.argv[1:2]==['--worker']:worker(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:verify()
