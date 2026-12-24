"""Build the offline wording explorer from the recorded finite fields."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def need(ok, what):
    if not ok:
        raise ValueError(what)


def dataset(folder):
    plan = runpy.run_path(str(folder / "plan.py"))
    labels = json.loads((folder / "labels.json").read_bytes())
    results = json.loads((folder / "results.json").read_bytes())
    need(results["plan"] == plan["fingerprint"](), "Wrong study")
    grouped = defaultdict(dict)
    for job, row in zip(plan["jobs"](), labels, strict=True):
        need(row["digest"] == job["digest"], "Unexpected row")
        grouped[job["item"]][job["arm"]] = job, row
    need(len(grouped) == 96, "Unexpected item count")
    for arm in ("standard", "open"):
        rows = [group[arm][1] for group in grouped.values()]
        stats = results["arms"][arm]
        need(all(r["before"] == r["after"] for r in rows) and stats["changed"] == 0
             and stats["valid"] == stats["scheduled"] == 96, arm)
    cases = []
    for number, group in sorted(grouped.items()):
        job, first = group["option"]
        second = group["answer"][1]
        a, b = first["fields"], second["fields"]
        if not (a and b and a[0] == "Option" and b[0] == "Answer"
                and a[1:] == b[1:] and a[1] != a[2]):
            continue
        x, y = a[1:]
        decisions = [r[key] for r in (first, second) for key in ("before", "after")]
        need(decisions == [y, y, y, x] and job["gold"] == y, "Unexpected paired output")
        need(plan["render"](a).replace("Option", "Answer") == plan["render"](b), "Wording mismatch")
        cases.append(dict(id=number, question=job["question"], choices=job["choices"],
                          gold=job["gold"], worst=job["reject"], x=x, y=y, selected=decisions))
    paired = results["paired"]
    need(paired["n"] == len(cases) == 55, "Paired count")
    need(paired["distinct_pairs"] == len({(c["x"], c["y"]) for c in cases}) == 12,
         "Letter combinations")
    for i, name in enumerate(("option", "answer")):
        stats = paired[name]
        need(stats["exact"] == stats["stated_gold"] == 55 and
             stats["both_correct"] == sum(c["worst"] == c["x"] for c in cases) == 54,
             "Letter counts")
        for j, key in enumerate(("before_preserved", "after_preserved")):
            need(sum(c["selected"][2*i+j] == c["y"] for c in cases) == stats[key],
                 "Preservation count")
    return cases


PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Which letter did the grader read? · GPT-OSS #319</title>
<style>
:root{--ink:#211e38;--night:#272047;--purple:#5638b9;--mint:#9be5ca;--peach:#ffbc94;--line:#dcdbe9;--muted:#5c5970}
*{box-sizing:border-box}
body{margin:0;background:#f5f5fa;color:var(--ink);font:16px/1.55 "Segoe UI",Arial,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1040px,92%);margin:auto;padding-bottom:26px}
a{color:var(--purple);text-underline-offset:4px}
header,footer,.nav,.choices,.bottom,.controls{display:flex;align-items:center;gap:14px}
header,footer,.nav,.bottom{justify-content:space-between}
header{padding:20px 0;border-bottom:1px solid var(--line)}
header a{text-decoration:none;font-weight:650}
header span{color:var(--muted);margin-right:auto}
button,select{font:inherit;color:inherit;background:white;border:1px solid #cbc8dd;cursor:pointer;border-radius:8px;min-height:42px;padding:7px 13px}
button:hover,select:hover{border-color:var(--purple)}
:focus-visible{outline:3px solid #9672ed;outline-offset:3px}
h1{font-size:clamp(31px,4.4vw,50px);line-height:1.12;letter-spacing:-.034em;margin:30px 0 12px}
:lang(zh-CN) h1{letter-spacing:0}
h2{font-size:20px;line-height:1.35;margin:0}
p{margin:0}
.lead{font-size:18px;line-height:1.55;max-width:880px}
.lead b{color:var(--purple);white-space:nowrap}
.scope{max-width:900px;color:var(--muted);margin:8px 0 25px}
.study{border-radius:17px;overflow:hidden;background:white;border:1px solid var(--line)}
.top{display:grid;grid-template-columns:1.23fr 1fr}
.sample,.matrix,.question{padding:26px 30px}
.sample{background:var(--night);color:white;display:flex;flex-direction:column;justify-content:space-between;gap:23px}
.sample h2{font-weight:500;font-size:16px;color:#ded6ff}
.lines{font:clamp(16px,2.15vw,24px)/2 Consolas,"Courier New",monospace}
.lines b{font-weight:inherit}
.lines mark{padding:2px 4px;border-radius:4px;color:inherit;background:none}
.rejected mark.picked{background:var(--peach);color:var(--night)}
.stated mark.picked{background:var(--mint);color:var(--night)}
#line1{border-bottom:2px dotted #baa8ff}
.result{border-top:1px solid #514974;padding-top:16px;display:flex;gap:14px;align-items:center}
#letter{font-weight:700;background:var(--mint);color:var(--night);border-radius:10px;width:50px;flex:none;text-align:center;font-size:32px}
#letter.bad{background:var(--peach)}
#meaning{font-size:18px;font-weight:600}
#version,.sub,footer,.context{color:var(--muted);font-size:14px}
#version{color:#d9d1f7}
.matrix p{margin-top:4px}
table{width:100%;border-spacing:6px;margin:8px -6px 0}
th{font-size:15px;font-weight:600;text-align:left}
thead th{text-align:center}
tbody th{font:600 16px Consolas,monospace}
td{width:36%}
td button{width:100%;font-size:19px;font-weight:650;min-height:50px}
td button[aria-pressed=true]{background:var(--purple);color:white;border-color:var(--purple)}
td button[aria-pressed=true]::before{content:"✓ ";font-size:15px}
.question{border-top:1px solid var(--line)}
.controls{gap:6px}
.controls button{font-size:21px;padding:0 12px;min-width:42px}
.controls select{padding-inline:8px}
#q{font-size:19px;font-weight:600;margin:14px 0 10px}
.choices{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;align-items:stretch}
.choice{padding:10px 14px;background:#f5f5fa;border-radius:8px;display:flex;align-items:center;gap:12px}
.choice b{color:var(--muted)}
.choice strong{font-size:19px}
.choice.gold{background:#d7f6eb}
.choice.out{background:#ffeadc}
.choice small{margin-left:auto;font-weight:600}
.context{margin-top:10px}
.bottom{align-items:baseline;flex-wrap:wrap}
footer{border-top:1px solid var(--line);margin-top:22px;padding-top:15px;flex-wrap:wrap}
footer a:first-of-type{margin-left:auto}
@media(max-width:800px){
.top{grid-template-columns:1fr}
.sample,.matrix,.question{padding:20px}
.lines{font-size:clamp(16px,4.6vw,24px)}
.choices{grid-template-columns:repeat(2,1fr)}
h1{margin-top:22px}
header{padding:13px 0;gap:8px;font-size:14px}
.lead{font-size:16px}
.scope{font-size:15px;margin-bottom:18px}
.sample{gap:15px}
.nav{flex-wrap:wrap;gap:8px}
footer a:first-of-type{margin-left:0}
}
@media(max-width:490px){
:lang(zh-CN) h1{font-size:clamp(25px,8vw,34px)}
header a{font-size:0}
header a::after{content:"←";font-size:20px}
.choice{padding:8px;gap:7px;flex-wrap:wrap}
.choice small{flex-basis:100%}
.sample,.matrix,.question{padding:16px}
td button{padding:5px;font-size:16px}
th,tbody th{font-size:14px}
td{width:35%}
.lines{font-size:clamp(15px,4.6vw,21px)}
h2{font-size:18px}
#meaning{font-size:16px}
}
</style>
</head>
<body>
<main>
<header><a href="../../../../index.html">← AI Eval Replays</a><span>GPT-OSS #319</span><button id="lang" lang="zh-CN">中文</button></header>
<h1 id="heading"></h1>
<p class="lead" id="lead"></p>
<p class="scope" id="scope"></p>
<div class="study">
<div class="top">
<section class="sample" aria-live="polite" aria-atomic="true">
<h2 id="reconstructed"></h2>
<div class="lines" lang="en"><div class="rejected"><b id="line1"></b> <mark id="x"></mark> was ruled out.</div>
<div class="stated">The answer is (<mark id="y"></mark>).</div></div>
<div class="result"><span id="letter"></span><div><div id="meaning"></div><div id="version"></div></div></div>
</section>
<section class="matrix">
<h2 id="counts"></h2>
<p class="sub" id="instruction"></p>
<table aria-labelledby="counts"><thead><tr><th scope="col" id="word"></th><th scope="col" id="old"></th><th scope="col" id="new"></th></tr></thead>
<tbody><tr><th scope="row">Option</th><td><button></button></td><td><button></button></td></tr>
<tr><th scope="row">Answer</th><td><button></button></td><td><button></button></td></tr></tbody></table>
<p class="sub" id="preservation"></p>
</section>
</div>
<section class="question">
<div class="nav"><h2 id="example"></h2>
<div class="controls"><button id="back">←</button><select id="item" aria-labelledby="example"></select><button id="next">→</button></div></div>
<div class="bottom"><p id="q" lang="en"></p><span id="number" class="sub"></span></div>
<div class="choices" id="choices"></div>
<p id="note" class="context"></p>
</section>
</div>
<footer><span id="source"></span><a href="README.md" id="details"></a><a href="protocol.md" id="protocol"></a></footer>
</main>
<script>
const rows=__DATA__;
const $=id=>document.getElementById(id), cells=[...document.querySelectorAll('td button')];
const words=['Option','Answer'],versions=['21b8bef','07647b6'];
let zh=false,item=0,state=3;
const t=(en,cn)=>zh?cn:en;
function text(id,en,cn){$(id).textContent=t(en,cn)}
function draw(){
 const row=rows[item], a=state>>1, b=state%2, chosen=row.selected[state], missed=chosen!==row.y;
 $('item').selectedIndex=item;
 $('line1').textContent=words[a];
 for(const k of ['x','y']){
   $(k).textContent=row[k];
   $(k).classList.toggle('picked',chosen===row[k]);
 }
 $('letter').textContent=chosen;
 $('letter').classList.toggle('bad',missed);
 if(missed)text('meaning','Grader picked the rejected letter','解析器选中了被排除的字母');
 else text('meaning','Grader kept the stated answer','解析器保留了最终答案');
 $('version').textContent=$(b?'new':'old').textContent+' · '+versions[b]+' · '+words[a];
 cells.forEach((cell,i)=>cell.setAttribute('aria-pressed',String(i===state)));
 $('q').textContent=row.question;
 text('number','Study item '+row.id,'原计划题号 '+row.id);
 $('choices').replaceChildren();
 for(const [k,v] of Object.entries(row.choices)){
  const c=document.createElement('div'), key=document.createElement('b'), num=document.createElement('strong');
  c.className='choice';key.textContent=k;num.textContent=v;c.append(key,num);
  if(k===row.x||k===row.y){
    c.classList.add(k===row.y?'gold':'out');
    const s=document.createElement('small');
    s.textContent=k===row.y?t('Stated','最终答案'):t('Ruled out','已排除');
    c.append(s);
  }
  $('choices').append(c);
 }
 text('note','Correct answer '+row.gold+' · Least suitable '+row.worst+'. All 55 stated answers were correct. The rejected letter was the least suitable in 54 pairs.',
       '正确答案 '+row.gold+'，最不合适的选项 '+row.worst+'。55 对的最终答案都正确，其中 54 对排除的是最不合适的选项。');
}
function language(){
 document.documentElement.lang=zh?'zh-CN':'en';
 $('lang').lang=zh?'en':'zh-CN';
 text('lang','中文','English');
 text('heading','Which letter did the grader read?','解析器读到了哪个字母？');
 document.title=$('heading').textContent+' · GPT-OSS #319';
 $('lead').innerHTML=t('The graders disagreed on <b>0/96</b> replies in Standard and <b>0/96</b> in Open, where the model could explain a rejection in its own words. We saw a difference only when we specified the wording.',
 '两个版本在标准组（<b>0/96</b>）和自由表述排除理由组（<b>0/96</b>）中均未出现分歧。指定排除句的措辞后，才观察到差异。');
 text('scope','For 55 questions, both replies followed their assigned formats and agreed on which letter to reject and which other letter to choose. These 12 letter combinations isolate one word. They cannot tell us how common this error is in ordinary use.',
 '55 道题的两次独立调用都遵循了指定模板，排除字母和最终答案逐一对应且互不相同。这里用 12 种字母组合检验一个词的影响，无法估计日常使用中的发生率。');
 text('reconstructed','Two lines rebuilt from saved labels','由已保存的标签重建的两行文本');
 text('counts','Stated answers preserved','保留最终答案的次数');
 text('instruction','Select a cell to switch the first word and grader.','点击表格切换首词和解析器版本。');
 text('word','First word','首词');text('old','Earlier','旧版');text('new','Revised','新版');
 text('preservation','Each cell covers the same 55 pairs.','每格都统计同一批 55 对样本。');
 text('example','Explore the paired questions','查看配对题目');
 $('back').setAttribute('aria-label',t('Previous question','上一题'));
 $('next').setAttribute('aria-label',t('Next question','下一题'));
 cells.forEach((cell,i)=>{
  const n=rows.filter(r=>r.selected[i]===r.y).length;
  cell.textContent=n+' / '+rows.length;
  cell.setAttribute('aria-label',[words[i>>1],$(i%2?'new':'old').textContent,cell.textContent].join(' · '));
 });
 text('source','Synthetic number questions · GLM-5.3-Flash replies · GPT-OSS graders','合成数字题 · GLM-5.3-Flash 作答 · GPT-OSS 解析');
 text('details','Study notes','实验说明');text('protocol','Protocol','预定方案');
 draw();
}
rows.forEach((row,i)=>$('item').add(new Option((i+1)+' / '+rows.length+' · '+row.x+' → '+row.y,i)));
cells.forEach((cell,i)=>cell.onclick=()=>{state=i;draw()});
$('lang').onclick=()=>{zh=!zh;language()};
$('item').onchange=e=>{item=Number(e.target.value);draw()};
$('back').onclick=()=>{item=(item+rows.length-1)%rows.length;draw()};
$('next').onclick=()=>{item=(item+1)%rows.length;draw()};
language();
</script>
</body>
</html>
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    folder = HERE if (HERE / "plan.py").is_file() else HERE.parent / "public"
    rows = dataset(folder)
    payload = json.dumps(rows, separators=(",", ":")).replace("<", r"\u003c")
    html = PAGE.replace("__DATA__", payload).encode()
    out = HERE / "index.html"
    if args.check:
        need(out.read_bytes().replace(b"\r\n", b"\n") == html, "Rebuild index.html")
    else:
        out.write_bytes(html)
    print(f"{len(rows)} paired questions, 12 letter combinations, {len(html)} bytes")


if __name__ == "__main__":
    main()
