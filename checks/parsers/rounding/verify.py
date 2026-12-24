"""Recompute geometry and compare the sanitized records, without upstream code."""
import json, math, hashlib
from itertools import product
from pathlib import Path
from fractions import Fraction
from collections import Counter

ROOT = Path(__file__).resolve().parent
CORE = (1024, 2048, 4096)


def require(cond):
    if not cond:
        raise ValueError("rounding check failed")


def shape(x,y,d):
    return (x,y,((x+d-1)//d+1)*((y+d-1)//d)+2)


def ceildiv(x,y):
    return (x+y-1)//y


def original(w,h,p,d):
    return shape(ceildiv(w,p),ceildiv(h,p),d)


def exact(w,h,b):
    # Search each monotone inequality independently. No square roots.
    def largest(ok,hi):
        lo=0
        require(ok(lo) and not ok(hi))
        while hi-lo>1:
            mid=(lo+hi)//2
            if ok(mid):
                lo=mid
            else:
                hi=mid
        return lo
    return (largest(lambda x:x*(x+1)*h<=b*w, b*w//h+1),
            largest(lambda y:y*(y*w+h)<=b*h,b+1))


def scaled(w,h,b,d,x,y):
    if not x:
        return shape(d,(b//2)*d,d)
    if not y:
        return shape((b-1)*d,d,d)
    factor=min(Fraction(d*x,w), Fraction(d*y,h))
    return shape(max(1,int(w*factor)),max(1,int(h*factor)),d)


def roots(caps,p,d,ratio,limit):
    result=set()
    for cap in caps:
        b=cap-2
        for i in range(1,b):
            for r in (Fraction(b,i*(i+1)),Fraction(i*i,b-i)):
                if not 1<=r*ratio or r>ratio:
                    continue
                w,h=r.denominator,r.numerator
                hi=limit//max(w,h)
                if not hi or original(w*hi,h*hi,p,d)[2]<=cap:
                    continue
                lo=0
                while hi-lo>1:
                    m=(hi+lo)//2
                    if original(w*m,h*m,p,d)[2]>cap:
                        hi=m
                    else:
                        lo=m
                result.add((w*hi,h*hi,p,d,cap))
    return result


def neighbors(selected):
    return {(w+x,h+y,p,d,cap) for w,h,p,d,cap in selected
            for x,y in ((1,0),(-1,0),(0,1),(0,-1)) if min(w+x,h+y)>0} - selected


def datasets():
    for cap in CORE:
        points=roots([cap],14,2,8,8192)
        yield 'roots_'+str(cap),sorted(points)
        yield 'neighbors_'+str(cap),sorted(neighbors(points))
    yield 'grid',product(range(64,8193,64),range(64,8193,64),[14],[2],CORE)
    wider=set()
    for p,d in ((14,1),(16,2),(14,3),(16,4)):
        wider.update(roots((6,32,64,128,256,512,1000,4095,8192,16384),p,d,32,32768))
    yield 'extended',sorted(wider)
    yield 'extended_neighbors',sorted(neighbors(wider))
    sizes=(1,13,14,15,16,17,240,360,480,512,720,768,1024,1080,1280,1440,1920,2048,2160,2560,3840,4096,4320,7680,8192,100000)
    yield 'fixed_sizes',product(sizes,sizes,(14,16),(1,2,3,4),(4,6,64,256,1024,2048,4096,8192))


def compute(check=None):
    totals={}
    records=[]
    for group,cases in datasets():
        tally=Counter()
        fingerprint=hashlib.sha256()
        for case in cases:
            w,h,p,d,cap=case
            b=cap-2
            tally['n']+=1
            prior=original(w,h,p,d)
            changed_axis=''
            if prior[2]<=cap:
                before=after=prior
            else:
                tally['fallback']+=1
                x,y=exact(w,h,b)
                ratio=h/w
                xf=math.sqrt(b/ratio+0.25)-0.5
                yf=xf*ratio
                a,c=int(xf),int(yf)
                before=scaled(w,h,b,d,a,c)
                after=scaled(w,h,b,d,x,y)
                if (a,c)!=(x,y):
                    require(x-a in (0,1) and y-c in (0,1))
                    if a!=x:
                        require(x*(x+1)*h==b*w)
                        changed_axis+='x'
                    if c!=y:
                        require(y*(y*w+h)==b*h)
                        changed_axis+='y'
                    tally['bound_'+changed_axis]+=1
                    if before==after:
                        if not min(a,c,x,y):
                            tally['extreme_same']+=1
                        elif min(Fraction(a,w),Fraction(c,h))==min(Fraction(x,w),Fraction(y,h)):
                            tally['other_axis']+=1
                        else:
                            tally['same_discrete']+=1
                    if before!=after:
                        tally['layout_'+changed_axis]+=1
                        if group.startswith('roots_'):
                            records.append([cap,w,h,changed_axis,x,y,*before,*after])
            require(min(before)>0 and min(after)>0 and max(before[2],after[2])<=cap)
            if check:
                check(group,case,before,after)
            if before!=after:
                tally['changed']+=1
                tally['token_'+('up' if after[2]>before[2] else 'down' if after[2]<before[2] else 'equal')]+=1
            fingerprint.update((','.join(map(str,(*case,*before,*after)))+'\n').encode())
        totals[group]=dict(tally,sha256=fingerprint.hexdigest())
    return dict(groups=totals,changed_roots=records)


def unique(items):
    obj=dict(items)
    require(len(obj)==len(items))
    return obj


def verify():
    record=json.loads((ROOT/'results.json').read_bytes(),object_pairs_hook=unique)
    data=record['summary']
    seen=set()
    affected=set()
    def audit(group,case,before,after):
        seen.add(case)
        if before!=after:
            affected.add(case)
            if group.startswith('roots_'):
                w,h,p,d,cap=case
                xf=math.sqrt((cap-2)/(h/w)+0.25)-0.5
                yf=xf*(h/w)
                x,y=exact(w,h,cap-2)
                value,goal=(xf,x) if int(xf)!=x else (yf,y)
                require(math.nextafter(value,math.inf)==goal)
    expected=compute(audit)
    require(len(seen)==144662 and len(affected)==278)
    require(sum(group['n'] for group in expected['groups'].values())==145029)
    require(json.dumps(data,sort_keys=True)==json.dumps(expected,sort_keys=True))
    require(len(expected['changed_roots'])==16)
    require(expected['groups']['grid']['changed']==12)
    counts=dict(base_diff=1379,grid_calls=49152,pr_diff=12,
                different_from_float_bound_policy=len(affected))
    checks={
        "test_geometry_is_stable":[8,56],
        "test_min_pixels_and_max_wh_ratio_change_the_layout":[1,4],
        "test_solve_resize_ratio_matches_exact_rational_floor":[4,20],
        "test_solve_resize_ratio_never_produces_zero_dimensions":[5,35]
    }
    reference=dict(diagnostics=counts,summary=expected,specs=checks)
    require(json.dumps(record,sort_keys=True)==json.dumps(reference,sort_keys=True))
    print("Verified 144662 unique geometry inputs, 278 policy differences and 16 core changes.")


if __name__=='__main__':
    verify()
