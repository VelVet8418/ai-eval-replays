"""Negative controls for post-merge receipts, including coordinated edits on both hosts."""
from copy import deepcopy
from pathlib import Path
from runpy import run_path


def main():
    module = run_path(str(Path(__file__).with_name("verify.py")))
    verify = module["verify"]
    doc = module["read"](module["HERE"] / "evidence.json")
    samples = module["reference"]()
    verify(doc, samples)
    tests = []

    def change(*edits):
        record = deepcopy(doc)
        rows = deepcopy(samples)
        for path, value in edits:
            root = {"record": record, "rows": rows}
            for key in path[:-1]:
                root = root[key]
            if value is None:
                del root[path[-1]]
            else:
                root[path[-1]] = value
        if (record, rows) == (doc, samples):
            raise AssertionError("inactive edit")
        try:
            verify(record, rows)
        except (ValueError, KeyError) as exc:
            tests.append(str(exc))
        else:
            raise AssertionError("missed an edit: " + str(edits))

    for n in ("217", "218"):
        root = ["record", "merges", n]
        pr = doc["merges"][n]
        change((root + ["author"], "another-author"))
        change((root + ["parent"], pr["head"]))
        change((root + ["approved"], []))
        change((root + ["workflows", 0, "conclusion"], "cancelled"))
        change((root + ["unit_jobs", "pytest-windows", "conclusion"], "skipped"))
        change((root + ["unit_jobs", "pytest-macos", "url"], pr["pr"]))
        name = next(iter(pr["files"]))
        change((root + ["files", name, "merge"], pr["files"][name]["parent"]))
        change((root + ["files", name, "later"], "0" * 40))
    change((["record", "revisions", "main", "commit"], "1" * 40))
    change((["record", "drivers", "probe.py"], "0" * 64))
    change((["record", "pytest", "Linux"], None))
    for host, runs in doc["pytest"].items():
        root = ["record", "pytest", host]
        change((root + ["main-earlier", "exit"], 1))
        change((root + ["main-paths", "versions", "pytest"], "0"))
        change((root + ["main-merge", "skips"], {"case": "skipped"}))
        change((root + ["main-paths", "cases", next(iter(runs["main-paths"]["cases"]))], None))
        change((["record", "synthetic", host, "main-probe", "canonical_sha256"], "a" * 64))
        change((["record", "synthetic", host, "before217-matrix", "rows"], 119))
    baseline = ["record", "pytest", "Windows", "before218-paths"]
    failed = next(k for k, v in doc["pytest"]["Windows"]["before218-paths"]["cases"].items()
                  if v == "failed")
    change((baseline + ["cases", failed], "passed"))
    change((baseline + ["exit"], 0))
    roots = [["record", "pytest", host] for host in doc["pytest"]]
    change(*[(root + ["main-earlier", "selection"], ["unrelated"]) for root in roots])
    same = next(iter(doc["pytest"]["Linux"]["main-merge"]["cases"]))
    old = next(iter(doc["pytest"]["Linux"]["main-earlier"]["cases"]))
    for new in [same, old + "_renamed"]:
        change(*[(root + ["main-earlier", "cases", key], value) for root in roots
                 for key, value in [(old, None), (new, "passed")]])
    change(*[(["record", "synthetic", host, "main-matrix", "reference"], "matrix-before.json")
             for host in doc["pytest"]])
    for name, i, field, value in [
        ("matrix-before.json", 1, "files", 2), ("matrix-after.json", 0, "made", True),
        ("matrix-after.json", 1, "variant", "link"), ("matrix-after.json", 3, "byte_equal", False),
        ("before.json", 1, "cli_exit", 2), ("after.json", 0, "dir_created", True),
        ("after.json", 1, "shards", 2), ("after.json", 2, "inputs", ["unrelated.json"]),
    ]:
        change((["rows", name, i, field], value))
    print("Rejected %d altered records, including 4 paired edits across hosts." % len(tests))


if __name__ == "__main__":
    main()
