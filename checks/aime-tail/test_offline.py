"""Semantic controls. Recompute from edited in-memory records, bypassing the file digest."""

import copy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import HERE, verify

data = json.loads((HERE / "observed.json").read_bytes())
verify(data)
cases = [
    (("base", "suffix", "grades", 0, 0), "42"),
    (("proposal", "draft", "grades", 2, 2), False),
    (("proposal", "both", "grades", 1, 1), "tail_number"),
    (("control", "suffix", "grades", 2, 0), "42"),
    (("base", "both", "grades", 1, 2), 1),
    (("proposal", "controls", "grades", 0, 0), "7"),
    (("control", "controls", "grades", 78, 1), "box"),
    (("base", "neither", "metrics", "Pass@1"), 0.5),
    (("proposal", "draft", "metrics", "Pass@2"), 1.0),
    (("proposal", "suffix", "sources"), {}),
    (("control", "both", "coverage"), 1),
    (("base", "controls", "tasks"), 164),
    (("control", "neither", "grades"), []),
    (("base", "draft"), data["base"]["suffix"]),
]
for path, bad in cases:
    modified = copy.deepcopy(data)
    target = modified
    for k in path[:-1]:
        target = target[k]
    target[path[-1]] = bad
    try:
        verify(modified)
    except ValueError:
        continue
    raise RuntimeError(f"Accepted {path}")
from window_check import verify_window

windows = json.loads((HERE / "window.json").read_bytes())
verify_window(windows)
count = 0
for arm, groups in windows["versions"].items():
    for group, record in groups.items():
        for key in record:
            changed = copy.deepcopy(windows)
            changed["versions"][arm][group][key] = None
            try:
                verify_window(changed)
            except ValueError:
                count += 1
            else:
                raise RuntimeError(f"Accepted {arm}/{group}/{key}")
for bad in (dict(windows, inputs=""), dict(windows, versions={})):
    try:
        verify_window(bad)
    except ValueError:
        count += 1
    else:
        raise RuntimeError("Missing data accepted")
if count != 98:
    raise RuntimeError("Coverage")
print(len(cases) + count, "altered DeepInfer records rejected.")
