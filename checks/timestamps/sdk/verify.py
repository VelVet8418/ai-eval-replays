"""Offline audit for the recorded Claude Agent SDK Python #1691 experiment."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
TREES = ("base", "head", "main", "combined")
COLUMNS = ["lite1", "tail1", "fold1", "lite2", "fold2", "incremental2", "tail2"]
YEARS = (1, 2, 1600, 1900, 1969, 1970, 2004, 2026, 2038, 3000, 3001, 3002, 9999)
LOCAL = [f"{year:04d}-01-01T00:00:00" for year in YEARS]
AWARE = [s + "Z" for s in LOCAL] + ["1970-01-01T08:00:00+08:00", "1969-12-31T17:00:00-07:00"]
BAD = ["bad-date", "2025-02-29T12:00:00Z", ""]
SECOND = "2024-01-01T00:00:00Z"
NOW = 123000
NEXT = 1704067200000
FALLBACK = [None, NOW, None, None, NEXT, NEXT, NEXT]
COMMITS = {
    "base": "a1ee24436e8d3e16ef8ae070d48df18142621372",
    "head": "b07a3318573d2cc810dc2851cb4100fc50013eeb",
    "main": "6194733ee06e0a032d1c34afaafe0363d23aeb1e",
}
SOURCES = "71d69214c07161544cf5543427f2705e82c76ec1ae078e18fab05ab358c53845"
RESULTS = "fd9f56d82e3b3bfaf70c6337ff7b418c12ee0eab45d74ce9b7f990d706715917"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read(name):
    def unique(pairs):
        check(len(dict(pairs)) == len(pairs), "Repeated JSON key")
        return dict(pairs)
    return json.loads((HERE / name).read_bytes(), object_pairs_hook=unique)


def inputs():
    src = read("sources.json")
    check(src["commits"] == COMMITS, "Commit pins changed")
    tables = src["files"]
    base = tables["base"]
    check(set(tables) == set(TREES) and len(base) == 32, "Unexpected input count")
    for table in tables.values():
        check(table.keys() == base.keys(), "Input paths differ")
        check(all(re.fullmatch("[0-9a-f]{64}", v) for v in table.values()), "Invalid file digest")
    changes = src["changes"]
    altered = {c["filename"] for c in changes}
    check(len(changes) == len(altered) == 3, "Wrong number of files in the PR")
    check([sum(c[k] for c in changes) for k in ("additions", "deletions")] == [52, 34], "Diff totals")
    check(altered == {n for n in base if base[n] != tables["head"][n]}, "Unexpected head delta")
    check(all(base[n] == tables["main"][n] for n in altered), "Overlap with main")
    combined = dict(tables["main"])
    combined.update({n: tables["head"][n] for n in altered})
    check(combined == tables["combined"], "Incorrect three-file overlay")
    check(digest(src) == SOURCES, "Source manifest changed")
    return src


def validate(records):
    """Check outcome relations without assuming the reader's local time zone."""
    check(set(records) == set(TREES), "Missing source variant")
    failing_test = ("head/tests/test_session_summary.py::TestFoldSessionSummary::"
                    "test_timestamp_outside_platform_range")
    for name, record in records.items():
        patched = name in ("head", "combined")
        full = 188 if patched else 185
        check(record["suite"] == {"counts": {"passed": full}, "code": 0, "failures": []},
              f"{name} two-file suite")
        expected = [] if patched else [f"{failing_test}[{s}]" for s in ("OSError", "OverflowError")]
        new = record["new"]
        check(sorted(new["failures"]) == sorted(expected), f"{name} new failure IDs")
        check(new["code"] == int(not patched), f"{name} targeted exit")
        counts = {"passed": 3} if patched else {"passed": 1, "failed": 2}
        check(new["counts"] == counts, f"{name} new test counts")
        check(set(record["rows"]) == set(LOCAL + AWARE + BAD), f"{name} fixture set")
    base = records["base"]["rows"]
    head = records["head"]["rows"]
    check(base == records["main"]["rows"], "Main changed the native observations")
    check(head == records["combined"]["rows"], "Overlay changed the native observations")
    for value in BAD:
        check(base[value] == head[value] == FALLBACK, "Invalid date fallback")
    for value in AWARE:
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
        delta = instant - datetime(1970, 1, 1, tzinfo=timezone.utc)
        ms = (delta.days * 86400 + delta.seconds) * 1000
        check(base[value] == head[value] == [ms] * 6 + [NEXT], "Explicit offset or epoch mismatch")
    native, prior = {}, []
    for value in LOCAL:
        first = base[value][0]
        if first in ("OSError", "OverflowError"):
            check(base[value] == [first] * 6 + [NEXT], "Uncaught exception pattern")
            check(head[value] == FALLBACK, "Platform fallback failed")
            native[value] = first
        elif first is None:
            check(base[value] == head[value] == FALLBACK, "Prior fallback changed")
            prior.append(value)
        else:
            check(type(first) is int and base[value] == head[value] == [first] * 6 + [NEXT],
                  "A successful local conversion changed")
    return native, prior


def verify():
    inputs()
    data = read("results.json")
    check(data["columns"] == COLUMNS and data["clock_ms"] == NOW and data["second"] == SECOND,
          "Fixture header")
    check(set(data["hosts"]) == {"Windows", "Linux"}, "Expected both hosts")
    for system, host in data["hosts"].items():
        check(host["python"] == "3.12.4", "Recorded interpreter")
        native, prior = validate(host["records"])
        if system == "Windows":
            expected = {s: "OSError" for s in LOCAL if int(s[:4]) in (1, 2, 1600, 1900, 1969, 1970, 3002, 9999)}
            check(native == expected and not prior, "Windows native outcomes")
        else:
            check(not native and prior == [LOCAL[0]], "Linux native outcomes")
            check(host["records"]["base"]["rows"][LOCAL[5]][0] == -28800000, "Linux epoch control")
    check(digest(data) == RESULTS, "Recorded observations changed")
    print("SDK #1691: 2 hosts, 4 trees, 31 inputs x 7 observations, 8 Windows fallbacks, "
          "185/185 and 188/188 suite passes, targeted 1/3 -> 3/3.")


if __name__ == "__main__":
    verify()
