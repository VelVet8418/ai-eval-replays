"""Replay five multi-seed grading reports using two verified upstream scripts."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import combinations, permutations
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
LIB = runpy.run_path(str(HERE.parent / "native_reports.py"))
FIELDS = list(LIB["FIELDS"])
METRICS = list(LIB["METRICS"])
LABELS = "ABCDE"
PINNED = json.loads((HERE / "inputs.json").read_bytes())


def require(ok, label):
    if not ok:
        raise ValueError(label)


def flags(row):
    values = [getattr(row, k) for k in FIELDS]
    return [int(x) for x in values] + [int(any(values[3:]))]


def summary(matrix):
    return [[sum(col) for col in zip(*(flags(r) for r in seed))] for seed in matrix]


def prepared(paths, split):
    text = Path(split).read_bytes()
    require(sha256(text).hexdigest() == PINNED["split"], "split digest")
    names = text.decode("utf8").splitlines()
    require(len(names) == len(set(names)) == 75, "split size")
    require(len(paths) == len(set(paths)) == 5, "five inputs")
    hist = {}
    sizes = []
    for tag, path, expected in zip(LABELS, paths, PINNED["reports"], strict=True):
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == expected["projection"], "input " + tag)
        rows = json.loads(raw)["competition_reports"]
        require(all(set(r) == set(FIELDS + ["competition_id"]) and all(type(r[k]) is bool for k in FIELDS)
                    for r in rows), "seven fields")
        counts = Counter(r["competition_id"] for r in rows)
        require(set(counts) <= set(names), "out-of-split row")
        require(len(rows) == expected["count"] and len(counts) == expected["unique"], "report counts")
        hist[tag] = counts
        sizes.append([len(rows), len(counts)])
    patterns = Counter(tuple(hist[t][cid] for t in LABELS) for cid in names)
    return names, {"files": sizes, "coverage": [[*p, count] for p, count in sorted(patterns.items())]}


def select(module, rows, names, cap, pad):
    built = module.build_complete_seeds(rows, names, cap, pad_missing=pad)
    return module.select_seeds(built, cap)


def call_main(module, paths, split, pad, cap):
    output = StringIO()
    with redirect_stdout(output):
        module.main(list(map(str, paths)), cap, str(split), pad)
    results = json.loads(output.getvalue().split("Average metrics across seeds:")[-1])
    require(results["num_competitions_per_seed"] == 75, "sample width")
    return results


def retained(args):
    # Scalar means and intervals are compared before rounding for the record.
    base, proposal = args
    require(set(base["metrics"]) == set(proposal["metrics"]) == set(METRICS + ["total_competitions"]), "fields")
    require(base["num_seeds_averaged"] == proposal["num_seeds_averaged"], "count")
    saved = []
    for key in METRICS + ["total_competitions"]:
        first = base["metrics"][key]
        second = dict(proposal["metrics"][key])
        extra = second.pop("competition_standard_error")
        require(first == second, "existing report changed")
        if key == "total_competitions":
            require(extra is None, "competition count")
        else:
            saved.append([round(first["mean"], 10), round(first["standard_error"], 10), round(extra, 10)])
    return saved


def run(paths, split, sources):
    names, doc = prepared(paths, split)
    modules = LIB["pinned_modules"](sources)
    # Never infer seed identity from a file. Each table keeps within-competition order.
    bundles = []
    for module in modules:
        rows = [module.get_competition_reports([str(p)]) for p in paths]
        ordered = [r for table in rows for r in table]
        require(ordered == module.get_competition_reports([str(p) for p in reversed(paths)]), "path sort")
        bundles.append(rows)
    doc["main"] = {}
    for pad, cap in [(False, 3), (False, 19), (False, -1), (True, 19), (True, 20), (True, 21), (True, -1)]:
        reports = [call_main(m, paths, split, pad, cap) for m in modules]
        require(all(call_main(m, list(reversed(paths)), split, pad, cap) == x for m, x in zip(modules, reports)),
                "argument order")
        doc["main"][f"{int(pad)}/{cap}"] = retained(reports)
    # Reorder the five content groups after reading. This simulates renaming paths.
    doc["orders"] = {}
    for seq in permutations(range(5)):
        key = "".join(LABELS[n] for n in seq)
        records = []
        for m, bundle in zip(modules, bundles, strict=True):
            ordered = [row for g in seq for row in bundle[g]]
            short = select(m, ordered, names, -1, False)
            full = select(m, ordered, names, -1, True)
            require(len(short) == 19 and len(full) == 21 and short == full[:19], "cap")
            if key == LABELS:
                require(all([r.competition_id for r in s] == names for s in full), "competition order")
                for cap, pad in [(20, False), (21, False), (22, True)]:
                    try:
                        select(m, ordered, names, cap, pad)
                    except ValueError as e:
                        require("Requested" in str(e), "wrong failure")
                    else:
                        raise ValueError("unavailable prefix accepted")
            records.append(summary(full))
        require(records[0] == records[1], "permutation result")
        # The fifth table has disjoint competitions. Verify all five placements.
        tag = key.replace("E", "")
        if tag in doc["orders"]:
            require(doc["orders"][tag] == records[0], "disjoint group moved a total")
        else:
            doc["orders"][tag] = records[0]
    doc["subset"] = {}
    for size in range(1, 6):
        for ids in combinations(range(5), size):
            key = "".join(LABELS[n] for n in ids)
            counts = []
            for m, bundle in zip(modules, bundles, strict=True):
                tables = [r for i in ids for r in bundle[i]]
                pair = []
                for pad in (False, True):
                    try:
                        pair.append(len(select(m, tables, names, -1, pad)))
                    except ValueError as e:
                        require("Missing reports for competitions" in str(e) and not pad, "subset failure")
                        pair.append(0)
                counts.append(pair)
            require(counts[0] == counts[1], "subset result")
            doc["subset"][key] = counts[0]
    # Independent trailing-window control. It does not alter the upstream runner.
    m = modules[0]
    rows = [r for table in bundles[0] for r in table]
    by_comp = {k: [r for r in rows if r.competition_id == k] for k in names}
    tail = [[by_comp[c][-19+i] for c in names] for i in range(19)]
    doc["last19"] = summary(tail)
    require(summary(select(m, list(reversed(rows)), names, -1, False))[::-1] == doc["last19"],
            "last 19 via reversal")
    doc["first19_hist"] = []
    for metric in range(7):
        dist = Counter(sum(flags(r)[metric] for r in v[:19]) for v in by_comp.values())
        doc["first19_hist"].append([dist.get(i, 0) for i in range(20)])
    doc["all_hist"] = []
    for metric in range(7):
        dist = Counter(sum(flags(r)[metric] for r in v) for v in by_comp.values())
        doc["all_hist"].append([dist.get(i, 0) for i in range(22)])
    return doc


if __name__ == "__main__":
    directory, split, base, head, out, *sites = sys.argv[1:]
    sys.path[:0] = sites
    paths = [Path(directory, n + ".json") for n in LABELS]
    record = run(paths, Path(split).resolve(), [Path(base), Path(head)])
    Path(out).write_text(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8", newline="\n")
    print("Two aggregators, 28 calls to main, 120 orders, 31 nonempty subsets and three refused prefixes.")
