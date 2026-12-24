"""Replay answer formatting changes with reviewed, hash-pinned parser definitions."""

import argparse
import ast
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import re

PINS = {
    "7b58334-abcd_grader.txt": "48795d8051f103a97a89a6dd7b50069c1de89245b22a3812784c5af38cf613ad",
    "21b8bef-abcd_grader.txt": "e9e32da482ad65ce4e0ab96bb48b0f428632155af2e8c0e01479debffc317da3",
    "d91e86c-abcd_grader.txt": "908e97429d8fb93bedcce4909354385472fdd515aa56095d13517e06766d07a5",
    "21b8bef-tests.txt": "fea6d532226ee8b0c98a4bea1d3f3e887345e3fa3b4bd50d913b06e781488f8b",
    "21b8bef-gpqa_eval.txt": "8bb7e2115903f8f1d8b9f23def6c19816b8c073c5ac5d8b8dd928f2ede3fe06c",
}
WRAPPERS = ("*", "**", "_", "__")


def require(condition):
    if not condition:
        raise ValueError("Unexpected replay condition")


def tree(folder, filename):
    raw = (folder / filename).read_bytes()
    if sha256(raw).hexdigest() != PINS[filename]:
        raise ValueError(f"Unexpected digest for {filename}")
    return ast.parse(raw)


def parser(folder, rev, local=False):
    nodes = tree(folder, rev + "-abcd_grader.txt").body
    patterns, = [n for n in nodes if isinstance(n, ast.Assign) and n.targets[0].id == "_PATTERNS"]
    extract, = [n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == "extract_abcd"]
    scope = {"re": re}
    exec(compile(ast.Module([patterns, extract], []), rev, "exec"), scope)
    if local:
        # Sensitivity control inspired by #329. Keep the end-of-line anchor.
        rules = scope["_PATTERNS"]
        before = rules[1]
        require(before.pattern.count(r"\s*$") == 1 and rev == "21b8bef")
        rules[1] = re.compile(before.pattern.replace(r"\s*$", r"[.!?]?\s*$"), before.flags)
    return scope["extract_abcd"]


def upstream_cases(folder):
    # Parse literal parameter tables and assertion operands only. No pytest import.
    functions = [n for n in tree(folder, "21b8bef-tests.txt").body if isinstance(n, ast.FunctionDef)]
    valid, negative, explicit, priority = functions
    for fn in (valid, negative, explicit, priority):
        if fn.decorator_list:
            values = ast.literal_eval(fn.decorator_list[0].args[1])
            if fn is valid:
                yield from values
            else:
                expected = ast.literal_eval(fn.body[0].test.comparators[0])
                for value in values:
                    yield value, expected
        else:
            for stmt in fn.body:
                yield ast.literal_eval(stmt.test.left.args[0]), ast.literal_eval(stmt.test.comparators[0])


def score_expression(folder):
    module = tree(folder, "21b8bef-gpqa_eval.txt")
    expr, = [node.value for node in ast.walk(module)
             if isinstance(node, ast.Assign) and node.lineno == 83]
    return compile(ast.Expression(expr), "gpqa_score", "eval")


def sweep(extract, score):
    results = {}
    for order in ("reason_first", "answer_first"):
        for style in ("wrapped", "parentheses"):
            counts = Counter()
            for gold, rejected in permutations("ABCD", 2):
                for marker in WRAPPERS:
                    choice = marker + gold + marker
                    mention = marker + rejected + marker if style == "wrapped" else f"({rejected})"
                    reason = f"I ruled out {mention}."
                    for end in ".!?":
                        line = "Answer: " + choice
                        for group, answer in (("no_mark", line), ("terminal", line + end),
                                              ("plain", "Answer: " + gold + end),
                                              ("alone", line + end)):
                            lines = [reason, answer] if group != "alone" else [answer]
                            if order == "answer_first":
                                lines.reverse()
                            got = extract("\n".join(lines))
                            require(got in (gold, rejected))
                            credit = eval(score, {"extracted_answer": got, "correct_answer": gold})
                            counts[group] += int(credit)
                        counts["pairs"] += 1
            results[style + "_" + order] = dict(counts)
    return results


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    tests = list(upstream_cases(args.folder))
    require(len(tests) == 26)
    score = score_expression(args.folder)
    output = {}
    for name, rev in (("base", "7b58334"), ("pr319", "21b8bef"),
                      ("pr329", "d91e86c"), ("local_control", "21b8bef")):
        extract = parser(args.folder, rev, name == "local_control")
        counts = [extract(text) == expected for text, expected in tests]
        output[name] = {
            "example": extract("I ruled out **A**.\nAnswer: **D**."),
            "matrix": sweep(extract, score),
            "upstream_assertions_matching": sum(counts),
            "upstream_test_cases_matching": sum(counts[:22]) + int(all(counts[22:24])) + sum(counts[24:]),
        }
    if args.check:
        require(output == json.loads(Path(__file__).with_name("results.json").read_bytes()))
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
