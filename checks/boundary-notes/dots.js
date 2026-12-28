const pointList=cell=>Array.from({length:8},(_,i)=>i+1).filter(n=>(cell.codePointAt(0)-0x2800)&(1<<(n-1)));
const speakDots=cells=>Array.from(cells,c=>pointList(c).join(t('、',', '))||'0').join(t('。下一方 ',' / next cell '));
const dotsText=cells=>Array.from(cells,c=>pointList(c).join('')||'0').join(' · ');
function dots(cells,focus=false){
 return `<span class="dot-strip" style="--cells:${cells.length}">${Array.from(cells,(c,j)=>{
  const dots=pointList(c);
  return `<svg class="tile ${focus&&c==='⠐'?'indicator':''}" viewBox="0 0 46 68" role="presentation"><rect x="0.5" y="0.5" width="45" height="67" rx="6" stroke="currentColor" fill="currentColor" fill-opacity=".06" stroke-opacity=".3"/>${[1,2,3,4,5,6].map(n=>`<circle cx="${n>3?32:14}" cy="${16+18*((n-1)%3)}" r="${dots.includes(n)?5.5:2.8}" fill="currentColor" fill-opacity="${dots.includes(n)?1:.19}"/>`).join('')}</svg>`;
 }).join('')}</span>`;
}
function cellsLine(name,cells,back,tone,highlight=false){
 return `<div class="cells-row ${tone}"><span class="cells-label">${name}</span><div class="tactile">${dots(cells,highlight)}<div class="dot-index">${dotsText(cells)}</div></div><span class="cells-answer">${back}</span></div>`;
}
function louis(){
 const {g1,g2,version}=D.louis;
 const prefixes=Array.from('αβγδεζηθικλμνξοπρστυφχψω');
 const r=s.greek*5+s.ending,rows=s.grade===2?g2:g1;
 const [a,b,ca,da,cb,db]=rows[r];
 const same=ca===cb,mu=s.greek===11;
 const alt=t(`${a} 编为点位 ${speakDots(ca)}，回译 ${da}。${b} 编为点位 ${speakDots(cb)}，回译 ${db}。`,
 `${a}, dots ${speakDots(ca)}, back to ${da}. ${b}, dots ${speakDots(cb)}, back to ${db}.`);
 const view=header('LIBLOUIS　/　'+version,'UEB · GRADE '+s.grade)+artwork(`<div class="emboss">
 <div class="cells-row heading"><span>${t('输入','Input')}</span><span>${t('盲文与点位','Cells and dot numbers')}</span><span>${t('回译','Decoded')}</span></div>
 ${cellsLine(a,ca,da,'mint') }${cellsLine(b,cb,db,'hot')}</div>`,alt)+info(`<b>${same?t('两种写法，点位完全一样。','Two inputs share the very same cells.'):t('两种写法，点位可以区分。','The cell sequences are distinguishable.')}</b> ${mu?t('回译首字符 µ 是微符号 U+00B5，输入 μ 是 U+03BC。','Decoded µ is the micro sign U+00B5. Input μ is Greek U+03BC.'):t('每个小框是一方盲文，框下列出凸点编号。','One box per cell. The numbers list its raised dots.')}`);
 const ui=`<h2>${t('对照两种写法','Compare two spellings')}</h2>`+
 `<div class="pair">${select('greek',t('希腊首字母','First letter'),prefixes.map(p=>p+'  ·  U+'+p.charCodeAt(0).toString(16).toUpperCase().padStart(4,'0')))}${select('ending',t('结尾组合','Endings'),['ε / ance','ν / sion','σ / less','τ / ount','δ / ound'])}</div>`+
 toggle('grade',t('英语盲文表','English braille table'),[[1,t('一级 · 非缩写','Grade 1')],[2,t('二级 · 缩写','Grade 2')]])+
 unit(t(same?'120 对共享点位':'0 对共享点位',same?'120 pairs share cells':'No pairs share cells'),same?
 t('115 对回译成希腊字母与拉丁字母的组合。另外 5 对以 μ 开头，结果是微符号加希腊字母。','115 pairs decoded as mixed Greek and Latin. All five starting with μ returned the micro sign and a Greek letter.'):
 t('一级表能区分这 120 对，但 μ 仍可能回译为 µ。点位不同不保证逐字符往返。','Grade 1 separates all 120 pairs. Greek μ can still become µ, so a distinct encoding alone does not ensure a lossless round trip.'));
 return {story:summary(same?t('两种写法，共用一串点','Two spellings, one line of dots'):t('两种写法，两串点','Two distinct cell sequences'),
 t('先把希腊字母和混合拼写转换为英语盲文，再译回文本。切换盲文表，看看哪一步丢失了区别。','Encode Greek and mixed-script strings as English braille, then decode them. Switch tables to see when a distinction disappears.'),
 same?'120<small>/ 120</small>':'0<small>/ 120</small>',t('当前表中点位相同的输入对','pairs sharing cells in this table'),'LIBLOUIS #2279',t('已反馈','Reported')),
 picture:view,controls:ui,alt,
 notes:[t('24 个希腊小写首字母搭配五组结尾，不含词尾变体 ς。两种拼写的点位在二级表中完全重合。','Twenty-four lowercase Greek initials, excluding final sigma ς, were paired with five endings. All pairs collided in Grade 2.'),
 t('Windows 与 Linux 上，命令行工具和 C 接口逐条一致。在单词中间也能出现展开，例如 αεα 回译为 αanceα。','Command-line and C interface results agreed on Windows and Linux. Expansion occurred inside a string too. For instance, αεα decoded as αanceα.'),
 t('这是合成文本的可逆性测试。共享点位只说明无法从点位唯一恢复拼写，不能据此规定读法。','These are synthetic round trips. Shared cells do not identify a unique source spelling and do not settle how a reader should interpret it.')],
 method:t('依据 BhavJain07 的示例扩展。分别使用 unicode-without-blank.dis 与 en-ueb-g1.ctb 或 en-ueb-g2.ctb。表内每组数字是一方凸点编号，左列从上到下为 1、2、3，右列为 4、5、6。表中展示所选首字母在两张表下的全部结尾。','Extended from examples by BhavJain07. Each run used unicode-without-blank.dis and either en-ueb-g1.ctb or en-ueb-g2.ctb. Dots 1–3 run down the left column, 4–6 down the right. The table shows both grades for the selected initial.'),
 table:sheet([t('级别','Grade'),t('输入 A','Input A'),t('A 点位','A dots'),t('回译 A','Decoded A'),t('输入 B','Input B'),t('B 点位','B dots'),t('回译 B','Decoded B')],[g1,g2].flatMap((g,h)=>g.slice(s.greek*5,s.greek*5+5).map(x=>[h+1,x[0],dotsText(x[2]),x[3],x[1],dotsText(x[4]),x[5]])),(s.grade-1)*5+s.ending),
 source:'liblouis/liblouis #2279 · Liblouis '+version+' · UEB'};
}
function nemeth(){
 const data=D.nemeth,[m,a,b]=data.examples[s.math];
 const n=b.length-a.length;
 const alt=t(`公式 ${m}。原版点位 ${speakDots(a)}。候选点位 ${speakDots(b)}。增加 ${n} 方。`,
 `Expression ${m}. Original dots ${speakDots(a)}. Candidate dots ${speakDots(b)}. ${n} cells added.`);
 const row=(name,seq,mark)=>`<div class="math-row"><span>${name}</span>${dots(seq,mark)}<span class="micro">${two(seq.length)}</span></div>`;
 const view=header('NEMETH　/　24.1(i)',t('第 5 点','DOT 5'))+artwork(`<div class="equation">${m}</div><div class="math-lines">${row(t('原版','Base'),a,false)}${row(t('候选','Patch'),b,n>0)}</div>`,alt)+info(n?t('橙色框中只有第 5 点凸起。它把前一组的结束符和下一组的开始符隔开。','Only dot 5 is raised in the orange cell. It separates the closing bar from the next opening bar.'):
 t('这组对照的两行相同。单个范数内部、显式运算符和已隔开的竖线都保留原样。','Both rows match. The single norm, explicit operations and interrupted boundaries stay unchanged.'));
 const controls=`<h2>${t('找出竖线的边界','Locate the boundary')}</h2>`+
 select('math',t('公式或对照','Expression or control'),data.examples.map(e=>e[0]),'wide')+
 `<div><div class="part"><span class="cap">${t('候选点位','Candidate dot numbers')}</span><div class="code little-dots">${dotsText(b)}</div></div></div>`+
 unit(t(`新增 ${n} 方分隔符`,`${n} indicator cell${n===1?'':'s'} added`),n?
 t('在隐式乘法中，若相接的两条竖线分别是闭合符和开启符，就插入一方多用途指示符。','For implicit products, one multipurpose indicator separates an adjacent closing and opening vertical bar.'):
 t('分隔符只加在相邻的闭合与开启竖线之间。表达式里原有的第 5 点也可能表示回到基线。','Only adjacent closing and opening bars trigger an insertion. An existing dot 5 can also signal a return to the baseline.'));
 return {story:summary(t('一方盲文，分开两道竖线','One cell between two bars'),
 t('两个绝对值或范数连写时，连续的竖线容易混在一起。比较原版和候选补丁在同一公式上的输出。','Adjacent absolute values and norms can produce a run of indistinguishable bars. Compare the same expression before and after the candidate patch.'),
 '5<small>/ 7</small>',t('新增用例中由失败转为通过','new cases that changed from fail to pass'),'SPEECH RULE ENGINE #932',t('本地补丁','Local patch')),
 picture:view,controls,alt,notes:[
 t('报告中的三种连写都补上了分隔符。右侧因子带上标或下标时，仍需检查前面的竖线。','The three reported products gained separators. A superscript or subscript on the right factor still leaves the leading bar exposed.'),
 t('新增 7 项全过，含两个原本就通过的对照。默认动作与单元测试共 323,391 项通过。另启用默认排除的 Nemeth 动作测试，失败从 666 项减到 664 项。','All seven new cases passed, including two existing-behavior controls. Default action and unit tests passed 323,391 cases. In the separately enabled Nemeth action suite, failures decreased from 666 to 664.'),
 t('改动同步更新了一条旧预期。没有测试实体点显器，也不涵盖竖线长短和粗细的所有排版差异。','One prior expected value was updated. No physical braille display was tested. The patch does not cover every difference in bar thickness or height.')],
 method:t('报告人 rbeezer。依据 BANA《Nemeth Code 2022》第 24.1(i) 节示例 24-19 和 24-20。通过项目的 TeX 转 MathML 工具，再调用真实的 toSpeech。主测为 Linux、Node 22.14.0。下表中的数字按盲文点位排列。','Reported by rbeezer. Based on BANA Nemeth Code 2022 §24.1(i), Examples 24-19 and 24-20. The project’s TeX-to-MathML converter fed the real toSpeech API on Linux with Node 22.14.0. The groups below list dot positions.'),
 table:sheet([t('公式','Expression'),t('原版点位','Original dots'),t('候选点位','Candidate dots'),t('新增方数','Added')],data.examples.map(r=>[r[0],dotsText(r[1]),dotsText(r[2]),r[2].length-r[1].length]),s.math),
 source:'Speech-Rule-Engine/speech-rule-engine #932 · '+data.version+' · '+data.base.slice(0,12)};
}