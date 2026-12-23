"""Direct package import and real full_config.yaml. Run each variant in a fresh interpreter."""
import argparse
from collections import Counter
import hashlib
import json
import logging
from pathlib import Path
import sys
from unittest.mock import patch

INPUTS = {
    "base": "9dfe94cfad934e9e403524a80b105fbb4c1ebeb3c461b8b4312bb877e7418841",
    "candidate": "a95ade6cc07132d18cfbf42cf14c46aee3129b54776d6502de40424dfbbd5aa7",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_inputs(root, version):
    files = [*root.glob("src/glmv_reward/**/*.py"), root/"configs/full_config.yaml"]
    entries = sorted((p.relative_to(root).as_posix(),sha(p.read_bytes())) for p in files)
    assert len(entries)==53
    assert sha("".join(f"{p} {h}\n" for p,h in entries).encode())==INPUTS[version]


def offline(event,args):
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen"}:
        raise RuntimeError("Offline comparison only")


def wrap(value, note=""):
    return f"<think>{note}</think><answer><|begin_of_box|>{value}<|end_of_box|></answer>"


def native(root, version):
    check_inputs(root,version)
    sys.addaudithook(offline)
    sys.path.insert(0,str(root/"src"))
    from glmv_reward import RewardSystem
    from glmv_reward.verifiers import geoquest_verifier as module
    assert Path(module.__file__).resolve()==root/"src/glmv_reward/verifiers/geoquest_verifier.py"
    system=RewardSystem.from_yaml(root/"configs/full_config.yaml")
    geo=system.get_verifier_from_datasource("geoguess")
    assert type(geo) is module.GeoQuestVerifier
    assert geo is system.get_verifier_from_datasource("geoguess")
    assert type(system.language_mix_verifier).__name__=="LanguageMixVerifier"
    prompt=geo.llm_judge_prompt_template
    assert sha(prompt.encode())=="97f7da432c155a9ccb87c8316a07630e2a6bab624630f12c055198c10a9a639e"
    fields=dict(place_name="Juniper Gallery",address="Example City, North District")
    gold=json.dumps(fields)
    scores={"Juniper Gallery":1.0,"Example City":0.5,"Other Museum":0.0,"A"*50:0.25}
    expected={prompt.replace("{place_name}",fields["place_name"]).replace("{address}",fields["address"]).replace(
        "{predict}",v):score for v,score in scores.items()}
    assert len(expected)==4
    calls=[]
    def local(text,*args,**kwargs):
        calls.append(text)
        return json.dumps({"score":expected[text]})
    fixed=version=="candidate"
    regular=[*scores,"B"*51]
    mixed="\n\n"+"这是一个合成地点的简短描述。"*9+"\n\n"+"The synthetic location lies inside this quiet district. "*35+"\n\n"
    answers=[wrap(v) for v in regular]+[wrap(regular[0],mixed)]
    mix=[system.language_mix_verifier.judge(x,gold) for x in answers]
    assert mix==[1]*5+[0]
    assert all(system.check_answer_format(x) for x in answers)
    with patch.object(module,"post_query_llm",local):
        direct=[]
        for value in regular:
            try:
                direct.append(geo.judge(value,gold))
            except ValueError as e:
                assert "Template missing required placeholders" in str(e)
                direct.append("ValueError")
        assert direct==([*scores.values(),0.0] if fixed else ["ValueError"]*4+[0.0])
        assert Counter(calls)==Counter(list(expected) if fixed else [])
        calls.clear()
        rewards,preds,refs=system.get_reward(
            ["Name the place."]*6, answers,[wrap(gold)]*6,datasources=["geoguess"]*6,
            return_extracted_answers=True)
        assert preds==regular+[None] and refs==[gold]*5+[None]
        assert rewards==([*scores.values(),0.0,0.0] if fixed else [0.0]*6)
        assert Counter(calls)==Counter(list(expected) if fixed else [])
        batch_calls=len(calls)
        calls.clear()
        # Same control answer without the leading mixed-language paragraphs.
        again=system.get_reward("Name the place.",answers[0],wrap(gold),datasources="geoguess")
        assert again==[float(fixed)] and len(calls)==int(fixed)
        calls.clear()
        exact=[wrap("blue"),wrap("circle")]
        vqa=system.get_reward(["Color?", "Shape?"],exact,exact.copy(),datasources=["vqa"]*2)
        assert vqa==[1.0,1.0] and not calls
    return dict(version=version,source_sha256=INPUTS[version],direct=direct,language_mix_pass=mix,
                batch=rewards,batch_calls=batch_calls,repeat=again,vqa_exact=vqa)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("version",choices=INPUTS)
    args=parser.parse_args()
    logging.disable(logging.CRITICAL)
    print(json.dumps(native(args.root.resolve(),args.version),indent=2))
