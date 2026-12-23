"""Generate and verify twelve five-member 3FS placement examples offline."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
HEADER = "v,k,r,mode,b,lo,hi,pairs,zero,once,twice,matrix_sha256"


def default(v):
    return next(r for r in range(1, 100) if v*r % 5 == 0 and 4*r >= v-1)


CASES = sorted([(v, default(v)) for v in range(123, 132)] +
               [(127, r) for r in (25, 30, 40)])


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def affine():
    points = list(product(range(5), repeat=3))
    directions = [d for d in points if next((x for x in d if x), 0) == 1]
    def index(p, d, t):
        return sum(w*((x+t*y) % 5) for w, x, y in zip((25, 5, 1), p, d))
    lines = {tuple(sorted(index(p, d, t) for t in range(5)))
             for p in points for d in directions}
    return list(map(list, sorted(lines)))


def generate(v, r):
    if (v, r) not in CASES:
        raise ValueError("unsupported (v, r)")
    if v == 125:
        groups = affine()
    else:
        seeds = (load(HERE / "basis.json") if (v, r) == (127, 35)
                 else load(HERE / "seeds.json")[f"{v}/{r}"])
        if v == 130:
            groups = [sorted((t*x+i) % v for x in row)
                      for t in (1, 81, 61) for row in seeds["starters"] for i in range(v)]
            groups += [[13*x+j for x in block] for block in seeds["small"] for j in range(13)]
        else:
            groups = [sorted((x+i) % v for x in row) for row in seeds for i in range(v)]
    return dict(v=v, k=5, r=r, groups=groups)


def from_matrix(path):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    rows = (data[:-1] if data.endswith(b"\n") else data).split(b"\n")
    v, b = len(rows), len(rows[0])
    r = b*5 // v
    if (v, r) not in CASES or b*5 != v*r:
        raise ValueError("unsupported matrix dimensions")
    if any(len(row) != b or row.strip(b"01") for row in rows):
        raise ValueError("expected rectangular 0/1 rows")
    groups = [[i for i, bit in enumerate(col) if bit == 49] for col in zip(*rows)]
    return dict(v=v, k=5, r=r, groups=groups)


def validate(obj):
    if type(obj) is not dict or set(obj) != {"v", "k", "r", "groups"}:
        raise ValueError("expected exactly v,k,r,groups")
    v, k, r, groups = (obj[x] for x in ("v", "k", "r", "groups"))
    if any(type(x) is not int for x in (v, k, r)) or k != 5 or (v, r) not in CASES:
        raise ValueError("unsupported parameters")
    b = v*r // k
    if type(groups) is not list or len(groups) != b:
        raise ValueError("wrong group count")
    rows = [bytearray(b"0"*b) for _ in range(v)]
    seen, counts = set(), Counter()
    for j, g in enumerate(groups):
        if (type(g) is not list or len(g) != k or
                any(type(x) is not int or not 0 <= x < v for x in g) or len(set(g)) != k):
            raise ValueError(f"invalid group {j}")
        key = tuple(sorted(g))
        if key in seen:
            raise ValueError(f"duplicate group {j}")
        seen.add(key)
        counts.update(combinations(key, 2))
        for i in g:
            rows[i][j] = 49
    if any(row.count(b"1") != r for row in rows):
        raise ValueError("wrong node degree")
    lo, hi = 4*r // (v-1), (4*r+v-2) // (v-1)
    hist = Counter(counts[p] for p in combinations(range(v), 2))
    if min(hist) < lo or max(hist) > hi:
        raise ValueError("pair count outside floor/ceiling bounds")
    matrix = b"\n".join(rows) + b"\n"
    mode = "auto" if default(v) == r else "manual"
    fields = (v, k, r, mode, b, lo, hi, sum(hist.values()), hist[0], hist[1], hist[2],
              sha256(matrix).hexdigest())
    return ",".join(map(str, fields)), matrix


class Once(argparse.Action):
    def __call__(self, parser, ns, value, option_string=None):
        if getattr(ns, self.dest) is not None:
            parser.error(f"repeated {option_string}")
        setattr(ns, self.dest, value)


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = ap.add_subparsers(dest="cmd")
    commands.add_parser("list", allow_abbrev=False)
    export = commands.add_parser("export", allow_abbrev=False)
    export.add_argument("v", type=int)
    export.add_argument("--degree", type=int, action=Once)
    check = commands.add_parser("check", allow_abbrev=False)
    for parser in (export, check.add_mutually_exclusive_group(required=True)):
        parser.add_argument("--json", type=Path, action=Once)
        parser.add_argument("--matrix", type=Path, action=Once)
    args = ap.parse_args()
    if args.cmd in (None, "list"):
        csv = "\n".join([HEADER] + [validate(generate(*case))[0] for case in CASES]) + "\n"
        if not args.cmd and csv != (HERE / "catalog.csv").read_text(encoding="ascii"):
            raise ValueError("catalog.csv mismatch")
        print(csv, end="")
        return
    if args.cmd == "export":
        if not (args.json or args.matrix):
            ap.error("select --json and/or --matrix")
        if args.v not in range(123, 132):
            ap.error("expected 123..131 nodes")
        r = default(args.v) if args.degree is None else args.degree
        if (args.v, r) not in CASES:
            ap.error("unsupported degree for this size")
        if args.json and args.matrix and args.json.resolve() == args.matrix.resolve():
            ap.error("choose distinct files")
        obj = generate(args.v, r)
    else:
        obj = load(args.json) if args.json else from_matrix(args.matrix)
    row, matrix = validate(obj)
    if args.cmd == "export":
        files = [(args.json, (json.dumps(obj)+"\n").encode()), (args.matrix, matrix)]
        for path, _ in files:
            if path and (path.exists() or not path.parent.is_dir()):
                raise ValueError("choose new files in existing directories")
        for path, data in files:
            if path:
                with path.open("xb") as f:
                    f.write(data)
    print(HEADER)
    print(row)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RecursionError) as error:
        sys.exit(f"error: {error}")
