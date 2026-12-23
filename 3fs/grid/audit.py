"""Check the complete paired grid and every width-two matrix without an optimizer."""
from collections import Counter
from itertools import combinations, product
from pathlib import Path
import csv
import json
import sys

HERE = Path(__file__).resolve().parent
LABELS = ["nodes", "degree", "lb", "relax", "solver", "version",
          "bounds", "trace", "exit", "exception", "edges"]


def require(ok, *detail):
    if not ok:
        raise ValueError(detail)


def witness(v, r, lb, ub, edges):
    target = (r + v - 2) // (v - 1)
    pairs = Counter()
    degree = Counter()
    for x, y in edges:
        require(1 <= x < y <= v, "node labels", x, y)
        degree.update([x, y])
        pairs[x, y] += 1
    require(len(edges) * 2 == v*r and degree == Counter({i: r for i in range(1, v+1)}),
            "degree or edge count", v, r)
    for x, y in combinations(range(1, v + 1), 2):
        require(max(0, target-lb) <= pairs[x, y] <= target+ub, "pair bound", (x, y))


def construct(v, r):
    """Whole copies of the complete graph plus a regular circulant remainder."""
    q, t = divmod(r, v - 1)
    edges = list(combinations(range(1, v + 1), 2)) * q
    for step in range(1, t // 2 + 1):
        for x in range(v):
            edges.append(tuple(sorted((1 + x, 1 + (x + step) % v))))
    if t % 2:
        require(v % 2 == 0, "odd degree requires even order")
        edges.extend((i + 1, i + 1 + v//2) for i in range(v//2))
    return edges


def predict(v, r, initial_lb, relax):
    # At every attempted window the lower bound is necessary by degree counting.
    # Where that test permits feasibility, produce a separate valid construction.
    target = (r + v - 2) // (v - 1)
    path, trace = [], ""
    for t in range(2*target if relax else 1):
        lb, ub = initial_lb + t//2, (t+1)//2
        path.append(f"{lb}:{ub}")
        if (v - 1) * max(0, target - lb) > r:
            trace += "I"
        else:
            witness(v, r, lb, ub, construct(v, r))
            trace += "S"
            break
    return " ".join(path), trace


def audit(path):
    rows = {}
    outcomes = Counter()
    by_mode = Counter()
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == LABELS, "header")
        for row in reader:
            require(set(row) == set(LABELS) and None not in row.values(), "incomplete row")
            k = tuple(row[field] for field in LABELS[:6])
            require(k not in rows, "duplicate", k)
            rows[k] = row
    expected = set()
    for v in (3, 4, 5, 6):
        for r in range(1, v + 1):
            if v*r % 2:
                continue
            for lb, relax, solver, version in product((0, 1), (0, 1),
                                                      ("cbc", "appsi_highs"), ("base", "patched")):
                k = tuple(map(str, (v, r, lb, relax, solver, version)))
                expected.add(k)
                require(k in rows, "missing setting", k)
                row = rows[k]
                path_string, feasible_path = predict(v, r, lb, relax)
                trace = row["trace"]
                # A proof of impossibility does not require a particular solver to finish.
                # Preserve both timeout and explicit infeasibility as different observations.
                require(row["bounds"] == path_string and
                        trace.replace("T", "I").replace("W", "I").replace("F", "S") == feasible_path, "trace", k)
                matrix = trace.endswith(("S", "F"))
                require(bool(row["edges"]) == matrix, "output presence", k)
                if matrix:
                    edges = [tuple(map(int, token.split("-"))) for token in row["edges"].split()]
                    require(" ".join(f"{x}-{y}" for x, y in sorted(edges)) == row["edges"],
                            "pair encoding", k)
                    final_lb, final_ub = map(int, path_string.split()[-1].split(":"))
                    witness(v, r, final_lb, final_ub, edges)
                failure = not matrix and (not relax or version == "patched")
                terminal = "InfeasibleModel" if trace[-1] == "I" else "SolverTimeout"
                require(row["exit"] == str(int(failure)) and
                        row["exception"] == (terminal if failure else "-"), "exit", k)
                outcome = "matrix" if matrix else ("raised" if failure else "silent")
                outcomes[solver, version, trace, outcome] += 1
                by_mode[lb, relax, solver, version, outcome] += 1
    require(set(rows) == expected and len(rows) == 208, "grid coverage")
    return rows, outcomes, by_mode


def main(paths):
    audited = [audit(path) for path in paths]
    first, outcomes, modes = audited[0]
    for rows, other, stratified in audited[1:]:
        require(modes == stratified, "aggregate disagreement")
        for key, row in rows.items():
            require((row["bounds"], row["exit"], bool(row["edges"])) ==
                    (first[key]["bounds"], first[key]["exit"], bool(first[key]["edges"])),
                    "outcome mismatch", key)
    for lb, relax in product((0, 1), repeat=2):
        for solver in ("cbc", "appsi_highs"):
            for version in ("base", "patched"):
                counts = [modes[lb, relax, solver, version, k] for k in ("silent", "raised", "matrix")]
                expected = {(0, 0): [0, 9, 4], (0, 1): [7, 0, 6] if version == "base" else [0, 7, 6],
                            (1, 0): [0, 0, 13], (1, 1): [0, 0, 13]}
                require(counts == expected[lb, relax], (lb, relax, solver, version, counts))
    result = dict(files=len(paths), cli_runs=len(first)*len(paths),
                  matrices=sum(bool(row["edges"]) for row in first.values()) * len(paths),
                  windows=sum(len(row["trace"]) for row in first.values()) * len(paths),
                  by_file=[{" ".join(k): n for k, n in sorted(o.items())} for _, o, _ in audited])
    if len(paths) == 2:
        result["different_edge_lists"] = sum(first[k]["edges"] != audited[1][0][k]["edges"] for k in first)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main([Path(p) for p in sys.argv[1:]] or [HERE / name for name in ("linux.csv", "windows.csv")])
