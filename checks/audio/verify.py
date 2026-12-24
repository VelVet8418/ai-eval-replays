"""Validate the complete fixture matrix and all recorded observations offline."""
from pathlib import Path
import hashlib
import json
import itertools

ROOT=Path(__file__).resolve().parent
DIGEST="88e19a3f41be54c6db6719dfedd30aaf89ec30f1a5d7226269da4e6eb77199ec"


def check(path):
    data=json.loads(path.read_bytes())
    assert data["env"]["google_genai"]=="3.2.0"
    rows=data["rows"]
    patterns=[(1,"one")]+[(n,mode)for n in (2,4,8)for mode in ("one","split")]
    cases=set(itertools.product(patterns,(2,960),("audio","mixed","transcript"),
                                ("normal","before_read","after_one"),(False,True)))
    assert len(rows)==len(cases)==252
    keys=("main","head","reference")
    for r in rows:
        n,group,size,kind,stop,follow=(r[k] for k in ("parts","group","size","kind","stop","follow"))
        cases.remove(((n,group),size,kind,stop,follow))
        total=n*size
        target=(total if stop=="normal" else 0)+2*int(follow)
        for k in keys:
            items=n if group=="split" or k=="reference" else 1
            read=total//items if stop=="after_one" else 0
            final=0 if k=="main" else target
            expected=dict(entries=items,dequeued=read,final_bytes=final,queue_matches=final==target,
                          text=False,transcript=(kind=="transcript" and k=="reference"))
            if stop!="normal":
                expected["pending_on_interrupt"]=total-read if k=="main" else 0
            assert r[k]==expected,(r,k,expected)
    assert not cases
    print(path.name,"final queue matches",{k:sum(r[k]["queue_matches"] for r in rows)for k in keys})
    matched=[r for r in rows if r["stop"]=="after_one" and r["group"]=="one" and r["parts"]>1]
    assert len(matched)==36 and all(r["head"]["dequeued"]==r["parts"]*r["reference"]["dequeued"] for r in matched)
    print("36 multipart first reads handed off 2x, 4x or 8x as many bytes.")
    return rows


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    win=ROOT/"windows.json"
    assert hashlib.sha256(win.read_bytes()).hexdigest()==DIGEST
    stored=check(win)
    replay=ROOT/"results.json"
    if replay.exists():
        assert check(replay)==stored
        print("Local run matches all 252 stored traces.")
    else:
        print("Saved traces only. Run run.py for a local execution.")
