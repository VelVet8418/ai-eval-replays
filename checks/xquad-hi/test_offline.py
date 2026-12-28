"""Reject changes to all saved summary blocks and the seven test count."""

from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import read, verify

data = read()
verify(data)
edits = [(k,) for k in data if k != "groups"]
for label, row in data["groups"].items():
    for side in ("base", "two", "head"):
        for field in row[side]:
            edits.append(("groups", label, side, field))
    for prev, detail in row["comparison"].items():
        for field in detail:
            edits.append(("groups", label, "comparison", prev, field))
for keys in edits:
    changed = deepcopy(data)
    obj = changed
    for key in keys[:-1]:
        obj = obj[key]
    obj[keys[-1]] = ""
    try:
        verify(changed)
    except ValueError:
        continue
    raise RuntimeError(keys)
print(len(edits), "altered XQuAD records rejected.")
