"""Rebuild aggregate missing-outcome and deletion diagnostics from fixed inputs."""
import argparse
import csv
from hashlib import sha256, sha1
from io import StringIO
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = "8f34de1438e7484138a60eb25dc87951184618cfa1529597e19dea74ce9ccf4f"
SPLIT = "aa6a4dbfd19fee0536235be78361968603c84f0d4e06d4ed0ddc9bb212023057"
FIELDS = "submission_exists valid_submission above_median gold_medal silver_medal bronze_medal".split()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(args):
    raw = args.manifest.read_bytes().replace(b"\r\n", b"\n")
    check(sha256(raw).hexdigest() == MANIFEST, "Wrong manifest or group order")
    items = json.loads(raw)
    if args.projection:
        obj = json.loads(args.projection.read_bytes())
        ids = sorted(obj["split"])
        cache = {x["sha256"]: x for x in obj["reports"]}
        check(len(cache) == len(obj["reports"]) == 21, "Duplicate or missing reports")
    else:
        ids = sorted((args.source / "experiments/splits/split75.txt").read_text().split())
    check(len(ids) == len(set(ids)) == 75 and
          sha256("\n".join(ids).encode()).hexdigest() == SPLIT, "Wrong competition split")
    groups = {}
    for item in items:
        h = item["sha256"]
        if args.projection:
            check(cache[h]["verified_lfs"] is True, "Unverified cache entry")
            rows = cache[h]["rows"]
        else:
            path = args.source / ".git/lfs/objects" / h[:2] / h[2:4] / h
            blob = path.read_bytes()
            check(sha256(blob).hexdigest() == h, "Report hash mismatch")
            ptr = f"version https://git-lfs.github.com/spec/v1\noid sha256:{h}\nsize {len(blob)}\n".encode()
            oid = sha1(b"blob " + str(len(ptr)).encode() + b"\0" + ptr).hexdigest()
            check(oid == item["pointer"], "LFS pointer mismatch")
            rows = json.loads(blob)["competition_reports"]
        indexed = {str(row["competition_id"]): row for row in rows}
        check(len(indexed) == len(rows) and indexed.keys() <= set(ids), "Invalid competition keys")
        table = []
        for key in ids:
            if key not in indexed:
                table.append(None)
            else:
                bits = [int(bool(indexed[key][f])) for f in FIELDS]
                table.append(bits + [int(any(bits[-3:]))])
        encoded = json.dumps(table, separators=(",", ":")).encode()
        check(sha256(encoded).hexdigest() == item["projection"], "Misaligned report")
        groups.setdefault(item["group"], []).append([None if x is None else x[-1] for x in table])
    return groups


def pct(x, denominator):
    return f"{100*x/denominator:.8f}"


def project(groups):
    rates, gaps = [], []
    totals, missing = {}, {}
    for group, runs in groups.items():
        counts = [sum(x or 0 for x in run) for run in runs]
        t = totals[group] = sum(counts)
        m = missing[group] = sum(run.count(None) for run in runs)
        rates.append([group, t, m, pct(t, 225), pct(t+m, 225),
                      pct(t-max(counts), 150), pct(t-min(counts), 150)])
    for a, b in combinations(groups, 2):
        d = totals[a] - totals[b]
        lo, hi = d-missing[b], d+missing[a]
        status = "both" if lo < 0 < hi else "touch" if lo*hi == 0 else "fixed"
        left, right = groups[a], groups[b]
        complete, drops = [], []
        for col in zip(*left, *right, strict=True):
            change = sum(x or 0 for x in col[:3]) - sum(x or 0 for x in col[3:])
            drops.append(d-change)
            if None not in col:
                complete.append(change)
        # Six deletions, one side at a time. Express both fractions in units of 1/450.
        runs = []
        for j in range(6):
            sides = []
            for start in (0, 3):
                kept = [r for i, r in enumerate((left+right)[start:start+3], start) if i != j]
                sides.append(sum(x or 0 for r in kept for x in r) * (6 // len(kept)))
            runs.append(sides[0]-sides[1])
        gaps.append([a, b, pct(d, 225), pct(lo, 225), pct(hi, 225), status,
                     max(0, 1-d) if hi > 0 else "NA", max(0, 1+d) if lo < 0 else "NA",
                     len(complete), pct(sum(complete), 3*len(complete)),
                     pct(min(runs), 450), pct(max(runs), 450),
                     pct(min(drops), 222), pct(max(drops), 222)])
    yield "groups.csv", "group,successes,missing,padded_min_pct,max_pct,drop_run_min_pct,drop_run_max_pct", rates
    yield "gaps.csv", ("left,right,padded_pp,min_pp,max_pp,zero,need_positive,need_negative,"
                       "complete_n,complete_pp,drop_run_min_pp,drop_run_max_pp,"
                       "drop_task_min_pp,drop_task_max_pp"), gaps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source", type=Path, help="Local MLE-Bench checkout with Git LFS objects")
    mode.add_argument("--projection", type=Path, help="Previously verified local projection cache")
    parser.add_argument("--manifest", type=Path, default=HERE.parent / "inputs.json")
    parser.add_argument("--write", action="store_true", help="Create CSVs instead of checking them")
    args = parser.parse_args()
    for name, header, rows in project(load(args)):
        out = StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header.split(","))
        writer.writerows(rows)
        content = out.getvalue().encode()
        if args.write:
            (HERE / name).write_bytes(content)
        else:
            check(content == (HERE / name).read_bytes().replace(b"\r\n", b"\n"), name + " differs")
        print(name, len(rows), sha256(content).hexdigest())
