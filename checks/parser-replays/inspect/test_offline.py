"""Alter decoded Inspect measurements and verify that the independent comparisons fail."""
from copy import deepcopy
from pathlib import Path
import runpy


ns = runpy.run_path(str(Path(__file__).resolve().with_name("verify.py")))
source = ns["records"]()
ns["verify"](source)


def refuse(arm, path):
    value = deepcopy(source[arm])
    parent = value
    for k in path[:-1]:
        parent = parent[k]
    parent[path[-1]] = None
    try:
        if path[0] == "boundaries":
            ns["boundaries"](arm, value["boundaries"])
        else:
            ns["assertions"](arm, value)
    except ValueError:
        return 1
    raise AssertionError((arm, path))


count = 0
for arm, data in source.items():
    for j in range(144):
        for field in (0, 1):
            count += refuse(arm, ("inspect", "saved", j, field))
    for name in ("credited", "accuracy"):
        count += refuse(arm, ("inspect", name))
    for key in ("tests", "versions"):
        for name in data[key]:
            count += refuse(arm, (key, name))
    for i in range(24):
        for j in (4, 5):
            count += refuse(arm, ("boundaries", i, j))
    for i in (0, 1, 5, 100, 719, 720, 1439):
        count += refuse(arm, ("rows", i))
    count += refuse(arm, ("blocked",))
print(count, "altered Inspect observations rejected after loading the files.")
