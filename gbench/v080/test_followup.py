"""Change one outcome at a time without consulting the edited record's digest."""
from copy import deepcopy
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent
edges = runpy.run_path(str(HERE / "edges.py"))
tests = runpy.run_path(str(HERE / "regressions.py"))


def reject(run, *args, **kwargs):
    try:
        run(*args, **kwargs)
    except ValueError:
        return 1
    raise RuntimeError("altered observation accepted")


def main():
    total = 0
    for prefix in ("before", "after"):
        changed = prefix == "after"
        doc = edges["read"](prefix + "-edge")
        edges["controls"](doc["controls"], changed)
        for label in ("declared", "text", "lowered", "absent", "custom"):
            trial = dict(doc["controls"], **{label:None})
            total += reject(edges["controls"], trial, changed)
        for word in ("01010", "0X101","1010XX1", "000X0X", "10X011", "XXXXXX"):
            original = next(c for c in doc["cases"] if c[2] == word)
            edges["row"](original, *original[:3], changed)
            for column in range(len(original[3])):
                trial = deepcopy(original)
                trial[3][column] = -1
                total += reject(edges["row"], trial, *original[:3], changed)
            for position in range(len(word)):
                trial = deepcopy(original)
                trial[4][position] = None
                total += reject(edges["row"], trial, *original[:3], changed)
    doc = tests["read"]()
    tests["verify"](doc, hashes=False)
    for host, jobs in doc["runs"].items():
        for key, job in jobs.items():
            trial = deepcopy(doc)
            record = trial["runs"][host][key]
            values = record["outcomes"]
            i = next(k for k,v in enumerate(values) if v != ".")
            record["outcomes"] = values[:i] + ("F" if values[i] == "P" else "P") + values[i + 1:]
            record["exit"] = int("F" in record["outcomes"])
            total += reject(tests["verify"], trial, hashes=False)
    for key in ("245", "246", "247"):
        for attr in ("sha256", "paths", "revision", "checks"):
            trial = deepcopy(doc)
            trial["proposals"][key][attr] = None
            total += reject(tests["verify"], trial, hashes=False)
    print(total, "follow-up controls rejected.")


if __name__ == "__main__":
    main()
