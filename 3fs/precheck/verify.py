"""Validate fixed schedule, call counts, outcomes, and every reported incidence matrix."""
from collections import Counter
import csv
from hashlib import sha256
from itertools import combinations
from math import isfinite
from pathlib import Path
import sys


def check(ok, code):
    if not ok:
        raise ValueError(code)


def schedule():
    for rep in (1,2):
        for index,(v,r,lb) in enumerate([(6,3,0),(6,3,1),(6,4,0),(6,4,1),(4,4,0)]):
            for solver in ('cbc','appsi_highs'):
                first = 'base' if (rep+index)%2 else 'candidate'
                for order in (1,2):
                    variant = first if order==1 else ('candidate' if first=='base' else 'base')
                    yield rep,order,solver,v,r,lb,variant


def verify(path):
    if path.name == 'windows.csv':
        check(sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest() ==
              '7e8b8ed2bd1d701e166c73ed18a231cb15df9a051a2786147059991d8af188d5', 'recorded Windows digest')
    stats = {}
    with path.open(encoding='utf8',newline='') as stream:
        reader = csv.DictReader(stream)
        check(reader.fieldnames == 'round,order,solver,v,r,lb,variant,windows,outcomes,backend,terminal,matrices,edges,window_s,backend_s,run_s'.split(','), 'header')
        for case,row in zip(schedule(),reader,strict=True):
            check(None not in row, 'extra columns')
            rep,order,solver,v,r,lb,side = case
            check([row[k] for k in 'round order solver v r lb variant'.split()]==list(map(str,case)),'order')
            windows = row['windows'].split()
            outcomes = row['outcomes'].split()
            calls = list(map(int,row['backend'].split()))
            wtimes = list(map(float,row['window_s'].split()))
            btimes = list(map(float,row['backend_s'].split()))
            total = float(row['run_s'])
            expect = ['1:0'] if lb==1 else ['0:0','0:1']+(['1:1'] if v==4 else [])
            check(windows==expect and len(outcomes)==len(calls)==len(wtimes)==len(expect),'windows')
            check(len(btimes)==sum(calls) and all(isfinite(x) and x>=0 for x in [total,*wtimes,*btimes]),'time')
            # The pinned trace uses time.monotonic, which can have a 15.6 ms tick on Windows.
            slack = .02*len(wtimes)
            check(sum(btimes)<=sum(wtimes)+slack and sum(wtimes)<=total+slack,'nested timers')
            counts = stats.setdefault((solver,side),Counter())
            counts['runs'] += 1
            for w,o,c in zip(windows,outcomes,calls):
                lower,upper = map(int,w.split(':'))
                target = (r+v-2)//(v-1)
                reject = (v-1)*max(0,target-lower)>r
                check(c==int(side=='base' or not reject),'backend calls')
                if reject:
                    allowed = ('infeasible','timeout') if side=='base' else ('infeasible',)
                    check(o in allowed,'impossible window')
                else:
                    check(o in ('optimal','feasible'),'expected feasible control')
                counts['calls']+=c
                counts[o]+=1
            edges = row['edges'].split()
            if outcomes[-1] in ('optimal','feasible'):
                check(row['terminal']=='ok' and row['matrices']=='1' and len(edges)==v*r//2,'matrix')
                vertices = range(1,v+1)
                pairs = list(combinations(vertices,2))
                freq = Counter(tuple(map(int,x.split('-'))) for x in edges)
                check(set(freq)<=set(pairs),'endpoints')
                check(all(sum(freq[p] for p in pairs if d in p)==r for d in vertices),'degree')
                check(all(max(0,target-lower)<=freq[p]<=target+upper for p in pairs),'peer bounds')
                counts['matrices']+=1
            else:
                check(row['terminal']=={'infeasible':'InfeasibleModel','timeout':'SolverTimeout'}[outcomes[-1]]
                      and row['matrices']=='0' and not edges,'terminal')
    for key, counts in stats.items():
        print(*key,dict(counts))


if __name__=='__main__':
    verify(Path(sys.argv[1]))
