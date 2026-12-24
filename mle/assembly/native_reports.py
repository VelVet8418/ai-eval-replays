"""Replay two pinned MLE-Bench main() functions on anonymous report projections."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from functools import lru_cache
from hashlib import sha256
from io import StringIO
from itertools import combinations, permutations
import json
from math import isclose, sqrt
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import ModuleType

HERE = Path(__file__).resolve().parent
PINS = runpy.run_path(str(HERE / "native_grid.py"))["PINS"]
INPUTS = runpy.run_path(str(HERE.parent / "inputs.py"))
FIELDS = INPUTS["FIELDS"]
N = 75
IDS = tuple(f"T{i:03d}" for i in range(1, N + 1))
METRICS = tuple(("valid_submissions" if name == "valid_submission" else name) + "_percentage"
                for name in (*FIELDS, "any_medal"))
BOOT = "competition_standard_error"
LEGACY = ("mean", "standard_error", "ci_lower", "ci_upper")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pinned_modules(files):
    """Verify both hashes first. Execute only the verified bytes, ignoring caches."""
    sources = [p.read_bytes() for p in files]
    for raw, (rev, pin) in zip(sources, PINS.items()):
        require(sha256(raw).hexdigest() == pin, "Source bytes differ for " + rev)
    modules = []
    for raw, rev, path in zip(sources, PINS, files):
        name = "mle_report_" + rev[:10]
        m = ModuleType(name)
        m.__file__ = str(path.resolve())
        sys.modules[name] = m
        exec(compile(raw, m.__file__, "exec", dont_inherit=True), m.__dict__)
        modules.append(m)
    return modules


def bootstrap_reference():
    """Turn the fixed draws into a matrix of competition frequencies once."""
    import numpy as np

    draws = 10_000
    sampled = np.random.default_rng(0).integers(0, N, size=(draws, N))
    offsets = N * np.arange(draws, dtype=np.int64)[:, None]
    counts = np.bincount((sampled + offsets).ravel(), minlength=draws * N)
    frequencies = counts.reshape(draws, N).astype(np.int32)

    @lru_cache(maxsize=2048)
    def estimate(totals, k):
        # All products are integers in [0, 225]. Use their two moments.
        scores = (frequencies @ np.asarray(totals, dtype=np.int32)).astype(np.int64)
        first = int(scores.sum())
        second = int(scores @ scores)
        return 100 / (k * N) * sqrt((draws * second - first**2) / (draws * (draws - 1)))

    return estimate


def mask(table, column=None):
    return sum(1 << i for i, row in enumerate(table)
               if row is not None and (column is None or row[column]))


def occurrence(coverage, values):
    """Rank each present success by the count of earlier files covering the task."""
    a, b, _ = coverage
    x, y, z = values
    return (x | (y & ~a) | (z & ~(a | b)), (y & a) | (z & (a ^ b)), z & a & b)


def reference(series, estimate):
    k = len(series)
    successes = [s.bit_count() for s in series]
    total = sum(successes)
    scale = 100 / (k * N)
    mean = total * scale
    seed_ss = k * sum(s * s for s in successes) - total**2
    sem = scale * sqrt(seed_ss / (k - 1)) if k > 1 else 0.0
    task_sq = total + 2 * sum((a & b).bit_count() for a, b in combinations(series, 2))
    task_ss = N * task_sq - total**2
    exact = scale * sqrt(task_ss / N)
    totals = tuple(sum((s >> i) & 1 for s in series) for i in range(N))
    mc = estimate(totals, k)
    return ((mean, sem, mean - 1.96 * sem, mean + 1.96 * sem, mc),
            (total, seed_ss, task_ss), abs(mc - exact))


def write_reports(paths, tables, explicit):
    for path, table in zip(paths, tables):
        rows = []
        for cid, row in zip(IDS, table):
            if row is None and not explicit:
                continue
            bits = row if row is not None else (0,) * len(FIELDS)
            rows.append(dict(competition_id=cid, **dict(zip(FIELDS, map(bool, bits)))))
        path.write_text(json.dumps({"competition_reports": rows}), encoding="ascii")


def capture(module, paths, split, k):
    output = StringIO()
    with redirect_stdout(output):
        module.main([str(p) for p in paths], k, str(split), True)
    raw = json.loads(output.getvalue().split("Average metrics across seeds:")[-1])
    require(raw["num_seeds_averaged"] == k and raw["num_competitions_per_seed"] == N,
            "Unexpected dimensions")
    require(set(raw["metrics"]) == {*METRICS, "total_competitions"}, "Unexpected metrics")
    return raw["metrics"]


def compare(modules, paths, split, k, counts):
    # Deliberately reverse the PR argument list. Both entry points sort by path.
    base = capture(modules[0], paths, split, k)
    head = capture(modules[1], paths[::-1], split, k)
    counts["main_calls"] += 2
    for name, item in head.items():
        require(set(item) == {*LEGACY, BOOT}, "Unexpected output fields")
        require(base[name] == {key: item[key] for key in LEGACY}, "Legacy field drift")
        counts["legacy_values_equal"] += len(LEGACY)
    total = head["total_competitions"]
    require(tuple(total[key] for key in (*LEGACY, BOOT)) == (N, 0, N, N, None),
            "Unexpected competition count or uncertainty")
    return head


def replay(modules, groups, tmp):
    split = tmp / "split.txt"
    split.write_text("\n".join(IDS) + "\n", encoding="ascii")
    paths = [tmp / f"{i}.json" for i in range(3)]
    estimate = bootstrap_reference()
    counts = Counter()
    summary = {name: [Counter() for _ in range(3)] for name in ("path_order", "all_orders")}
    largest = 0.0
    for files in groups.values():
        require(len(files) == 3 and all(len(t) == N for t in files), "Invalid group")
        for order in permutations(range(3)):
            tables = [files[i] for i in order]
            coverage = [mask(table) for table in tables]
            require(coverage[0] & coverage[1] & coverage[2], "Third position unavailable")
            outputs = {}
            for explicit in (False, True):
                write_reports(paths, tables, explicit)
                for k in (1, 2, 3):
                    outputs[explicit, k] = compare(modules, paths, split, k, counts)
            for col, name in enumerate(METRICS):
                direct = tuple(mask(t, col) for t in tables)
                packed = occurrence(coverage, direct)
                for k in (1, 2, 3):
                    moments = []
                    for explicit, series in ((False, packed), (True, direct)):
                        values, stats, err = reference(series[:k], estimate)
                        moments.append(stats)
                        largest = max(largest, err)
                        actual = outputs[explicit, k][name]
                        for key, value in zip((*LEGACY, BOOT), values):
                            require(isclose(actual[key], value, abs_tol=1e-9, rel_tol=0),
                                    "Reference mismatch for " + key)
                            counts["reference_values_equal"] += 1
                    a, b = moments
                    require(a[0] >= b[0] and (k < 3 or a[::2] == b[::2]), "Broken invariant")
                    flags = tuple(x != y for x, y in zip(a, b))
                    # Observed agreement between exact and sampled change flags is data-specific.
                    for key, flag in zip(("mean", "standard_error", BOOT), flags):
                        u, v = (outputs[explicit, k][name][key] for explicit in (False, True))
                        require((abs(u - v) > 1e-9) == flag, "Change indicator mismatch")
                        counts["change_flags_equal"] += 1
                    for scope, buckets in summary.items():
                        if scope == "path_order" and order != (0, 1, 2):
                            continue
                        buckets[k - 1].update(comparisons=1, mean=int(flags[0]),
                                              seed_sem=int(flags[1]), competition_sd=int(flags[2]))
    require(counts["main_calls"] == 504 and counts["reference_values_equal"] == 8820,
            "Incomplete replay")
    return dict(revisions=list(PINS), **counts, **summary,
                max_abs_mc_vs_exact_pp=round(largest, 8))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Local upstream aggregation script")
    parser.add_argument("head", type=Path, help="Local PR aggregation script")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--projection", type=Path, help="Locally verified report projection")
    source.add_argument("--repo", type=Path, help="Local MLE-Bench Git tree and public LFS downloads")
    source.add_argument("--official", action="store_true", help="Fetch pinned public inputs")
    parser.add_argument("--check", action="store_true", help="Compare with native_result.json")
    args = parser.parse_args()
    modules = pinned_modules((args.base, args.head))
    groups = INPUTS["load"](repo=args.repo, projection=args.projection, path_order=True)
    with TemporaryDirectory() as temp:
        result = replay(modules, groups, Path(temp).resolve())
    if args.check:
        expected = json.loads((HERE / "native_result.json").read_bytes())
        require(result == expected, "Native replay differs from recorded result")
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
