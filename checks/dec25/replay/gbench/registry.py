"""Find ambiguous names using installed suite names and the actual filename builder."""
import json, sys, itertools, collections
from pathlib import Path
from gbench.runners.eval_suites import SUITES
from gbench.runners.evals import eval_result_filename
from gbench.core.models import ModelFormat,_hf_id_to_short_name

def study():
    names=sorted(SUITES)
    matches=[]
    for a,b in itertools.permutations(names,2):
        if not b.startswith(a+"_"): continue
        m1=_hf_id_to_short_name("org/"+b[len(a)+1:]+"_m")
        m2=_hf_id_to_short_name("org/m")
        results={}
        for fmt in (ModelFormat.HF.value,ModelFormat.REMOTE.value):
            p=eval_result_filename(a,m1,fmt)
            assert p==eval_result_filename(b,m2,fmt)
            results[fmt]=p
        matches.append(dict(suites=[a,b],models=[m1,m2],outputs=results))
    return dict(n=len(names),prefix_pairs=matches,names=names)

if __name__=="__main__":
    doc=study()
    Path(sys.argv[1]).write_text(json.dumps(doc,indent=1)+"\n",encoding="utf8")
    print(doc["n"],len(doc["prefix_pairs"]),[r["suites"] for r in doc["prefix_pairs"]][:14])
