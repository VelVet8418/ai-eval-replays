"""Offline rectangle-count certificates for fully allocated EC placement windows."""
import argparse
from collections import Counter
import csv
import io
import json
from itertools import combinations, product
from math import isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pairs(n):
    return n*(n-1)//2


def window(v,k,r,lb=1,ub=0):
    """Regular placements only. lb and ub are relaxations of two active hard bounds."""
    assert all(type(x) is int for x in (v,k,r,lb,ub))
    assert 2 <= k < v and r >= 1 and v*r % k == 0
    b = v*r//k
    s = r*(k-1)
    q = (s+v-2)//(v-1)
    L,U = max(0,q-lb),min(r,q+ub)
    out = dict(v=v,k=k,r=r,b=b,lb=lb,ub=ub,L=L,U=U)
    if s < (v-1)*L:
        return dict(out,group_min2="",disk_max2="",result="floor")
    if s > (v-1)*U:
        return dict(out,group_min2="",disk_max2="",result="cap")
    h,t = divmod(k*(r-1),b-1)
    lower = b*((b-1)*pairs(h)+t*h)
    w,z = divmod(s-(v-1)*L,U-L) if U>L else (0,0)
    upper = v*((v-1-w)*pairs(L)+w*pairs(U)+L*z+pairs(z))
    return dict(out,group_min2=lower,disk_max2=upper,result="rectangle" if lower>upper else "open")


def automatic(v,k):
    """First admissible EC degree with min_r=1 and bibd_only=False."""
    return next(r for r in range(1,100) if v*r%k==0 and r*(k-1)>=v-1)


def enumerate_rows(v,k,r):
    b=v*r//k
    masks=[sum(1<<j for j in subset) for subset in combinations(range(b),r)]
    masks.sort()
    columns=[[j for j in range(b) if (m>>j)&1] for m in masks]
    remaining=[k]*b
    used=[]
    by_bounds={}
    count=0
    nodes=0

    def visit(first,lo,hi):
        nonlocal count,nodes
        nodes += 1
        n=v-len(used)
        if n==0:
            assert not any(remaining)
            count += 1
            by_bounds.setdefault((lo,hi),tuple(used))
            return
        required=sum(1<<j for j,d in enumerate(remaining) if d==n)
        forbidden=sum(1<<j for j,d in enumerate(remaining) if d==0)
        # The first disk's r slots may be renamed to the first r labels.
        for i in range(first, len(masks) if used else 1):
            m=masks[i]
            if m&required != required or m&forbidden:continue
            a,z=lo,hi
            for other in used:
                overlap=(m&other).bit_count()
                if overlap<a:a=overlap
                if overlap>z:z=overlap
            for j in columns[i]:remaining[j]-=1
            used.append(m)
            visit(i,a,z)
            used.pop()
            for j in columns[i]:remaining[j]+=1
    visit(0,r,0)
    return count,nodes,by_bounds


def verify_witness(v,k,r,lo,hi,groups):
    assert v*r==k*len(groups)
    assert all(len(group)==len(set(group))==k and set(group)<=set(range(v)) for group in groups)
    assert all(sum(i in g for g in groups)==r for i in range(v))
    assert all(lo<=sum(i in g and j in g for g in groups)<=hi for i,j in combinations(range(v),2))


def to_groups(rows,b):
    return [[i for i,m in enumerate(rows) if (m>>j)&1] for j in range(b)]


def grid():
    cases,examples = [],{}
    total = shapes = 0
    for v in range(3,11):
        for k in range(2,v):
            for r in range(1,v+1):
                if v*r%k or v*r//k>6:
                    continue
                count,_,types = enumerate_rows(v,k,r)
                assert count
                shapes += 1
                total += count
                for lb,ub in product(range(3),repeat=2):
                    entry = window(v,k,r,lb,ub)
                    a,c = entry["L"],entry["U"]
                    witness = next((row for (x,y),row in types.items() if x>=a and y<=c),None)
                    assert witness is None or entry["result"]=="open"
                    if witness is not None:
                        groups = to_groups(witness,v*r//k)
                        verify_witness(v,k,r,a,c,groups)
                        if (v,k,r,lb,ub) in {(8,4,2,1,1),(8,4,3,1,1),(8,4,3,2,0),(10,5,3,1,0)}:
                            examples[str((v,k,r,lb,ub))] = groups
                    cases.append(dict(entry,representatives=count,feasible=int(witness is not None)))
    assert len(examples)==4
    assert window(8,4,2)["result"]==window(8,4,3)["result"]=="rectangle"
    tight = window(10,5,3)
    assert tight["group_min2"]==tight["disk_max2"]==30
    assert window(8,4,3,1,-1)["result"]=="cap"
    return cases,examples,dict(shapes=shapes,representatives=total,windows=len(cases),
        by_result=dict(Counter(x["result"] for x in cases)),
        feasible=sum(x["feasible"] for x in cases),
        feasible_rejected=sum(x["feasible"] and x["result"]!="open" for x in cases),
        open_but_impossible=sum(not x["feasible"] and x["result"]=="open" for x in cases))


def limits():
    # Five groups instead of six. Degrees are now upper bounds.
    rows = ["012","123","234","034","01","04","12","34"]
    assert all(len(set(r))==len(r)<=3 for r in rows)
    assert all(sum(str(j) in r for r in rows)==4 for j in range(5))
    assert max(len(set(a)&set(b)) for a,b in combinations(rows,2))<=2
    # The first window at (22,7) forces every disk pair to occur twice.
    # The determinant of the square incidence Gram matrix must be a square.
    v,k = 22,7
    r = automatic(v,k)
    entry = window(v,k,r)
    assert (r,entry["b"],entry["U"],entry["result"])==(7,22,2,"open")
    assert r*(k-1)==(v-1)*entry["U"]
    determinant = (r-entry["U"])**(v-1)*(r+(v-1)*entry["U"])
    assert isqrt(determinant)**2 != determinant
    return dict(partial_memberships=rows,missed_impossibility=entry,gram_determinant=determinant)


def csv_text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def products():
    windows,examples,summary = grid()
    initial = [window(v,k,automatic(v,k)) for v in range(3,33) for k in range(2,v)]
    assert len(initial)==465 and all(x["result"] in ("open","rectangle") for x in initial)
    assert automatic(8,4)==3
    report = dict(enumeration=summary,automatic_initial=dict(Counter(x["result"] for x in initial)),
                  groups_by_v_k_r_lb_ub=examples,limits=limits())
    return {"small.csv":csv_text(windows),"initial.csv":csv_text(initial),
            "certificates.json":json.dumps(report,indent=2)+"\n"}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    for name,value in products().items():
        if args.check:
            assert (HERE/name).read_text(encoding="utf8")==value,name
        else:
            (HERE/name).write_bytes(value.encode())
    print(json.loads(value)["enumeration"])
    print(json.loads(value)["automatic_initial"])
