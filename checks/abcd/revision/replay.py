"""Replay OpenAI GPT-OSS #319 before and after the author's punctuation change."""
import argparse
import ast
from collections import Counter
from itertools import permutations, product
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
OLD = "21b8bef"
NEW = "07647b6"
PINS = {
    "07647b6-tests.txt": "750dafb8a7b90ceb95e9c7191e41de892f9ebc1ef08733fd1d6b81a934368214",
    "07647b6-abcd_grader.txt": "6b9de015c0f593d3b1cdd56c3e48471e14b3dc0233e9401446cef3e1f66f8cc7",
}
REASONS = {
    "option": "Option X was ruled out.",
    "ruled_out": "Answer X was ruled out.",
    "bold_ruled_out": "Answer **X** was ruled out.",
    "incorrect": "Answer X is incorrect.",
    "bold_incorrect": "Answer **X** is incorrect.",
    "verb": "I ruled out **X**.",
}
ANSWERS = {
    "explicit": "The answer is (Y).",
    "colon": "Answer: Y",
    "bold": "Answer: **Y**",
    "bold_period": "Answer: **Y**.",
}
LETTERS = "ABCD"


def need(ok):
    if not ok:
        raise ValueError("Unexpected parser or input")


def observations(parsers):
    folder = HERE.parents[1] / "answers"
    plan = runpy.run_path(str(folder / "plan.py"))
    data = json.loads((folder / "observed.json").read_bytes())
    groups = {k: [0, 0, 0, 0] for k in plan["FORMATS"]}
    seen = set()
    for job, record in zip(plan["jobs"](), data, strict=True):
        need(record["digest"] == job["digest"] and record["status"] == 200)
        if record["fields"] is None:
            continue
        chosen, rejected, name = record["fields"]
        text = plan["layout"](job["kind"], chosen, rejected, "" if name == -1 else plan["NAMES"][name])
        need(plan["observe"](job, text) == record["fields"])
        if job["kind"] == "bold_period":
            seen.add(text)
            need(chosen == job["gold"] and rejected == job["other"])
        counts = groups[job["kind"]]
        counts[0] += 1
        counts[1] += chosen == job["gold"]
        for i, fn in enumerate(parsers, 2):
            counts[i] += fn(text) == chosen
    return {"formats": groups, "unique_bold_period": len(seen)}


def extension_counts(fn):
    result = Counter()
    for (gold, other), wrap, parens, first in product(
            permutations(LETTERS, 2), ("*", "**", "_", "__"), (False, True), (False, True)):
        mention = f"({other})" if parens else wrap + other + wrap
        reason = f"I ruled out {mention}."
        choice = wrap + gold + wrap
        patterns = {"comma_explanation": choice + ", based on the table.",
                    "space_explanation": choice + " based on the table."}
        for mark in ".!?":
            inside = wrap + gold + mark + wrap
            for kind, value in (("inside", inside), ("outside", choice + mark)):
                for tail in ("", " This agrees with the table."):
                    key = kind + ("_explanation" if tail else "")
                    line = "Answer: " + value + tail
                    got = fn(reason + "\n" + line if first else line + "\n" + reason)
                    need(got in (gold, other))
                    result[key] += got == gold
        for key, value in patterns.items():
            line = "Answer: " + value
            got = fn(reason + "\n" + line if first else line + "\n" + reason)
            need(got in (gold, other))
            result[key] += got == gold
    return dict(result)


def priority(parsers):
    results = {}
    for label, form in ANSWERS.items():
        table = {}
        for reason, statement in REASONS.items():
            counts = []
            for rejection_first in (True, False):
                matches = [0, 0]
                for gold, other in permutations(LETTERS, 2):
                    lines = [statement.replace("X", other), form.replace("Y", gold)]
                    text = "\n".join(lines if rejection_first else reversed(lines))
                    for i, fn in enumerate(parsers):
                        got = fn(text)
                        need(got in (gold, other))
                        matches[i] += got == gold
                counts.extend(matches)
            table[reason] = counts
        results[label] = table
    return results


def prose(fn):
    stems = ("After checking, I cannot decide.", "Both are plausible.",
             "Caution is required.", "Data are missing.")
    prefixes = ("", "Answer: ", "Answer ", "The report says: ")
    plain = [p + s for p, s in product(prefixes, stems)]
    negatives = ["Answer " + w + letter + mark + w + " was ruled out."
                 for letter, w, mark in product(LETTERS, ("*", "**", "_", "__"), ".!?")]
    return {"ordinary_abstentions": sum(fn(text) is None for text in plain),
            "inside_negated_abstentions": sum(fn(text) is None for text in negatives)}


def replay(folder):
    shared = runpy.run_path(str(HERE.parent / "replay.py"))
    shared["PINS"].update(PINS)
    old = list(shared["upstream_cases"](folder))
    before, after = [shared["tree"](folder, rev + "-tests.txt").body for rev in (OLD, NEW)]
    need(len(after) == len(before) + 1)
    need(all(ast.dump(a) == ast.dump(b) for a, b in zip(before, after[:-1], strict=True)))
    fn = after[-1]
    gold = ast.literal_eval(fn.body[0].test.comparators[0])
    added = [(v, gold) for v in ast.literal_eval(fn.decorator_list[0].args[1])]
    need(len(old) == 26 and len(added) == 7 and gold == "D")
    parsers = [shared["parser"](folder, rev) for rev in (OLD, NEW)]
    score = shared["score_expression"](folder)
    results = {}
    for name, parse in zip((OLD, NEW), parsers, strict=True):
        original = [parse(text) == expected for text, expected in old]
        extra = [parse(text) == expected for text, expected in added]
        pairs = shared["sweep"](parse, score)
        extension = extension_counts(parse)
        need(sum(row["terminal"] for row in pairs.values()) == extension["outside"])
        results[name] = dict(example=parse("I ruled out **A**.\nAnswer: **D**."),
                             old_assertions=sum(original),
                             old_cases=sum(original[:22]) + int(all(original[22:24])) + sum(original[24:]),
                             added_assertions=extra, matrix=pairs, formats=extension, prose=prose(parse))
    return dict(parsers=results, existing_replies=observations(parsers), priority=priority(parsers))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("input_dir", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    output = replay(args.input_dir)
    if args.check:
        need(output == json.loads((HERE / "results.json").read_bytes()))
    print(json.dumps(output, indent=2, sort_keys=True))
