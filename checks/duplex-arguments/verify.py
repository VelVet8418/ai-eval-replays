"""Recompute the grading matrix offline, and cross-check the three ordered corpus results."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata as ud

HERE = Path(__file__).resolve().parent
PIN = "eb363450c47cd6f2ec032613827e721aa5a88699117eb0257792545104b34a0e"
ARMS = ("main", "proposal", "control")
CASES = json.loads((HERE / "examples.json").read_bytes())
MATCHES = {"decimal", "fold", "separators"}
ACCEPTED = {
    "main": MATCHES | {"telugu", "devanagari", "hebrew"},
    "proposal": MATCHES | {"latin", "hangul", "kana"},
    "control": MATCHES | {"latin", "hangul", "kana", "greek-order", "greek-composed"},
}
TOTALS = {"main": 2004, "proposal": 16298, "control": 16310}
PINS = {
    "main": "792dc3d86f723b265e910f0d9d62a3264f77462d599d81fe3e97c73aa8df9864",
    "proposal": "8a97babf6053f589110762f4a273810d24e4d57f430cd19a607ac671ba353663",
    "control": "ec433dfe73a620057bda005ff1949b3568bf0abce2b85135b4c1e0a188d4edf0",
}


def check(ok, description):
    if not ok:
        raise ValueError(description)


def records():
    raw = (HERE / "hosts.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN, "host record")
    hosts = json.loads(raw)
    for name, expected in hosts["files"].items():
        check(sha256((HERE / name).read_bytes()).hexdigest() == expected, name)
    result = {}
    for arm in ARMS:
        body = (HERE / (arm + ".json")).read_bytes()
        check(hosts["observations"][arm] == dict.fromkeys(("windows", "linux"), sha256(body).hexdigest()), arm)
        result[arm] = json.loads(body)
    return result


def reference(value, arm):
    if arm == "control":
        value = ud.normalize("NFD", value)
    value = value.casefold()
    if arm == "main":
        return " ".join(re.findall(r"\w+", value))
    words = []
    for c in ud.normalize("NFC", value):
        if c == "_" or c.isalnum() or ud.category(c) in ("Mc", "Me", "Mn"):
            words.append(c)
        elif words and words[-1] != " ":
            words.append(" ")
    return "".join(words).rstrip()


def matrix(arm, key, row):
    a, b = CASES[key]
    wanted = key in ACCEPTED[arm]
    text = [reference(x, arm) for x in (a, b)] if isinstance(a, str) and isinstance(b, str) else []
    if text:
        check((text[0] == text[1]) == wanted, "spelling " + key)
    hit = int(wanted)
    rows = []
    for mask in range(8):
        generated, executed, saved = [int(wanted or not (bit & mask)) for bit in (4, 2, 1)]
        rows.append([generated, executed, saved, executed * saved])
    expected = {
        "matched": wanted, "text": text, "single": rows,
        "required": [hit, hit, 0, 1], "prohibited": [1 - hit, 0, hit, 1 - hit],
    }
    check(json.dumps(row, sort_keys=True) == json.dumps(expected, sort_keys=True), f"{arm} {key}")


def marks(arm, groups):
    check(len(groups) == 6, "mark groups")
    for expected, (letter, signs, bits) in zip("కकகשبa", groups):
        check(expected == letter and len(set(signs)) == len(signs) == 5, "constructed marks")
        values = [letter + sign for sign in signs]
        check(len({ud.normalize("NFC", v.casefold()) for v in values}) == 5, "distinct spellings")
        expected_bits = "".join(str(int(reference(a, arm) == reference(b, arm)))
                                for i, a in enumerate(values) for b in values[i + 1:])
        check(bits == expected_bits == ("1" if arm == "main" else "0") * 10, "comparison by mark")


def corpus(arm, info):
    check(info["source"] == "fb9ac8cc154a80cad6caac9897af55a4e75176af6f4e2bb6edc2bf8b1d57f326"
          and info["lines"] == 19074, "Unicode source")
    vector = info["decisions"]
    check(len(vector) == 16310 and set(vector) <= set("01") and vector.count("1") == TOTALS[arm],
          "matched pairs")
    check(sha256(vector.encode("ascii")).hexdigest() == PINS[arm], "ordered comparison")


def verify(data):
    check(len(CASES) == 16 and set(data) == set(ARMS), "scope")
    sources = json.loads((HERE / "inputs.json").read_bytes())
    selected = sorted(n for n in sources["files"]["live"] if n.endswith(".py"))
    selected = sorted(selected + ["crawl_harness/tests/test_argument_matching.py"])
    for arm in ARMS:
        d = data[arm]
        check(d["versions"] == {"openai": "3.76.1", "pydantic": "2.14.4", "pytest": "9.2.0"} and
              d["python"] == "3.12.4" and d["unicode"] == "15.0.0" and d["attempts"] == [], "environment")
        check(d["modules"] == selected and len(selected) == 63, "loaded sources")
        failures = ["test_argument_text_distinguishes_vowel_signs"] * 2
        failures += ["test_argument_text_matches_canonically_equivalent_spelling"]
        expected = ({"code": 1, "counts": {"passed": 39, "failed": 3}, "failed": failures}
                    if arm == "main" else {"code": 0, "counts": {"passed": 42}, "failed": []})
        check(d["tests"] == expected, "source tests")
        corpus(arm, d["corpus"])
        marks(arm, d["marks"])
        check(d["examples"].keys() == CASES.keys(), "case IDs")
        for key, row in d["examples"].items():
            matrix(arm, key, row)
    seq = [data[v]["corpus"]["decisions"] for v in ARMS]
    check(Counter("".join(v) for v in zip(*seq)) == {"111": 2004, "011": 14294, "001": 12}, "transitions")
    for left, right, delta in (("main", "proposal", {(1, 1): 50, (0, 0): 42, (1, 0): 18, (0, 1): 18}),
                               ("proposal", "control", {(1, 1): 68, (0, 0): 48, (0, 1): 12})):
        def scores(arm):
            return [row[3] for key in CASES for row in data[arm]["examples"][key]["single"]]
        check(Counter(zip(scores(left), scores(right))) == delta, "single-turn transitions")


if __name__ == "__main__":
    verify(records())
    print("Unicode 15.0 matched 2004, 16298, 16310 pairs. All 60 mark contrasts were distinct after the change.")
    print("Single-turn outcomes changed in 36 of 128 constructed rows, with 18 passing each way.")
    print("Matched two-host records, including 32 RUN checks per variant.")
