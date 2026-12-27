"""Mutate decoded summaries after the integrity check and exercise independent arithmetic."""
from copy import deepcopy
from pathlib import Path
import runpy

m = runpy.run_path(str(Path(__file__).resolve().with_name("verify.py")))
doc = m["read"]()
m["verify"](doc)


def reject(path, delta):
    altered = deepcopy(doc)
    entry = altered
    for key in path[:-1]:
        entry = entry[key]
    entry[path[-1]] += delta
    try:
        m["verify"](altered)
    except ValueError:
        return 1
    raise AssertionError(path)


count = 0
for key in doc["subset"]:
    for pos in (0, 1):
        count += reject(("subset", key, pos), 1)
for key in doc["orders"]:
    for metric in range(7):
        count += reject(("orders", key, 0, metric), 1)
for key in doc["main"]:
    for metric in range(7):
        for field in (0, 1):
            count += reject(("main", key, metric, field), 0.01)
for key in ("all_hist", "first19_hist"):
    for metric in range(7):
        count += reject((key, metric, 0), 1)
for r in range(6):
    for c in range(6):
        count += reject(("coverage", r, c), 1)
for r in range(5):
    for c in (0, 1):
        count += reject(("files", r, c), 1)
for r in range(19):
    count += reject(("last19", r, 6), 1)
print(count, "altered multi-seed summaries rejected without rechecking their hashes.")
