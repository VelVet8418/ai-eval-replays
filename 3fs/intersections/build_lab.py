"""Build an offline bilingual exploration of the 3FS intersection certificates."""
from collections import Counter
import csv
from itertools import combinations
import re
import io
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def classifications(initial):
    """Cross-check the supplied proof labels and verify every positive layout."""
    layouts = {}
    for line in (HERE / "layouts.jsonl").read_text(encoding="utf8").splitlines():
        obj = json.loads(line)
        v, k = obj["v"], obj["k"]
        if type(v) is not int or type(k) is not int or (v, k) in layouts:
            raise ValueError(f"Invalid or duplicate layout key {(v, k)}")
        layouts[v, k] = obj["groups"]

    with (HERE / "classifications.csv").open(encoding="utf8", newline="") as f:
        rows = csv.reader(f)
        if next(rows, None) != ["v", "k", "status", "evidence"]:
            raise ValueError("Expected v,k,status,evidence")
        results = {}
        for (v, k, r, b, lo, hi, x, y), (a, c, status, proof) in zip(initial, rows, strict=True):
            key = f"{v},{k}"
            if (a, c) != (str(v), str(k)) or (x > y) != (status == "rectangle"):
                raise ValueError(f"Wrong order or rectangle status at {key}")
            labels = {"rectangle": "rectangle", "witness": "layout", "unknown": "unknown"}
            if status == "impossible":
                if proof in labels.values() or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+/-]*", proof):
                    raise ValueError(f"Invalid proof identifier at {key}")
            elif labels.get(status) != proof:
                raise ValueError(f"Invalid classification at {key}")
            groups = None
            if status == "witness":
                groups = layouts.pop((v, k), None)
                if not isinstance(groups, list) or len(groups) != b:
                    raise ValueError(f"Expected {b} groups at {key}")
                degrees, pairs = Counter(), Counter()
                for group in groups:
                    if (not isinstance(group, list) or len(group) != k or
                            any(type(d) is not int or not 0 <= d < v for d in group) or
                            len(set(group)) != k):
                        raise ValueError(f"Invalid group at {key}")
                    degrees.update(group)
                    pairs.update(combinations(sorted(group), 2))
                if (any(degrees[d] != r for d in range(v)) or
                        any(not lo <= pairs[p] <= hi for p in combinations(range(v), 2))):
                    raise ValueError(f"Invalid disk degrees or pair counts at {key}")
            results[key] = [status, proof, groups]
    if layouts:
        raise ValueError(f"Unclassified layouts {list(layouts)}")
    return results


def dataset():
    math = runpy.run_path(str(HERE / "rectangles.py"))
    products = math["products"]()
    for name, text in products.items():
        if text != (HERE / name).read_text(encoding="utf8"):
            raise ValueError("Recompute and check the source table first: " + name)
    report = json.loads(products["certificates.json"])
    initial = [[int(row[k]) for k in ("v", "k", "r", "b", "L", "U", "group_min2", "disk_max2")]
               for row in csv.DictReader(io.StringIO(products["initial.csv"]))]
    assert len(initial) == 465 and sum(r[-2] > r[-1] for r in initial) == 72
    assert report["enumeration"] == dict(shapes=32, representatives=7273, windows=288,
        by_result={"open": 202, "floor": 81, "rectangle": 5}, feasible=202,
        feasible_rejected=0, open_but_impossible=0)
    groups = report["groups_by_v_k_r_lb_ub"]
    examples = []
    for v,k,r,lb,ub in [(8,4,3,1,0),(8,4,3,1,1),(8,4,3,2,0),(10,5,3,1,0)]:
        row = math["window"](v,k,r,lb,ub)
        key = str((v,k,r,lb,ub)) if row["result"] == "open" else str((8,4,3,1,1))
        row["groups"] = groups[key]
        examples.append(row)
    assert [(r["group_min2"],r["disk_max2"]) for r in examples] == [(18,16),(18,24),(18,32),(30,30)]
    assert report["limits"]["gram_determinant"] == 49*5**21
    return json.dumps(dict(initial=initial,examples=examples,results=classifications(initial)), separators=(",",":")).replace("<","\\u003c")


PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>3FS placement lab</title>
<style>
:root{--paper:#f6f6fa;--ink:#211e38;--sub:#54536a;--purple:#543bbe;--board:#272047;--line:#dedce8;--mint:#9be1d0;--peach:#ffba91;--green:#106557;--rust:#9a390e;--lav:#d5ceff}
*{box-sizing:border-box}
body{margin:0;font:16px/1.55 "Segoe UI",Arial,"Microsoft YaHei",sans-serif;color:var(--ink);background:var(--paper);font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
h1,h2,h3,p,figure{margin:0}
button,a,select,summary{touch-action:manipulation}
button,select{color:inherit;cursor:pointer;font:inherit;min-height:41px;border:1px solid #c7c3d7;border-radius:8px;padding:6px 12px;background:white;max-width:100%}
a,summary{color:var(--purple);text-underline-offset:4px}
summary{cursor:pointer;font-weight:650;min-height:38px}
button:hover,select:hover{border-color:var(--purple)}
a:hover,summary:hover{color:#342185}
button:focus-visible,select:focus-visible,summary:focus-visible,a:focus-visible,[tabindex]:focus-visible{outline:3px solid #8562ff;outline-offset:4px}
.wrap{width:min(1120px,92%);margin:auto}
header{background:white;border-bottom:1px solid var(--line)}
.top,.brand,.links,.switch,.between,.legend,.controls,.axes,footer,.axes label{display:flex;align-items:center}
.top,.between,footer{justify-content:space-between}
.top{padding:16px 0;gap:12px}
.brand{font-weight:700;letter-spacing:-.55px;gap:11px;font-size:20px}
.brand svg{height:34px;width:34px;flex-shrink:0}
.links{gap:24px;font-size:14px}
.links button{min-width:75px}
.intro{display:grid;grid-template-columns:1.08fr 1fr;align-items:center;gap:5%;padding:34px 0 28px}
h1{font-size:clamp(40px,4.15vw,59px);line-height:1.04;letter-spacing:-.055em;text-wrap:balance}
html:lang(zh) h1{font-size:clamp(34px,3.55vw,47px);line-height:1.28;letter-spacing:-.045em}
p{color:var(--sub)}
.intro p{font-size:17px;line-height:1.62}
.switch{gap:8px;flex-wrap:wrap;margin-bottom:15px}
.switch button{font-size:15px;font-weight:600;padding-inline:15px}
.switch button[aria-pressed=true]{background:var(--purple);border-color:var(--purple);color:white}
.panel{background:white;border:1px solid var(--line);border-radius:20px;overflow:hidden;display:grid;grid-template-columns:1.08fr 1fr;align-items:stretch}
.matrix,.atlas{background:var(--board);color:white;padding:24px 30px 25px;min-width:0}
.matrix{display:flex;flex-direction:column;justify-content:space-between}
.matrix p,.atlas p{color:#dedaf6;font-size:14px}
h2{font-size:clamp(25px,2.1vw,31px);line-height:1.2;letter-spacing:-.035em;text-wrap:balance}
h3,.matrix h2,.atlas h3{font-size:18px;letter-spacing:-.018em;line-height:1.35}
.between,.legend,.controls{flex-wrap:wrap;gap:8px 15px}
#size{font-size:14px;color:#dedaf6}
#diagram{display:block;width:100%;max-width:500px;margin:4px auto 6px;overflow:visible}
#diagram text{font:600 15px "Segoe UI",Arial,sans-serif;fill:#e5e1ff}
#diagram .focus{fill:white}
#diagram .minor{fill:#bbb6dc;font-size:12px;font-weight:400}
.controls{justify-content:flex-start;gap:6px}
.controls label{font-weight:600;font-size:15px;margin-right:6px}
.controls button,.controls select{background:#39305f;border-color:#776ca0;color:white;min-height:40px}
.controls button{width:42px;display:grid;place-items:center}
.controls button:hover,.controls select:hover{border-color:white}
.controls select{min-width:110px;font-weight:600}
.controls svg{width:17px;stroke:currentColor;stroke-width:2;fill:none}
#pairNote{margin-top:12px;min-height:3.1em}
.proof,.inspector{padding:28px 32px;min-width:0}
.proof{display:flex;flex-direction:column;justify-content:center;gap:15px}
.proof p,.inspector p{font-size:15px}
.tag{font-weight:650;font-size:15px}
.fail{color:var(--rust)}.valid{color:var(--green)}.open{color:var(--purple)}
.tag::before,.key::before{display:inline-block;width:.65em;height:.65em;background:currentColor;content:"";margin-right:8px;vertical-align:1px;border-radius:50%}
.fail::before,.key.bad::before{border-radius:1px;transform:rotate(45deg)}
.open::before,.key.neutral::before{background:none;box-shadow:inset 0 0 0 2px;border-radius:50%}
.proof h2{font-size:clamp(24px,2.15vw,31px)}
#shape{font-weight:600;color:var(--ink)}
.bars{display:grid;gap:12px}
.bar{display:grid;grid-template-columns:1fr auto;align-items:baseline;column-gap:16px;font-size:14px}
.bar b{font-size:21px;line-height:1.25}
.track{grid-column:1/-1;background:#f0eff7;display:block;border-radius:3px;margin-top:5px}
.track i{display:block;height:11px;border-radius:3px;background:var(--purple)}
#upperBar{background:#bd5020}
.good #upperBar{background:#198778}
#comparison{font-weight:600;color:var(--ink)}
#observed{padding-top:14px;border-top:1px solid var(--line)}
details{margin:19px 0 27px}
details p{font-size:15px;max-width:84ch;margin-bottom:10px}
code,pre{font:14px/1.55 Consolas,"Liberation Mono",monospace}
pre{white-space:pre-wrap;overflow-wrap:anywhere;color:var(--ink);background:white;padding:16px;border-radius:8px;max-width:84ch}
#explore{scroll-margin-top:16px}
#explore>p{max-width:79ch;margin:9px 0 20px}
.atlas{padding-bottom:22px}
.atlas h3{margin-bottom:6px}
#map{display:block;width:100%;max-width:488px;margin:auto;border-radius:7px}
#map:focus-visible{outline-color:#dacfff}
#map text#mapResult{font-size:18px;font-weight:600}
#map text#mapResult.fail{fill:var(--peach)}
#map text#mapResult.open{fill:var(--lav)}
#map .cell{cursor:pointer}
#map .cell:hover .mark{stroke:white;stroke-width:2.5px}
#map text{font:13px "Segoe UI",Arial,sans-serif;fill:#d9d3f3}
#map .small{font-size:14px}
.legend{font-size:14px;gap:8px 24px}
.key.bad{color:var(--peach)}.key.neutral{color:var(--lav)}
.inspector{display:flex;justify-content:center;flex-direction:column;gap:16px}
.axes{gap:12px 18px;flex-wrap:wrap}
.axes label{gap:7px;font-size:15px;flex-wrap:wrap;font-weight:600}
.axes select{min-width:72px;padding:6px 9px}
.inspector h3{font-size:25px}
dl{display:grid;grid-template-columns:1fr max-content;gap:9px 14px;margin:0;font-size:15px;align-items:baseline}
dd{margin:0;font-weight:700;overflow-wrap:anywhere}
dt{color:var(--sub)}
#special{display:flex;gap:7px;flex-wrap:wrap}
#special button{font-size:14px;padding:7px 11px}
#special button[aria-pressed=true]{border-color:var(--purple);box-shadow:inset 0 0 0 1px var(--purple);background:#f3f0ff}
.caption{padding:14px 0 0;border-top:1px solid var(--line)}
.reading{display:grid;grid-template-columns:1fr 1fr;gap:5%;padding:32px 0}
.reading p{font-size:15px;margin-top:7px}
footer{border-top:1px solid var(--line);padding:23px 0 36px;font-size:14px;flex-wrap:wrap;gap:10px 20px;color:var(--sub)}
footer .links{gap:12px 18px;flex-wrap:wrap}
.legend{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,175px),1fr));gap:6px 12px}
.extra{color:#ff98bd}.extra::before{content:"×";background:none;line-height:.5;font-size:1.3em;font-weight:bold}
.yes{color:var(--mint)}
#finding{display:block;margin:7px 0 3px;overflow-wrap:anywhere}
#finding[data-status=witness],#total{color:var(--green)}
#finding[data-status=impossible]{color:#9f2350}
#showLayout{display:inline-block;margin-top:9px;font-weight:600}
#layout{margin-top:16px;scroll-margin:16px;padding:22px clamp(14px,3vw,32px);background:white;border:1px solid var(--line);border-radius:18px}
#layout h3{font-size:22px}
#numbering{font-size:14px;margin:7px 0 12px}
#offline{border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:0 0 17px;font-size:14px}
#offline summary{cursor:pointer;font-weight:600;color:var(--green)}
#offline p{font-size:14px;margin:8px 0}
#localcmd{display:block;white-space:normal;overflow-wrap:anywhere}
#only{margin:0;width:19px;height:19px;accent-color:var(--purple)}
#slots{overflow:auto;max-height:350px;border:1px solid var(--line);border-radius:10px;margin-top:14px}
.slot{display:grid;grid-template-columns:48px 1fr;gap:8px;padding:9px 12px;line-height:1.85;font-size:14px}
.slot+.slot{border-top:1px solid var(--line)}
.slot>span{color:var(--sub);font-weight:600}
.slot.hit{background:#edfaf6}
.slot.hit>span{color:var(--green)}
.slot b,.slot mark{display:inline-block;text-align:center;min-width:26px;border-radius:6px;font-weight:500}
.slot mark{background:var(--green);color:white;font-weight:700}
[hidden]{display:none!important}
@media(max-width:940px){
 .matrix,.proof,.atlas,.inspector{padding:22px}
 .panel{grid-template-columns:1fr 1fr}
 .intro p{font-size:16px}
 .controls label{flex-basis:100%}
}
@media(max-width:780px){
 .wrap{max-width:610px}
 .top{padding:12px 0}
 .brand{font-size:17px;gap:7px;letter-spacing:-.5px}
 .brand svg{width:29px;height:29px}
 .top .links{gap:12px}
 .intro,.reading,.panel{grid-template-columns:1fr;gap:0}
 .intro{padding:26px 0 21px;gap:14px}
 .intro p{font-size:16px}
 .switch{display:grid;grid-template-columns:1fr 1fr;gap:7px}
 .switch button{font-size:14px;line-height:1.35;padding-inline:6px}
 .controls label{flex-basis:auto}
 .matrix,.atlas,.proof,.inspector{padding:21px 5%}
 .proof{gap:12px}
 #pairNote{min-height:0}
 .reading{gap:20px}
 .atlas{order:2}
 .inspector{order:1}
}
@media(max-width:520px){
 .top a{display:none}
 .intro h1{font-size:clamp(34px,8.55vw,40px)}
 #diagram text{font-size:19px}
 #map text{font-size:16px}
 #map .small{font-size:17px}
 #map text#mapResult{font-size:21px}
 .intro p{font-size:15px}
 html:lang(zh) h1{font-size:clamp(29px,7.5vw,38px)}
 .switch{gap:6px}
 .switch button{font-size:13px}
 .brand{font-size:16px}
 .links button{min-width:63px;padding:6px 10px}
 .legend,.matrix p,.proof p,.inspector p,.reading p{font-size:14px}
 .matrix h2{font-size:17px}
 #size{font-size:13px}
 .proof h2{font-size:24px}
 .controls label{font-size:14px;margin-right:0}
 .controls select{min-width:85px;padding-inline:6px}
 .controls button{width:38px;padding:5px}
 .axes{gap:9px 12px}
 .axes label,.axes select{font-size:14px}
 dl{font-size:14px}
 #special button{font-size:13px}
}
@media(max-width:375px){
 #diagram text{font-size:21px}
 .switch button{font-size:13px}
 .matrix h2{font-size:16px}
 .brand{font-size:15px}
}
</style>
</head>
<body>
<header><div class="wrap top">
<div class="brand"><svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="9" fill="#543bbe"/><path fill="#fff" d="M7 8h6v6H7zm8 0h6v6h-6zm8 0h6v6h-6zM7 16h6v6H7zm8 0h6v6h-6zM7 24h6v5H7z"/><path fill="#9be1d0" d="m15 25 3-3 3 3 7-8 3 3-10 11z"/></svg><span data-en="3FS placement lab" data-zh="3FS 磁盘分组实验"></span></div>
<div class="links"><a href="#explore" data-en="Explore 465 windows" data-zh="查看 465 个首窗"></a><button id="lang"></button></div>
</div></header>
<main class="wrap">
<section aria-labelledby="headline">
<div class="intro"><h1 id="headline" data-en="How often can two disks share a group?" data-zh="两块盘能同组多少次？"></h1>
<p data-en="Put eight disks into six groups of four. Each disk belongs to three groups. Can every pair meet once or twice? Try raising the cap to three and watch the same layout change status." data-zh="8 块盘分成 6 组，每组 4 块，每块盘加入 3 组。能否让每对盘都同组 1 至 2 次？把上限调到 3，看看同一份布局的判定如何改变。"></p></div>
<div class="switch" role="group" id="modes">
<button data-mode="0" data-en="Initial range 1–2" data-zh="首窗 1 至 2 次"></button>
<button data-mode="1" data-en="Raise cap to 3" data-zh="上限放宽至 3 次"></button>
<button data-mode="2" data-en="Lower floor to 0" data-zh="下限放宽至 0 次"></button>
<button data-mode="3" data-en="Try 10 disks" data-zh="10 盘等号对照"></button>
</div>
<div class="panel">
<figure class="matrix">
<div class="between"><h2 data-en="Group membership" data-zh="磁盘分组矩阵"></h2><span id="size"></span></div>
<svg id="diagram" role="img" viewBox="0 0 456 282" xmlns="http://www.w3.org/2000/svg"></svg>
<div><div class="controls">
<label for="pair" data-en="Disk pair" data-zh="选择盘对"></label>
<button id="prev"><svg viewBox="0 0 18 18" aria-hidden="true"><path d="M12 3 6 9l6 6"/></svg></button><select id="pair"></select>
<button id="next"><svg viewBox="0 0 18 18" aria-hidden="true"><path d="m6 3 6 6-6 6"/></svg></button></div>
<figcaption><p id="pairNote" aria-live="polite" aria-atomic="true"></p></figcaption></div>
</figure>
<section class="proof" aria-live="polite" aria-atomic="true">
<div class="tag" id="status"></div>
<h2 id="verdict"></h2><p id="shape"></p>
<div class="bars">
<div class="bar"><span data-en="Lower bound from groups" data-zh="按组计算的下界"></span><b id="lower"></b><div class="track"><i id="lowerBar"></i></div></div>
<div class="bar"><span data-en="Upper bound from disks" data-zh="按盘计算的上界"></span><b id="upper"></b><div class="track"><i id="upperBar"></i></div></div>
</div>
<p id="comparison"></p><p id="observed"></p>
</section></div>
<details id="math"><summary data-en="How do the two counts work?" data-zh="为什么可以从两个方向计数？"></summary>
<p data-en="Four occupied corners in two disk columns and two group rows form a rectangle. Count it from either side, once for each group or once for each disk. Both totals equal twice the number of rectangles." data-zh="选两列磁盘和两行分组，四个角都被占用就形成一个矩形。按组数时每组记一次，按盘数时每盘记一次。两种算法的结果都等于矩形数的两倍。"></p>
<pre id="numbers"></pre>
<p data-en="Splitting overlaps as evenly as possible minimizes the number of pairs. Concentrating shared counts at their allowed endpoints maximizes it. A strict contradiction rules out every layout. Overlapping bounds alone cannot establish feasibility." data-zh="组与组的交集尽量均分，得到盘对数的下界。各盘与其他盘同组的次数尽量集中在允许区间的两端，得到组对数的上界。下界大于上界才能据此排除所有布局。区间相交仍需另找证据。"></p>
</details>
<details id="listing"><summary data-en="Read the groups and check all disk pairs" data-zh="读取分组并核查全部盘对"></summary><pre id="members"></pre><p id="distribution"></p></details>
</section>
<section id="explore" aria-labelledby="mapTitle">
<h2 id="mapTitle" data-en="Which first windows allow a layout?" data-zh="哪些首窗已有合规布局？"></h2>
<p id="summary"></p>
<div class="panel">
<figure class="atlas">
<h3 data-en="Group width by disk count" data-zh="横轴为盘数，纵轴为每组盘数"></h3>
<svg id="map" viewBox="0 0 490 465" role="img" tabindex="0" aria-keyshortcuts="ArrowUp ArrowDown ArrowLeft ArrowRight" xmlns="http://www.w3.org/2000/svg"></svg>
<figcaption class="legend"><span class="key bad" id="n-rectangle"></span><span class="key extra" id="n-impossible"></span>
<span class="key yes" id="n-witness"></span><span class="key neutral" id="n-unknown"></span></figcaption>
</figure>
<section class="inspector">
<div class="axes">
<label><span data-en="Disks" data-zh="盘数"></span><select id="v"></select></label>
<label><span data-en="Group width" data-zh="每组盘数"></span><select id="k"></select></label></div>
<div id="special"><button data-at="8,4" data-en="8 disks · 4 per group" data-zh="8 盘 · 每组 4 盘"></button><button data-at="10,5" data-en="10 disks · 5 per group" data-zh="10 盘 · 每组 5 盘"></button><button data-at="22,7" data-en="22 disks · 7 per group" data-zh="22 盘 · 每组 7 盘"></button></div>
<div aria-live="polite" aria-atomic="true" id="evidence">
<div id="result" class="tag"></div><h3 id="formula"></h3><strong id="finding"></strong><p id="reason"></p>
<a href="#layout" id="showLayout" data-en="Inspect groups ↓" data-zh="逐盘查看分组 ↓" hidden></a></div>
<dl><dt data-en="Groups per disk" data-zh="每盘组数"></dt><dd id="r"></dd>
<dt data-en="Total groups" data-zh="总组数"></dt><dd id="b"></dd>
<dt data-en="Shared groups per pair" data-zh="每对盘同组次数范围"></dt><dd id="range"></dd>
<dt data-en="Group lower bound" data-zh="按组计数下界"></dt><dd id="gmin"></dd>
<dt data-en="Disk upper bound" data-zh="按盘计数上界"></dt><dd id="dmax"></dd>
</dl>
<p class="caption" data-en="Click a mark, focus the plot and use arrow keys, or use the menus. Compare 10 disks with 22 disks. Both bounds meet in each example, yet only one admits a layout." data-zh="点击图中标记、聚焦图表后按方向键，或用菜单选择。对照 10 盘和 22 盘两个案例，二者的上下界都相等，却只有一个有解。"></p>
</section></div>
<section id="layout" hidden aria-labelledby="layoutTitle" tabindex="-1">
<div class="between"><h3 id="layoutTitle"></h3><a id="json" data-en="Download layout JSON" data-zh="下载布局 JSON"></a></div>
<p id="numbering" data-en="Disk numbers start at 1 here and at 0 in the JSON. Each row is a group, including repeated groups." data-zh="页面盘号从 1 开始，JSON 盘号从 0 开始。每行是一组，重复组也逐行保留。"></p>
<details id="offline">
<summary data-en="Check this file offline" data-zh="离线验收这份文件"></summary>
<p data-en="Save the JSON beside layouts.py in 3fs/intersections in the extracted v0.2.1 or later release. Run from that folder with Python 3.10+." data-zh="解压 v0.2.1 或更新版的压缩包，在 3fs/intersections 里将 JSON 和 layouts.py 放在一起。进入该目录，用 Python 3.10 或更高版本执行下方命令。"></p>
<code id="localcmd"></code>
<p data-en="Look for scope = single and the disk and group sizes you chose. Without --layout the checker reads the archive." data-zh="确认输出中的 scope 为 single，且盘数和组宽与选择相符。省略 --layout 时会检查整个内置档案。"></p>
<a href="https://github.com/VelVet8418/ai-eval-replays/releases" target="_blank" rel="noopener noreferrer" data-en="Get the release ZIP" data-zh="获取发行版压缩包"></a>
</details>
<div class="between">
<div class="axes">
<label><span data-en="Highlight disk" data-zh="高亮磁盘"></span><select id="disk"></select></label>
<label><input type="checkbox" id="only"><span data-en="Only this disk’s groups" data-zh="仅看含此盘的组"></span></label>
</div>
<strong id="total" aria-live="polite"></strong></div>
<div id="slots" role="list" tabindex="0" aria-labelledby="layoutTitle"></div>
</section>
</section>
<div class="reading">
<section><h3 data-en="Where the proof applies" data-zh="适用范围"></h3>
<p data-en="This check requires full allocation, fixed group width, equal disk degrees and active lower and upper bounds in the EC model. Omit a hard bound or leave targets unused and these calculations can reject valid layouts." data-zh="这里检验的是 EC 模型的全分配布局，要求组宽固定、每盘组数相同且上下界均为硬约束。若移除硬约束或有未使用的目标，直接套用可能误拒有解布局。"></p></section>
<section><h3 data-en="An independent small search" data-zh="独立小规模穷举"></h3>
<p data-en="Across 32 shapes and 288 windows, 7,273 layout representatives yielded 202 feasible windows. The earlier floor test excluded 81, rectangles another five. No feasible window was rejected in this search. These counts do not measure speed or production traffic." data-zh="32 种形状、288 个窗口共检查了 7,273 份代表布局，202 个窗口有解。原有下界判据排除 81 个，矩形判据另排除 5 个。这次穷举未误拒有解窗口。数据不能用来推算运行速度或生产负载。"></p></section></div>
</main>
<footer class="wrap"><span data-en="Independent DeepSeek 3FS study" data-zh="DeepSeek 3FS 独立复验"></span><div class="links">
<a id="classes" download="classifications.csv" data-en="Final classifications · CSV" data-zh="最终分类 · CSV"></a>
<a id="download" download="initial.csv" data-en="Initial screen · open is undecided · CSV" data-zh="初筛 · open 仍待查 · CSV"></a>
<a href="https://velvet8418.github.io/ai-eval-replays/3fs/intersections/retries/" target="_blank" rel="noopener noreferrer" data-en="Check later windows online" data-zh="在线查看重试窗口"></a>
<a href="https://github.com/VelVet8418/ai-eval-replays/tree/main/3fs/intersections" target="_blank" rel="noopener noreferrer" data-en="Proof and source" data-zh="证明与源码"></a></div></footer>
<script id="payload" type="application/json">__DATA__</script>
<script>
'use strict';
const $=id=>document.getElementById(id), put=(id,s)=>{$(id).textContent=s};
const {initial,examples,results}=JSON.parse($('payload').textContent);
let zh=navigator.language.toLowerCase().startsWith('zh'), mode=0, pair=0, v=8, k=4;
const T=(a,b)=>zh?b:a;
const seq=n=>Array.from({length:n},(_,i)=>i);
const choose=n=>n*(n-1)/2;
const labels='ABCDEF';
const pairList=n=>seq(n).flatMap(i=>seq(n-i-1).map(j=>[i,i+j+1]));
const spaces=(arr)=>arr.join(zh?'、':', ');
const counts=(r,i,j)=>r.groups.flatMap((g,n)=>g.includes(i)&&g.includes(j)?[n]:[]);
function drawPair(){
 const e=examples[mode], pairs=pairList(e.v);
 const [a,b]=pairs[pair], shared=counts(e,a,b), n=shared.length;
 const ok=n>=e.L && n<=e.U;
 const mark=ok?'#9be1d0':'#ffba91';
 const dx=408/e.v, x=i=>40+dx*(i+.5), y=i=>56+39*i;
 let s='';
 for(let i=0;i<e.v;i++){
   const active=i===a||i===b;
   if(active)s+='<rect x="'+(x(i)-dx*.43)+'" y="5" rx="10" width="'+(dx*.86)+'" height="268" fill="#453c72"/>';
   s+='<text x="'+x(i)+'" y="25" text-anchor="middle" class="'+(active?'focus':'')+'">'+(i+1)+'</text>';
 }
 for(let j=0;j<6;j++){
   s+='<text x="18" y="'+(y(j)+5)+'" text-anchor="middle" class="'+(shared.includes(j)?'focus':'')+'">'+labels[j]+'</text>';
   if(shared.includes(j))s+='<path d="M'+x(a)+' '+y(j)+'H'+x(b)+'" stroke="'+mark+'" stroke-width="2.3"/>';
 }
 if(n>1)for(const i of [a,b])s+='<path d="M'+x(i)+' '+y(shared[0])+'V'+y(shared[n-1])+'" stroke="'+mark+'" stroke-width="2.3"/>';
 for(let j=0;j<6;j++)for(let i=0;i<e.v;i++){
   const on=e.groups[j].includes(i), corner=(i===a||i===b)&&shared.includes(j);
   const color=corner?mark:on?'#d5ceff':'#817aa6';
   s+='<circle cx="'+x(i)+'" cy="'+y(j)+'" r="'+(corner?12:on?9:2.5)+'" fill="'+color+'"/>';
   if(corner)s+='<circle cx="'+x(i)+'" cy="'+y(j)+'" r="4.5" fill="#272047"/>';
 }
 $('diagram').innerHTML=s;
 $('diagram').setAttribute('aria-label',T('Disks numbered across, groups A through F down. Large dots mark membership. ','从左到右为磁盘编号，从上到下为 A 至 F 组。大圆点表示加入该组。')+$('members').textContent);
 $('pair').value=String(pair);
 const ids=spaces(shared.map(i=>labels[i]));
 const relation=ok?T('within the range','在范围内'):T('outside the range','超出范围');
 put('pairNote',T('Disks '+(a+1)+' and '+(b+1)+(ids?' meet in '+ids:' never meet')+'. '+n+(n===1?' shared group':' shared groups')+', '+relation+'. '+choose(n)+(choose(n)===1?' rectangle.':' rectangles.'),
 '盘 '+(a+1)+' 与盘 '+(b+1)+(ids?' 同在 '+ids+' 组':' 没有共同分组')+'，共 '+n+' 次，'+relation+'。形成 '+choose(n)+' 个矩形。'));
}
function display(){
 const e=examples[mode], pairs=pairList(e.v), bad=mode===0;
 document.querySelectorAll('[data-mode]').forEach(el=>el.setAttribute('aria-pressed',+el.dataset.mode===mode));
 put('size',T(e.v+' disks × 6 groups',e.v+' 盘 × 6 组'));
 $('pair').replaceChildren(...pairs.map(([a,b],i)=>new Option((a+1)+' & '+(b+1),i)));
 const frequencies=seq(e.r+1).map(n=>pairs.filter(([i,j])=>counts(e,i,j).length===n).length);
 const actual=frequencies.reduce((total,f,i)=>total+f*choose(i),0);
 put('members',e.groups.map((g,i)=>labels[i]+'     '+g.map(n=>String(n+1).padStart(2)).join('  ')).join('\n'));
 put('distribution',T('Pairs by shared group count. ','按同组次数统计盘对。')+spaces(frequencies.map((n,i)=>T(i+' shared → '+n+' pairs',i+' 次 → '+n+' 对'))));
 drawPair();
 const x=e.group_min2,y=e.disk_max2, max=Math.max(x,y);
 $('status').className='tag '+(bad?'fail':'valid');
 put('status',bad?T('Impossible for every layout','已证明无解'):T('Verified layout','已有合规布局'));
 put('verdict',[
  T('At least 18, but at most 16','至少 18，却至多 16'),
  T('The same layout now fits','同一份布局现在可行'),
  T('Another layout fits a lower floor','降低下限，换一份布局也有解'),
  T('The bounds meet at 30','上下界同为 30，仍有解')][mode]);
 put('shape',T(e.k+' disks per group, 3 groups per disk. Pairs must share '+e.L+'–'+e.U+' groups.','每组 '+e.k+' 块盘，每盘加入 3 组。每对盘需同组 '+e.L+' 至 '+e.U+' 次。'));
 put('lower',x);put('upper',y);
 $('lowerBar').style.width=(100*x/max)+'%'; $('upperBar').style.width=(100*y/max)+'%';
 document.querySelector('.bars').classList.toggle('good',!bad);
 put('comparison',bad?T('Each rectangle marks two disks in two shared groups. Whether counted by row or by column, the total must be twice the number of rectangles. These bounds conflict.','两块盘共同出现在两组，就形成一个矩形。将所有矩形计两遍，总数必须相同。这两个界相互矛盾。'):
 T('All '+pairs.length+' pairs meet the limits. The matrix contains '+actual+' rectangles, giving '+2*actual+' when each is counted twice.','全部 '+pairs.length+' 对盘都满足限制。矩阵中有 '+actual+' 个矩形，每个计两遍，结果为 '+2*actual+'。'));
 put('observed',[
 T('Each large dot marks a disk in a group. Four pairs share three groups, exceeding the cap of two. Try raising it.','大圆点表示该列的盘加入这一行的组。4 对盘都同组 3 次，超过上限 2。试试放宽上限。'),
 T('Four pairs now share three groups each. The remaining 24 pairs meet once each.','放宽后，4 对盘各同组 3 次，其余 24 对盘各同组 1 次。'),
 T('This is a separate comparison. Four pairs never meet, which only works when the floor is zero.','这是单独调整下限的对照。4 对盘从未同组，只有下限为零时才允许。'),
 T('The matrix establishes feasibility here. Equal bounds can also hide impossible cases, as the 22-disk example below shows.','这里由矩阵证明可行。仅凭等号无法判定有解，下方的 22 盘案例就是反例。')][mode]);
 const q=e.k*(e.r-1), h=Math.floor(q/5), t=q%5, S=e.r*(e.k-1);
 const largest=seq(e.v-1).map((_,i)=>e.L+Math.min(e.U-e.L,Math.max(0,S-(e.v-1)*e.L-i*(e.U-e.L))));
 const smallest=seq(5).map(i=>h+(i<t?1:0));
 put('numbers',T('C(n) = n(n−1)/2 counts unordered pairs.','C(n) = n(n−1)/2 表示无序对数。')+'\n\n'+
 T('Overlaps of one group with the other five','一组与另外五组的交集大小')+'\n'+
 smallest.join(' + ')+' = '+q+'\n6 × ('+smallest.map(i=>'C('+i+')').join(' + ')+') = '+x+'\n\n'+
 T('Shared groups of one disk with all peers','一块盘与其他各盘的同组次数')+'\n'+
 largest.join(' + ')+' = '+S+'\n'+e.v+' × ('+largest.map(i=>'C('+i+')').join(' + ')+') = '+y);
}
const MAP=new Map(initial.map(a=>[a[0]+','+a[1],a]));
const X=v=>40+(v-3)*14.8,Y=k=>12+(k-2)*14.3;
const category=state=>({
 rectangle:T('Ruled out by rectangles','矩形计数排除'),
 impossible:T('Ruled out separately','附加证明排除'),
 witness:T('Verified layout','已有合规布局'),
 unknown:T('Unresolved','暂未判定')
}[state]);
const colors={rectangle:'#ffba91',impossible:'#ff98bd',witness:'#9be1d0',unknown:'#d5ceff'};
function mark(state){
 if(state==='rectangle')return '<path class="mark" d="M0 -6.2 6.2 0 0 6.2 -6.2 0Z" fill="#ffba91"/>';
 if(state==='impossible')return '<circle r="5" fill="transparent" class="mark"/><path d="M-4 -4 4 4M4 -4 -4 4" stroke="#ff98bd" stroke-width="2.5"/>';
 if(state==='witness')return '<circle class="mark" r="3.7" fill="#9be1d0"/>';
 return '<circle class="mark" r="4.2" fill="none" stroke="#d5ceff" stroke-width="1.8"/>';
}
function explain(key,x,y,state,proof){
 if(state==='rectangle')return T('The group lower bound exceeds the disk upper bound by '+(x-y)+'. No layout can meet both bounds.','按组计数的下界超过按盘计数的上界 '+(x-y)+'，所有布局都无法同时满足这两个界。');
 if(state==='unknown')return T('These bounds overlap. No layout or separate exclusion is recorded for this window.','两个界相交。现有数据尚未给出合规布局或其他排除证明。');
 if(state==='witness')return T('All '+choose(v)+' disk pairs meet the required range in the layout below. Every group size and disk degree was checked.','下方布局的全部 '+choose(v)+' 对盘均满足同组次数限制，每组盘数和每盘组数也已核验。');
 const det={'20,5':'25 × 5⁹ × 3¹⁰','22,7':'49 × 5²¹','22,15':'225 × 5²¹','22,17':'289 × 3¹⁰ × 5¹¹'}[key];
 if(proof==='gram'&&det)return T('The square incidence matrix X would have det(XXᵀ) = '+det+', which cannot equal the square of an integer.','方阵 X 为整数关联矩阵，应有 det(XXᵀ) = '+det+'，但这个数不可能是整数的平方。');
 const name=({mod3:T('a modulo 3 argument','模 3 论证'),matching:T('a matching argument','匹配论证'),cycles:T('a cycle argument','环结构论证')})[proof];
 return T('A separate impossibility proof uses '+(typeof name==='string'?name:proof)+'. See the proof and source below.','由独立的'+(typeof name==='string'?name:proof)+'排除，详见页尾的证明与源码。');
}
function showGroups(){
 const groups=results[v+','+k][2];
 if(!groups)return;
 const disk=+$('disk').value, only=$('only').checked;
 let n=0,s='';
 groups.forEach((group,i)=>{
   const hit=group.includes(disk);
   if(hit)n++;
   if(only&&!hit)return;
   const members=group.map(d=>d===disk?'<mark>'+(d+1)+'</mark>':'<b>'+(d+1)+'</b>').join(' ');
   s+='<div role="listitem" class="slot'+(hit?' hit':'')+'"><span>#'+(i+1)+'</span><div>'+members+'</div></div>';
 });
 put('total',T('Disk '+(disk+1)+' in '+n+' of '+groups.length+' groups','盘 '+(disk+1)+' 在 '+groups.length+' 组中出现 '+n+' 次'));
 $('slots').innerHTML=s;
 $('slots').scrollTop=0;
}
$('disk').onchange=showGroups;
$('only').onchange=showGroups;
function layout(key,groups){
 $('showLayout').hidden=$('layout').hidden=!groups;
 if(!groups){
   $('slots').replaceChildren();
   $('json').removeAttribute('href');
   $('json').removeAttribute('download');
   put('localcmd','');
   $('disk').dataset.key='';
   return;
 }
 if($('disk').dataset.key!==key){
   $('disk').replaceChildren(...seq(v).map(d=>new Option(String(d+1),d)));
   $('disk').dataset.key=key;
 }
 put('layoutTitle',T('Layout for '+v+' disks, '+k+' per group',v+' 盘布局，每组 '+k+' 盘'));
 $('json').download='layout-'+v+'-'+k+'.json';
 put('localcmd','python -I -B -S -X utf8 layouts.py --layout '+$('json').download);
 $('json').href='data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify({v,k,groups})+'\n');
 showGroups();
}
function atlas(){
 const totals={rectangle:0,impossible:0,witness:0,unknown:0};
 for(const [state] of Object.values(results))totals[state]++;
 for(const [state,n] of Object.entries(totals))put('n-'+state,n+' · '+category(state));
 const {rectangle,impossible,witness,unknown}=totals;
 put('summary',T(
   'Each first window sets the allowed number of shared groups per pair under the default EC degree search. Of '+initial.length+' windows, rectangles rule out '+rectangle+' and separate proofs exclude another '+impossible+'. '+witness+' have checked layouts. '+(unknown?unknown+' remain unresolved.':'All windows are accounted for.'),
   '按 EC 默认规则选择每盘组数，首窗规定每对盘同组次数的范围。'+initial.length+' 个首窗中，矩形计数排除 '+rectangle+' 个，其他证明另排除 '+impossible+' 个，'+witness+' 个已有合规布局。'+(unknown?'尚有 '+unknown+' 个未判定。':'全部首窗均已判定。')));
 $('special').querySelectorAll('.shortcut').forEach(el=>el.remove());
 for(const state of ['witness','impossible','unknown']){
   const key=Object.keys(results).find(id=>results[id][0]===state&&(state!=='impossible'||results[id][1]!=='gram'));
   if(!key)continue;
   const button=document.createElement('button');
   button.className='shortcut';
   button.dataset.at=key;
   button.textContent=(state==='impossible'?T('Other proof','附加证明'):category(state))+' · '+key.replace(',',' × ');
   button.onclick=()=>pick(key);
   $('special').append(button);
 }
 let s='';
 for(const n of [3,8,12,16,20,24,28,32])s+='<text x="'+X(n)+'" y="451" text-anchor="middle">'+n+'</text>';
 for(const n of [2,6,10,14,18,22,26,31])s+='<text x="20" y="'+(Y(n)+4)+'" text-anchor="end">'+n+'</text>';
 for(const [a,b,r,n,l,u,g,d] of initial){
   const cx=X(a),cy=Y(b),state=results[a+','+b][0];
   s+='<g class="cell" data-status="'+state+'" data-id="'+a+','+b+'" transform="translate('+cx+','+cy+')"><title>'+T(a+' disks, width '+b,a+' 盘，组宽 '+b)+' · '+g+(g>d?' > ':g===d?' = ':' < ')+d+' · '+category(state)+'</title><rect x="-7.4" y="-7.15" width="14.8" height="14.3" fill="transparent"/>'+
   mark(state)+'</g>';
 }
 s+='<g pointer-events="none"><text x="54" y="288" class="small">'+T('Group width ↓','每组盘数 ↓')+'</text><text x="54" y="313" class="small">'+T('Disk count →','盘数 →')+'</text><text x="54" y="361" id="onMap" style="font-size:26px;font-weight:650;fill:white"></text><text id="mapResult" x="54" y="390"></text><circle id="cursor" r="8.2" fill="#272047" stroke="#fff" stroke-width="2.3"/><circle id="dot" r="4.3"/></g>';
 $('map').innerHTML=s;

}
function inspect(){
 const [, ,r,b,L,U,x,y]=MAP.get(v+','+k);
 $('v').value=String(v);
 if($('k').options.length!==v-2)$('k').replaceChildren(...seq(v-2).map(i=>new Option(String(i+2),i+2)));
 $('k').value=String(k);
 document.querySelectorAll('[data-at]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.at===v+','+k));
 const key=v+','+k,impossible=x>y;
 const [state,proof,groups]=results[key];
 $('cursor').setAttribute('cx',X(v));$('cursor').setAttribute('cy',Y(k));
 $('dot').setAttribute('cx',X(v));$('dot').setAttribute('cy',Y(k));$('dot').setAttribute('fill',colors[state]);
 put('onMap',v+' × '+k); put('r',r);put('b',b);put('range',L+'–'+U);put('gmin',x);put('dmax',y);
 const equation=x+(x===y?' = ':impossible?' > ':' < ')+y;
 put('formula',equation);put('mapResult',equation);
 $('mapResult').setAttribute('class',impossible?'fail':'open');
 $('map').setAttribute('aria-label',T('Use arrows to select a window. '+v+' disks, width '+k+'. ','按方向键选择窗口。'+v+' 盘，组宽 '+k+'。')+equation+' · '+category(state));
 $('result').className='tag '+(impossible?'fail':'open');
 put('result',impossible?T('Ruled out by rectangles','矩形计数已排除'):T('Rectangle test inconclusive','矩形计数未能判定'));
 $('finding').hidden=impossible;
 $('finding').dataset.status=state;
 put('finding',category(state)+(state==='impossible'?' · '+proof:''));
 put('reason',explain(key,x,y,state,proof));
 layout(key,groups);
}
function language(){
 document.documentElement.lang=zh?'zh-CN':'en';
 document.querySelectorAll('[data-en]').forEach(el=>el.textContent=zh?el.dataset.zh:el.dataset.en);
 document.title=T('3FS placement lab','3FS 磁盘分组实验');
 put('lang',T('中文','English'));$('lang').lang=zh?'en':'zh-CN';
 $('modes').setAttribute('aria-label',T('Example windows','示例约束'));
 $('prev').setAttribute('aria-label',T('Previous disk pair','上一对盘'));
 $('next').setAttribute('aria-label',T('Next disk pair','下一对盘'));
 display();atlas();inspect();
}
$('lang').onclick=()=>{zh=!zh;language()};
document.querySelectorAll('[data-mode]').forEach(el=>el.onclick=()=>{
 if((mode===3)!==(+el.dataset.mode===3))pair=0;
 mode=+el.dataset.mode;display();
});
$('pair').onchange=()=>{pair=+$('pair').value;drawPair()};
function move(dir){const size=$('pair').options.length;pair=(pair+size+dir)%size;drawPair()}
$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);
$('v').replaceChildren(...seq(30).map(i=>new Option(String(i+3),i+3)));
$('v').onchange=()=>{v=+$('v').value;k=Math.min(k,v-1);inspect()};
$('k').onchange=()=>{k=+$('k').value;inspect()};
function pick(s){[v,k]=s.split(',').map(Number);inspect()}
$('map').onkeydown=ev=>{
 if(ev.ctrlKey||ev.metaKey||ev.altKey)return;
 if(ev.key==='ArrowLeft'){v=Math.max(3,v-1);k=Math.min(k,v-1)}
 else if(ev.key==='ArrowRight')v=Math.min(32,v+1);
 else if(ev.key==='ArrowUp')k=Math.max(2,k-1);
 else if(ev.key==='ArrowDown')k=Math.min(v-1,k+1);
 else return;
 ev.preventDefault();inspect();
};
$('map').onclick=ev=>{const cell=ev.target.closest('[data-id]');if(cell)pick(cell.dataset.id)};
document.querySelectorAll('[data-at]').forEach(el=>el.onclick=()=>pick(el.dataset.at));
const csv='v,k,r,b,lb,ub,L,U,group_min2,disk_max2,result\n'+initial.map(([a,b,c,d,e,f,g,h])=>[a,b,c,d,1,0,e,f,g,h,g>h?'rectangle':'open'].join(',')).join('\n')+'\n';
const classes='v,k,status,evidence\n'+initial.map(([a,b])=>[a,b,...results[a+','+b].slice(0,2)].join(',')).join('\n')+'\n';
$('classes').href='data:text/csv;charset=utf-8,'+encodeURIComponent(classes);
$('download').href='data:text/csv;charset=utf-8,'+encodeURIComponent(csv);
language();
</script>
</body>
</html>'''


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    page = PAGE.replace("__DATA__", dataset()) + "\n"
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    target = HERE / "index.html"
    if parser.parse_args().check:
        if target.read_text(encoding="utf8") != page:
            raise SystemExit("Stale index.html")
        print("Offline explorer matches the checked inputs.")
    else:
        target.write_bytes(page.encode("utf8"))
