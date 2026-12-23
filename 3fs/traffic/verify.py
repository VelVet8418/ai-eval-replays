"""Recount layouts and audit every timed pair. Standard library only, no solver."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import combinations
import io
import json
from pathlib import Path
import runpy
from statistics import median
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
SMALL = ((5, 3), (8, 4), (15, 5), (22, 8), (32, 2), (32, 10), (32, 31))
LARGE = (127, 5)
FIELDS = "batch host phase v k r b pair first base_wall_ns fixed_wall_ns base_cpu_ns fixed_cpu_ns"
VERSIONS = ("3.12.4", "6.8.0")
BASE = "721c286b1c0ae99b7d2540bf40e2f954514ea707"


def raw(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def digest(data):
    return sha256(data).hexdigest()


def first_batch():
    # The first batch printed an obsolete way of running the *test*.
    # Reverse the comment-only correction and update its Git object ID.
    patch = raw(HERE / "traffic.patch")
    lines = patch.split(b"\ndiff --git ")[1].splitlines()
    test = b"".join(line[1:]+b"\n" for line in lines
                    if line.startswith(b"+") and not line.startswith(b"+++"))

    def oid(data):
        return sha1(f"blob {len(data)}\0".encode()+data).hexdigest().encode()

    line = b"From deploy/data_placement, run python -m pytest tests/test_peer_traffic.py."
    old = b"Run beside src/ from deploy/data_placement with python test_peer_traffic.py."
    assert patch.count(line) == test.count(line) == 1 and oid(test) in patch
    prev = patch.replace(line, old).replace(oid(test), oid(test.replace(line, old)))
    assert prev.split(b"\ndiff --git ")[0] == patch.split(b"\ndiff --git ")[0]
    driver = raw(HERE / "replay.py")
    assert driver.count(digest(patch).encode()) == 1
    return {"traffic/traffic.patch": digest(prev),
            "traffic/replay.py": digest(driver.replace(digest(patch).encode(), digest(prev).encode()))}


def describe(d):
    v, k, groups = d["v"], d["k"], d["groups"]
    assert all(len(g) == len(set(g)) == k and min(g) >= 0 and max(g) < v for g in groups)
    entries = Counter(n for g in groups for n in g)
    r = next(n for n in range(1, 100) if v*n % k == 0 and n*(k-1) >= v-1)
    assert entries == {i: r for i in range(v)}
    counts = Counter(p for g in groups for p in combinations(sorted(g), 2))
    hist = Counter(counts[p] for p in combinations(range(v), 2))
    assert sum(t*n for t, n in hist.items())*2 == v*r*(k-1)
    return dict(v=v, k=k, r=r, b=len(groups), ordered_counts={str(i): 2*n for i, n in hist.items()})


def catalog():
    grid = runpy.run_path(str(LAB / "bounds/replay.py"))["catalog"]()
    scale = runpy.run_path(str(LAB / "scale/catalog.py"))["generate"](127, 35)
    assert len(grid) == len({(d["v"], d["k"]) for d in grid}) == 465
    facts = {(d["v"], d["k"]): describe(d) for d in grid + [scale]}
    sizes = Counter(typed=4**6)
    for v in range(3, 33):
        for k in range(2, v):
            cells = v*facts[v, k]["b"]
            sizes.update(layouts=1, cells=cells, entries=v*(v-1))
            if (v, k) in ((3, 2), (8, 4), (15, 5), (32, 31)):
                sizes.update(base_reads=2*cells*(v-1), fixed_reads=cells)
    assert sizes == dict(layouts=465, cells=393343, entries=245520, typed=4096,
                         base_reads=69236, fixed_reads=1261)
    return facts, dict(sizes)


def recorded(facts, grid):
    report = json.loads((HERE / "checks.json").read_bytes())
    assert set(report["sha256"]) == {"traffic.patch", "replay.py", "outputs.py", "timings.csv"}
    for name, h in report["sha256"].items():
        assert digest(raw(HERE / name)) == h
    trial = runpy.run_path(str(HERE / "replay.py"))
    assert report["model_before"] == trial["BASE"] and report["model_after"] == trial["FIXED"]
    assert report["base"] == BASE and report["warmups"] == 1
    inputs = ("traffic/replay.py traffic/traffic.patch bounds/replay.py intersections/layouts.jsonl "
              "intersections/retries/later.jsonl scale/catalog.py scale/basis.json precheck/source.json")
    common = {name: digest(raw(LAB / name)) for name in inputs.split()}
    old = first_batch()
    seen, expected = set(), {}
    for block in report["batches"]:
        batch, host, kind = (block[k] for k in ("batch", "host", "kind"))
        assert batch in (1, 2) and kind in ("large", "core")
        large = kind == "large"
        assert host == "linux" or (host == "windows" and not large)
        assert (batch, host, kind) not in seen
        seen.add((batch, host, kind))
        assert (block["python"], block["pyomo"]) == VERSIONS
        assert block["parallel_limit"] == (1 if host == "windows" or (large and batch == 2) else 2)
        hashes = dict(common)
        if batch == 1:
            hashes.update(old)
        elif not large:
            hashes["traffic/outputs.py"] = report["sha256"]["outputs.py"]
            exact = dict(base=200, fixed=25)
            assert block["outputs"] == dict(matched_files=72, matched_placements=36,
                validation_calls=144, binary=exact, float=exact, near_first=dict(base=200, fixed=201),
                near_last=dict(base=200, fixed=225))
        assert block["inputs"] == hashes
        if not large:
            assert block["grid"] == grid
            assert block["suite"] == dict(red=[2, 1], green=[0, 3], fixed=[0, 94 if host == "linux" else 93])
        cases = []
        for phase in ("method", "validation"):
            for v, k in ([LARGE] if large else SMALL):
                cases.append(dict(phase=phase, **facts[v, k]))
                expected[batch, host, phase, v, k] = 4 if phase == "validation" else 6 if large else 8
        assert cases == block["cases"]
    assert len(seen) == 6 and len(expected) == 60
    return expected


def timings(facts, expected):
    groups = defaultdict(list)
    with (HERE / "timings.csv").open(encoding="ascii", newline="") as f:
        stream = csv.DictReader(f)
        assert stream.fieldnames == FIELDS.split()
        for d in stream:
            assert None not in d
            batch, v, k, r, b, i = (int(d[n]) for n in ("batch", "v", "k", "r", "b", "pair"))
            key = batch, d["host"], d["phase"], v, k
            assert key in expected and (r, b) == (facts[v, k]["r"], facts[v, k]["b"])
            assert i == len(groups[key])+1 and d["first"] == ("base" if i % 2 else "fixed")
            wall, other, cpu, fixed_cpu = [int(d[s]) for s in stream.fieldnames[-4:]]
            assert min(wall, other) > 0 and min(cpu, fixed_cpu) >= 0
            if d["host"] == "linux":
                assert min(cpu, fixed_cpu) > 0
            groups[key].append((wall, other, cpu, fixed_cpu))
    assert {key: len(v) for key, v in groups.items()} == expected
    return groups


def summary(groups):
    data = io.StringIO(newline="")
    out = csv.writer(data, lineterminator="\n")
    out.writerow("batch host phase v k pairs base_ms fixed_ms median_ratio min_ratio max_ratio "
                 "faster cpu_median_ratio".split())
    for key, rows in groups.items():
        a, b, c, d = zip(*rows, strict=True)
        ratios = [Fraction(i, j) for i, j in zip(a, b)]
        cpu = [Fraction(i, j) for i, j in zip(c, d) if i and j]
        out.writerow([*key, len(a), f"{median(a)/1e6:.6f}", f"{median(b)/1e6:.6f}",
                      *(f"{float(v):.6f}" for v in (median(ratios), min(ratios), max(ratios))),
                      sum(r > 1 for r in ratios),
                      f"{float(median(cpu)):.6f}" if len(cpu) == len(a) else ""])
    return data.getvalue().encode("ascii")


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--summary", action="store_true", help="emit a fresh summary CSV without comparing it")
    opts = ap.parse_args()
    facts, grid = catalog()
    groups = timings(facts, recorded(facts, grid))
    result = summary(groups)
    if opts.summary:
        sys.stdout.buffer.write(result)
        return
    assert raw(HERE / "summary.csv") == result
    subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "build.py", "--check"],
                   cwd=HERE, check=True, timeout=90, stdout=subprocess.PIPE)
    rows = [row for obs in groups.values() for row in obs]
    assert len(rows) == 356
    print(json.dumps(dict(groups=len(groups), pairs=len(rows), grid=grid,
                          faster=sum(x > y for x, y, _, _ in rows)), sort_keys=True))


if __name__ == "__main__":
    main()
