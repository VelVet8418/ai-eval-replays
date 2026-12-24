"""Check the author's next revision with the old and new documentation crossed."""
from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docs import HERE, HARNESS, REVISION, SUITES, require

AFTER = "662b2cad1797d18f0dcb0ffa7e5d4d55ec123cde"
DOC = "docs/smoke.md"
SCANNER = "tests/test_shard_harness_suites.py"
CHANGES = {
    DOC: "4849447eb6f88729a73d2b29cf7454c3f55da7c596d51aca7e19075b01aac116",
    SCANNER: "0e3c9b2093f8a0b13a9a0c0c23c4e8235850c4b82607128223bdf1024900214e",
}


def check(previous, windows, linux):
    require(previous["rev"] == windows["previous"] == linux["before"] == REVISION
            and windows["revision"] == linux["after"] == AFTER, "paired revisions")
    require(windows["system"] == "Windows" and linux["system"] == "Linux" and
            windows["changed"] == linux["axes"] == [DOC, SCANNER], "two files")
    require(set(windows["rows"]) == {"old-old", "new-old", "old-new", "new-new"} and
            set(linux["cases"]) == {"old_old", "new_old", "old_new", "new_new", "doctor"}, "grid")
    original = previous["sha256"]
    fixed = linux["fixed_sha256"]
    require(all(fixed[k] == v for k, v in original.items() if k not in CHANGES), "unchanged modules")
    require(fixed["tests/test_doctor.py"] ==
            "5d1201daaebb02b901a48544245c0248537a0f5e55440b385df2a98a20393ac0", "test source")
    for pair, win in windows["rows"].items():
        doc, scanner = pair.split("-")
        lin = linux["cases"][doc + "_" + scanner]
        require(win["pytest"] == linux["pytest"] == "8.4.2" and
                win["python"] == linux["python"] == "3.12.4", "tooling")
        wanted = {p: (CHANGES if state == "new" else original)[p]
                  for p, state in ((DOC, doc), (SCANNER, scanner))}
        require(win["sha256"] == {**fixed, **wanted} and lin["sha256"] == wanted, "grid sources")
        outcomes = dict(previous["cases"])
        if scanner == "new":
            outcomes[HARNESS] = "passed"
        require(len(outcomes) == 15 and outcomes == win["cases"] == lin["tests"]
                and not win["errors"] and not lin["errors"], "grid node results")
        failed = int(scanner == "old")
        require(win["exit"] == lin["exit"] == lin["failures"] == failed, "grid outcome")
        lines = [[str(n), "gbench --doctor --evals " + s]
                 for n, s in enumerate(SUITES, 30 if doc == "new" else 27)] if failed else []
        require(win["matches"] == lines and lin["lines"] ==
                [f"{DOC}:{n}: {c}" for n, c in lines], "reported commands")
    win = windows["rows"]["new-new"]["doctor"]
    lin = linux["cases"]["doctor"]
    require(win["cases"] == lin["tests"] and len(lin["tests"]) == 16
            and set(lin["tests"].values()) == {"passed"} and not win["errors"] and not lin["errors"]
            and win["exit"] == lin["exit"] == 0 and lin["sha256"] == CHANGES, "doctor tests")


def main():
    data = [json.loads((HERE / name).read_bytes()) for name in
            ("pytest-windows.json", "new-windows.json", "new-linux.json")]
    check(*data)
    edits = [
        ((1, "revision"), REVISION),
        ((1, "rows", "old-new", "cases", HARNESS), "failed"),
        ((2, "cases", "new_old", "lines", 0), "wrong position"),
        ((2, "cases", "new_new", "sha256", DOC), data[0]["sha256"][DOC]),
        ((1, "rows", "new-old", "exit"), 0),
        ((1, "rows", "new-new", "doctor", "exit"), 1),
        ((2, "cases", "old_old", "failures"), 0),
    ]
    for path, new in edits:
        changed = deepcopy(data)
        obj = changed
        for key in path[:-1]:
            obj = obj[key]
        if obj[path[-1]] == new:
            raise RuntimeError(f"unchanged control {path}")
        obj[path[-1]] = new
        try:
            check(*changed)
        except ValueError:
            continue
        raise RuntimeError(f"undetected change {path}")
    print("Four pairings per host. The new scanner passed 15/15 with both guides. "
          "Doctor tests 16/16. Rejected 7 edits.")


if __name__ == "__main__":
    main()
