"""Exercise every registered prefix pair on the unsharded public merge path."""
from pathlib import Path
from collections import Counter
import sys, os, json, hashlib, tempfile, runpy
from gbench.merge import MergeError,merge_runs,union_runs
from gbench.runners.evals import eval_result_filename
from gbench.core.models import ModelFormat
here=Path(__file__).resolve().parent
study=runpy.run_path(str(here/"registry.py"))["study"]
sample=runpy.run_path(str(here/"probe.py"))["sample"]


def measure(root, suites, models, fmt, variant):
    a,b=suites
    m,n=models
    if variant=="distinct":n+="_ok"
    ins=[sample(root,s,model,fmt,1,1) for s,model in ((a,m),(b,n))]
    paths=[path for path,name in ins]
    hashes=[hashlib.sha256((p/name).read_bytes()).hexdigest() for p,name in ins]
    dest=root/"out"
    error=None
    try:
        if variant=="link":written=union_runs(paths,dest,link=True)
        else:written=merge_runs(paths,dest,dry_run=variant=="dry")
    except MergeError as e:
        error=str(e)
        assert ins[0][1] in error and a in error and b in error,error
        written=[]
    assert hashes==[hashlib.sha256((p/name).read_bytes()).hexdigest() for p,name in ins]
    files=sorted(dest.glob("eval_*.json"))
    identical=sorted(hashes)==sorted(hashlib.sha256(f.read_bytes()).hexdigest() for f in files)
    summary=json.loads((dest/"summary.json").read_bytes())["total_configurations"] if (dest/"summary.json").exists() else None
    return dict(pair=suites,models=[m,n],fmt=fmt,variant=variant,refused=bool(error),listed=len(written),
                unique=len(set(written)),files=len(files),summary=summary,made=dest.exists(),byte_equal=identical)


def main():
    doc=study()
    rows=[]
    with tempfile.TemporaryDirectory() as t:
        for item in doc["prefix_pairs"]:
            for fmt in item["outputs"]:
                for variant in ("dry","write","link","distinct"):
                    row=measure(Path(t)/str(len(rows)),item["suites"],item["models"],fmt,variant)
                    rows.append(row)
    print(Counter((x["variant"],x["refused"],x["listed"],x["files"],x["byte_equal"]) for x in rows))
    Path(sys.argv[1]).write_text(json.dumps(rows,indent=1)+"\n",encoding="utf8",newline="\n")
if __name__=="__main__":main()
