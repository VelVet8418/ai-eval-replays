"""Check the stored CLI results without running or downloading upstream code."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases import controls, groups, recompute
from window_check import verify_record

PIN = "cb4f2147a199a6b1be5e99b5895116f07160921be2b6aed0c70646e83fba1ab6"
ARMS = ("base", "proposal", "control")
LAYOUTS = {
    "suffix": [(0.5, 0.5), (0.5, 1.0), (0.25, 0.5)],
    "draft": [(0.5, 1.0), (0.5, 0.5), (0.25, 0.5)],
    "neither": [(0.25, 0.5), (0.25, 0.5), (0.0, 0.0)],
    "both": [(0.75, 1.0), (0.75, 1.0), (0.5, 1.0)],
}


def check(condition, context):
    if not condition:
        raise ValueError(context)


def control_prediction(kind, value, text, arm):
    """Expected record from construction of the 165 control inputs."""
    tail = "tail_number"
    if kind in ("bare", "negative", "think"):
        return (value, tail) if arm == "base" else (None, "none")
    if kind == "boxedgroup":
        return (str(1000 + int(value)), "boxed")
    if kind in ("afterbox", "boxed", "wrong"):
        return (str(int(value) + int(kind == "wrong")), "boxed")
    if kind == "minus":
        return ("-" + value, tail)
    if kind.startswith("cut"):
        start = max(0, len(text) - 400)
        if arm != "base" and (kind == "cutcomma" or start > 1):
            return (None, "none")
        fragment = text.strip()[start:].split(",")[-1]
        return (str(int(fragment)), tail) if fragment else (None, "none")
    check(kind in {"comma", "list", "positive", "later"}, kind)
    return (value, tail)


def expected(rows, index, text, arm, label):
    if label == "controls":
        key, value, _ = rows[index]
        return control_prediction(key.split("-")[0], value, text, arm)
    if index % 2:
        return text[7:-1], "boxed"
    # Position zero of the four-row block has the suffix as its reference.
    # Position two has the earlier draft. No pattern matching on completions is needed.
    origin = index - index % 4
    return {
        "base": (rows[origin][1], "tail_number"),
        "proposal": (rows[origin + 2][1], "tail_number"),
        "control": (None, "none"),
    }[arm]


def verify(data):
    check(set(data) == set(ARMS), "versions")
    scenarios = dict(groups())
    scenarios["controls"] = controls()
    check(len({(x[1], x[2]) for x in scenarios["controls"]}) == 165, "distinct controls")
    for j, arm in enumerate(ARMS):
        check(data[arm].keys() == scenarios.keys(), "layouts")
        for label, rows in scenarios.items():
            d = data[arm][label]
            grades = d["grades"]
            n = 165 if label == "controls" else 192
            count = 165 if label == "controls" else 96
            check(d["coverage"] is True and len(grades) == len(rows) == n, "complete")
            check(
                type(d["tasks"]) is int and d["tasks"] == len(set(r[0] for r in rows)) == count, "tasks"
            )
            for i, ((_, gold, text), item) in enumerate(zip(rows, grades, strict=True)):
                pred, kind = expected(rows, i, text, arm, label)
                check(
                    item[:2] == [pred, kind] and len(item) == 3 and item[2] is (pred == gold),
                    f"{arm}/{label}/{i} prediction, extraction or grade",
                )
            check(d["sources"] == dict(Counter(x[1] for x in grades)), "source totals")
            actual = recompute(rows, grades)
            check(
                actual == d["metrics"] and all(type(x) is float for x in d["metrics"].values()), "Pass@k"
            )
            if label != "controls":
                check((actual["Pass@1"], actual["Pass@2"]) == LAYOUTS[label][j], "paired outcome")
    for label in LAYOUTS:
        before, after = [data[k][label]["grades"] for k in ARMS[:2]]
        flips = Counter((x[2], y[2]) for x, y in zip(before, after) if x[2] != y[2])
        check(flips == {(False, True): 48, (True, False): 48}, label)
    check(data["control"]["controls"] == data["proposal"]["controls"], "control stability")


def main():
    source = (HERE / "observed.json").read_bytes()
    check(sha256(source).hexdigest() == PIN, "observations checksum")
    verify(json.loads(source))
    records = json.loads((HERE / "hosts.json").read_bytes())
    check(set(records) == {"Windows", "Linux"}, "hosts")
    previous = None
    for info in records.values():
        check(info["sha256"] == PIN and set(info["author_tests"]) == set(ARMS), "host digest")
        for arm, passed in zip(ARMS, [5, 12, 12]):
            d = info["author_tests"][arm]
            check(d["python"] == "3.12.4" and d["exit"] == int(passed < 12), "interpreter or exit")
            check(
                Counter(d["cases"].values()) == Counter(passed=passed, failed=12 - passed),
                "author tests",
            )
            previous = previous or set(d["cases"])
            check(previous == set(d["cases"]), "test identity")
    print("DeepInfer    4 layouts x 96 tasks x 2 responses plus 165 controls per variant.")
    print("             48 gains and 48 losses per layout. Pass@2 moves in either direction.")


if __name__ == "__main__":
    main()
    verify_record()
