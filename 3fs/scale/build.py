"""Build a self-contained, bilingual placement explorer with the Python standard library."""
import argparse
import csv
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def build():
    src = runpy.run_path(str(HERE / "catalog.py"))
    records, rows = [], [src["HEADER"]]
    for case in src["CASES"]:
        obj = src["generate"](*case)
        row, _ = src["validate"](obj)
        rows.append(row)
        fields = next(csv.DictReader([rows[0], row]))
        records.append(dict(layout=obj, mode=fields["mode"], sha=fields["matrix_sha256"],
                            hist=[int(fields[key]) for key in ("zero", "once", "twice")]))
    if "\n".join(rows) + "\n" != (HERE / "catalog.csv").read_text("ascii"):
        raise ValueError("Run catalog.py to investigate a catalog.csv mismatch.")
    payload = json.dumps(records, separators=(",", ":")).replace("<", "\\u003c")
    return PAGE.replace("@@DATA@@", payload).encode("utf-8")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>3FS · Placement explorer</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#fff;color:#13294a;font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,nav,footer{width:min(1040px,92%);margin:auto}
nav,.row,footer{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
nav{padding:16px 0;border-bottom:1px solid #c7d2dc}
nav strong{font-size:19px;letter-spacing:-.4px;margin-right:auto}
nav strong:before{content:"";display:inline-block;vertical-align:middle;width:24px;height:20px;margin-right:10px;background:repeating-linear-gradient(110deg,#143e91 0 3px,transparent 3px 5px)}
a{color:#1649ae;text-underline-offset:3px}
button,select,input,.download{font:inherit;color:inherit;background:white;border:1px solid #8498b3;border-radius:5px;min-height:44px;padding:8px 13px;max-width:100%}
button,select,.download{cursor:pointer}
input{width:7em}
button:hover,.download:hover,select:hover{background:#e4eeff}
:focus-visible{outline:3px solid #994000;outline-offset:3px}
h1,h2,p{margin:0}
h1{font-size:clamp(30px,4vw,44px);line-height:1.13;letter-spacing:-.035em;margin:28px 0 12px}
h2{font-size:21px;line-height:1.25}
#intro{max-width:75ch}
p{color:#415570}
.case{margin:24px 0;align-items:end;gap:16px;padding:15px;background:#eff4f8}
label{display:grid;gap:5px;font-size:15px;font-weight:550}
label input,label select{font-size:17px;font-weight:500}
.case label{min-width:115px}
#summary{flex:1;min-width:min(230px,100%);align-self:center;font-size:17px;color:#13294a}
#notice{margin:-9px 0 18px;color:#8a3400;font-weight:600}
.explore{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:clamp(25px,5vw,72px)}
figure{margin:0;min-width:0}
.map{position:relative;max-width:100%;aspect-ratio:1;background:#f4f7fb}
canvas{width:100%;height:100%;display:block;cursor:crosshair;image-rendering:pixelated}
#loc{position:absolute;width:15px;height:15px;transform:translate(-50%,-50%);border-radius:50%;border:3px solid #10141d;box-shadow:0 0 0 2px white;pointer-events:none}
figcaption,.note,#hint{font-size:14px;color:#415570}
figcaption{margin-top:10px}
#legend{display:flex;flex-wrap:wrap;gap:5px 14px;margin:10px 0}
#legend span{display:inline-flex;gap:6px;align-items:center;font-size:15px}
#legend i{width:13px;height:13px;border:1px solid #13294a44}
form{display:flex;gap:12px;align-items:end;flex-wrap:wrap;margin:13px 0}
form button,.primary{background:#143e91;color:white;border-color:#143e91;font-weight:600}
form button:hover,.primary:hover{background:#062965}
#matches,#members{margin:10px 0;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
#matches:empty,#members:empty{margin:0}
#matches button{color:#143e91;border-color:#143e91}
#members span{padding:6px 11px;background:#eff4f8;font-size:19px;border-bottom:3px solid transparent}
#members .member{background:#d8ecff;border-color:#143e91}
.group{margin:20px 0 0;padding-top:20px;border-top:1px solid #c7d2dc}
.result{color:#13294a;font-size:17px;font-weight:550}
.error{color:#963800}
.save{margin-top:26px;border-top:1px solid #c7d2dc;padding:22px 0}
.save h2{margin-right:auto}
.download{text-decoration:none;display:inline-flex;align-items:center;gap:9px}
.download:before{content:"↓";font-size:20px;line-height:1}
.save p{margin-top:10px}
code{overflow-wrap:anywhere;font-size:14px}
details{padding:16px 0;border-block:1px solid #c7d2dc}
summary{font-weight:650;cursor:pointer}
details p{margin-top:12px;max-width:85ch}
footer{padding:22px 0 42px;gap:10px 22px;font-size:15px}
[hidden]{display:none!important}
@media(max-width:740px){
.explore{grid-template-columns:1fr;gap:16px}
figure{width:min(100%,390px);margin-inline:auto}
.case label{flex:1;min-width:98px;grid-template-columns:minmax(0,1fr)}
.case select{width:100%;min-width:0}
.case label:last-of-type{flex-grow:1.45}
.case{gap:10px}
.save h2{flex-basis:100%}
form{gap:8px}
input{width:5.6em;padding:6px}
nav strong{font-size:16px}
h1{margin-top:20px}
}
</style>
</head>
<body>
<nav><strong>3FS / <span id="brand"></span></strong><button id="lang" type="button" lang="zh-CN">中文</button></nav>
<main>
<h1 id="heading"></h1>
<p id="intro"></p>
<noscript>Enable JavaScript to explore these offline layouts. 请启用 JavaScript 查看离线布局。</noscript>
<div class="row case">
<label><span id="nodes"></span><select id="v"></select></label>
<label><span id="degree"></span><select id="r"></select></label>
<p id="summary" role="status"></p>
</div>
<p id="notice" role="status" hidden></p>
<div class="explore">
<figure>
<div class="map">
<canvas id="map" role="img" aria-describedby="caption legend"></canvas><span id="loc" hidden></span>
</div>
<figcaption id="caption"></figcaption>
<div id="legend"></div>
</figure>
<div>
<h2 id="pairTitle"></h2>
<p id="hint"></p>
<form id="pair" novalidate>
<label><span id="row"></span><input id="a" inputmode="numeric" type="number" min="0" value="0" required></label>
<label><span id="column"></span><input id="b" inputmode="numeric" type="number" min="0" value="2" required></label>
<button id="lookup"></button>
</form>
<p id="result" class="result" role="status"></p>
<div id="matches"></div>
<div class="group">
<h2 id="groupTitle"></h2>
<form id="group" novalidate>
<label><span id="groupID"></span><input id="g" inputmode="numeric" type="number" min="0" value="0" required></label>
<button id="inspect"></button>
</form>
<div aria-live="polite"><p id="groupResult" class="result"></p><div id="members"></div></div>
<p class="note" id="memberHint"></p>
</div>
</div>
</div>
<section class="save">
<div class="row"><h2 id="saveTitle"></h2><a id="matrix" class="download primary" download></a><a id="json" class="download" download>JSON</a></div>
<p id="formats"></p>
<p><span id="digest"></span> <code id="hash"></code></p>
</section>
<details id="about"><summary id="limits"></summary><p id="why"></p><p id="scale"></p><p id="scope"></p></details>
</main>
<footer><span id="online"></span><a id="doc"></a><a id="sizes">127</a><a id="csv">CSV</a><a id="source">catalog.py</a></footer>
<script>
"use strict";
const cases=@@DATA@@;
const $=id=>document.getElementById(id);
const txt=(id,value)=>{$(id).textContent=value};
const fmt=n=>n.toLocaleString("en-US");
const palette=["#f6af4a","#c5e2ec","#143e91"];
let zh=/^zh/i.test(navigator.language), current, counts, selected=null;
const t=(en,cn)=>zh?cn:en;
const docs="https://github.com/VelVet8418/ai-eval-replays/blob/main/3fs/scale/";
function language(){
  document.documentElement.lang=zh?"zh-CN":"en";
  document.title=t("3FS · Placement explorer","3FS · 布局查询");
  $("lang").lang=zh?"en":"zh-CN";
  const labels={
    brand:["Placement explorer","布局查询"],lang:["中文","English"],
    heading:["Which disks share a group?","哪些盘在同一个组里？"],
    intro:["Choose a layout, then select a cell or enter two disk IDs. Each group contains five disks. All 12 examples work offline.",
           "选择布局后，点选热图或输入两个盘号，即可查到共同所在的组。每组有五块盘，12 份样例均可离线使用。"],
    nodes:["Nodes (v)","节点数 (v)"],degree:["Groups per disk (r)","每盘组数 (r)"],
    pairTitle:["Find shared groups","查找共同分组"],row:["Disk A","盘 A"],column:["Disk B","盘 B"],
    lookup:["Find","查询"],groupTitle:["Inspect a group","查看组成员"],inspect:["Show disks","查看盘号"],
    memberHint:["Underlines mark the disks in your current pair.","下划线标出当前所选的盘。"],
    saveTitle:["Download this layout","下载当前布局"],matrix:["0/1 matrix","0/1 矩阵"],
    formats:["TXT rows are disks and columns are groups. The 3FS reader converts matrix positions to one-based IDs. The separate JSON reference lists zero-based disk IDs by group.",
             "TXT 矩阵的行对应盘，列对应组。3FS 读取矩阵后，编号从 1 开始。供独立核对的 JSON 按组列出从 0 开始的盘号。"],
    digest:["Matrix SHA-256 (LF)","矩阵 SHA-256（LF）"],
    limits:["How the examples were checked and what they show","验证方法与适用范围"],
    why:["For the pinned EC model, the default is the smallest r from 1 to 99 with vr divisible by 5 and 4r ≥ v−1. Only 127 nodes offer additional manual examples. The CR default would require r ≥ v−1, beyond the search range here.",
         "固定版本的 EC 模型从 1 至 99 中选择使 vr 能被 5 整除且 4r ≥ v−1 的最小 r。仅 127 节点提供额外手动样例。CR 默认要求 r ≥ v−1，超出了此处的搜索范围。"],
    scale:["At 127 nodes and r = 35, the matrix has 127 × 889 = 112,903 cells and 4,445 memberships. Of 8,001 unordered pairs, 7,112 share one group and 889 share two.",
           "127 节点、r = 35 时，矩阵有 127 × 889 = 112,903 个位置，其中 4,445 项为 1。8,001 个无序盘对中，7,112 对同组一次，889 对同组两次。"],
    scope:["The offline checker verifies group size, distinct groups, disk degrees and pair counts within the floor and ceiling of 4r/(v−1). These static examples do not measure solve time, recovery speed or cluster reliability.",
           "离线校验检查组大小、组是否重复、每盘组数，以及同组次数是否在 4r/(v−1) 向下和向上取整之间。这些静态样例没有测量求解时间、恢复速度或集群可靠性。"],
    online:["On GitHub","在线查看 GitHub"],doc:["Instructions","使用说明"],sizes:["127-node model","127 节点模型"]
  };
  for(const [id,pair] of Object.entries(labels))txt(id,t(...pair));
  $("doc").href=docs+t("CATALOG.md","CATALOG.zh-CN.md");
  $("sizes").href=docs+"SIZES.md";$("csv").href=docs+"catalog.csv";$("source").href=docs+"catalog.py";
}
function render(){
  const {layout:{v,r,groups},sha,hist,mode}=current;
  const b=groups.length;
  const chosen=mode==="auto"?t("EC default","EC 自动"):t("Manual","手动指定");
  txt("summary",t(chosen+" · "+fmt(b)+" groups across "+fmt(v*(v-1)/2)+" disk pairs",
                  chosen+" · "+fmt(b)+" 个组，共 "+fmt(v*(v-1)/2)+" 个无序盘对"));
  $("notice").hidden=!hist[0];
  txt("notice",t("Partial coverage. "+fmt(hist[0])+" pairs never share a group. Choose r = 35 for full coverage.",
                 "当前布局有 "+fmt(hist[0])+" 对盘未同组。选择 r = 35 可覆盖所有盘对。"));
  txt("caption",t("Row A × column B, starting at 0 in the upper left. The map mirrors each pair. Counts below include each pair once and exclude the diagonal.",
                  "左上角从 0 开始，行表示盘 A，列表示盘 B。热图对称，下方统计每对仅计一次，排除对角线。"));
  $("map").setAttribute("aria-label",t("Shared groups per disk pair. Use the disk fields for keyboard entry.","盘对同组次数热图，键盘用户可输入两个盘号查询。"));
  $("legend").replaceChildren();
  hist.forEach((n,i)=>{
    const el=document.createElement("span"),chip=document.createElement("i");
    chip.style.backgroundColor=palette[i];
    el.append(chip,t(i+(i===1?" group · ":" groups · ")+fmt(n),i+" 次 · "+fmt(n)+" 对"));
    $("legend").append(el);
  });
  txt("hint",t("Enter two different IDs from 0 to ","请输入两个不同的盘号，范围 0–")+(v-1));
  txt("groupID",t("Group","组号")+" (0–"+(b-1)+")");
  $("a").max=$("b").max=v-1;$("g").max=b-1;
  counts=Array.from({length:v},()=>new Uint8Array(v));
  for(const group of groups)for(const i of group)for(const j of group)if(i!==j)counts[i][j]++;
  const canvas=$("map");canvas.width=canvas.height=v;
  const ctx=canvas.getContext("2d");
  for(let i=0;i<v;i++)for(let j=0;j<v;j++){
    ctx.fillStyle=i===j?"#fff":palette[counts[i][j]];
    ctx.fillRect(j,i,1,1);
  }
  txt("hash",sha);
  function link(id,content,ext,type){
    const a=$(id);
    if(a.href)URL.revokeObjectURL(a.href);
    a.href=URL.createObjectURL(new Blob([content],{type}));
    a.download="3fs-"+v+"-"+r+"."+ext;
  }
  const matrix=counts.map((_,i)=>groups.map(g=>g.includes(i)?"1":"0").join("")).join("\n")+"\n";
  link("matrix",matrix,"txt","text/plain");
  link("json",JSON.stringify(current.layout).replaceAll(",",", ").replaceAll(":",": ")+"\n","json","application/json");
}
function read(id){
  const input=$(id);
  const ok=/^[0-9]+$/.test(input.value)&&input.validity.valid;
  input.setAttribute("aria-invalid",String(!ok));
  return ok?Number(input.value):null;
}
function inspect(){
  const j=read("g");
  $("members").replaceChildren();
  $("groupResult").classList.toggle("error",j===null);
  if(j===null){
    txt("groupResult",t("Enter a whole group ID from 0 to ","组号应为整数，范围 0–")+$("g").max);
    return;
  }
  txt("groupResult",t("Disks in group ","以下盘属于组 ")+j);
  for(const i of current.layout.groups[j]){
    const el=document.createElement("span");el.textContent=i;
    if(selected?.includes(i))el.className="member";
    $("members").append(el);
  }
}
function find(reset){
  const i=read("a"),j=read("b"),{v,groups}=current.layout;
  $("matches").replaceChildren();
  selected=null;
  $("loc").hidden=true;
  $("result").classList.add("error");
  if(i===null||j===null||i===j){
    if(i===j&&j!==null)$("b").setAttribute("aria-invalid","true");
    txt("result",i===j&&j!==null?t("Choose a different second disk.","请选择另一块盘。"):
        t("Use whole disk IDs from 0 to ","盘号应为整数，范围 0–")+(v-1));
  }else{
    selected=[i,j];
    $("result").classList.remove("error");
    $("loc").hidden=false;
    $("loc").style.left=(j+.5)*100/v+"%";$("loc").style.top=(i+.5)*100/v+"%";
    const n=counts[i][j];
    txt("result",t("Disks "+i+" and "+j+" share "+n+(n===1?" group.":" groups."),
                   "盘 "+i+" 与盘 "+j+" 共同出现在 "+n+" 个组中。"));
    if(!n&&reset)$("g").value="";
    let first=true;
    groups.forEach((g,k)=>{
      if(!g.includes(i)||!g.includes(j))return;
      if(first&&reset)$("g").value=k;
      first=false;
      const btn=document.createElement("button");
      btn.type="button";btn.textContent=t("Group ","组 ")+k;
      btn.onclick=()=>{$("g").value=k;inspect()};
      $("matches").append(btn);
    });
    if(!n&&reset){
      $("members").replaceChildren();
      $("groupResult").classList.remove("error");
      $("g").removeAttribute("aria-invalid");
      txt("groupResult",t("No shared group. Enter any group ID to inspect it.","没有共同组。输入任意有效组号可查成员。"));
      return;
    }
  }
  inspect();
}
function choose(resetDegree){
  const v=Number($("v").value);
  const available=cases.filter(c=>c.layout.v===v);
  const r=resetDegree?available.find(c=>c.mode==="auto").layout.r:Number($("r").value);
  current=available.find(c=>c.layout.r===r);
  $("r").replaceChildren(...available.map(c=>new Option(c.layout.r+" · "+
    (c.mode==="auto"?t("default","自动"):t("manual","手动")),c.layout.r)));
  $("r").value=r;
  $("a").value=0;$("b").value=current.layout.groups[0].find(x=>x!==0);
  $("g").value=0;
  render();find(true);
}
$("map").onclick=e=>{
  const {left,top,width,height}=$("map").getBoundingClientRect();
  const v=current.layout.v;
  $("a").value=Math.min(v-1,Math.floor((e.clientY-top)*v/height));
  $("b").value=Math.min(v-1,Math.floor((e.clientX-left)*v/width));
  find(true);
};
$("pair").onsubmit=e=>{e.preventDefault();find(true)};
$("group").onsubmit=e=>{e.preventDefault();inspect()};
$("lang").onclick=()=>{
  zh=!zh;language();
  for(const o of $("r").options){
    const mode=cases.find(c=>c.layout.v===current.layout.v&&c.layout.r===Number(o.value)).mode;
    o.textContent=o.value+" · "+(mode==="auto"?t("default","自动"):t("manual","手动"));
  }
  render();find($("g").value==="");
};
for(const v of new Set(cases.map(c=>c.layout.v)))$("v").add(new Option(v,v));
$("v").value=127;
$("v").onchange=()=>choose(true);
$("r").onchange=()=>choose(false);
language();choose(true);
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="Verify index.html without writing it")
    args = parser.parse_args()
    path = HERE / "index.html"
    data = build()
    if args.check:
        if not path.is_file() or path.read_bytes().replace(b"\r\n", b"\n") != data:
            raise SystemExit("Stale or missing index.html. Run build.py.")
    else:
        path.write_bytes(data)
    print("Verified index.html" if args.check else "Wrote index.html")


if __name__ == "__main__":
    main()
