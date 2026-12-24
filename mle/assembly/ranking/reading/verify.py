"""Offline reading experiment. Reconstruct prompts, labels, selection and paired holdout scores."""
from pathlib import Path
from collections import Counter, defaultdict
from math import comb
from random import Random
import hashlib, json, re, sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plan import jobs, cases, VARIANTS, fingerprint

PLAN = "9f4006717ebf51f145173b25b024ae7ba453aa0e8dd76d838ce8d3ce9576ff46"
SWAP = str.maketrans("LRT", "RLT")


def check_gold():
    # Row-stream counter with four independent slot counters. No column compaction.
    def score(rows, k):
        seen = [0] * 4
        packed = original = 0
        for position, row in enumerate(rows):
            for j,v in enumerate(row):
                if v == "-":
                    continue
                if v == "1":
                    original += int(position < k)
                    packed += int(seen[j] < k)
                seen[j] += 1
        assert max(seen) >= k
        return packed, original
    src = {}
    tables = set()
    for idx,k,split,a,b in cases():
        assert a not in tables and b not in tables and a != b
        tables.update([a,b])
        src[idx] = "".join("TLR"[(l>r)-(l<r)] for l,r in zip(score(a,k),score(b,k)))
    assert len(tables)==288 and len(src)==144
    all_jobs = jobs()
    for task in all_jobs:
        gold=src[task["case"]]
        assert task["expected"] == (gold.translate(SWAP) if task["swapped"] else gold)
    assert PLAN == fingerprint()
    return all_jobs


def percentile(values, q):
    both = sorted(values)
    pos = (len(both)-1)*q
    i = int(pos)
    return round(both[i] + (pos-i)*(both[min(i+1,len(both)-1)]-both[i]), 6)


def pair_data(rows):
    pairs = defaultdict(list)
    for task, r in rows:
        pairs[task["case"]].append((task,r))
    result={}
    for idx,both in sorted(pairs.items()):
        (j,x),(k,y)=sorted(both,key=lambda v:v[0]["swapped"])
        assert (j["swapped"],k["swapped"])==(0,1)
        a,b=x["answer"],y["answer"]
        right = int(a==j["expected"])+int(b==k["expected"])
        result[idx]=(right==2, (j['k'],j['expected']),right,
                     bool(a and b and a.translate(SWAP)==b),bool(a and b))
    return result


def summary(rows):
    pairs=pair_data(rows)
    acc=Counter()
    for t,r in rows:
        e,a=t["expected"],r["answer"]
        acc["occurrence_ok"]+=int(bool(a) and a[0]==e[0])
        acc["file_ok"]+=int(bool(a) and a[1]==e[1])
        key="flip" if e in ("LR","RL") else "tie" if "T" in e else "strict"
        acc[key+"_n"]+=1
        acc[key+"_correct"]+=int(a==e)
    complete=sum(i[4] for i in pairs.values())
    return dict(prompts=len(rows), pairs=len(pairs),
          both_sides=sum(i[0] for i in pairs.values()), letters_exact=sum(i[2] for i in pairs.values()),
          swap_consistent=sum(i[3] for i in pairs.values()), both_parsed=complete,
          parsed=sum(r["answer"] is not None for _,r in rows),
          truncated=sum(r["finish"]=="length" for _,r in rows),
          output=sum(r["output"] for _,r in rows),input=sum(r["input"] for _,r in rows),
          tokens=sum(r["input"]+r["output"] for _,r in rows),
          p50_ms=percentile([r["ms"] for _,r in rows],.50),
          p95_ms=percentile([r["ms"] for _,r in rows],.95), **acc)


def gather(records, split):
    all_jobs=[j for j in check_gold() if j["split"]==split]
    assert len(records)==len(all_jobs)
    rows = defaultdict(list)
    for j,r in zip(all_jobs,records,strict=True):
        assert j["digest"]==r["digest"]
        assert set(r)==set("digest answer finish input output ms previous".split())
        assert r["finish"] in ("stop","length")
        assert r["answer"] is None or (re.fullmatch("[LRT]{2}",r["answer"]) and r["finish"]=="stop")
        assert all(type(r[k])==int and r[k]>0 for k in ("input","ms","output"))
        assert len(r["previous"])<=3 and all(x in (0,408,429,500,502,503,504) for x in r["previous"])
        rows[j["kind"]].append((j,r))
    assert set(rows)==set(VARIANTS)
    return {v:rows[v] for v in VARIANTS}


def select(dev):
    rows = gather(dev,"dev")
    scores = {v:summary(items) for v,items in rows.items()}
    winner = min(VARIANTS, key=lambda v:(-scores[v]["both_sides"], -scores[v]["letters_exact"],
                                         scores[v]["tokens"], VARIANTS.index(v)))
    return dict(plan=PLAN, n=len(dev), chosen=winner, development=scores,
                dev_sha256=hashlib.sha256(json.dumps(dev,sort_keys=True,separators=(",",":")).encode()).hexdigest())


def paired(a,b,bootstrap=False):
    a,b=pair_data(a),pair_data(b)
    assert a.keys()==b.keys()
    strata=defaultdict(list)
    for key,row in a.items():
        assert row[1]==b[key][1]
        strata[row[1]].append(int(row[0])-int(b[key][0]))
    assert len(strata)==18 and all(len(v)==6 for v in strata.values())
    changes=Counter(v for vs in strata.values() for v in vs)
    w,l=changes[1],changes[-1]
    out=dict(wins=w,losses=l,equal=changes[0],delta_pp=round(100*(w-l)/len(a),6))
    if bootstrap:
        # Two-sided binomial test on discordant source pairs, not individual orientations.
        out["sign_p"]=min(1.,2*sum(comb(w+l,i) for i in range(min(w,l)+1))/(2**(w+l)))
        r=Random(20261224)
        # keep the same set of 18 strata in all replications
        draws=[100*sum(sum(r.choices(grp,k=6)) for grp in strata.values())/len(a) for _ in range(20000)]
        out["bootstrap_pp"]=[percentile(draws,q) for q in (.025,.975)]
    return out


def analyze(records, selection, budget):
    dev,holdout=records["dev"],records["holdout"]
    assert selection==select(dev)
    all_rows=dev+holdout
    assert len(all_rows)==1152 and all(t["output"]<=budget for t in all_rows)
    previous=Counter(str(i) for r in all_rows for i in r["previous"])
    groups=gather(holdout,"holdout")
    scores={v:summary(group) for v,group in groups.items()}
    result=dict(budget=budget,model_requests=len(all_rows),retry_status=dict(previous),
                attempts=len(all_rows)+sum(previous.values()),
                consumed={k:sum(r[k] for r in all_rows) for k in ("input","output")},
                parsed=sum(r["answer"] is not None for r in all_rows),
                truncated=sum(r["finish"]=="length" for r in all_rows),
                chosen=selection["chosen"],holdout=scores,
                chosen_vs_rows=paired(groups[selection["chosen"]],groups["rows"],True))
    return result,groups


def replay(records):
    out,groups={},{}
    for budget,file in [(256,"selection.json"),(2304,"selection-high.json")]:
        choice=json.loads((HERE/file).read_bytes())
        key=str(budget)
        out[key],groups[key]=analyze(records[key],choice,budget)
    out["long_vs_short"]={v:paired(groups["2304"][v],groups["256"][v]) for v in VARIANTS}
    return out


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Keep assertions enabled.")
    import gzip
    raw=gzip.decompress((HERE/"labels.json.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest()=="cfa9d19ec645f9b6e6b0c09cb8c77d15e3f8de122a8a97b6776e170bff0989c3", "label bytes"
    data=json.loads(raw)
    assert set(data)=={"256","2304"}
    result=replay(data)
    assert result==json.loads((HERE/"result.json").read_bytes())
    print(json.dumps(result,sort_keys=True))
