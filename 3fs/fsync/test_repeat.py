"""Challenge a fresh run and the aggregate record independently."""

import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import compare


def rejected(doc):
    try:
        compare(doc)
    except ValueError:
        return 1
    raise RuntimeError("changed observation was accepted")


def main():
    fresh = json.loads((HERE / "repeat.json").read_bytes())
    compare(fresh)
    count = 0
    for key in list(fresh["cases"]):
        table = fresh["cases"].pop(key)
        count += rejected(fresh)
        fresh["cases"][key] = table
        first = table.pop(0)
        count += rejected(fresh)
        table.insert(0, first)
        for row in table:
            alterations = ("x", 1, False, -1, True, int(row[5]), float("nan"))
            for i, wrong in enumerate(alterations):
                saved = row[i]
                try:
                    row[i] = wrong
                    count += rejected(fresh)
                finally:
                    row[i] = saved
    compare(fresh)
    if count != 1020:
        raise RuntimeError(count)
    print(count, "altered rebuild records rejected.")


if __name__ == "__main__":
    main()
