"""Mutate each scalar in a copy, leaving the on-disk records intact."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import compare, hosts, load, reconstruct, check


def changes(x):
    if isinstance(x, dict):
        for k, v in x.items():
            for item in changes(v):
                yield x | {k: item}
    elif isinstance(x, list):
        for i, v in enumerate(x):
            for item in changes(v):
                yield x[:i] + [item] + x[i + 1 :]
    else:
        if type(x) is bool:
            yield int(x)
        elif type(x) in (float, int):
            yield x + 1
        elif x is None:
            yield "0"
        else:
            yield x + "!"


def reject(data, test):
    count = 0
    test(data)
    for bad in changes(data):
        try:
            test(bad)
        except (TypeError, ValueError):
            count += 1
        else:
            raise AssertionError("changed value was accepted")
    return count


if __name__ == "__main__":
    expected = reconstruct()
    n = reject(load("outcomes.json"), lambda got: compare(got, expected))
    m = reject(load("hosts.json"), hosts)
    check(n > 200 and m > 80, "mutation coverage")
    print(n, m, "altered DeepInfer observations and test receipts rejected.")
