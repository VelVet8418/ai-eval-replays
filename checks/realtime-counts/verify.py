"""Reconstruct every 4-row design, both validators and the paired pytest outcomes."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
PIN = "9234c92d16bbe7db4df54d1f5e4f9b9aba5deee3726c7a3c607cd5fa268cf436"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def encode(x):
    return json.dumps(x, allow_nan=False, separators=(",", ":"), sort_keys=True).encode("ascii")


def load(name):
    def unique(pairs):
        d = dict(pairs)
        check(len(d) == len(pairs), "duplicate field")
        return d
    return json.loads((HERE / name).read_bytes(), object_pairs_hook=unique)


def expected(fixed):
    # Group by positions. No pandas and no source parser.
    partitions = ("abcd", "abcd", "abcd", "abbb", "abab", "aaaa")
    for layout, assignment in enumerate(partitions):
        for mask in range(16):
            flags = format(mask, "04b")
            failed = sum(any(flags[i] == "1" for i, p in enumerate(assignment) if p == group)
                         for group in set(assignment))
            for legacy in ([False, True] if layout >= 2 else [False]):
                if layout < 2:
                    fields = {"total_examples":4, "failed_examples":failed}
                else:
                    fields = {"total_rows":4, "failed_simulations":failed}
                    if not legacy:
                        fields["total_simulations"] = len(set(assignment))
                for as_text, edit in product((False, True), ("match", *fields)):
                    sent = dict(fields)
                    if edit != "match":
                        sent[edit] += -1 if edit.startswith("failed") and failed > 0 else 1
                    if as_text:
                        sent = {k:str(v) for k,v in sent.items()}
                    verdict = "disagreement" if fixed and edit != "match" else "accepted"
                    through_main = mask == 6 and not (legacy or as_text)
                    yield [layout, flags, legacy, as_text, edit, sent, verdict, through_main]


def validate(data, fixed):
    check(len(data) == 1088, "paired cases")
    counts = Counter()
    for i, (row, want) in enumerate(zip(data, expected(fixed), strict=True)):
        check(encode(row) == encode(want), "row " + str(i))
        counts[row[4]] += 1
    check(counts == {"match":320,"total_examples":64,"failed_examples":64,
                     "total_rows":256,"failed_simulations":256,"total_simulations":128}, "grid")
    check(sum(row[-1] for row in data) == 22, "CLI entry points")
    return counts


def verify():
    check(sha256((HERE / "snapshot.json").read_bytes()).hexdigest() == PIN, "snapshot")
    meta = load("snapshot.json")
    check(meta["author"] == "himanshu748", "credit")
    for name in ("probe.py","requirements.txt"):
        check(sha256((HERE/name).read_bytes()).hexdigest() == meta[name], name)
    for path in ("shared/result_types.py","shared/scripts/validate_eval_output.py",
                 "tests/test_output_integers.py"):
        check(meta["blobs"]["base"][path] == meta["blobs"]["head"][path], path)
    tests = meta["tests"]
    original, red, green = (tests[k]["cases"] for k in ("native-test","head-test","proposal-test"))
    check(len(original) == 135 and len(red) == 142 and red.keys() == green.keys(), "test sets")
    check(set(original.values()) == set(green.values()) == {"passed"}, "positive controls")
    check({k:v for k,v in red.items() if v == "passed"} == original, "identical original tests")
    check(sum(v == "failed" for v in red.values()) == 7, "new failing tests")
    for k, info in tests.items():
        check(info["versions"]["pandas"] == "3.1.2" and info["exit"] == int(k == "head-test"), "tests")
    for key in ("head-probe","proposal-probe"):
        data = load(key + ".json")
        validate(data, key.startswith("proposal"))
        pin = sha256(encode(data)).hexdigest()
        check(meta["records"][key] == {"Windows":pin,"Linux":pin}, key)
    print("Cookbook #3849 | 1088 pairs, 320 matching summaries, 768 mismatches, 7 new tests.")


if __name__ == "__main__":
    verify()
