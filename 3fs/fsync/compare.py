"""Compare a fresh three-build probe with the published 3FS handshakes."""

import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import MODES, check, read, verify


def compare(fresh):
    pinned = read()
    verify(pinned)
    check(set(fresh) == {"python", "gxx", "cases"}, "probe fields")
    for field in ("python", "gxx"):
        check(type(fresh[field]) is str and fresh[field].strip(), "runtime metadata")
    cases = fresh["cases"]
    check(
        set(cases) == {m + "_" + s for m in MODES for s in ("base", "head")},
        "run all three builds",
    )
    size = 0
    for mode in MODES:
        for key, ref in pinned[mode]["cases"].items():
            trials = cases[key]
            check(isinstance(trials, list) and len(trials) == len(ref), key)
            for i, (row, known) in enumerate(zip(trials, ref, strict=True)):
                where = f"{key} sample {i + 1}"
                check(type(row) is list and len(row) == 7, where + " fields")
                for j in range(6):
                    check(
                        type(row[j]) is type(known[j]) and row[j] == known[j],
                        f"{where} column {j + 1}: got {row[j]!r}, expected {known[j]!r}",
                    )
                ms = row[-1]
                check(
                    type(ms) in (float, int) and math.isfinite(ms) and ms > 0,
                    where + " duration",
                )
                size += 1
    check(size == 144, "observations")
    return size


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    doc = json.loads(parser.parse_args().run.read_bytes())
    n = compare(doc)
    print(
        f"{n} handshakes, inputs and return values match. Python {doc['python']}, GCC {doc['gxx']}."
    )
    print("Durations and toolchain versions may differ.")
