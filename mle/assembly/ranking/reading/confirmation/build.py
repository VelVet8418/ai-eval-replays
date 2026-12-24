"""Rebuild the two-study reader from pinned, offline artifacts with Python 3.12."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PINS = {
    "new": (
        "f268201f7ae1e0476bd4530b048b3166619508206c555d974cad92db0f0aede1",
        "d1b5efafefe21d77d01442d7e3cde43db1bec88902383f3cd0c780f9285b9659",
        "977fbd0cad19c30dc7ae20a13f955148e4446d8de3df2c88034a8e08d677e905"),
    "first": (
        "6a4d4e54cb457b24a25d24fe54274bc3191113f78f7b7975ff84b0716b06dffa",
        "cfa9d19ec645f9b6e6b0c09cb8c77d15e3f8de122a8a97b6776e170bff0989c3",
        "b66bac0195a7206d6ea07fcfb2a29d84cb5e67d1013c34aee353121f238fc985"),
}


def require(value, label):
    if not value:
        raise ValueError(label)


def study(root, name, lines):
    data = []
    for file, pin in zip(("plan.py", "labels.json.gz", "result.json"), PINS[name], strict=True):
        raw = (root / file).read_bytes()
        raw = gzip.decompress(raw) if file.endswith(".gz") else raw.replace(b"\r\n", b"\n")
        require(hashlib.sha256(raw).hexdigest() == pin, f"Check {name}/{file}")
        data.append(raw)
    # Only the pinned local generator runs. Labels contain finite answers.
    gen = runpy.run_path(str(root / "plan.py"))
    labels, saved = map(json.loads, data[1:])
    fresh = name == "new"
    arms = ["rows", "prefixes", "bits"] if fresh else ["rows", "prefixes", "columns", "checklist"]
    jobs = [x for x in gen["jobs"]() if x["split"] == "holdout"]
    require(len(jobs) == 108 * 2 * len(arms), "job count")
    batches = []
    matrices = set()
    for cap in (["2304"] if fresh else ["2304", "256"]):
        observations = labels if fresh else labels[cap]["holdout"]
        rows = {}
        for j, r in zip(jobs, observations, strict=True):
            require(j["digest"] == r["digest"], "prompt order")
            answer = r["answer"]
            require(answer is None or (len(answer) == 2 and set(answer) <= set("LRT")), "answer")
            prompt = [lines.setdefault(line, len(lines)) for line in j["prompt"].split("\n")]
            rows[j["case"], j["kind"], j["swapped"]] = [
                answer, r["finish"], r["input"], r["output"], prompt, j["expected"]]
        items = []
        for idx, k, split, left, right in gen["cases"]():
            matrices.update((left, right))
            if split != "holdout":
                continue
            sides = [[list(a), *gen["fields"](a, k)[1:]] for a in (left, right)]
            gold = [gen["truth"](a, b, k) for a, b in ((left,right), (right,left))]
            by_arm = {}
            for arm in arms:
                pair = [rows[idx,arm,pos] for pos in (0,1)]
                require([r[-1] for r in pair] == gold, "both gold labels")
                by_arm[arm] = [r[:-1] for r in pair]
            items.append(dict(id=idx, k=k, gold=gold, sides=sides, answers=by_arm))
        strata = Counter((r["k"], r["gold"][0]) for r in items)
        require(len(strata) == 18 and set(strata.values()) == {6}, "strata")
        items.sort(key=lambda r: (r["k"], r["gold"][0], r["id"]))
        result = saved if fresh else saved[cap]
        summaries = result["arms" if fresh else "holdout"]
        scores = {}
        for arm in arms:
            scores[arm] = [int([x[0] for x in r["answers"][arm]] == r["gold"]) for r in items]
            responses = [x for r in items for x in r["answers"][arm]]
            totals = summaries[arm]
            require(sum(scores[arm]) == totals["both_sides"], "pair count")
            require(sum(x[1]=="length" for x in responses) == totals["truncated"], "truncation")
            require(sum(x[2] for x in responses) == totals["input"], "input")
            require(sum(x[3] for x in responses) == totals["output"], "output")
        contrasts = []
        for a,b,key in ([("prefixes","rows","primary"),("bits","prefixes","exploratory")]
                        if fresh else [("prefixes","rows","chosen_vs_rows")]):
            stat = result[key]
            counts = Counter(x-y for x,y in zip(scores[a],scores[b],strict=True))
            require([counts[i] for i in (1,-1,0)] == [stat[i] for i in ("wins","losses","equal")],
                    "paired comparison")
            contrasts.append([a,b,stat])
        batches.append(dict(new=fresh, cap=int(cap), arms=arms, items=items,
                            totals=summaries, contrasts=contrasts))
    return batches, matrices, gen["SYSTEM"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--confirmation", type=Path, default=HERE, help="folder with fresh sample")
    ap.add_argument("--reading", type=Path, help="folder with earlier study, defaults to parent")
    ap.add_argument("--check", action="store_true", help="compare without writing")
    args = ap.parse_args()
    lines = {}
    new, left, system = study(args.confirmation, "new", lines)
    old, right, other = study(args.reading or args.confirmation.resolve().parent, "first", lines)
    require(system == other and len(left) == 216 and len(right) == 288 and not left & right, "overlap")
    payload = json.dumps(dict(runs=new+old,lines=list(lines),system=system),ensure_ascii=False,
                         separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    require(HTML.count("%%DATA%%") == 1, "template")
    raw = (HTML.replace("%%DATA%%",payload).strip()+"\n").encode()
    target = HERE/"index.html"
    if args.check:
        require(target.read_bytes().replace(b"\r\n",b"\n") == raw, "Rebuild index.html")
    else:
        target.write_bytes(raw)
    print("2 disjoint studies, 3 conditions, 2,376 scored orientations,",len(raw),"bytes")

HTML = r'''
<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Reading the same table · MLE-Bench</title>
<style>
:root{--ink:#211e38;--night:#272047;--purple:#5638b9;--muted:#5c5970;--line:#dcdbe9;--mint:#9be5ca;--peach:#ffbc94;--paper:#f5f5fa}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:var(--paper);font:16px/1.5 "Segoe UI",Arial,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header{background:white;border-bottom:1px solid var(--line)}
main,nav{width:min(1120px,93%);margin:auto}
nav,.flex,.switch,.bar,.title,.key,.caption,.letters{display:flex;align-items:center}
nav,.bar,.title,.caption{justify-content:space-between;gap:16px}
nav{height:64px}
.brand{font-weight:700;font-size:19px;letter-spacing:-.6px;gap:10px}
button,select{font:inherit;color:inherit;cursor:pointer;background:white;border:1px solid var(--line);padding:8px 13px;border-radius:8px;min-height:42px;max-width:100%}
button:hover,select:hover{border-color:var(--purple);color:var(--purple)}
button:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #b33d0f;outline-offset:3px}
.night button:focus-visible{outline-color:var(--peach)}
.switch{padding:3px;border:1px solid var(--line);border-radius:10px;background:white;gap:3px}
.switch button{padding:6px 12px;min-height:35px;font-weight:600;border:0;font-size:14px}
.switch [aria-pressed=true]{background:var(--purple);color:white}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(30px,4.2vw,50px);letter-spacing:-1.8px;line-height:1.1;font-weight:720}
h2{font-size:clamp(22px,3vw,30px);line-height:1.2;letter-spacing:-.8px}
h3{font-size:18px;letter-spacing:-.25px}
:lang(zh){letter-spacing:normal}
.title{margin:32px 0 12px;align-items:end}
label{display:grid;gap:5px;color:var(--muted);font-size:14px;font-weight:600;min-width:0}
select{color:var(--ink);font-weight:500;font-size:15px;min-width:0}
#run{min-width:260px}
.sub{color:var(--muted);max-width:82ch}
.night{background:var(--night);color:white;border-radius:17px;padding:20px 25px;margin-top:21px}
.caption{font-size:14px;line-height:1.35;flex-wrap:wrap;color:#e8e5f9}
.key{gap:8px}
.dot{display:inline-block;width:11px;height:11px;background:var(--mint);border-radius:2px;flex:none}
.miss{background:#756e98}
.pin{outline:2px solid var(--peach);outline-offset:1px;background:transparent}
#bands{margin:13px -9px 4px;display:grid;gap:4px}
.band{color:white;border:1px solid transparent;display:grid;grid-template-columns:115px minmax(180px,1fr) 80px 125px;align-items:center;gap:13px;background:transparent;padding:11px 8px;text-align:left;width:100%}
.band:hover,.band[aria-pressed=true]{background:#3e355f;color:white;border-color:#897fb0}
.band[aria-pressed=true] strong{color:var(--mint)}
.band b{font-size:24px;font-weight:650;line-height:1.15}
.band b small{font-size:14px;font-weight:400;color:#cec9e2}
.band em{font-style:normal;font-size:14px;text-align:right;color:#e1dff2}
.map{display:grid;grid-template-columns:repeat(18,minmax(0,1fr));gap:6px}
.six{display:grid;gap:2px;grid-template-columns:repeat(3,1fr)}
.six i{height:11px;width:100%;border-radius:2px}
.six i.selected{outline:2px solid var(--peach);outline-offset:1px;position:relative}
.night p{font-size:14px;color:#d8d4ec;margin:10px 0 0}
#insight{background:white;border:1px solid var(--line);padding:18px 23px;border-radius:12px;margin-top:9px;display:grid;grid-template-columns:1fr 1fr;gap:18px}
#insight>div:only-child{grid-column:1/-1}
#insight small{color:var(--muted);font-size:14px;display:block;margin-top:4px}
#insight p{font-size:15px}
#insight b{color:var(--purple)}
#pairHead{margin:32px 0 16px;flex-wrap:wrap}
.tools{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr) auto;align-items:end;gap:8px}
.arrow{font-size:20px;line-height:1.1;font-weight:700;padding:8px 15px}
#guide{margin:13px 0 15px;color:var(--muted);font-size:15px}
#answers{background:white;border:1px solid var(--line);border-radius:14px;overflow:hidden}
.reference{padding:15px 20px;background:#eeebff;display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap;color:#392973}
.reference strong{font-size:20px}
.reference span{font-weight:600}
.grid{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr))}
.input{display:flex;flex-direction:column;min-width:0;padding:16px;gap:12px}
.input+.input{border-left:1px solid var(--line)}
.input.on{box-shadow:inset 0 4px 0 var(--purple);background:#faf9ff}
.input button{display:flex;justify-content:space-between;gap:6px;align-items:center;border:0;text-align:left;background:transparent;padding:0;font-weight:700;font-size:17px;min-height:32px}
.good,.bad{font-size:13px;padding:4px 8px;font-weight:650;border-radius:5px}
.good{color:#075744;background:#daf6eb}
.bad{color:#82330e;background:#ffebde}
.data{display:grid;gap:12px;grid-template-columns:1fr 1fr;margin:1px 0 auto}
.data b{font-size:13px;color:var(--muted);display:block;margin-bottom:4px}
.data code{font:600 17px/1.5 Consolas,"Courier New",monospace;display:block;white-space:pre;letter-spacing:1px}
.data code .one{color:#4532a0;background:#e4ddff;border-radius:2px}
.data code .gap{color:#974415;background:#ffebdd}
.input .hint{font-size:14px;color:var(--muted);margin-top:-6px}
.letters{justify-content:space-between;border-top:1px solid var(--line);padding-top:8px;font-size:14px;gap:5px}
.letters+.letters{padding-top:0;border:0}
.letters strong{font-size:16px}
.hit{color:#075744}
.err{color:#9b390b}
.note{font-size:13px;color:var(--muted);margin-top:8px}
details{border-bottom:1px solid var(--line);padding:14px 0}
summary{color:var(--purple);font-weight:650;cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:16px;border:1px solid var(--line);border-radius:10px;font:14px/1.5 Consolas,monospace;color:var(--ink)}
details p{max-width:85ch;margin:10px 0;font-size:15px;color:var(--muted)}
footer{padding:20px 0 38px;color:var(--muted);font-size:14px}
#live{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
@media(max-width:990px){.grid.four{grid-template-columns:repeat(2,minmax(0,1fr))}.four .input:nth-child(odd){border-left:0}.four .input:nth-child(n+3){border-top:1px solid var(--line)}.map{grid-template-columns:repeat(9,minmax(0,1fr))}.six i{height:8px}.band{grid-template-columns:100px 1fr 72px 104px}.input{padding:12px}.data code{letter-spacing:0;font-size:16px}}
@media(max-width:785px){.title{display:grid;gap:14px;margin-top:23px}.title label{grid-template-columns:auto 1fr;align-items:center;gap:12px}.grid,.grid.four{grid-template-columns:1fr}.input{padding:15px 18px}.input+.input{border-left:0;border-top:1px solid var(--line)}.data{grid-template-columns:1fr 1fr;gap:22px}.data code{font-size:18px}.input.on{box-shadow:inset 4px 0 var(--purple)}.night{padding:15px 17px}#insight{grid-template-columns:1fr;padding:15px 17px;gap:12px}.band{grid-template-columns:100px 1fr 92px;gap:4px 10px}.band b{font-size:21px;text-align:right}.band em{grid-column:3;font-size:13px}.map{grid-row:1/3;grid-column:2}.caption{gap:8px}.key{margin-right:6px}.tools{grid-template-columns:auto 1fr auto}.tools label:first-child{grid-column:1/-1}.arrow{min-width:44px}.reference{padding:12px 16px}.reference strong{width:100%;font-size:18px}}
@media(max-width:535px){nav{height:58px}.brand{font-size:16px;gap:6px}.brand svg{width:24px}.switch button{padding:6px 9px}.caption{font-size:13px}.caption>span:first-child{width:100%}.band{grid-template-columns:1fr auto;gap:5px;padding:8px}.band b{text-align:right}.band em{grid-column:1/-1;grid-row:3;text-align:left}.map{grid-column:1/-1;grid-row:2;gap:5px}.six i{height:7px}.six{gap:2px}#run{min-width:0;width:100%}.title label{display:grid;grid-template-columns:1fr;gap:3px}.title{grid-template-columns:1fr}h1{letter-spacing:-.8px}#pairHead{gap:12px;margin-top:24px}.data code{font-size:16px}.reference span{font-size:14px}.reference{display:grid}.input{padding:12px 14px}.input button{font-size:16px}.good,.bad{font-size:12px}.header-name{display:none}.key{gap:5px}main,nav{width:92%}}
@media(min-width:991px){.grid.four .data code{font-size:14px;letter-spacing:0}.grid.four .input{padding:13px}.grid.four .data{gap:6px}}
.six i:hover{outline:2px solid white;position:relative;z-index:2}
</style></head>
<body>
<header><nav><div class="brand flex"><svg aria-hidden="true" width="32" height="32" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#5638b9"/><path d="M7 23V13h4v10zm7 0V7h4v16zm7 0v-8h4v8z" fill="#9be5ca"/></svg>MLE-Bench<span class="header-name" id="brand"></span></div>
<div class="switch"><button id="en" lang="en">English</button><button id="zh" lang="zh-CN">中文</button></div></nav></header>
<main>
<div class="title"><h1 id="heading"></h1><label><span id="runLabel"></span><select id="run"></select></label></div>
<p id="intro" class="sub"></p>
<section class="night" aria-labelledby="scope"><div class="caption"><span id="scope"></span><span class="key"><i class="dot"></i><span id="ok"></span></span><span class="key"><i class="dot miss"></i><span id="no"></span></span><span class="key"><i class="dot pin"></i><span id="selected"></span></span></div><div id="bands"></div><p id="readmap"></p></section>
<div id="insight"></div>
<section aria-labelledby="pairTitle">
<div class="bar" id="pairHead"><h2 id="pairTitle"></h2><div class="switch"><button id="original"></button><button id="swap"></button></div></div>
<div class="tools"><label><span id="strLabel"></span><select id="stratum"></select></label><button id="prev" class="arrow">‹</button><label><span id="caseLabel"></span><select id="case"></select></label><button id="next" class="arrow">›</button></div>
<p id="guide"></p>
<div id="answers"><div class="reference" id="truth"></div><div class="grid" id="grid"></div></div>
<p class="note" id="legend"></p>
<details id="prompt"><summary id="summary"></summary><p id="why"></p><pre id="literal" lang="en"></pre></details>
<details><summary id="method"></summary><div id="explanation"></div></details>
</section>
<footer id="foot"></footer><span id="live" role="status" aria-live="polite"></span></main>
<script id="records" type="application/json">%%DATA%%</script>
<script>
'use strict';
const $=id=>document.getElementById(id);
const {runs,lines,system}=JSON.parse($('records').textContent);
let cn=false, batch=0, flip=0, arm='prefixes', pos=0, filter='all';
const t=(a,b)=>cn?b:a, fmt=n=>n.toLocaleString('en-US'), fmtpp=n=>(n>0?'+':'')+n.toFixed(2);
const name=k=>({rows:t('Rows','行表'),prefixes:t('Prefixes','前缀'),bits:t('Bits','位串'),columns:t('Columns','列式'),checklist:t('Checklist','核对清单')})[k];
const current=()=>runs[batch], row=()=>current().items[pos], key=r=>r.k+' · '+r.gold[0];
const passed=(r,k)=>r.answers[k].every((x,i)=>x[0]===r.gold[i]);
const val=(id,x)=>$(id).textContent=x;
const press=(id,b)=>$(id).setAttribute('aria-pressed',String(b));
const active=()=>current().items.map((r,i)=>filter==='all'||key(r)===filter?i:-1).filter(i=>i>=0);
const number=i=>String(i+1).padStart(3,'0');
function options(el,list,value){el.replaceChildren(...list.map(([n,txt])=>new Option(txt,n)));el.value=value}
function pick(){
 const i=current().items.findIndex(r=>r.k===2&&['LR','RL'].includes(r.gold[0])&&!passed(r,'rows')&&passed(r,'prefixes')&&(!r.answers.bits||passed(r,'bits')));
 return i<0?0:i
}
function headings(){
 document.documentElement.lang=cn?'zh-CN':'en';
 document.title=t('Reading the same table','同一张表，怎样读得准？')+' · MLE-Bench';
 press('en',!cn);press('zh',cn);
 val('brand',t('Table reading','读表实验'));
 val('heading',t('Same tables, different answers','同一张表，为何答案会变？'));
 val('runLabel',t('Sample and output cap','样本与输出上限'));
 options($('run'),[[0,t('Fresh sample · 2,304 tokens','新样本 · 2,304 token')],[1,t('Earlier sample · 2,304 tokens','首轮样本 · 2,304 token')],[2,t('Earlier sample · 256 tokens','首轮样本 · 256 token')]],batch);
 val('intro',t('Each pair of tables goes to one model twice, with left and right exchanged. A pair scores only if the model gets both rules right in both directions.','每对表格让同一个模型读两次，第二次左右互换。两个方向、两条规则，四次判断全部正确才算答对一对。'));
 val('scope',t('108 pairs per format','每种形式 108 对'));
 val('ok',t('Both correct','双向全对'));val('no',t('Missed','未全对'));val('selected',t('Current pair','当前题'));
 val('pairTitle',t('Inspect one pair','看同一道题'));
 val('original',t('Original order','原始顺序'));val('swap',t('Swap sides','左右互换'));
 val('strLabel',t('Stratum · slots and original answer','分层 · 取前几位与原顺序答案'));
 val('caseLabel',t('Pair in this sample','当前样本内的题目'));
 for(const [id,title] of [['prev',t('Previous pair','上一题')],['next',t('Next pair','下一题')]]){$(id).setAttribute('aria-label',title);$(id).title=title}
 val('method',t('How to read the comparisons','怎样理解对照结果'));
 val('foot',t('Offline replay · Synthetic data · glm-5.3-flash · December 24, 2026','离线复核 · 合成数据 · glm-5.3-flash · 2026 年 12 月 24 日'));
}

function dashboard(){
 const s=current();
 $('bands').innerHTML=s.arms.map(k=>{
  const z=s.totals[k];
  let groups='';
  for(let i=0;i<108;i+=6){
   groups+='<span class="six">'+s.items.slice(i,i+6).map((r,j)=>'<i data-index="'+(i+j)+'" title="'+(s.new?'B':'A')+number(i+j)+' · '+key(r)+'" class="dot '+(passed(r,k)?'':'miss ')+(i+j===pos?'selected':'')+'"></i>').join('')+'</span>';
  }
  return '<button class="band" id="band-'+k+'" aria-pressed="'+(k===arm)+'"><strong>'+name(k)+'</strong><span class="map" aria-hidden="true">'+groups+'</span><b>'+z.both_sides+'<small> / 108</small></b><em>'+fmt(z.tokens)+t(' tokens',' token')+'</em></button>'
 }).join('');
 for(const k of s.arms){
  const button=$('band-'+k);
  button.onclick=e=>{
   if(e.target.dataset.index!==undefined){
    arm=k;pos=Number(e.target.dataset.index);
    if(!active().includes(pos))filter='all';
    render();$('band-'+k).focus({preventScroll:true});
   }else selectArm(k,'band-')
  };
  button.onkeydown=e=>{
   if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
    e.preventDefault();arm=k;move(e.key==='ArrowLeft'?-1:1);
    $('band-'+k).focus({preventScroll:true})
   }
  }
 }
 val('readmap',t('Pick a square or use ← → on a format. Six squares form one stratum. Totals include input and output for 216 responses.','点选方格，或聚焦任一行后用 ← → 切题。每组六格对应一个分层。用量含该形式 216 次请求的输入和输出。'));
 $('insight').innerHTML=s.contrasts.map(([a,b,z])=>{
  const [lo,hi]=z.bootstrap_pp;
  const start=name(a)+t(' vs ',' 对比 ')+name(b);
  let msg;
  if(a==='bits') msg=t('Total tokens fell 48.4%. The interval includes zero, so higher accuracy is uncertain.','总 token 少用 48.4%。区间涵盖零，尚不能确认准确率提高。');
  else if(s.cap===256)msg=t('Rows hit the output cap 186 times. This gap includes truncation.','行表有 186 次输出被截断。差距受输出上限影响。');
  else msg=s.new?t('44 extra pairs correct. Code had already selected the slots.','多答对 44 对。前缀由程序预先选好。'):t('17 extra pairs correct on the earlier sample at the higher cap.','在首轮较高上限下，多答对 17 对。');
  return '<div><p>'+start+' <b>'+fmtpp(z.delta_pp)+t(' pp',' 个百分点')+'</b></p><small>'+t('Paired 95% interval ','配对 95% 区间 ')+fmtpp(lo)+' '+t('to','至')+' '+fmtpp(hi)+t(' pp',' 个百分点')+'</small><small>'+msg+'</small></div>'
 }).join('');
}
function selection(){
 const s=current();
 const keys=[...new Set(s.items.map(key))];
 options($('stratum'),[['all',t('All 18 strata','全部 18 层')],...keys.map(k=>[k,k+t(' · 6 pairs',' · 6 对')])],filter);
 const range=active();
 options($('case'),range.map(i=>[i,(s.new?'B':'A')+number(i)+' · '+key(s.items[i])]),pos);
 press('original',!flip);press('swap',!!flip);
}
function selectArm(k,id){
 arm=k;
 for(const key of current().arms){
  press('band-'+key,key===k);press('col-'+key,key===k);
  $('col-'+key).parentElement.classList.toggle('on',key===k)
 }
 prompt();
 $('prompt').open=true
}
function prompt(){
 const x=row().answers[arm][flip];
 val('summary',t('Original prompt','原始提示词')+' · '+name(arm)+' · '+t(flip?'Swapped':'Original',flip?'左右互换':'原始顺序'));
 val('why',t('Source pair ','原题编号 ')+row().id+' · '+t('The original request was in English. The archive keeps only the parsed answer, finish status and usage.','原请求使用英文。此处展示解析后的答案、结束状态与用量，不含模型的自由文本。')+' '+t('Input','输入')+' '+fmt(x[2])+' · '+t('Output','输出')+' '+fmt(x[3])+' · '+x[1]);
 val('literal',system+'\n\n'+x[4].map(n=>lines[n]).join('\n'));
}
function dataFor(side,k){
 const [rows,occ,file]=side;
 if(k==='rows'||k==='checklist')return ['A B C D',...rows.map(x=>x.split('').join(' '))].join('\n');
 if(k==='columns')return [...'ABCD'].map((c,j)=>c+'  '+rows.map(x=>x[j]).join('')).join('\n');
 const sep=k==='bits'?'':' ';
 return t('Occurrence','按出现')+'\n'+occ.join(sep)+'\n'+t('File','按文件')+'\n'+file.join(sep)
}
function markup(s){return s.replace(/[1-]/g,x=>'<span class="'+(x==='1'?'one':'gap')+'">'+x+'</span>')}
function answer(r,k,orientation){
 const x=r.answers[k][orientation],hit=x[0]===r.gold[orientation];
 const status=x[0]||(x[1]==='length'?t('Cut off','截断'):t('Invalid','格式错'));
 const lbl=t(orientation?'Swapped':'Original',orientation?'互换':'原序');
 return '<div class="letters"><span>'+lbl+' · '+t('key ','正确 ')+r.gold[orientation]+'</span><strong class="'+(hit?'hit':'err')+'">'+status+(hit?' ✓':' ×')+'</strong></div>'
}
function item(){
 const s=current(),r=row(),sides=[r.sides[flip],r.sides[1-flip]];
 const score=(j)=>sides.map(x=>x[j].join('').split('1').length-1).join(' ∶ ');
 val('guide',t('Take the first '+r.k+' slots per task. Occurrence skips missing entries and pads with zeros. File replaces each gap with zero in place. Count the ones on each side.','每个任务取前 '+r.k+' 位。按出现顺序先删除缺失，再在末尾补零。按文件位置则原地补零。分别数两边有多少个 1。'));
 $('truth').innerHTML='<strong>'+t('Correct answer ','正确答案 ')+r.gold[flip]+'</strong><span>'+t('Occurrence ','按出现 ')+score(1)+' · '+r.gold[flip][0]+'</span><span>'+t('File ','按文件 ')+score(2)+' · '+r.gold[flip][1]+'</span>';
 $('grid').style.setProperty('--n',s.arms.length);
 $('grid').classList.toggle('four',s.arms.length===4);
 const hints={rows:t('One line per file','每行一个文件'),prefixes:t('Slots grouped by task','取出前缀，按任务分组'),bits:t('The same slots joined together','同一批数字，拼成位串'),columns:t('One task per line','每行一个任务'),checklist:t('Rows plus a counting reminder','行表附加核对步骤')};
 $('grid').innerHTML=s.arms.map(k=>{
  const good=passed(r,k);
  const body=sides.map((side,i)=>'<div><b>'+t(i?'Right':'Left',i?'右侧':'左侧')+'</b><code>'+markup(dataFor(side,k))+'</code></div>').join('');
  return '<div class="input '+(arm===k?'on':'')+'"><button id="col-'+k+'" aria-pressed="'+(arm===k)+'" aria-label="'+t('Open prompt for ','查看提示词 ')+name(k)+'">'+name(k)+'<span class="'+(good?'good':'bad')+'">'+(good?t('Pair ✓','双向全对'):t('Pair ×','未全对'))+'</span></button><span class="hint">'+hints[k]+'</span><div class="data">'+body+'</div>'+answer(r,k,flip)+answer(r,k,1-flip)+'</div>'
 }).join('');
 s.arms.forEach(k=>$('col-'+k).onclick=()=>selectArm(k,'col-'));
 val('legend',t('1 = success, 0 = failure, – = missing. L and R mark the higher side, T a tie. Read Occurrence first and File second. Select a heading for the exact prompt.','1 表示成功，0 表示失败，– 表示缺失。L 表示左高，R 表示右高，T 表示平局。先按出现，再按文件。选择形式标题查看原始提示词。'));
 prompt();
}
function notes(){
 const s=current();
 const paragraphs=[
 t('A identifies the earlier sample. Both output caps used the same 108 held-out pairs with separate responses. The 36 development pairs are excluded. B has 108 new pairs with no source matrix shared with A. Numbers identify pairs within each sample only.','A 为首轮样本。两档上限使用同一批 108 对留出题，回答分别采集。36 对开发题未显示。B 为另外 108 对，原始矩阵与 A 没有交集。编号仅在各自样本内有效。'),
 t('The 18 strata use one or two slots and the nine possible answers before swapping. Filtering changes only the example navigator. Bars and intervals always cover all 108 pairs of the selected sample and output cap.','18 个分层由取前一位或两位、互换前的九种答案组成。筛选只影响选题。上方图和区间始终覆盖选定样本与上限的全部 108 对。'),
 t('Percentage points compare the share of fully correct pairs. Each 95% percentile interval uses 20,000 paired resamples with replacement, six pairs in each stratum per draw. Sign tests count only discordant pairs and are unadjusted.','百分点衡量双向全对率的差。95% 百分位区间来自 20,000 次配对重采样，每层有放回抽六对。双侧符号检验只统计胜负不同的题，未调整多重比较。'),
 ...s.contrasts.map(([a,b,z])=>name(a)+t(' vs ',' 对比 ')+name(b)+' · '+z.wins+t(' wins, ',' 胜、')+z.losses+t(' losses, ',' 负、')+z.equal+t(' tied',' 平')+' · p = '+z.sign_p.toPrecision(4)),
 t('On B, prefixes versus rows was specified as primary. Bits versus prefixes was exploratory. Bits shortened the instructions as well as removing task boundaries. On A, the higher cap was an additional exploratory condition.','B 的主要比较是前缀对行表，位串对前缀为探索性比较。位串还缩短了说明文字。A 的高上限是追加的探索性条件。'),
 t('For compact displays the inputs above are reformatted. Exact English requests are available for both orders. Invalid or truncated responses receive no credit. Synthetic, balanced examples from a single model do not estimate real leaderboard changes.','为便于阅读，上方输入重新排版，两个方向都可查看实际英文请求。格式错误与截断不得分。单个模型的均衡合成样本不能估计真实榜单变动。')
 ];
 $('explanation').replaceChildren(...paragraphs.map(v=>{const p=document.createElement('p');p.textContent=v;return p}))
}
function render(){
 headings();dashboard();selection();item();notes();
 val('live',(current().new?'B':'A')+number(pos)+' · '+(flip?t('Swapped','已互换'):t('Original','原始顺序'))+' · '+row().gold[flip])
}
$('en').onclick=()=>{cn=false;render()};
$('zh').onclick=()=>{cn=true;render()};
$('run').onchange=e=>{
 const old=current().new;batch=Number(e.target.value);
 if(old!==current().new){pos=pick();filter='all';flip=0}
 if(!current().arms.includes(arm))arm='prefixes';
 render()
};
$('stratum').onchange=e=>{filter=e.target.value;pos=active()[0];render()};
$('case').onchange=e=>{pos=Number(e.target.value);render()};
function move(by){const set=active();pos=set[(set.indexOf(pos)+by+set.length)%set.length];render()}
$('prev').onclick=()=>move(-1);
$('next').onclick=()=>move(1);
$('original').onclick=()=>{flip=0;render()};
$('swap').onclick=()=>{flip=1;render()};
pos=pick();render();
</script>
</body></html>
'''


if __name__ == "__main__":
    main()
