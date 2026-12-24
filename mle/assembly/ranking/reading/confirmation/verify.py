"""Offline reading experiment. Reconstruct the confirmation and two paired comparisons."""
from pathlib import Path
from collections import Counter, defaultdict
from math import comb
from random import Random
import hashlib, json, re, sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from plan import jobs, cases, VARIANTS, fingerprint, original_cases, fields, MAX_TOKENS, MODEL

PLAN = "e45f3413e861f8c776f6f856adc2d7bf695c8560db3984398683ceddab7006ac"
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
    assert len(tables)==216 and len(src)==108
    old = list(original_cases())
    old_tables = {t for _,_,_,a,b in old for t in (a,b)}
    assert len(old_tables) == 288 and not tables.intersection(old_tables)
    formatted = set()
    for _,k,_,a,b in old + list(cases()):
        p,q = fields(a,k)[1:], fields(b,k)[1:]
        formatted.add((k, *sorted((p,q))))
    assert len(formatted) == 252
    all_jobs = jobs()
    for task in all_jobs:
        gold=src[task["case"]]
        assert task["expected"] == (gold.translate(SWAP) if task["swapped"] else gold)
    assert PLAN == fingerprint()
    # Ensure the compact sequences are exactly the same selected bits.
    lookup = {(j["case"], j["swapped"], j["kind"]): j for j in all_jobs}
    for idx,k,_,a,b in cases():
        for flipped, sides in enumerate(((a,b), (b,a))):
            compact = lookup[idx,flipped,"bits"]["prompt"].splitlines()[1:5]
            spaced = lookup[idx,flipped,"prefixes"]["prompt"].splitlines()[-5:-1]
            assert len(compact) == len(spaced) == 4
            for m, (line, grouped) in enumerate(zip(compact, spaced)):
                prefix, seq = line.split(": ")
                assert prefix == ("Left" if m < 2 else "Right") + (" Occurrence" if m%2==0 else " File")
                assert grouped.split(": ")[0] == prefix
                assert seq == grouped.split(": ")[1].replace(" ", "")
                assert re.fullmatch("[01]{"+str(4*k)+"}", seq)
                assert seq.count("1") == score(sides[m//2],k)[m%2]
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



def replay(records):
    groups = gather(records, "holdout")
    assert len(records) == 648 and len(groups) == 3
    assert MAX_TOKENS == 2304 and MODEL == "glm-5.3-flash"
    assert all(r["input"] <= 500 and r["output"] <= MAX_TOKENS for r in records)
    errors = Counter(str(v) for r in records for v in r["previous"])
    attempts = sum(errors.values()) + len(records)
    assert attempts <= 695
    return dict(model=MODEL, output_cap=MAX_TOKENS, pairs=108, requests=len(records),
                attempts=attempts, retry_status=dict(errors),
                consumed={k:sum(r[k] for r in records) for k in ("input","output")},
                arms={v:summary(group) for v,group in groups.items()},
                primary=paired(groups["prefixes"],groups["rows"],True),
                exploratory=paired(groups["bits"],groups["prefixes"],True))


def main():
    import gzip
    from datetime import datetime
    def content(name):
        return (HERE/name).read_bytes().replace(b"\r\n",b"\n")
    def sha(raw):
        return hashlib.sha256(raw).hexdigest()
    frozen=json.loads(content("freeze.json"))
    assert sha(content("freeze.json"))=="8cf0a2100d91963040c75529428d4bbc6737b910126a746d147a241330acd5a0"
    assert frozen["plan"]==PLAN and frozen["pairs"]==108 and frozen["prompts"]==648
    assert frozen["generator"]==sha(content("plan.py"))
    assert frozen["protocol"]==sha(content("protocol.md"))
    raw=gzip.decompress((HERE/"labels.json.gz").read_bytes())
    assert sha(raw)=="d1b5efafefe21d77d01442d7e3cde43db1bec88902383f3cd0c780f9285b9659", "label bytes"
    timeline=json.loads(content("timeline.json"))
    assert sha(content("timeline.json"))=="16a0512d5d7caf434074437e773d79b85baabd1bda3910e9befefb9750fcb8dc"
    assert timeline["frozen"]==frozen["frozen"]
    assert datetime.fromisoformat(timeline["frozen"]) < datetime.fromisoformat(timeline["first_start"]) < datetime.fromisoformat(timeline["last_end"])
    result=replay(json.loads(raw))
    assert timeline["attempts"]==result["attempts"]
    assert json.dumps(result,sort_keys=True)==json.dumps(json.loads(content("result.json")),sort_keys=True)
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Keep assertions enabled.")
    main()
