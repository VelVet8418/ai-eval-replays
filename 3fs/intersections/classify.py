"""Recombine independently verified evidence for the 465 initial EC windows."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
import csv
from hashlib import sha256
import io
from itertools import combinations, permutations, product
import json
from math import comb, isqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cycles
import gram
import layouts
import rectangles


def load(name):
    return json.loads((HERE / name).read_bytes())


def sha(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def mod_three(grid):
    for k, c in [(8, 2), (21, 15)]:
        d = grid[29, k]
        assert (d["b"], d["r"], d["L"], d["U"]) == (29, k, c-1, c)
        assert k*(k-1) == 28*c
    assert 29-2*21+15 == 2
    det = (8-2+29*2) * (8-2)**28
    assert isqrt(det)**2 == det
    unit = isqrt(det)
    exponent = 0
    while unit % 3 == 0:
        unit //= 3
        exponent += 1
    # MOD3.md: the row differences span at least half the zero-sum space.
    lower = 29-exponent-1
    assert lower == 14 and (28+1) % 3 not in {(-1)**lower * t*t % 3 for t in range(3)}
    return {(29, 8), (29, 21)}


def matching(grid):
    d = grid[30, 6]
    assert (d["b"], d["r"], d["L"], d["U"]) == (30, 6, 1, 2)
    assert 6*5-29 == 1
    # THIRTY.md: enumerate the local options left after contracting the matching.
    four = set(range(4))
    S = [set(p) for p in combinations(four, 2)]
    possible = [(i, j) for i, j in combinations(range(6), 2) if S[i].isdisjoint(S[j])]
    assert len(possible) == 3
    allowed = []
    for signs in product([-1, 0, 1], repeat=3):
        edges = {(i, j) if s > 0 else (j, i) for (i, j), s in zip(possible, signs) if s}
        for x in range(6):
            incoming = [u for u, v in edges if v == x]
            choices = four - S[x] - set().union(*(S[u] for u in incoming))
            if len(choices) < 2-len(incoming):
                break
        else:
            allowed.append(edges)
    assert allowed == [set()]
    for T in permutations(S):
        out = [four-t for t in T]
        assert any(len(S[i] & S[j]) + len(out[i] & out[j]) != 2
                   for i, j in combinations(range(6), 2))
    return {(30, 6)}


def cycle_check(grid, results, witnesses):
    # Cross-check the archived independent single-cycle sweep against the
    # necessary-condition test. The compiler is only needed for a fresh run.
    archive = load("single.json")
    assert sha(HERE / "single.cpp") == archive["sha256"]
    assert len(archive["rows"]) == len(results) == 12
    excluded = set()
    tested = 0
    for record, (v, k, n, hits) in zip(results, archive["rows"], strict=True):
        assert (v, k) == (record["v"], record["k"]) and n == comb(v-1, k-1)
        assert 0 <= hits <= n and (hits > 0) == record["single"]
        if hits or record["survivors"]:
            assert (v, k) in witnesses
            continue
        tested += n
        for width in [k, v-k]:
            d = grid[v, width]
            assert d["b"] == v and d["r"] == width
            excluded.add((v, width))
    assert len(excluded) == 12 and tested == 133557641
    assert sum(r[2] for r in archive["rows"]) == 143590040
    assert cycles.row_possible((4, 4, 4), 4, 5, 2, -1)
    assert isqrt(25*45**3)**2 != 25*45**3
    return excluded


def native(grid, keys):
    archive = load("native.json")
    for filename, digest in archive["sha256"].items():
        path = HERE.parent / "precheck" / filename if filename == "source.json" else HERE / filename
        assert sha(path) == digest
    assert set(archive["sha256"]) == {"native.py", "layouts.py", "layouts.jsonl", "initial.csv", "source.json"}
    for host, parts in [("linux", 6), ("windows", 3)]:
        batch = archive[host]
        assert batch["versions"] == "3.12.4 6.8.0"
        assert [z["part"] for z in batch["runs"]] == list(range(parts))
        assert all(z["parts"] == parts and z["constructors"] == len(range(z["part"], 465, parts))
                   for z in batch["runs"])
        for form in ["products", "linearized"]:
            total = Counter()
            for shard in batch["runs"]:
                stats = Counter()
                for v, k in keys[shard["part"]::parts]:
                    b = grid[v, k]["b"]
                    aux = comb(v, 2)*b if form == "linearized" else 0
                    stats.update(layouts=1, variables=v*b+aux, pins=v+b-1,
                                 constraints=v+b+v*(v-1)+3*aux)
                assert stats == shard[form]
                total.update(stats)
            assert total == batch[form]
        assert batch["products"]["constraints"] + batch["linearized"]["constraints"] == 14127796


def construction(groups):
    seeds = [[0, 15, 16, 18, 22], [0, 1, 4, 24, 29], [0, 2, 7, 28, 19]]
    blocks = [sorted(x//15*15 + (x+i) % 15 for x in seed) for seed in seeds for i in range(15)]
    blocks += [list(range(i, 15, 3)) for i in range(3)]
    assert sorted(blocks) == groups
    counts = Counter(pair for block in blocks for pair in combinations(block, 2))
    assert Counter(counts.values()) == {1: 390, 2: 45}


def classify():
    rows = [rectangles.window(v, k, rectangles.automatic(v, k))
            for v in range(3, 33) for k in range(2, v)]
    assert rectangles.csv_text(rows) == (HERE / "initial.csv").read_text(encoding="utf8")
    grid = {(d["v"], d["k"]): d for d in rows}
    stats = layouts.check()
    archive = [json.loads(line) for line in (HERE / "layouts.jsonl").read_bytes().splitlines()]
    groups = {(d["v"], d["k"]): d["groups"] for d in archive}
    construction(groups[30, 5])
    native(grid, list(groups))
    with redirect_stdout(io.StringIO()):
        determinants = gram.main()
        cycle_results = cycles.main()
    evidence = {
        "layout": set(groups),
        "rectangle": {key for key, d in grid.items() if d["result"] == "rectangle"},
        "gram": set(determinants),
        "mod3": mod_three(grid),
        "matching": matching(grid),
        "cycles": cycle_check(grid, cycle_results, groups),
    }
    counts = {method: len(keys) for method, keys in evidence.items()}
    assert counts == dict(layout=374, rectangle=72, gram=4, mod3=2, matching=1, cycles=12)
    assert set.union(*evidence.values()) == set(grid) and sum(counts.values()) == len(grid) == 465
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["v", "k", "status", "evidence"])
    for key in grid:
        proof, = (kind for kind, keys in evidence.items() if key in keys)
        status = {"layout": "witness", "rectangle": "rectangle"}.get(proof, "impossible")
        writer.writerow([*key, status, proof])
    return out.getvalue(), dict(evidence=counts, checked=stats, windows=len(grid))


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="verify the existing CSV (default)")
    mode.add_argument("--write", action="store_true", help="regenerate classifications.csv")
    args = parser.parse_args()
    out, report = classify()
    target = HERE / "classifications.csv"
    if args.write:
        target.write_bytes(out.encode("utf8"))
    else:
        assert target.read_text(encoding="utf8") == out
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
