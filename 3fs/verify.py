"""Audit row-level results and summarize paired contrasts without running HiGHS."""
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

from benchmark import CASES, COMMIT, SEED, TREE, check


def audit(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    check(len(rows) == 2*len(CASES), 'expected two CLI invocations per case')
    groups = Counter()
    summary = {}
    for n,(family,v,k,r,lb,relax,budget) in enumerate(CASES, 1):
        pair = rows[2*n-2:2*n]
        groups[family] += 1
        target = math.ceil(r*(k-1)/(v-1))
        for row,variant in zip(pair, ('base','patched')):
            label = f'case {n} {variant}'
            actual = tuple(int(row[t]) for t in ('case','nodes','width','degree','lb','relax','seconds_per_window'))
            check(actual == (n,v,k,r,lb,int(relax),budget), label+' parameters')
            check((row['family'],row['variant']) == (family,variant), label+' metadata')
            trace = row['trace']
            expected = ' '.join(f'{lb+i//2}:{(i+1)//2}' for i in range(len(trace)))
            check(row['bounds'] == expected and 1 <= len(trace) <= 2*target, label+' bounds')
            check(set(trace[:-1]) <= {'I','T'} and trace[-1] in 'ITSF', label+' trace')
            matrix = trace[-1] in 'SF'
            check(int(row['matrices']) == int(matrix), label+' matrix count')
            exception = 'none'
            if matrix:
                low,high = int(row['pair_min']), int(row['pair_max'])
                a,b = map(int,row['bounds'].split()[-1].split(':'))
                check(max(0,target-a) <= low <= high <= target+b,label+' pair range')
            else:
                check(not row['pair_min'] and not row['pair_max'],label+' spurious bounds')
                check(len(trace) == (2*target if relax else 1),label+' attempts')
                if variant == 'patched' or not relax:
                    exception = 'InfeasibleModel' if trace[-1]=='I' else 'SolverTimeout'
            check(row['exception'] == exception and int(row['exit']) == int(exception!='none'),
                  label+' process outcome')
            if family != 'deadline':
                check(trace == {'direct':'S', 'stop':'I', 'recover':'IIS', 'exhaust':'II'}[family],
                      label+' structural control did not reproduce')
        if family != 'deadline':
            check(pair[0]['trace']==pair[1]['trace'], 'unmatched traces')
    for subset in ('structural','deadline'):
        group=[x for x in rows if (x['family']=='deadline') == (subset=='deadline')]
        summary[subset] = {'pairs':len(group)//2}
        for variant in ('base','patched'):
            items=[x for x in group if x['variant']==variant]
            summary[subset][variant] = dict(
                exit_zero_no_matrix=sum(x['exit']=='0' and x['matrices']=='0' for x in items),
                valid_matrix=sum(int(x['matrices']) for x in items),
                nonzero_exit=sum(int(x['exit'])!=0 for x in items),
                windows=sum(len(x['trace']) for x in items),
                traces=dict(Counter(x['trace'] for x in items)))
    return dict(commit=COMMIT, placement_tree=TREE, seed=SEED,
                pairs=len(CASES), cli_runs=len(rows), cases_by_family=dict(groups), results=summary)


if __name__ == '__main__':
    data = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('results.csv')
    print(json.dumps(audit(data),indent=2))
