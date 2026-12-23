"""Offline paired replay on local 3FS sources. No network or edits to the checkout."""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
MODEL = 'src/model/data_placement.py'
PATCH = '6993e51fa3c91678822fbcaae339e11e1053121811ba905178d572e5b90eee5c'
NEW = '2225a141c6dccf6b6937b382c8e48e723c8d5e8f5ae79b18128bf36c8a694e80'
OLD = 'b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80'
TEST = 'tests/test_placement.py'
OLD_TEST = '9c80109bd4950ea208e48978c5aab64ec7573d3603a5053bceac64c295bcc3c8'
RUNS = [(6,3,0),(6,3,1),(6,4,0),(6,4,1),(4,4,0)]


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return path.read_bytes().replace(b'\r\n', b'\n')


def prepare(source, root, env):
    manifest = read(HERE/'source.json')
    check(sha(manifest) == '6b55f51226df1b59781e1bed82cd0e4baa1c0bb17413abee4d920ea0d97b8b55', 'source manifest')
    if not (source/MODEL).is_file():
        source = source/'deploy/data_placement'
    base, candidate = root/'base', root/'candidate'
    legacy = sha(read(source/TEST)) == OLD_TEST
    for name, digest in json.loads(manifest).items():
        raw = read(source/name)
        if name == MODEL and sha(raw) == OLD:
            raw = raw.replace(b'if solver == "auto" and (isinstance(ex, InfeasibleModel) or loop + 1 == num_loops):',
                              b'if loop + 1 == num_loops or (solver == "auto" and isinstance(ex, InfeasibleModel)):')
        if name == TEST and legacy:
            digest = OLD_TEST
        check(sha(raw) == digest, 'source mismatch: '+name)
        (base/name).parent.mkdir(parents=True, exist_ok=True)
        (base/name).write_bytes(raw)
    shutil.copytree(base, candidate)
    patch = read(HERE/'precheck.patch')
    check(sha(patch) == PATCH, 'patch mismatch')
    for flags in (['--check'], [], ['--reverse','--check']):
        subprocess.run(['git','-c','core.autocrlf=false','apply','-p3','--whitespace=error-all',*flags,'-'],
                       input=patch, cwd=candidate, env=env, check=True)
    check(sha(read(candidate/MODEL)) == NEW, 'patched model')
    shutil.copyfile(candidate/'tests/test_peer_floor.py', base/'tests/test_peer_floor.py')
    return legacy


def tests(root, env, legacy):
    for side, fail in [('base',7), ('candidate',0)]:
        p = subprocess.run([sys.executable,'-B','-m','pytest','-p','no:cacheprovider','-q','--tb=short',
                            TEST,'tests/test_placement_auto.py','tests/test_placement_cli.py','tests/test_peer_floor.py'],
                           cwd=root/side, env=env, capture_output=True, timeout=180)
        log = (p.stdout+p.stderr).decode('utf8','replace')
        failures = [x for x in log.splitlines() if x.startswith('FAILED ')]
        print(side,log.strip().splitlines()[-1],flush=True)
        if not (p.returncode == int(bool(fail)) and len(failures) == fail and
                f'{55-2*legacy-fail} passed' in log and
                all('test_peer_floor.py::test_impossible_peer_floor' in x or
                    'test_peer_floor.py::test_floor_rechecked' in x for x in failures)):
            raise RuntimeError(log[-3000:])


def worker():
    import importlib.metadata as md
    import pickle
    from loguru import logger
    root = Path.cwd()
    sys.path.insert(0,str(root/'base'))
    from src.model.placement.exceptions import InfeasibleModel, SolverTimeout
    logger.remove()
    print(sys.platform,sys.version.split()[0],{k:md.version(k) for k in
          ['pyomo','highspy','pulp','numpy','pandas','plotly','loguru','psutil']},flush=True)
    versions = {}
    for side in ('base','candidate'):
        spec = importlib.util.spec_from_file_location(side,root/side/MODEL)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        versions[side] = mod.DataPlacementModel
        # Proxy only the model module's factory lookup. Invoke the real SolverFactory
        # and the real solver.solve with identical arguments, once per recorded call.
        mod.po = Observer(mod.po)
    with (root/'rows.csv').open('w', encoding='utf8',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow('round,order,solver,v,r,lb,variant,windows,outcomes,backend,terminal,matrices,edges,window_s,backend_s,run_s'.split(','))
        for rep in (1,2):
            for ix,(v,r,lb) in enumerate(RUNS):
                for solver in ('cbc','appsi_highs'):
                    order = ['base','candidate']
                    if (rep+ix)%2 == 0:
                        order.reverse()
                    for rank,side in enumerate(order,1):
                        out = root/f'out-{rep}-{ix}-{solver}-{side}'
                        model = versions[side]('EC',v,2,num_targets_per_disk=r,relax_lb=lb,random_seed=1729)
                        events.clear()
                        state['model'] = model
                        started = time.perf_counter()
                        terminal = 'ok'
                        try:
                            model.run(solver,threads=1,parallel_windows=1,init_timelimit=2,
                                      max_timelimit=2,auto_relax=True,output_root=str(out))
                        except (InfeasibleModel,SolverTimeout) as exc:
                            terminal = type(exc).__name__
                        elapsed = time.perf_counter()-started
                        mats = list(out.glob('*/incidence_matrix.pickle'))
                        edges = []
                        if mats:
                            # Only the pinned program's own fresh output.
                            matrix = pickle.loads(mats[0].read_bytes())
                            check(len(matrix)==v*r and all(1<=d<=v and 1<=g<=v*r//2 and val is True
                                  for (d,g),val in matrix.items()), 'incidence entries')
                            for g in range(1,v*r//2+1):
                                a,b = sorted(d for d,j in matrix if j==g)
                                edges.append(f'{a}-{b}')
                        trace = model.run_trace
                        windows = [(x['lb'],x['ub']) for x in trace]
                        calls = [sum(e[:2]==w for e in events) for w in windows]
                        check(sum(calls)==len(events) and all(e[2]==solver for e in events),'backend accounting')
                        writer.writerow([rep,rank,solver,v,r,lb,side,' '.join(f'{l}:{u}' for l,u in windows),
                            ' '.join(x['outcome'] for x in trace),' '.join(map(str,calls)),terminal,len(mats),
                            ' '.join(sorted(edges)),' '.join(f"{x['seconds']:.8f}" for x in trace),
                            ' '.join(f'{e[3]:.8f}' for e in events),f'{elapsed:.8f}'])
                        stream.flush()
                        print(rep,solver,v,r,lb,side,calls,terminal,flush=True)


events, state = [], {}


class Observer:
    def __init__(self, module):
        self.module = module

    def __getattr__(self, name):
        return getattr(self.module,name)

    def SolverFactory(self, name, **kwargs):
        solver = self.module.SolverFactory(name,**kwargs)
        method = solver.solve

        class Call:
            def solve(self, *args, **opts):
                model = state['model']
                start = time.perf_counter()
                try:
                    return method(*args,**opts)
                finally:
                    events.append((model.relax_lb,model.relax_ub,name,time.perf_counter()-start))
        return Call()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--deps',type=Path)
    parser.add_argument('--tmp',type=Path)
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument('--tests',action='store_true')
    task.add_argument('--out',type=Path)
    args = parser.parse_args()
    check(not args.out or not args.out.exists(),'output exists')
    env = {k:v for k,v in os.environ.items() if k.upper() in
           ('PATH','SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATHEXT','LANG','LD_LIBRARY_PATH')}
    env.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
               PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
               MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    if args.deps:
        env['PYTHONPATH'] = str(args.deps.resolve())
    with tempfile.TemporaryDirectory(dir=args.tmp,prefix='precheck-') as temp:
        root = Path(temp).resolve()
        for name in ['HOME','USERPROFILE','TMP','TEMP','TMPDIR','XDG_CACHE_HOME']:
            env[name] = str(root)
        legacy = prepare(args.source,root,env)
        if args.tests:
            tests(root,env,legacy)
        else:
            with (root/'worker.log').open('wb') as log:
                p = subprocess.run([sys.executable,'-B',str(HERE/'replay.py'),'_worker'],cwd=root,
                                   env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
            text = (root/'worker.log').read_text('utf8',errors='replace')
            check(p.returncode==0,text[-2500:])
            print(text.splitlines()[0])
            with args.out.open('xb') as stream:
                stream.write((root/'rows.csv').read_bytes())
            subprocess.run([sys.executable,'-I','-B','-S',str(HERE/'verify.py'),str(args.out)],check=True)


if __name__ == '__main__':
    worker() if sys.argv[1:]==['_worker'] else main()
