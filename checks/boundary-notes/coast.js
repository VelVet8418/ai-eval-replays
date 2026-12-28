function lighthouse(lag,good,report,instant){
 const ticks=Array.from({length:60},(_,i)=>{
  const a=i*Math.PI/30;
  const r=i%5===0?111:117;
  return `<line x1="${(144+Math.sin(a)*r).toFixed(2)}" x2="${(144+Math.sin(a)*121).toFixed(2)}" y1="${(142-Math.cos(a)*r).toFixed(2)}" y2="${(142-Math.cos(a)*121).toFixed(2)}" stroke="${i%5===0?'#a9d7c9':'#699093'}" stroke-width="${i%5===0?1.7:1}"/>`;
 }).join('');
 const angle=-lag*Math.PI/30;
 const x=144+Math.sin(angle)*126,y=142-Math.cos(angle)*126;
 const hue=good?'#8ce4d1':'#ffb36c';
 const label=good?'−'+lag+' min':'+'+(1440-lag)+' min';
 const waves=Array.from({length:13},(_,i)=>{
  const dx=-22+i*3.25;
  let path='M-80 '+(188+i*10);
  for(let j=-80;j<=840;j+=9){
   const q=186+10*i+6*Math.sin((j+dx)*.047+i*.13)+4*Math.sin(j*.083+1.2)+5*Math.cos(j*.019+i*.18);
   path+=' L'+j+' '+q.toFixed(2);
  }
  return `<path d="${path}" fill="none" stroke="${i%3?'#66c4b1':'#9fe0c7'}" opacity="${(.5-i*.027).toFixed(2)}" stroke-width="1.3"/>`;
 }).join('');
 const ring=`<svg viewBox="0 0 288 286" class="clock-dial" focusable="false">
 <circle cx="144" cy="142" r="126" stroke="#6a9693" fill="#0a3039"/>
 <circle cx="144" cy="142" r="103" stroke="#3a6568" fill="none" stroke-dasharray="2 4"/>
 ${ticks}
 <path d="M${x.toFixed(3)} ${y.toFixed(3)} A126 126 0 ${lag>30?1:0} 1 144 16" fill="none" stroke="${hue}" stroke-width="5" stroke-linecap="round"/>
 <path d="M144 4L137 14H151Z" fill="#f8f6ee"/>
 <circle r="7" cx="${x}" cy="${y}" fill="${hue}" stroke="#092b35" stroke-width="2.5"/>
 <g fill="#b1cec9" font-size="11" text-anchor="middle"><text x="144" y="52">0</text><text x="144" y="242">−30</text><text x="51" y="146">−15</text><text x="237" y="146">−45</text></g>
 <text x="144" y="106" font-size="13" fill="${hue}" text-anchor="middle" letter-spacing="1.2">${instant.slice(0,10)}</text>
 <text x="144" y="157" font-size="47" font-weight="500" letter-spacing="-2" fill="#fffdf4" text-anchor="middle">${instant.slice(11)}</text>
 <text x="144" y="188" font-size="16" fill="${hue}" text-anchor="middle">${label}</text>
 <text x="144" y="214" font-size="11.5" letter-spacing="2.8" fill="#a7cdca" text-anchor="middle">UTC</text></svg>`;
 const buoy=`<svg class="buoy-art" viewBox="0 0 360 205" focusable="false"><defs><clipPath id="water"><rect width="360" height="205"/></clipPath></defs><g clip-path="url(#water)">
 <circle cx="236" cy="84" r="69" fill="#ffd08a" opacity=".07"/>
 <circle cx="236" cy="84" r="54" fill="#ffb86e"/>
 <path d="M0 132H360" stroke="#9bd2cd" stroke-opacity=".6" stroke-dasharray="3 5"/>
 <path d="M0 126Q40 119 68 126T139 128T222 126T300 131T360 123V196H0Z" fill="#0c343e"/>
 <g transform="translate(0 -60)">${waves}</g>
 <g transform="translate(122 35)" stroke-linejoin="round">
 <path d="M-7 88L-2 17H4L12 88M-1 30H6L-4 45H8L-5 61H9L-6 77H11" stroke="#ecebd6" fill="none" stroke-width="2"/>
 <path d="M0 15V-9M-10 6H8M-8 23H8M0 3L-7 -3" stroke="#e6eddf" stroke-width="1.8" fill="none"/>
 <circle cx="0" cy="-9" r="3" fill="#ffb267"/>
 <rect x="-10" y="9" width="20" height="7" rx="2" fill="#ffad63"/>
 <path d="M-17 68H13L7 78H-24Z" fill="#246778" stroke="#ecf1d9" stroke-width="1.5"/>
 <path d="M-22 84H22L27 91L-27 91Z" fill="#ffb264"/>
 <path d="M-36 91L36 91L28 103H-24Z" fill="#ffb264" stroke="#0c343e" stroke-width="2"/>
 <path d="M-36 91H36M-17 84V77M-28 91V81H-19M21 85V77" fill="none" stroke="#f3edd5" stroke-width="2"/>
 <path d="M8 -13A10 10 0 0 1 8 -4 M13 -17A15 15 0 0 1 13 0" fill="none" stroke="#a4d8cf" stroke-width="1.5"/>
 </g><path d="M15 44H55M32 52H67M292 56H330 M299 63H339 M38 91H75 M252 90H294" stroke="#b5dad3" fill="none" stroke-width="1.5" opacity=".65"/></g></svg>`;
 return `<div class="sea-view">${ring}<div class="marine">${buoy}<div class="sea-report"><div class="marine-type">${t('报告时间','Report time')} · UTC</div><div class="clock">${station(report)}</div></div></div></div>`;
}
function coast(){
 const data=D.coast,rows=data.examples,now=rows[s.station],good=!!s.side;
 const eventName={PTIME:t('最低气压','Lowest pressure'),WTIME:t('最高风速','Highest wind'),GTIME:t('阵风','Gust')};
 const when=good?now.new:now.old,minutes=good?now.lag:1440-now.lag;
 const phrase=t(good?`比报告早 ${minutes} 分钟`:`比报告晚 ${Math.floor(minutes/60)} 小时 ${two(minutes%60)} 分钟`,good?`${minutes} min before the report`:`${Math.floor(minutes/60)} h ${two(minutes%60)} min after the report`);
 const alt=`${now.station} · ${eventName[now.field]} · ${station(when)} UTC · ${phrase}`;
 const view=header(now.station+'　/　'+now.field,now.series.toUpperCase()+' · UTC')+
 artwork(lighthouse(now.lag,good,now.report,when),alt)+info(`<b class="${good?'mint':'hot'}">${phrase}</b>　${t('刻度表示距报告时刻的分钟数。切换日期算法，比较时间差。','The dial counts back from the report in minutes. Switch parsers to compare the dates.')}`);
 const actions=`<h2>${t('读一条跨夜记录','Read a midnight report')}</h2>`+
 select('station',t('观测站与字段','Station and field'),rows.map(x=>x.station+' · '+eventName[x.field]+'  /  '+x.clock), 'wide')+
 toggle('side',t('如何补上日期','Assign the date'),[t('沿用报告日','Original'),t('回看一小时','Candidate')])+
 unit(`<div class="term"><span>${t('事件时间','Event time')}</span><span class="micro">${now.field} ${now.clock}</span></div><div class="num ${good?'':'hot-ink'}">${station(when)} <span class="micro">UTC</span></div>`,
 t(`本站样本中，这个字段有 ${fmt(now.valid)} 条有效记录，其中 ${now.wrong} 条跨过午夜。`,`Of ${fmt(now.valid)} valid timestamps in this field, ${now.wrong} crossed midnight.`));
 return {story:summary(t('午夜前，还是一天后？','Just before midnight, or a day late?'),
 t('海上报告有日期，风速和气压极值只记时分。照搬报告日期，几分钟前的事件就可能跑到未来。','The report carries a date. Its wind and pressure extremes carry only a clock time. Reusing the report date can move an earlier event into the future.'),
 '386',t('六份观测样本中日期错位的时间字段','misdated fields in six observation files'),'SIPHON · NOAA NDBC',t('本地补丁','Local patch')),
 picture:view,controls:actions,alt,
 notes:[
 t('四个站点共 26,252 行，211 行受影响。一行可同时记录气压与风速时刻，共有 283 个字段错位。','Across 26,252 rows at four stations, 211 rows were affected. One row can contain both pressure and wind times, yielding 283 fields.'),
 t('另两份 2018 年样本有 57 行、103 个字段错位。修复后，两批的 386 个字段都与独立计算一致。','Two project fixtures from 2018 added 103 misdated fields in 57 rows. The patch aligned all 386 with an independent clock calculation.'),
 t('只检查连续风和补充观测。修复仅在前一日的时刻落入报告前一小时内时生效。没有检验设备时钟。','Only continuous wind and supplemental data were tested. The candidate uses the preceding date only within the reporting hour. Sensor clocks were not validated.')],
 method:t('2026-12-28 固定存档来自 NOAA NDBC 的 AMAA2、PILM4、41004、46059。另从 Siphon 的录制样本提取 41008 和 PVGF1。下表每个字段各展示第一条跨日记录。用报告时刻减去钟面相差的分钟数独立验算。两端离线回放真实解析器，Windows 使用 pandas 2.3.3，Linux 使用 2.1.4、2.3.3 和 3.1.2。仅替换网络取数步骤。','NOAA NDBC files for AMAA2, PILM4, 41004 and 46059 were captured on 2026-12-28. Siphon fixtures supplied 41008 and PVGF1. Each row below is the first rollover for a field. Expected timestamps were computed by subtracting elapsed clock minutes from the report. The same parsers ran offline on Windows with pandas 2.3.3 and Linux with 2.1.4, 2.3.3 and 3.1.2. Only the fetch was substituted.'),
 table:sheet([t('站点','Station'),t('字段','Field'),'HHMM',t('报告 UTC','Report UTC'),t('原版','Before'),t('候选','After'),t('跨日 / 有效','Rolled / valid')],rows.map(x=>[x.station,x.field,x.clock,station(x.report),station(x.old),station(x.new),x.wrong+' / '+fmt(x.valid)]),s.station),
 source:'Unidata/siphon @ '+data.base.slice(0,12)+' · NOAA NDBC / Measurement Descriptions'};
}