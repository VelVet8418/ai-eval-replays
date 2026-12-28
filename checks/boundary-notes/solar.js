function solarChart(ts,condition,hour){
 const i=hour-1,chosen=ts.cases[condition],base=ts.cases.complete;
 const pos=j=>8+9*j;
 const x=pos(i);
 const plots=[['t',20,65],['ac',0,1000]];
 const layer=([key,lo,hi],offset)=>{
  const y0=offset*137+18;
  const y=v=>y0+96-(v/10000-lo)*96/(hi-lo);
  const trace=values=>{
   let path='',lift=true;
   for(let j=0;j<72;j++){
    if(values[j]===null){lift=true;continue}
    path+=(lift?'M':' L')+pos(j)+' '+y(values[j]).toFixed(2);
    lift=false;
   }
   return path;
  };
  const val=chosen[key][i];
  const line=`<path d="${trace(base[key])}" fill="none" stroke="#8eb8b8" stroke-width="2.2" stroke-dasharray="4 5"/><path d="${trace(chosen[key])}" fill="none" stroke="${offset?'#8de0cb':'#ffbc76'}" stroke-width="3.8" stroke-linejoin="round" stroke-linecap="round"/>`;
  const range=`<g fill="#d3e4df" font-size="17" text-anchor="end"><text x="716" y="${y0+5}">${hi}</text><text x="716" y="${y0+100}">${lo}</text></g>`;
  const frame=`<path d="M8 ${y0}H647 M8 ${y0+96}H647 M8 ${y0+48}H647" fill="none" stroke="#e4f1e3" stroke-opacity=".15"/>`;
  const point=val===null?`<circle cx="${x}" cy="${y0+48}" r="7" stroke="#ffb76e" stroke-width="2.8" fill="#123944"/><path d="M${x-5} ${y0+53}l10 -10" stroke="#ffb76e" stroke-width="2"/>`:`<circle cx="${x}" cy="${y(val)}" r="6.5" fill="${offset?'#8de0cb':'#ffbc76'}" stroke="#0c343e" stroke-width="2.5"/>`;
  const masked=condition==='missing'&&offset===0?`<rect x="${pos(24)}" y="${y0}" width="423" height="96" fill="url(#hatch)"/>`:'';
  return masked+frame+line+point+range;
 };
 const guides=[1,13,25,37,49,61,72].map(h=>`<path d="M${pos(h-1)} 13V257" stroke="#8fc2bc" stroke-opacity=".32" stroke-dasharray="3 6"/><text fill="#c4dcd9" x="${pos(h-1)}" y="284" text-anchor="middle" font-size="18">${two(h)}</text>`).join('');
 return `<div class="pv-fig"><div class="pv-data">
 <span>${t('电池温度','Cell temp.')} <b class="hot">${val(chosen.t[i])}${chosen.t[i]===null?'':' °C'}</b></span>
 <span>${t('交流功率','AC power')} <b class="mint">${val(chosen.ac[i],1)} W</b></span></div>
 <svg viewBox="-8 0 730 294" focusable="false">
 <defs><pattern id="hatch" width="10" height="10" patternUnits="userSpaceOnUse"><path d="M-1 1L1 -1M0 10L10 0M9 11L11 9" stroke="#ffb36c" stroke-opacity=".25" stroke-width="2"/></pattern></defs>
 ${guides}<path d="M${pos(24)} 5V259" stroke="#d9a06c" stroke-width="2.25" stroke-dasharray="4 5"/>
 <path d="M${x} 5V259" stroke="#fff" stroke-width="1.7" opacity=".92"/>
 ${plots.map(layer).join('')}</svg>
 <div class="pv-key"><span><i></i>${t('完整参考','Complete')}</span><span><i></i>${t('当前条件','Selected')}</span><span>${t('横轴为小时序号','Hour of run')}</span></div></div>`;
}
function solar(){
 const data=D.solar,sites=data.sites,site=sites[s.site],series=site.traces,mode=['complete','missing','unconditionally_zeroed'][s.solarMode],curr=series.cases[mode];
 const index=s.hour-1,time=station(series.utc[index]),energy=site.energy[mode],temp=val(curr.t[index]),power=val(curr.ac[index]);
 const displayT=curr.t[index]===null?temp:temp+' °C';
 const input=index===24&&s.solarMode!==0?(s.solarMode===1?t('缺失','missing'):'0 W/m²'):val(series.poa[index])+' W/m²';
 const totalLost=curr.t.filter(q=>q===null).length;
 const modes=[t('完整','Complete'),t('缺失一笔','One gap'),t('缺口补零','Fill zero')];
 const opts=['24.71° N, 46.68° E','35.00° N, 110.00° W','33.86° S, 151.20° E'];
 const alt=t(`第 ${s.hour} 小时，电池温度 ${displayT}，交流功率 ${power} W，辐照度 ${input}。`,`Hour ${s.hour}. Cell temperature ${displayT}. AC power ${power} W. Irradiance ${input}.`);
 const view=header('FUENTES　/　72 H',time+' UTC')+artwork(solarChart(series,mode,s.hour),alt)+info(`<b>${t('72 小时累计','72-hour yield')}　${energy.toFixed(3)} kWh/kWp</b>　${t('第 25 小时的原始辐照度','Original irradiance at hour 25')}　${val(series.poa[24])} W/m²`);
 const controls=`<h2>${t('移动到第 25 小时','Inspect hour 25')}</h2>`+
 select('site',t('模拟地点 · 纬度与经度','Simulated site · lat, lon'),opts,'wide')+
 toggle('solarMode',t('第 25 小时的总辐照度','Total irradiance at hour 25'),modes,'wide')+
 slider('hour',t('查看小时','Inspect hour'),72,alt)+unit(t(`总辐照度　${input}`,`Irradiance　${input}`),
 t(`电池温度 ${displayT}，交流功率 ${power} W。`,`Cell temperature ${displayT}. AC power ${power} W.`));
 return {story:summary(t('一笔日照缺失，影响两天温度','One gap, two days of lost temperatures'),
 t('移除一笔白天的总辐照度，温度从这一刻起持续缺失，交流功率却仍有数值。拖动滑杆查看同一小时的两条输出。','Drop a single daytime irradiance value and temperature stays missing while AC power remains numeric. Move the slider to inspect both outputs.'),
 totalLost+'<small>/ 72 h</small>',t('当前条件下缺少温度的小时数','hours missing temperature'),'PVLIB #3057',t('独立复验','Local replay')),
 picture:view,controls,alt,notes:[
 t('三个地点的第 25 小时都在白天。缺一笔后，后续 48 个温度值全部缺失，交流功率没有一个缺失值。','At all three sites, hour 25 was in daylight. One gap left 48 missing temperatures from that point onward, with no missing AC values.'),
 t('把同一项设为零会让温度重新可算，但三地中有两地的累计电量高于完整输入。仅修改总辐照度，保留直射和散射分量。','Filling that field with zero restores numeric temperatures. At two sites the yield then exceeds the complete case. Direct and diffuse components are held fixed.'),
 t('这是单轴跟踪和 Fuentes 温度模型的受控输入试验。模拟晴空，未接入真实电站。补零对照不构成修复建议。','This is a controlled clear-sky input test of single-axis tracking and Fuentes temperatures. There are no plant measurements. Zero filling is a control only.')],
 method:t('根据 mohammedalghassab55 的报告设计。三个模拟地点全年各取逐小时数据，夜间仅将缺失的 poa_global 置零，再选日间峰值附近的 72 小时做对照。环境温度 30 °C，风速 2 m/s。采用 ModelChain.run_model_from_poa。Windows 与 Linux 的时间、掩码和四位小数量化结果相同。','Inspired by mohammedalghassab55. From a year of hourly data per site, set missing nighttime poa_global to zero, then take 72 hours around a daytime peak. Air temperature was 30 °C and wind speed 2 m/s. ModelChain.run_model_from_poa outputs agreed on Windows and Linux after quantization to four decimals.'),
 table:sheet([t('小时','Hour'),'UTC',t('选定输入 W/m²','Input W/m²'),t('温度 °C','Temp. °C'),t('功率 W','AC W'),t('完整温度 °C','Reference °C'),t('完整功率 W','Reference W')],series.utc.map((ts,i)=>[i+1,station(ts),i===24&&s.solarMode!==0?s.solarMode===1?t('缺失','missing'):'0':val(series.poa[i],4),val(curr.t[i],4),val(curr.ac[i],4),val(series.cases.complete.t[i],4),val(series.cases.complete.ac[i],4)]),index),
 source:'pvlib/pvlib-python #3057 · '+data.base.slice(0,12)+' · NumPy 2.2.6 · pandas 2.2.3'};
}