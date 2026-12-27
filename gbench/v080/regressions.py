"""Recount pinned pytest observations, pairing by node ID within each selection."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE / "evidence/regressions.json"
PIN = "de81d7a7a9af12fbe8c7ed5059a5cc964d4908f4fb90108dd25fefb27a83ef33"
BASE = "2a3519e50b87bd4672a82cb91a6061949520ea55"
DIFFS = {
    "245": ("missing-traces.patch", "bf2f54e275a25faba26e7f95cecfd345710c1a3a"),
    "246": ("source-index.patch", "abec81313305c874b69a065ce4d0767e1a23e7e8"),
    "247": ("mount-paths.patch", "379dee618ccecd1f73a920b96d941ed738ee5372"),
}
STATUS = dict(P="passed", F="failed", X="xfailed", S="skipped")
SHARED = {
    "base-regression", "245-regression", "246-regression", "pair-regression",
    "245-tests-only", "246-tests-only", "245-toy", "pair-pool", "base-native",
    "247-native", "trio-native", "base-extended", "pair-extended", "trio-extended",
    *(k + "-policy" for k in ("base", "245", "246", "247", "pair")),
}
EXTRA = {
    "Linux": {"base-toy", "pair-toy"},
    "Windows": {"base-pool"} | {k + "-" + s for k in ("base", "245", "246", "pair")
                                for s in ("client", "stubs")},
}


def check(test, message):
    if not test:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(doc, host, name, hashes=True):
    job = doc["runs"][host][name]
    cases = {}
    selections = doc["defaults"][job["selection"]]
    files = [flag for flag in selections if flag.startswith("tests/")]
    for node, code in zip(doc["nodes"], job["outcomes"], strict=True):
        if code == ".":
            continue
        check(code in STATUS and any(node.startswith(path) for path in files), host + " " + node)
        cases[node] = STATUS[code]
    check(type(job["exit"]) is int and job["exit"] == int("failed" in cases.values()), name + " exit")
    if hashes:
        raw = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
        check(sha(raw) == job["sha256"], name + " test identities")
    return cases


def subset(cases, reference):
    return {node: cases[node] for node in reference if node in cases}


def failures(cases):
    return {node for node, value in cases.items() if value == "failed"}


def passed(nodes):
    return dict.fromkeys(nodes, "passed")


def counts(group, ok, failed=0, skipped=0, expected=0):
    check(Counter(group.values()) == Counter(passed=ok, failed=failed, skipped=skipped, xfailed=expected),
          (ok, failed, skipped, expected, Counter(group.values())))


def verify(doc, hashes=True):
    check(doc["revision"] == BASE and doc["proposals"].keys() == DIFFS.keys(), "proposals")
    for pr, (file, revision) in DIFFS.items():
        info = doc["proposals"][pr]
        raw = (HERE / file).read_bytes()
        paths = sorted(re.findall(r"^\+\+\+ b/(.+)$", raw.decode(), re.M))
        check(info["paths"] == paths and info["diff"] == file and info["revision"] == revision
              and info["sha256"] == sha(raw), pr + " diff")
        check(info["checks"] == dict.fromkeys(
            ["ruff-undefined", "ruff-scope", "ruff-test", "identifiers", "golden"], 0), pr + " gates")
    check(doc["nodes"] == sorted(set(doc["nodes"])) and len(doc["nodes"]) == 1135, "test dictionary")
    check(doc["runs"].keys() == doc["versions"].keys() == EXTRA.keys(), "two hosts")
    all_runs = {}
    for host, more in EXTRA.items():
        win = host == "Windows"
        jobs = doc["runs"][host]
        check(jobs.keys() == SHARED | more, host + " selections")
        check(doc["versions"][host] == dict(python="3.12.4", pytest="9.2.0" if win else "8.4.2",
              pytest_asyncio="1.5.0" if win else "1.4.0"), "versions")
        runs = all_runs[host] = {name:decode(doc, host, name, hashes) for name in jobs}
        a, b = runs["245-tests-only"], runs["246-tests-only"]
        counts(a, 1, 2)
        counts(b, 0, 2)
        core = runs["base-regression"]
        counts(core, 324)
        check(len(core | a | b) == 329 and runs["245-regression"] == core | passed(a)
              and runs["pair-regression"] == core | passed(a) | passed(b), "independent merge tests")
        policy = runs["base-policy"]
        counts(policy, 29)
        check(all(job == policy for key, job in runs.items() if key.endswith("-policy")), "policy")
        pool = runs["pair-pool"]
        counts(pool, *([31, 11, 1] if win else [43]))
        fields = ("tests/test_compare_runs.py::", "tests/test_run_directories_merge_and_license_headers.py::")
        common = {k:v for k, v in core.items() if k.startswith(fields)}
        check(len(common) == 70 and runs["246-regression"] == common | pool | passed(b), "source selection")
        if win:
            check(runs["base-pool"] == pool, "existing pool outcomes")
            counts(runs["245-toy"], 6, 1)
            check(next(iter(failures(runs["245-toy"]))).endswith(
                "::test_lcb_grades_from_the_store_and_the_result_holds_no_test"), "LiveCodeBench")
            client = runs["base-client"]
            counts(client, 262, 1, 3, 2)
            check(failures(client) == {
                "tests/web/test_api.py::test_runs_compare_traces_download_containment_and_spa"}, "web")
            counts(runs["base-stubs"], 17)
            for key, extra in [("245", a), ("246", b), ("pair", a | b)]:
                expect = client | passed(extra)
                if key == "246":
                    expect["tests/test_windows_portability.py::test_text_files_are_checked_out_with_lf_on_every_platform"] = "passed"
                check(runs[key + "-client"] == expect and runs[key + "-stubs"] == runs["base-stubs"], "client")
        else:
            counts(runs["base-toy"], 7)
            check(runs["245-toy"] == runs["base-toy"] == runs["pair-toy"], "toy file")
            check(len(runs["pair-regression"] | runs["pair-toy"] | pool | policy) == 408, "disjoint tests")
        native, fixed = runs["base-native"], runs["247-native"]
        counts(native, *([107, 3] if win else [110]))
        counts(fixed, 112)
        added = fixed.keys() - native.keys()
        check(len(added) == 2 and all("::test_evaluator_stubs_keep_the_whole_mount_source[" in n for n in added)
              and fixed == runs["trio-native"], "two mount examples")
        check({n.split("::")[1] for n in failures(native)} == ({
            "test_multipl_e_a_completion_without_an_evaluator_result_is_a_harness_error",
            "test_multipl_e_every_completion_with_a_result_is_scored",
            "test_omnidocbench_shards_merge_by_rescoring_their_union",
        } if win else set()), "native failures")
        wide, trio = runs["base-extended"], runs["trio-extended"]
        counts(wide, *([442, 25] if win else [454, 13]))
        check(subset(wide, native) == native and wide == runs["pair-extended"]
              and trio == wide | fixed, "all 17 files including native overlap")
        counts(trio, *([447, 22] if win else [456, 13]))
    windows, linux = all_runs["Windows"], all_runs["Linux"]
    for name in SHARED:
        check(windows[name].keys() == linux[name].keys(), name + " host identities")
    shared = failures(linux["trio-extended"])
    check(shared <= failures(windows["trio-extended"]), "shared failures")
    check([sum("::test_" + f in n for n in shared) for f in ("cruxeval", "scicode", "skillsbench")]
          == [8, 2, 3], "remaining Linux cases")
    check(set(doc["nodes"]) == set().union(*(j.keys() for group in all_runs.values() for j in group.values())),
          "unused test identity")
    return all_runs


def read():
    raw = DATA.read_bytes()
    check(sha(raw) == PIN, "regression evidence digest")
    return json.loads(raw)


def main():
    runs = verify(read())
    if sys.argv[1:] == ["--failures"]:
        for host, jobs in runs.items():
            for key in ("base-extended", "trio-extended", "pair-pool", "base-client", "245-toy"):
                if key in jobs:
                    for node in sorted(failures(jobs[key])):
                        print(host, key, node)
    elif sys.argv[1:]:
        raise SystemExit("regressions.py [--failures]")
    print("Verified 1135 test IDs across overlapping selections. Native stubs passed 112/112 per host.")
    print("Three changes, 17 files | Windows 447 passed, 22 failed. Linux 456 passed, 13 failed.")


if __name__ == "__main__":
    main()
