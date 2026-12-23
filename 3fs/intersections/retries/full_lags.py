"""An independent full-lag cross-check of the double-edge exclusions."""
if not __debug__:
    raise SystemExit("Enable assertions")
from itertools import product,combinations
from functools import lru_cache
from math import gcd,prod,isqrt
from collections import Counter


def partitions(v):
    tab=[set() for i in range(v+1)]
    tab[0].add(())
    for n in range(2,v+1):
        for j in range(n,v+1):
            tab[j].update(x+(n,) for x in tab[j-n])
    return sorted(x for x in tab[v] if 2 in x)


@lru_cache(None)
def segments(m,n):
    g=gcd(m,n)
    if g>16: raise AssertionError((m,n,g))
    return {tuple((n//g)*sum(w[i]*w[(i+h)%g] for i in range(g)) for h in range(m))
            for w in product(range(2),repeat=g)}


def possible(shape,m,k,c):
    target=[c]*m
    target[0]=k
    target[1]+=1
    target[-1]+=1
    states={((0,)*m,())}
    for i,n in enumerate(shape):
        next_states=set()
        for old,path in states:
            for incr in segments(m,n):
                z=tuple(a+b for a,b in zip(old,incr))
                if all(a<=b for a,b in zip(z,target)):
                    next_states.add((z,path[:shape.index(n)]+tuple(sorted(path[shape.index(n):]+(incr[0],)))))
        states=next_states
        if not states:break
    return {tuple(sorted(zip(shape,path))) for z,path in states if list(z)==target}


def det(shape,k,c):
    d=k-c
    def f(n):
        x,y=2,d
        for _ in range(n):
            x,y=y,d*y-x
        return x-2*(-1)**n
    return prod(f(n) for n in shape)*k*k//(d+2)


def gram(shape,k,c):
    rows=[]
    for n in shape:
        ids=list(range(len(rows),len(rows)+n))
        for i,idx in enumerate(ids):
            row=[c]*sum(shape)
            row[idx]=k
            row[ids[i-1]]+=1
            row[ids[(i+1)%n]]+=1
            rows.append(row)
    return rows


def echelon(rows,p):
    a=[r.copy() for r in rows]
    pivots=[]
    mult=1
    for j in range(len(a)):
        h=len(pivots)
        for i in range(h,len(a)):
            if a[i][j]%p:
                if i!=h:
                    a[i],a[h]=a[h],a[i]
                    mult*=-1
                mult*=a[h][j]
                for t in range(h+1,len(a)):
                    coeff=a[t][j]*pow(a[h][j],-1,p)
                    a[t]=[(x-coeff*y)%p for x,y in zip(a[t],a[h])]
                pivots.append(j)
                break
    return pivots,mult%p


def check(v,k,c,p):
    counts=Counter()
    for shape in partitions(v):
        counts["shapes"]+=1
        states={}
        for m in sorted(set(shape)):
            states[m]=possible(shape,m,k,c)
            if not states[m]:break
        else:
            counts["period"]+=1
            D=det(shape,k,c)
            if isqrt(D)**2!=D:continue
            counts["square"]+=1
            gram0=gram(shape,k,c)
            cols,_=echelon(gram0,p)
            r=v-len(cols)
            M=[[gram0[i][j] for j in cols] for i in cols]
            pivots,u=echelon(M,p)
            assert len(pivots)==len(cols)
            if D%p**r==0 and D%p**(r+1)!=0 and r%2==0 and ((-1)**(r//2)*u)%p not in {x*x%p for x in range(p)}:
                print("non-square",shape,p,r,u)
                continue
            counts["modular"]+=1
            allowed={m:{sum(w for n,w in z if n==2) for z in options} for m,options in states.items()}
            total={0}
            for m in shape:
                for _ in range(m):
                    total={x+y for x in total for y in allowed[m]}
            if k*shape.count(2)*2 not in total:continue
            counts["weight"]+=1
            print(shape,{m:[tuple(x[1] for x in t) for t in terms] for m,terms in states.items()})
    print(v,counts)
    return counts

assert check(29,6,1,7)==Counter(shapes=574,period=11,square=6,modular=3,weight=1)
assert check(31,14,6,5)==Counter(shapes=847,period=2,square=1)

# A direct control for the period identity on an actual nonsimple window.
from pathlib import Path
def control():
    data=Path(__file__).with_name("witness.txt").read_text(encoding="ascii").splitlines()
    shape=(2,3,6,6,6)
    order=[]
    for n in shape:
        first=len(order)
        order.extend(first+(i+1)%n for i in range(n))
    for k,c in ((10,4),(13,7)):
        rows=[[int(z)^(k==13) for z in line] for line in data]
        assert [[sum(x*y for x,y in zip(a,b)) for a in rows] for b in rows]==gram(shape,k,c)
        hist=Counter()
        for x in zip(*rows):
            w=x
            corr=[]
            for h in range(1,24):
                w=tuple(w[i] for i in order)
                if w==x:break
                corr.append(sum(a*b for a,b in zip(x,w)))
            else:
                raise AssertionError("missing period")
            hist[h]+=1
            assert corr==[c+(j==1)+(j==h-1) for j in range(1,h)]
        assert hist==Counter({2:2,3:3,6:18})
        print("control",k,hist)
control()
