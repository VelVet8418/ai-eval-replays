"""Check positive incidence certificates, independently of the construction algorithms."""
import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(ok, context):
    if not ok:
        raise ValueError(context)


def check_one(v, k, groups, r, b, lo, hi):
    key = (v, k)
    require(type(groups) is list and len(groups) == b, (key, "group count"))
    # A bit per group slot. Duplicate groups still have distinct slots.
    masks = [0] * v
    for slot, group in enumerate(groups):
        require(type(group) is list and len(group) == k, (key, slot, "width"))
        require(all(type(x) is int and 0 <= x < v for x in group), (key, slot, "labels"))
        require(group == sorted(set(group)), (key, slot, "order or duplicate disk"))
        for x in group:
            masks[x] |= 1 << slot
    require(groups == sorted(groups), (key, "canonical order"))
    require(all(m.bit_count() == r for m in masks), (key, "degree"))
    for i, j in combinations(range(v), 2):
        n = (masks[i] & masks[j]).bit_count()
        require(lo <= n <= hi, (key, i, j, n, "peer bounds"))
    return v * (v - 1) // 2


def check():
    with (HERE / "initial.csv").open(encoding="utf-8-sig", newline="") as f:
        catalog = list(csv.DictReader(f, strict=True))
    universe = [(v, k) for v in range(3, 33) for k in range(2, v)]
    require([(int(row["v"]), int(row["k"])) for row in catalog] == universe, "grid")
    allowed = {}
    for (v, k), row in zip(universe, catalog, strict=True):
        r = next(d for d in range(1, 100) if v*d % k == 0 and d*(k-1) >= v-1)
        b, hi = v*r // k, -(-(r * (k-1)) // (v-1))
        expect = (r, b, hi - 1, hi)
        require(tuple(int(row[c]) for c in ("r", "b", "L", "U")) == expect, (v, k, "shape"))
        require((row["lb"], row["ub"]) == ("1", "0"), (v, k, "window"))
        if row["result"] == "open":
            allowed[v, k] = expect
        else:
            require(row["result"] == "rectangle", (v, k, "unexpected label"))
    require(len(allowed) == 393, "precheck coverage")
    path = HERE / "layouts.jsonl"
    pairs = slots = disks = 0
    keys = []
    for line in path.read_bytes().splitlines():
        row = json.loads(line)
        require(set(row) == {"v", "k", "groups"}, "layout fields")
        v, k = row["v"], row["k"]
        require(type(v) is int and type(k) is int and (v, k) in allowed, (v, k, "window"))
        keys.append((v, k))
        pairs += check_one(v, k, row["groups"], *allowed[v, k])
        slots += len(row["groups"])
        disks += v
    require(keys == sorted(set(keys)), "order or duplicate shape")
    require(len(keys) == COUNT, "missing or additional shapes")
    require(sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == DIGEST, "archive")
    return dict(layouts=len(keys), group_slots=slots, disk_degrees=disks,
                peer_pairs=pairs, open_without_layout=len(allowed)-len(keys))


COUNT = 374
DIGEST = "331440e2bf0fc362d66616ae8e6c8359ec11697448589a3202cb07b5ed551c81"


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True))
