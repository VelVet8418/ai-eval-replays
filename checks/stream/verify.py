"""Check all saved observations using the Python standard library."""
from pathlib import Path
import hashlib
import json
import itertools

HERE = Path(__file__).resolve().parent
DIGEST = "361076a309d6a11e1729a86683bd2e01dd48ad97d844958c0300ef971fbd1153"
KEYS = ("base","279","286","combined")


def validate(path):
    dataset = json.loads(path.read_bytes())
    cases = set(itertools.product((0,2), ("fixed","auto"), ("abc","数据🧪"),range(4),range(8),range(1,4)))
    passed = {key:set() for key in KEYS}
    rejected = {key:set() for key in KEYS}
    hidden = 0
    assert len(dataset["rows"])==len(cases)==768
    for row in dataset["rows"]:
        case = tuple(row[x] for x in ["index","view","text","role_mask","score_mask","prefix"])
        cases.remove(case)
        roles,scores,n = case[3:]
        count = sum((scores >> i) & 1 for i in range(n))
        assert row["expected_tokens"]==count
        for key in KEYS:
            visible = key in ("286","combined") or n==1 or bool(roles & (1 << (n-2)))
            raw = count if key in ("279","combined") else 0
            assert row[key]==[visible,visible,raw if visible else 0,raw]
            if visible and raw==count:
                passed[key].add(case)
            else:
                rejected[key].add(case[:-1])
        hidden += row["279"][3]>0 and row["279"][2]==0
    assert not cases and hidden==208
    summary = {k:dict(prefixes=len(passed[k]),final=sum(c[-1]==3 for c in passed[k]),streams=256-len(rejected[k]))
               for k in KEYS}
    assert dataset["summary"]==summary
    print(path.name,summary,"#279 hidden scored prefixes",hidden)
    return dataset["rows"]


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    win=HERE/"windows.json"
    assert hashlib.sha256(win.read_bytes()).hexdigest()==DIGEST
    rows=validate(win)
    local=HERE/"results.json"
    if local.is_file():
        assert validate(local)==rows
        print("Local replay matches all 768 observations.")
    else:
        print("Saved observations only. Run run.py to execute the SDK.")
