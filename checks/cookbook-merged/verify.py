"""Verify both parent-to-merge replays without pandas, network access or upstream code."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

HERE = Path(__file__).resolve().parent
ARMS = ("before", "after")
PINS = {
    "rt": "539c83b9ddcb8aabd4be9be6058d3a5d6acd1b77b81efd05c25f6d3bce0a7969",
    "du": "276ea747b5933657f0b3d223a131313d129a49c038c952330cd1366746a93217",
}
SHARED = {"fold", "decimal", "separators", "plane-text", "plane-emoji", "after-punct"}
MATCHES = {
    "before": SHARED | {"telugu", "devanagari", "hebrew", "attached"},
    "after": SHARED | {"latin", "hangul", "kana", "greek-order", "greek-composed"},
}
EXAMPLES = json.loads((HERE / "examples.json").read_bytes())
INPUTS = json.loads((HERE / "inputs.json").read_bytes())


def check(condition, description):
    if not condition:
        raise ValueError(description)


def same(actual, expected, label):
    # JSON booleans and integers must not silently compare equal.
    check(
        json.dumps(actual, sort_keys=True, allow_nan=False)
        == json.dumps(expected, sort_keys=True, allow_nan=False),
        label,
    )


def records():
    hosts = json.loads((HERE / "hosts.json").read_bytes())
    check(set(hosts) == set(PINS), "studies")
    check(
        sha256((HERE / "inputs.json").read_bytes()).hexdigest()
        == "a4bdd9228d5fa4b971a4689e3f42ad2d96c23448511e26fa54648283855fc8fa",
        "sources",
    )
    data = {}
    for key, digest in PINS.items():
        blob = (HERE / (key + ".json")).read_bytes()
        check(sha256(blob).hexdigest() == digest, key)
        check(hosts[key] == dict.fromkeys(("Windows", "Linux"), digest), "host receipts")
        data[key] = json.loads(blob)
    return data


def summary_grid():
    # One layout each for crawl and walk. Four simulation layouts for run.
    for layout in range(6):
        for mask in range(16):
            for legacy in [False, True] if layout >= 2 else [False]:
                fields = ["match", "total_rows", "failed_simulations"]
                if layout < 2:
                    fields = ["match", "total_examples", "failed_examples"]
                elif not legacy:
                    fields.append("total_simulations")
                for as_text in (False, True):
                    for name in fields:
                        yield name, mask == 6 and not (legacy or as_text)


def realtime(sides):
    grid = list(summary_grid())
    check(set(sides) == set(ARMS), "realtime versions")
    check(len(grid) == 1088 and sum(use for _, use in grid) == 22, "design")
    check(
        Counter(name for name, _ in grid)
        == {
            "match": 320,
            "total_examples": 64,
            "failed_examples": 64,
            "total_rows": 256,
            "failed_simulations": 256,
            "total_simulations": 128,
        },
        "fields",
    )
    tests = set(sides["after"]["tests"])
    check(len(tests) == 143, "test count")
    for side in ARMS:
        d = sides[side]
        fixed = side == "after"
        check(
            d["python"] == "3.12.4"
            and d["pandas"] == "3.1.2"
            and d["numpy"] == "2.5.5"
            and d["pytest"] == "9.2.0",
            "versions",
        )
        same(d["exit"], int(not fixed), "pytest exit")
        same(d["cli"], 22, "CLI invocations")
        check(set(d["tests"]) == tests, "test identity")
        failures = 0
        for key, outcome in d["tests"].items():
            should_fail = not fixed and (
                "::test_example_counts_match_results[" in key
                or ("::test_run_counts_match_distinct_simulations[" in key and "[total_rows-" not in key)
            )
            check(outcome == ("failed" if should_fail else "passed"), key)
            failures += int(should_fail)
        check(failures == (0 if fixed else 7), "pytest failures")
        expect = "".join(
            str(int(field != "match" if fixed else field == "total_rows")) for field, _ in grid
        )
        check(d["disagreed"] == expect, "CSV vs summary decisions")
    check(
        Counter(zip(*(sides[k]["disagreed"] for k in ARMS)))
        == {("0", "0"): 320, ("1", "1"): 256, ("0", "1"): 512},
        "CSV transitions",
    )


def reference(value, side):
    if side == "before":
        return " ".join(re.findall(r"\w+", value.casefold()))
    folded = unicodedata.normalize("NFD", value).casefold()
    words = []
    word = ""
    for char in unicodedata.normalize("NFC", folded):
        if char.isalnum() or char == "_" or (word and unicodedata.category(char).startswith("M")):
            word += char
        elif word:
            words.append(word)
            word = ""
    if word:
        words.append(word)
    return " ".join(words)


def matrix(side, key, item):
    a, b = EXAMPLES[key]
    wanted = key in MATCHES[side]
    text = [reference(v, side) for v in (a, b)] if isinstance(a, str) and isinstance(b, str) else []
    if text:
        check((text[0] == text[1]) == wanted, key + " reference")
    hit = int(wanted)
    rows = []
    for mask in range(8):
        generated, executed, saved = [int(wanted or not (bit & mask)) for bit in (4, 2, 1)]
        rows.append([generated, executed, saved, executed * saved])
    same(
        item,
        {
            "matched": wanted,
            "text": text,
            "single": rows,
            "required": [hit, hit, 0, 1],
            "prohibited": [1 - hit, 0, hit, 1 - hit],
        },
        side + " comparison " + key,
    )


def duplex(sides):
    check(set(sides) == set(ARMS) and len(EXAMPLES) == 20, "duplex versions")
    for side in ARMS:
        d = sides[side]
        check(
            d["python"] == "3.12.4" and d["unicode"] == "15.0.0" and d["attempts"] == [], "environment"
        )
        check(
            d["versions"] == {"openai": "3.76.1", "pydantic": "2.14.4", "pytest": "9.2.0"},
            "duplex versions",
        )
        modules = sorted(n for n in INPUTS["du"][side]["files"] if n.endswith(".py"))
        check(len(modules) == 63 and d["modules"] == modules, "merged source selection")
        failures = ["test_normalization_keeps_marks_attached_to_words"] * 5 + [
            "test_result_grades_required_tool_argument"
        ] * 3
        fixed = side == "after"
        same(
            d["tests"],
            (
                {"code": 0, "counts": {"passed": 49}, "failed": []}
                if fixed
                else {"code": 1, "counts": {"failed": 8, "passed": 41}, "failed": failures}
            ),
            "duplex tests",
        )
        info = d["corpus"]
        check(
            info["source"] == "fb9ac8cc154a80cad6caac9897af55a4e75176af6f4e2bb6edc2bf8b1d57f326"
            and info["lines"] == 19074,
            "Unicode 15.0 normalization source",
        )
        code = info["decisions"]
        vector_hash = (
            "ec433dfe73a620057bda005ff1949b3568bf0abce2b85135b4c1e0a188d4edf0"
            if fixed
            else "792dc3d86f723b265e910f0d9d62a3264f77462d599d81fe3e97c73aa8df9864"
        )
        check(
            len(code) == 16310
            and set(code) <= set("01")
            and sha256(code.encode("ascii")).hexdigest() == vector_hash,
            "ordered corpus",
        )
        check(len(d["marks"]) == 6, "script count")
        for expected, (letter, signs, bits) in zip("కकகשبa", d["marks"], strict=True):
            check(letter == expected and len(set(signs)) == len(signs) == 5, "mark variations")
            spellings = [reference(letter + sign, side) for sign in signs]
            matches = "".join(
                str(int(a == b)) for i, a in enumerate(spellings) for b in spellings[i + 1 :]
            )
            check(bits == matches == ("0" if fixed else "1") * 10, "mark comparisons")
        check(d["examples"].keys() == EXAMPLES.keys(), "example IDs")
        for key, item in d["examples"].items():
            matrix(side, key, item)
    check(
        Counter(zip(*(sides[k]["corpus"]["decisions"] for k in ARMS)))
        == {("1", "1"): 2004, ("0", "1"): 14306},
        "canonical pairs",
    )

    def scores(side):
        return [row[3] for key in EXAMPLES for row in sides[side]["examples"][key]["single"]]

    check(
        Counter(zip(*(scores(k) for k in ARMS))) == {(1, 1): 76, (0, 1): 30, (1, 0): 24, (0, 0): 30},
        "completion changes",
    )


def verify(data):
    realtime(data["rt"])
    duplex(data["du"])


if __name__ == "__main__":
    verify(records())
    print("Cookbook     320 valid, 768 invalid, 512 additional discrepancies caught.")
    print("             16310 canonical pairs, 60 distinct marks, 30 gains and 24 losses.")
