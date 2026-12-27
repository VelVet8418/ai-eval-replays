"""Check that altered trial records fail without relying on the stored file digests."""
import copy
from pathlib import Path
import runpy

v = runpy.run_path(str(Path(__file__).resolve().with_name("verify.py")))
count = 0
for fixed in (False, True):
    rows = v["load"](("proposal" if fixed else "head")+"-probe.json")
    v["validate"](rows, fixed)
    for field in ("match","total_rows","total_simulations","failed_simulations",
                  "total_examples","failed_examples"):
        i = next(i for i, row in enumerate(rows) if row[4] == field)
        for j in range(8):
            changed = copy.deepcopy(rows[i])
            old = changed[j]
            if j == 0:
                changed[j] = (old + 1) % 6
            elif j in (2,3,7):
                changed[j] = not old
            elif j == 5:
                key = next(iter(old))
                changed[j][key] = 999
            elif j == 6:
                changed[j] = "disagreement" if old == "accepted" else "accepted"
            else:
                changed[j] = "different"
            damaged = rows.copy()
            damaged[i] = changed
            try:
                v["validate"](damaged, fixed)
            except ValueError:
                count += 1
            else:
                raise ValueError((i,j))
print("Rejected", count, "altered CSV/summary observations.")
