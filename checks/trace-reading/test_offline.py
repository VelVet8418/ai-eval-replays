"""Ensure scoring checks reject modified records independently of input digests."""
import copy
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
v = runpy.run_path(str(HERE/"verify.py"))
design = runpy.run_path(str(HERE/"design.py"))["design"]


def reject(doc, edits, check):
    check(doc)
    for path, value in edits:
        edited = copy.deepcopy(doc)
        item = edited
        for k in path[:-1]:
            item = item[k]
        item[path[-1]] = value
        try:
            check(edited)
        except ValueError:
            continue
        raise ValueError("missed alteration " + repr(path))
    return len(edits)


n = reject(json.loads(v["read"]("pilot.json")), [
    (["plan","system"], "different instruction"),
    (["max_tokens"], 32),
    (["plan","examples",1,"total"], 0),
    (["plan","examples",1,"accuracy"], 50),
    (["plan","batches",0,"indices",0], 4),
    (["plan","batches",0,"arm"], "counted"),
    (["responses",1,"characters"], -1),
    (["responses",3,"id"], "other"),
    (["responses",3,"status"], 500),
    (["responses",2,"tokens"], 0),
    (["responses",3,"finish"], "length"),
], v["pilot"])
for cap in (32,256):
    data = json.loads(v["read"](f"cap-{cap}.json"))
    i = next(i for i,r in enumerate(data["responses"]) if r["label"] is not None)
    n += reject(data, [
        (["plan_sha256"], "wrong"),
        (["max_tokens"], 10),
        (["responses",i,"id"], "different"),
        (["responses",i,"model"], "different"),
        (["responses",i,"status"], 500),
        (["responses",i,"characters"], 2),
        (["responses",i,"tokens"], -1),
        (["responses",i,"finish"], "length"),
        (["responses",i,"label"], None),
        (["responses",i,"label"], "C" if data["responses"][i]["label"] == "M" else "M"),
        (["responses"], data["responses"][:-1]),
    ], lambda record: v["single"](record, design(), cap))
print(f"Rejected {n} altered reading records.")
