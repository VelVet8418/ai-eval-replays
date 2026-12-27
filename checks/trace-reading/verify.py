"""Reconstruct the completeness labels and both prompt schedules. Standard library only."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PINS = {
    "pilot.json":"05f13069413ea0a93fc53618458bd126e5730bd5355187a77519650a20de977c",
    "cap-32.json":"a257686b728498c702a5101195da1fb4aefa94e1160e45db834656dc38939beb",
    "cap-256.json":"2cb67b18cf0171da1a10df11a9f0fb15f325c1596d524e5cfe55197f6a690386",
    "design.py":"28b0cfb45773d181ab82a608bae7c5288fd5958592dac48a4cd46169b25c146e",
}
MODEL = "glm-5.3-flash"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False)


def read(name):
    raw = (HERE / name).read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], name)
    return raw


def truth(row):
    items = row["traces"]
    require(type(row["total"]) is int and row["total"] - len(items) in (0, 1), "trace count")
    require(all(type(v) is int and v in (0, 1) or v == "X" for v in items), "value")
    scored = [x for x in items if x != "X"]
    require(scored and round(100 * sum(scored) / len(scored), 2) == row["accuracy"], "percentage")
    return "M" if row["total"] > len(items) else "C"


def identify(system, request, answer):
    h = sha256((system + "\n" + request["prompt"]).encode()).hexdigest()
    require(h == answer["id"] == request["id"], "prompt identity or response order")
    require(answer["status"] == 200 and answer["model"] == MODEL and
            type(answer["tokens"]) is int and answer["tokens"] > 0 and
            type(answer["characters"]) is int and answer["characters"] >= 0, "response metadata")


def score(gold, predicted):
    return ("invalid" if predicted is None else "correct" if gold == predicted else
            "missed" if gold == "M" else "alarm")


def pilot(doc):
    plan = doc["plan"]
    require(plan["model"] == MODEL and plan["temperature"] == 0.1 and
            plan["thinking"] == "disabled" and doc["max_tokens"] == 200, "pilot configuration")
    rows = plan["examples"]
    require(len(rows) == 48 and len({compact(r) for r in rows}) == 48, "pilot data")
    require(Counter(truth(r) for r in rows) == {"C":32, "M":16}, "pilot balance")
    require({r["total"] for r in rows} == {3,4,5,6,8,10,12,16}, "pilot sizes")
    arms = defaultdict(Counter)
    seen = set()
    paired = defaultdict(dict)
    for q, a in zip(plan["batches"], doc["responses"], strict=True):
        identify(plan["system"], q, a)
        arm = q["arm"]
        require(arm in ("raw","counted") and q["order"] in (0,1), "arm")
        labels = a["labels"]
        require(a["finish"] == "stop", "pilot stop")
        require((labels is None and a["characters"] != 6) or
                (isinstance(labels,str) and len(labels) == a["characters"] == 6 and
                 set(labels) <= set("CM")), "pilot format")
        require(len(q["indices"]) == 6, "batch width")
        for i, part, pred in zip(q["indices"], q["prompt"].splitlines(), labels or [None]*6, strict=True):
            item = dict(rows[i])
            if arm == "counted":
                item["saved"] = len(item["traces"])
            require(compact(item) == part, "pilot prompt")
            key = (q["order"], i)
            require((key, arm) not in seen, "repeated trial")
            seen.add((key, arm))
            gold = truth(item)
            paired[key][arm] = score(gold, pred)
            arms[arm][paired[key][arm]] += 1
    require(len(seen) == 192 and len(paired) == 96, "pilot coverage")
    require(arms == {"raw":{"correct":56,"alarm":14,"missed":8,"invalid":18},
                     "counted":{"correct":53,"alarm":24,"missed":13,"invalid":6}}, "pilot totals")
    matched = Counter((v["raw"] == "correct", v["counted"] == "correct")
                      for v in paired.values() if "invalid" not in v.values())
    return matched


def single(doc, plan, cap):
    if cap == 256:
        plan.update(max_tokens=256, primary="Descriptive supplement, repeat all 108 requests "
                    "with a 256-token cap, report invalid and wrong separately.")
    require(sha256((compact(plan)+"\n").encode()).hexdigest() == doc["plan_sha256"], "plan")
    require(doc["max_tokens"] == plan["max_tokens"] == cap and plan["model"] == MODEL, "cap")
    rows = plan["records"]
    require(len(rows) == 36 and {v["total"] for v in rows} == {7,9,11,13,15,17}, "held-out sizes")
    require(Counter((x["total"], x["family"], truth(x)) for x in rows) ==
            Counter((n,f,c) for n in range(7,18,2) for f in ("flat","mixed","unscored")
                    for c in "CM"), "balance")
    seen = set()
    arms = defaultdict(Counter)
    for q, a in zip(plan["requests"], doc["responses"], strict=True):
        identify(plan["system"], q, a)
        i, arm = q["row"], q["arm"]
        require((i,arm) not in seen, "duplicate row")
        seen.add((i,arm))
        r = rows[i]
        src = json.loads(q["prompt"])
        fields = {"raw":"total traces accuracy", "last":"total traces accuracy saved",
                  "adjacent":"total saved traces accuracy"}[arm].split()
        require(list(src) == fields and src.get("saved", len(r["traces"])) == len(r["traces"]), "order")
        require(all(src[k] == r[k] for k in ("traces","total","accuracy")), "prompt record")
        if a["finish"] == "length":
            require(a["label"] is None and cap == 32, "truncation")
        else:
            require(a["finish"] == "stop" and a["label"] in ("C","M") and
                    a["characters"] == 1, "strict label")
        arms[arm][score(truth(src), a["label"])] += 1
    require(len(seen) == 108, "single coverage")
    counts = (34,33,34) if cap == 32 else (36,36,36)
    for arm, total in zip(("raw","last","adjacent"), counts, strict=True):
        require(arms[arm] == Counter(correct=total,invalid=36-total), "single outcomes")
    return counts


def main():
    read("design.py")
    make = runpy.run_path(str(HERE/"design.py"))["design"]
    matched = pilot(json.loads(read("pilot.json")))
    print("Pilot | 32 calls, 96 paired positions. Correct with raw / counted 56 / 53.")
    print("Both valid", sum(matched.values()), "raw only", matched[True,False],
          "counted only", matched[False,True], "both right", matched[True,True])
    for cap in (32,256):
        totals = single(json.loads(read(f"cap-{cap}.json")), make(), cap)
        print("Single | cap",cap,"out of 36 each",totals,"length stops", 108-sum(totals))


if __name__ == "__main__":
    main()
