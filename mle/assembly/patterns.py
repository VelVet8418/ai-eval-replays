"""Strip task identity and keep a three-file pattern histogram per metric."""
import argparse
from collections import Counter
import csv
from itertools import product
from io import StringIO
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
INPUTS = runpy.run_path(str(HERE.parent / "inputs.py"))
COLUMNS = ["".join(t) for t in product("-01", repeat=3)]
NAMES = (*INPUTS["FIELDS"], "any_medal")


def aggregate(groups):
    buf = StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["group", "metric", *["p" + t for t in COLUMNS]])
    for key, files in sorted(groups.items()):
        for c, metric in enumerate(NAMES):
            hist = Counter("".join("-" if r is None else str(r[c]) for r in col)
                           for col in zip(*files))
            if sum(hist.values()) != 75 or hist.keys() - set(COLUMNS):
                raise ValueError("Unexpected group")
            out.writerow([key, metric, *(hist[t] for t in COLUMNS)])
    return buf.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--projection", type=Path)
    src.add_argument("--repo", type=Path)
    src.add_argument("--official", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result = aggregate(INPUTS["load"](args.repo, args.projection, path_order=True))
    if args.check:
        if result != (HERE / "patterns.csv").read_text(encoding="ascii"):
            raise ValueError("Pattern counts differ")
        print("Matched 49 histograms.")
    else:
        import sys
        sys.stdout.buffer.write(result.encode("ascii"))


if __name__ == "__main__":
    main()
