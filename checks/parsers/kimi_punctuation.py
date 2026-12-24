"""Replay selected answer parser branches of Kimi-Vendor-Verifier #40."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import re
import unicodedata

PINS = {
    "28399351e21dfb5ed94d509c7fb1874b1fea7d20": "db869d01d43179d906d7c97cda3d916964534df29324bc05922b8f2bfd5aca8a",
    "64679df4d160c1920b343410079859cf8eb04e8b": "f595457c3305290296b8ebd9427bcc8335f1624d133d2f5ca90ab0e6a4075f86",
}
LETTERS = "ABCDEFGHIJ"
ASCII = ".):,;"
FULL = "".join(chr(ord(c) + 0xFEE0) for c in ASCII)
TAILS = ("3D rendering", "F-test", "C++", "A-frame")
PARSER = "parse_multi_choice_response"


class NoRandom:
    @staticmethod
    def choice(values):
        raise ValueError("Fixture entered the random fallback")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(path, pin):
    import numpy as np

    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == pin, "Unexpected source bytes")
    module = ast.parse(raw)
    body = [node for node in module.body if
            (isinstance(node, ast.FunctionDef) and node.name == PARSER)
            or (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "_ANSWER_LEADING_LETTER")]
    check(len(body) == 1 + int(pin == list(PINS.values())[1]), "Unexpected parser structure")
    env = {"np": np, "re": re, "random": NoRandom}
    exec(compile(ast.Module(body=body, type_ignores=[]), "<reviewed parser>", "exec"), env)
    return env[PARSER]


def classify(parser, answer, early, late, sep="", tail=""):
    options = {letter: f"other {letter.lower()}" for letter in LETTERS}
    if tail:
        options[answer] = tail
    response = f"Reject ({early}) and ({late}).\nAnswer: {answer}{sep}"
    if tail:
        response += " " + tail
    predicted = parser(response, list(LETTERS), options)
    check(predicted in (answer, late), "Unexpected prediction")
    return predicted


def sweep(parser):
    counts = {name: Counter() for name in ("bare", "ascii", "fullwidth", "plain_text_ascii",
                                           "plain_text_fullwidth", "letter_overlap", "distinct_letter")}
    pairs = Counter()
    for answer, early, late in permutations(LETTERS, 3):
        def test(group, sep="", tail=""):
            ok = classify(parser, answer, early, late, sep, tail) == answer
            counts[group].update(n=1, correct=int(ok))
            return ok

        test("bare")
        for a, b in zip(ASCII, FULL):
            check(unicodedata.normalize("NFKC", b) == a, "Bad punctuation control")
            test("plain_text_ascii", a, "text only")
            test("plain_text_fullwidth", b, "text only")
            for tail in TAILS:
                p = test("ascii", a, tail)
                q = test("fullwidth", b, tail)
                group = "letter_overlap" if answer in tail else "distinct_letter"
                counts[group].update(n=1, correct=int(q))
                pairs.update(n=1, both=int(p and q), ascii_only=int(p and not q),
                             fullwidth_only=int(q and not p), neither=int(not p and not q))
    return {"by_condition": counts, "paired": pairs}


def run(parsers):
    outputs = {rev: sweep(fn) for rev, fn in zip(PINS, parsers)}
    witnesses = {}
    for sep in (".", FULL[0], ":", FULL[2]):
        witnesses[f"U+{ord(sep):04X}"] = [classify(fn, "B", "A", "C", sep, "3D rendering") for fn in parsers]
    return {"outputs": outputs, "B_with_3D_rendering": witnesses}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("head", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run([load(p, h) for p, h in zip((args.base, args.head), PINS.values())])
    if args.check:
        old = json.loads(Path(__file__).with_name("kimi_punctuation.json").read_bytes())
        check(old == result, "Recorded output differs")
    print(json.dumps(result, sort_keys=True, indent=2))
