"""Recount the finite observations and optionally run both pinned parser revisions."""
from pathlib import Path
from collections import Counter
from datetime import datetime
import ast
from hashlib import sha256
import argparse
import json
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
plan = runpy.run_path(str(ROOT / "plan.py"))
LETTERS = plan["LETTERS"]


def need(ok, what):
    if not ok:
        raise ValueError(what)


def load(name):
    return json.loads((ROOT / name).read_bytes())


def check_inputs(folder):
    """Load only the exact upstream definitions previously used by the controlled experiment."""
    base = runpy.run_path(str(ROOT.parents[1] / "replay.py"))
    revision = runpy.run_path(str(ROOT.parent / "replay.py"))
    base["PINS"].update(revision["PINS"])
    tree = base["tree"](folder, "21b8bef-gpqa_eval.txt")
    template, = [n.value for n in tree.body if isinstance(n, ast.Assign)
                 and n.targets[0].id == "QUERY_TEMPLATE_MULTICHOICE"]
    need(isinstance(template, ast.Call) and template.func.attr == "strip"
         and ast.literal_eval(template.func.value).strip() == plan["TEMPLATE"], "GPQA formatter")
    return [base["parser"](folder, revision[k]) for k in ("OLD", "NEW")]


def expected(fields, parsers):
    name, x, y = fields
    result = [y, x if name == "Answer" else y]
    if parsers:
        text = plan["render"](fields)
        need([p(text) for p in parsers] == result, "source replay on fixed formats")
    return result


def count_pairs(items, word, parsers):
    counter = Counter()
    distinct = set()
    for question, observation in items.values():
        name, x, y = observation["fields"]
        need(name == word and x in LETTERS and y in LETTERS, "two-line field")
        distinct.add((x, y))
        counter["stated_gold"] += y == question["gold"]
        counter["rejection_correct"] += x == question["reject"]
        counter["both_correct"] += (x, y) == (question["reject"], question["gold"])
        counter["different_letters"] += x != y
        for which in ["before", "after"]:
            counter[which + "_preserved"] += observation[which] == y
        flipped = ["Answer" if word == "Option" else "Option", x, y]
        _, chosen = expected(flipped, parsers)
        counter["swap_gold"] += chosen == question["gold"]
        counter["swap_preserved"] += chosen == y
    return dict(exact=len(items), distinct=len(distinct), expected_after_word_swap={
        "gold": counter.pop("swap_gold"), "preserved": counter.pop("swap_preserved")}, **counter)


def calculate(parsers=None):
    frozen = load("freeze.json")
    for k, file in [("generator", "plan.py"), ("protocol", "protocol.md")]:
        raw = (ROOT / file).read_bytes().replace(b"\r\n", b"\n")
        need(sha256(raw).hexdigest() == frozen[k], file)
    need(frozen["plan"] == plan["fingerprint"]() ==
         "ff8c5d65e8b79e72657e333fb95540ca843fb7372098e7fdcd51e7d88b50bc91", "plan")
    labels = (ROOT / "labels.json").read_bytes().replace(b"\r\n", b"\n")
    need(sha256(labels).hexdigest() ==
         "6ae5be128da61b1e69cfe0f9ce3dec695fde461a83c1a105b2e35d68d860f3ae", "observations")
    rows = json.loads(labels)
    need(len(rows) == frozen["prompts"] == 384, "coverage")
    timeline = load("timeline.json")
    start, end = (datetime.fromisoformat(timeline[k]) for k in ("first_start", "last_end"))
    need(frozen["frozen"] == timeline["frozen"]
         and datetime.fromisoformat(frozen["frozen"]) < start < end, "freeze order")
    totals = {k: Counter() for k in plan["ARMS"]}
    controls = {"option": {}, "answer": {}}
    retry = Counter()
    for j, row in zip(plan["jobs"](), rows, strict=True):
        a = j["arm"]
        score = totals[a]
        fields = row["fields"]
        need(row["digest"] == j["digest"] and row["finish"] == "stop", "record binding")
        retry.update(row["previous"])
        score["scheduled"] += 1
        score["valid"] += 1
        score["trigger"] += row["trigger"]
        score["missing"] += 0
        score["truncated"] += row["finish"] == "length"
        score["recognized"] += fields is not None
        before, after = row["before"], row["after"]
        if fields is not None:
            need(plan["fields"](plan["render"](fields)) == fields, "finite field round trip")
            need(expected(fields, parsers) == [before, after], "format decisions")
            if a in controls and fields[0] == a.title():
                controls[a][j["item"]] = j, row
        gold = j["gold"]
        for k in ("before", "after"):
            score[k + "_gold"] += row[k] == gold
            score[k + "_abstain"] += row[k] is None
        score["changed"] += before != after
        score["gains"] += after == gold and before != gold
        score["losses"] += before == gold and after != gold
    aligned = {}
    for key in controls["option"].keys() & controls["answer"].keys():
        left, right = [controls[a][key][1]["fields"][1:] for a in ("option", "answer")]
        if left == right and left[0] != left[1]:
            aligned[key] = tuple(left)
    paired = dict(n=len(aligned), distinct_pairs=len(set(aligned.values())))
    for arm, selected in controls.items():
        totals[arm]["controlled"] = count_pairs(selected, arm.title(), parsers)
        paired[arm] = count_pairs({key: selected[key] for key in aligned}, arm.title(), parsers)
    need(len(rows) + sum(retry.values()) == timeline["attempts"] == 385, "attempt count")
    return dict(arms=totals, paired=paired, recorded_attempts=timeline["attempts"],
                retry_status={str(k): v for k, v in retry.items()}, plan=frozen["plan"],
                prompts=len(rows), duration_ms=round((end - start).total_seconds() * 1000),
                input=sum(r["input"] for r in rows), output=sum(r["output"] for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--inputs", type=Path, help="optional pinned GPT-OSS source files")
    cli.add_argument("--cross-check", action="store_true",
                     help="compare both offline scorers with results.json and print a short summary")
    args = cli.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    result = calculate(check_inputs(args.inputs) if args.inputs else None)
    need(json.dumps(load("results.json"), sort_keys=True) == json.dumps(result, sort_keys=True),
         "saved summary")
    rendered = json.dumps(result, sort_keys=True, indent=2)
    if args.cross_check:
        independent = subprocess.check_output(
            [sys.executable, "-I", "-B", "-S", "-X", "utf8", "oracle.py"], cwd=ROOT, timeout=120
        ).replace(b"\r\n", b"\n")
        expected = (rendered + "\n").encode("utf-8")
        need(independent == expected, "independent scorer output differs")
        need((ROOT / "results.json").read_bytes().replace(b"\r\n", b"\n") == expected,
             "saved output differs after newline normalization")
        print(f"Both scorers match results.json. {result['prompts']} replies, "
              f"{result['paired']['n']} matched pairs, {result['arms']['answer']['changed']} Answer switches.")
    else:
        print(rendered)
