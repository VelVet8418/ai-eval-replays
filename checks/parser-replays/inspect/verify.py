"""Check the OCRBench scorer, the stored Inspect AI samples and the parent study."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PIN = "5aaebeedef0c82c8ae4f55c0d1f6eb30a7e690bfbc4ad47f509fd8065df4995f"
PARENT = runpy.run_path(str(HERE.parent / "verify.py"))
LIGHT = PARENT["records"]()
ITEMS = list(runpy.run_path(str(HERE.parent / "design.py"))["ocr"]())
check, equal = PARENT["check"], PARENT["equal"]
CATEGORIES = ["Scene Text Recognition", "Handwritten Mathematical Expression Recognition"]
VERSIONS = {"inspect-ai": "0.3.158", "numpy": "2.4.0", "pillow": "12.1.0", "pytest": "9.1.1"}


def records():
    blob = (HERE / "hosts.json").read_bytes()
    check(sha256(blob).hexdigest() == PIN, "host manifest")
    manifest = json.loads(blob)
    for name, expected in manifest["files"].items():
        check(sha256((HERE / name).read_bytes()).hexdigest() == expected, name)
    data = {}
    for arm in ("base", "head"):
        raw = (HERE / (arm + ".json")).read_bytes()
        equal(manifest["observations"][arm], dict.fromkeys(["Windows", "Linux"], sha256(raw).hexdigest()), arm)
        data[arm] = json.loads(raw)
    return data


def assertions(arm, data):
    check(set(data) == {"versions", "blocked", "rows", "tests", "inspect", "boundaries"}, "fields")
    equal(data["versions"], VERSIONS, "versions")
    equal(data["blocked"], [], "attempted external requests")
    prefix = "kvv_selftest/test_ocr_answers.py::test_"
    ids = ["single_reference_is_not_a_list_of_characters"]
    ids += ["empty_alias_cannot_make_an_unrelated_prediction_correct[" + cat + "]" for cat in CATEGORIES]
    ids += [f"scorer_handles_empty_aliases_in_metadata_and_target[metadata{i}]" for i in range(2)]
    equal(data["tests"], {prefix + t: "passed" if arm == "head" else "failed" for t in ids}, "author tests")
    light = LIGHT["ocr-" + arm]
    equal(data["rows"], light["rows"], "direct vs lightweight")
    # Derive the fixed subset from enumerated term/reply indices, independently of probe.py.
    indices = [i for i in range(1, 1441) if ((i - 1) // 12) % 60 in (1, 2, 3, 17, 31, 45)]
    check(len(indices) == 144, "sample count")
    saved = [[i, light["rows"][i-1]] for i in indices]
    total = sum(score for _, score in saved)
    equal(data["inspect"], {"saved": saved, "credited": total, "accuracy": total / 144}, "read-back scores")
    return saved


def boundaries(arm, rows):
    # Reference text that looks like a Python list is interpreted only on fallback.
    cases = [
        ("literal_brackets", "[]", "[]", "10", "10"),
        ("literal_list", "['red']", "red", "01", "01"),
        ("word_inside_word", ["red"], "credit", "11", "11"),
        ("short_number", ["42"], "1420", "11", "11"),
        ("case", ["GREEN"], "green", "11", "00"),
        ("space", ["xy"], "x y", "00", "11"),
        ("blank", " ", "black blue", "00", "00"),
        ("multi", ["cat", "dog"], "DOG", "11", "00"),
        ("order", ["green", "blue"], "green", "11", "11"),
        ("none", [], "blue", "00", "00"),
        ("numeric", "42", "2", "00", "00"),
        ("symbol", ["0"], "0", "11", "11"),
    ]
    expected = []
    for key, ref, text, *answers in cases:
        for cat, pair in zip(CATEGORIES, answers, strict=True):
            if arm == "base":
                pair = {"literal_list": "11", "blank": "11", "numeric": "10"}.get(key, pair)
            expected.append([key, cat, ref, text, *map(int, pair)])
    equal(rows, expected, "boundary controls")


def verify(data):
    logs = {}
    for arm, result in data.items():
        PARENT["ocr"](arm, LIGHT["ocr-" + arm], ITEMS)
        logs[arm] = assertions(arm, result)
        boundaries(arm, result["boundaries"])
    changes = Counter()
    changed = Counter()
    for (i, a), (j, b) in zip(logs["base"], logs["head"], strict=True):
        check(i == j, "logged id")
        changes[a, b] += 1
        if a != b:
            item = ITEMS[i-1]
            changed[item[3], item[5]] += 1
    check(changes == {(1, 0): 58, (0, 0): 46, (1, 1): 40}, "runner transitions")
    expect = {(label, via): n for label, n in [("blanks", 12), ("leading", 7), ("trailing", 7)]
              for via in ("metadata", "target")}
    check(changed == {**expect, ("scalar", "metadata"): 6}, "logged mechanisms")
    direct = Counter(zip(data["base"]["rows"], data["head"]["rows"], strict=True))
    check(direct == {(1, 0): 735, (0, 0): 593, (1, 1): 112}, "direct transitions")


if __name__ == "__main__":
    verify(records())
    print("Inspect AI | five tests, 1440 direct scores per revision, 144 logged samples checked per revision.")
    print("58 lost credit, 86 unchanged. The log sample is a subset. 48 separate boundary calls matched.")
