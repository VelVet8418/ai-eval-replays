"""Time the supplied 3FS layout generators and validators in a warm Python process."""
from argparse import ArgumentParser
import csv
import json
from pathlib import Path
import platform
import random
import runpy
from time import perf_counter_ns, process_time_ns

HERE = Path(__file__).resolve().parent


def main():
    ap = ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--rounds", default=15, type=int)
    args = ap.parse_args()
    if not 1 <= args.rounds <= 1000:
        ap.error("rounds must be in 1..1000")
    tool = runpy.run_path(str(HERE / "catalog.py"))
    generate, validate = tool["generate"], tool["validate"]
    cases = tool["CASES"]
    table = (HERE / "catalog.csv").read_text(encoding="ascii").splitlines()
    expected = {(int(x["v"]), int(x["r"])): line for x, line in zip(csv.DictReader(table), table[1:])}
    if set(expected) != set(cases) or len(expected) != 12:
        raise ValueError("catalog mismatch")
    records = []
    rng = random.Random(310127)
    for step in range(args.rounds+1):
        order = list(cases)
        rng.shuffle(order)
        for v, r in order:
            t0, c0 = perf_counter_ns(), process_time_ns()
            obj = generate(v, r)
            t1 = perf_counter_ns()
            row, matrix = validate(obj)
            t2, c2 = perf_counter_ns(), process_time_ns()
            if row != expected[v, r] or len(matrix) != v*(v*r//5+1):
                raise ValueError("case mismatch")
            if step:
                records.append([step, v, r, t1-t0, t2-t1, c2-c0])
    print(json.dumps(dict(python=platform.python_version(), system=platform.system(), rounds=args.rounds,
                          columns="round v r generate_ns validate_ns process_ns".split(),
                          rows=records), separators=(",", ":")))


if __name__ == "__main__":
    main()
