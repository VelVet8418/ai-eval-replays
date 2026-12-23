"""Recompute the reading audit offline. No API or third-party dependencies."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import median

HERE = Path(__file__).resolve().parent
FROZEN = "ee3504a4ad8c09f21e3843eaa67c987332723de57fa421d600e771d938fd427c"


def timings(path):
    with path.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 356
    assert all(r["host"] == "linux" for r in rows if r["v"] == "127")
    assert all(r["first"] == ("base" if int(r["pair"]) % 2 else "fixed") for r in rows)
    assert any(int(r["fixed_cpu_ns"]) == 0 for r in rows)
    for phase, clock, target in (("method", "wall", (6, 236.79, 249.33, 522.26, 53.47)),
                                 ("method", "cpu", (6, 196.18, 195.18, 209.23, 21.42)),
                                 ("validation", "wall", (4, 2.32, 2.33, 2.50, 73.97))):
        sample = [r for r in rows if (r["phase"], r["batch"], r["v"]) == (phase, "2", "127")]
        sample.sort(key=lambda x: int(x["pair"]))
        assert [int(x["pair"]) for x in sample] == list(range(1, len(sample)+1))
        a = [int(r[f"base_{clock}_ns"]) for r in sample]
        b = [int(r[f"fixed_{clock}_ns"]) for r in sample]
        ratios = [x/y for x, y in zip(a, b, strict=True)]
        actual = (len(sample), round(median(ratios), 2), round(median(a)/median(b), 2),
                  round(max(ratios), 2), round(a[0]/1e9, 2))
        assert actual == target
        if phase == "method" and clock == "wall":
            assert ratios[0] == max(ratios)


def audit():
    raw = (HERE/"questions.json").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == FROZEN
    plan = json.loads(raw)
    claims = plan["claims"]
    assert plan["model"] == "glm-5.3-flash" and plan["workers"] == 2
    rng = random.Random(plan["seed"])
    for n in range(1, 13):
        a, b = [claims[f"{n:02}{suffix}"] for suffix in "ab"]
        assert a["topic"] == b["topic"] and a["statement"] != b["statement"]
        keys = ["Y", "N"]
        rng.shuffle(keys)
        assert keys == [a["key"], b["key"]]
    jobs = [[arm, key] for key in claims for arm in plan["facts"]]
    rng.shuffle(jobs)
    assert plan["jobs"] == jobs and len(jobs) == 48
    records = [json.loads(line) for line in (HERE/"labels.jsonl").read_bytes().splitlines()]
    assert len(records) == 48
    by_id = {}
    for index, label in records:
        assert type(index) is int and 0 <= index < 48 and index not in by_id
        assert label in ("Y", "N", "invalid", "failed")
        by_id[index] = label
    responses = {(arm, key): by_id[i] for i, (arm, key) in enumerate(jobs)}
    result = {"questions_sha256": FROZEN, "requested_model": plan["model"], "calls": len(jobs)}
    outcome = {}
    for arm in ("brief", "detail"):
        totals = Counter()
        for key, claim in claims.items():
            observed = responses[arm, key]
            match = observed == claim["key"]
            outcome[arm, key] = match
            if observed in ("Y", "N"):
                totals["valid"] += 1
                if match:
                    totals["correct"] += 1
                else:
                    totals["false_support" if observed == "Y" else "false_rejection"] += 1
            else:
                totals[observed] += 1
        both = sum(outcome[arm, f"{i:02}a"] and outcome[arm, f"{i:02}b"] for i in range(1, 13))
        result[arm] = {k: totals[k] for k in ("valid", "correct", "invalid", "failed",
                                               "false_support", "false_rejection")}
        result[arm]["both_correct_of_12"] = both
        result[arm]["not_correct"] = [k for k in claims if not outcome[arm, k]]
    result["by_statement"] = dict(Counter(
        ("both" if outcome["detail", k] else "brief_only") if outcome["brief", k]
        else ("detail_only" if outcome["detail", k] else "neither") for k in claims))
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--timings", type=Path)
    args = parser.parse_args()
    if args.timings:
        timings(args.timings)
    summary = audit()
    assert summary == json.loads((HERE/"summary.json").read_bytes())
    print(json.dumps(summary, ensure_ascii=False, indent=2))
