"""Recreate the prompts and score only the recorded answer classes, offline."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
PROMPT_SET = "25c1695a2deaba96edcb9b12539ce667203c04dc73d23822d2dab4ad9000a76e"
RECORDS = "201f3979b7057af73d776d4f5582c73ddf8049b3a98f8175f915b7c2ddf7db96"
FIELDS = ["digest", "answer_class", "finish", "failed_statuses"]
RULES = ("occurrence", "file", "unspecified")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_prompt(prompt):
    """Recover the actual matrix and rule from the text given to the model."""
    k = re.findall(r"first ([12]) positions PER TASK", prompt)
    block = re.findall(r"Rule: (occurrence|file|unspecified)\. Rows:\n((?:[01-]{4}\n){3})", prompt)
    check(len(k) == len(block) == 1, "Unexpected question format")
    rule, data = block[0]
    variant = "checklist" if "Before answering," in prompt else "plain"
    return int(k[0]), tuple(data.splitlines()), rule, variant


def oracle(k, rows):
    """Count a success iff its rank under the relevant rule is within the cap."""
    occurrence = file_count = 0
    for i, row in enumerate(rows):
        for col, symbol in enumerate(row):
            if symbol == "1":
                earlier_records = sum(rows[j][col] != "-" for j in range(i))
                occurrence += int(earlier_records < k)
                file_count += int(i < k)
    return {"occurrence": str(occurrence), "file": str(file_count),
            "unspecified": str(occurrence) if occurrence == file_count else "?"}


def questions(plan):
    lookup = {}
    scenarios = {}
    for task in plan["jobs"]():
        text = task["prompt"]
        h = sha256((plan["SYSTEM"] + "\n" + text).encode("utf-8")).hexdigest()
        check(h == task["digest"] and h not in lookup, "Duplicate or mismatched prompt")
        k, rows, rule, variant = read_prompt(text)
        check((rule, variant) == (task["contract"], task["variant"]), "Wrong condition")
        answer = oracle(k, rows)
        check(answer[rule] == task["expected"], "Reference answers disagree")
        scenario = (k, rows)
        check(scenarios.setdefault(scenario, task["case"]) == task["case"], "Inconsistent IDs")
        lookup[h] = (scenario, rule, variant, answer[rule])
    check(sha256("".join(sorted(lookup)).encode("ascii")).hexdigest() == PROMPT_SET,
          "Question set changed")
    check(len(lookup) == 144 and set(scenarios.values()) == set(range(24)), "Unexpected sample")
    strata = Counter((k, oracle(k, rows)["unspecified"] == "?") for k, rows in scenarios)
    check(len(strata) == 4 and set(strata.values()) == {6}, "Unbalanced strata")
    return lookup


def verify():
    plan = runpy.run_path(str(HERE / "plan.py"))
    check(plan["MODEL"] == "glm-5.3-flash", "Unexpected model identifier")
    lookup = questions(plan)
    raw = (HERE / "records.csv").read_bytes().replace(b"\r\n", b"\n")
    digest = sha256(raw).hexdigest()
    check(digest == RECORDS, "Observation table changed")
    reader = csv.DictReader(io.StringIO(raw.decode("ascii")))
    check(reader.fieldnames == FIELDS, "Invalid header")
    entries = list(reader)
    check([r["digest"] for r in entries] == sorted(lookup), "Expected one record per prompt")
    failed, invalid, scores = Counter(), Counter(), Counter()
    pairs = defaultdict(dict)
    for row in entries:
        scenario, rule, variant, expected = lookup[row["digest"]]
        check(None not in row and None not in row.values(), "Malformed observation")
        status = row["failed_statuses"]
        if status:
            failed.update(status.split("|"))
        value, finish = row["answer_class"], row["finish"]
        check(re.fullmatch(r"number_[0-9]|ambiguous|invalid", value), "Unknown class")
        check(finish in ("length", "stop"), "Unknown finish reason")
        if value == "invalid":
            invalid[(variant, rule, finish)] += 1
        target = "ambiguous" if expected == "?" else "number_" + expected
        hit = value == target
        check(variant not in pairs[scenario, rule], "Duplicate condition")
        pairs[scenario, rule][variant] = hit
        scores[variant, rule] += hit
    check(len(pairs) == 72 and all(set(v) == {"plain", "checklist"} for v in pairs.values()),
          "Incomplete variant pairs")
    check(failed == {"429": 1}, "Unexpected retry history")
    check(invalid == {("plain", "file", "length"): 1, ("plain", "unspecified", "length"): 1},
          "Unexpected invalid answers")
    results = {v: [scores[v, r] for r in RULES] for v in ("plain", "checklist")}
    check(results == {"plain": [24, 23, 23], "checklist": [24, 24, 24]}, "Score drift")
    n = Counter((row["plain"], row["checklist"]) for row in pairs.values())
    return dict(model=plan["MODEL"], cases=len({scenario for scenario, _ in pairs}),
                prompts=len(lookup), attempts=len(entries) + sum(failed.values()),
                http_200=len(entries), failed_attempts=sum(failed.values()),
                invalid=sum(invalid.values()), correct=sum(scores.values()),
                plain_correct=sum(results["plain"]), checklist_correct=sum(results["checklist"]),
                both_correct=n[True, True], plain_only=n[True, False],
                checklist_only=n[False, True], neither_correct=n[False, False],
                records_sha256=digest)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
