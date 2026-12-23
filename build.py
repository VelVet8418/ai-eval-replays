"""Build index.html from five public studies. Python 3.10+, standard library only. Run from the repository root."""
import csv
import gzip
import json
import hashlib
import sys
from pathlib import Path

REV = "168fbf14f2f9ba275c94c231356529bf16c86a2b"
ROOT = Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
OUT = Path(sys.argv[2]) if len(sys.argv)>2 else Path("index.html")
URL = "https://github.com/VelVet8418/ai-eval-replays"


PINS = {'3fs/results.csv': '52924aa5817366d8860458608f7f86fa66efc911177c66e11a918ff62eeb71c3', 'deepspec/cases.csv': 'dd1eb07099680f100f057ea83c26b4247d87e13470b9ab1b871475b84edd5b52', 'gbench/decisions.jsonl.gz': '2a07f671d2f0b2b450f14006cb7c5cacdcae91eea58ca792d769d5083faf9373', 'gemini/cases.csv': '9246d810a701ecbb220b804b894b9c65aac16db96a8169e0ed1804481ce6015c', 'mle/paired.csv': '9e90b114d90633078669ef3902eb93c76e76c2341f048008242a75d259d469f5'}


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
.wrap{width:min(1120px,92%);margin:auto}header{background:white;border-bottom:1px solid var(--line)}.brand,.top,.actions,nav,.legend,.picker,footer,.footlinks{display:flex;align-items:center}.top,footer{justify-content:space-between}.top{padding:20px 0 16px}.brand{font-size:21px;font-weight:700;letter-spacing:-.65px;gap:12px}.brand svg{width:34px;height:34px}.actions{gap:22px;font-size:14px}.actions button{padding:5px 13px;border:1px solid var(--line);border-radius:8px}.actions a{text-decoration:none;color:var(--sub)}nav{gap:32px;flex-wrap:wrap}nav button{font-weight:600;color:var(--sub);font-size:15px;min-height:46px;border-bottom:3px solid transparent}nav [aria-pressed=true]{color:var(--violet);border-color:currentColor}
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
</style>
</head>
<body>
<header><div class="wrap">
<div class="top"><div class="brand"><svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="9" fill="#543bbe"/><path fill="#fff" d="M7 8h6v6H7zm8 0h6v6h-6zm8 0h6v6h-6zM7 16h6v6H7zm8 0h6v6h-6zM7 24h6v5H7z"/><path fill="#9be1d0" d="m15 25 3-3 3 3 7-8 3 3-10 11z"/></svg><span id="brand"></span></div><div class="actions"><a href="@URL@/tree/@REV@" id="repo" target="_blank" rel="noopener noreferrer"></a><button id="language"></button></div></div>
<nav id="tabs"></nav></div></header>
<main class="wrap">
<div class="intro"><h1 id="headline"></h1><p id="intro"></p></div>
<section class="panel">
<div id="overview"></div>
<div class="picker" id="picker"><div class="select"><label for="choice" id="choose"></label><select id="choice"></select></div><div id="switch"></div><div class="step"><button id="prev">←</button><span id="count"></span><button id="next">→</button></div></div>
<div id="view" aria-live="polite"></div>
</section>
<section class="bottom"><div><h2 id="limit"></h2><p id="scope"></p></div><div><h2 id="source"></h2><div class="footlinks" id="links"></div><details id="details"><summary id="raw"></summary><pre id="record"></pre></details></div></section>
<footer><span id="footer"></span><a href="@URL@/tree/@REV@" target="_blank" rel="noopener noreferrer">GitHub · 168fbf14 ↗</a></footer>
</main>
<script type="application/json" id="data">@DATA@</script>
<script>
'use strict';
const $=id=>document.getElementById(id),data=JSON.parse($('data').textContent);
let zh=false,study=0,variant=3;
const pos=[0,3,0,28,0], tr=(en,cn)=>zh?cn:en;
const names=['3FS','DeepSpec','gbench','Gemini','MLE-Bench'];
const paths=['3fs/results.csv','deepspec/cases.csv','gbench/decisions.jsonl.gz','gemini/cases.csv','mle/paired.csv'];
const families={exhaust:['Retries exhausted','重试用尽'],direct:['Immediate solution','直接求解成功'],recover:['Recovered on retry','重试后成功'],stop:['Retries disabled','禁用重试'],deadline:['Time limit probe','限时探测']};
const faults={ok:['Valid input','正常输入'],bad_line:['Malformed JSON','JSON 损坏'],bad_first:['Bad first line','首行损坏'],missing_shard:['Missing shard','分片缺失'],interrupt:['Interrupted','中断'],invalid_turn:['Empty turn','空内容']};
const verdicts={pass:['Pass','通过'],fail:['Fail','失败'],inconclusive:['Inconclusive','无法判定']};
const set=(name,text)=>$(name).textContent=text;
function btn(label,action,pressed){let b=document.createElement('button');b.textContent=label;b.onclick=action;b.setAttribute('aria-pressed',String(pressed));return b}
function link(label,path){let a=document.createElement('a');a.href='@URL@/blob/@REV@/'+path;a.target='_blank';a.rel='noopener noreferrer';a.textContent=label+' ↗';return a}
function fmt(x){return Number(x).toLocaleString('en-US')}
function copy(){return [
[tr('Exit 0. No matrix.','退出码为 0，矩阵却没生成。'),tr('Five of 14 placement cases ended in silent failure. A one-line change to the 3FS command reported all five failures and preserved all seven valid matrices.','14 组放置对照中，3FS 有 5 组未生成矩阵却报告成功。改动一行后，5 组都能报告失败，7 组有效矩阵全部保留。'),tr('Real HiGHS solver, synthetic inputs, sequential placement only. The two time-limit probes are separate from the 14 structural cases. Host load can affect them. An old matrix may survive a failed rerun.','使用真实 HiGHS 求解器与合成输入，仅覆盖顺序放置。两组限时探测受机器负载影响，单独列出。失败重跑后旧矩阵仍可能存在。')],
[tr('One row too far.','多读了一行。'),tr('Six clean conversions needed 27 rows. PR #100 reduced reads from 33 to 27. PR #101 let all four interrupted conversions retry at the same path after the input was repaired.','6 次正常转换共需 27 行。#100 将读取从 33 行降至 27 行。输入修复后，#101 让 4 类中断都能用原路径重试。'),tr('Six real local files, two synthetic rows each. Shard lookups were simulated. The combination is a local three-way merge. Every version reads a first line even at a zero or negative limit.','6 个本地文件各含 2 条合成记录，分片请求由替身模拟。组合版为本地三方合并。上限为零或负数时，各版仍会取首行。')],
[tr('Which clock decides?','以哪一端的计时为准？'),tr('Of 864 synthetic histogram pairs with non-finite counts, rejection rose from 576 to 864. Client fallback changed 192 passes to failures and 384 failures to passes.','864 对合成直方图含非有限计数，拒绝数从 576 升至 864。回退到客户端后，192 次从通过变为失败，384 次从失败变为通过。'),tr('Selected rows from 19,008 paired decisions. The grid tests a 10 ms P99 limit with synthetic summaries. It cannot establish live throughput or incident rates. Both versions accepted all 24 pairs missing both overflow buckets.','以下从 19,008 组成对判定中选取代表行。用合成汇总值检验 10 毫秒 P99 门限，不能推断线上吞吐或故障率。两侧都缺溢出桶的 24 对数据仍全部被接受。')],
[tr('Did the audio finish?','音频真的解码完了吗？'),tr('Four decoder failures reached the command line after the change. All 28 valid audio files matched direct FFmpeg decoding byte for byte. Two damaged WAVs still returned success.','修改后，4 次解码失败反映在命令行退出码上。28 份正常音频与 FFmpeg 直接解码逐字节一致。两份损坏 WAV 仍报告成功。'),tr('Real FFmpeg on Windows, synthetic signals and simulated model sessions and audio devices. Exit status alone cannot certify complete audio. The comparison covers PCM bytes, without judging translation quality.','Windows 实跑 FFmpeg，音频信号为合成数据，模型会话与音频设备均用替身。退出码无法证明音频完整。仅核对 PCM 字节，未评估翻译质量。')],
[tr('Keep competitions paired.','按同一批比赛配对。'),tr('For 21 pairs with missing scores set to zero, the bootstrap SD of the any-medal rate gap ranged from 1.39 to 2.87 percentage points with shared competition draws and 7.55 to 7.84 with independent draws.','21 组配对按缺失补零计算。获任意奖牌比例之差的自助法标准差，在共用比赛抽样时为 1.39 至 2.87 个百分点，在独立抽样时为 7.55 至 7.84 个百分点。'),tr('Seven groups of three fixed public reports. Complete cases require all six reports for a pair. Changing coverage changes the population. These conditional spreads cannot measure fresh-run variation or prove agent superiority. Group IDs do not indicate rank.','7 个组各固定 3 份公开报告。完整样本要求两组共 6 份报告均有记录。筛选会改变比赛集合。条件标准差无法衡量重新运行的波动，也不能证明哪个智能体更强。组号不代表名次。')]
][study]}
function family(r){return tr(...families[r.family])}
function describe(row,i){
 if(study===0)return '#'+row[0].case+' · '+family(row[0]);
 if(study===1){let r=row[0];return tr('Limit ','上限 ')+(r.limit==='all'?tr('off','不限'):r.limit)+' · '+(r.group==='existing'?tr('Existing output','已有输出'):tr(...faults[r.fault]))}
 if(study===2){let [n,r]=row;return '#'+n+' · '+tr(...verdicts[r[10][1]])+' → '+tr(...verdicts[r[11][1]])}
 if(study===3)return row.case;
 return row.left+' − '+row.right+' · '+(row.mode==='padded'?tr('Zero padding','缺失补零'):tr('Complete cases','完整样本'));
}
const first=()=>tr('Baseline','原版'),last=()=>tr('Candidate','候选版'),exit=v=>tr('Exit ','退出 ')+v;
function board(){
 const head=$('overview');head.replaceChildren();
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
 return '<p class="context">'+context+'</p><div class="values">'+values+'</div><p class="note">'+note+'</p>'
}
function choose(i){
 const rows=data[study],n=rows.length;
 i=(i+n)%n;pos[study]=i;$('choice').selectedIndex=i;
 document.querySelectorAll('#overview button').forEach((b,k)=>b.setAttribute('aria-pressed',String(i===k)));
 document.querySelectorAll('#switch button').forEach((b,k)=>b.setAttribute('aria-pressed',String(k+1===variant)));
 $('view').innerHTML=detailsFor(rows[i]);
 set('record',JSON.stringify(study===2?rows[i][1]:rows[i],null,2));set('count',(i+1)+' / '+n);
}
function refresh(){
 document.documentElement.lang=zh?'zh':'en';
 set('brand',tr('AI evaluation replays','AI 评测回放'));document.title=$('brand').textContent+' · '+names[study];
 set('repo',tr('Source repository ↗','公开仓库 ↗'));set('language',tr('中文','English'));
 $('tabs').setAttribute('aria-label',tr('Choose study','选择研究'));
 $('tabs').replaceChildren(...names.map((name,i)=>btn(name,()=>{study=i;refresh();$('tabs').children[i].focus({preventScroll:true})},study===i)));
 const [heading,intro,limit]=copy();set('headline',heading);set('intro',intro);set('scope',limit);
 set('limit',tr('What the test covers','验证范围'));set('source',tr('Evidence','实测证据'));
 set('footer',tr('Independent offline replay. Links open the pinned public records.','独立离线回放。外部链接指向固定版本的公开记录。'));
 set('raw',tr('Inspect the recorded data','展开原始数据'));$('details').open=false;
 $('links').replaceChildren(link(tr('Study notes','研究说明'),paths[study].split('/')[0]+'/README.md'),link(paths[study].split('/')[1],paths[study]));
 board();
 set('choose',study===4?tr('Pair','配对'):study===3?tr('File','文件'):tr('Case','用例'));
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
OUT.write_text(html.replace("@URL@", URL).replace("@REV@", REV).replace("@DATA@",payload),encoding="utf8",newline="\n")
