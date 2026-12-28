function arrow(){
 const data=D.arrow,paired=!!s.track;
 const py=s.platform?'3.10.12':'3.12.4';
 const list=paired?data.paired.filter(x=>x.group===s.rg&&x.chunks===(s.chunk?157:1)).map(x=>({pyarrow:x.pyarrow,n:10000,mismatch_by_id:x.wrong,per_file:x.per_file})):
 data.cases.filter(x=>x.python===py&&x.n===s.rows&&x.group===0);
 const chosen=list[s.version]||list[0];
 const count=chosen.mismatch_by_id,n=chosen.n;
 const summaryTxt=t(`${chosen.pyarrow} 的 ${fmt(n)} 行里，${fmt(count)} 行列表内容不一致。`,
 `PyArrow ${chosen.pyarrow}. ${fmt(count)} of ${fmt(n)} lists differ.`);
 const name=t('回读不符','Mismatches');
 const alt=list.map(row=>row.pyarrow+' · '+name+' '+fmt(row.mismatch_by_id)+' / '+fmt(row.n)).join('. ');
 const grid=`<div class="readback">
 <div class="parquet-row parquet-head"><span>PyArrow</span><span>${t('逐行按 ID 比较','Matched by ID')}</span><span>${name}</span></div>
 ${list.map(q=>`<div class="parquet-row ${chosen===q?'chosen':''}"><span>${q.pyarrow}</span><div class="bar"><i style="width:${100*(1-q.mismatch_by_id/q.n)}%"></i><em></em></div><b>${fmt(q.mismatch_by_id)}</b></div>`).join('')}
 <div class="parquet-legend"><span class="ok">${t('一致','Matched')}</span><span class="bad">${t('不一致','Different')}</span><span>${t('每条','Per bar')}　${fmt(n)}</span></div>
 </div>`;
 const view=header('PARQUET　/　7 '+t('分区','PARTS'),paired?t(`每文件 ${chosen.per_file} 个行组`,`${chosen.per_file} groups / file`):'PYTHON '+py)+
 artwork(grid,alt)+info(`<b>${summaryTxt}</b> ${t('条形表示总量比例，不代表错误行在文件里的位置。','Bars show totals, not positions in the file.')}`);
 const controls=`<h2>${t('一次只改一个条件','Change one condition')}</h2>`+
 toggle('track',t('对照实验','Experiment'),[t('版本与行数','Versions'),t('输入分块','Chunking')],'wide')+
 (paired?toggle('chunk',t('写入前的列表列','List column at write time'),[t('1 个块','1 chunk'),t('157 个块','157 chunks')])+toggle('rg',t('每个行组的目标行数','Target row group size'),[[0,t('默认','Default')],[64,'64']]):
 toggle('rows',t('行数','Rows'),[[10000,'10,000'],[11000,'11,000']])+toggle('platform',t('Python 和 NumPy','Python and NumPy'),['3.12 / 2.2','3.10 / 1.26']))+
 select('version',t('查看版本','Inspect version'),list.map(x=>x.pyarrow))+
 unit(`<div class="value-line"><span>${t('逐值一致','Exact lists')}</span><span class="num">${fmt(n-count)}</span></div>`,t('所有行的 ID 和分区都正确。','Every row ID and partition matched.'));
 const records=paired?data.paired:data.cases;
 return {story:summary(t('行数没变，列表变了','Same row count, different lists'),
 t('每行写入十万个整数，按七个分区存成 Parquet。行数与分区都对，按 ID 回读却发现内容有变。','Write lists of 100,000 integers to seven Parquet partitions. Read by ID and compare every value. Matching row and partition counts can hide changed contents.'),
 fmt(count)+'<small>/ '+fmt(n)+'</small>',t('所选版本中内容不符的行','mismatched rows in the selected run'),'APACHE ARROW #45765',t('原实验已反馈','Original run reported')),
 picture:view,controls,alt,notes:[
 t('在 19.0.1 和 23.0.0 上，10,000 行中有 4,632 行不一致，11,000 行中有 5,632 行不一致。这些列表也没通过排列检查。','19.0.1 and 23.0.0 returned 4,632 differing lists at 10,000 rows and 5,632 at 11,000. Each also failed a permutation check.'),
 t('追加的本地实验保持输入内容相同。在 19.0.1 上，把写入前的列表列拆成 157 块后，10,000 行都匹配，即使两种布局都固定为每文件 23 个行组。','A local follow-up held the input values fixed. On 19.0.1, 157 input chunks matched all 10,000 rows even when both layouts used exactly 23 row groups per file.'),
 t('这是固定数据与执行参数的对照。24.0.0 和 26.0.1 在版本对照中未复现，不能据此断定根因或推及任意工作负载。','These are fixed inputs and settings. Versions 24.0.0 and 26.0.1 matched in the version sweep. This does not establish a cause or generalize to every workload.')],
 method:t('复验 martinstuder 的分区案例。Linux x86-64，随机种子 45765，系统内存池，1 个 Arrow CPU 线程、8 个 I/O 线程。主实验使用 write_to_dataset 与 read_pandas，旧版使用 Python 3.10.12 / NumPy 1.26.4，其余使用 3.12.4 / 2.2.6。主实验后四行是单文件与七分区的独立对照。新增分块测试使用相同输入摘要，两种读法对同一批文件一致。','Replayed martinstuder’s partitioned case on Linux x86-64. Seed 45765, system pool, one Arrow CPU worker and eight I/O threads. Main path used write_to_dataset and read_pandas. The older stack used Python 3.10.12 with NumPy 1.26.4, the other 3.12.4 with 2.2.6. The last four version-table rows compare one file with seven partitions. Follow-up input digests matched. Two readers agreed on the same files.'),
 table:paired?sheet(['PyArrow',t('输入块','Chunks'),t('目标行组','Group size'),t('每文件行组','Groups / file'),t('不符','Different')],records.map(r=>[r.pyarrow,r.chunks,r.group||t('默认','Default'),r.per_file,fmt(r.wrong)]),records.findIndex(r=>r.group===s.rg&&r.pyarrow===chosen.pyarrow&&r.chunks===(s.chunk?157:1))):
 sheet(['PyArrow','Python','NumPy',t('行数','Rows'),t('分区数','Partitions'),t('目标行组','Group size'),t('不符','Different')],records.map(r=>[r.pyarrow,r.python,r.numpy,fmt(r.n),r.partitioned?7:0,r.group||t('默认','Default'),fmt(r.mismatch_by_id)]),records.indexOf(chosen)),
 source:'apache/arrow #45765 · Linux x86-64 · int64 · seed 45765'};
}