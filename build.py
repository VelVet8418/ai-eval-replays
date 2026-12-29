"""Build index.html from ten public studies. Python 3.10+, standard library only. Run from the repository root."""
import csv
import gzip
import json
import hashlib
import sys
from pathlib import Path

REV = "d6f1467773debabb65ce38eaf0ad8511ab88ebfc"
ROOT = Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
OUT = Path(sys.argv[2]) if len(sys.argv)>2 else Path("index.html")
URL = "https://github.com/VelVet8418/ai-eval-replays"


PINS = {
    "anthropic/examples.csv": "62750816b753e0543cea2cc6540699e4acfea3a623879461f80bbcc155163212",
    "anthropic/grid.csv": "541b59037f62c47cd12379fbd385277320e46f2b54e1beba4b9a763372fa0081",
    "anthropic/summary.csv": "dae920ea93dadb3fc83fc2dd43812d315f8e1b9cc4897072fcf9e90be947d1e4",
    "glmv/cases.csv": "8e99b66f58798aaa3a639cba8a273c509e2fb0c7343e63b1de192b5ad63f183f",
    "glmv/native-windows.json": "55c38600c1bea3506648fa64dc81924836574780c4ae2b23b880e76df6d075ae",
    "kimi/runs.csv": "148980c8d67ba40171a34e7c1f5da5357a0f6637f2d97224aff48a4d53cdebf5",
    "3fs/results.csv": "52924aa5817366d8860458608f7f86fa66efc911177c66e11a918ff62eeb71c3",
    "deepspec/cases.csv": "dd1eb07099680f100f057ea83c26b4247d87e13470b9ab1b871475b84edd5b52",
    "gbench/decisions.jsonl.gz": "2a07f671d2f0b2b450f14006cb7c5cacdcae91eea58ca792d769d5083faf9373",
    "gemini/cases.csv": "9246d810a701ecbb220b804b894b9c65aac16db96a8169e0ed1804481ce6015c",
    "mle/paired.csv": "9e90b114d90633078669ef3902eb93c76e76c2341f048008242a75d259d469f5",
    "deepinfer/grid.csv": "6e218b0c483a2586f526d6e2f06ea554789a335f358cbe04ede12e68facbe70e",
    "deepinfer/boundaries.csv": "9120c0c11c1c4f2117f8c68309e5644140c63ae79bdae56588b73173ba4b4237",
    "gpt-oss/rows.jsonl": "5fac7e12ab21798d03ae91698035fb63455834a271b2d6c87993b22b4612d1d5",
}


def pinned(name):
    raw = (ROOT / name).read_bytes()
    if not name.endswith(".gz"):
        raw = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != PINS[name]:
        raise ValueError("Unexpected version of " + name)
    return raw


def read(name):
    return list(csv.DictReader(pinned(name).decode("utf-8-sig").splitlines()))


fs = read("3fs/results.csv")
ds = read("deepspec/cases.csv")
gm = read("gemini/cases.csv")
ml = read("mle/paired.csv")
lines = gzip.decompress(pinned("gbench/decisions.jsonl.gz")).splitlines()
assert (len(fs),len(ds),len(gm),len(ml),len(lines)) == (32,96,34,42,19008)
gb = [[n,json.loads(lines[n-1])] for n in (23,811,21,19,20,1,793,41,667,775)]
assert all(r["variant"] == ("base" if i%2==0 else "patched") for i,r in enumerate(fs))
assert [ds[i]["version"] for i in range(0,96,24)] == ["base","100","101","combined"]
records = [list(zip(fs[::2],fs[1::2])),list(zip(*(ds[i:i+24] for i in range(0,96,24)))),gb,gm,ml]
grid, boundaries = read("deepinfer/grid.csv"), read("deepinfer/boundaries.csv")
reports = [json.loads(line) for line in pinned("gpt-oss/rows.jsonl").splitlines()]
assert (len(grid),len(boundaries),len(reports)) == (32,18,34)
runs = read("kimi/runs.csv")
assert len(runs) == 35
records.extend([grid+boundaries,reports,runs])


def geoquest_cases():
    rows = read("glmv/cases.csv")
    native = json.loads(pinned("glmv/native-windows.json"))
    names = ["full", "partial", "zero", "length_50", "length_51"]
    assert len(rows) == 2 * len(names)
    groups = [rows[:5], rows[5:]]
    pairs = []
    for index, (a, b) in enumerate(zip(*groups)):
        assert a["case"] == b["case"] == names[index]
        assert a["length"] == b["length"] and a["scripted"] == b["scripted"]
        eligible = int(a["length"]) <= 50
        assert bool(a["scripted"]) == eligible
        assert a["direct"] == ("ValueError" if eligible else "0.0")
        assert a["batch_calls"] == "0" and float(a["batch"]) == 0
        assert int(b["batch_calls"]) == int(eligible)
        assert b["batch"] == b["direct"] == (a["scripted"] or "0.0")
        pairs.append([a, b])
    # The native run appends one language control to the five CSV cases.
    mixed = []
    for group, version, key in zip(groups, ["base", "probe"], ["base", "candidate"]):
        run = native[key]
        assert all(r["version"] == version for r in group)
        assert run["direct"] == ["ValueError" if r["direct"] == "ValueError" else float(r["direct"]) for r in group]
        assert run["batch"] == [float(r["batch"]) for r in group] + [0.0]
        assert run["batch_calls"] == sum(int(r["batch_calls"]) for r in group)
        assert run["language_mix_pass"] == [1] * len(names) + [0]
        assert run["repeat"] == run["batch"][:1] and run["vqa_exact"] == [1, 1]
        mixed.append(dict(version=key, case="mixed", batch=run["batch"][-1],
                          language_mix_pass=run["language_mix_pass"][-1],
                          repeat=run["repeat"], vqa_exact=run["vqa_exact"]))
    return pairs + [mixed]


records.append(geoquest_cases())



def skills_examples():
    from collections import Counter
    from itertools import product
    from math import comb

    def scores(row):
        n = int(row["attempts_each"])
        v = tuple(int(row[k]) for k in ("positive_1", "positive_2", "negative_1", "negative_2"))
        passed = sum(2*c >= n if i < 2 else 2*c > n for i,c in enumerate(v))
        correct = sum(v)
        assert int(row["passed"]) == passed and int(row["correct"]) == correct
        assert row["candidate_queries"] == f"{passed}/4"
        assert row["candidate_attempts"] == row["original_test"] == f"{correct}/{4*n}"
        return v, (passed, correct)

    rows = read("anthropic/grid.csv")
    summary = read("anthropic/summary.csv")
    assert len(rows) == 1649 and [int(s["attempts_each"]) for s in summary] == [1,2,3,5]
    for s in summary:
        n = int(s["attempts_each"])
        subset = [scores(r) for r in rows if int(r["attempts_each"]) == n]
        assert sorted(v for v,_ in subset) == list(product(range(n+1), repeat=4))
        counts = Counter(t for _,t in subset)
        opposite = sum(x*y for (a,b),x in counts.items() for (c,d),y in counts.items() if a<c and b>d)
        both = sum(comb(w,2) for w in counts.values())
        ties = [sum(comb(w,2) for w in Counter(t[i] for _,t in subset).values())-both for i in (0,1)]
        pairs = comb(len(subset),2)
        same = pairs-opposite-both-sum(ties)
        assert [len(subset),pairs,same,opposite,*ties,both] == [
            int(s[k]) for k in ("vectors","pairs","same","opposite","queries_tie","attempts_tie","both_tie")]
    examples = read("anthropic/examples.csv")
    assert len(examples) == 8
    pairs = list(zip(examples[::2], examples[1::2]))
    for i,(a,b) in enumerate(pairs,1):
        assert int(a["pair"]) == int(b["pair"]) == i
        assert a["iteration"] == "A" and b["iteration"] == "B"
        assert a["attempts_each"] == b["attempts_each"] == "3"
        assert a["best"] == b["best"] == ("A" if scores(a)[1][0] >= scores(b)[1][0] else "B")
    return pairs, summary


skills, strata = skills_examples()
records.append(skills)

html = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>AI evaluation replays</title>
<style>
:root{--paper:#f6f6fa;--ink:#211e38;--sub:#54536a;--violet:#543bbe;--dark:#272047;--line:#dedce8;--mint:#9be1d0;--peach:#ffba91}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--paper);font:16px/1.52 "Segoe UI",Arial,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
button,select{font:inherit;color:inherit;cursor:pointer}button{background:none;border:0;padding:0}a{color:var(--violet);text-underline-offset:4px;text-decoration-thickness:1px}button:hover,a:hover{opacity:.8}button:focus-visible,a:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #9879ff;outline-offset:3px}
.wrap{width:min(1120px,92%);margin:auto}header{background:white;border-bottom:1px solid var(--line)}.brand,.top,.actions,nav,.legend,.picker,footer,.footlinks{display:flex;align-items:center}.top,footer{justify-content:space-between}.top{padding:20px 0 16px}.brand{font-size:21px;font-weight:700;letter-spacing:-.65px;gap:12px}.brand svg{width:34px;height:34px}.actions{gap:22px;font-size:14px}.actions button{padding:5px 13px;border:1px solid var(--line);border-radius:8px}.actions a{text-decoration:none;color:var(--sub)}nav{gap:clamp(12px,2.4vw,32px);flex-wrap:wrap}nav button{font-weight:600;color:var(--sub);font-size:15px;min-height:46px;border-bottom:3px solid transparent}nav [aria-pressed=true]{color:var(--violet);border-color:currentColor}
.intro{display:grid;grid-template-columns:1.12fr 1fr;gap:60px;align-items:center;padding:40px 0 32px}
h1,h2,p{margin:0}h1{font-size:clamp(40px,4.25vw,65px);letter-spacing:-.058em;line-height:1.04;text-wrap:balance}html:lang(zh) h1{font-size:clamp(34px,3.5vw,49px);line-height:1.2;letter-spacing:-.05em}
p{color:var(--sub)}#intro{font-size:17px;line-height:1.58}.panel{background:white;border:1px solid var(--line);border-radius:19px;overflow:hidden}
.board{background:var(--dark);color:white;padding:23px 30px 22px}.board h2{font-size:17px;letter-spacing:-.2px}.legend{align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.key{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:#efebff}.key span{display:flex;align-items:center;gap:6px}.dot{width:11px;height:11px;border-radius:3px;display:inline-block}
.bad{background:var(--peach)}.ok{background:var(--mint)}.stop{background:#cbc7ec}.grid{display:grid;grid-template-columns:108px repeat(14,minmax(0,1fr));gap:7px;margin-top:14px}.column{display:grid;grid-template-rows:23px 38px 38px;gap:6px;padding:4px;border-radius:9px;align-items:stretch;color:#d0c9eb;font-size:13px;min-width:0}
.column span,.column b{display:flex;align-items:center;justify-content:center}.column b{border-radius:5px;color:#24203d;font-size:16px}.column[aria-pressed=true]{box-shadow:0 0 0 2px white;background:#514574;color:white}.column:hover{background:#514574;opacity:1}.labels{padding-left:0}.labels span{justify-content:flex-start}.second{display:none}
#picker{padding:24px 30px 20px;gap:14px;justify-content:space-between;flex-wrap:wrap}.select{display:flex;gap:10px;align-items:center;max-width:100%;flex:1}.select label{font-size:14px;color:var(--sub);font-weight:600}.select select{min-width:0;width:min(390px,100%);padding:9px 10px;border:1px solid #c9c4db;border-radius:7px;background:white;font-size:15px;font-weight:600;text-overflow:ellipsis}
#switch{display:flex;flex-wrap:wrap;gap:8px}.step{display:flex;gap:5px;align-items:center}.step button,#switch button{padding:6px 13px;border-radius:7px;border:1px solid var(--line);font-weight:600;min-height:39px}#switch button{font-size:13px}#switch [aria-pressed=true]{background:var(--violet);color:white;border-color:var(--violet)}.step span{font-size:13px;min-width:60px;text-align:center;color:var(--sub)}
#view{padding:0 30px 24px}.context{color:var(--sub);font-size:14px;margin-bottom:17px}.values{display:grid;grid-template-columns:1fr 1fr;border-block:1px solid var(--line);padding:19px 0;gap:0}
.pair{display:grid;grid-template-columns:1fr auto;align-items:center;gap:4px 14px;min-width:0}.pair:first-child{padding-right:32px}.pair:last-child{padding-left:32px;border-left:1px solid var(--line)}.pair h2{font-size:15px;color:var(--sub);font-weight:500;grid-column:1/-1}.value{font-size:clamp(26px,3vw,40px);font-weight:650;letter-spacing:-1.2px;line-height:1.24;overflow-wrap:anywhere}.pair small{font-size:14px;color:var(--sub);grid-column:1/-1;overflow-wrap:anywhere}.artifact{display:flex;align-items:center;gap:9px;font-weight:600;font-size:15px}.artifact svg{width:34px;height:34px;flex-shrink:0}.alert{color:#a33f11}.pass{color:#106557}.neutral{color:var(--violet)}
.note{margin-top:19px;max-width:86ch;color:var(--ink)}.bottom{display:grid;grid-template-columns:1.4fr 1fr;gap:60px;padding:28px 0 32px}.bottom h2{font-size:16px;margin-bottom:7px}.bottom p,.footlinks,summary{font-size:14px}.footlinks{gap:10px 20px;flex-wrap:wrap}details{margin-top:10px}summary{cursor:pointer;color:var(--violet)}pre{margin:12px 0;padding:15px;border-radius:8px;background:white;font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere;max-height:350px;overflow:auto}footer{border-top:1px solid var(--line);padding:17px 0 25px;gap:22px;color:var(--sub);font-size:13px}footer a{white-space:nowrap}
@media(max-width:900px){.intro{gap:20px;grid-template-columns:1fr;padding:28px 0 23px}.grid{grid-template-columns:94px repeat(7,minmax(0,1fr));gap:8px}.second{display:grid}.column{grid-template-rows:20px 30px 30px}.pair:first-child{padding-right:16px}.pair:last-child{padding-left:16px}.bottom{gap:25px}.pair{grid-template-columns:1fr}.select{min-width:60%}.select label{white-space:nowrap}}
@media(max-width:660px){.wrap{width:92%}.top{padding:14px 0 9px}.brand{font-size:18px;gap:8px}.brand svg{width:28px}.actions{gap:0}.actions a{display:none}.actions button{padding:6px 9px}nav{gap:5px 16px}nav button{font-size:14px;min-height:38px}.intro{gap:13px}h1{font-size:38px}#intro{font-size:15px}.board{padding:18px 14px}.key{gap:5px 13px;font-size:12px}.grid{gap:5px 3px;grid-template-columns:72px repeat(7,minmax(0,1fr))}.column{padding:3px 2px;gap:4px;font-size:12px;grid-template-rows:20px 28px 28px}.column b{font-size:14px}.labels{font-size:12px}.panel{border-radius:13px}#picker{padding:16px 14px 12px;gap:9px}.select{flex-basis:100%}.select label{font-size:13px}.select select{font-size:14px;width:100%;flex:1}.step button{min-width:36px;padding:4px 9px}.step span{min-width:50px}.step{margin-left:auto}#view{padding:0 14px 17px}.pair:first-child{padding-right:9px}.pair:last-child{padding-left:12px}.pair h2,.artifact{font-size:13px}.artifact{gap:5px}.artifact svg{width:24px;height:24px}.values{padding:14px 0;align-items:start}.value{font-size:23px;letter-spacing:-.6px}.pair small{font-size:12px}.note{font-size:15px;margin-top:14px}.bottom{grid-template-columns:minmax(0,1fr);padding:20px 0;gap:18px}footer{flex-wrap:wrap;gap:8px}.context{font-size:13px;margin-bottom:13px}}
@media(max-width:400px){.grid{grid-template-columns:63px repeat(7,minmax(0,1fr))}.board{padding-inline:10px}.labels{font-size:11px}.value{font-size:21px}.key{gap:6px 10px}.key span{gap:4px}.artifact{flex-wrap:wrap}.pair{align-content:start}.intro h1{font-size:33px}}
@media(max-width:440px){nav{display:grid;grid-template-columns:repeat(3,1fr);gap:0 8px}nav button{min-height:36px;text-align:left}.select select{font-size:13px;padding:10px 5px}.intro{padding:21px 0 18px}}
#highlights{display:flex;gap:8px 10px;align-items:center;flex-wrap:wrap}
#highlights button{border:1px solid #695f92;border-radius:7px;padding:7px 12px;line-height:1.4;color:#eeeafb;font-size:14px}
#highlights button[aria-pressed=true]{color:var(--dark);background:var(--mint);border-color:var(--mint)}
#highlights button:hover{border-color:white;opacity:1}
#highlights h2{font-size:16px;margin-right:10px}
.context code{font:600 15px/1.6 Consolas,monospace;color:var(--violet);background:#f2effe;padding:3px 6px;border-radius:4px;overflow-wrap:anywhere}
#view .pair small{line-height:1.6}
#view .context{overflow-wrap:anywhere}
@media(max-width:900px){#highlights h2{width:100%}}
@media(max-width:440px){.select{min-width:0}.select select{max-width:100%;width:0;flex:1 1 0}#highlights{display:grid;grid-template-columns:1fr 1fr;gap:8px}#highlights h2{grid-column:1/-1}#highlights button{font-size:13px;padding:8px 9px}nav button{font-size:13px}.board#highlights{padding:14px}.pair .value{overflow-wrap:normal;word-break:normal;font-size:20px}.pair small{overflow-wrap:anywhere}}
@media(max-width:355px){nav button{font-size:12px}.pair .value{font-size:18px}}

#activity{display:flex;align-items:center;flex-wrap:wrap;gap:6px 20px;margin-top:16px;padding:10px 16px;border:1px solid #dcd7ee;border-radius:12px;background:#efedf9;font-size:14px}
#activity a{font-weight:600;display:inline-block;padding-block:4px}
#activity h2{font-size:14px}

#activity+.intro{padding-top:26px}
.schedule{width:100%;border-collapse:collapse;font-size:14px;margin-top:18px;text-align:right}
.schedule caption{text-align:left;color:var(--sub);padding-bottom:8px}
.schedule th,.schedule td{border-top:1px solid var(--line);padding:9px 5px}
.schedule th:first-child{text-align:left}
.schedule tbody tr:last-child{background:#f3f1fa}
.schedule code{letter-spacing:3px;font-weight:600}
.schedule tbody th{font-weight:600}
#record:focus-visible{outline:3px solid var(--violet)}
@media(max-width:660px){#activity{display:grid;grid-template-columns:1fr 1fr;gap:1px 9px;font-size:13px;padding:8px 11px;margin-top:10px}#activity h2{grid-column:1/-1;font-size:13px}#activity a{line-height:1.4}#activity+.intro{padding-top:18px}.schedule{font-size:13px}.schedule code{letter-spacing:1px}.schedule td,.schedule th{padding:8px 3px}}
@media(max-width:440px){.schedule{font-size:12px}.schedule code{letter-spacing:0}.schedule th,.schedule td{padding:7px 2px}#activity{font-size:12px}}
.ranks tbody tr:last-child{background:transparent}
.ranks tbody tr.current{background:#f3f1fa}
.rank-note{display:block;margin-top:9px;color:var(--sub)}
#precheck{margin-top:12px}
@media(max-width:1000px){nav{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:0 5px}nav button{text-align:center;min-height:39px}}
@media(max-width:510px){nav{grid-template-columns:repeat(2,minmax(0,1fr))}nav button{min-height:36px}}
#companions{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;font-size:13px;line-height:1.6;margin:8px 0;color:inherit}
#companions a{text-decoration:underline;text-underline-offset:3px;color:inherit}
</style>
</head>
<body>
<header><div class="wrap">
<div class="top"><div class="brand"><svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="9" fill="#543bbe"/><path fill="#fff" d="M7 8h6v6H7zm8 0h6v6h-6zm8 0h6v6h-6zM7 16h6v6H7zm8 0h6v6h-6zM7 24h6v5H7z"/><path fill="#9be1d0" d="m15 25 3-3 3 3 7-8 3 3-10 11z"/></svg><span id="brand"></span></div><div class="actions"><a href="@URL@/tree/@REV@" id="repo" target="_blank" rel="noopener noreferrer"></a><button id="language"></button></div></div>
<nav id="tabs"></nav></div></header>
<main class="wrap">
<section id="activity" aria-labelledby="signals"><h2 id="signals"></h2></section>
<div class="intro"><h1 id="headline"></h1><p id="intro"></p></div>
<section class="panel">
<div id="overview"></div>
<div class="picker" id="picker"><div class="select"><label for="choice" id="choose"></label><select id="choice"></select></div><div id="switch"></div><div class="step"><button id="prev">←</button><span id="count"></span><button id="next">→</button></div></div>
<div id="view" aria-live="polite"></div>
</section>
<section class="bottom"><div><h2 id="limit"></h2><p id="scope"></p><p id="precheck" hidden></p></div><div><h2 id="source"></h2><div class="footlinks" id="links"></div><details id="details"><summary id="raw"></summary><pre tabindex="0" id="record"></pre></details></div></section>
<footer><span id="footer"></span><a href="@URL@/tree/@REV@" target="_blank" rel="noopener noreferrer">GitHub · @SHORT@ ↗</a></footer>
</main>
<script type="application/json" id="data">@DATA@</script>
<script>
'use strict';
const $=id=>document.getElementById(id),data=JSON.parse($('data').textContent);
let zh=new URLSearchParams(location.search).get('lang')==='zh',study=0,variant=3;
const pos=[0,3,0,28,0,34,28,3,2,0], tr=(en,cn)=>zh?cn:en;
const names=['3FS','DeepSpec','gbench','Gemini','MLE-Bench','DeepInfer','GPT-OSS','Kimi','GLM-V','Anthropic'];
const paths=['3fs/results.csv','deepspec/cases.csv','gbench/decisions.jsonl.gz','gemini/cases.csv','mle/paired.csv','deepinfer/grid.csv','gpt-oss/rows.jsonl','kimi/runs.csv','glmv/cases.csv','anthropic/examples.csv'];
const families={exhaust:['Retries exhausted','重试用尽'],direct:['Immediate solution','直接求解成功'],recover:['Recovered on retry','重试后成功'],stop:['Retries disabled','禁用重试'],deadline:['Time limit probe','限时探测']};
const faults={ok:['Valid input','正常输入'],bad_line:['Malformed JSON','JSON 损坏'],bad_first:['Bad first line','首行损坏'],missing_shard:['Missing shard','分片缺失'],interrupt:['Interrupted','中断'],invalid_turn:['Empty turn','空内容']};
const verdicts={pass:['Pass','通过'],fail:['Fail','失败'],inconclusive:['Inconclusive','无法判定']};
const set=(name,text)=>$(name).textContent=text;
function btn(label,action,pressed){let b=document.createElement('button');b.textContent=label;b.onclick=action;b.setAttribute('aria-pressed',String(pressed));return b}
function link(label,path){let a=document.createElement('a');a.href='@URL@/'+(path.endsWith('/')?'tree':'blob')+'/@REV@/'+path;a.target='_blank';a.rel='noopener noreferrer';a.textContent=label+' ↗';return a}
function fmt(x){return Number(x).toLocaleString('en-US')}
const geoLabels={
 full:['Full credit','满分'],partial:['Partial credit','部分得分'],zero:['Scripted zero','预设零分'],
 length_50:['50 characters','50 个字符'],length_51:['51 characters','51 个字符'],mixed:['Language filter','混合语言过滤']
};
function geoCopy(){
 const eligible=data[8].filter(([r])=>r.scripted);
 const calls=i=>eligible.reduce((n,p)=>n+Number(p[i].batch_calls),0);
 const failed=eligible.filter(([r])=>r.direct==='ValueError'&&Number(r.batch)===0).length;
 return [tr('Did the judge see it?','裁判收到答案了吗？'),
 tr('GeoQuest returned zero on '+failed+' of '+eligible.length+' eligible answers after a template error. Aligning the field names raised calls to the local mock judge from '+calls(0)+' to '+calls(1)+'.',
 'GeoQuest 的 '+eligible.length+' 个合规答案中，有 '+failed+' 个因模板报错被记为零分。对齐字段名后，本地模拟裁判的调用次数从 '+calls(0)+' 次增至 '+calls(1)+' 次。'),
 tr('Synthetic answers and fixed scores. The local mock judge checks the rendered prompt. The Windows run loaded the full YAML configuration. No live model was called. Custom prompts may need separate checks.',
 '使用合成答案和预设分数。本地模拟裁判会核对完整提示词。Windows 实测加载了完整 YAML 配置，全程未调用真实模型。自定义模板需要单独验证。')];
}
function geoView(row){
 const a=row[0],mixed=a.case==='mixed';
 const context=mixed?tr('Windows · full configuration · same answer with bilingual reasoning','Windows 完整配置 · 在同一个答案前加入中英文推理段落'):
   tr('Answer length ','答案长度 ')+a.length+tr(' characters',' 个字符')+' · '+(a.scripted?tr('Mock score ','模拟分数 ')+a.scripted:tr('Over the length limit','超出长度上限'));
 const values=row.map((r,i)=>{
   const bad=r.direct==='ValueError';
   const trace=mixed?tr('Blocked before extraction','提取前已拦截'):
     tr('Mock calls ','模拟调用次数 ')+r.batch_calls+'<br>'+tr('Direct result ','直接调用 ')+escapeText(r.direct);
   return pair(i?last():first(),tr('Score ','得分 ')+Number(r.batch),trace,bad?'alert':Number(r.batch_calls)?'pass':'neutral');
 }).join('');
 const note=mixed?
   tr('The language filter stops both runs. Without the mixed text the same answer scores '+row[0].repeat[0]+' and '+row[1].repeat[0]+'. Both VQA exact matches still earn full credit in each version.',
      '两版都被语言过滤器拦截。移除混合语言段落后，同一答案在原版得 '+row[0].repeat[0]+' 分，候选版得 '+row[1].repeat[0]+' 分。两版的两条 VQA 精确匹配对照都得满分。'):
   a.case==='length_51'?tr('Both versions stop before checking the template. Compare the 50-character answer at the limit.','两版都在检查模板之前返回零分。可切换到刚好 50 个字符的答案对照。'):
   a.case==='zero'?tr('The scores look identical. Only the candidate reached the mock judge and received the scripted zero. The baseline caught a template error and substituted zero.','两版分数相同。候选版收到了模拟裁判预设的零分，原版则因捕获模板异常而补零。'):
   tr('The baseline requires question and label. The configured prompt uses place_name and address. The batch scorer catches the mismatch and records zero. Both templates require predict.',
      '原版检查 question 和 label，配置中的提示词使用 place_name 和 address。批量评分捕获异常后记为零分。两版都要求 predict 字段。');
 return '<p class="context">'+context+'</p><div class="values">'+values+'</div><p class="note">'+note+'</p>';
}

const strata=@STRATA@;
const comparisons=[['Opposite rankings','排名相反'],['Reverse order','交换顺序'],['Query tie','按题打平'],['Same winner','排名一致']];
function skillsCopy(){
 const [a,b]=data[9][0],sample=strata.find(r=>r.attempts_each===a.attempts_each);
 return [tr('Why does '+a.original_test+' beat '+b.original_test+'?',a.original_test+' 为什么赢了 '+b.original_test+'？'),
 tr('Anthropic’s skill-creator selects the description that passes more queries. Its Test column counts correct attempts. The rankings reversed in '+fmt(sample.opposite)+' of '+fmt(sample.pairs)+' pairs with three attempts per query.',
 'Anthropic 的 skill-creator 按通过题数选优，报表的 Test 列却统计答对的尝试次数。每题试三次时，'+fmt(sample.pairs)+' 对组合中有 '+fmt(sample.opposite)+' 对的两种排名相反。'),
 tr('Four held-out queries, two positive and two negative. The replay uses scripted outcomes and calls no model. Each count vector has equal weight. These counts cannot estimate real-world frequency. The proposed labels preserve the original selection and highlight.',
 '四道留出题，两正两负。离线回放采用预设结果，未调用模型。每种正确次数组合等权计入，无法据此估计实际发生率。建议补丁标明两种口径，保留原有选优规则和高亮。')];
}
function skillsView(row){
 const [a,b]=row,context=tr('Three attempts per query. Two correct attempts pass a query.','每题尝试三次，答对至少两次即通过。');
 const values=row.map(r=>{
   const selected=r.iteration===r.best;
   const perQuery=[r.positive_1,r.positive_2,r.negative_1,r.negative_2].join(' · ');
   return pair(tr('Description ','描述 ')+r.iteration+(selected?tr(' · selected',' · 选中'):''),
       r.candidate_queries,
       tr('Queries passed','通过题数')+'<br>'+tr('Correct attempts ','正确尝试 ')+r.candidate_attempts+
       '<br>'+tr('By query ','各题答对次数 ')+perQuery,selected?'pass':'');
 }).join('');
 const winner=a.best,other=winner==='A'?'B':'A';
 const note=a.passed===b.passed?
   tr('Both descriptions pass all four queries. The optimizer keeps the earlier one, A, even though B has more correct attempts.','两条描述都通过四题。B 的正确尝试更多，优化器在通过题数相同时保留先出现的 A。'):
   (Number(a.passed)-Number(b.passed))*(Number(a.correct)-Number(b.correct))<0?
   tr(winner+' passes all four queries. '+other+' gets more attempts right but misses the last query twice. The original Test column shows only the attempt count. The highlighted winner is correct.',
     winner+' 通过了全部四题。'+other+' 的正确尝试更多，但最后一题错了两次。原报表 Test 列只显示尝试口径，选优高亮是正确的。'):
   tr('A gets every attempt right and B misses every one. Both measures favor A.','A 每次都答对，B 每次都答错。两种口径都选 A。');
 const headers=[tr('Tries per query','每题次数'),tr('Pairs','组合对数'),tr('Opposite','排名相反'),tr('Tied¹','打平¹')];
 const table='<table class="schedule ranks"><caption>'+tr('Rankings across all pairs of distinct count vectors','不同正确次数组合两两比较的排名')+'</caption><thead><tr>'+
  headers.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+
  strata.map(s=>'<tr'+(s.attempts_each===a.attempts_each?' class="current"':'')+'><th scope="row">'+s.attempts_each+'</th><td>'+fmt(s.pairs)+'</td><td>'+fmt(s.opposite)+'</td><td>'+fmt(Number(s.queries_tie)+Number(s.attempts_tie)+Number(s.both_tie))+'</td></tr>').join('')+
  '</tbody></table><small class="rank-note">'+tr('¹ At least one measure ties. All remaining pairs have the same strict ranking.','¹ 至少一种口径打平。扣除打平和排名相反的组合后，其余均为同序。')+'</small>';
 return '<p class="context">'+context+'</p><div class="values">'+values+'</div><p class="note">'+note+'</p>'+table;
}

function copy(){if(study===9)return skillsCopy();if(study===8)return geoCopy();return [
[tr('Exit 0. No matrix.','退出码为 0，矩阵却没生成。'),tr('Five of 14 placement cases ended in silent failure. A one-line change to the 3FS command reported all five failures and preserved all seven valid matrices.','14 组放置对照中，3FS 有 5 组未生成矩阵却报告成功。改动一行后，5 组都能报告失败，7 组有效矩阵全部保留。'),tr('Real HiGHS solver, synthetic inputs, sequential placement only. The two time-limit probes are separate from the 14 structural cases. Host load can affect them. An old matrix may survive a failed rerun.','使用真实 HiGHS 求解器与合成输入，仅覆盖顺序放置。两组限时探测受机器负载影响，单独列出。失败重跑后旧矩阵仍可能存在。')],
[tr('One row too far.','多读了一行。'),tr('Six clean conversions needed 27 rows. PR #100 reduced reads from 33 to 27. PR #101 let all four interrupted conversions retry at the same path after the input was repaired.','6 次正常转换共需 27 行。#100 将读取从 33 行降至 27 行。输入修复后，#101 让 4 类中断都能用原路径重试。'),tr('Six real local files, two synthetic rows each. Shard lookups were simulated. The combination is a local three-way merge. Every version reads a first line even at a zero or negative limit.','6 个本地文件各含 2 条合成记录，分片请求由替身模拟。组合版为本地三方合并。上限为零或负数时，各版仍会取首行。')],
[tr('Which clock decides?','以哪一端的计时为准？'),tr('Of 864 synthetic histogram pairs with non-finite counts, rejection rose from 576 to 864. Client fallback changed 192 passes to failures and 384 failures to passes.','864 对合成直方图含非有限计数，拒绝数从 576 升至 864。回退到客户端后，192 次从通过变为失败，384 次从失败变为通过。'),tr('Selected rows from 19,008 paired decisions. The grid tests a 10 ms P99 limit with synthetic summaries. It cannot establish live throughput or incident rates. Both versions accepted all 24 pairs missing both overflow buckets.','以下从 19,008 组成对判定中选取代表行。用合成汇总值检验 10 毫秒 P99 门限，不能推断线上吞吐或故障率。两侧都缺溢出桶的 24 对数据仍全部被接受。')],
[tr('Did the audio finish?','音频真的解码完了吗？'),tr('Four decoder failures reached the command line after the change. All 28 valid audio files matched direct FFmpeg decoding byte for byte. Two damaged WAVs still returned success.','修改后，4 次解码失败反映在命令行退出码上。28 份正常音频与 FFmpeg 直接解码逐字节一致。两份损坏 WAV 仍报告成功。'),tr('Real FFmpeg on Windows, synthetic signals and simulated model sessions and audio devices. Exit status alone cannot certify complete audio. The comparison covers PCM bytes, without judging translation quality.','Windows 实跑 FFmpeg，音频信号为合成数据，模型会话与音频设备均用替身。退出码无法证明音频完整。仅核对 PCM 字节，未评估翻译质量。')],
[tr('Keep competitions paired.','按同一批比赛配对。'),tr('For 21 pairs with missing scores set to zero, the bootstrap SD of the any-medal rate gap ranged from 1.39 to 2.87 percentage points with shared competition draws and 7.55 to 7.84 with independent draws.','21 组配对按缺失补零计算。获任意奖牌比例之差的自助法标准差，在共用比赛抽样时为 1.39 至 2.87 个百分点，在独立抽样时为 7.55 至 7.84 个百分点。'),tr('Seven groups of three fixed public reports. Complete cases require all six reports for a pair. Changing coverage changes the population. These conditional spreads cannot measure fresh-run variation or prove agent superiority. Group IDs do not indicate rank.','7 个组各固定 3 份公开报告。完整样本要求两组共 6 份报告均有记录。筛选会改变比赛集合。条件标准差无法衡量重新运行的波动，也不能证明哪个智能体更强。组号不代表名次。')]
 ,[tr('Where did the minus go?','负号去哪了？'),tr('The AIME rule scorer accepted 1,098 negative answers as positive and rejected two correct zeros. Normalizing the minus sign fixed these errors across 17,600 synthetic decisions.','在 17,600 组合成判定中，AIME 规则评分器误收了 1,098 个负数，还误拒了两个正确的零。统一负号后，这些错误都得到修正。'),tr('The grid covers single integers. Eight separate cutoff probes still include two false accepts. Ten other formats have no assigned mathematical verdict. These examples cannot predict leaderboard changes.','网格只覆盖单个整数。另做的 8 个截断探测仍有 2 个误收。其余 10 个格式仅记录观察结果，不指定数学对错。无法据此推算榜单变化。')],
 [tr('Missing or zero?','没分数，还是零分？'),tr('Across 34 synthetic reports, the original template hid 12 real scores and printed six zeros for absent scores. The candidate corrected both behaviors while preserving the other 16 summaries.','34 份合成报告中，原模板漏掉 12 个真实分数，又把 6 个缺失分数显示为零。候选版修正了这两类错误，另外 16 份摘要保持不变。'),tr('Real Jinja rendering of synthetic inputs. Only the display changes. Three-decimal rounding still hides tiny differences, and a metric named Score still duplicates the top-line label. Model quality was not measured.','使用真实 Jinja 模板渲染合成输入，只改变显示方式。三位小数舍入仍会掩盖微小差异，名为 Score 的辅助指标仍会和主分数同名。没有评估模型质量。')]
,[tr('Do old scores still count?','旧分数也算进去了？'),tr('After a limited BEAM resume, stale scores pushed the mean up in 9 schedules and down in 9. In the remaining 8, no work was deferred. The candidate matched the current scores in all 26.','BEAM 限量续跑时，旧分数让 9 组均分偏高、9 组偏低。另外 8 组没有待处理项。候选版在全部 26 组中都与当时有效的分数一致。'),tr('Six synthetic answers, a deterministic judge and nine separate diagnostics. The limit caps new work. Cached scores still count. Partial means can differ from final means. Missing completion IDs defeat both versions. These runs measure bookkeeping only.','6 个合成答案、固定判分逻辑，另有 9 组诊断。上限只约束新增工作，仍会计入有效缓存。阶段均分可能与最终均分不同。缺少回答 ID 时，两版都可能漏掉替换。本实验仅验证汇总逻辑。')]
][study]}
function family(r){return tr(...families[r.family])}
function escapeText(s){let node=document.createElement('span');node.textContent=String(s);return node.innerHTML}
function sign(r){return {unsigned:tr('Unsigned','无符号'),plus:tr('Plus','正号'),ascii:tr('ASCII minus','半角负号'),unicode:tr('Unicode minus','数学负号')}[r.sign]}
function wrapper(r){return r.format==='boxed'?tr('Boxed','方框'):tr('Tail','末尾')}
function special(i){
 if(i===9)return comparisons.map((labels,n)=>[n,tr(...labels)]);
 if(i===8)return data[8].map(([r],n)=>[n,tr(...geoLabels[r.case])]);
 if(i===5)return [[34,tr('Minus fixed','保留负号')],[35,tr('Cutoff miss','截断漏判')],[14,tr('Negative zero','负零')],[40,tr('Unrated','仅观察')]];
 if(i===6)return [[28,tr('False zero','假零分')],[27,tr('Real zero','真实零分')],[18,tr('Rounding','舍入')],[33,tr('Same label','同名指标')]];
 if(i===7)return [[3,tr('Too high','均分偏高')],[16,tr('Too low','均分偏低')],[26,tr('Hidden split','分组相抵')],[34,tr('Missing IDs','缺少 ID')]];
 return []
}
function direct(r){return r.input.score===null?tr('missing','缺失'):String(r.input.score)}
function stratum(row){return wrapper(row)+' · '+sign(row)+' · '+(row.digits==='plain'?tr('plain','原数'):tr('padded','补零'))+' · '+(row.reference==='neighbor'?tr('next','相邻'):tr('magnitude','绝对值'))}
const diagnostics={
 cancel:['Balanced edits','分组相抵','The mean stays at 0.5000. Extraction and update scores move in opposite directions. Each group has two current answers, not three.','均分保持在 0.5000。信息抽取与知识更新的偏差方向相反，每组实际只有两个有效答案，原版却计入三个。'],
 same_credit:['Same credit','分数未变','Four answer IDs changed without changing credit. Both means are 1.0000, but three of the six original scores are stale.','四个答案的 ID 变了，分数没变。均分都是 1.0000，但原版计入的六个分数里有三个已过期。'],
 new_errors:['New errors','新答案异常','A failed request and an empty answer are pending. The candidate keeps the input warning and excludes both from the partial report.','一次请求失败和一个空答案尚待处理。候选版保留输入告警，阶段汇总中不计这两项。'],
 old_errors:['Old errors','旧答案异常','An earlier empty answer contributes a stale zero in the original report until its replacement is scored.','替换答案尚未评分时，原版仍计入旧空答案对应的零分。'],
 retry:['Retry','重试','One of two judge failures is retried. The original still counts a zero from the deferred retry.','两次判分失败中只有一次完成重试。原版仍计入另一次失败留下的零分。'],
 fresh_judge_error:['Judge failure','新判分失败','A new judge failure counts as zero in both partial reports. The finishing pass retries it successfully.','本轮新发生的判分失败在两版阶段汇总中都记为零，后续重试成功。'],
 cold:['Cold start','无缓存','Both versions score two answers. Only the original counts the pending request failure and empty answer in its error totals.','两版都只评了两个答案。原版还将尚未处理的请求失败与空答案计入错误统计。'],
 cached:['Cache hit','命中缓存','No new calls. All six existing scores still match the current answers.','没有新增调用。六条已有分数与当前答案全部匹配。'],
 legacy:['Missing IDs','缺少 ID','Both versions trust records without completion IDs. Even an unlimited resume reports 1.0000. Scoring the current answers from scratch would give 0.3333.','两版都信任缺少回答 ID 的旧记录。即使不限量续跑，均分仍为 1.0000。按当前答案重新计算应为 0.3333。']
};
function scheduleLabel(r){
 const d=diagnostics[r.case];
 if(d)return tr(d[0],d[1]);
 const n=[...r.current].filter((c,i)=>r.initial[i]!==c).length;
 return (r.case==='fall'?'1 → 0':'0 → 1')+' × '+n+tr(' · limit ',' · 上限 ')+r.limit
}
function scheduleView(r){
 const d=diagnostics[r.case],gap=Number(r.base_n)-Number(r.new_n);
 const context=tr('Initial ','初始 ')+r.initial+tr(' → current ',' → 当前 ')+r.current+tr(' · work limit ',' · 上限 ')+r.limit+tr(' · judge calls ',' · 判分调用 ')+r.calls;
 const values=['base','new'].map((k,i)=>pair(i?last():first(),r[k+'_mean'],tr('Partial mean · n = ','阶段均分 · n = ')+r[k+'_n'],r.case==='legacy'||(!i&&gap)?'alert':'neutral')).join('');
 const note=d?tr(d[2],d[3]):gap?tr('The original includes '+gap+' superseded '+(gap===1?'score':'scores')+'. The candidate omits pending replacements. Once all six answers have current scores, both versions report '+r.final_mean+'.','原版计入了 '+gap+' 个已失效的分数。候选版排除尚未处理的替换项。六个答案全部完成评分后，两版均分均为 '+r.final_mean+'。'):tr('All replacements fit within the limit. Both reports include six current scores.','所有替换项都能在上限内处理完，两版都计入六个有效分数。');
 const headers=[tr('Report','汇总'),tr('Scores','分数'),tr('Mean','均分'),tr('Extract','抽取'),tr('Update','更新')];
 const table='<table class="schedule"><caption>'+tr('Per-slot scores and group means (n). A dash marks an omitted slot.','逐项分数与分组均分（项数）。短横线表示未计入。')+'</caption><thead><tr>'+headers.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+['base','new','final'].map((k,i)=>{
  const cells=['even','odd'].map(g=>r[k+'_'+g]?r[k+'_'+g].replace('/',' (')+')':'—');
  return '<tr><th scope="row">'+[first(),last(),tr('Final · both','完成后两版')][i]+'</th><td><code>'+r[k+'_scores']+'</code></td><td>'+r[k+'_mean']+'</td>'+cells.map(v=>'<td>'+v+'</td>').join('')+'</tr>'
 }).join('')+'</tbody></table>';
 const key=['F','E','J','.'].map((s,i)=>(r.initial+r.current).includes(s)?s+' = '+[tr('request failure','请求失败'),tr('empty answer','空答案'),tr('judge failure','判分失败'),tr('no history','无历史记录')][i]:'').filter(Boolean).join(' · ');
 return '<p class="context">'+context+(key?'<br>'+key:'')+'</p><div class="values">'+values+'</div><p class="note">'+note+'</p>'+table
}

function describe(row,i){
 if(study===9)return tr(...comparisons[i]);
 if(study===8)return tr(...geoLabels[row[0].case]);
 if(study===7)return scheduleLabel(row);
 if(study===5){
  if(i>=32)return row.body+(row.trailing_spaces!=='0'?' · '+row.trailing_spaces+tr(' spaces',' 个空格'):'');
  return wrapper(row)+' · '+({unicode:'U+2212',ascii:'ASCII -',plus:'+',unsigned:tr('none','无符号')}[row.sign])+' · '+(row.digits==='plain'?tr('plain','原数'):tr('pad','补零'))+' · '+(row.reference==='neighbor'?tr('next','相邻'):'|x|')
 }
 if(study===6){
  if(row.case.startsWith('direct'))return tr('Score ','分数 ')+direct(row)+' · '+(row.input.metrics===null?tr('null metrics','指标缺失'):tr('metrics ','指标数 ')+Object.keys(row.input.metrics).length);
  return tr(...({empty:['Empty input','空输入'],omitted:['Missing scores','没有分数'],sparse:['Sparse scores','部分缺失'],cancel:['Mean of opposite scores','正负分数相抵'],counts:['Counts only','仅统计数量'],bounds:['Min and max','最小值和最大值'],hidden:['No summary requested','不输出摘要'],defaults:['Mean and SD','均值与标准差'],mixed:['Per-field overrides','逐字段指定统计量'],'duplicate-label':['Duplicate labels','同名标签']})[row.case]);
 }
 if(study===0)return '#'+row[0].case+' · '+family(row[0]);
 if(study===1){let r=row[0];return tr('Limit ','上限 ')+(r.limit==='all'?tr('off','不限'):r.limit)+' · '+(r.group==='existing'?tr('Existing output','已有输出'):tr(...faults[r.fault]))}
 if(study===2){let [n,r]=row;return '#'+n+' · '+tr(...verdicts[r[10][1]])+' → '+tr(...verdicts[r[11][1]])}
 if(study===3)return row.case;
 return row.left+' − '+row.right+' · '+(row.mode==='padded'?tr('Zero padding','缺失补零'):tr('Complete cases','完整样本'));
}
const first=()=>tr('Baseline','原版'),last=()=>tr('Candidate','候选版'),exit=v=>tr('Exit ','退出 ')+v;
function board(){
 const head=$('overview');head.replaceChildren();
 if(study>=5){
  const tray=document.createElement('div');tray.id='highlights';tray.className='board';
  const heading=document.createElement('h2');heading.textContent=tr('Key examples','关键样例');tray.append(heading);
  for(const [i,label]of special(study)){const button=btn(label,()=>choose(i),false);button.dataset.record=i;tray.append(button)}
  head.append(tray);return;
 }
 if(study)return;
 head.innerHTML='<div class="board"><div class="legend"><h2>'+tr('Exit codes by placement case','各放置用例的退出码')+'</h2><div class="key">'+['bad','ok','stop'].map((c,i)=>'<span><i class="dot '+c+'"></i>'+[tr('Silent failure','误报成功'),tr('Matrix written','生成矩阵'),tr('Failure reported','报告失败')][i]+'</span>').join('')+'</div></div><div class="grid"></div></div>';
 let grid=head.querySelector('.grid');
 data[0].slice(0,14).forEach((pair,i)=>{
  if(i%7===0)grid.insertAdjacentHTML('beforeend','<div class="labels column '+(i?'second':'')+'"><span>'+tr('Case','用例')+'</span><span>'+first()+'</span><span>'+last()+'</span></div>');
  const b=btn('',()=>choose(i),i===pos[0]);b.className='column';
  b.title=describe(pair,i);b.setAttribute('aria-label',b.title+' · '+pair.map((r,j)=>(j?last():first())+' '+exit(r.exit)+' · '+tr('matrices ','矩阵 ')+r.matrices).join(', '));
  b.innerHTML='<span>'+pair[0].case+'</span>'+pair.map(r=>'<b class="'+(r.matrices==='1'?'ok':r.exit==='1'?'stop':'bad')+'">'+r.exit+'</b>').join('');
  grid.append(b);
 });
}
function symbol(ok){
 let body='';
 for(let i=0;i<9;i++)body+='<rect x="'+(i%3*11+2)+'" y="'+(Math.floor(i/3)*11+2)+'" width="8" height="8" rx="1.5" '+(ok?'fill="currentColor"':'fill="none" stroke="currentColor" stroke-width="1.3"')+'/>';
 return '<svg viewBox="0 0 34 34" aria-hidden="true">'+body+'</svg>'
}
function pair(name,value,note,color='',extra=''){
 return '<div class="pair"><h2>'+name+'</h2><div class="value '+color+'">'+value+'</div>'+extra+'<small>'+note+'</small></div>'
}
function detailsFor(row){
 let context,note,values;
 if(study===9)return skillsView(row);
 if(study===8)return geoView(row);
 if(study===7)return scheduleView(row);
 if(study===0){
  const a=row[0];
  context=tr(a.nodes+' nodes · '+a.width+' nodes per group · '+a.degree+' groups per node · '+a.seconds_per_window+' s per window',a.nodes+' 节点 · 每组 '+a.width+' 节点 · 每节点 '+a.degree+' 组 · 每轮 '+a.seconds_per_window+' 秒');
  values=row.map((r,i)=>{
   let ok=r.matrices==='1',trace=Array.from(r.trace,c=>({S:tr('Solved','成功'),I:tr('Infeasible','无解'),T:tr('Timeout','超时')})[c]).join(' → ');
   const state=ok?'pass':r.exit==='0'?'alert':'neutral';
   return pair(i?last():first(),exit(r.exit),trace,state,'<div class="artifact '+state+'">'+symbol(ok)+(ok?tr('1 new matrix','1 个新矩阵'):tr('No new matrix','无新矩阵'))+'</div>')
  }).join('');
  note=({
   exhaust:a.case==='1'?tr('Each node can meet two peers, but it needs to meet four. Both attempts fail. The candidate returns the final solver error to the caller.','每个节点只能接触两个邻居，约束却要求四个。两轮都无解。候选版把最后一次求解错误返回给调用方。'):tr('Both placement windows fail. The original process exits successfully without writing a matrix. The candidate reports the final failure.','两次放置都失败。原进程未写入矩阵却返回成功，候选版报告最后一次失败。'),
   direct:tr('Both commands produced a valid matrix in the first window. Each node pair occurred together between '+a.pair_min+' and '+a.pair_max+' times.','两版均在第一轮写出有效矩阵。各节点对共同出现次数范围为 '+a.pair_min+' 至 '+a.pair_max+'。'),
   recover:tr('After two infeasible windows, a relaxed third window yields a valid matrix. The candidate still permits recovery.','前两轮无解，第三轮放宽条件后得到有效矩阵。候选版仍允许继续重试。'),
   stop:tr('With retries disabled, both versions already return the failure immediately.','关闭重试时，两个版本都会立即报告失败。'),
   deadline:tr('A separate time-limit probe. Both windows timed out on this host. This case is excluded from the structural comparison above.','这是一组单独的限时探测。两轮都在记录机器上超时，不计入上方结构对照。')
  })[a.family]
 }
 if(study===1){
  const a=row[0],b=row[variant];
  const show=r=>{
   const status={ok:tr('Completed','完成'),JSONDecodeError:tr('JSON error','解析错误'),FileNotFoundError:tr('File missing','缺少文件'),ValueError:tr('Invalid turn','内容无效'),FileExistsError:tr('File exists','文件已存在'),KeyboardInterrupt:tr('Interrupted','中断')}[r.status];
   const output=r.output==='absent'?tr('removed','已清理'):r.output==='preserved'?tr('preserved','已保留'):tr(r.output+' rows',r.output+' 行');
   return pair(r.version==='base'?first():r.version==='combined'?tr('Local merge','本地合并'):'#'+r.version,status,
      tr(r.lines+' lines read · '+r.requests+' shard requests · output '+output,'读取 '+r.lines+' 行 · 请求 '+r.requests+' 个分片 · 输出 '+output)+(r.retry_status?tr(' · retry ',' · 重试')+(r.retry_status==='ok'?tr('succeeded','成功'):tr('blocked','受阻')):''),r.status==='ok'?'pass':'neutral')
  };
  context=tr('Six local JSONL shards · two rows per file','6 个本地 JSONL 分片 · 每个文件 2 行');
  values=show(a)+show(b);
  note=({clean_limit:tr('Compare the number of lines consumed with the requested cap. Reading one extra line may open another file.','对照读取行数和指定上限。多取一行可能需要打开下一份文件。'),past_limit:tr('The fault is beyond the requested prefix. Stopping at the cap avoids it. Cleanup alone permits a retry after the input is repaired.','故障在指定范围之外。达到上限时停止读取可以避开它。仅清理输出则允许修复输入后重试。'),required:tr('The fault follows two valid rows and falls inside the requested five. Each retry uses corrected inputs at the same destination.','故障出现在两条正常记录之后，位于必须读取的五行之内。修复输入后使用原目标路径重试。'),complete:tr('All twelve rows fit within the requested range. Every variant preserved their contents and order.','请求范围覆盖全部 12 行，所有版本都保留原内容与顺序。'),existing:tr('The sentinel file survived all four versions. No source shard was requested.','预先放置的标记文件在四个版本中都得到保留，未请求任何分片。'),nonpositive:tr('The limit is checked after fetching the first row. A malformed first line still raises an exception.','程序在取首行后才检查上限。若首行格式错误，仍会抛出异常。')})[a.group]
 }
 if(study===2){
  const [n,r]=row;
  const tag={clean:tr('Healthy','正常'),no_overflow_both:tr('Both overflow buckets missing','双方溢出桶缺失'),missing_edge:tr('Missing edge','缺少桶边界')}[r[3]]||tr('First scrape · first count ','首次抓取 · 首桶计数 ')+r[3].split('/')[2];
  context=tag+' · '+tr('Client gap ','客户端间隔 ')+r[8]+' ms · '+tr('Limit 10 ms','门限 10 ms');
  values=r.slice(10).map(([source,v],i)=>pair(i?last():first(),tr(...verdicts[v]),(source==='server'?tr('Server histogram','服务端直方图'):tr('Client per token','客户端逐词元'))+' · '+(r[i+5]===null?tr('histogram rejected','拒绝直方图'):tr('gate ','判定 ')+r[i+5]),v==='pass'?'pass':v==='fail'?'alert':'neutral')).join('');
  note=r[9]?tr('The load generator fell behind, so the point remains inconclusive.','负载发生器未能跟上计划，因此仍无法判定。'):r[2]==='blind_spot'?tr('Both snapshots lack the overflow bucket. The gate still accepts the pair in both versions.','两次抓取都缺少溢出桶，两个版本仍接受这组直方图。'):tr('A decisive server result takes precedence. If the histogram is rejected, the client passes at or below 10 ms.','确定的服务端结果优先。若直方图被拒绝，客户端间隔不超过 10 毫秒即通过。')
 }
 if(study===3){
  const r=row;
  context=tr('FFmpeg exit ','FFmpeg 退出码 ')+r.ffmpeg_exit+' · '+fmt(r.pcm_bytes)+tr(' PCM bytes',' 字节 PCM')+(r.duration_ms?' · '+r.duration_ms+' ms':'');
  values=['baseline','candidate'].map((key,i)=>pair(i?last():first(),exit(r[key+'_exit']),r[key+'_finished']==='1'?tr('Completion message shown','显示完成消息'):tr('Decoder failure reported','报告解码失败'),r.ffmpeg_exit!=='0'&&!i?'alert':r.family==='valid'?'pass':'neutral')).join('');
  note=r.family==='valid'?tr('The submitted PCM stream matches a direct decode, byte for byte, in both versions.','两个版本提交的 PCM 数据都与直接解码结果逐字节一致。'):r.ffmpeg_exit==='0'?tr('FFmpeg returned success for damaged audio. Both versions still print a completion message.','FFmpeg 对损坏音频返回成功。两个版本都仍显示完成消息。'):tr('FFmpeg failed. Waiting for the decoder exit lets the candidate pass that error to the calling process.','FFmpeg 解码失败。候选版等待解码器结束，将失败状态传回调用进程。')
 }
 if(study===4){
  const r=row,pp=x=>Number(x).toFixed(2)+tr(' pp',' 个百分点');
  context=tr(r.n+' competitions · any-medal gap ',r.n+' 场比赛 · 获任意奖牌比例差 ')+r.left+' − '+r.right+' = '+pp(r.gap_pp);
  values=pair(tr('Independent draws','独立抽样'),pp(r.independent_sd_pp),tr('Conditional bootstrap SD','条件自助法标准差'))+pair(tr('Paired draws','配对抽样'),pp(r.paired_sd_pp),tr('Conditional bootstrap SD','条件自助法标准差'),'neutral');
  note=(r.mode==='padded'?tr('Missing outcomes count as zero. ','缺失结果按零计算。'):tr('Only competitions present in all six reports are included. ','仅保留 6 份报告中都有记录的比赛。'))+tr('Pairing draws the same competitions on both sides. The gap holds the three reports in each group fixed.','配对时，两侧抽取同一批比赛。每组的 3 份报告保持固定。')
 }
 if(study===5){
  const r=row;
  if('body' in r){
   const rated=r.oracle==='reject',tagged=r.body.includes('</think>');
   context=tr('Input ','输入 ')+'<code>'+escapeText(r.body)+'</code>'+tr(' · trailing spaces ',' · 尾随空格 ')+r.trailing_spaces+tr(' · reference ',' · 参考值 ')+r.gold+' · '+(rated?tr('Expected rejection','应拒绝'):tr('Observation only','仅记录行为'));
   values=['base','new'].map((key,i)=>{
    let yes=r[key+'_accept']==='1',prediction=r[key+'_pred'];
    return pair(i?last():first(),yes?tr('Accept','接受'):tr('Reject','拒绝'),prediction?tr('Extracted ','提取结果 ')+escapeText(prediction):tr('Nothing extracted','未提取到数值'),rated?(yes?'alert':'pass'):'neutral')
   }).join('');
   note=!rated?tr('This format falls outside the single-integer test. The two decisions describe the parser only. Neither is graded here.','该格式超出单个整数测试范围。这里只展示解析器的两次判定，不评判其数学对错。'):tagged?tr('After the closing tag the parser reads the entire reply suffix. The candidate keeps the sign even with a long tail of spaces.','遇到结束标签后，解析器读取标签之后的全部内容。即使末尾空格很长，候选版仍保留负号。'):r.trailing_spaces==='398'?tr('Only the final 400 characters are inspected. With 398 spaces after 42, the sign is just outside that window. Both versions accept the wrong answer.','解析器只取末尾 400 个字符。42 后有 398 个空格时，负号刚好落在窗口之外。两版都误收了错误答案。'):r.body.includes('−')?tr('The signed number fits the last 400 characters exactly. The original matcher drops the Unicode minus. With one more trailing space both versions lose the sign.','带符号的数字刚好完整落在最后 400 个字符中。原版丢掉数学负号。再多一个尾随空格，两版都会丢失符号。'):tr('The ASCII minus fits in the final 400 characters, and both versions reject the negative answer.','半角负号仍在末尾 400 个字符内，两个版本都拒绝了这个负数。');
  }else{
   context=stratum(r)+' · '+fmt(r.pairs)+tr(' paired decisions',' 组成对判定');
   values=['base','new'].map((k,i)=>pair(i?last():first(),fmt(r[k+'_fp'])+tr(' false accepts',' 次误收'),tr('False rejections ','误拒 ')+r[k+'_fn'],+r[k+'_fp']||+r[k+'_fn']?'alert':'pass')).join('');
   note=tr('Corrected ','纠正 ')+fmt(r.fixed)+tr(' · regressed ',' · 退化 ')+r.regressed+tr(' · text changed with the same verdict ',' · 仅文本变化 ')+fmt(r.prediction_only)+tr('. ','。')+(r.base_fn==='1'?tr('The boxed Unicode negative zero should equal zero. Normalizing the sign restores integer comparison.','方框中的数学负零应等于零。统一符号后，整数比较恢复正常。'):r.reference==='neighbor'?tr('The reference is the next magnitude modulo 1,000. It is always different from the signed answer.','参考值是绝对值加一后对 1,000 取余，始终不同于带符号的答案。'):tr('The reference is the unsigned magnitude. A negative nonzero answer must be rejected.','参考值取绝对值。非零负数应判错。'));
  }
 }
 if(study===6){
  const r=row,x=r.input;
  const helper=x.metrics===null?tr('absent','缺失'):Object.keys(x.metrics||{}).join(', ')||tr('empty','空');
  context=x.samples?tr('Input scores ','输入分数 ')+(x.samples.map(s=>s[0]===null?tr('missing','缺失'):String(s[0])).join(', ')||tr('none','无'))+' · '+describe(r,0):tr('Input score ','输入分数 ')+direct(r)+tr(' · extra metrics ',' · 辅助指标 ')+helper;
  values=[r.baseline,r.candidate].map((rows,i)=>{
   const top=rows.find(t=>t[0]==='top'),extra=rows.filter(t=>t[0]==='metric').map(t=>escapeText(t[1])+' = '+escapeText(t[2])).join(' · ');
   return pair(i?last():first(),top?tr('Score ','分数 ')+escapeText(top[2]):rows.length?tr('No score','无主分数'):tr('No table','无表格'),extra||tr('No extra rows','无辅助行'),!i&&!!top!==r.candidate.some(t=>t[0]==='top')?'alert':'neutral');
  }).join('');
  note=r.case==='duplicate-label'?tr('The bold top-line label and an auxiliary metric both read Score. The patch leaves that naming ambiguity intact.','加粗的主分数和辅助指标都叫 Score。补丁没有消除这个命名歧义。'):x.score===0.0004?tr('Rounding to three decimals displays 0.0004 as 0.0 wherever a score is shown. The underlying value survives.','保留三位小数时，0.0004 会显示为 0.0。底层数值保持不变。'):!r.baseline.length&&r.candidate.length?tr('A real score exists without auxiliary metrics. The original template hides the whole table. The candidate still prints a score even when its value is zero.','有真实分数但没有辅助指标。原模板隐藏整张表格。候选版仍显示主分数，即使分数恰好为零。'):r.baseline.length>r.candidate.length?tr('The template converted an absent top-line score to 0.0. The candidate keeps the requested metrics without inventing a score.','原模板把缺失的主分数转换成了 0.0。候选版只保留指定的辅助指标。'):tr('Both templates produce the same summary rows. The examples and aggregate values remain unchanged.','两版生成相同的摘要行，样例和聚合结果都保持不变。');
 }
 return '<p class="context">'+context+'</p><div class="values">'+values+'</div><p class="note">'+note+'</p>'
}
function choose(i){
 const rows=data[study],n=rows.length;
 i=(i+n)%n;pos[study]=i;$('choice').selectedIndex=i;
 document.querySelectorAll('#overview button').forEach((b,k)=>b.setAttribute('aria-pressed',String(i===Number(b.dataset.record??k))));
 document.querySelectorAll('#switch button').forEach((b,k)=>b.setAttribute('aria-pressed',String(k+1===variant)));
 $('view').innerHTML=detailsFor(rows[i]);
 set('record',JSON.stringify(study===2?rows[i][1]:rows[i],null,2));set('count',(i+1)+' / '+n);
}
const publicLinks=[
 ["3FS #539", "https://github.com/deepseek-ai/3FS/pull/539"],
 ["Gemini #1700", "https://github.com/google-gemini/cookbook/pull/1700"],
 ["gbench #142", "https://github.com/google-deepmind/gbench/pull/142"],
 ["MLE-Bench #169", "https://github.com/openai/mle-bench/pull/169#issuecomment-8020162819"],
 ["gbench #165", "https://github.com/google-deepmind/gbench/pull/165"],
 ["TileKernels #60", "https://github.com/deepseek-ai/TileKernels/pull/60"],
 ["Replays", "@URL@/tree/main/checks"],
 ["Matrix", "https://velvet8418.github.io/ai-eval-replays/mle/assembly/"],
 ["DeepEP", "checks/deepep/orders/index.html"],
 ["Ranking", "mle/assembly/ranking/index.html"],
 ["Wording", "checks/abcd/revision/wording/index.html"],
 ["Reading", "mle/assembly/ranking/reading/confirmation/index.html"],
 ["Merge", "gbench/v080/index.html"],
 ["CSV counts", "@URL@/tree/main/checks/realtime-counts"],
 ["Five reports", "mle/assembly/multiseed/index.html"],
 ["Inspect AI", "@URL@/tree/main/checks/parser-replays/inspect"],
 ["Tool grading", "checks/duplex-arguments/index.html"],
 ["One book or two?", "checks/drop-spans/index.html", "一本书，还是两本书？"],
 ["Permute four rows", "checks/uw-order/index.html", "换一换四行的顺序"],
 ["Add a Hindi full stop", "checks/xquad-hi/index.html", "加一个印地语句号"],
 ["Same Pass@1, different tasks", "checks/aime-tail/index.html", "平均分不变，哪些题改判？"],
 ["Seven signal tests", "@URL@/tree/main/gbench/signals", "七个信号测试"],
 ["Two merged Cookbook changes", "@URL@/tree/main/checks/cookbook-merged", "两份 Cookbook 合入复验"],
 ["Can a Python thread reply?", "3fs/fsync/index.html", "另一个线程能及时确认吗？"],
 ["Does the draft still get credit?", "checks/aime-tail/revision/index.html", "修订后草稿还能得分吗？"],
 ["Which inputs reach the last position?", "checks/ort-output/index.html", "最后一位从哪里来？"],
 ["Boundary Notes · six experiments", "checks/boundary-notes/index.html", "交界处 · 六组实测"],
 ["Same 40 questions. A different verdict?", "checks/same-forty/index.html", "同样的 40 题，结论怎么变了？"],
 ["Same score, different answers", "checks/same-score/index.html", "两份 16.67%，哪两题得分？"],
 ["Wall or roof? Shading replay (中文)", "checks/energy/index.html", "墙面读到了屋顶的日照"]
];
function publicWork(){
 const label=$('signals');
 label.textContent=tr('Upstream work','上游贡献');
 $('activity').replaceChildren(label,...publicLinks.map(([title,url,cn],i)=>{
  const a=link(title,'');a.href=url;
  if(cn){
   a.textContent=tr(title,cn)+' ↗';
   if(url.endsWith('index.html'))a.href=url+tr('?lang=en','?lang=zh');
  }
  if(i===3)a.textContent=tr('MLE-Bench #169 check ↗','MLE-Bench #169 复核 ↗');
  if(i===1)a.textContent=tr('Gemini #1700 merged ↗','Gemini #1700 已合并 ↗');
  if(i===2)a.textContent=tr('gbench #142 merged ↗','gbench #142 已合并 ↗');
  if(i===6)a.textContent=tr('Independent review notes ↗','独立复验记录 ↗');
  if(i===7)a.textContent=tr('Try the seed matrix ↗','试算缺行与补零 ↗');
  if(i===8)a.textContent=tr('Move a DeepEP mask ↗','移动 DeepEP 掩码 ↗');
  if(i===9)a.textContent=tr('Explore eight rank reversals ↗','查看八次排名翻转 ↗');
  if(i===10)a.textContent=tr('Change one word in a rejection ↗','试换排除句的首词 ↗');
  if(i===11)a.textContent=tr('Compare three table formats ↗','比较三种读表格式 ↗');
  if(i===12){
   a.textContent=tr('Remove one answer ↗','试着删掉一条回答 ↗');
   a.href=url+tr('?lang=en','?lang=zh');
  }
  if(i===13)a.textContent=tr('Cookbook CSV check ↗','Cookbook 汇总复验 ↗');
  if(i===14){
   a.textContent=tr('Five reports, 19 rounds ↗','五份报告，十九轮 ↗');
   a.href=url+tr('?lang=en','?lang=zh');
  }
  if(i===15)a.textContent=tr('Inspect AI log replay ↗','复核 Inspect AI 日志 ↗');
  if(i===16){
   a.textContent=tr('Same total, 36 grades changed ↗','总数相同，36 次改判 ↗');
   a.href=url+tr('?lang=en','?lang=zh');
  }
  return a
 }));
 document.getElementById('companions')?.remove();
 const note=document.createElement('span');
 note.id='companions';
 note.textContent=tr('Downloaded just this file? Open online','只下载了本页？可在线打开');
 const studies=publicLinks.filter(([,url,cn])=>cn && url.endsWith('index.html'))
  .map(([title,url,cn])=>[tr(title,cn),url.slice(0,-10)+tr('?lang=en','?lang=zh')]);
 for (const [name,path] of [...studies,[tr('Matrix','缺行试算'),'mle/assembly/'],[tr('Ranking','排名'),'mle/assembly/ranking/'],[tr('DeepEP routing','DeepEP 路由'),'checks/deepep/orders/'],[tr('Wording','排除句措辞'),'checks/abcd/revision/wording/'],[tr('Table formats','读表格式'),'mle/assembly/ranking/reading/confirmation/']]){
  const a=link(name,'');
  a.href='https://velvet8418.github.io/ai-eval-replays/'+path;
  note.append(' ',a);
 }
 if(location.protocol==='file:')$('activity').after(note);
}
function refresh(){
 publicWork();
 $('language').lang=zh?'en':'zh';
 document.documentElement.lang=zh?'zh':'en';
 set('brand',tr('AI evaluation replays','AI 评测回放'));document.title=$('brand').textContent+' · '+names[study];
 set('repo',tr('Source repository ↗','公开仓库 ↗'));set('language',tr('中文','English'));
 $('tabs').setAttribute('aria-label',tr('Choose study','选择研究'));
 $('tabs').replaceChildren(...names.map((name,i)=>btn(name,()=>{study=i;refresh();$('tabs').children[i].focus({preventScroll:true})},study===i)));
 const [heading,intro,limit]=copy();set('headline',heading);set('intro',intro);set('scope',limit);
 set('limit',tr('What the test covers','验证范围'));set('source',tr('Evidence','实测证据'));
 set('footer',tr('Independent offline replay. Study data links use a fixed revision.','独立离线回放。研究数据链接指向固定版本。'));
 set('raw',tr('Inspect the recorded data','展开原始数据'));$('details').open=false;
 $('links').replaceChildren(link(tr('Study notes','研究说明'),paths[study].split('/')[0]+'/README.md'),link(paths[study].split('/')[1],paths[study]));
 if(study===5)$('links').append(link('boundaries.csv','deepinfer/boundaries.csv'));
 if(study===7)$('links').append(link(tr('Arithmetic checker','算术校验脚本'),'kimi/verify.py'));
 if(study===2)$('links').append(link(tr('GPU validation plan · not run','GPU 验证计划 · 尚未实测'),'hardware/README.md'));
 $('precheck').hidden=study!==0;
 if(study===0){
  set('precheck',tr('A separate local precheck outside PR #539 cut solver calls from 36 to 12 on each platform. Windows and Linux each ran 20 pairs and retained all 12 successful pairs. These counts measure calls only.','独立于 PR #539 的本地预检在 Windows 和 Linux 上各跑了 20 对样例。每个平台的求解器后端调用均从 36 次降至 12 次，12 对有解样例全部保留。这里只统计调用次数，未测加速比。'));
  $('links').append(link(tr('Placement grid','放置参数网格'),'3fs/grid/'),link(tr('Separate precheck','独立预检'),'3fs/precheck/'));
  for(const [path,caption] of [
   ['intersections/',tr('First window','初始窗口')],
   ['intersections/retries/',tr('465 layouts','465 份布局')],
   ['scale/',tr('123–131 nodes','123 至 131 节点')],
   ['traffic/',tr('356 paired timings','356 对计时')]]){
    const a=link(caption,'');a.href='https://velvet8418.github.io/ai-eval-replays/3fs/'+path;
    $('links').append(a);
  }
  const bounds=link(tr('Fitted bounds','启发式约束修复'),'');
  bounds.href='@URL@/tree/main/3fs/bounds/';$('links').append(bounds);
 }
 if(study===9)$('links').append(link(tr('All count vectors','全部次数组合'),'anthropic/grid.csv'),link(tr('Rankings','排名统计'),'anthropic/summary.csv'),link(tr('Replay','回放脚本'),'anthropic/replay.py'),link(tr('Arithmetic checker','算术校验脚本'),'anthropic/verify.py'),link(tr('Display patch','显示补丁'),'anthropic/report.patch'));
 if(study===2)$('links').append(link(tr('JSONL test on Linux','Linux 下的 JSONL 测试'),'gbench/jsonl-linux.md'));
 if(study===3)$('links').append(link(tr('Decoder review','解码复核'),'gemini/review/'));
 if(study===4){
  const matrix=link(tr('Interactive matrix','缺行与补零试算'),'');
  matrix.href='mle/assembly/index.html';
  $('links').append(link(tr('Sensitivity analysis','敏感性分析'),'mle/sensitivity/'),matrix);
 }
 if(study===8)$('links').append(link(tr('Windows results','Windows 结果'),'glmv/native-windows.json'),link(tr('Native check','原生校验脚本'),'glmv/native.py'),link(tr('Local patch','本地补丁'),'glmv/geoquest.patch'));
 board();
 set('choose',study===9?tr('Pair','配对'):study===4?tr('Pair','配对'):study===3?tr('File','文件'):tr('Case','用例'));
 $('choice').replaceChildren(...data[study].map((r,i)=>new Option(describe(r,i),String(i))));
 $('switch').replaceChildren(...(study===1?['#100','#101',tr('Both','合并')].map((t,i)=>btn(t,()=>{variant=i+1;choose(pos[study])},i+1===variant)):[]));
 for(const [id,en,cn]of [['prev','Previous record','上一条'],['next','Next record','下一条']])$(id).setAttribute('aria-label',tr(en,cn));
 choose(pos[study]);
}
$('prev').onclick=()=>choose(pos[study]-1);$('next').onclick=()=>choose(pos[study]+1);
$('language').onclick=()=>{zh=!zh;refresh()};$('choice').onchange=e=>choose(e.target.selectedIndex);
refresh();
</script>
</body></html>'''
payload=json.dumps(records,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
OUT.write_text(html.replace("@URL@", URL).replace("@REV@", REV).replace("@SHORT@", REV[:8]).replace("@STRATA@",json.dumps(strata,separators=(",",":"))).replace("@DATA@",payload),encoding="utf8",newline="\n")
