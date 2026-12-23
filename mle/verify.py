"""Offline verification via histogram expansion and carry-free integer powers."""
from collections import Counter
from itertools import combinations
from math import hypot, sqrt
from pathlib import Path
from statistics import mean, pstdev
import csv
import io
import json

ROOT = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("Inconsistent published statistics")


def values(row, field="bins", start=0):
    h = list(map(int, row[field].split()))
    require(min(h)>=0 and len(h)==(7 if start==-3 else 4))
    return [x for x,n in enumerate(h,start) for _ in range(n)]


def sd(x):
    return 100 * pstdev(x) / (3 * sqrt(len(x)))


def check(row,key,value):
    require(abs(float(row[key])-value)<5.1e-9)


def quantiles(x):
    # Base B exceeds n^n, so no coefficient carries into the next digit.
    n=len(x)
    total=n**n
    width=total.bit_length()
    poly=sum(1 << ((t+3)*width) for t in x)
    power=pow(poly,n)
    mask=(1<<width)-1
    cdf=0
    answers=[]
    for j in range(-3*n,3*n+1):
        cdf += power & mask
        power >>= width
        if not answers and 40*cdf>=total:
            answers.append(100*j/(3*n))
        if len(answers)==1 and 40*cdf>=39*total:
            answers.append(100*j/(3*n))
    require(power==0 and cdf==total and len(answers)==2)
    return answers


def audit(marginal_text, pair_text):
    items=list(csv.DictReader(io.StringIO(marginal_text)))
    pairs=list(csv.DictReader(io.StringIO(pair_text)))
    require(len(items)==49 and len(pairs)==42)
    groups=sorted({r["group"] for r in items})
    require(len(groups)==7 and len({(r["group"],r["metric"]) for r in items})==49)
    medals={}
    for r in items:
        v=values(r)
        require(len(v)==75)
        p=mean(v)/3
        check(r,"rate_pct",100*p)
        check(r,"competition_sd_pp",sd(v))
        check(r,"cell_iid_sd_pp",100*sqrt(p*(1-p)/225))
        if r["metric"]=="any_medal":
            medals[r["group"]]=r
    require(len(medals)==7)
    stats={}
    missing=sum(int(r["missing"]) for r in medals.values())
    for row in pairs:
        n=int(row["n"])
        tag=(row["left"],row["right"],row["mode"])
        a,b,d=values(row,"left_bins"),values(row,"right_bins"),values(row,start=-3)
        require(len(d)==len(a)==len(b)==n and sum(a)-sum(b)==sum(d))
        require(tag not in stats and 0<n<=75)
        if tag[2]=="padded":
            require(n==75 and a==values(medals[tag[0]]) and b==values(medals[tag[1]]))
        lo,hi=quantiles(d)
        independent=hypot(sd(a),sd(b))
        check(row,"q025_pp",lo)
        check(row,"q975_pp",hi)
        check(row,"gap_pp",100*mean(d)/3)
        check(row,"paired_sd_pp",sd(d))
        check(row,"independent_sd_pp",independent)
        stats[tag]=(n,sd(d),independent,100*mean(d)/3)
    # Identical data must yield a point mass at zero. A flip-symmetric
    # two-element example has a known three-point bootstrap distribution.
    require(quantiles([0]*75)==[0,0] and quantiles([-3,3])==[-100,100])
    padded=[stats[a,b,"padded"] for a,b in combinations(groups,2)]
    complete=[stats[a,b,"complete"] for a,b in combinations(groups,2)]
    def span(x):
        x=list(x)
        return [round(min(x),8),round(max(x),8)]
    return dict(reports=21,groups=7,competitions=75,observed_rows=1575-missing,
                missing_cells=missing,marginals=len(items),pairs=len(padded),
                paired_rows=len(pairs),padded_paired_sd_pp=span(x[1] for x in padded),
                padded_independent_sd_pp=span(x[2] for x in padded),
                padded_sd_ratio=span(x[1]/x[2] for x in padded),
                padded_paired_sd_smaller=sum(x[1]<x[2] for x in padded),
                complete_competitions=span(x[0] for x in complete),
                max_abs_gap_shift_pp=round(max(abs(a[3]-b[3]) for a,b in zip(padded,complete)),8))


if __name__=="__main__":
    result=audit((ROOT/"marginals.csv").read_text(),(ROOT/"paired.csv").read_text())
    print(json.dumps(result,indent=2))
