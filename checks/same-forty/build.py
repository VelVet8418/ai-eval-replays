"""Build an offline bilingual replay from independently checked comparison reports."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def text(name):
    return (HERE/name).read_text("utf8")


def project():
    code = runpy.run_path(str(HERE/"verify.py"))
    doc = code["load"](HERE/"observations.json")
    before, after = code["verify"](doc)
    focal, neighbors, records = [], [], []
    def entry(table, fields):
        try:
            return table.index(fields)
        except ValueError:
            table.append(fields)
            return len(table)-1
    for key,(old,_),(new,strict) in zip(code["scenarios"](),before,after):
        x, y = old["focus"], old.get("peer")
        i = entry(focal, [x["score_a"],x["score_b"],x["ci95"],x["p_value"],x["p_holm"],
                          strict,x["verdict"],new["focus"]["verdict"]])
        if y:
            q = y["scored_only"] if y["questions_not_fully_scored"] else y
            j = entry(neighbors,[y["score_a"],y["score_b"],y["unscored_a"],y["unscored_b"],
                                 y["p_value"],y["p_holm"],q["p_value"] if q else None,
                                 40-y["questions_not_fully_scored"],y["verdict"]])
        else:
            j = None
        records.append([*key,i,j])
    return dict(revision=doc["revision"],runs=[[r["platform"],r["python"]] for r in doc["runs"]],
                source=sha256((HERE/"observations.json").read_bytes()).hexdigest(),
                focus=focal,peers=neighbors,cases=records)


def build():
    payload = json.dumps(project(),
                         sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    if "<" in payload or ">" in payload:
        raise ValueError("Unexpected data markup")
    page = text("template.html")
    script = text("labels.js") + "\n" + text("replay.js")
    signature = b64encode(sha256(script.encode()).digest()).decode()
    for marker, value in [("REPLAY_CSS",text("style.css")+"\n"+text("responsive.css")),("REPLAY_JSON",payload),
                          ("SCRIPT_SIGNATURE",signature),("REPLAY_CODE",script)]:
        if page.count(marker)!=1:
            raise ValueError(marker)
        page = page.replace(marker,value)
    return page.encode("utf8")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    result = build()
    target = HERE/"index.html"
    if args.check:
        if result != target.read_bytes():
            raise SystemExit("index.html differs from the verified inputs")
    else:
        target.write_bytes(result)
    print("Offline replay",len(result),"bytes",sha256(result).hexdigest())
