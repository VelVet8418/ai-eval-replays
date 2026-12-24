"""Recount the shared decision archive and check the recorded HTTP controls."""
from collections import Counter, defaultdict
import gzip
import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REV = "40cbfde81db9009ffd22c18804799c86faefae25"
ROWS = "d2b3ed3ceed57bd00ad1eb191d5d04ea1c4c31f434be0b703e5bd57186f658fd"
FILES = {
    "gbench-itl.patch": "ec968ddc0550ae66faed05a83e33281d886a5682ce328109cb05ca141ec7f120",
    "replay.py": "74b46ce4ac24d20d6430d8e51b776b63b74617944b83c6d5f176948bad702058",
    "probe_loopback.py": "1fb7dcb79887e9fbe4956668783e7e8b50baf029636c5df14bb102dbe88c7715",
}
GRID = set(itertools.product(("client_per_token", "client_inter_chunk", "tpot"),
                             (9.999, 10.0, 10.001), (False, True)))


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    return json.loads((ROOT / name).read_bytes())


def decision(gate, channel, gap, bound):
    if gate in ("PASS", "FAIL"):
        source, passed = "server", gate == "PASS"
    else:
        check(gate in (None, "INDETERMINATE"), "unknown gate")
        source = channel if gate is None else channel + " (server indeterminate)"
        passed = gap <= 10
    return [source, "inconclusive" if bound else "pass" if passed else "fail"]


def recount():
    digest = hashlib.sha256()
    groups = defaultdict(Counter)
    keys, variants = {}, defaultdict(set)
    with gzip.open(ROOT.parent / "decisions.jsonl.gz", "rb") as stream:
        for raw in stream:
            digest.update(raw)
            i, mode, family, mutation, pair, old, new, channel, gap, bound, a, b = json.loads(raw)
            key = tuple(pair)
            stats = groups[family]
            if key not in keys:
                keys[key] = (i, mode, family, mutation, old, new)
                stats["pairs"] += 1
                stats["before_rejected"] += int(old is None)
                stats["after_rejected"] += int(new is None)
            check(keys[key] == (i, mode, family, mutation, old, new), "scrape changed")
            variants[key].add((channel, gap, bound))
            check(a == decision(old, channel, gap, bound), "baseline decision")
            check(b == decision(new, channel, gap, bound), "candidate decision")
            if family in ("healthy", "blind_spot"):
                check(old == new == mode, "finite control changed")
            elif family == "integrity":
                check(old is None and new is None, "integrity control accepted")
            else:
                check(family == "nonfinite" and new is None, "invalid count accepted")
            stats["decisions"] += 1
            stats["after_" + b[1]] += 1
            stats["source_changed"] += int(a[0] != b[0])
            stats["server_to_client"] += int(a[0] == "server" and b[0] != "server")
            stats["pass_to_fail"] += int((a[1], b[1]) == ("pass", "fail"))
            stats["fail_to_pass"] += int((a[1], b[1]) == ("fail", "pass"))
    check(digest.hexdigest() == ROWS, "decision archive digest")
    check(len(keys) == 1056 and all(v == GRID for v in variants.values()), "decision grid")
    check(sum(c["decisions"] for c in groups.values()) == 19008, "decision count")
    return {family: dict(stats) for family, stats in groups.items()}


def check_http(records):
    expected = {"baseline_passed": 212, "regression_failed": 4, "candidate_passed": 216}
    check(records["tests"] == expected, "targeted test counts")
    for version in ("baseline", "candidate"):
        rows = []
        for fast, gap in ((99, 40), (98, 5)):
            for malformed in (False, True):
                fallback = version == "candidate" and malformed
                passed = gap <= 10 if fallback else fast >= 99
                rows.append(dict(fast=fast, gap_ms=gap, malformed=malformed,
                                 source="client_inter_chunk" if fallback else "server",
                                 server=None if fallback else ("PASS" if fast >= 99 else "FAIL"),
                                 verdict="pass" if passed else "fail"))
        check(records[version] == rows, "HTTP controls for " + version)


def main():
    for name, pin in FILES.items():
        raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        check(hashlib.sha256(raw).hexdigest() == pin, "changed artifact " + name)
    groups = recount()
    for platform in ("Linux", "Windows"):
        report = read(platform.lower() + ".json")
        check(report["os"] == platform and report["revision"] == REV, "platform or revision")
        check(report["python"] == "3.12.4", "recorded interpreter")
        check(report["seed"] == 20261223 and report["repeats"] == 2, "replay settings")
        check(report["rows_sha256"] == ROWS and report["unique_pairs"] == 1056, "replay digest")
        check(report["groups"] == groups, "recount disagrees with " + platform)
    checks = read("checks.json")
    check(set(checks) == {"Windows", "Linux"}, "recorded test platforms")
    for records in checks.values():
        check_http(records)
    bad = groups["nonfinite"]
    print(json.dumps(dict(revision=REV, rows_sha256=ROWS, scrape_pairs=1056,
                          decisions=19008, nonfinite_pairs=bad["pairs"],
                          rejected_before=bad["before_rejected"], rejected_after=bad["after_rejected"],
                          pass_to_fail=bad["pass_to_fail"], fail_to_pass=bad["fail_to_pass"],
                          http_pairs=4, http_platforms=sorted(checks),
                          tests=checks["Windows"]["tests"]), sort_keys=True))


if __name__ == "__main__":
    main()
