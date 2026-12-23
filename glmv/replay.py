"""Replay GLM-V's GeoQuest template and reward path without a model or network."""
import argparse
import ast
from collections import Counter
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
REV = "e584620b056a03545f3038cb7e7f8d83fc67fc14"
TEMPLATE_SHA = "97f7da432c155a9ccb87c8316a07630e2a6bab624630f12c055198c10a9a639e"
KEY = "geoquesteoquest_verifier_config"
FIELDS = ("predict", "place_name", "address")


def read_sources(repo):
    sources = {}
    for path, expected in json.loads((HERE/"hashes.json").read_bytes()).items():
        data = subprocess.check_output(["git", "-C", repo, "cat-file", "blob", f"{REV}:glmv_reward/{path}"],
                                       env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""))
        assert hashlib.sha256(data).hexdigest() == expected, path
        sources[Path(path).stem] = data.decode("utf8")
    return sources


def template(yaml):
    # Read just one literal block of the exact pinned file. A full YAML parse
    # of the same mapping must produce the independently recorded digest.
    assert f'  geoguess: "{KEY}"' in yaml
    section = yaml.split(f"\n    {KEY}:\n",1)[1].split("\n    mmsi_verifier_config:",1)[0]
    assert 'verifier_type: "geoquest"' in section
    lines = section.split("        llm_judge_prompt_template: |\n",1)[1].splitlines()
    assert all(not s or s.startswith(" "*12) for s in lines)
    text = "\n".join(s[12:] for s in lines).rstrip("\n") + "\n"
    assert hashlib.sha256(text.encode()).hexdigest() == TEMPLATE_SHA
    assert sorted(re.findall(r"\{(\w+)\}",text)) == sorted(FIELDS)
    return text


def load(src, name, **bindings):
    # Keep the original classes, methods and standard-library imports.
    tree = ast.parse(src)
    tree.body = [n for n in tree.body if not (
        isinstance(n,ast.ImportFrom) and (n.level or n.module.startswith("glmv_reward"))
        or isinstance(n,ast.Import) and n.names[0].name=="msgspec")]
    scope = dict(__name__=name, **bindings)
    exec(compile(tree,name,"exec"),scope)
    return scope


def proposed(src):
    old = '("{question}", "{predict}", "{label}")'
    assert src.count(old)==1 and src.count("Template missing required placeholders: {question}, {predict}, {label}")==1
    return src.replace(old,'("{predict}", "{place_name}", "{address}")').replace(
        "Template missing required placeholders: {question}, {predict}, {label}",
        "Template missing required placeholders: {predict}, {place_name}, {address}")


def build(sources, prompt, reply, changed):
    log = SimpleNamespace(info=lambda *args:None, warning=lambda *args:None)
    util = load(sources["text"],"text")
    ensure = load(sources["misc"],"misc")["ensure_list"]
    base = load(sources["_base_verifier"],"base")["Verifier"]
    code = sources["geoquest_verifier"]
    verifier = load(proposed(code) if changed else code,"geoquest",Verifier=base,
                    get_logger=lambda name:log,ensure_list=ensure,post_query_llm=reply,
                    find_boxed_content=util["find_boxed_content"],protect_template=util["protect_template"])
    geo = verifier["GeoQuestVerifier"]("", "offline", prompt)
    config = SimpleNamespace(reward_log_dir=None, enable_mix_verifier=False,
                             datasource_reward_config_mapping={"geoguess":KEY},reward_configs={KEY:geo})
    system = load(sources["reward_system"],"reward",Verifier=base,VerifierConfig=object,
                  ensure_list=ensure,get_logger=lambda name:log,RewardSystemConfig=object,
                  msgspec=SimpleNamespace(convert=lambda obj,cls:obj),load_yaml=lambda path:config,
                  get_verifier_from_config=lambda obj,source:obj)
    return geo,system["RewardSystem"]("offline")


def wrap(value):
    return "<think></think><answer><|begin_of_box|>"+value+"<|end_of_box|></answer>"


def replay(sources):
    prompt = template(sources["full_config"])
    ref = dict(place_name="Juniper Gallery", address="Example City, North District")
    gold = json.dumps(ref)
    # These are returned scores, never inferred judgments about geography.
    scores = {"Juniper Gallery":1.0, "Example City":0.5, "Other Museum":0.0, "A"*50:0.25}
    predictions = [*scores, "B"*51]
    events = []
    def fake(text,*args,**kwargs):
        events.append(text)
        return json.dumps({"score": expected_prompts[text]})

    # Literal substitution is independent of protect_template and str.format.
    expected_prompts = {}
    by_answer = {}
    for value,score in scores.items():
        text = prompt.replace("{predict}",value).replace("{place_name}",ref["place_name"]).replace("{address}",ref["address"])
        expected_prompts[text] = score
        by_answer[value] = text
    assert len(expected_prompts)==len(scores)
    rows = []
    for changed in (False,True):
        geo,system = build(sources,prompt,fake,changed)
        direct = []
        for value in predictions:
            try:
                result = geo.judge(value,gold)
            except ValueError as exc:
                assert "Template missing required placeholders" in str(exc)
                result = "ValueError"
            direct.append(result)
        assert direct == ([*scores.values(),0.0] if changed else ["ValueError"]*4+[0.0])
        assert Counter(events) == Counter(list(expected_prompts) if changed else [])
        events.clear()
        batch,answers,refs = system.get_reward(["Name the place."]*5,list(map(wrap,predictions)),
            [wrap(gold)]*5,datasources=["geoguess"]*5,return_extracted_answers=True)
        assert answers==predictions and refs==[gold]*5
        assert batch == ([*scores.values(),0.0] if changed else [0.0]*5)
        assert Counter(events) == Counter(list(expected_prompts) if changed else [])
        for i, name in enumerate(("full","partial","zero","length_50","length_51")):
            rows.append(dict(version="probe" if changed else "base",case=name,length=len(predictions[i]),
                             scripted=scores.get(predictions[i],""),direct=direct[i],batch=batch[i],
                             batch_calls=events.count(by_answer.get(predictions[i]))))
        events.clear()
    for field in FIELDS:
        broken = prompt.replace("{"+field+"}","")
        geo,_ = build(sources,broken,fake,True)
        try:
            geo.judge("Example City",ref)
        except ValueError as exc:
            assert "Template missing required placeholders" in str(exc)
        else:
            raise AssertionError(field)
        assert not events
    return rows


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("repo",type=Path)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    rows=replay(read_sources(args.repo))
    stream=io.StringIO()
    writer=csv.DictWriter(stream,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if args.check:
        assert stream.getvalue()==(HERE/"cases.csv").read_text(encoding="utf8")
        print("Matched five paired fixtures and three missing-field controls.")
    else:
        print(stream.getvalue(),end="")


if __name__=="__main__":
    main()
