"""Verify 3FS retry evidence or one exported binary EC placement. Python 3.10+."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
from itertools import combinations
import json
from math import comb
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FIRST = HERE.parent
WINDOWS = [(1, 0), (1, 1), (2, 1)]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    d = dict(pairs)
    need(len(d) == len(pairs), "Duplicate JSON field")
    return d


def params(v, k):
    r = next(x for x in range(1, 100) if v*x % k == 0 and x*(k-1) >= v-1)
    return r, v*r//k, (r*(k-1)+v-2)//(v-1)


def bounds(r, q, attempt):
    lb, ub = WINDOWS[attempt]
    return max(0, q-lb), min(r, q+ub)


def validate(record):
    need(type(record) is dict and set(record) == {"v", "k", "attempt", "groups"},
         "Expected v, k, attempt and groups")
    v, k, a, groups = (record[key] for key in ("v", "k", "attempt", "groups"))
    need(type(v) is type(k) is type(a) is int and 3 <= v <= 32 and 2 <= k < v,
         "Expected integer dimensions 3 <= v <= 32 and 2 <= k < v")
    r, b, q = params(v, k)
    need(0 <= a <= 2 and a < 2*q, "Attempt outside the first three scheduled windows")
    lo, hi = bounds(r, q, a)
    need(type(groups) is list and len(groups) == b, "Wrong group count")
    counts, degree = Counter(), Counter()
    for i, g in enumerate(groups):
        need(type(g) is list and len(g) == k, f"Group {i} has wrong width")
        need(all(type(d) is int and 0 <= d < v for d in g), f"Invalid disk in group {i}")
        need(len(set(g)) == k, f"Repeated disk in group {i}")
        degree.update(g)
        counts.update(combinations(sorted(g), 2))
    need(degree == {d: r for d in range(v)}, "Wrong disk degree")
    hist = Counter(counts[p] for p in combinations(range(v), 2))
    need(lo <= min(hist) <= max(hist) <= hi, f"Pair count outside [{lo}, {hi}]")
    earlier = [j for j in range(a) if bounds(r, q, j)[0] <= min(hist)
               and max(hist) <= bounds(r, q, j)[1]]
    return dict(scope="single", v=v, k=k, r=r, b=b, q=q, attempt=a, L=lo, U=hi,
                pairs=sum(hist.values()), histogram=dict(hist), also_fits=earlier)


def digest(p):
    return sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def command(path, *args):
    return subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", path, *args],
                                   cwd=HERE, timeout=200).decode("utf8").replace("\r\n", "\n")


def ten_cases():
    # Run graph generation again and verify the archived counts. A fresh
    # enumeration of cover choices also needs a C++17 compiler (see TEN.md).
    meta = json.loads((HERE / "ten.json").read_bytes())
    assert set(meta["sha256"]) == {"ten_search.cpp", "ten_graphs.py", "ten_counts.csv"}
    for name, expected in meta["sha256"].items():
        assert digest(HERE / name) == expected
    generated = command("ten_graphs.py").splitlines()
    with (HERE / "ten_counts.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f, strict=True))
    assert int(generated[0]) == len(rows) == 69
    assert len(set(generated[1:])) == 69
    for i, (line, row) in enumerate(zip(generated[1:], rows, strict=True)):
        assert line == " ".join([row["v"], row["m"], *row["edges"].split("-")])
        assert int(row["found"]) == int(i == 0)
        assert int(row["nodes"]) >= int(row["covers"]) >= int(row["tests"]) >= 0
        assert int(row["visits"]) >= int(row["tests"])
    assert rows[0]["v"] == "20"
    expected = {25: (32, 31889438, 7849099, 130765, 5183345),
                30: (36, 10317084, 1607026, 4220, 142467)}
    for v, totals in expected.items():
        group = [r for r in rows if int(r["v"]) == v]
        assert (len(group), *(sum(int(r[k]) for r in group)
                             for k in ("nodes", "covers", "tests", "visits"))) == totals
    masks = meta["control"]
    assert len(masks) == len(set(masks)) == 20
    assert all(0 < x < 1024 and x.bit_count() == 4 for x in masks)
    assert all(sum(x >> i & 1 for x in masks) == 8 for i in range(10))
    assert Counter((x & y).bit_count() for x, y in combinations(masks, 2)) == {1:117, 2:56, 3:17}
    return {(25, 10), (30, 12)}


def proofs():
    initial = json.loads(command(FIRST / "classify.py", "--check"))
    assert initial["windows"] == 465 and initial["evidence"]["layout"] == 374
    detail = json.loads(command("second.py"))
    assert detail["excluded"] == 24
    command("cross.py")
    command("double.py")
    command("full_lags.py")
    tail = json.loads(command("tail_check.py"))
    assert tail == {"roots": {"2": [5, 64], "3": [8, 120]},
                    "final_shape": {"hits": [0, 2], "untouched": [3], "forced": 12, "permitted": 9}}
    table = {key: set(map(tuple, detail[field])) for key, field in
             [("rectangle", "rectangle"), ("forced", "forced"),
              ("coverage", "local"), ("eleven", "enumeration")]}
    table["double"] = {(29, 6), (29, 23), (31, 14), (31, 17)}
    for v, k in table["double"]:
        r, b, q = params(v, k)
        assert (r, b) == (k, v) and k*(k-1) == (q-1)*(v-1)+2
        assert bounds(r, q, 1) == (q-1, q+1)
    table["ten"] = ten_cases()
    for v, k in table["ten"]:
        assert params(v, k) == (4, 10, 2) and bounds(4, 2, 1) == (1, 3)
    assert sum(map(len, table.values())) == len(set.union(*table.values())) == 30
    return {pair: code for code, pairs in table.items() for pair in pairs}


def native(additional):
    data = json.loads((HERE / "trace.json").read_bytes())
    assert set(data["sha256"]) == {"source.json", "native.py", "trace.py", "later.jsonl"}
    for name, expected in data["sha256"].items():
        base = {"source.json": FIRST.parent / "precheck", "native.py": FIRST}.get(name, HERE)
        assert digest(base / name) == expected
    for platform, parts in [("linux", 6), ("windows", 3)]:
        x = data[platform]
        assert len(x["runs"]) == parts and x["versions"] == "3.12.4 6.8.0"
        for form in ("products", "linearized"):
            total = Counter()
            for i, observed in enumerate(x["runs"]):
                assert observed["part"] == i and observed["parts"] == parts
                expected = Counter()
                for record in additional[i::parts]:
                    v, k, a = (record[key] for key in ("v", "k", "attempt"))
                    b = params(v, k)[1]
                    aux = comb(v, 2)*b if form == "linearized" else 0
                    expected.update(layouts=1, variables=v*b+aux, constraints=v+b+v*(v-1)+3*aux,
                                    windows=a+1, scripted_failures=a, output_files=2, pins=v+b-1)
                assert observed[form] == expected
                total.update(expected)
            assert total == x[form]
        assert x["products"]["constraints"] + x["linearized"]["constraints"] == 1307640


def audit():
    if not __debug__:
        raise ValueError("Enable assertions for the archive audit")
    with (FIRST / "classifications.csv").open(encoding="utf8", newline="") as f:
        first = {(int(row["v"]), int(row["k"])): row["evidence"] for row in csv.DictReader(f)}
    exclusions = proofs()
    later = [json.loads(line, object_pairs_hook=unique)
             for line in (HERE / "later.jsonl").read_bytes().splitlines()]
    assert [(d["v"], d["k"]) for d in later] == sorted(k for k in first if first[k] != "layout")
    native(later)
    all_rows = [dict(json.loads(line, object_pairs_hook=unique), attempt=0)
                for line in (FIRST / "layouts.jsonl").read_bytes().splitlines()] + later
    by_key = {(x["v"], x["k"]): x for x in all_rows}
    assert len(by_key) == len(all_rows) == 465 and len(later) == 91
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow("v,k,r,b,q,attempt,lb,ub,L,U,first,second,third".split(","))
    attempts, totals = Counter(), Counter()
    for v in range(3, 33):
        for k in range(2, v):
            row = by_key[v, k]
            evidence = validate(row)
            a = row["attempt"]
            assert not evidence["also_fits"]
            assert a == (0 if first[v,k] == "layout" else 2 if (v,k) in exclusions else 1)
            attempts[a] += 1
            codes = [first[v, k], "unused", "unused"]
            if a:
                codes[1] = exclusions.pop((v, k), "layout")
                totals.update(groups=evidence["b"], degrees=v, pairs=evidence["pairs"])
            codes[a] = "layout"
            writer.writerow([v, k, *params(v, k), a, *WINDOWS[a], evidence["L"], evidence["U"], *codes])
    assert not exclusions and attempts == {0:374, 1:61, 2:30}
    assert totals == dict(groups=1227, degrees=2217, pairs=27270)
    assert (HERE / "earliest.csv").read_text(encoding="utf8") == out.getvalue()
    command("build.py", "--check")
    return dict(scope="archive", layouts=len(all_rows), attempts=list(map(attempts.get, range(3))),
                additional=dict(totals), earlier_exclusions=sum(a*n for a, n in attempts.items()),
                recorded_cpp_negative_branches=68, recorded_constraints_per_host=1307640)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--layout", action="append", type=Path, metavar="FILE",
                        help="check one JSON layout at its stated attempt without reading the archive")
    opts = parser.parse_args()
    if opts.layout and len(opts.layout) != 1:
        parser.error("specify --layout only once")
    if opts.layout:
        try:
            record = json.loads(opts.layout[0].read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
            result = validate(record)
        except (OSError, ValueError, RecursionError) as exc:
            print(f"Layout check failed: {exc}", file=sys.stderr)
            return 1
    else:
        result = audit()
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
