"""Exercise decoded records directly so a regenerated file manifest cannot hide a bad grade."""
from copy import deepcopy
from pathlib import Path
import runpy


audit = runpy.run_path(str(Path(__file__).resolve().with_name("verify.py")))
doc = audit["records"]()
audit["verify"](doc)
count = 0


def refuse(fn, *args):
    global count
    try:
        audit[fn](*args)
    except ValueError:
        count += 1
    else:
        raise AssertionError((fn, args[0]))


for arm, original in doc.items():
    for key, item in original["examples"].items():
        row = deepcopy(item)
        for values in [*row["single"], row["prohibited"], row["required"]]:
            for i in range(len(values)):
                values[i] ^= 1
                refuse("matrix", arm, key, row)
                values[i] ^= 1
        row["matched"] = not item["matched"]
        refuse("matrix", arm, key, row)
    marks = deepcopy(original["marks"])
    for entry in marks:
        bits = entry[2]
        for i, bit in enumerate(bits):
            entry[2] = bits[:i] + ("1" if bit == "0" else "0") + bits[i + 1:]
            refuse("marks", arm, marks)
        entry[2] = bits
    base = original["corpus"]
    for pos in (0, 4000, 8000, 16309):
        v = list(base["decisions"])
        v[pos] = str(1 - int(v[pos]))
        refuse("corpus", arm, {**base, "decisions": "".join(v)})
    if arm != "control":
        v = list(base["decisions"])
        i, j = v.index("0"), v.index("1")
        v[i], v[j] = v[j], v[i]
        refuse("corpus", arm, {**base, "decisions": "".join(v)})
audit["verify"](doc)
print(count, "altered voice grading observations rejected after decoding, including two count-preserving swaps.")
