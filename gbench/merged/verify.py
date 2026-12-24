"""Offline checks for three Google DeepMind merges and three pinned native runs."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import HERE, REPO, BASE, PAIRS, require
from sources import A, B, C, METHOD, INPUTS, STUBS, PERF, STRESS, FILES

REVIEWS = {142: 6484884565, 165: 6497815426, 173: 6497825181}
RUNS = {
    165: (51504249212, [159519224458, 159519224899, 159519224850, 159519225035]),
    173: (51545084931, [159519697140, 159519696956, 159519696992, 159519696974]),
}
NAMES = ("pytest (3.11)", "pytest (3.12)", "pytest-macos", "pytest-windows")
TIMERS = [STUBS + "::test_stress_point_end_to_end_against_the_stub[" + str(v) + "]"
          for v in (False, True)]
HISTOGRAM = {PERF + "::test_nonfinite_histogram_counts_are_refused[" + p + "]" for p in
             ("nan-100.0-100.0", "99.0-nan-100.0", "99.0-100.0-nan", "99.0-inf-inf")}
SPECDEC = INPUTS + "::test_a_specdec_bump_moves_only_the_specdec_id"


def inputs():
    return [json.loads((HERE / (name + ".json")).read_bytes()) for name in
            ("receipts", "live", "sources", "files", "windows", "linux", "driver")]


def jobs(number, records):
    if number == 142:
        require(records == [], "no job breakdown was collected for #142")
        return
    run, ids = RUNS[number]
    require([r["name"] for r in records] == list(NAMES), "four job names")
    linux = 11608 if number == 165 else 11604
    for i, row in enumerate(records):
        require(row["job"] == f"{BASE}/actions/runs/{run}/job/{ids[i]}", "job link")
        first, second = row["sessions"]
        primary = dict(passed=(linux, linux, 401, 258)[i], skipped=(123, 123, 2, 1)[i], xfailed=2)
        if i < 2:
            primary["warnings"] = (25, 153)[i]
        other = dict(passed=(5, 5, 15, 17)[i])
        if i == 3:
            other["deselected"] = 2
        require(first["counts"] == primary and second["counts"] == other, "session totals")


def commits(report, live, graph, files):
    require(report["repo"] == REPO and report["tip"] == B, "merge snapshot")
    require(graph["base"] == B and graph["tip"] == C and graph["ahead_by"] == 3
            and graph["behind_by"] == 0 and len(graph["commits"]) == 3
            and graph["commits"][-1] == C, "post-merge comparison")
    require(set(files) == set(graph["revisions"]) == {A, B, C}, "source snapshots")
    for rev, items in files.items():
        graph_row = graph["revisions"][rev]
        require(set(items) == set(FILES) and
                {p: f["oid"] for p, f in items.items()} == graph_row["blobs"], "blob ids")
        require(all(re.fullmatch("[a-f0-9]{64}", x["sha256"]) and x["size"] > 0
                    for x in items.values()), "source digests")
    require(graph["revisions"][B]["parents"] == [A] and
            graph["revisions"][C]["parents"] == [graph["commits"][-2]], "direct parents")
    for left, right, changed in ((A, B, {STUBS}), (B, C, {METHOD, INPUTS})):
        require({p for p in FILES if files[left][p] != files[right][p]} == changed, "source changes")
    require([r["number"] for r in report["entries"]] == [r["pr"] for r in live] == list(PAIRS),
            "PR numbers")
    for row, raw in zip(report["entries"], live):
        n = row["number"]
        head, rev, paths = PAIRS[n]
        require(row["pr_head"] == head and row["commit"] == row["sha"] == rev and
                row["url"] == f"{BASE}/commit/{rev}", "PR revision")
        require(row["review"] == f"{BASE}/pull/{n}#pullrequestreview-{REVIEWS[n]}", "review url")
        require(row["author"] == "VelVet8418" and all(row[k] is True for k in
                ("attributed", "same_files", "identical", "reachable")), "merge attribution")
        require(row["checks"] == {"SUCCESS": 12, "SKIPPED": 4}, "check totals")
        require(row["files"] == paths == [x["path"] for x in raw["files"]], "paths")
        if rev in (A, B):
            require(row["parents"] == graph["revisions"][rev]["parents"], "merge parent")
        for item in raw["files"]:
            path = item["path"]
            observed = files[B][path]
            require(row["head"][path] == row["merged"][path] ==
                    dict(oid=observed["oid"], size=item["bytes"]) and
                    observed["size"] == item["bytes"] and observed["sha256"] == item["sha256"],
                    "PR bytes at merge and at #173")
        jobs(n, row["pytest"])


def verify(report, live, graph, files, windows, linux, driver):
    commits(report, live, graph, files)
    require(set(windows) == set(linux) == {A, B, C}, "three native snapshots")
    methods = windows[C]["methods"]
    require(windows[C]["source"] == files[C][METHOD]["sha256"], "method source")
    require(methods["stress"]["methodology_components"]["itl_metric"] == 4 and
            "itl_metric4" in methods["stress"]["methodology_version"].split(".") and
            all("itl_metric" not in methods[k]["methodology_components"]
                for k in ("serving", "specdec")), "method version")
    cases = {}
    for rev in (A, B, C):
        win, lin = windows[rev]["groups"], linux[rev]["groups"]
        require(set(win) == set(lin) == ({"165"} if rev == A else {"165", "173"}), "test groups")
        require(linux[rev]["python"] == "Python 3.12.4" and
                linux[rev]["packages"]["pytest"] == "8.2.1", "Linux versions")
        found = set()
        for name in win:
            w, l = win[name], lin[name]
            require(w["versions"]["python"] == "3.12.4" and w["versions"]["pytest"] == "9.2.0",
                    "Windows versions")
            selected = [PERF, STRESS, INPUTS] if name == "165" else [STUBS]
            require(w["selection"] == selected and w["sha256"] == l["sha256"] ==
                    {p: files[rev][p]["sha256"] for p in selected}, "tested file bytes")
            require(w["exit"] == l["exit"] == l["process_exit"] == 0 and
                    l["worker_exits"] == [0] * (2 if name == "165" else 14), "native exit codes")
            require(w["cases"] == l["cases"] and set(w["cases"].values()) == {"passed"},
                    "paired node outcomes")
            require(w["counts"] == dict(passed=len(w["cases"]), failed=0, skipped=0)
                    and l["counts"] == dict(passed=len(w["cases"])), "native totals")
            require(all(l[k]["methodology_components"].get("itl_metric") == (4 if k == "stress" else None)
                        for k in ("stress", "serving")), "Linux ITL method")
            found.update(w["cases"])
        expected = {PERF: 33, STRESS: 85, INPUTS: 99 if rev == C else 98}
        if rev != A:
            expected[STUBS] = 19
            require(set(TIMERS) <= found, "both timers")
        require(Counter(k.split("::")[0] for k in found) == expected and
                HISTOGRAM <= found, "per-file and histogram cases")
        cases[rev] = found
    require(cases[B] == cases[A] | {n for n in cases[B] if n.startswith(STUBS + "::")} and
            cases[C] == cases[B] | {SPECDEC}, "differences by revision")
    first = driver["unguarded"]
    require(driver["sha"] == C and first["165"]["counts"] == {"passed": 217}
            and first["173"]["counts"] == {"passed": 17, "failed": 2}
            and first["173"]["exit"] == 1 and first["173"]["failed"] == TIMERS,
            "first Linux attempt")
    require(all(first[k]["tests"] == linux[C]["groups"][k]["sha256"] for k in first),
            "first attempt sources")
    require(all(r == dict(exit=1, missing_report=True) for r in driver["incomplete"].values())
            and len(driver["incomplete"]) == 2, "incomplete recorder run")
    focus = driver["guard_only"]
    require(focus["cases"] == dict.fromkeys(TIMERS, "passed") and
            focus["exit"] == focus["process_exit"] == 0, "entry guard control")
    reentry = driver["child_import"]
    require(reentry["sha"] == C and reentry["focus-original.txt"]["nested_pytest_would_run"] is True
            and reentry["guard.py"]["nested_pytest_would_run"] is False and
            reentry["child_exit"] == reentry["parent_exit"] == 0, "spawn behavior")


if __name__ == "__main__":
    verify(*inputs())
    print("3 merged PRs. 8 CI jobs. Windows and Linux agree on 216, 235 and 236 cases.")
