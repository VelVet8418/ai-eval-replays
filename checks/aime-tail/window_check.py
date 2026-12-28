"""Check each prediction at the 400-character fallback boundary, offline."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from window import design, check

PIN = "345d61163005eee5e3763d27d581b309f959a50c6d010e7fca1c8ece42715ff5"
TASKS = "visible cut-sign cut-digit positive boxed think later outside".split()
ARMS = ("base", "proposal", "boundary")


def ordered(items):
    data = json.dumps(items, ensure_ascii=True, separators=(",", ":"))
    return sha256(data.encode("ascii")).hexdigest()


def prediction(label, n, arm):
    """Expected result from which characters survive in the constructed reply."""
    digits = str(n)
    if label == "boxed":
        return [digits, "boxed", True]
    if label == "outside" or (label == "cut-digit" and (arm != "base" or n < 10)):
        return [None, "none", False]
    if label == "cut-digit":
        return [str(int(digits[1:])), "tail_number", False]
    negative = label in ("visible", "think") or (label == "cut-sign" and arm == "boundary")
    return [("-" if negative else "") + digits, "tail_number", not negative]


def verify_window(data):
    rows = list(design())
    check(len(rows) == len({r[2] for r in rows}) == 7992, "distinct responses")
    check(set(data) == {"inputs", "versions"}, "boundary record shape")
    check(
        data["inputs"]
        == ordered(rows)
        == "8c01b2b6882f4dfbcb5b59ceb1cf26caee227cad858959adf6d6ddc8670c9c8a",
        "input order",
    )
    for j, label in enumerate(TASKS):
        for n in range(1, 1000):
            task, gold, text = rows[j * 999 + n - 1]
            check((task, gold) == (label + "-" + str(n), str(n)), "task order")
            offset = len(text) - 400
            if label in ("visible", "cut-sign", "cut-digit"):
                check(text.index("-") + TASKS.index(label) == offset, "position of minus")
            if label == "positive":
                check(text[offset:].startswith(gold + " "), "positive sign control")
            if label == "later":
                check(text.endswith("to " + gold), "later correction")
            if label == "boxed":
                check("\\boxed{" + gold + "}" in text[:offset], "box outside tail")
            if label == "think":
                check(
                    text.startswith("<think>scratch</think>My final answer is -" + gold),
                    "thinking prefix",
                )
            if label == "outside":
                check(all(not c.isdigit() for c in text[-400:]), "number outside tail")
    check(set(data["versions"]) == set(ARMS), "boundary arms")
    for arm, summary in data["versions"].items():
        check(set(summary) == set(TASKS), "boundary tasks")
        for label, item in summary.items():
            grades = [prediction(label, n, arm) for n in range(1, 1000)]
            expected = {
                "answer_42": grades[41],
                "correct": sum(g[2] for g in grades),
                "sources": dict(Counter(g[1] for g in grades)),
                "ordered_grades": ordered(grades),
            }
            check(
                json.dumps(item, sort_keys=True) == json.dumps(expected, sort_keys=True),
                arm + "/" + label,
            )


def verify_record():
    raw = (HERE / "window.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN, "boundary record")
    check(
        json.loads((HERE / "window-hosts.json").read_bytes()) == {"Windows": PIN, "Linux": PIN},
        "boundary receipts",
    )
    verify_window(json.loads(raw))
    print("             7992 boundary cases per version. 999 cut signs change the grade.")


if __name__ == "__main__":
    verify_record()
