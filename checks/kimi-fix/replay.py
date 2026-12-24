"""Offline comparison of two revisions of Kimi Vendor Verifier PR #40."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import re
import unicodedata

import numpy as np

PINS = {
    "64679df": "f595457c3305290296b8ebd9427bcc8335f1624d133d2f5ca90ab0e6a4075f86",
    "4d80de0": "8379a50eed4921fdc17c9944ec98ce128efb18afcd128e5c517970ab63dcabed",
    "cases": "30ef71897c9974f1f9d0a34c312017e25e052318468e315c4ac297f88b297bce",
}
LETTERS = "ABCDEFGHIJ"
TAILS = ("3D rendering", "F-test", "C++", "A-frame")
FUNCTION = "parse_multi_choice_response"
OPTIONS = {letter: "option " + letter.lower() for letter in LETTERS}


def require(ok):
    if not ok:
        raise ValueError("Unexpected parser result or source digest")


class NoRandom:
    @staticmethod
    def choice(values):
        raise ValueError("Fixture entered the random fallback")


def read(folder, name):
    data = (folder / (name + ".txt")).read_bytes()
    require(sha256(data).hexdigest() == PINS[name])
    return ast.parse(data)


def load(folder, rev):
    body = [n for n in read(folder, rev).body if
            (isinstance(n, ast.FunctionDef) and n.name == FUNCTION)
            or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "_ANSWER_LEADING_LETTER")]
    require(len(body) == 2)
    scope = {"re": re, "unicodedata": unicodedata, "np": np, "random": NoRandom}
    exec(compile(ast.Module(body, []), rev, "exec"), scope)
    return scope[FUNCTION]


def literals(folder):
    tree = read(folder, "cases")
    reasoning, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                  and n.targets[0].id == "REASONING"]
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.decorator_list:
            lines = ast.literal_eval(node.decorator_list[0].args[1])
            new = node.name.startswith("test_fullwidth")
            prefix = "Reject (A) and (C)." if new else reasoning
            for text, expected in lines:
                yield "new" if new else "existing", prefix + "\n" + text, expected
        else:
            response = ast.literal_eval(node.body[0].value)
            answer = ast.literal_eval(node.body[1].test.comparators[0])
            yield "existing", response, answer


def wide(char):
    return chr(ord(char) + 0xfee0)


def sweep(fn, table):
    groups = {}
    def record(group, outcome):
        count = groups.setdefault(group, Counter())
        count.update(n=1, correct=int(outcome))

    def parse(text, options=OPTIONS):
        return fn(text, list(LETTERS), options)

    for key, text, gold in table:
        record("upstream_" + key, parse(text) == gold)
    for gold, first, last in permutations(LETTERS, 3):
        prefix = f"Reject ({first}) and ({last}).\nAnswer: "
        opts = {c: "other " + c.lower() for c in LETTERS}
        record("bare", parse(prefix + gold, opts) == gold)
        for tail in TAILS:
            opts[gold] = tail
            def prediction(token):
                return parse(prefix + token + " " + tail, opts)
            for mark in ".):,;":
                left = prediction(gold + mark)
                right = prediction(gold + wide(mark))
                require(left == gold and right in (gold, last))
                record("ascii", left == gold)
                record("fullwidth", right == gold)
                record("paired_equal", left == right)
            for label, token in (
                ("full_parentheses", "（" + gold + "）"),
                ("full_letter_ascii_period", wide(gold) + "."),
                ("full_letter_full_period", wide(gold) + "．"),
                ("ideographic_comma", gold + "、"),
                ("ideographic_period", gold + "。"),
            ):
                record(label, prediction(token) == gold)
        # No valid leading answer here. An unambiguous later ASCII letter remains.
        for name, token in (("word", wide(first) + "eta"), ("lower", wide(first.lower()) + "."),
                            ("outside_choices", "Ｋ."), ("word_ascii", first + "eta")):
            record("negative_" + name, parse(prefix + token + " use " + gold) == gold)
    prefix = "Reject (A) and (C).\n"
    probes = {text: parse(prefix + text) for text in (
        "Answer: B． 3D rendering", "Answer: B。 3D rendering",
        "Answer： Ｂ． 3D rendering", "Answer: Ⓑ. 3D rendering",
        "Answer: Ⅰ. 3D rendering", "Answer: Ⅳ. 3D rendering")}
    return {"counts": groups, "observations_only": probes}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    cases = list(literals(args.folder))
    require(Counter(key for key, _, _ in cases) == {"existing": 18, "new": 7})
    result = {rev: sweep(load(args.folder, rev), cases) for rev in ("64679df", "4d80de0")}
    if args.check:
        require(result == json.loads(Path(__file__).with_name("windows.json").read_bytes()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
