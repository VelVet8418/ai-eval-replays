"""Negative controls on decoded observations. File digests do not see these edits."""
from copy import deepcopy
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent
ns = runpy.run_path(str(HERE / "verify.py"))
inputs = runpy.run_path(str(HERE / "design.py"))
count = 0
for key, record in ns["records"]().items():
    study, version = key.split("-")
    cases = list(inputs[study]())
    check = ns[study]
    check(version, record, cases)
    edits = []
    if study == "ocr":
        edits = [(["rows", i], 1 - record["rows"][i]) for i in range(0, 1440, 37)]
    if study == "hle":
        for i in (0, 30, 95, 122, 183, 207, 242, 300, 383, 384, 385, 386):
            edits.extend((["rows", i, j], "edited") for j in range(5))
        edits.extend((["summary", field], "changed") for field in record["summary"])
    if study == "aime":
        edits = [(["rows", i, j], "edited") for i in range(0,560,31) for j in range(3)]
        edits.append((["score"], 1.0))
    for name, result in record.get("tests", {}).items():
        edits.append((["tests", name], "failed" if result == "passed" else "passed"))
    edits.append((["rows"],record["rows"][:-1]))
    for path, value in edits:
        trial = deepcopy(record)
        obj = trial
        for loc in path[:-1]:
            obj = obj[loc]
        obj[path[-1]] = value
        try:
            check(version, trial, cases)
        except ValueError:
            count += 1
        else:
            raise ValueError((key, path))
print(count, "altered parser observations rejected.")
