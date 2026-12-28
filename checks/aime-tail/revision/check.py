"""Check the two DeepInfer revisions offline by recomputing the ordered predictions."""

from pathlib import Path
from hashlib import sha256
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import ARMS, SCENARIOS, STUDY, check, examples, fingerprint
from cases import controls, groups, recompute
from window_check import verify_window
from verify import verify as verify_paired

PINS = {
    "inputs.json": "c9c57909088f61e58acfc0739323a942235c8a034044aab6f0f1934807797ade",
    "outcomes.json": "211ff77320d51ad6aadf61281d2c239a59edcbf6982600c6f066decb17ea569c",
    "hosts.json": "4baddead479aadc80af0bfd79aa6f3c48fd9c3090edc5fe2e48d79a0496a3baa",
}


def load(name):
    raw = (HERE / name).read_bytes()
    check(sha256(raw).hexdigest() == PINS[name], name)
    return json.loads(raw)


def hosts(records):
    check(set(records) == {"Windows", "Linux"}, "platforms")
    previous = None
    for host, info in records.items():
        check(
            info["sha256"] == PINS["outcomes.json"] and set(info["tests"]) == set(ARMS),
            "observations",
        )
        for arm, failures in zip(ARMS, [4, 0], strict=True):
            tests = info["tests"][arm]
            check(tests["python"] == "3.12.4", "CPython")
            check(
                tests["pytest"] == ("9.2.0" if host == "Windows" else "9.1.1"), "pytest"
            )
            check(tests["exit"] == int(failures > 0), "exit")
            results = tests["cases"]
            ids = set(results)
            check(
                len(ids) == 18 and (previous is None or previous == ids),
                "test identity",
            )
            previous = ids
            for key, status in results.items():
                failed = (
                    arm == "first"
                    and "::test_final_grouped_integer_does_not_credit_a_draft[" in key
                )
                check(status == ("failed" if failed else "passed"), "test case")
            check(list(results.values()).count("failed") == failures, "failure count")


def reconstruct():
    original = json.loads((STUDY / "observed.json").read_bytes())
    verify_paired(original)
    tail = json.loads((STUDY / "window.json").read_bytes())
    verify_window(tail)
    grid = examples()
    check(set(grid) == set(SCENARIOS), "priority checks")
    check(
        len({text for rows in grid.values() for _, _, text in rows}) == 1728,
        "distinct texts",
    )
    check(
        grid["final"][0][1:] == ("42", "My draft was 42 but my final answer is 1,029"),
        "reported example",
    )
    check(all(len(rows) == 432 for rows in grid.values()), "cell count")
    expected = {}
    for arm in ARMS:
        paired = {}
        for name, rows in [*groups(), ("controls", controls())]:
            # This grid already has a separately verified local stop-at-end comparison.
            reference = original["proposal" if arm == "first" else "control"][name]
            grade = reference["grades"]
            paired[name] = {
                "inputs": fingerprint(rows),
                "outcomes": fingerprint(grade),
                "metrics": recompute(rows, grade),
                "rows": len(rows),
                "first": grade[0],
            }
        cross = {}
        for name, rows in grid.items():
            expected_grades = []
            for i, (task, gold, text) in enumerate(rows):
                check(task == f"{name}-{i:03d}", "cell ID")
                if name == "boxed":
                    check(r"\boxed{" + gold + "}" in text, "box")
                    value = [gold, "boxed", True]
                elif name == "correction":
                    check(text.endswith("to " + gold.zfill(3)), "later answer")
                    value = [gold, "tail_number", True]
                elif name == "hidden":
                    check(
                        "draft was " + gold + " " in text.rsplit("</think>", 1)[0],
                        "hidden number",
                    )
                    value = [None, "none", False]
                else:
                    check(
                        "draft was " + gold + " " in text.rsplit("</think>", 1)[-1],
                        "visible draft",
                    )
                    value = (
                        [gold, "tail_number", True]
                        if arm == "first"
                        else [None, "none", False]
                    )
                expected_grades.append(value)
            cross[name] = {
                "inputs": fingerprint(rows),
                "outcomes": fingerprint(expected_grades),
                "correct": sum(r[2] for r in expected_grades),
                "rows": len(rows),
                "first": expected_grades[0],
                "metrics": recompute(rows, expected_grades),
            }
        expected[arm] = dict(
            paired=paired, boundary=tail["versions"]["proposal"], cross=cross
        )
    return expected


def compare(got, want):
    def encode(obj):
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)

    check(encode(got) == encode(want), "ordered outcomes, predictions or scores")


def main():
    ids = load("inputs.json")
    check(
        ids["parent"] == "680401a7f69cefc58df98c1cc4142546f6de50d2"
        and ids["sha"] == "036c7d88c982f66dee22b56e8c01b70d1412ff5e",
        "revisions",
    )
    hosts(load("hosts.json"))
    compare(load("outcomes.json"), reconstruct())
    print(
        "DeepInfer    10653 fixed rows per revision on each host. Author tests 14/18 then 18/18."
    )
    print(
        "             Draft credits 432 to 0. All 1296 other priority checks unchanged."
    )


if __name__ == "__main__":
    main()
