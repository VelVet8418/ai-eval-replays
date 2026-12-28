'use strict';
(() => {
const id=x=>document.getElementById(x);
const D=JSON.parse(id('observations').textContent);
let en=new URLSearchParams(location.search).get('lang')==='en';
const t=(cn,us)=>en?us:cn;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>Number(n).toLocaleString('en-US');
const two=n=>String(n).padStart(2,'0');
const val=(v,precision=1)=>v===null?t('缺失','missing'):(v/10000).toFixed(precision);
const keys=['coast','louis','solar','arrow','dates','nemeth'];
const names=()=>[t('浮标时刻','Buoys'),t('盲文回译','Braille'),t('光伏温度','Solar'),t('数据回读','Parquet'),t('月份识别','Dates'),t('数学盲文','Math')];
const locale=()=>t('zh-Hans','en');
const station=(date,space=' ' )=>date.slice(0,10)+space+date.slice(11,16);
const hash=()=>keys.indexOf(location.hash.slice(1));
let scene=Math.max(0,hash());
let panel,notesOpen=false;
const s={station:0,side:1,greek:0,ending:0,grade:2,site:0,solarMode:1,hour:25,track:0,version:0,rows:10000,platform:0,chunk:0,rg:64,langId:'th',style:'medium',day:14,math:0};
const pager=()=>`<div class="pager"><button type="button" data-go="${(scene+5)%6}"><i aria-hidden="true">←</i>${names()[(scene+5)%6]}</button><span class="micro low">${two(scene+1)} &nbsp;/&nbsp; 06</span><button type="button" data-go="${(scene+1)%6}">${names()[(scene+1)%6]}<i aria-hidden="true">→</i></button></div>`;
function select(k,label,items,extra=''){
 return `<label class="part ${extra}" for="i-${k}"><span class="cap">${label}</span><select data-k="${k}" id="i-${k}">${items.map((o,i)=>{let [key,txt]=Array.isArray(o)?o:[i,o];return `<option value="${esc(key)}"${String(s[k])===String(key)?' selected':''}>${esc(txt)}</option>`;}).join('')}</select></label>`;
}
function toggle(k,label,items,extra=''){
 return `<fieldset class="part ${extra}"><legend>${label}</legend><div class="chips">${items.map((o,i)=>{let [key,txt]=Array.isArray(o)?o:[i,o];return `<button type="button" data-k="${k}" data-v="${esc(key)}" id="i-${k}-${esc(key)}" aria-pressed="${String(s[k])===String(key)}">${esc(txt)}</button>`;}).join('')}</div></fieldset>`;
}
function slider(k,label,end,description){
 return `<label class="part wide" for="i-${k}"><span class="ruler-head"><span>${label}</span><output id="amount" for="i-${k}">${s[k]} / ${end}</output></span><input type="range" data-k="${k}" id="i-${k}" min="1" max="${end}" value="${s[k]}" aria-valuetext="${esc(description)}"><span class="ruler-foot"><span>01</span><span>${two(end)}</span></span></label>`;
}
const unit=(title,msg)=>`<div class="unit" id="unit"><strong>${title}</strong><p>${msg}</p></div>`;
const header=(label,txt)=>`<div class="stage-head"><b>${label}</b><span>${txt}</span></div>`;
const artwork=(drawing,alt)=>`<div class="art" role="img" aria-label="${esc(alt)}"><div class="art-col" aria-hidden="true">${drawing}</div></div>`;
const info=x=>`<div class="chart-note">${x}</div>`;
const summary=(main,lead,count,sub,project,state)=>`<div class="headline"><div class="topic-line"><span>${String(scene+1).padStart(2,'0')} / ${project}</span><i></i><span class="tag">${state}</span></div><h1>${main}</h1><p>${lead}</p></div><div class="stat"><b>${count}</b>${sub}</div>`;
const sheet=(titles,rows,ix=-1)=>`<div tabindex="0" role="region" aria-label="${t('实测数据表，可滚动','Measurements, scrollable')}" class="table-box"><table><thead><tr>${titles.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')}</tr></thead><tbody>${rows.map((row,i)=>`<tr${i===ix?' class="mark"':''}>${row.map(z=>'<td>'+esc(z)+'</td>').join('')}</tr>`).join('')}</tbody></table></div>`;
const extras=(o)=>`<div class="observations">${o.notes.map((p,i)=>`<section class="note"><h2>${[t('观察','Observation'),t('对照','Control'),t('边界','Limits')][i]}</h2><p>${p}</p></section>`).join('')}</div>
<details class="memo" id="record" ${notesOpen?'open':''}><summary>${t('实验方法、数据与来源','Experiment, measurements & sources')}</summary><div class="appendix"><p>${o.method}</p>${o.table}<div class="sources"><code>${o.source}</code><button class="download" type="button" id="export">${t('导出本组实测 JSON','Export case data as JSON')} ↓</button></div></div></details>`;
function showGuide(){
 id('close').setAttribute('aria-label',t('关闭说明','Close guide'));
 id('how').innerHTML=`<h2 id="guideTitle">${t('这本实验笔记','About these notes')}</h2>
 <p>${t('六组软件实测，记录看似微小的边界条件怎样改变一个结果。所有图形和数据随文件保存，不需要联网。','Six experiments on small changes with measurable consequences. All charts and data are embedded and work offline.')}</p>
 <h3>${t('如何操作','How to explore')}</h3>
 <p>${t('在章节栏用左右方向键切换，Home 与 End 跳到两端。用 Tab 移动到选择框、按钮或滑杆。每页底部可展开原始数值和方法，导出本章数据。按 Esc 关闭本页。','Use arrow keys, Home or End on the chapter bar. Tab through choices and sliders. Expand the experiment below each chart for a table and a JSON download. Press Escape to close.')}</p>
 <h3>${t('数据从哪里来','Where the data comes from')}</h3>
 <p>${t('这些数值来自固定版本的真实软件运行。浮标页包含公开观测，其余选用合成或受控输入。页面在本地回放记录，不会实时运行这些库。项目名称与编号供查阅，截至 2026 年 12 月 29 日凌晨（北京时间），标为本地补丁的两项尚未提交。','These are outputs captured from pinned software. The buoy case includes public observations. Other cases use synthetic or controlled inputs. The page replays recorded data locally. Project names and numbers are references. The two local patches were unsubmitted as of early 29 December 2026 (UTC+8).')}</p>
 <h3>${t('制作说明','Credits')}</h3>
 <p>${t('VelVet8418 的开源复验记录。OpenAI Codex 协助实验、代码与呈现，智谱 GLM 提供部分测试设想。原报告人的贡献在各章方法里列出。','Open-source testing by VelVet8418 with assistance from OpenAI Codex for experiments, code and presentation, and Zhipu GLM for some test ideas. Original reports are credited in each chapter.')}</p>
 <p class="checksum">DATA · SHA-256<br>DATA_DIGEST</p>`;
}
function nav(){
 document.documentElement.lang=locale();
 id('skip').textContent=t('跳至实验','Skip to experiment');
 id('edition').textContent=t('离线版　/　2026.12','OFFLINE  /  2026.12');
 id('lang').textContent=t('English','中文');
 id('lang').lang=t('en','zh-Hans');
 id('lang').setAttribute('aria-label',t('Switch to English','切换到中文'));
 id('infoText').textContent=t('阅读指南','Guide');
 id('info').setAttribute('aria-label',t('阅读指南','Guide'));
 id('tabs').setAttribute('aria-label',t('选择实验','Choose an experiment'));
 id('chapters').setAttribute('aria-label',t('六组实验','Six experiments'));
 id('tabs').innerHTML=names().map((name,i)=>`<button role="tab" type="button" id="chapter${i}" aria-controls="experiment" aria-selected="${scene===i}" tabindex="${scene===i?0:-1}" data-go="${i}"><small>${two(i+1)}</small>${name}</button>`).join('');
 id('experiment').setAttribute('aria-labelledby','chapter'+scene);
 id('picture').setAttribute('aria-label',t('可视化结果','Visual results'));
 id('controls').setAttribute('aria-label',t('选择对照条件','Choose controls'));
 id('turn').innerHTML=pager();
 id('credit').textContent='VelVet8418  /  Boundary Notes';
 id('footertext').textContent=t('本地回放 · 各章附方法与数据','Offline replay · Methods in each chapter');
 document.title=names()[scene]+t(' · 交界处',' · Boundary Notes');
 showGuide();
}
function render(target='',slide=false){
 const lastTop=window.scrollY;
 const current=id('record');if(current)notesOpen=current.open;
 panel=[coast,louis,solar,arrow,dates,nemeth][scene]();
 id('story').innerHTML=panel.story;
 id('picture').innerHTML=panel.picture;
 if(slide){
  const tmp=document.createElement('div');
  tmp.innerHTML=panel.controls;
  id('unit').innerHTML=tmp.querySelector('#unit').innerHTML;
  id('amount').textContent=tmp.querySelector('#amount').textContent;
  id(target).setAttribute('aria-valuetext',tmp.querySelector('[type=range]').getAttribute('aria-valuetext'));
 }else id('controls').innerHTML=panel.controls;
 const existing=id('below').querySelector('.table-box');
 const st=existing?[existing.scrollLeft,existing.scrollTop]:[0,0];
 id('below').innerHTML=extras(panel);
 id('record').addEventListener('toggle',ev=>{if(ev.target.isConnected)notesOpen=ev.target.open});
 const box=id('below').querySelector('.table-box');
 if(box){box.scrollLeft=st[0];box.scrollTop=st[1]}
 if(target){
  const ctrl=id(target);
  if(ctrl&&!slide)ctrl.focus({preventScroll:true});
  if(window.scrollY!==lastTop)window.scrollTo({top:lastTop,behavior:'instant'});
  if(!slide)id('update').textContent=panel.alt;
 }
}
function go(idx,focus=true){
 if(idx<0||idx>=keys.length)return;
 scene=idx;
 notesOpen=false;
 id('below').replaceChildren();
 try{history.replaceState(null,'','#'+keys[scene])}catch{}
 nav();render();
 if(focus){id('chapter'+scene).focus({preventScroll:true});window.scrollTo({top:0,behavior:'instant'});id('update').textContent=document.querySelector('h1').textContent}
}
function apply(el){
 const k=el.dataset.k;
 if(!Object.prototype.hasOwnProperty.call(s,k))return;
 const v=el.dataset.v??el.value;
 s[k]=typeof s[k]==='number'?Number(v):v;
 if(k==='langId'||k==='style'){
  const group=D.dates.examples.filter(x=>x[0]===s.langId);
  if(!group.some(x=>x[1]===s.style))s.style='medium';
  s.day=Math.min(s.day,group.filter(x=>x[1]===s.style).length);
 }
 if(k==='platform'||k==='track')s.version=0;
 render(el.id,el.type==='range');
}
function save(){
 const doc={collection:'Boundary Notes',case:keys[scene],software:panel.source,experiment:panel.method,scope:panel.notes,measurements:D[keys[scene]]};
 const blob=new Blob([JSON.stringify(doc,null,2)+'\n'],{type:'application/json;charset=utf-8'});
 const link=document.createElement('a');
 link.href=URL.createObjectURL(blob);
 link.download='boundary-notes-'+keys[scene]+'.json';
 document.body.appendChild(link);
 link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(link.href),4000);
}
document.addEventListener('click',e=>{
 const button=e.target.closest('button');
 if(!button)return;
 if(button.dataset.go!==undefined){go(Number(button.dataset.go));return}
 if(button.dataset.k){apply(button);return}
 switch(button.id){
 case 'lang':en=!en;nav();render('lang');break;
 case 'info':id('guide').showModal();break;
 case 'close':id('guide').close();break;
 case 'export':save();break;
 }
});
id('brand').addEventListener('click',e=>{e.preventDefault();go(0)});
id('tabs').addEventListener('keydown',e=>{
 const idx={ArrowLeft:(scene+5)%6,ArrowRight:(scene+1)%6,Home:0,End:5}[e.key];
 if(idx!==undefined){e.preventDefault();go(idx)}
});
id('controls').addEventListener('change',e=>{if(e.target.tagName==='SELECT')apply(e.target)});
id('controls').addEventListener('input',e=>{if(e.target.type==='range')apply(e.target)});
id('skip').addEventListener('click',e=>{e.preventDefault();id('experiment').focus({preventScroll:true});id('experiment').scrollIntoView({block:'start'})});
window.addEventListener('hashchange',()=>{if(hash()>=0)go(hash(),false)});
