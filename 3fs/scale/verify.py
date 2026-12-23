"""Offline audit of the 3FS scale archive. Python 3.10+ with assertions."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import comb, gcd
from pathlib import Path
import runpy
from statistics import median
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FILES = """basis.json seeds.json native.py sizes.py linear.py receipt.json readback.py
readback.json catalog.py catalog.csv bench.py bench-windows.json bench-linux.json""".split()
HOSTS = {"linux": (68401328, 4528094), "windows": (187722100, 13743900)}
VERSIONS = "3.12.4 6.8.0"


def unique(pairs):
    obj = dict(pairs)
    assert len(obj) == len(pairs), "duplicate JSON key"
    return obj


def read(name):
    return json.loads((HERE / name).read_bytes(), object_pairs_hook=unique)


def digest(name):
    return sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def command(*args):
    return subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", *args],
                                   cwd=HERE, timeout=90).decode("utf8").replace("\r\n", "\n")


def degree(v, k):
    step = k // gcd(v, k)
    return step * (1 + (v-2) // (step*(k-1)))


def catalog():
    tool = runpy.run_path(str(HERE / "catalog.py"))
    default = {(v, degree(v, 5)) for v in range(123, 132)}
    cases = sorted(default | {(127, 25), (127, 30), (127, 40)})
    assert tool["CASES"] == cases and len(default) == 9
    rows = ["v,k,r,mode,b,lo,hi,pairs,zero,once,twice,matrix_sha256"]
    parsed, totals = [], Counter()
    for v, r in cases:
        b = v*r//5
        obj = tool["generate"](v, r)
        row, matrix = tool["validate"](obj)
        # Rebuild by node instead of accumulating pairs group by group.
        groups = obj["groups"]
        assert len(groups) == len(set(map(frozenset, groups))) == b
        masks = [sum(1 << j for j, group in enumerate(groups) if disk in group)
                 for disk in range(v)]
        assert {x.bit_count() for x in masks} == {r}
        data = "".join(format(x, f"0{b}b")[::-1] + "\n" for x in masks).encode("ascii")
        assert data == matrix
        h = sha256(data).hexdigest()
        hist = Counter((x & y).bit_count() for x, y in combinations(masks, 2))
        low, high = 4*r//(v-1), -(-4*r//(v-1))
        assert min(hist) == low and max(hist) == high
        assert hist.total() == comb(v, 2) and hist[1]+2*hist[2] == 10*b
        mode = "auto" if (v, r) in default else "manual"
        fields = (v, 5, r, mode, b, low, high, comb(v, 2), hist[0], hist[1], hist[2], h)
        assert row == ",".join(map(str, fields))
        rows.append(row)
        parsed.append(dict(v=v, r=r, b=b, entries=5*b, ordered_pairs=v*(v-1), matrix_sha256=h))
        totals.update(groups=b, memberships=5*b, unordered_pairs=comb(v, 2), ordered_pairs=v*(v-1))
    assert totals == dict(groups=10262, memberships=51310, unordered_pairs=96042, ordered_pairs=192084)
    assert "\n".join(rows)+"\n" == (HERE / "catalog.csv").read_text("ascii") == command("catalog.py")
    native = runpy.run_path(str(HERE / "native.py"))
    assert read("readback.json") == dict(python="3.12.4", pyomo="6.8.0", cases=parsed,
                                         model_sha256=native["NEXT"])
    assert native["MANIFEST"] == digest("../precheck/source.json")
    assert native["BASIS"] == digest("basis.json")
    return cases, totals


def small(version):
    # Both EC and CR receive the same explicit degree in each small control.
    product, linear = Counter(), Counter()
    for v in range(3, 13):
        for k in range(2, v):
            b = v*degree(v, k)//k
            n, p = v*b, comb(v, 2)
            a = p*b
            for _ in ("EC", "CR"):
                product.update(models=1, binary=n, constraints=v+b+2*p, linear=2*n, quadratic=2*a)
                linear.update(models=1, binary=n, constraints=v+b+2*p+3*a, linear=2*n+9*a, quadratic=0)
                linear["binary" if version == "legacy" else "unit"] += a
    assert product["models"] == linear["models"] == 110
    return dict(version=version, products=dict(product), linearized=dict(linear))


def fixed():
    receipt = read("receipt.json")
    assert receipt["versions"] == VERSIONS
    assert receipt["sha256"] == {"native.py": digest("native.py"), "basis.json": digest("basis.json"),
                                  "source.json": digest("../precheck/source.json")}
    result = json.loads(command("linear.py", "--native", "receipt.json"))
    assert result["pair_histogram"] == {"1": 7112, "2": 889}
    assert result["product"] == dict(variables=112903, constraints=17018, linear_terms=225806,
                                     quadratic_terms=14225778)
    assert result["linear"] == dict(variables=7225792, constraints=21355685, nonzeros=64241807,
                                    auxiliary_cells=7112889, auxiliary_ones=8890)
    runs = receipt["runs"]
    keys = [(r["version"], r["kind"], r["ub"]) for r in runs]
    assert len(keys) == 5 and set(keys) == {("legacy", "CR", 0), ("legacy", "CR", 1),
                                          ("legacy", "EC", 0), ("vnext", "EC", 0), ("vnext", "CR", 0)}
    for key, row in zip(keys, runs, strict=True):
        assert row["explicit"] is (key[:2] == ("vnext", "CR"))
        assert row["raw_upper_violations"] == (889 if key == ("legacy", "CR", 0) else 0)
    return result["linear"]


def timing(host, cases):
    bench = read(f"bench-{host}.json")
    assert bench["system"] == host.capitalize() and bench["python"] == "3.12.4"
    assert bench["rounds"] == 15 and len(bench["rows"]) == 180
    assert bench["columns"] == "round v r generate_ns validate_ns process_ns".split()
    totals, sample = [], []
    for i in range(15):
        batch = bench["rows"][12*i:12*i+12]
        assert sorted((r[1], r[2]) for r in batch) == cases
        elapsed = 0
        for row in batch:
            assert all(type(x) is int for x in row)
            step, v, r, generate, validate, cpu = row
            # The coarser process clock can report zero on Windows.
            assert step == i+1 and generate > 0 and validate > 0 and cpu >= 0
            elapsed += generate + validate
            if (v, r) == (127, 35):
                sample.append(generate + validate)
        totals.append(elapsed)
    assert (median(totals), median(sample)) == HOSTS[host]
    return dict(rounds=15, rows=180, median_round_ns=median(totals), median_127_35_ns=median(sample))


def audit():
    checks = read("checks.json")
    assert set(checks["sha256"]) == set(FILES)
    for name in FILES:
        assert digest(name) == checks["sha256"][name], name
    native_hosts = ["linux"]
    if "native_hosts" in checks:
        assert checks["native_hosts"] == {host: digest("receipt.json") for host in HOSTS}
        native_hosts = sorted(HOSTS)
    cases, totals = catalog()
    linear = fixed()
    controls = [small(version) for version in ("legacy", "vnext")]
    assert set(checks["hosts"]) == set(HOSTS)
    times = {}
    for host in HOSTS:
        assert checks["hosts"][host] == dict(versions=VERSIONS, small=controls, linear=linear,
                                            readback=digest("readback.json")), host
        times[host] = timing(host, cases)
    command("build.py", "--check")
    return dict(layouts=len(cases), **totals, product_records=5, product_hosts=native_hosts,
                small_models_per_host=440,
                auxiliary_cells=linear["auxiliary_cells"], timings=times)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions. Remove -O or -OO.")
    if len(sys.argv) != 1:
        raise SystemExit("Usage: python -I -B -S -X utf8 verify.py")
    print(json.dumps(audit(), sort_keys=True))
