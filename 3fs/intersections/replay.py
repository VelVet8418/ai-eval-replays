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
PATCH = '3dfe64546d028de900b9808eeee411872803a9fd024a8eba8b062e639468e7c3'
NEW = '84477daaa0ab9365aa19e87a7ad5a1a43bc394ca827469f317c536c08f31a52c'
OLD = 'b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80'
TEST = 'tests/test_placement.py'
OLD_TEST = '9c80109bd4950ea208e48978c5aab64ec7573d3603a5053bceac64c295bcc3c8'
# Name, disks, group width, expected degree, automatic degree, auto-relax.
RUNS = [('small',4,3,3,1,1), ('explicit',8,4,2,0,1), ('default',8,4,3,1,1),
        ('single',8,4,3,1,0), ('wide',10,5,2,0,1), ('equal',10,5,3,1,1),
        ('twelve',12,6,3,1,0), ('fourteen',14,6,3,1,0)]


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return path.read_bytes().replace(b'\r\n', b'\n')


def prepare(source, root, env):
    manifest = read(HERE.parent/'precheck/source.json')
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
    patch = read(HERE/'intersections.patch')
    check(sha(patch) == PATCH, 'patch mismatch')
    for flags in (['--check'], [], ['--reverse','--check']):
        subprocess.run(['git','-c','core.autocrlf=false','apply','-p3','--whitespace=error-all',*flags,'-'],
                       input=patch, cwd=candidate, env=env, check=True)
    check(sha(read(candidate/MODEL)) == NEW, 'patched model')
    shutil.copyfile(candidate/'tests/test_peer_intersections.py', base/'tests/test_peer_intersections.py')
    return legacy


def tests(root, env, legacy):
    for side, fail in [('base',14), ('candidate',0)]:
        p = subprocess.run([sys.executable,'-B','-m','pytest','-p','no:cacheprovider','-q','--tb=short',
                            TEST,'tests/test_placement_auto.py','tests/test_placement_cli.py','tests/test_peer_intersections.py'],
                           cwd=root/side, env=env, capture_output=True, timeout=180)
        log = (p.stdout+p.stderr).decode('utf8','replace')
        failures = [x for x in log.splitlines() if x.startswith('FAILED ')]
        print(side,log.strip().splitlines()[-1],flush=True)
        if not (p.returncode == int(bool(fail)) and len(failures) == fail and
                f'{64-2*legacy-fail} passed' in log and
                all('test_peer_intersections.py::test_impossible_window' in x or
                    'test_peer_intersections.py::test_can_retry_after_proof' in x for x in failures)):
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
        writer.writerow('round,order,solver,case,v,k,r,auto_r,relax,variant,windows,outcomes,backend,terminal,matrices,groups,window_s,backend_s,run_s'.split(','))
        for rep in (1,2):
            for ix,(name,v,k,r,auto,relax) in enumerate(RUNS):
                for solver in ('cbc','appsi_highs'):
                    order = ['base','candidate']
                    if (rep+ix)%2 == 0:
                        order.reverse()
                    for rank,side in enumerate(order,1):
                        out = root/f'out-{rep}-{ix}-{solver}-{side}'
                        model = versions[side]('EC', v, k, num_targets_per_disk=None if auto else r,
                                               break_group_symmetry=True, break_disk_symmetry=True,
                                               random_seed=1729)
                        check(model.r == r and model.b*k == v*r, 'EC dimensions')
                        events.clear()
                        state['model'] = model
                        started = time.perf_counter()
                        terminal = 'ok'
                        try:
                            model.run(solver,threads=1,parallel_windows=1,init_timelimit=5,
                                      max_timelimit=5,auto_relax=bool(relax),output_root=str(out))
                        except (InfeasibleModel,SolverTimeout) as exc:
                            terminal = type(exc).__name__
                        elapsed = time.perf_counter()-started
                        mats = list(out.glob('*/incidence_matrix.pickle'))
                        groups = []
                        if mats:
                            # Only the pinned program's own fresh output.
                            matrix = pickle.loads(mats[0].read_bytes())
                            check(len(matrix)==v*r and all(1<=d<=v and 1<=g<=v*r//k and val is True
                                  for (d,g),val in matrix.items()), 'incidence entries')
                            for g in range(1,v*r//k+1):
                                group = sorted(d for d,j in matrix if j==g)
                                check(len(group)==k,'group width')
                                groups.append('-'.join(map(str,group)))
                        trace = model.run_trace
                        windows = [(x['lb'],x['ub']) for x in trace]
                        calls = [sum(e[:2]==w for e in events) for w in windows]
                        check(sum(calls)==len(events) and all(e[2]==solver for e in events),'backend accounting')
                        writer.writerow([rep,rank,solver,name,v,k,r,auto,relax,side,' '.join(f'{l}:{u}' for l,u in windows),
                            ' '.join(x['outcome'] for x in trace),' '.join(map(str,calls)),terminal,len(mats),
                            ' '.join(sorted(groups)),' '.join(f"{x['seconds']:.8f}" for x in trace),
                            ' '.join(f'{e[3]:.8f}' for e in events),f'{elapsed:.8f}'])
                        stream.flush()
                        print(rep,solver,name,side,calls,terminal,flush=True)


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
    with tempfile.TemporaryDirectory(dir=args.tmp,prefix='intersections-') as temp:
        root = Path(temp).resolve()
        for name in ['HOME','USERPROFILE','TMP','TEMP','TMPDIR','XDG_CACHE_HOME']:
            env[name] = str(root)
        legacy = prepare(args.source,root,env)
        if args.tests:
            tests(root,env,legacy)
        else:
            with (root/'worker.log').open('wb') as log:
                p = subprocess.run([sys.executable,'-B',str(HERE/'replay.py'),'_worker'],cwd=root,
                                   env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1500)
            text = (root/'worker.log').read_text('utf8',errors='replace')
            check(p.returncode==0,text[-2500:])
            print(text.splitlines()[0])
            with args.out.open('xb') as stream:
                stream.write((root/'rows.csv').read_bytes())
            subprocess.run([sys.executable,'-I','-B','-S',str(HERE/'verify.py'),str(args.out)],check=True)


if __name__ == '__main__':
    worker() if sys.argv[1:]==['_worker'] else main()
