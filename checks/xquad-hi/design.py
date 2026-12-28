"""Score paired transformations of the answer strings in the public Hindi XQuAD split."""

from collections import Counter
from hashlib import sha256
import json
import re
import string
import unicodedata as ud

LABELS = (
    "verbatim",
    "period",
    "danda",
    "double",
    "space",
    "quoted",
    "other",
    "empty",
    "wrong-ending",
    "partial",
)
SYMBOLS = ("।", "॥")


def check(condition, what):
    if not condition:
        raise ValueError(what)


def digest(rows):
    return sha256(
        json.dumps(rows, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()


def variants(gold):
    # The extra token cannot be a normalized answer in this corpus.
    wrong = "zzcheck987654321"
    return (
        gold,
        gold + ".",
        gold + "।",
        gold + "॥",
        gold + " ।",
        "“" + gold + "”",
        wrong,
        "",
        wrong + "।",
        gold + " " + wrong + "।",
    )


def reference(text, mode):
    # Reference tokenization for the two pinned policies and a two-sign local control.
    text = text.lower()
    keep = []
    for c in text:
        if c in string.punctuation:
            continue
        if mode == "head" and ud.category(c).startswith("P"):
            continue
        if mode == "two" and c in SYMBOLS:
            continue
        keep.append(c)
    raw = "".join(keep)
    if mode != "head":
        raw = re.sub(r"\b(the|an|a)\b", " ", raw)
    return raw.split()


def expected(a, b, mode):
    left, right = reference(a, mode), reference(b, mode)
    overlap = len(list((Counter(left) & Counter(right)).elements()))
    total = len(left) + len(right)
    return [int(left == right), round(2 * overlap / total, 12) if total else float(mode != "head")]


def summary(items):
    return {
        "count": len(items),
        "exact": sum(r[0] for r in items),
        "full_f1": sum(r[1] == 1 for r in items),
        "zero_f1": sum(r[1] == 0 for r in items),
        "mean_f1": round(sum(r[1] for r in items) / len(items), 10),
        "ordered": digest(items),
    }


def contrast(ids, values):
    out = {}
    for before, after in (("base", "head"), ("two", "head")):
        left, right = [values[k] for k in (before, after)]
        counts = Counter((a[0], b[0]) for a, b in zip(left, right, strict=True))
        changes = [i for i, (a, b) in enumerate(zip(left, right, strict=True)) if a != b]
        out[before] = {
            "both": counts[(1, 1)],
            "neither": counts[(0, 0)],
            "gains": counts[(0, 1)],
            "losses": counts[(1, 0)],
            "changed": len(changes),
            "indices": digest([ids[i] for i in changes]),
            "f1_up": sum(a[1] < b[1] for a, b in zip(left, right, strict=True)),
            "f1_down": sum(a[1] > b[1] for a, b in zip(left, right, strict=True)),
        }
    return out
