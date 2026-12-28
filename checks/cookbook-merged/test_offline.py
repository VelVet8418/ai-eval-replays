"""Check all summary decisions and a selection of voice and test mutations."""

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import ARMS, EXAMPLES, records, verify, realtime, duplex

data = records()
verify(data)


def reject(fn, doc):
    try:
        fn(doc)
    except ValueError:
        return 1
    raise RuntimeError("An altered record passed")


total = 0
for side in ARMS:
    d = data["rt"][side]
    original = d["disagreed"]
    for i, bit in enumerate(original):
        d["disagreed"] = original[:i] + str(1 - int(bit)) + original[i + 1 :]
        total += reject(realtime, data["rt"])
    d["disagreed"] = original
    for key in ("cli", "exit", "tests", "python", "pandas"):
        damaged = copy.deepcopy(data["rt"])
        damaged[side][key] = {} if key == "tests" else None
        total += reject(realtime, damaged)
    for key in EXAMPLES:
        for mask in range(8):
            damaged = copy.deepcopy(data["du"])
            row = damaged[side]["examples"][key]["single"][mask]
            row[3] = 1 - row[3]
            total += reject(duplex, damaged)
    damaged = copy.deepcopy(data["du"])
    orig = damaged[side]["corpus"]["decisions"]
    damaged[side]["corpus"]["decisions"] = str(1 - int(orig[0])) + orig[1:]
    total += reject(duplex, damaged)
    for key in ("modules", "tests", "marks", "attempts", "examples"):
        damaged = copy.deepcopy(data["du"])
        damaged[side][key] = [1] if key == "attempts" else {}
        total += reject(duplex, damaged)
verify(data)
print(total, "altered Cookbook records rejected.")
