"""Check every measured score by counting matching markers, with no upstream dependencies."""

from collections import Counter
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "9d94203cf0b60b0dcf7806981d1ad706ea0a91bf1392b1454dc99c5b3fa4d7c6"
ORDERS = tuple(permutations(range(4)))
SCENARIOS = {"exact": (0, 1, 2, 3), "one": (1, 0, 2, 3), "both": (1, 0, 3, 2)}
INVALID = {"missing-class", "wrong-class", "duplicate-key", "extra-copy"}
VERSIONS = {
    "python": "3.12.4",
    "numpy": "1.26.4",
    "scipy": "1.14.1",
    "pandas": "2.2.3",
    "pytest": "8.4.2",
}


def check(condition, context):
    if not condition:
        raise ValueError(context)


def expected(left, right, markers, aligned):
    """Dice is 1 per matching one-pixel mask, 0 otherwise. Slice unions are fixed."""
    if aligned:
        # Join by key, even when answer and submission are permuted independently.
        submission = {key: markers[key] for key in right}
        pairs = ((key, submission[key]) for key in left)
    else:
        pairs = zip(left, (markers[key] for key in right), strict=True)
    matches = sum(u == v for u, v in pairs)
    return (6 + matches) / 10


def verify(data, host="Windows"):
    check(set(data) == {"base", "proposal"}, "variants")
    identities = set(data["base"]["tests"]["outcomes"])
    check(len(identities) == 11, "author test count")
    for label, record in data.items():
        aligned = label == "proposal"
        check(record["versions"] == VERSIONS, "versions")
        check(set(record["scores"]) == set(SCENARIOS), "predictions")
        check(set(record["invalid"]) == INVALID, "submission variants")
        tests = record["tests"]
        check(type(tests["code"]) is int and tests["code"] == int(not aligned), "test exit")
        check(tests["outcomes"].keys() == identities, "test identity")
        for test, outcome in tests["outcomes"].items():
            positive = test.endswith("::test_perfect_submission_scores_one")
            if host == "Linux" and test.endswith("::test_grading_does_not_mutate_inputs"):
                positive = True
            check(outcome == ("passed" if aligned or positive else "failed"), test)
        check(
            sum(v == "passed" for v in tests["outcomes"].values())
            == (11 if aligned else 1 + int(host == "Linux")),
            "passed tests",
        )
        for key, markers in SCENARIOS.items():
            obs = record["scores"][key]
            check(len(obs) == 576, "number of order pairs")
            for i, (left, right) in enumerate(product(ORDERS, repeat=2)):
                check(
                    type(obs[i]) is float and obs[i] == expected(left, right, markers, aligned),
                    f"{label}/{key} at {left} x {right}",
                )
            distribution = Counter(obs)
            if aligned:
                stable = {"exact": 1.0, "one": 0.8, "both": 0.6}
                check(distribution == {stable[key]: 576}, "key alignment")
            else:
                check(distribution == {0.6: 216, 0.7: 192, 0.8: 144, 1.0: 24}, "permutation counts")
        for name, obs in record["invalid"].items():
            check(len(obs) == 96, "malformed design")
            check(
                all(
                    (value is None) if aligned else (type(value) is float and value == 1.0)
                    for value in obs
                ),
                name,
            )
    before, after = (data[side]["scores"] for side in ("base", "proposal"))
    # Across layouts the bias goes both ways. A lower corrected grade can be the right answer.
    for name, wanted in {"exact": (552, 24, 0), "one": (408, 144, 24), "both": (0, 216, 360)}.items():
        pairs = list(zip(before[name], after[name], strict=True))
        check(
            tuple(sum((b > a) - (b < a) == sign for a, b in pairs) for sign in (1, 0, -1)) == wanted,
            "direction of change " + name,
        )


def frame_check(data, host):
    native = {"Windows": "int32", "Linux": "int64"}[host]
    for side in ("base", "proposal"):
        table = data[side]
        check(table["int_dtype"] == native, "NumPy default int")
        wanted = []
        for dtype, blank in product(("int64", "int32", "Int64"), (False, True)):
            predicted = ["predicted"] if blank and side == "base" else []
            changed = ["image_height", "image_width"] if side == "base" and dtype != native else []
            wanted.append(
                {
                    "input": dtype,
                    "blank": blank,
                    "output": [native if side == "base" else dtype] * 2,
                    "score": 0.6 if side == "base" else 1.0,
                    "changed": [predicted, predicted + changed],
                }
            )
        check(
            json.dumps(table["observations"], sort_keys=True) == json.dumps(wanted, sort_keys=True),
            host + " " + side + " input preservation",
        )


def main():
    hosts = json.loads((HERE / "hosts.json").read_bytes())
    check(
        hosts
        == {"Windows": PIN, "Linux": "c313ee0e2054d864215835e2f9b43da4903baab29ecc47fb3335f3ad36a5b881"},
        "receipts",
    )
    observations = {}
    for host, suffix in (("Windows", ""), ("Linux", "-Linux")):
        raw = (HERE / ("observations" + suffix + ".json")).read_bytes()
        check(sha256(raw).hexdigest() == hosts[host], "host digest")
        observations[host] = json.loads(raw)
        verify(observations[host], host)
        frame_check(json.loads((HERE / ("frames" + suffix + ".json")).read_bytes()), host)
    win, linux = (observations[host] for host in ("Windows", "Linux"))
    check(win["proposal"] == linux["proposal"], "proposal parity")
    for k in ("scores", "invalid", "versions"):
        check(win["base"][k] == linux["base"][k], k)
    print(
        "MLE-Bench    1728 order pairs across three predictions and 384 invalid submissions per version."
    )
    print("             Correct keys score 1.0 in 576/576 orders, up from 24/576.")
    print("             Parent passed 1/11 on Windows and 2/11 on Linux. Proposal passed 11/11 on both.")


if __name__ == "__main__":
    main()
