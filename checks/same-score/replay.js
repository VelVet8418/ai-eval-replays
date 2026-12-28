(() => {
  const $ = id => document.getElementById(id);
  const data = JSON.parse($("observations").textContent);
  const initial = new URL(location.href).searchParams;
  const keys = Object.keys(words.en.scenarios);
  const models = ["SmolLM", "SmolLM2"];
  const programs = ["first", "cached", "fresh"];
  const state = {
    locale: initial.get("lang") === "zh" ? "zh" : "en",
    test: keys.includes(initial.get("set")) ? initial.get("set") : "numeric",
    route: initial.get("switch") || "0",
    idx: initial.get("q") || "8"
  };
  const pad = n => String(n).padStart(2, "0");
  const pct = v => String(v) + "%";
  const plain = (id, text) => { $(id).textContent = text; };
  const element = (name, cls, text) => {
    const node = document.createElement(name);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const wr = () => words[state.locale];
  const zh = () => state.locale === "zh";
  const isFixed = () => state.test === "fixture";
  const isWindows = () => state.test === "windows";
  const allGroups = () => isFixed() ? data.fixed_replies.record.items :
    isWindows() ? data.windows.base.groups : data.cases[state.test].runs.base;
  const goodInt = (v, n, fallback) => /^\d{1,2}$/.test(String(v)) && Number(v) < n ? Number(v) : fallback;
  const modelFor = r => typeof r.model === "string" ? r.model : models[r.model];
  const modelId = r => r.name || r.model;
  const reused = r => Boolean(r.hit || r.reused);
  const textIf = (a, b) => zh() ? a : b;
  const count = () => isFixed() ? 4 : 12;
  const defaultItem = () => isFixed() ? 0 : 7;
  const inputSet = () => data.cases[isWindows() ? "numeric" : state.test];
  function attach(record, first) {
    const original = reused(record) ? first : record;
    if (isFixed()) return {...record, writer:original, traces:[]};
    const p = inputSet().profiles[original.model];
    const traces = p.inference.slice();
    if (isWindows()) {
      const direct = data.direct.find(r => r.host === "Windows" && r.model === original.model);
      direct.differences.numeric.forEach(r => { traces[r.idx] = r; });
    }
    const items = isWindows() ? data.windows.base.items[original.model] : p.items;
    return {...record, writer:original, traces, items};
  }
  function current() {
    const group = allGroups()[state.route];
    const first = attach(group.first, group.first);
    const a = attach(group.cached, group.first);
    const b = attach(group.fresh || group.direct, group.first);
    const questions = isFixed() ? a.items.map((r,i) => ({prompt:String(i), gold:String(100+i)})) : inputSet().bank;
    const texts = [], credits = [], both = [];
    for (const i of questions.keys()) {
      if (a.items[i].answer !== b.items[i].answer) texts.push(i);
      if (a.items[i].right !== b.items[i].right) credits.push(i);
      if (a.items[i].right && b.items[i].right) both.push(i);
    }
    return {first, a, b, questions, texts, credits, both};
  }
  let urlTimer, lastWrite = -Infinity;
  function updateUrl() {
    clearTimeout(urlTimer);
    if (performance.now() - lastWrite < 420) {
      urlTimer = setTimeout(writeUrl, 440);
    } else {
      writeUrl();
    }
  }
  function writeUrl() {
    const addr = new URL(location.href);
    addr.searchParams.set("lang",state.locale);
    addr.searchParams.set("set",state.test);
    addr.searchParams.set("switch",String(state.route));
    addr.searchParams.set("q",String(state.idx+1));
    if (addr.href === location.href) return;
    lastWrite = performance.now();
    try { history.replaceState(null, "", addr.href); } catch (_) { /* file URLs may be read-only */ }
  }
  function option(value, text) {
    const opt = element("option", "", text);
    opt.value = value;
    return opt;
  }
  function localize() {
    const w = wr();
    document.documentElement.lang = zh() ? "zh-Hans" : "en";
    document.title = w.sTitle;
    document.querySelectorAll("[data-t]").forEach(n => {n.textContent = w[n.dataset.t];});
    plain("language",zh() ? "English" : "中文");
    $("language").lang = zh() ? "en" : "zh-Hans";
    for (const [id, key] of [["work","work"],["matrix","grid"],["prev","prev"],["next","next"],["sources","source"]]) {
      $(id).setAttribute("aria-label",w[key]);
    }
    $("sample").replaceChildren(...keys.map(k => option(k,w.scenarios[k])));
    $("sample").value = state.test;
    const names = isFixed() ? w.controls : w.routes;
    const slots = state.test === "long" ? [0,2,3,5] : [0,1,2,3,4,5];
    $("route").replaceChildren(...slots.map((slot,i) => option(i,names[slot])));
    $("route").value = String(state.route);
  }
  function headline({a,b,credits,texts,both}) {
    const same = a.csv === b.csv;
    const score = pct(a.csv);
    const large = element("span","numeral",score);
    const h = $("headline");
    h.replaceChildren();
    if (same) {
      if (zh()) h.append(element("span","prefix","两份"));
      h.append(large);
      if (!zh()) {
        large.append(element("span","comma",","));
        h.append(element("span","prefix","twice."));
      }
    } else {
      h.append(large,element("span","versus",textIf("与","vs")),element("span","numeral",pct(b.csv)));
    }
    h.classList.toggle("paired",!same);
    plain("kicker",isFixed() ? wr().fake : wr().real);
    let title, body;
    const sameSubject = a.declared === a.saved;
    if (!sameSubject) {
      if (same && credits.length && !both.length) {
        title = textIf("同样得了两分，答对的是哪两题？","Two correct each. Which two?");
        body = textIf("换了模型，允许复用时没有发出生成请求。重跑后总分相同，得分的两道题却完全不同。",
                      "After the switch, reuse triggered no generations. A fresh run earned the same score on entirely different questions.");
      } else if (same) {
        title = textIf("都是零分，回答也一样吗？","Two zeros. Identical replies?");
        body = textIf(`换了模型，允许复用时仍读到旧回答。重新评测后，${texts.length} 条文本不同，按全文匹配依然全部未得分。`,
                      `Reuse kept the first model’s answers. A fresh run changed ${texts.length} replies. None earned an exact match.`);
      } else {
        title = isFixed() ? textIf("满分的四道题，谁答的？","Who earned full credit?") :
          textIf("换了模型，报表里是谁的分数？","Whose score made the report?");
        body = textIf(`允许复用时，报表沿用首次的 ${score}，没有发出生成请求。关闭复用，重新评测得 ${pct(b.csv)}。`,
                      `Reuse kept the first score of ${score} with no new generations. Running the target again gave ${pct(b.csv)}.`);
      }
    } else if (reused(a) && isFixed()) {
      title = textIf("名字相同，服务已经改变","Same label, different service");
      body = textIf("服务改成了全部答 0，模型标签没变。旧回答仍然命中，只有再次发出请求才看得到变化。",
                    "The service switched to returning 0 for every input. Its label stayed the same. Only a fresh request exposed the change.");
    } else if (reused(a)) {
      title = textIf("同一模型再次评测","The same model, twice");
      body = textIf("这次命中的是同一模型。关闭复用再跑一遍，每道题的回答与判分都相同。",
                    "Here the reused replies belong to the same model. A fresh run matched every response and credit decision.");
    } else {
      title = textIf("这次没有命中旧回答","This switch forced a fresh run");
      body = textIf(`允许复用也发出了 ${a.calls} 次生成请求。两次都测到了目标模型，回答与判分一致。`,
                    `Even with reuse allowed, the service received ${a.calls} generation requests. The target answered both times, with identical credit and text.`);
    }
    plain("question",title);
    plain("finding",body);
  }
  function scoreNode(row) {
    const credited = row.items.filter(x => x.right).length;
    return [document.createTextNode(credited),element("small","",` / ${count()}`)];
  }
  function paintGrid(v) {
    const {a,b,credits,texts} = v;
    const w = wr();
    for (const [letter,row] of [["A",a],["B",b]]) {
      $("sum"+letter).replaceChildren(...scoreNode(row));
      plain("calls"+letter,row.calls);
    }
    const cells = a.items.map((ans,i) => {
      const btn = element("button", "slot");
      btn.type = "button";
      btn.dataset.i = String(i);
      btn.append(element("span","qnum",pad(i+1)));
      const labels = [textIf(`第 ${i+1} 题`,`Question ${i+1}`)];
      for (const [id,item,title] of [["top",ans,w.reuse],["bottom",b.items[i],w.fresh]]) {
        const mark = element("span",`mark ${id} ${item.right ? "win":"miss"}`, item.right ? "✓":"–");
        mark.setAttribute("aria-hidden","true");
        btn.append(mark);
        labels.push(title+" "+(item.right?w.yes:w.no));
      }
      btn.setAttribute("aria-label",labels.join(zh() ? "，" : ", "));
      return btn;
    });
    $("matrix").replaceChildren(...cells);
    $("matrix").classList.toggle("short",isFixed());
    const summary = textIf(`${texts.length} 条回答不同 · ${credits.length} 道题判分不同`,
      `${texts.length} ${texts.length === 1?"reply":"replies"} changed · ${credits.length} credit ${credits.length === 1?"change":"changes"}`);
    plain("summary",summary);
    $("nextChange").disabled = !texts.length && !credits.length;
    $("nextChange").querySelector("[data-t]").textContent = credits.length ? w.nextGrade : texts.length ? w.nextText : w.same;
  }
  function block(letter,record,q) {
    const w = wr();
    const a = record.items[state.idx], t = record.traces[state.idx];
    const name = modelFor(record.writer);
    plain("author"+letter,name);
    const el = $("text"+letter);
    el.replaceChildren();
    // Highlight only complete matching integers in the measured numeric replies.
    if (!isFixed() && a.right && q.eval_type === "numeric") {
      for (const part of a.answer.split(/(\d+)/)) {
        el.append(part === q.gold ? element("mark","",part) : document.createTextNode(part));
      }
    } else el.textContent = a.answer;
    plain("grade"+letter, a.right ? "✓ "+w.credited : w.rejected);
    $("grade"+letter).classList.toggle("pass",a.right);
    plain("source"+letter, reused(record) ? w.inherited : isFixed() ? w.direct : w.generated);
    plain("tokens"+letter, t ? `${t.tokens.length} ${textIf("词元","tokens")} · ${w[t.finish]}` : w.fixed);
  }
  function explain({first,a,b}) {
    const w = wr();
    let note;
    if (a.saved !== a.declared) {
      note = textIf(`目标是 ${modelFor(a)}。本次的元数据声明 ${a.declared}，结果文件里却仍是首次评测的 ${a.saved}。`,
        `The target is ${modelFor(a)}. Its metadata declares ${a.declared}, but the result still carries ${a.saved} from the first run.`);
    } else if (reused(a)) {
      note = textIf("声明与结果中的模型 ID 一致。这个检查只能核对已记录的身份，无法识别相同标签下换了权重。",
                    "The recorded subject IDs match. A label alone cannot reveal that the weights behind it have changed.");
    } else {
      note = first.alias !== b.alias ?
        textIf("服务公布了不同的完整模型名，第二次运行的设置随之变化。这次没有复用首次评测的回答。",
               "The service advertised different full model names. The run settings changed, so the target answered again.") :
        textIf("两个短名不同，gbench 查找的是不同文件。两次目标评测都请求了新回答。",
               "The short names point to different result files. Both target runs requested fresh replies.");
    }
    $("explain").replaceChildren(element("span","",note),element("span","advice",w.action));
    const cards = [first,a,b].map((row,i) => {
      const li = element("li",i === 1 && row.saved !== row.declared ? "conflict" : "");
      const linked = reused(row);
      const label = element("div","stage");
      label.append(element("span","serial",pad(i+1)),element("strong","",w.stages[i]),element("b","",pct(row.csv)));
      const name = element("code","",modelId(row));
      const caption = textIf(`生成请求 ${row.calls} 次`,`${row.calls} generations`);
      const line = element("span","stepnote",(linked?w.hit:i===1?w.miss:w.off)+" · "+caption);
      const id = element("code","id","ID "+row.saved);
      li.append(label,name,line,id);
      return li;
    });
    $("steps").replaceChildren(...cards);
    const tables = [first,a,b].map((row,i) => {
      const list = element("dl","");
      for (const [name,value] of [[w.stage,w.stages[i]],[w.modelName,modelId(row)],[w.alias,row.alias],[w.subject,row.declared],
                                   [w.stored,row.saved],[w.requests,row.calls],[w.runstate,row.status]]) {
        list.append(element("dt","",name),element("dd",name === w.stored && row.saved !== row.declared?"warn":"",value));
      }
      return list;
    });
    $("runinfo").replaceChildren(...tables);
    const scope = (isFixed()?w.controls:w.routes)[state.test === "long"?[0,2,3,5][state.route]:state.route];
    plain("scope",w.scenarios[state.test]+" · "+scope);
    plain("statusNote",isFixed()?w.fixtureRule:w.warning);
  }
  function selectItem(i,focus,announce=true) {
    const v = current();
    const n = count();
    state.idx = (i+n)%n;
    const q = v.questions[state.idx], w = wr();
    const buttons = Array.from($("matrix").children);
    for (const [j,button] of buttons.entries()) {
      button.setAttribute("aria-pressed",String(j===state.idx));
      button.tabIndex = j===state.idx ? 0 : -1;
    }
    if (focus) buttons[state.idx].focus({preventScroll:true});
    plain("counter",pad(state.idx+1)+" / "+pad(n));
    const prompt = isFixed()?q.prompt:q.messages[q.messages.length-1].content;
    const expr = isFixed()?w.inputLabel+" "+q.prompt:prompt.replace(/^What is /,"").replace(/\?$/,"").replace("*","×");
    plain("problem",expr);
    plain("gold",w.gold+"  "+q.gold);
    plain("kind",isFixed()?w.fixedOp:w[q.eval_type]);
    block("A",v.a,q);
    block("B",v.b,q);
    plain("rubric",isFixed()?w.fixtureRule:q.eval_type==="exact"?w.exactRule:w.numericRule);
    plain("messages",isFixed()?prompt:q.messages.map(r => r.role+"\n"+r.content).join("\n\n"));
    $("tokenbox").hidden = isFixed();
    plain("rawTokens",isFixed()?"":[v.a,v.b].map((r,k) => (k===0?w.reuse:w.fresh)+"\n"+r.traces[state.idx].tokens.join(" ")).join("\n\n"));
    if (announce) plain("announce",buttons[state.idx].getAttribute("aria-label")+" · "+expr+" · "+$("gold").textContent);
    updateUrl();
  }
  function show(announce=true) {
    const view = current();
    localize();
    headline(view);
    paintGrid(view);
    explain(view);
    selectItem(state.idx,false,announce);
  }
  function save(name, content, mime) {
    const url = URL.createObjectURL(new Blob([content],{type:mime}));
    const link = element("a","");
    link.href = url;
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function csvText() {
    const view = current();
    const fields = ["setting","switch_index","stage","question","input","reference","model","served_id","declared_id","stored_id",
                    "reuse_enabled","reused","run_generations","csv_percent","run_status","answer_source","credited","finish","tokens","answer"];
    const rows = [fields];
    [view.first,view.a,view.b].forEach((r,s) => r.items.forEach((item,i) => {
      const q = view.questions[i];
      const t = r.traces[i];
      rows.push([state.test,state.route,programs[s],i+1,isFixed()?q.prompt:q.messages[q.messages.length-1].content,q.gold,
                 modelId(r),r.alias,r.declared,r.saved,r.skip,reused(r),r.calls,r.csv,r.status,modelId(r.writer),item.right,
                 t?t.finish:"fixed",t?t.tokens.length:"",item.answer]);
    }));
    const escape = value => {
      const cell = String(value);
      const prefix = /^[\s]*[=+@-]/.test(cell)?"'":"";
      return '"' + prefix + cell.replace(/"/g,'""') + '"';
    };
    return "\ufeff"+rows.map(r => r.map(escape).join(",")).join("\r\n")+"\r\n";
  }
  $("json").addEventListener("click",() => save("observations.json",$("observations").textContent+"\n","application/json"));
  $("csv").addEventListener("click",() => save(`gbench-${state.test}-${state.route}.csv`,csvText(),"text/csv;charset=utf-8"));
  $("language").addEventListener("click",() => {state.locale=zh()?"en":"zh"; show();});
  $("sample").addEventListener("change",e => {
    state.test=e.target.value;
    state.route=0;
    state.idx=defaultItem();
    show();
  });
  $("route").addEventListener("change",e => {state.route=Number(e.target.value);show();});
  $("reset").addEventListener("click",() => {
    Object.assign(state,{test:"numeric",route:0,idx:7});
    show();
  });
  $("matrix").addEventListener("click",e => {
    const button = e.target.closest("button[data-i]");
    if (button) selectItem(Number(button.dataset.i),true);
  });
  $("matrix").addEventListener("keydown",e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const i = state.idx;
    const columns = getComputedStyle($("matrix")).gridTemplateColumns.split(" ").length;
    const step = columns === count()?1:columns;
    const keys = {ArrowLeft:i-1, ArrowRight:i+1, ArrowUp:i-step, ArrowDown:i+step, Home:0, End:count()-1};
    if (Object.prototype.hasOwnProperty.call(keys,e.key)) {
      e.preventDefault(); selectItem(keys[e.key],true);
    }
  });
  $("next").addEventListener("click",() => selectItem(state.idx+1,false));
  $("prev").addEventListener("click",() => selectItem(state.idx-1,false));
  $("nextChange").addEventListener("click",() => {
    const v=current(), which=v.credits.length?v.credits:v.texts;
    if (!which.length) return;
    selectItem(which.find(i=>i>state.idx)??which[0],false);
  });
  state.route=goodInt(state.route,allGroups().length,0);
  state.idx=/^\d{1,2}$/.test(state.idx)?goodInt(Number(state.idx)-1,count(),defaultItem()):defaultItem();
  show(false);
})();
