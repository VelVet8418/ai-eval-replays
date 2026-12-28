"""Check the aggregate outcomes, ordered fingerprints and declared coverage offline."""

from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from design import LABELS, check, digest, summary

PIN = "66d4e8cbcdaf3f5b5954a1bd2733a795de24b01687f8b4c0c3a10fc73feee010"
SOURCE = "dee80369369543d78a7f977705e5e7fb6b985d66f384ebda1161daa1c231a5d7"
N = 1190
IDS = "afef6483674d3b01a8c1208b4bb276a52a66dce0fe11671b935b3ea20a5ac0c0"


def read():
    source = (HERE / "inputs.json").read_bytes()
    check(sha256(source).hexdigest() == SOURCE, "sources")
    hosts = json.loads((HERE / "hosts.json").read_bytes())
    check(hosts == {"Windows": PIN, "Linux": PIN}, "receipts")
    observed = (HERE / "observed.json").read_bytes()
    check(sha256(observed).hexdigest() == PIN, "observations")
    return json.loads(observed)


def verify(data):
    header = {k: v for k, v in data.items() if k != "groups"}
    check(
        digest(header)
        == digest({"size": N, "ends_with_mark": 3, "distinct": 1085, "ids": IDS, "proposal_tests": 7}),
        "header",
    )
    check(set(data["groups"]) == set(LABELS), "treatments")
    full = summary([[1, 1.0]] * N)
    zero = summary([[0, 0.0]] * N)
    for label, row in data["groups"].items():
        check(set(row) == {"base", "head", "two", "comparison"}, "record shape")
        for mode in ("base", "head", "two"):
            scores = row[mode]
            succeeds = (
                label in ("verbatim", "period")
                or (mode != "base" and label in ("danda", "double", "space"))
                or (mode == "head" and label == "quoted")
            )
            if succeeds or label in ("empty", "other", "wrong-ending"):
                check(digest(scores) == digest(full if succeeds else zero), label + " " + mode)
            else:
                zeros, mean = {
                    "danda": (410, 0.4345720226),
                    "double": (410, 0.4345720226),
                    "space": (0, 0.7929416325),
                    "quoted": (716, 0.2135560346),
                    "partial": (0, 0.7929533855 if mode == "head" else 0.7929416325),
                }[label]
                check(
                    digest(scores)
                    == digest(
                        dict(
                            count=N,
                            exact=0,
                            full_f1=0,
                            zero_f1=zeros,
                            mean_f1=mean,
                            ordered=scores["ordered"],
                        )
                    ),
                    label + " aggregate",
                )
                check(len(scores["ordered"]) == 64, "score digest")
        check(set(row["comparison"]) == {"base", "two"}, "comparisons")
        for prev, detail in row["comparison"].items():
            old, new = [row[key]["exact"] for key in (prev, "head")]
            changed = new - old + int(label == "partial")
            check((row[prev]["ordered"] == row["head"]["ordered"]) == (changed == 0), "changed rows")
            indices = IDS if changed == N else digest([]) if changed == 0 else detail["indices"]
            check(len(indices) == 64, "id digest")
            expected = dict(
                both=old,
                neither=N - new,
                gains=new - old,
                losses=0,
                changed=changed,
                f1_up=changed,
                f1_down=0,
                indices=indices,
            )
            check(digest(detail) == digest(expected), label + " transitions " + prev)
    groups = data["groups"]
    check(groups["danda"] == groups["double"], "same attached marks")
    check(groups["quoted"]["base"] == groups["quoted"]["two"], "two-mark control")
    check(groups["partial"]["base"] == groups["partial"]["two"], "partial control")


if __name__ == "__main__":
    verify(read())
    print("XQuAD        1190 Hindi references x 10 transformations. Seven proposal tests passed.")
    print("             Each appended mark gives 0 then 1190 exact matches. No model calls.")
