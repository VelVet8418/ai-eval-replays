"""Build the bilingual offline retry explorer. Standard library, Python 3.10+."""
import argparse
from collections import Counter
import csv
from itertools import combinations
import io
import json
from math import comb, gcd
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = "v,k,r,b,q,attempt,lb,ub,L,U,first,second,third"
WINDOWS = ((1, 0), (1, 1), (2, 1))
EARLY = ({"rectangle", "gram", "mod3", "matching", "cycles"},
         {"rectangle", "forced", "coverage", "eleven", "double", "ten"})


def require(ok, why):
    if not ok:
        raise ValueError(why)


def data():
    table = (HERE / "earliest.csv").read_text(encoding="utf-8-sig")
    reader = csv.reader(io.StringIO(table))
    require(next(reader) == HEADER.split(","), "Unexpected CSV header")
    layouts = {}
    for first, path in [(True, HERE.parent / "layouts.jsonl"), (False, HERE / "later.jsonl")]:
        for line in path.read_text(encoding="utf8").splitlines():
            obj = json.loads(line)
            v, k = obj["v"], obj["k"]
            require(type(v) is type(k) is int and (v, k) not in layouts, "Invalid layout key")
            a = 0 if first else obj["attempt"]
            require(type(a) is int and (a == 0 if first else a in (1, 2)), "Invalid attempt")
            layouts[v, k] = a, obj["groups"]
    result = {}
    for row in reader:
        require(len(row) == 13, "Wrong column count")
        v, k, r, b, q, a, lb, ub, low, high = map(int, row[:10])
        key = f"{v},{k}"
        require(3 <= v <= 32 and 2 <= k < v and 0 <= a <= 2 and a < 2*q, key)
        step = k // gcd(k, v)
        require(r == step*((v-2)//(step*(k-1))+1) and b*k == v*r, key)
        require(q == (r*(k-1)+v-2)//(v-1) and (lb, ub) == WINDOWS[a], key)
        require((low, high) == (max(0, q-lb), min(r, q+ub)), key)
        attempt, groups = layouts.pop((v, k))
        require(a == attempt and isinstance(groups, list) and len(groups) == b, key)
        degrees, pairs = Counter(), Counter()
        for g in groups:
            require(isinstance(g, list) and len(g) == k and
                    all(type(i) is int and 0 <= i < v for i in g) and len(set(g)) == k, key)
            degrees.update(g)
            pairs.update(combinations(sorted(g), 2))
        require(all(degrees[i] == r for i in range(v)), key)
        hist = Counter(pairs[p] for p in combinations(range(v), 2))
        require(low <= min(hist) and max(hist) <= high, key)
        x, y = divmod(k*(r-1), b-1)
        minimum = b*((b-1)*comb(x, 2)+x*y)
        windows = []
        for i, (left, right) in enumerate(WINDOWS):
            lo, hi = max(0, q-left), min(r, q+right)
            code = row[10+i]
            if i < a:
                require(code in EARLY[i], key)
                require(min(hist) < lo or max(hist) > hi, key)
            else:
                require(code == ("layout" if i == a else "unused"), key)
            n, rem = divmod(r*(k-1)-lo*(v-1), hi-lo)
            maximum = v*((v-1)*comb(lo, 2)+n*(comb(hi, 2)-comb(lo, 2))+
                         comb(lo+rem, 2)-comb(lo, 2))
            require((minimum > maximum) == (code == "rectangle"), key)
            windows.append([lo, hi, code, maximum])
        result[key] = dict(v=v, k=k, r=r, b=b, q=q, attempt=a, groups=groups,
                           hist=hist, windows=windows, minimum=minimum)
    require(not layouts and len(result) == 465 and
            Counter(x["attempt"] for x in result.values()) == {0:374, 1:61, 2:30},
            "Unexpected grid or distribution")
    return json.dumps(dict(rows=result, csv=table), ensure_ascii=False,
                      separators=(",", ":")).replace("<", r"\u003c")


PAGE = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>3FS · Earliest feasible window</title>
<style>
:root{--ink:#211e38;--sub:#535169;--line:#dcdbe8;--board:#272047;--violet:#5239b3;--paper:#f5f5fa}
*{box-sizing:border-box}html{background:var(--paper);color:var(--ink);font:16px/1.52 "Segoe UI","Microsoft YaHei",Arial,sans-serif;font-variant-numeric:tabular-nums}
body,h1,h2,h3,p,ol{margin:0}button,select,a{font:inherit;color:inherit}a{color:var(--violet);text-underline-offset:.2em}button,select{background:white;border:1px solid #aba7c2;min-height:42px;border-radius:7px;cursor:pointer;padding:7px 13px;font-weight:600}
button:hover,select:hover{background:#ece9fe;border-color:var(--violet)}
:focus-visible{outline:3px solid #8546db;outline-offset:3px}
main,header,footer{width:min(1150px,92%);margin:auto}
header,footer,.actions,.filters,.switch{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,footer{justify-content:space-between}
header{padding:21px 0 16px;border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:11px;font-weight:650}
.brand svg{width:32px;height:32px}.switch{gap:0;border:1px solid #aba7c2;border-radius:7px;overflow:hidden}
.switch button{border:none;border-radius:0;min-height:36px;font-size:.89rem}.switch :focus-visible{outline-offset:-4px;outline-color:#d17030}
.switch [aria-pressed=true],.primary{background:var(--violet);color:#fff;border-color:var(--violet)}.primary:hover{background:#3d268e}
h1{font-size:clamp(1.85rem,3.65vw,2.9rem);line-height:1.13;letter-spacing:-.032em;margin:24px 0 10px}
html:lang(zh) h1{letter-spacing:.01em}
h2{font-size:1.32rem;line-height:1.3;letter-spacing:-.015em}h3{font-size:1.03rem;line-height:1.36}
p,.note{color:var(--sub)}.lead{max-width:80ch;font-size:1.04rem}
.workspace{display:grid;grid-template-columns:minmax(0,1.13fr) minmax(0,1fr);gap:22px;align-items:start;margin:22px 0}
article,aside{min-width:0}
.filters{gap:14px;margin-bottom:16px}.filters label{display:grid;gap:4px;color:var(--sub);font-size:.89rem;font-weight:600}
.filters select{color:var(--ink);font-size:1rem;min-width:110px}
.filters button{align-self:flex-end;margin-left:auto;font-size:.9rem}
.answer{border-radius:13px;background:white;border:1px solid var(--line);overflow:hidden}
.inside{padding:20px 22px}
#summary{color:var(--violet);font-weight:700;font-size:1.55rem;line-height:1.23}
#params{font-size:.95rem;margin-top:6px}
.steps{list-style:none;padding:0}
.steps li{border-top:1px solid var(--line);padding:14px 22px;display:grid;grid-template-columns:96px 1fr;column-gap:15px;align-items:baseline}
.steps li.good{background:#e3f6ef}.steps li.unused{background:#f8f8fb}
.step{grid-row:1/3;font-size:.86rem;color:var(--sub)}.step b{display:block;font-size:1.23rem;color:var(--ink);margin-top:2px}
.steps p{font-size:.91rem;margin-top:4px}.good h3{color:#0b604e}.unused h3{color:var(--sub)}
.actions{margin-top:14px;gap:10px}.actions button{font-size:.94rem}.note{font-size:.9rem;margin-top:12px}
aside{background:var(--board);color:white;border-radius:14px;padding:19px 22px}
aside p{color:#ddd9f1;font-size:.89rem;margin:6px 0}.legend{display:grid;grid-template-columns:repeat(3,1fr);margin-top:13px;gap:6px}
.legend span{font-size:.86rem;display:flex;gap:6px;align-items:center;flex-wrap:wrap}.legend b{font-size:1.04rem}
.legend i{width:11px;height:11px;border-radius:2px}
#map{display:block;width:100%;height:auto;margin:6px 0;touch-action:manipulation}
#map rect[data-id]{cursor:pointer;stroke:var(--board);stroke-width:1.6px}
#map rect[data-id]:hover{stroke:white;stroke-width:2px}#map:focus-visible{outline-color:white}
#map text{font:14px "Segoe UI",Arial,sans-serif;fill:#dfdaf3}
#map .picked{stroke:white;stroke-width:2.3;fill:none;pointer-events:none}
#map .mark{fill:var(--board);pointer-events:none}
#map .big{font-size:23px;fill:white;font-weight:650}#map .small{font-size:15px}
#cursor{color:white;font-weight:600;margin:0}
.sampling{border-top:1px solid var(--line);display:grid;grid-template-columns:1fr 1fr;gap:36px;padding:23px 0}
.sampling p{margin:7px 0 13px}.histline{display:grid;grid-template-columns:102px 1fr 55px;gap:12px;align-items:center;margin:6px 0;font-size:.93rem}
.track{height:13px;border-radius:3px;background:#e3e1ef;overflow:hidden}.fill{display:block;height:100%;background:var(--violet)}.histline b{text-align:right}
details{background:white;border:1px solid var(--line);border-radius:9px;padding:11px 14px;margin-top:16px}
summary{cursor:pointer;color:var(--violet);font-weight:600}
#groups{max-height:260px;overflow:auto;padding:8px 2px;overflow-wrap:anywhere}
#groups li{display:flex;gap:14px;font-size:.91rem;border-top:1px solid var(--line);padding:6px 0}
#groups b{color:var(--sub);min-width:3.2em}
code{display:block;background:#e8e6f5;font: .9rem/1.6 Consolas,monospace;padding:12px;overflow-wrap:anywhere;border-radius:7px}
footer{border-top:1px solid var(--line);padding:18px 0 32px;font-size:.92rem}
@media(max-width:900px){.workspace{grid-template-columns:1fr}.sampling{grid-template-columns:1fr;gap:22px}main,header,footer{width:min(94%,640px)}}
@media(max-width:500px){
body{font-size:.96rem}main,header,footer{width:92%}header{padding:13px 0}.brand{font-size:.87rem;gap:6px}.brand svg{width:24px;height:24px}.switch button{padding:6px 9px}
h1{margin-top:19px}.lead{font-size:.96rem}.filters{gap:9px}.filters label{flex:1}.filters select{min-width:0;width:100%}.filters button{margin-left:0}
.inside,aside{padding:15px}.steps li{padding:12px 14px;grid-template-columns:65px 1fr;gap:2px 10px}
.step{font-size:.79rem}.step b{font-size:1.1rem}.steps h3{font-size:.99rem}
#summary{font-size:1.3rem}.legend span{gap:4px;font-size:.78rem}.legend b{font-size:.94rem}
#map .small{font-size:18px}#map text{font-size:18px}.actions button{flex:1;min-width:max-content}.histline{grid-template-columns:88px 1fr 42px;gap:9px}
}
</style>
<header>
<div class="brand"><svg aria-hidden="true" viewBox="0 0 36 36"><rect width="36" height="36" rx="7" fill="#272047"/><path stroke="#97dfcd" stroke-width="5" d="M7 10h6M7 18h14M7 26h22"/><path stroke="#ffba91" stroke-width="5" d="M23 18h6M15 10h6"/></svg><span id="brand"></span></div>
<div class="switch" role="group" aria-label="Language / 语言"><button id="en" lang="en" aria-pressed="true">English</button><button id="zh" lang="zh-CN" aria-pressed="false">中文</button></div>
</header>
<main>
<h1 id="headline"></h1><p class="lead" id="intro"></p>
<div class="workspace">
<article>
<div class="filters"><label><span id="diskLabel"></span><select id="v"></select></label><label><span id="widthLabel"></span><select id="k"></select></label><button id="example"></button></div>
<div class="answer" aria-live="polite" aria-atomic="true">
<div class="inside"><h2 id="summary"></h2><p id="params"></p></div>
<ol class="steps" id="steps"></ol></div>
<div class="actions"><button class="primary" id="json"></button><button id="csv"></button></div>
<p class="note" id="boundary"></p>
<details id="why"><summary id="rectangleTitle"></summary><p class="note" id="rectangleHelp"></p></details>
</article>
<aside>
<h2 id="mapTitle"></h2><div class="legend" id="legend"></div>
<svg id="map" viewBox="0 0 490 412" tabindex="0" role="group" aria-describedby="hint"></svg>
<p id="cursor"></p><p id="hint"></p>
</aside>
</div>
<div class="sampling">
<section><h2 id="histTitle"></h2><p id="explainHist"></p><div id="hist"></div>
<details><summary id="groupTitle"></summary><p class="note" id="indexing"></p><ol tabindex="0" id="groups"></ol></details></section>
<section><h2 id="verify"></h2><p id="instructions"></p>
<code id="cmd"></code><p id="meaning" class="note"></p>
<a href="https://github.com/VelVet8418/ai-eval-replays/blob/main/3fs/intersections/retries/README.md" target="_blank" rel="noopener noreferrer" id="evidence"></a>
</section></div>
</main>
<footer><span id="footer"></span><a href="#headline" id="top"></a></footer>
<script id="data" type="application/json">__DATA__</script>
<script>
'use strict';
const {rows,csv}=JSON.parse(document.getElementById('data').textContent);
const el=id=>document.getElementById(id);
const text=(id,value)=>el(id).textContent=value;
let zh=false, v=15,k=5;
const tr=(en,cn)=>zh?cn:en;
const current=()=>rows[v+','+k];
const ord=i=>tr(['First','Second','Third'][i],['第一','第二','第三'][i]);
const proof={
 gram:['The required Gram determinant is not a square.','行格拉姆矩阵的行列式不可能是整数平方。'],
 mod3:['The required subspace cannot exist modulo three.','模 3 的维数与行列式条件互相矛盾。'],
 matching:['The forced matching contradicts the neighbor counts.','强制配对与相邻关系计数矛盾。'],
 cycles:['No cycle decomposition passes the necessary correlation tests.','所有循环分拆均未通过必要的相关性检查。'],
 forced:['One extra shared group forces the first window’s constraints again.','每盘只有一次额外重合，仍须满足第一窗的约束。'],
 coverage:['Group pairs cannot cover enough disks with two triple overlaps.','组对覆盖不了所有与两个邻盘各重合三次的盘。'],
 eleven:['Exhausting the possible memberships in 11 groups rules out every case.','枚举 11 个组的成员关系后，没有剩余情形。'],
 double:['The cycle and double-edge arguments exclude every decomposition.','循环与重边证明排除了所有可能分拆。'],
 ten:['No assignment survives the ten-group enumeration.','十组枚举排除了所有成员分配。']
};
function fill(id,lo,hi,value){
 const s=el(id); s.replaceChildren();
 for(let i=lo;i<=hi;i++)s.add(new Option(i,i));
 s.value=value;
}
function draw(){
 const d=current(),a=d.attempt,count=v*(v-1)/2;
 text('summary',tr('Earliest fit · window '+(a+1),ord(a)+'窗最早可行'));
 text('params',tr(d.b+' groups of '+k+' disks. Each disk belongs to '+d.r+' groups.',d.b+' 个组，每组 '+k+' 盘。每盘属于 '+d.r+' 个组。'));
 el('steps').innerHTML=d.windows.map(([lo,hi,id,max],i)=>{
   if(i>=2*d.q)return '<li class="unused"><div class="step">'+tr(ord(i)+' window',ord(i)+'窗')+
     '<b>—</b></div><h3>'+tr('Not scheduled','不在调度范围')+'</h3><p>'+
     tr('For q = 1, the schedule has at most two windows.','q = 1 时，程序最多调度两个窗口。')+'</p></li>';
   const heading=id==='layout'?tr('Layout verified','布局已验证'):id==='unused'?tr('Unused','未使用'):tr('Impossible','不可能');
   let message;
   if(id==='layout')message=tr('All '+count+' disk pairs satisfy these bounds.','全部 '+count+' 对磁盘的重合数都在范围内。');
   else if(id==='unused')message=tr('An earlier window already has a layout.','更早的窗口已有可行布局。');
   else if(id==='rectangle')message=tr('Doubled rectangle count must be at least '+d.minimum+' by groups, but at most '+max+' by disks.','矩形数的两倍按组计至少为 '+d.minimum+'，按盘计至多为 '+max+'。');
   else message=tr(...proof[id]);
   return '<li class="'+(id==='layout'?'good':id==='unused'?'unused':'bad')+'"><div class="step">'+tr(ord(i)+' window',ord(i)+'窗')+'<b>'+lo+'–'+hi+'</b></div><h3>'+heading+'</h3><p>'+message+'</p></li>';
 }).join('');
 el('why').hidden=!d.windows.some(w=>w[2]==='rectangle');
 text('json',tr('Download layout JSON','下载布局 JSON'));
 text('cmd','python -I -B -S -X utf8 verify.py --layout layout-'+v+'-'+k+'.json');
 el('groups').scrollTop=0;
 text('groupTitle',tr('Inspect all '+d.b+' groups','查看全部 '+d.b+' 个组'));
 el('groups').innerHTML=d.groups.map((g,i)=>'<li><b>#'+i+'</b><span>'+g.join(', ')+'</span></li>').join('');
 text('explainHist',tr('How many of the '+count+' disk pairs share each number of groups in this layout?', '按共同所属的组数，统计这份布局中的 '+count+' 对磁盘。'));
 const [l,h]=d.windows[a];
 el('hist').innerHTML=Array.from({length:h-l+1},(_,i)=>{
   const n=d.hist[i+l]||0;
   return '<div class="histline"><span>'+tr((i+l)+' shared',(i+l)+' 次重合')+'</span><div class="track"><span class="fill" style="width:'+n/count*100+'%"></span></div><b>'+n+'</b></div>';
 }).join('');
 text('cursor',tr(v+' disks, '+k+' per group. '+ord(a)+' window.',v+' 盘，每组 '+k+' 盘。'+ord(a)+'窗。'));
 const x=32+(k-2)*15, y=27+(v-3)*12;
 el('selection').setAttribute('transform','translate('+x+' '+y+')');
 el('map').setAttribute('aria-label',el('cursor').textContent);
}
function select(n,m){
 v=Math.min(32,Math.max(3,n)); k=Math.min(v-1,Math.max(2,m));
 el('v').value=v; fill('k',2,v-1,k);draw();
}
function chart(){
 const colors=['#97dfcd','#c3b4ff','#ffba91'];
 const nums=[0,0,0];
 let img='';
 for(const d of Object.values(rows)){
    nums[d.attempt]++;
    const x=32+(d.k-2)*15, y=27+(d.v-3)*12;
    const name=tr(d.v+' disks, width '+d.k+' · '+ord(d.attempt)+' window',d.v+' 盘，每组 '+d.k+' 盘 · '+ord(d.attempt)+'窗');
    img+='<rect x="'+x+'" y="'+y+'" width="15" height="12" rx="2" fill="'+colors[d.attempt]+'" data-id="'+d.v+','+d.k+'"><title>'+name+'</title></rect>';
 }
 for(const i of [3,8,14,20,26,32])img+='<text text-anchor="end" x="24" y="'+(36+(i-3)*12)+'">'+i+'</text>';
 for(const i of [2,7,13,19,25,31])img+='<text text-anchor="middle" x="'+(39+(i-2)*15)+'" y="405">'+i+'</text>';
 img+='<text class="big" x="480" y="46" text-anchor="end">'+tr('465 layouts','465 种布局')+'</text>';
 img+='<text class="small" x="480" y="75" text-anchor="end">'+tr('Rows · disks (v)','每行 · 盘数 v')+'</text>';
 img+='<text class="small" x="480" y="99" text-anchor="end">'+tr('Columns · width (k)','每列 · 每组盘数 k')+'</text>';
 img+='<g id="selection"><rect class="picked" x="-.6" y="-.6" width="16.2" height="13.2" rx="2"/><circle class="mark" cx="7.5" cy="6" r="3.2"/></g>';
 el('map').innerHTML=img;
 el('legend').innerHTML=nums.map((n,i)=>'<span><i style="background:'+colors[i]+'"></i>'+tr(ord(i),ord(i)+'窗')+' <b>'+n+'</b></span>').join('');
}
function language(value){
 zh=value;
 document.documentElement.lang=zh?'zh-CN':'en';
 el('en').setAttribute('aria-pressed',String(!zh)); el('zh').setAttribute('aria-pressed',String(zh));
 const labels={
 brand:['3FS · Disk placement','3FS · 磁盘布局'],
 headline:['Which window works first?','哪个窗口最早可行？'],
 intro:['A window sets the minimum and maximum number of groups shared by any two disks. Select the disk count and group width to see when a layout first fits.','一个窗口规定任意两盘至少和至多共同属于几个组。选定盘数和每组盘数，查看最早满足条件的窗口。'],
 diskLabel:['Disks (v)','盘数 v'],widthLabel:['Disks per group (k)','每组盘数 k'],example:['Try 15 × 5','示例 15 × 5'],
 csv:['All 465 rows · CSV','全部 465 行 CSV'],
 mapTitle:['Earliest feasible window','最早可行窗口'],
 hint:['Pick a cell or focus the map and use the arrow keys. The selectors give the same choices.','点选格子，或聚焦图表后用方向键移动。也可以用选框选择。'],
 boundary:['Binary EC, automatic degree, both bounds, sequential retries. This page uses recorded layouts and mathematical exclusions. A timeout cannot prove impossibility.','适用范围为二元 EC、自动确定每盘组数、保留上下界、顺序重试。本页展示已有布局和数学证明。求解超时不能证明无解。'],
 rectangleTitle:['What does a rectangle count?','为什么要数矩形？'],
 rectangleHelp:['A rectangle is a pair of disks that both appear in the same two groups. Pick two disks first or two groups first and the total must agree. If the minimum from groups exceeds the maximum from disks, no layout can fit. Both displayed counts are doubled.','选两块盘和两个组，若两块盘都在这两个组里，就构成一个矩形。先选盘或先选组，数出的总数应相同。若按组算的下限超过按盘算的上限，该窗口就无解。上表两边的计数都乘了 2。'],
 histTitle:['Disk pairs by overlap','盘对重合数分布'],
 indexing:['Group and disk IDs start at zero, as in the JSON.','组号与盘号均从 0 开始，与 JSON 一致。'],
 verify:['Check the layout offline','离线复核布局'],
 instructions:['Save the JSON next to verify.py in 3fs/intersections/retries. Run this command there with Python 3.10 or later.','把下载的 JSON 放在 3fs/intersections/retries 目录中的 verify.py 旁边。在该目录用 Python 3.10 或更新版本执行下方命令。'],
 meaning:['The JSON uses attempt 0, 1 or 2 for the first, second or third window. Checking a layout proves it fits. Earlier exclusions need the separate arguments linked below.','JSON 中 attempt 为 0、1、2，分别表示第一、二、三窗。验证布局能证明该窗可行。更早窗口为何无解，请查阅下方的独立证明。'],
 evidence:['Read the evidence on GitHub (online)','在 GitHub 查看证明（需联网）'],
 footer:['Independent 3FS study · Disk counts 3–32','3FS 独立研究 · 覆盖 3 至 32 盘'],
 top:['Back to top','返回顶部']
 };
 for(const [id,pair] of Object.entries(labels))text(id,tr(...pair));
 document.title='3FS · '+el('headline').textContent;
 el('evidence').href='https://github.com/VelVet8418/ai-eval-replays/blob/main/3fs/intersections/retries/'+tr('README.md','README.zh-CN.md');
 chart();draw();
}
function download(name,content,type){
 const url=URL.createObjectURL(new Blob([content],{type}));
 const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(url),10000);
}
el('json').onclick=()=>{
 const {attempt,groups}=current();
 download('layout-'+v+'-'+k+'.json',JSON.stringify({v,k,attempt,groups})+'\n','application/json');
};
el('csv').onclick=()=>download('earliest.csv',csv,'text/csv;charset=utf-8');
el('map').onclick=e=>{
 const id=e.target.closest('[data-id]')?.dataset.id;
 if(id)select(...id.split(',').map(Number));
};
el('map').onkeydown=e=>{
 if(e.ctrlKey||e.altKey||e.metaKey)return;
 const next={ArrowRight:[v,k+1],ArrowLeft:[v,k-1],ArrowUp:[v-1,k],ArrowDown:[v+1,k],Home:[v,2],End:[v,v-1]}[e.key];
 if(next){e.preventDefault();select(...next)}
};
el('v').onchange=e=>select(Number(e.target.value),k);
el('k').onchange=e=>select(v,Number(e.target.value));
el('example').onclick=()=>select(15,5);
el('en').onclick=()=>language(false);el('zh').onclick=()=>language(true);
fill('v',3,32,v);fill('k',2,v-1,k);
language(navigator.language.toLowerCase().startsWith('zh'));
</script>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without writing")
    opt = parser.parse_args()
    html = PAGE.replace("__DATA__", data()).encode("utf8")
    target = HERE / "index.html"
    if opt.check:
        if target.read_bytes().replace(b"\r\n", b"\n") != html:
            raise SystemExit("index.html differs. Run build.py to rebuild.")
    else:
        target.write_bytes(html)
    print(f"Checked 465 layouts and windows. {len(html):,} bytes.")


if __name__ == "__main__":
    main()
