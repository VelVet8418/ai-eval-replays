"""Run inside a gbench checkout or installation. No requests or model calls."""
import argparse, contextlib, io, json, sys, tempfile
from pathlib import Path
from unittest.mock import patch


def sample(root, suite, model, fmt, i, count):
    from gbench.runners.evals import eval_result_filename
    data = dict(benchmark_type="eval", eval_name=suite, model_name="test/"+model,
                model_short=model, format=fmt, total_questions=1, status="success",
                sample_traces=[dict(sample_key=f"question-{i}",global_idx=i-1,
                                    is_correct=(suite=="gsm8k"),category="math")],
                accuracy=100.0 if suite=="gsm8k" else 0.0, correct_answers=int(suite=="gsm8k"))
    if count>1:
        data.update(shard=f"{i}/{count}",shard_index=i,shard_count=count,shard_applied=True)
    folder=root/f"run-{suite}-{model}-{fmt}-{i}"
    folder.mkdir(parents=True,exist_ok=True)
    name=eval_result_filename(suite,model,fmt,shard=data)
    (folder/name).write_text(json.dumps(data),encoding="utf-8")
    (folder/"metadata.json").write_text(json.dumps({"models":[model],"gbench":{"commit":"same"}}),encoding="utf-8")
    return folder,name


def measure(root, count, kind, dry=False):
    from gbench import cli
    groups={"collision":[("gsm8k","base_m","hf"),("gsm8k_base","m","hf")],
            "models":[("gsm8k","a","hf"),("gsm8k","b","hf")],
            "formats":[("gsm8k","a","hf"),("gsm8k","a","remote-endpoint")],
            "control":[("gsm8k","base_m","hf"),("gsm8k_base","z","hf")]}[kind]
    ins=[sample(root,*group,i,count) for group in groups for i in range(1,count+1)]
    dest=root/"out"
    args=["gbench","--merge",*[str(x[0]) for x in ins],"--results-dir",str(dest)]
    if dry:args.append("--dry-run")
    buf=io.StringIO()
    with patch.object(sys,"argv",args),contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf):
        code=cli.main()
    text=buf.getvalue()
    files=sorted(dest.rglob("eval_*.json")) if dest.exists() else []
    actual=[]
    for f in files:
        d=json.loads(f.read_bytes())
        actual.append([d["eval_name"],d["model_short"],d["format"],d["accuracy"]])
    summaries=[json.loads(f.read_bytes()) for f in dest.rglob("summary.json")]
    indexes=[json.loads(f.read_bytes()) for f in dest.rglob("metadata.json")]
    data=dict(kind=kind,shards=count,dry_run=dry,inputs=[x[1] for x in ins],expected_results=len(groups),
              cli_exit=code,dir_created=dest.exists(),cli_listed=sum(line.strip().startswith("- eval_") for line in text.splitlines()),
              result_files=[f.name for f in files],contents=actual,
              summary_total=[s["total_configurations"] for s in summaries],
              metadata_sources=sum(json.dumps(m["suites"]).count("eval_") for m in indexes))
    return data


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    opts=parser.parse_args()
    rows=[]
    with tempfile.TemporaryDirectory() as t:
        for count in (1,2):
            for k in ("collision","control","models","formats"):
                for dry in (True,False):
                    rows.append(measure(Path(t)/str(len(rows)),count,k,dry))
    for r in rows:
        print(r["shards"],r["kind"],r["dry_run"],r["cli_exit"],r["cli_listed"],len(r["contents"]),r["metadata_sources"])
    opts.out.write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8",newline="\n")


if __name__=="__main__":main()
