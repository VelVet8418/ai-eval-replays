"""Exact, conditional competition bootstrap for paired medal fractions."""
import argparse
from collections import Counter
import csv
from itertools import combinations
from math import sqrt
from pathlib import Path

from inputs import FIELDS, ROOT, load, require


def histogram(values, lo, hi):
    c = Counter(values)
    require(len(values) == sum(c[j] for j in range(lo, hi+1)), "Histogram outside support")
    return [c[j] for j in range(lo, hi+1)]


def se(values):
    # Population variance of competition counts divided by n, scaled to pp.
    n = len(values)
    return 100/3 * sqrt((n * sum(x*x for x in values) - sum(values)**2) / n**3)


def iid_cells(values):
    p = sum(values) / (3 * len(values))
    return 100 * sqrt(p*(1-p)/(3*len(values)))


def exact_distribution(counts):
    # One draw has support -3,...,3. Convolution counts ordered bootstrap samples.
    n = sum(counts)
    ways = [1]
    for _ in range(n):
        nxt = [0] * (len(ways) + 6)
        for j,c in enumerate(counts):
            if c:
                for i,w in enumerate(ways):
                    nxt[i+j] += w*c
        ways = nxt
    total = n**n
    require(sum(ways)==total, "Probability mass mismatch")
    m1 = sum((i-3*n)*w for i,w in enumerate(ways))
    m2 = sum((i-3*n)**2*w for i,w in enumerate(ways))
    sd = 100/(3*n) * sqrt((m2*total-m1*m1)/(total**2))
    cumulative = 0
    quantiles = []
    for i,w in enumerate(ways):
        cumulative += w
        if len(quantiles)==0 and 40*cumulative >= total:
            quantiles.append(100*(i-3*n)/(3*n))
        if 40*cumulative >= 39*total:
            quantiles.append(100*(i-3*n)/(3*n))
            break
    return sd, *quantiles


def marginal(x):
    return dict(rate_pct=100*sum(x)/(3*len(x)), competition_sd_pp=se(x), cell_iid_sd_pp=iid_cells(x))


def contrast(a,b):
    require(len(a)==len(b)>0, "Empty or unmatched competition vectors")
    diff = [x-y for x,y in zip(a,b)]
    bins = histogram(diff,-3,3)
    sd,q025,q975 = exact_distribution(bins)
    require(abs(sd-se(diff)) < 1e-11, "Exact convolution disagrees with moment formula")
    return dict(n=len(diff), gap_pp=100*sum(diff)/(3*len(diff)), paired_sd_pp=sd,
                independent_sd_pp=sqrt(se(a)**2+se(b)**2),
                q025_pp=q025,q975_pp=q975,
                left_bins=' '.join(map(str,histogram(a,0,3))),
                right_bins=' '.join(map(str,histogram(b,0,3))), bins=' '.join(map(str,bins)))


def make_tables(groups):
    margins, contrasts = [], []
    medals, complete = {}, {}
    for group,table in sorted(groups.items()):
        for k,metric in enumerate(FIELDS+("any_medal",)):
            counts = [sum(row[k] for row in rows if row is not None) for rows in zip(*table)]
            bins = histogram(counts,0,3)
            margins.append(dict(group=group,metric=metric,missing=sum(r is None for file in table for r in file),
                                bins=' '.join(map(str,bins)),**marginal(counts)))
        medals[group]=counts
        complete[group]={i for i,rows in enumerate(zip(*table)) if None not in rows}
        control=contrast(counts,counts)
        require(control['paired_sd_pp']==control['q025_pp']==control['q975_pp']==0,
                "Identical samples should have exactly zero paired spread")
    for a,b in combinations(sorted(groups),2):
        matched=sorted(complete[a] & complete[b])
        for mode,indices in [('padded',range(75)),('complete',matched)]:
            result=contrast([medals[a][i] for i in indices],[medals[b][i] for i in indices])
            contrasts.append(dict(left=a,right=b,mode=mode,**result))
    return margins,contrasts


def render(rows):
    import io
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    for row in rows:
        w.writerow({k:f'{v:.8f}' if isinstance(v,float) else v for k,v in row.items()})
    return f.getvalue().encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    inputs=parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--official',action='store_true',help='Fetch public GitHub tree and LFS reports in memory')
    inputs.add_argument('--repo',type=Path,help='Read pinned tree from Git, then fetch public LFS reports')
    inputs.add_argument('--projection',type=Path,help='Use a prior verified projection offline')
    args=parser.parse_args()
    tables=make_tables(load(args.repo,args.projection))
    for name,rows in zip(('marginals.csv','paired.csv'),tables):
        require(render(rows)==(ROOT/name).read_bytes(), name+' differs from reference')
        print(f'{name}: reproduced {len(rows)} rows')


if __name__=='__main__':
    main()
