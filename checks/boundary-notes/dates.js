function calendar(ymd,tag,kind){
 const [y,m,d]=ymd.slice(0,10).split('-').map(Number);
 const off=(new Date(Date.UTC(y,m-1,1)).getUTCDay()+6)%7;
 const n=new Date(Date.UTC(y,m,0)).getUTCDate();
 const labels=en?['M','T','W','T','F','S','S']:Array.from('一二三四五六日');
 const size=off+n<=35?35:42;
 return `<div class="cal ${kind}"><div class="cal-name">${tag}</div><div class="dateiso">${ymd.slice(0,10)}</div>
 <div class="week">${labels.map(v=>'<span>'+v+'</span>').join('')}</div>
 <div class="cal-days">${Array.from({length:size},(_,i)=>{
 const a=i-off+1;return `<i class="${a===d?'selected':''}">${a<1||a>n?'':a}</i>`;}).join('')}</div></div>`;
}
function dates(){
 const data=D.dates;
 const groups=data.examples.filter(x=>x[0]===s.langId);
 const used=groups.filter(x=>x[1]===s.style);
 const [lang,style,iso,text,old]=used[s.day-1];
 const picked=data.counts[lang];
 const names={th:t('泰语','Thai'),mr:t('马拉地语','Marathi'),gu:t('古吉拉特语','Gujarati'),my:t('缅甸语','Burmese'),pa:t('旁遮普语','Punjabi'),'pa-Guru':t('旁遮普语 · 果鲁穆奇文','Punjabi · Gurmukhi'),si:t('僧伽罗语','Sinhala'),dyo:t('Jola-Fonyi','Jola-Fonyi')};
 const forms={medium:t('中等','Medium'),long:t('长','Long'),full:t('完整','Full')};
 const alt=t(`${names[lang]}输入 ${text}。原版解析到 ${old.slice(0,10)}，补丁恢复到 ${iso}。`,`${names[lang]} input ${text}. Original date ${old.slice(0,10)}. Patched date ${iso}.`);
 const draw=`<div class="date-string" lang="${lang}">${esc(text)}</div><div class="cal-pair">${calendar(old,t('原版','Original'),'hot')}<div class="connector">→</div>${calendar(iso,t('补丁','Patch'),'mint')}</div>`;
 const view=header('BABEL 2.17.0　/　2024',lang+' · '+style)+artwork(draw,alt)+info(`<b>${t('原始日期','Reference')}　${iso}</b>　${t('日历显示日期部分，原版完整时间见数据表。','Calendars show dates only. Full original timestamps are in the table.')}`);
 const modes=Array.from(new Set(groups.map(v=>v[1]))).map(k=>[k,forms[k]]);
 const controls=`<h2>${t('换一种月份写法','Change the spelling')}</h2>`+
 select('langId',t('出现修正的语言标识','Language ID with fixes'),Object.keys(data.counts).map(k=>[k,names[k]+' · '+k]),'wide')+
 (modes.length>1?toggle('style',t('格式','Format'),modes,'wide'):`<div class="part"><span class="cap">${t('有变化的格式','Changed format')}</span><span>${forms.medium}</span></div>`)+
 slider('day',t('当月日期','Day of month'),used.length,alt)+
 unit(t(`这个语言标识下修正了 ${picked.gain} 条`,`${picked.gain} corrected cases for this ID`),t(`全部 1,098 条里，正确数从 ${fmt(picked.old)} 变成 ${fmt(picked.new)}。`,`Correct results went from ${fmt(picked.old)} to ${fmt(picked.new)} across 1,098 cases.`));
 return {story:summary(lang==='th'?t('三月，怎么读成了一月？','Why did March become January?'):t('月份藏在哪个符号里？','Which marks distinguish the month?'),
 t('去掉附加符号后，两个不同的月份可能变成同一个词。保留原始写法，再用全年日期检验。','Removing marks can make two month names indistinguishable. Preserve the spelling that separates them and check a full year of dates.'),
 '485',t('合成日期中由错转对的结果','generated results corrected'),'DATEPARSER #1708',t('已提 PR','PR submitted')),
 picture:view,controls,alt,notes:[t('用 205 个语言标识、366 天和三种格式生成 225,090 条。原版正确 200,012 条，补丁正确 200,497 条。','205 language IDs, 366 days and three formats produced 225,090 cases. Correct results rose from 200,012 to 200,497.'),
 t('485 条变化都恢复了预期日期，按语言标识与文本去重后为 333 对。页面只显示发生变化的组合。','All 485 changes restored the expected date, covering 333 distinct language-ID and text pairs. The controls show changed cases only.'),
 t('已指定语言，结果不代表自动识别能力。仍有 24,502 条未解析和 91 条其他不匹配，部分输入的解析时间增加。','The language was specified. Automatic detection is outside this test. There were 24,502 unparsed cases and 91 other mismatches. Some inputs took longer.')],
 method:t('依据 pyrelontech 报告的 #1706 和 codemaster844 对 #1675 的分析。用 Babel 2.17.0 生成文本，DateDataParser 以 2026-06-15 12:00 为固定相对时间基准。与 2024 年的原始日期零点逐条比较。整年语料在 Linux 运行，另在 Windows 和 Linux 运行了 27 项回归测试。','Based on #1706 by pyrelontech and the collision analysis by codemaster844 in #1675. Babel 2.17.0 generated text. DateDataParser used 2026-06-15 12:00 as its relative base. Each result was compared to the original 2024 date at midnight. The yearly corpus ran on Linux. A separate 27-test regression suite ran on Windows and Linux.'),
 table:sheet([t('语言','ID'),t('格式','Format'),t('输入','Input'),t('原版时间','Original timestamp'),t('补丁时间','Patched timestamp')],used.map(x=>[x[0],x[1],x[3],x[4],x[2]+'T00:00:00']),s.day-1),
 source:'scrapinghub/dateparser #1708 · '+data.base.slice(0,12)+' → '+data.candidate.slice(0,12)};
}
nav();
render();
})();