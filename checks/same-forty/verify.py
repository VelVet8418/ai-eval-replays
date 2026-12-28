"""Recompute all paired tests and decisions. Python standard library only."""
import argparse
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REVISION = "2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee"
SOURCES = {
    "base": ("64ed7b0e214a61699d69471c7e41af8cdaae8f800bf29c0041837782b5e409f2",
             "51ad60c2b1456c51969eba23fcc400a60271fcac7da94cb8c0c310a518c350f3",
             "1530a5ce416da95521683f148747a22b39dfec26d960c922c31a280fe0533c27"),
    "candidate": ("21e83c82a474cccdc6151ec9fecafb3ed3a2cddbc85d3aa57f703aa93522ab80",
                  "cb6f62ceaece05f49d5067b277cb7e3bec7db0d7bf93154499a775d54d05ce5a",
                  "be3219fdcb02631f3aea300eed8f3e86255232e8a0647a38dd9ca5e1fb63ceba")
}
PROBE = "4799c05c280f5db7f9ed6bf17061df958f7cdd12e58f8aa76a753893c4742e30"
SAME = "no clear difference"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(data):
    return sha256(data).hexdigest()


def load(path):
    raw = path.read_bytes()
    data = json.loads(raw)
    require(raw == encode(data) + b"\n", "expected canonical JSON without duplicate keys")
    return data


def scenarios():
    for wins in range(5, 10):
        for total in list(range(21)) + [-1, -2]:
            for genuine in range(max(0, total)+1):
                for flip in (0, 1):
                    yield wins, total, genuine, flip


def discordant_p(count):
    # All discordant results in this particular design favor the same side.
    return min(F(1), F(2, 1 << count))


def adjusted(p, other):
    # Closed testing for a family of two. Test the singleton and its intersection.
    if other is None:
        return p
    return max(p, min(F(1), 2*min(p, other)))


@lru_cache(None)
def stats(n, correct_low, correct_high, flip):
    require(0 <= correct_low <= correct_high <= n and n > 0, "score support")
    a, b = (correct_high, correct_low) if flip else (correct_low, correct_high)
    k = abs(b-a)
    mean = F(b-a,n+2)
    variance = (F(k+2, n+2)-mean**2)/(n+2)
    half = 1.959963984540054*sqrt(variance)
    ci = [round(100*max(-1, float(mean)-half),2),round(100*min(1, float(mean)+half),2)]
    return dict(questions=n, test="mcnemar_exact", b_wins=max(0,b-a), b_losses=max(0,a-b),
                ties=n-k, p_value=float(discordant_p(k)), ci95=ci,
                difference=round(100*(b-a)/n,2), score_a=round(100*a/n,2), score_b=round(100*b/n,2))


def higher(row, adjusted_p):
    if row is None or adjusted_p >= F(1,20):
        return SAME
    if row["ci95"][0] <= 0 <= row["ci95"][1]:
        return SAME
    return "A higher" if row["difference"] < 0 else "B higher"


def outcomes(key):
    wins, total, wrong, flip = key
    focal = stats(40,40-wins,40,flip)
    unscored = (0,0)
    if total == -1:
        peer = joint = None
    elif total == -2:
        peer = stats(40,0,20,flip)
        joint = None
        unscored = (20,20)
    else:
        misses = total-wrong
        unscored = (0,misses) if flip else (misses,0)
        peer = stats(40,40-total,40,flip)
        joint = stats(40-misses,40-total,40-misses,flip)
    p = F(focal["p_value"])
    q = F(peer["p_value"]) if peer else None
    q2 = F(joint["p_value"]) if joint else (None if peer is None else F(1))
    main, check = adjusted(p,q), adjusted(p,q2)
    base = higher(focal,main)
    candidate = base if base == higher(focal,check) else SAME
    complete = {**focal, "p_holm":float(main), "scored_only":None, "unscored_a":0, "unscored_b":0,
                "questions_not_fully_scored":0}
    second = None
    if peer:
        primary_peer = higher(peer, adjusted(q,p))
        clean_peer = higher(joint, adjusted(q2,p))
        second = {**peer,"p_holm":float(adjusted(q,p)), "unscored_a":unscored[0],
                  "unscored_b":unscored[1],"questions_not_fully_scored":sum(unscored),
                  "scored_only":joint if sum(unscored) else None,
                  "verdict":primary_peer if primary_peer == clean_peer else SAME}
    return complete, second, base, candidate, float(check)


def read_row(record, pair, key):
    require(type(pair) is list and len(pair)==6 and
            all(type(n) is int for n in pair[:4]) and tuple(pair[:4])==key, "scenario order")
    data = {}
    for name, pos in zip(("focus","peer"), pair[4:]):
        if pos is None:
            require(name=="peer" and key[1]==-1, "missing comparison")
            continue
        require(type(pos) is int and 0<=pos<len(record["table"]), "invalid row reference")
        data[name] = record["table"][pos]
    return data


def inspect_one(record, i, key, label):
    pair = record["rows"][i]
    data = read_row(record,pair,key)
    focal,other,prior,new,strict = outcomes(key)
    require(set(data)==({"focus","peer"} if other else {"focus"}), "extra row")
    expected = {**focal, "verdict":prior if label=="base" else new}
    for name, goal in (("focus",expected),("peer",other)):
        if goal is None:
            continue
        got = data[name]
        require({k:v for k,v in got.items() if k!="notes"}==goal,
                f"observed fields for {name}, {key} on {label}")
        require(isinstance(got.get("notes"),list), "notes")
    if label=="candidate" and prior!=new:
        require("p Holm 0.0625" in " ".join(data["focus"]["notes"]), "missing explanation")
    else:
        require(not data["focus"]["notes"], "unexpected explanation")
    return data, strict


def verify_record(record, label):
    require(set(record)=={"fixture","models","module","presets","probe","pytest","python","rows",
                          "stream","table"}, "record keys")
    require(type(record["python"]) is str and type(record["pytest"]) is str, "runtime types")
    require(type(record["models"]) is int and type(record["rows"]) is list and
            type(record["table"]) is list, "record types")
    module,fixture,stream = SOURCES[label]
    require(record["module"]==module and record["fixture"]==fixture and record["probe"]==PROBE,
            "source hashes")
    require(len(record["rows"])==2330 and record["models"]==239, "coverage")
    require(record["presets"]=="7e8ad65c1df44ba38614c66b8bfc5f4c4e70bf521c68588f11da4b4ddc0296ed",
            "fixture profiles")
    require(len({encode(row) for row in record["table"]})==len(record["table"]), "duplicate value record")
    seen, h, decisions = set(), sha256(), []
    for i,key in enumerate(scenarios()):
        data, strict = inspect_one(record,i,key,label)
        h.update(encode([*key,data])+b"\n")
        seen.update(n for n in record["rows"][i][4:] if n is not None)
        decisions.append((data,strict))
    require(seen==set(range(len(record["table"]))), "unused observation")
    require(h.hexdigest()==record["stream"]==stream, "field stream")
    return decisions


def verify(doc):
    require(set(doc)=={"revision","runs","base","candidate"}, "document keys")
    require(doc["revision"]==REVISION and digest((ROOT/"forty_probe.py").read_bytes())==PROBE, "pin")
    base, revised = (verify_record(doc[k],k) for k in ("base","candidate"))
    for k in SOURCES:
        require((doc[k]["python"],doc[k]["pytest"])==("3.12.4","9.1.1"), "reference runtime")
    envs = doc["runs"]
    present = {(r["platform"],r["python"]) for r in envs}
    require(len(envs)==len(present)==3 and present==
            {("Linux","3.11.14"),("Linux","3.12.4"),("Windows","3.12.4")}, "platforms")
    for entry in envs:
        require(set(entry)=={"base","candidate","platform","python","pytest"}, "runtime fields")
        require(entry["pytest"]==("9.2.0" if entry["platform"]=="Windows" else "9.1.1"),
                "pytest version")
        for label, (_,_,stream) in SOURCES.items():
            require(set(entry[label])=={"stream","rows_hash"}, "runtime hashes")
            r = doc[label]
            require(entry[label]["stream"]==stream and
                    entry[label]["rows_hash"]==digest(encode([r["rows"],r["table"]])), "cross-platform")
    moved = Counter()
    for key, (old,_), (new,_) in zip(scenarios(),base,revised):
        require(old.get("peer")==new.get("peer"), "neighbor output")
        a,b = old["focus"],new["focus"]
        changed = {k for k in a if a[k]!=b[k]}
        if changed:
            require(changed=={"verdict","notes"} and b["verdict"]==SAME, "unexpected change")
        wins,total,wrong,flip = key
        require(bool(changed)==(wins==6 and (total==-2 or total>=7 and wrong<7)), "transition boundary")
        moved[(a["verdict"],b["verdict"])] += 1
    require(moved=={("B higher","B higher"):805, ("A higher","A higher"):805, (SAME,SAME):522,
                    ("A higher",SAME):99, ("B higher",SAME):99}, "verdict counts")
    return base,revised


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--compare",metavar=("VERSION","PATH"),nargs=2)
    args = p.parse_args()
    document = load(ROOT/"observations.json")
    verify(document)
    if args.compare:
        version, path = args.compare
        require(version in SOURCES,"choose base or candidate")
        verify_record(load(Path(path)),version)
        print(version, "rerun matches the pinned observations")
    print("Verified 2,330 paired settings, 198 changed decisions,"
          f" 1,610 retained wins and 522 unchanged inconclusive results on {len(document['runs'])} hosts/runtimes.")


if __name__=="__main__":
    main()
