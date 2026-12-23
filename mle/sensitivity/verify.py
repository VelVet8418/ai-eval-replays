"""Check all aggregate rows offline using parent histograms and exact integer counts."""
from collections import Counter
import csv
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
HASHES = {
    "marginals.csv": "fa1ab428631612486d5a2c6f668fb0cedfcbab9ca272c825c662154bfb845830",
    "paired.csv": "9e90b114d90633078669ef3902eb93c76e76c2341f048008242a75d259d469f5",
    "groups.csv": "f07561bb55983acfe0677aabae911534af44fa311c541875f8f05dd9cee130c7",
    "gaps.csv": "0b89243bb23c04a42845bf30e766cd000271d9484d8d4d3b93c4dbff6da44198",
}


def require(ok, what):
    if not ok:
        raise ValueError(what)


def rows(folder, name):
    data = (folder / name).read_bytes().replace(b"\r\n", b"\n")
    require(sha256(data).hexdigest() == HASHES[name], "Unrecognized data or row order in " + name)
    return list(csv.DictReader(data.decode().splitlines()))


def bins(row, start):
    values = [i for i, n in enumerate(map(int, row["bins"].split()), start) for _ in range(n)]
    require(len(values) == int(row.get("n", 75)), "Bad histogram size")
    return values


def rate(num, den):
    return f"{100*num/den:.8f}"


names = [f"E{i:02}" for i in range(1, 8)]
margins = [r for r in rows(ROOT, "marginals.csv") if r["metric"] == "any_medal"]
pairs = iter(rows(ROOT, "paired.csv"))
stats = {}
for name, m, g in zip(names, margins, rows(HERE, "groups.csv"), strict=True):
    t, k = sum(bins(m, 0)), int(m["missing"])
    require(name == m["group"] == g["group"], "Group order")
    require((str(t), str(k)) == (g["successes"], g["missing"]), name)
    require(g["padded_min_pct"] == m["rate_pct"] == rate(t, 225)
            and g["max_pct"] == rate(t+k, 225), name)
    # The two deletion endpoints fix the smallest and largest run totals.
    # Their sum with the middle total must reproduce the aggregate.
    a, b = [next(x for x in range(76) if rate(t-x, 150) == g[f"drop_run_{side}_pct"])
            for side in ("max", "min")]
    require(a <= t-a-b <= b, name + " inconsistent run totals")
    stats[name] = t, k, (a, t-a-b, b)

counts = Counter()
for (a, b), r in zip(combinations(names, 2), rows(HERE, "gaps.csv"), strict=True):
    pad, complete = next(pairs), next(pairs)
    for obj, mode in ((pad, "padded"), (complete, "complete"), (r, None)):
        require((obj["left"], obj["right"], obj.get("mode")) == (a, b, mode), "Pair order")
    u, m, left = stats[a]
    v, n, right = stats[b]
    d = u-v
    tasks, subset = bins(pad, -3), bins(complete, -3)
    require(len(tasks) == 75 and sum(tasks) == d and r["padded_pp"] == pad["gap_pp"] == rate(d, 225), a+b)
    require(r["complete_n"] == complete["n"]
            and r["complete_pp"] == complete["gap_pp"] == rate(sum(subset), 3*len(subset)), a+b)
    options = [(d+i-j, i+j) for i, j in product(range(m+1), range(n+1))]
    lo, hi = min(options)[0], max(options)[0]
    signs = {(x > 0)-(x < 0) for x, _ in options}
    label = "both" if {-1, 1} <= signs else "touch" if 0 in signs else "fixed"
    require(r["zero"] == label and (r["min_pp"], r["max_pp"]) == (rate(lo,225), rate(hi,225)), a+b)
    for side, sign in (("positive", 1), ("negative", -1)):
        cost = min((cost for x, cost in options if x*sign > 0), default="NA")
        require(r["need_"+side] == str(cost), a+b)
    runs = [3*(u-x)-2*v for x in left] + [2*u-3*(v-x) for x in right]
    for key, vals, den in (("run", runs, 450), ("task", [d-x for x in tasks], 222)):
        require((r[f"drop_{key}_min_pp"], r[f"drop_{key}_max_pp"]) ==
                (rate(min(vals), den), rate(max(vals), den)), a+b)
        counts["both signs after dropping one "+key] += int(min(vals) < 0 < max(vals))
    counts[label] += 1
    counts["complete outside"] += int(not lo*len(subset) <= 75*sum(subset) <= hi*len(subset))
require(next(pairs, None) is None, "Unexpected pairs")
require(sum(x[1] for x in stats.values()) == 80, "Missing total")
print("Verified 7 groups and 21 pairs.", dict(counts))
