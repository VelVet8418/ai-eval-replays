"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const source = JSON.parse($("observations").textContent);
  const code = (a,b,c,d) => [a,b,c,d].join(".");
  const byKey = new Map(source.cases.map((row,i)=>[code(...row),i]));
  const url = new URL(location.href);
  let en = url.searchParams.get("lang")==="en";
  const tx = (a,b)=>en ? b : a;
  const msg = key=>words[key][Number(en)];
  let state = [6,12,0,0];
  let next = state, memo = [12,0];
  let current, instance;
  const say = (id,text)=>{$(id).textContent=text;};
  const pretty = v=>v===null ? "—" : Number(v.toFixed(9)).toString();
  const verdict = v=>v==="no clear difference" ? tx("无明确差异","No clear difference") : v[0]+tx(" 更高"," higher");
  const scoreText = (side, count)=>side+" "+count+"/40";
  const setPressed = (b,value)=>b.setAttribute("aria-pressed",String(value));
  const valid = key => byKey.has(key);
  function setLanguage(flag){
    en=flag;
    document.documentElement.lang = en ? "en" : "zh-Hans";
    document.title = msg("title")+" · "+msg("brand");
    document.querySelectorAll("[data-msg]").forEach(el=>{el.textContent=msg(el.dataset.msg);});
    document.querySelectorAll("[data-a11y]").forEach(el=>el.setAttribute("aria-label", msg(el.dataset.a11y)));
    setPressed($("zh"),!en);
    setPressed($("en"),en);
    say("platforms",tx("运行环境为 ","Recorded with ")+
      source.runs.map(([os,py])=>os+" / Python "+py).join(tx("、",", "))+tx("。","."));
    say("hash","observations.json · SHA-256 "+source.source);
  }
  function updateLink(){
    if(location.protocol==="file:") return;
    const u = new URL(location.href);
    u.searchParams.set("lang",en?"en":"zh");
    u.searchParams.set("case",code(...state));
    try { history.replaceState(null,"",u); } catch(_){}
  }
  function grid(id, pieces){
    const display=$(id);
    display.hidden=!pieces.length;
    while(display.children.length<40){
      const cell=document.createElement("span");
      cell.setAttribute("aria-hidden","true");
      display.append(cell);
    }
    const desc=[];
    let index=0;
    for(const [pattern,amount,text] of pieces){
      if(amount>0) desc.push(text+" "+amount);
      for(let j=0;j<amount;j++)display.children[index++].className=pattern;
    }
    if(index!==40 && pieces.length)throw Error("Each group should contain 40 items");
    display.setAttribute("aria-label",desc.join(tx("，",", "))||tx("另一组未参与","No second group"));
    const detail=$(id==="targetDots" ? "focusSummary" : "neighborSummary");
    detail.replaceChildren();
    detail.hidden=!pieces.length;
    for(const [pattern,amount,text] of pieces){
      if(!amount)continue;
      const item=document.createElement("span"),shape=document.createElement("i"),n=document.createElement("b");
      shape.className="mini "+pattern;
      shape.setAttribute("aria-hidden","true");
      n.textContent=amount;
      item.append(shape,document.createTextNode(text),n);
      detail.append(item);
    }
  }
  function knob(id, v, high, note){
    const s=$(id);s.max=high;s.value=v;
    s.style.setProperty("--fill", (high>Number(s.min) ? ((v-Number(s.min))*100/(high-Number(s.min))) : 0)+"%");
    s.setAttribute("aria-valuetext",note);
  }
  function displayScores(f){
    const holder=$("scores");holder.replaceChildren();
    for(const [letter,n] of [["A",f[0]],["B",f[1]]]){
      const el=document.createElement("span");
      el.textContent=scoreText(letter,Math.round(n*0.4));
      holder.append(el);
    }
  }
  function mainCause(w,k,g,side,changed){
    if(k===-1)return tx("只有一组，原始 p 不需要再乘 2。没有未评分题，两次计算相同。",
      "With one group there is no second test to adjust for. All 40 pairs were scored.");
    if(k===-2)return tx("另一组没有一道题由双方共同评分。候选复核时保留两组，并将另一组的 p 设为 1。"+(changed?"这使目标组失去胜出条件。":"目标组的结论保持。"),
      "No question in the other group was scored on both sides. The candidate keeps both tests and assigns the other p = 1 for the recheck. "+(changed?"The win no longer holds.":"The verdict holds."));
    if(k===0)return tx("另一组全平，p 为 1。目标组排第一，p 乘 2。两组没有未评分题，复核结果不变。",
      "The other group ties throughout, giving p = 1. The focus group comes first, so its p doubles in both calculations.");
    if(changed)return tx("把 "+(k-g)+" 次未评分记零，另一组的 p 更小。排除这些题后，目标组的校正 p 从 0.03125 变为 0.0625，超过 0.05。",
      "Counting "+(k-g)+" unscored "+((k-g)===1?"reply":"replies")+" as zero puts the other group first. On jointly scored questions the adjusted p here returns to 0.0625, above 0.05.");
    if(k===g)return tx("这 "+k+" 题都是实际答错。复核时没有题被删去，两组的排序和结论都保留。",
      ""+(k===1?"The only difference is a real error":"All "+k+" differences are real errors")+". Both calculations use the same questions, so the verdict holds.");
    if(w>=7)return tx("目标组有 "+w+" 题仅 "+side+" 答对。即使原始 p 乘 2 也低于 0.05，且区间不含零。另一组的缺分不会决定这次胜出。",
      "Only "+side+" got these "+w+" questions right. Even twice the raw p stays below 0.05 and the interval excludes zero. This win survives either ordering.");
    if(w===5)return tx("仅有 5 题分出胜负，原始 p 已是 0.0625。校正后不会变得更小，仍无明确差异。",
      "Five one-sided wins give a raw p of 0.0625. Adjustment cannot lower it, so the result stays inconclusive.");
    if(g>=7)return tx("去掉 "+(k-g)+" 次未评分后，另一组仍有 "+g+" 题只有 "+side+" 答对。它的 p 仍较小，目标组的结论保留。",
      "After dropping unscored replies, "+side+" still wins "+g+" in the other group. Its p remains smaller, so the focus verdict holds.");
    return tx("另一组至多有 6 题分出胜负。目标组先校正或并列，校正 p 为 0.0625。没有足够证据判定哪方更高。",
      "With at most six differences in the other group, the focus group ranks first or ties. Its adjusted p of 0.0625 is too high to call a winner.");
  }
  function fillTable(w,k,f,p){
    function rank(q){
      if(!p)return tx("唯一","Only");
      if(f[3]===q)return tx("并列","Tied");
      return f[3]<q ? tx("第一","First") : tx("第二","Second");
    }
    const rows=[
      [tx("目标组题数","Focus pairs"),40,40],
      [tx("另一组题数","Other pairs"),p?40:"—",p?p[7]:"—"],
      [tx("目标组原始 p","Focus raw p"),pretty(f[3]),pretty(f[3])],
      [tx("另一组原始 p","Other raw p"),p?pretty(p[4]):"—",p?(p[6]===null?"1 *":pretty(p[6])):"—"],
      [tx("目标组按 p 排序","Focus rank by p"),rank(p?p[4]:null),rank(p?(p[6]??1):null)],
      [tx("目标组校正 p","Focus adjusted p"),pretty(f[4]),pretty(f[5])]
    ];
    const body=$("values");body.replaceChildren();
    for(const [title,v1,v2] of rows){
      const tr=document.createElement("tr"),heading=document.createElement("th");
      heading.scope="row";heading.textContent=title;tr.append(heading);
      for(const value of [v1,v2]){
        const td=document.createElement("td");td.textContent=value;tr.append(td);
      }
      body.append(tr);
    }
    const equal=tx("两组原始 p 相等时，校正结果也相同。","Tied raw p-values get the same adjustment.");
    const m1=tx("目标组只有 "+w+" 题分出胜负，方向相同。双侧精确 McNemar 检验给出 2 ÷ 2 的 "+w+" 次方，即 "+pretty(f[3])+"。",
      "Only "+w+" questions separate the runs, all in one direction. The exact two-sided McNemar test gives 2 divided by 2 to the power "+w+", or "+pretty(f[3])+".");
    const m2=tx("Holm 校正先处理较小的 p，将其乘 2 并以 1 为上限。较大的 p 取它自身与前一步结果的较大值。"+equal,
      "Holm doubles the smaller p, capped at 1. For the larger p, take the larger of its original value and the first adjustment. "+equal);
    say("method1",m1);
    say("method2",p?m2:tx("现在只有目标组一个检验，原始 p 等于校正 p。加入另一组后两个检验共享 Holm 校正。","There is only one test here, so raw and adjusted p are equal. Adding another test brings both into the Holm adjustment."));
    const lines=[];
    if(k===-2)lines.push(tx("* 未保留共同评分题。这里的 1 是候选规则的占位值。","* No jointly scored questions remain. The candidate assigns 1 in the recheck."));
    const suffix=tx("共同评分列的校正 p 由本页另算。原报告里的主分析校正 p 保持不变。表内 p 最多显示九位小数。胜出要求校正 p 小于 0.05 且 95% 区间不含零，候选还要求两轮方向一致。","The joint adjusted p is computed here. Both reports keep the same primary adjusted p. Values use up to nine decimals. A win needs adjusted p below 0.05 and a 95% interval excluding zero. The candidate requires the same winner in both passes.");
    lines.push(suffix);
    say("tableNote",lines.join(" "));
  }
  function hint(w,k,g,r){
    let note,action;
    if(w===6 && k>=7 && g===6){
      next=[w,k,7,r];note=tx("再确认一道错答，分数仍然不变。","One more confirmed error leaves both primary scores unchanged.");
      action=tx("改成 7 道错答","Try 7 wrong");
    }else if(w===6 && k>=7 && g===7){
      next=[w,k,6,r];note=tx("退回一道，检查结论从哪里开始变化。","Remove one confirmed error to find the cutoff.");
      action=tx("改成 6 道错答","Try 6 wrong");
    }else if(w===6 && k>=7){
      next=[w,k,6,r];note=tx("只改未评分和错答的占比，主分析分数不变。","Changing the mix of errors and exclusions keeps both primary scores fixed.");
      action=tx("先试 6 道错答","Try 6 wrong");
    }else if(w===6 && k===6 && g===0){
      next=[6,7,0,r];note=tx("差一题就到这组实验的分界。","This setting is one step from the cutoff.");
      action=tx("试 7 次未评分","Try 7 unscored");
    }else{
      next=[6,12,0,r];note=tx("回到 6 胜、34 平的目标组。","Return to six wins and 34 ties.");
      action=tx("看 12 次未评分","Try 12 unscored");
    }
    say("nudge",note);say("tryIt",action);
  }
  function render(candidate,link=true){
    const key=code(...candidate);
    if(!valid(key))throw Error("No recorded setting");
    instance=byKey.get(key);
    const [wins,k,g,flip,i,j]=source.cases[instance];
    state=[wins,k,g,flip];
    if(k>=0)memo=[k,g];
    const f=source.focus[i],p=j===null?null:source.peers[j];
    const side=flip?"A":"B",other=flip?"B":"A";
    const changed=f[6]!==f[7];
    document.querySelectorAll("[data-preset]").forEach(btn=>{
      const z=btn.dataset.preset;
      setPressed(btn,z==="ties"?k===0:(z==="missing"?k===12&&g===0:k===12&&g===12));
    });
    setPressed($("flip"),!!flip);
    displayScores(f);
    const exclusive=tx("仅 "+side+" 答对",side+" only");
    const both=tx("都答对","Both correct");
    grid("targetDots",[["wrong",wins,exclusive],["tie",40-wins,both]]);
    let pieces;
    if(k===-1)pieces=[];
    else if(k===-2)pieces=[["lost",20,tx(other+" 未评分",other+" unscored")],["split",20,tx(side+" 未评分",side+" unscored")]];
    else pieces=[["wrong",g,tx(other+" 答错",other+" wrong")],["lost",k-g,tx(other+" 未评分",other+" unscored")],["tie",40-k,both]];
    grid("neighborDots",pieces);
    say("countSummary",p?tx("双方都评分 "+p[7]+" / 40",p[7]+" of 40 jointly scored"):tx("未加入比较","Excluded"));
    $("mixBox").hidden=k<=0;
    $("edgeCase").hidden=k>0;
    if(k<=0){
      const text=k===0?tx("另一组 40 题双方都答对。切到「12 次未评分」，看目标组在答卷不变时的判决。",
        "Both runs got every question right in the other group. Try “12 unscored” and watch the focus verdict."):
        k===-1?tx("这里只比较一组，没有第二个检验参与 Holm 校正。","Only the focus group is included. There is no second test to adjust for."):
        tx("前 20 题只有 "+side+" 得到评分且全对，后 20 题只有 "+other+" 得到评分且全错。","Only "+side+" was scored on the first 20, all right. Only "+other+" was scored on the last 20, all wrong.");
      say("edgeCase",text);
    }
    knob("genuine",g,Math.max(1,k),tx("答错 "+g+" 题，未评分 "+Math.max(0,k-g)+" 题",g+" wrong and "+Math.max(0,k-g)+" unscored"));
    say("gVal",g+" / "+Math.max(0,k));
    $("subtract").setAttribute("aria-disabled",String(g===0));
    $("add").setAttribute("aria-disabled",String(g>=k));
    $("mode").value=k===-2?"disjoint":k===-1?"single":"normal";
    knob("hits",wins,9,tx("仅 "+side+" 答对 "+wins+" 题",wins+" extra correct for "+side));
    knob("total",memo[0],20,tx("另一组 "+memo[0]+" 题",memo[0]+" in the other group"));
    $("total").disabled=k<0;
    say("hitValue",wins);say("totalValue",k<0?"—":k);
    say("changed",changed?tx("判决改变","Verdict changed"):tx("判决一致","Same verdict"));
    $("changed").classList.toggle("diff",changed);
    say("oldResult",verdict(f[6]));say("newResult",verdict(f[7]));
    for(const [tag,n] of [["old",f[4]],["new",f[5]]]){
      say(tag+"P","p = "+pretty(n));
      $(tag+"Mark").style.width=String(n*800)+"%";
    }
    say("why",mainCause(wins,k,g,side,changed));
    say("interval","B − A · 95% "+tx("区间","CI")+" ["+f[2].map(n=>n.toFixed(2)).join(", ")+"] "+tx("百分点","pp"));
    fillTable(wins,k,f,p);hint(wins,k,g,flip);
    say("identifier",String(instance+1).padStart(4,"0")+" / 2330");
    say("announce",tx("目标组原版"+verdict(f[6])+"，候选"+verdict(f[7])+"。共同评分复核 p 为 "+pretty(f[5]),
      "Baseline "+verdict(f[6])+". Candidate "+verdict(f[7])+". Joint adjusted p "+pretty(f[5])+"."));
    current={setting:state.slice(),focus:f,peer:p};
    if(link) updateLink();
  }
  const schema={
    revision:"google-deepmind/gbench",
    setting:["one_side_wins_in_focus","total_in_peer (-1 absent, -2 disjoint)","wrong_in_peer","swap_runs"],
    focus:["score_a","score_b","ci95_B_minus_A_pp","raw_p","primary_holm","joint_holm_independent","baseline_verdict","candidate_verdict"],
    peer:["score_a","score_b","unscored_a","unscored_b","raw_p","primary_holm","joint_raw_p_or_null","joint_pairs","verdict"],
    cases:"Each row is a setting followed by the zero-based indices into focus and peers. A null peer means no second test.",
    rule:"Two-sided exact McNemar on discordant pairs. Shared Holm family. Use p = 1 in the recheck if no joint pairs remain.",
    limits:"Synthetic outcomes, local candidate, not an upstream release. No live models."
  };
  function download(all){
    const payload = all ? {schema,...source} : {schema,revision:source.revision,runs:source.runs,source:source.source,...current};
    const out = new Blob([JSON.stringify(payload,null,2)+"\n"],{type:"application/json"});
    const anchor=document.createElement("a");
    anchor.href=URL.createObjectURL(out);
    anchor.download=all?"same-forty-all.json":"same-forty-"+String(instance+1).padStart(4,"0")+".json";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(()=>URL.revokeObjectURL(anchor.href),6000);
    say("announce",tx("已请求下载记录。","Record download requested."));
  }
  $("export").onclick=()=>download(false);
  $("downloadAll").onclick=()=>download(true);
  for(const button of document.querySelectorAll("[data-preset]")){
    button.onclick=()=>{
      const mode=button.dataset.preset;
      render([state[0],mode==="ties"?0:12,mode==="wrong"?12:0,state[3]]);
    };
  }
  $("flip").onclick=()=>render([state[0],state[1],state[2],1-state[3]]);
  $("genuine").oninput=e=>render([state[0],state[1],Number(e.target.value),state[3]]);
  $("hits").oninput=e=>render([Number(e.target.value),...state.slice(1)]);
  $("total").oninput=e=>{
    const v=Number(e.target.value);
    render([state[0],v,Math.min(v,state[2]),state[3]]);
  };
  $("mode").onchange=e=>{
    const v=e.target.value;
    render([state[0],...(v==="normal"?memo:[v==="single"?-1:-2,0]),state[3]]);
  };
  $("subtract").onclick=()=>state[2]>0&&render([state[0],state[1],state[2]-1,state[3]]);
  $("add").onclick=()=>state[2]<state[1]&&render([state[0],state[1],state[2]+1,state[3]]);
  $("tryIt").onclick=()=>render(next);
  $("reset").onclick=()=>{memo=[12,0];render([6,12,0,0]);};
  for(const tag of ["zh","en"]){
    $(tag).onclick=()=>{setLanguage(tag==="en");render(state);};
  }
  const initial=url.searchParams.get("case");
  if(valid(initial))state=initial.split(".").map(Number);
  setLanguage(en);
  render(state,false);
})();