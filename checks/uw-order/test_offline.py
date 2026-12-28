"""Mutate in-memory evidence, bypassing file digests to exercise the score checks."""

import copy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import HERE, verify, frame_check

data = json.loads((HERE / "observations.json").read_bytes())
verify(data)
cases = [
    (("base", "scores", "exact", 0), 0.6),
    (("proposal", "scores", "one", 575), 1.0),
    (("proposal", "scores", "both", 29), 0.600001),
    (("proposal", "scores", "exact", 147), True),
    (("base", "scores", "one"), data["base"]["scores"]["both"]),
    (("base", "scores", "both"), data["base"]["scores"]["both"][:-1]),
    (("proposal", "invalid", "extra-copy", 95), 1.0),
    (("base", "invalid", "duplicate-key", 0), None),
    (("base", "invalid", "missing-class"), []),
    (("proposal", "invalid", "wrong-class", 7), False),
    (("base", "versions", "pandas"), "0"),
    (("proposal", "tests", "code"), False),
    (("proposal", "tests", "outcomes"), data["base"]["tests"]["outcomes"]),
    (("base", "tests", "outcomes"), {}),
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

count = len(cases)
for host, suffix in (("Windows", ""), ("Linux", "-Linux")):
    frame = json.loads((HERE / ("frames" + suffix + ".json")).read_bytes())
    frame_check(frame, host)
    for side in ("base", "proposal"):
        for i in range(6):
            for key in ("changed", "input", "blank", "output", "score"):
                modified = copy.deepcopy(frame)
                modified[side]["observations"][i][key] = None
                try:
                    frame_check(modified, host)
                except ValueError:
                    count += 1
                    continue
                raise RuntimeError("Accepted an incorrect frame")
print(count, "altered MLE-Bench records rejected.")
