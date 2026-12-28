"""Alter host-independent results in memory and bypass the file digests."""

from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import load, verify

data = load()
verify(data)
changes = []
for k, trial in data["tasks"].items():
    for n, rows in trial["permutations"].items():
        for which in range(3):
            changes.append((("tasks", k, "permutations", n, 0, which), [False, 0.0]))
    for metric in trial["registered"]:
        changes.append((("tasks", k, "registered", metric, 0), -1))
for k, trial in data["spans"].items():
    for i in range(0, 900, 30):
        changes.append((("spans", k, "f1", i), -1.0))
        changes.append((("spans", k, "em"), trial["em"][:i] + "X" + trial["em"][i + 1 :]))
for k, results in data["indent"].items():
    for i in range(0, len(results), 81):
        changes.append((("indent", k), results[:i] + "X" + results[i + 1 :]))
for path, damage in changes:
    item = deepcopy(data)
    target = item
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = damage
    try:
        verify(item)
    except ValueError:
        continue
    raise RuntimeError(path)
print(len(changes), "altered LightEval records rejected.")


def validation_controls():
    import validation_check as val

    rec = val.read()
    val.verify(rec)
    total = 0

    def reject(obj, k, damage):
        original = obj[k]
        obj[k] = damage
        try:
            val.verify(rec)
        except ValueError:
            return 1
        finally:
            obj[k] = original
        raise RuntimeError(k)

    for table in rec["cases"].values():
        for row in table.values():
            for field in ("n", "em", "perfect_f1", "sum_f1_x100", "sequence"):
                total += reject(row, field, "-" if field == "sequence" else -1)
    for table in rec["contrasts"].values():
        for row in table.values():
            for key in row:
                total += reject(row, key, row[key] + 1)
    total += reject(rec, "projection", "0" * 64)
    for key in rec["groups"]:
        total += reject(rec["groups"], key, 0)
    print(total, "altered validation records rejected.")


validation_controls()
sys.path.insert(0, str(Path(__file__).resolve().parent / "titles"))
import test_titles

test_titles.run()
