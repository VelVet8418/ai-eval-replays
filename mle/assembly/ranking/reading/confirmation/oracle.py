"""Alternative scorer for public success rows. No imports from verify.py."""
from pathlib import Path
from collections import Counter, defaultdict
import gzip,json,sys,runpy,math
from random import Random
d=Path(__file__).resolve().parent
if not __debug__:raise SystemExit('Keep assertions enabled.')
plan=runpy.run_path(str(d/'plan.py'))
observed={r['digest']:r for r in json.loads(gzip.decompress((d/'labels.json.gz').read_bytes()))}
result=json.loads((d/'result.json').read_bytes())
assert len(observed)==648
def score(m,k):
    hits=sum(v=="1" and sum(z[j]!="-" for z in m[:i])<k for i,row in enumerate(m) for j,v in enumerate(row))
    return hits, ''.join(m[:k]).count("1")
def label(a,b,k):
    return ''.join("T" if x==y else "L" if x>y else "R" for x,y in zip(score(a,k),score(b,k)))
cases={n:(a,b,k) for n,k,_,a,b in plan['cases']()}
pairs=defaultdict(lambda:defaultdict(list))
tally=defaultdict(Counter)
for job in plan['jobs']():
    n=job['case'];fmt=job['kind'];a,b,k=cases[n]
    if job['swapped']:a,b=b,a
    reference=label(a,b,k)
    obs=observed[job['digest']]
    correct=int(obs['answer']==reference)
    pairs[fmt][n].append(correct)
    tally[fmt].update(input=obs['input'],output=obs['output'],letters_exact=correct,parsed=int(obs['answer'] is not None),truncated=int(obs['finish']=='length'))
for fmt, totals in tally.items():
    assert len(pairs[fmt])==108 and all(len(v)==2 for v in pairs[fmt].values())
    totals['both_sides']=sum(sum(v)==2 for v in pairs[fmt].values())
    assert all(result['arms'][fmt][k]==v for k,v in totals.items())
for target,treatment,control in [('primary','prefixes','rows'),('exploratory','bits','prefixes')]:
    index=defaultdict(list)
    for n,(a,b,k) in cases.items():
        score_diff=min(pairs[treatment][n])-min(pairs[control][n])
        index[k,label(a,b,k)].append(score_diff)
    changes=Counter(x for vs in index.values() for x in vs)
    pos,neg=changes[1],changes[-1]
    record=result[target]
    assert (record['wins'],record['losses'],record['equal'])==(pos,neg,changes[0])
    p=math.ldexp(sum(math.comb(pos+neg,i) for i in range(min(pos,neg)+1)),1-pos-neg)
    assert math.isclose(min(1.,p),record['sign_p'],abs_tol=1e-14)
    rng=Random(20261224)
    distribution=sorted(sum(v[int(rng.random()*len(v))] for v in index.values() for j in v) for _ in range(20000))
    def bound(num):
        left,rem=divmod(num*19999,40)
        return round(((40-rem)*distribution[left]+rem*distribution[left+1])*100/(40*108),6)
    assert [bound(1),bound(39)]==record['bootstrap_pp']
print(json.dumps(tally,sort_keys=True))
