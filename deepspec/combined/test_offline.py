"""Small independent changes to the recorded observations. No file is edited."""
from pathlib import Path
from copy import deepcopy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify as v


def main():
    if not __debug__:
        raise SystemExit("Run without -O or -OO.")
    w, l = v.data("windows"), v.data("linux")
    hashes = {key: row["hashes"] for key, row in l["trees"].items()}
    v.compare(w, l, hashes)
    first = "m100first"
    again = "m101first"
    limit = "test_eval_dataset_limit.DatasetLimitTests.test_read_only_requested_rows"
    preserve = "test_eval_dataset_output.DatasetOutputTests.test_existing_output_is_untouched"
    edits = {
        "source PR": lambda a, b: a["heads"].update({"101": v.PINS["100"]}),
        "Windows changed files": lambda a, b: a["rows"][first]["changes"].pop(),
        "Windows local commit": lambda a, b: a["rows"][again].update(commit="a" * 40),
        "Windows method": lambda a, b: a["rows"]["base"]["cases"][preserve].update(actual="failed"),
        "Windows zero vs false": lambda a, b: a["rows"]["101"].update(skipped=False),
        "Windows limit": lambda a, b: a["rows"]["base"]["cases"][limit]["subtests"][0].update(limit=True),
        "Windows missing limit": lambda a, b: a["rows"][again]["cases"][limit]["subtests"].pop(),
        "Windows root": lambda a, b: a["rows"][first]["discovery"][0].update(methods=v.METHODS),
        "Windows missing suite": lambda a, b: a["rows"][again]["discovery"][1].update(reported=0),
        "Windows count": lambda a, b: a["rows"][first].update(tracked_paths=93),
        "Linux parent order": lambda a, b: b["trees"]["101+100"]["parents"].reverse(),
        "Linux tree": lambda a, b: b["trees"]["base"].update(tree=v.MERGED),
        "Linux extra test": lambda a, b: b["trees"]["100+101"]["supplemented"].append(v.TESTS[1]),
        "Linux other test": lambda a, b: b["trees"]["101"]["hashes"].update({v.TESTS[0]: "0" * 64}),
        "Linux version": lambda a, b: b["versions"].update({"3.12": "Python 3.12.5"}),
        "Linux identical trials": lambda a, b: b["runs"].__setitem__(2, b["runs"][0]),
        "Linux missing trial": lambda a, b: b["runs"].pop(),
        "Linux changed method": lambda a, b: b["runs"][0]["nodes"].update({v.LIMIT[1]: "ok"}),
        "Linux discovery": lambda a, b: b["runs"][1].update(missing=[]),
        "Linux exit code": lambda a, b: b["runs"][1].update(exit=0),
        "Linux success integer": lambda a, b: b["runs"][0].update(reported_ok=0),
        "Linux invalid duration": lambda a, b: b["runs"][0].update(seconds=float("nan")),
        "Linux worker count": lambda a, b: b["work"].update(workers=1),
    }
    for label, change in edits.items():
        a, b = deepcopy(w), deepcopy(l)
        change(a, b)
        try:
            v.compare(a, b, hashes)
        except AssertionError:
            continue
        raise AssertionError("Accepted: " + label)
    assert len(edits) == 23
    print("Rejected 23 edits to method, branch and discovery records.")


if __name__ == "__main__":
    main()
