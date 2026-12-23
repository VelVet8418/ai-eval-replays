"""Build the offline 3FS paired timing viewer with Python 3.10+."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("batch host phase v k r b pair first base_wall_ns fixed_wall_ns "
          "base_cpu_ns fixed_cpu_ns").split()
SMALL = {(5, 3), (8, 4), (15, 5), (22, 8), (32, 2), (32, 10), (32, 31)}


def build():
    raw = (HERE / "timings.csv").read_bytes().replace(b"\r\n", b"\n").decode("ascii")
    rows = csv.DictReader(raw.splitlines(), strict=True)
    if rows.fieldnames != FIELDS:
        raise ValueError("Unexpected CSV columns")
    series = defaultdict(list)
    for row in rows:
        if set(row) != set(FIELDS):
            raise ValueError("Unexpected CSV fields")
        for key in FIELDS:
            if key not in ("host", "phase", "first"):
                value = row[key]
                if not value or not value.isdigit() or int(value) >= 2**53:
                    raise ValueError(f"Invalid {key}")
                row[key] = int(value)
        batch, host, phase, v, k, r, b, pair, first, left, right, *_ = row.values()
        if not (left > 0 and right > 0 and v*r == k*b and r > 0
                and first == ("base" if pair % 2 else "fixed")):
            raise ValueError("Invalid shape, arm order or wall time")
        series[batch, host, phase, v, k].append((pair, r, b))
    batches = {key[0] for key in series}
    if batches not in ({1}, {1, 2}):
        raise ValueError("Expected one or two batches")
    expected = {(n, host, phase, v, k) for n in batches for host in ("linux", "windows")
                for phase in ("validation", "method")
                for v, k in (SMALL | {(127, 5)} if host == "linux" else SMALL)}
    if set(series) != expected:
        raise ValueError("Missing or unexpected timing series")
    for (_, _, phase, v, k), items in series.items():
        count = 4 if phase == "validation" else 6 if v == 127 else 8
        r = next(d for d in range(1, 100) if v*d % k == 0 and d*(k-1) >= v-1)
        if sorted(items) != [(i, r, v*r//k) for i in range(1, count+1)]:
            raise ValueError("Missing pair or inconsistent placement")
    return PAGE.replace("@@CSV@@", json.dumps(raw).replace("<", "\\u003c")).encode("utf8")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>3FS paired timings</title>
<style>
*{box-sizing:border-box}
:root{--ink:#13294a;--blue:#143e91;--muted:#455c77;--pale:#eff4f8;--line:#c6d4e1;--teal:#006960;--rust:#984000}
body{margin:0;color:var(--ink);background:white;font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header,footer{width:min(1080px,92%);margin:auto}
header,footer,.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{padding:14px 0;border-bottom:1px solid var(--line)}
header strong{font-size:19px;margin-right:auto}
header strong:before{content:"";display:inline-block;vertical-align:middle;width:24px;height:20px;margin-right:10px;background:repeating-linear-gradient(110deg,#143e91 0 3px,transparent 3px 5px)}
button,select,.download{font:inherit;font-weight:550;color:var(--ink);border:1px solid #839ab3;background:white;border-radius:5px;min-height:44px;padding:8px 13px;cursor:pointer;max-width:100%}
button:hover,select:hover,.download:hover{background:#e5effc}
button:disabled{opacity:.45;cursor:default}
:focus-visible{outline:3px solid var(--rust);outline-offset:3px}
a{color:var(--blue);text-underline-offset:3px}
h1,h2,p,figure{margin:0}
h1{font-size:clamp(29px,3.8vw,43px);line-height:1.13;letter-spacing:-.03em;margin:25px 0 10px}
h2{font-size:21px;line-height:1.3}
p,small{color:var(--muted)}
small,.note,figcaption{font-size:14px}
#intro{max-width:82ch}
.filters{display:grid;grid-template-columns:1fr 1.4fr 1fr;gap:16px;margin:22px 0 8px}
label{display:grid;font-weight:600;font-size:14px;gap:5px;min-width:0}
select{width:100%;font-size:16px}
#context{font-size:15px}
.stages{display:grid;grid-template-columns:1fr 1fr;margin-top:20px;gap:0}
.stages button{display:flex;align-items:center;justify-content:space-between;text-align:left;gap:6px;border-radius:0;border-color:var(--line);padding:12px 18px;color:var(--muted);font-size:17px}
.stages button[aria-pressed=true]{background:var(--blue);color:white;border-color:var(--blue)}
.stages strong{font-size:26px;letter-spacing:-.02em}
.stages small{display:block;font-size:13px;color:inherit;font-weight:400}
#scope{margin:10px 0 4px;max-width:105ch}
#cpuSummary{font-size:15px;color:var(--ink);margin-bottom:13px}
#caution{border-left:4px solid #bb5604;background:#fff4e7;color:#6b310a;padding:10px 14px;margin:0 0 14px;font-size:15px}
#cpuPair{font-size:14px}
.panel{display:grid;grid-template-columns:minmax(0,1.85fr) minmax(275px,1fr);border-block:1px solid var(--line)}
figure{min-width:0;padding:20px 24px 16px 0}
figure .row{justify-content:space-between;margin-bottom:6px}
#chart{display:block;width:100%;height:239px;overflow:visible;touch-action:manipulation}
#chart text{font:13px system-ui,"Microsoft YaHei",sans-serif;fill:var(--muted)}
#chart .hit{cursor:pointer;outline:none}
#chart .hit:hover .stripe{fill:#e8f0f9}
#chart .hit:focus-visible .stripe{stroke:var(--rust);stroke-width:2}
#chart .hit[aria-pressed=true] .stripe{fill:#dfeaf7}
#chart .hit[aria-pressed=true] text{fill:var(--blue);font-weight:700}
#chart .hit[aria-pressed=true] .dot{stroke:#fff;stroke-width:2}
.legend{font-size:14px;color:var(--muted);gap:8px 15px}
#dot:before,#square:before,#dash:before{content:"";display:inline-block;vertical-align:middle;margin-right:7px}
#dot:before,#square:before{width:11px;height:11px;border-radius:50%;background:var(--blue)}
#square:before{border-radius:1px;transform:rotate(45deg);background:var(--teal)}
#dash:before{width:21px;border-top:2px dashed var(--rust)}
figcaption{margin-top:9px;color:var(--muted)}
aside{background:var(--pale);padding:18px 21px;min-width:0;display:flex;flex-direction:column;justify-content:center;gap:12px}
aside .row{justify-content:space-between}
aside button{min-width:44px}
#which{margin-right:auto;font-size:21px}
#selected{color:var(--blue);font-size:25px;font-weight:700}
#first{font-size:14px}
.bar{margin-top:5px;background:#d9e2ec;height:11px}
.bar div{height:100%;background:var(--blue)}
#fbar{background:var(--teal)}
#range{font-size:14px}
#outlier{align-self:stretch;font-size:14px}
#methodology{margin:20px 0}
#methodology p{max-width:95ch;margin:8px 0}
summary{cursor:pointer;font-weight:650;padding:10px 0;font-size:18px}
#data{margin:20px 0}
#data .row{justify-content:space-between}
.download{display:inline-flex;align-items:center;gap:9px;text-decoration:none}
.download:before{content:"↓";font-size:19px}
table{width:100%;border-collapse:collapse;text-align:right;margin:10px 0}
th,td{padding:7px 10px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
th{font-size:14px;font-weight:600}
td button{padding:4px 12px;min-width:44px}
tr.active{background:#e5eef9}
td:last-child{font-weight:700}
.slow{color:var(--rust)}
footer{padding:17px 0 35px;border-top:1px solid var(--line);justify-content:space-between}
@media(max-width:800px){
.panel{grid-template-columns:1fr}
figure{padding-right:0}
aside{display:grid;grid-template-columns:1fr 1fr;gap:10px 21px}
aside>*{min-width:0}
.stages button{font-size:15px}
}
@media(max-width:600px){
header{padding:10px 0;gap:6px}
header strong{font-size:16px}
h1{margin-top:19px}
.filters{grid-template-columns:1fr 1fr;gap:10px}
.filters label:nth-child(2){grid-column:1/-1;grid-row:1}
.stages button{display:block;padding:10px;font-size:14px;overflow-wrap:anywhere}
.stages strong{display:block;font-size:22px}
.stages small{font-size:12px}
#scope,body{font-size:15px}
#chart{height:210px}
aside{display:flex;gap:10px;padding:15px}
#data .row{align-items:stretch}
#data .row>*{width:100%}
.download{justify-content:center}
table{font-size:14px}
th,td{padding:6px 3px;font-size:13px}
th{white-space:normal;overflow-wrap:anywhere}
td button{padding:3px 6px}
td:nth-child(2),th:nth-child(2){display:none}
}
</style>
</head>
<body>
<header><strong>3FS <span id="brand"></span></strong><button id="lang" type="button"></button></header>
<main>
<h1 id="heading"></h1><p id="intro"></p>
<noscript>Enable JavaScript to explore the embedded data. 请开启 JavaScript 查看内嵌数据。</noscript>
<div class="filters">
<label><span id="hostLabel"></span><select id="host"><option value="linux">Linux</option><option value="windows">Windows</option></select></label>
<label><span id="caseLabel"></span><select id="case"></select></label>
<label><span id="batchLabel"></span><select id="batch"></select></label>
</div>
<p id="context" role="status"></p>
<div class="stages" role="group" id="stages">
<button id="validation"><span><span id="validLabel"></span><small>validate_incidence</small></span><strong id="vmed"></strong></button>
<button id="method"><span><span id="methodLabel"></span><small>get_peer_traffic</small></span><strong id="mmed"></strong></button>
</div>
<p id="scope"></p><p id="cpuSummary" role="status"></p><p id="caution" hidden></p>
<div class="panel">
<figure>
<div class="row"><h2 id="plotTitle"></h2><span id="n"></span></div>
<div class="row legend"><span id="dot"></span><span id="square"></span><span id="dash"></span></div>
<svg id="chart" role="group" aria-labelledby="plotTitle" aria-describedby="hint"></svg>
<figcaption id="hint"></figcaption>
</figure>
<aside id="details">
<div class="row"><h2 id="which"></h2><button id="prev">←</button><button id="next">→</button></div>
<div role="status"><span id="selected"></span> <span id="first"></span></div>
<div><div class="row"><span id="baseLabel"></span><strong id="base"></strong></div><div class="bar"><div id="bbar"></div></div></div>
<div><div class="row"><span id="fixedLabel"></span><strong id="fixed"></strong></div><div class="bar"><div id="fbar"></div></div></div>
<p id="cpuPair"></p><p id="range"></p><button id="outlier"></button>
</aside>
</div>
<section id="data">
<div class="row"><h2 id="tableTitle"></h2><a class="download" id="download" download="timings.csv"></a></div>
<table aria-labelledby="tableTitle">
<thead><tr><th id="pairCol" scope="col"></th><th id="orderCol" scope="col"></th><th id="leftCol" scope="col"></th><th id="rightCol" scope="col"></th><th id="ratioCol" scope="col"></th></tr></thead>
<tbody id="body"></tbody>
</table>
<p id="note" class="note"></p>
</section>
<details id="methodology"><summary id="how"></summary><p id="protocol"></p><p id="workers"></p><p id="clock"></p><p id="limits"></p></details>
</main>
<footer><a id="readme"></a><span class="note" id="source"></span></footer>
<script>
"use strict";
const raw=@@CSV@@;
const [header,...lines]=raw.trimEnd().split("\n");
const fields=header.split(",");
const data=lines.map(line=>Object.fromEntries(line.split(",").map((s,i)=>[fields[i],isNaN(+s)?s:+s])));
const $=id=>document.getElementById(id);
const put=(id,s)=>{$(id).textContent=s};
const ratio=d=>d.base_wall_ns/d.fixed_wall_ns;
const fmt=x=>x.toFixed(2)+"×";
const cpuRatio=d=>d.base_cpu_ns/d.fixed_cpu_ns;
const seconds=ns=>(ns/1e9).toFixed(2);
const ms=x=>(x/1e6).toLocaleString("en-US",{minimumFractionDigits:3,maximumFractionDigits:3});
const batches=[...new Set(data.map(d=>d.batch))].sort((a,b)=>b-a);
const shapes=[...new Set(data.map(d=>d.v+"-"+d.k))].sort((a,b)=>parseInt(b)-parseInt(a));
let zh=/^zh/i.test(navigator.language), phase="validation", current=[], selected=0, med=0, far=0;
const t=(en,cn)=>zh?cn:en;
function median(rows,metric=ratio){
  const a=rows.map(metric).sort((a,b)=>a-b), h=a.length>>1;
  return (a[h-1]+a[h])/2;
}
function first(d){return d.first==="base"?t("Original first","原版先跑"):t("Patch first","补丁版先跑")}
function filtered(p){
  return data.filter(d=>d.host===$("host").value && d.phase===p && d.batch===+$("batch").value &&
    d.v+"-"+d.k===$("case").value).sort((a,b)=>a.pair-b.pair);
}
function language(){
  document.documentElement.lang=zh?"zh-CN":"en";
  document.title=t("3FS paired timings","3FS 配对计时");
  $("lang").lang=zh?"en":"zh-CN";
  const words={
    lang:["中文","English"],brand:["Peer traffic timings","盘对流量计时"],
    heading:["How long does placement validation take?","校验一份布局需要多久？"],
    intro:["Compare the original and patched code on the same supplied layout. Each figure below is the median of paired wall-time ratios, original divided by patch. No solver ran.",
      "比较原版与补丁版在同一份给定布局上的耗时。下方两个阶段均先逐对计算原版实际耗时与补丁版耗时之比，再取中位数。全程未启动求解器。"],
    hostLabel:["Platform","平台"],caseLabel:["Placement","布局"],batchLabel:["Batch","轮次"],
    validLabel:["Validate a layout","校验布局"],methodLabel:["Compute traffic only","单独计算流量"],
    plotTitle:["Wall-time ratio by pair","每对的实际耗时比"],
    dot:["Original first","原版先跑"],square:["Patch first","补丁版先跑"],dash:["Median","中位数"],
    baseLabel:["Original","原版"],fixedLabel:["Patch","补丁版"],
    tableTitle:["Paired wall times","逐对实际耗时"],pairCol:["Pair","配对"],orderCol:["Order","顺序"],
    leftCol:["Original (ms)","原版（毫秒）"],rightCol:["Patch (ms)","补丁版（毫秒）"],ratioCol:["Ratio","比值"],
    how:["Method, scheduling and clock precision","计时方法、并发条件与时钟精度"],
    protocol:["One warm-up pair is omitted. Each measured pair runs both versions in turn, alternating which runs first. Each ratio uses unrounded wall times. The median averages the two middle ratios. All observations remain visible.",
      "先预热一对，不计入样本。每对按顺序运行两个版本，轮流先跑。用未舍入的实际耗时逐对相除，取中间两个比值的平均数作为中位数。所有观测均保留。"],
    workers:["Linux used shared CPU resources. Up to two small-case jobs could overlap. For 127 disks, both phases started together in batch 1 and ran sequentially in batch 2. Windows ran small cases only, one job at a time. Other work can affect elapsed time.",
      "Linux 使用共享 CPU。小例最多两个任务并发。127 盘的两个阶段在第 1 轮同时启动，第 2 轮串行。Windows 仅运行小例，均为单路。其他负载会影响实际耗时。"],
    clock:["The CSV records elapsed time and process CPU time in nanoseconds. Clock resolution can be coarser. Short Windows CPU readings can be zero. The plot uses elapsed time only.",
      "CSV 以纳秒记录实际耗时和进程 CPU 时间，时钟分辨率可能较粗。Windows 的短任务可能记录为零 CPU 时间。图中只用实际耗时。"],
    limits:["Both versions used CPU only. The timed calls exclude the warm-up, garbage collection before each call and separate output comparisons. These measurements do not estimate solver performance, recovery throughput or cluster reliability.",
      "两版都只使用 CPU，未使用 GPU。计时不含预热、每次调用前的垃圾回收和另行执行的输出比对。数据不能推断求解速度、恢复吞吐量或集群可靠性。"],
    hint:["Choose a point or use the arrows to inspect a pair. The vertical scale adjusts to the sample. Below 1× the patch took longer.",
      "点选散点或用方向键查看配对。纵轴随样本范围调整。低于 1× 表示补丁版更慢。"],
    note:["Ratios use the raw nanosecond values. The CSV includes every platform, batch, placement and phase. The detail button selects the largest absolute difference from this phase’s median ratio.",
      "比值由原始纳秒值计算。CSV 包含全部平台、轮次、布局与阶段。详情按钮定位到与当前阶段中位数绝对差最大的比值。"],
    readme:["Read the experiment notes on GitHub","在 GitHub 查看实验说明"],source:["CPU only · No GPU or solver","仅使用 CPU，未使用 GPU 或求解器"]
  };
  for(const [id,w] of Object.entries(words))put(id,t(...w));
  $("stages").setAttribute("aria-label",t("Timed phase","计时阶段"));
  $("prev").setAttribute("aria-label",t("Previous pair","上一对"));
  $("next").setAttribute("aria-label",t("Next pair","下一对"));
  $("readme").href="https://github.com/VelVet8418/ai-eval-replays/blob/main/3fs/traffic/"+t("README.md","README.zh-CN.md");
  put("download",t("All "+data.length+" pairs as CSV","下载全部 "+data.length+" 对 CSV"));
  const old=$("batch").value;
  $("batch").replaceChildren(...batches.map(n=>new Option(t("Batch "+n,"第 "+n+" 轮"),n)));
  if(old)$("batch").value=old;
  choices();
}
function choices(){
  const id=$("case").value;
  const available=shapes.filter(s=>$("host").value==="linux" || !s.startsWith("127-"));
  $("case").replaceChildren(...available.map(s=>{
    const [v,k]=s.split("-");
    return new Option(t(v+" disks, "+k+" per group",v+" 块盘，每组 "+k+" 块"),s);
  }));
  if(available.includes(id))$("case").value=id;
}
function series(reset=true){
  const m=filtered("method"),v=filtered("validation");
  put("mmed",fmt(median(m)));put("vmed",fmt(median(v)));
  for(const id of ["validation","method"])$(id).setAttribute("aria-pressed",String(phase===id));
  current=phase==="method"?m:v;
  med=median(current);
  if(reset)selected=0;
  const d=current[0], linux=d.host==="linux";
  const schedule=!linux?t("Windows · Serial jobs · Small cases only","Windows 单路，仅小例"):
    d.v===127?(d.batch===1?t("Shared CPU · Both phases launched together","共享 CPU，两个阶段同时启动"):
      t("Shared CPU · Serial jobs","共享 CPU，单路串行")):t("Shared CPU · Up to two concurrent jobs","共享 CPU，最多两个任务并发");
  put("context",t(d.b+" groups, "+d.r+" per disk. ",d.b+" 个组，每盘参加 "+d.r+" 组。")+schedule);
  put("scope",phase==="validation"?t("Includes shape checks, building and seeding the Pyomo model, fitting the overlap window and checking the solution.",
    "包含布局形状检查、构建 Pyomo 模型、填入给定布局、调整同组次数窗口和检查解。"):
    t("Reads the ordered-pair traffic map from one prebuilt, populated model. Model construction and validation are outside this timer.",
    "在已构建并填好布局的同一模型上读取有序盘对流量。此阶段不计建模和校验。"));
  const haveCPU=current.every(r=>r.base_cpu_ns>0 && r.fixed_cpu_ns>0);
  put("cpuSummary",haveCPU?t("Median process CPU ratio for this phase  ","本阶段进程 CPU 时间配对比中位数 ")+fmt(median(current,cpuRatio)):
    t("No CPU ratio shown. At least one process clock reading was zero.","本阶段有进程 CPU 时间读数为零，故不显示 CPU 比值。"));
  const busy=phase==="method"&&d.v===127&&d.batch===2;
  $("caution").hidden=!busy;
  if(busy){
    put("caution",t("In pair 1 the original took "+seconds(d.base_wall_ns)+" s of wall time but used "+seconds(d.base_cpu_ns)+" s of process CPU time. Its "+fmt(ratio(d))+" wall-time ratio reflects one observation on a shared CPU. Use the paired median to summarize this sample.",
      "第 1 对中，原版实际耗时 "+seconds(d.base_wall_ns)+" 秒，进程 CPU 时间为 "+seconds(d.base_cpu_ns)+" 秒。该对的 "+fmt(ratio(d))+" 实际耗时比是共享 CPU 上的单次观测，不能代表典型表现。"));
    if(reset)selected=current.reduce((best,row,i)=>Math.abs(ratio(row)-med)<Math.abs(ratio(current[best])-med)?i:best,0);
  }
  put("n",t(current.length+" pairs",current.length+" 对计时"));
  far=0;
  current.forEach((x,i)=>{if(Math.abs(ratio(x)-med)>Math.abs(ratio(current[far])-med))far=i});
  put("outlier",t("Farthest from median · Pair "+(far+1),"偏离中位数最远 · 第 "+(far+1)+" 对"));
  const a=current.map(ratio);
  put("range",t("Observed range ","观测范围 ")+fmt(Math.min(...a))+" – "+fmt(Math.max(...a)));
  $("body").replaceChildren(...current.map((d,i)=>{
    const tr=document.createElement("tr"), btn=document.createElement("button");
    btn.textContent=d.pair;
    btn.setAttribute("aria-label",t("Inspect pair "+d.pair,"查看第 "+d.pair+" 对"));
    btn.onclick=()=>select(i);
    tr.insertCell().append(btn);
    for(const value of [first(d),ms(d.base_wall_ns),ms(d.fixed_wall_ns),fmt(ratio(d))])tr.insertCell().textContent=value;
    if(ratio(d)<1)tr.lastElementChild.className="slow";
    return tr;
  }));
  plot();select(selected);
}
function select(i,focus=false){
  selected=Math.min(current.length-1,Math.max(0,i));
  const d=current[selected], max=Math.max(d.base_wall_ns,d.fixed_wall_ns);
  put("which",t("Pair "+d.pair,"第 "+d.pair+" 对"));
  put("selected",fmt(ratio(d)));put("first",first(d));
  for(const [id,key] of [["base","base_wall_ns"],["fixed","fixed_wall_ns"]]){
    put(id,ms(d[key])+" ms");
    $(id[0]+"bar").style.width=(100*d[key]/max)+"%";
  }
  put("cpuPair",t("Process CPU (original / patch) ","进程 CPU 时间（原版 / 补丁版） ")+ms(d.base_cpu_ns)+" / "+ms(d.fixed_cpu_ns)+" ms");
  $("prev").disabled=selected===0;$("next").disabled=selected===current.length-1;
  const points=$("chart").querySelectorAll(".hit");
  points.forEach((point,j)=>{
    point.setAttribute("aria-pressed",String(j===selected));
    point.setAttribute("tabindex",j===selected?"0":"-1");
    const tr=$("body").rows[j];
    tr.classList.toggle("active",j===selected);
    tr.querySelector("button").setAttribute("aria-pressed",String(j===selected));
  });
  if(focus)points[selected].focus();
}
function plot(){
  const svg=$("chart"), w=svg.clientWidth, h=svg.clientHeight;
  const a=current.map(ratio), low=Math.min(...a), high=Math.max(...a);
  const pad=Math.max((high-low)*.14,med*.006);
  const start=Math.max(0,low-pad), end=high+pad;
  const X=62, dx=(w-X-2)/a.length, y=z=>17+(h-53)*(end-z)/(end-start);
  function add(parent,tag,attrs,label){
    const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
    if(label!==undefined)el.textContent=label;
    parent.append(el);return el;
  }
  svg.replaceChildren();
  for(let j=0;j<=4;j++){
    const val=start+(end-start)*j/4;
    add(svg,"line",{x1:X,x2:w,y1:y(val),y2:y(val),stroke:"#d2dce5"});
    add(svg,"text",{x:X-7,y:y(val)+4,"text-anchor":"end"},val.toFixed(end-start<.05?3:val>=100?1:2)+"×");
  }
  if(start<1 && end>1)add(svg,"line",{x1:X,x2:w,y1:y(1),y2:y(1),stroke:"#13294a"});
  const points=[];
  a.forEach((value,i)=>{
    const d=current[i], x=X+(i+.5)*dx;
    const g=add(svg,"g",{class:"hit",role:"button","aria-label":t("Pair ","第 ")+d.pair+t(", "," 对，")+fmt(value)+", "+first(d)});
    add(g,"rect",{class:"stripe",x:x-dx/2+1,y:3,width:dx-2,height:h-5,rx:4,fill:"transparent","fill-opacity":.73});
    add(g,"text",{x,y:h-10,"text-anchor":"middle"},d.pair);
    g.onclick=()=>select(i,true);
    g.onkeydown=e=>{
      const at={ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:a.length-1,Enter:i," ":i}[e.key];
      if(at!==undefined){e.preventDefault();select(at,true)}
    };
    points.push(g);
  });
  add(svg,"line",{x1:X,x2:w,y1:y(med),y2:y(med),stroke:"#984000","stroke-width":1.8,"stroke-dasharray":"6 5","pointer-events":"none"});
  points.forEach((g,i)=>{
    const x=X+(i+.5)*dx, cy=y(a[i]);
    if(current[i].first==="base")add(g,"circle",{class:"dot",cx:x,cy,r:7,fill:"#143e91"});
    else add(g,"rect",{class:"dot",x:x-6,y:cy-6,width:12,height:12,fill:"#006960",transform:"rotate(45 "+x+" "+cy+")"});
  });
}
$("lang").onclick=()=>{zh=!zh;language();series(false)};
$("host").onchange=()=>{choices();series()};
$("case").onchange=$("batch").onchange=()=>series();
for(const id of ["method","validation"])$(id).onclick=()=>{phase=id;series()};
$("outlier").onclick=()=>select(far,true);
$("prev").onclick=()=>select(selected-1);
$("next").onclick=()=>select(selected+1);
$("download").href=URL.createObjectURL(new Blob([raw],{type:"text/csv;charset=utf-8"}));
window.addEventListener("resize",()=>{const focused=$("chart").contains(document.activeElement);plot();select(selected,focused)});
language();series();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="Compare the offline page without writing")
    args = parser.parse_args()
    page = HERE / "index.html"
    data = build()
    if args.check:
        if not page.is_file() or page.read_bytes().replace(b"\r\n", b"\n") != data:
            raise SystemExit("Missing or stale index.html. Run build.py.")
        print("Verified index.html")
    else:
        page.write_bytes(data)
        print("Wrote index.html")


if __name__ == "__main__":
    main()
