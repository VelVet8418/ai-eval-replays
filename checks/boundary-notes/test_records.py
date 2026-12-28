"""Make one wrong observation per check. Never write altered records."""
from pathlib import Path
import json
import runpy

ROOT = Path(__file__).resolve().parent
module = runpy.run_path(str(ROOT / "verify.py"))
checks = module["REPLAY"]
study = json.loads((ROOT / "measurements.json").read_bytes())


def reject(section, container, index, value):
    saved = container[index]
    try:
        container[index] = value
        checks[section](study[section])
    except ValueError:
        return 1
    finally:
        container[index] = saved
    raise AssertionError(f"Accepted an altered {section} record.")


def negatives():
    count = 0
    for item in study["coast"]["examples"]:
        count += reject("coast", item, "old", item["new"])
        count += reject("coast", item, "new", item["old"])
    for name in ("g1", "g2"):
        for row in study["louis"][name]:
            count += reject("louis", row, 2, row[2][:-1])
    for site in study["solar"]["sites"]:
        for group in site["traces"]["cases"].values():
            for i, value in enumerate(group["t"]):
                count += reject("solar", group["t"], i, None if value is not None else 0)
    for row in study["arrow"]["cases"]:
        count += reject("arrow", row, "mismatch_by_id", row["mismatch_by_id"] + 1)
    for row in study["arrow"]["paired"]:
        count += reject("arrow", row, "wrong", row["wrong"] + 1)
    for row in study["dates"]["examples"]:
        count += reject("dates", row, 4, row[2] + "T00:00:00")
    for row in study["nemeth"]["examples"]:
        count += reject("nemeth", row, 2, row[2] + "⠐")
    return count


if __name__ == "__main__":
    original = module["verify"](study)
    total = negatives()
    if module["verify"](study) != original or total != 1429:
        raise AssertionError("incomplete controls")
    print("1429 altered records rejected. The clean data still passes.")
