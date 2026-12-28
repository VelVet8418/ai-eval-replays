"""Independently score this restricted title vocabulary and audit every paired response."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import string
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from study import inputs, FORMATS, MODEL, LIMIT

PINS = {
    "study.py": "c9234938b389281141f4b9b6d8b6993fd27542c99be6a66d43b60e4ded8475ba",
    "responses.json": "7092d9fa05169b9e4c51167902fbbdfe83a5ac471fd0af7e48493b3b6e6fb796",
    "scores.json": "fd7eb2d138c3144021f82194359561e096c653d9b0bdc244775a08695c878d9b",
}
EXPECTED = {"open": [5, 25, 8, 15], "joined": [24, 48, 8, 16], "array": [0, 0, 8, 16]}


def check(ok, what):
    if not ok:
        raise ValueError(what)


def packed(x):
    return json.dumps(x, sort_keys=True, allow_nan=False)


def read():
    for name, pin in PINS.items():
        check(sha256((HERE / name).read_bytes()).hexdigest() == pin, name)
    check(
        json.loads((HERE / "hosts.json").read_bytes())
        == dict.fromkeys(("Windows", "Linux"), PINS["scores.json"]),
        "hosts",
    )
    return [json.loads((HERE / name).read_bytes()) for name in ("responses.json", "scores.json")]


def grade(pred, truth):
    # This small alphabet contains no numbers or articles. Remove ASCII
    # punctuation and try every alignment including zero-valued padding.
    def words(items):
        return [
            tuple(x.lower().translate(str.maketrans("", "", string.punctuation)).split())
            for x in items
        ]

    a, b = words(pred), words(truth)
    em = float(set(a) == set(b))
    size = max(len(a), len(b))

    def f1(x, y):
        left, right = set(x), set(y)
        return 2 * len(left & right) / (len(left) + len(right)) if left and right else 0.0

    best = max(
        sum(f1(x, y) for x, y in zip(perm, b)) for perm in permutations(a + [()] * (size - len(a)))
    )
    return dict(em=em, f1=round(best / size, 2))


def row_check(q, r, observed):
    text = r["text"]
    check(isinstance(text, str) and text, "response")
    check(set(r) == {"text", "prompt_tokens", "completion_tokens", "total_tokens"}, "usage keys")
    check(all(type(r[x]) is int and r[x] > 0 for x in r if x != "text"), "token counts")
    check(r["prompt_tokens"] + r["completion_tokens"] == r["total_tokens"], "total usage")
    truth = q["spans"]
    wanted = {
        "base": {"em": float(text == ", ".join(truth))},
        "drop": grade([text], truth),
        "split": grade(text.split(", "), truth),
    }
    if q["format"] == "array":
        decoded = json.loads(text)
        check(decoded == truth, "title boundaries and order")
        wanted["decoded"] = grade(decoded, truth)
    check(packed(wanted) == packed(observed), q["id"])


def verify(meta, ratings):
    check(
        packed({k: v for k, v in meta.items() if k != "rows"})
        == packed(
            dict(
                requested=MODEL,
                reported="glm-5.3-flash",
                provider="Zhipu Coding Plan",
                temperature=0,
                max_tokens=LIMIT,
                stream=False,
                date_utc="2026-12-28",
                calls=144,
                finish="stop",
            )
        ),
        "call metadata",
    )
    rows = meta["rows"]
    questions = list(inputs())
    check(len({q["prompt"] for q in questions}) == len(questions) == 144, "prompt grid")
    check(set(rows) == set(ratings) == {q["id"] for q in questions}, "ids")
    totals = Counter()
    grouped = defaultdict(list)
    for q in questions:
        rid = q["id"]
        r = rows[rid]
        row_check(q, r, ratings[rid])
        totals.update({k: v for k, v in r.items() if k != "text"})
        grouped[q["pair"], q["format"]].append(q)
    check(
        totals == dict(prompt_tokens=15123, completion_tokens=8338, total_tokens=23461),
        "consumption",
    )
    result = {}
    for mode in FORMATS:
        count = 0
        for i in range(24):
            x, y = grouped[i, mode]
            check(x["side"] == 0 and y["side"] == 1 and x["spans"] != y["spans"], "two structures")
            check(", ".join(x["spans"]) == ", ".join(y["spans"]), "equal display text")
            count += int(rows[x["id"]]["text"] == rows[y["id"]]["text"])
        scores = [ratings[q["id"]] for q in questions if q["format"] == mode]
        result[mode] = [count] + [
            int(sum(r[key]["em"] for r in scores)) for key in ("base", "drop", "split")
        ]
    check(result == EXPECTED, "collision and EM counts")
    return result


def report():
    verify(*read())
    print(
        "Titles       144 recorded responses. Identical pairs out of 24 each: 5 open, 24 joined, 0 array."
    )


if __name__ == "__main__":
    report()
