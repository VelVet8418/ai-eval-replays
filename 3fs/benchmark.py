"""Compare real 3FS sequential EC placement runs. No network access."""
import argparse
import csv
import hashlib
import io
import itertools
import os
import pickle
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

COMMIT = '758fbc42a3d6b78550af5bb85ad51e9e8cbf70e3'
TREE = '0e20ad811558908f07c62867901b14aaf7359780'
SEED = 1729
OLD = b'if solver == "auto" and (isinstance(ex, InfeasibleModel) or loop + 1 == num_loops):'
NEW = b'if loop + 1 == num_loops or (solver == "auto" and isinstance(ex, InfeasibleModel)):'
# name, nodes, group width, node degree, LB relaxation, auto-relax, seconds/window
CASES = [
    ('exhaust',5,2,2,0,True,8),
    ('direct',4,2,3,0,True,8),
    ('recover',4,2,4,0,True,8),
    ('stop',5,2,2,0,False,8),
    ('exhaust',4,2,2,0,True,8),
    ('exhaust',6,2,3,0,True,8),
    ('exhaust',6,3,2,0,True,8),
    ('exhaust',7,2,4,0,True,8),
    ('direct',5,2,2,1,True,8),
    ('direct',6,3,2,1,True,8),
    ('direct',6,2,3,1,True,8),
    ('recover',5,2,6,0,True,8),
    ('direct',4,3,3,0,True,8),
    ('stop',6,3,2,0,False,8),
    ('deadline',12,3,3,0,True,0),
    ('deadline',12,3,3,0,True,1),
]


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def inspect_matrix(path, v, k, r, lb, ub):
    # Only read the EC matrix just produced by our own pinned subprocess.
    with path.open('rb') as fp:
        x = pickle.load(fp)
    b = v*r//k
    nodes = range(1,v+1)
    groups = range(1,b+1)
    check(len(x) == v*r and all(d in nodes and g in groups and val is True
                              for (d,g),val in x.items()), 'invalid entries')
    incidence = [{g for g in groups if (d,g) in x} for d in nodes]
    check(all(len(s) == r for s in incidence), 'wrong node degree')
    check(all(sum(g in s for s in incidence) == k for g in groups), 'wrong group width')
    pairs = [len(a & b) for a,b in itertools.combinations(incidence,2)]
    target = (r*(k-1)+v-2)//(v-1)
    check(min(pairs) >= max(0,target-lb) and max(pairs) <= target+ub, 'pair bounds violated')
    return min(pairs),max(pairs)


def evaluate(case, idx, variant, cwd, env, work):
    family,v,k,r,lb,relax,seconds = case
    dest = work / (variant + str(idx))
    args = ['-solver','appsi_highs','-type','EC','-v',v,'-k',k,'-r',r,'-lb',lb,
            '-ub',0,'-j',1,'-par',1,'-T',seconds,'-seed',SEED,'-o',dest]
    if relax:
        args.append('-relax')
    p = subprocess.run([sys.executable,'-B','-m','src.model.data_placement',*map(str,args)],
                       cwd=cwd,env=env,capture_output=True,timeout=120)
    text = p.stderr.decode('utf8','replace') + p.stdout.decode('utf8','replace')
    bounds = re.findall(r'solving model with appsi_highs #\d+:[^\n]*?lb=(\d+),ub=(\d+)',text)
    failures = re.findall(r'cannot find solution for current params: (infeasible|timeout)',text)
    matrix = list(dest.glob('*/incidence_matrix.pickle'))
    if not bounds or len(bounds) != len(failures)+len(matrix):
        print(text[-900:].replace(str(work),'<temp>'),file=sys.stderr)
        raise RuntimeError('unrecognized solver output')
    trace = ['I' if v=='infeasible' else 'T' for v in failures]
    final = 'none'
    low=high=''
    if matrix:
        check(len(matrix)==1 and p.returncode==0,'unexpected success')
        low,high = inspect_matrix(matrix[0],v,k,r,*map(int,bounds[-1]))
        trace.append('F' if 'using best incumbent' in text else 'S')
    elif p.returncode:
        final = 'InfeasibleModel' if failures[-1]=='infeasible' else 'SolverTimeout'
        check(final+':' in text, 'incorrect exception')
    row=dict(case=idx,family=family,nodes=v,width=k,degree=r,lb=lb,relax=int(relax),
             seconds_per_window=seconds,variant=variant,trace=''.join(trace),
             bounds=' '.join(a+':'+b for a,b in bounds),exit=p.returncode,
             exception=final,matrices=len(matrix),pair_min=low,pair_max=high)
    print(idx,variant,family,row['trace'],p.returncode,len(matrix),flush=True)
    return row


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('repo',type=Path)
    a.add_argument('--deps',type=Path)
    a.add_argument('--out',type=Path,default=Path('rerun.csv'))
    opts=a.parse_args()
    check(opts.out.resolve() != Path(__file__).with_name('results.csv').resolve(),
          'Choose a new output file to preserve the reference data')
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        work=Path(tmp).resolve()
        env={k:v for k,v in os.environ.items() if k.upper() in
             ('PATH','SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','PATHEXT','LANG')}
        env.update({k:str(work) for k in ('TEMP','TMP','TMPDIR','HOME','USERPROFILE','XDG_CACHE_HOME')})
        env.update({key:'1' for key in ('PYTHONUTF8','PYTHONDONTWRITEBYTECODE','PYTHONNOUSERSITE',
            'OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS')})
        if opts.deps:
            env['PYTHONPATH']=str(opts.deps.resolve())
        archive=subprocess.check_output(['git','-C',str(opts.repo.resolve()),'-c','core.autocrlf=false',
                                         'archive','--format=zip',TREE],env=env)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            z.extractall(work)
        source=work/'src/model/data_placement.py'
        raw=source.read_bytes()
        check(raw.count(OLD)==1,'wrong source')
        check(hashlib.sha256(raw).hexdigest() ==
              'b688a75a8396bd6a2d75ccd9c1cb6d23332b98f0e97ff1a3dc3dceb15017fa80',
              'Unexpected original source')
        check(hashlib.sha256(raw.replace(OLD,NEW)).hexdigest() ==
              '2c5ba28151b0263f6e6f4c632818276cd2f20115cb3df5f9a90ac8c6fa41ab1b',
              'Unexpected patched source')
        cases=CASES
        with opts.out.open('w',encoding='utf8',newline='') as fp:
            for idx,case in enumerate(cases,1):
                for variant,content in [('base',raw),('patched',raw.replace(OLD,NEW))]:
                    source.write_bytes(content)
                    row=evaluate(case,idx,variant,work,env,work)
                    if idx==1 and variant=='base':
                        writer=csv.DictWriter(fp,fieldnames=row,lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(row)
                    fp.flush()


if __name__=='__main__':
    main()
