const $ = id => document.getElementById(id);
const esc = x => String(x ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const presets={
  bert:['WordPiece 词表大小是多少？','BERT LARGE 的 TPU 芯片总数是多少？请区分设备和 chips。','BERT 的预训练电费合计是多少美元？'],
  sbert:['SBERT 的默认池化策略是什么？','Smart batching 在 GPU 上的 speed-up 百分比是多少？','SBERT 在苹果 M4 芯片上每秒处理多少句？']
};
let doc, logs=[], metrics, current=1;
const tabs=['read','reviews','bench'];
function flash(msg=''){$('flash').hidden=!msg;$('flash').textContent=msg}
async function api(path,body){
 const r=await fetch(path,body===undefined?{}:{method:'POST',body});
 const data=await r.json(); if(!r.ok)throw Error(data.error); return data;
}
function busy(b){for(const id of ['upload','example','search','ask','questions','question'])$(id).disabled=b}
function showPage(n){
 current=Math.max(1,Math.min(doc.pages,Math.round(n)||1)); $('page').value=current;
 $('scan').src='/page?id='+encodeURIComponent(doc.id)+'&n='+current; $('view').scrollTop=0;
 $('prev').disabled=current===1; $('next').disabled=current===doc.pages;
}
function tab(name){
 tabs.forEach(t=>$(t).hidden=t!==name);
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===name));
 if(name==='reviews')showReviews();
 if(name==='bench')showMetrics().catch(e=>flash(e.message));
}
async function loadPaper(key,file){
 busy(true);flash();
 try{
  const next=await api(file?'/upload?name='+encodeURIComponent(file.name):'/demo?paper='+key,file||'');
  doc={...next,key}; $('example').value=key;
  $('name').textContent=doc.name;
  $('meta').textContent=doc.pages+' 页　 /　'+doc.chunks+' 个段落　 /　'+(file?'本地文件':'ACL Anthology　2019');
  $('count').textContent='/ '+doc.pages; $('page').max=doc.pages;
  $('question').value=''; $('scan').className='';$('zoom').textContent='放大';showPage(1);
  const prompts=presets[key]||[];
  $('questions').innerHTML='<option value="">选择示例问题</option>'+prompts.map(q=>'<option>'+esc(q)+'</option>').join('');
  $('questions').style.visibility=file?'hidden':'visible';
  $('output').innerHTML='<div class="intro"><h3>'+(file?'已建立逐页索引':'可以从这些问题开始')+'</h3>'+
    prompts.map(q=>'<button data-q="'+esc(q)+'">'+esc(q)+'</button>').join('')+
    '<p class="muted">“检索原文”直接查看相关段落。“提问”会调用本地模型核对引文。没有可靠依据时，系统保留候选段落供你检查。</p></div>';
 }catch(e){flash(e.message);$('example').value=doc?.key||'bert'}finally{busy(false)}
}
const jump=n=>'<button class="source" data-page="'+n+'">PDF 第 '+n+' 页 ↗</button>';
function candidates(hits,open){
 return '<div class="hits"><h3>候选段落（'+hits.length+'）</h3><p class="muted">按 BM25 相关性排序，分数仅用于排序。点击页码查看原文。</p>'+
 hits.map((h,i)=>'<details '+(open&&i===0?'open':'')+'><summary>段落 '+(i+1)+'　 ·　 第 '+h.page+' 页　 ·　 '+h.score.toFixed(2)+' 分</summary><p class="snippet">'+esc(h.text)+'</p>'+jump(h.page)+'</details>').join('')+'</div>'
}
async function query(type){
 const q=$('question').value.trim(); if(!q){$('question').focus();return}
 busy(true);flash();const out=$('output');out.scrollTop=0;
 out.innerHTML='<p class="loading">'+(type==='ask'?'正在检索并核对原文…':'正在检索…')+'</p>';
 try{
   const data=await api('/'+type,JSON.stringify({id:doc.id,q}));
   if(data.page||data.hits.length)showPage(data.page||data.hits[0].page);
   let html='';
   if(type==='ask'){
     logs.unshift({document:doc.name,question:q,answer:data.answer,quote:data.quote,page:data.page,reason:data.reason,decision:'未核验',note:''});
     html='<div class="row"><h3>回答</h3>'+(data.page?jump(data.page):'<span class="warn">未引用</span>')+'</div>'+
       '<p class="answer '+(data.page?'':'warn')+'">'+esc(data.answer)+'</p>'+
       (data.page?'<div class="quote">'+esc(data.quote)+'</div>':'<p>'+esc(data.reason)+'。可检查下方候选段落或补充关键词。</p>')+
       '<div class="row"><span class="muted">'+data.elapsed.toFixed(2)+' 秒　 /　'+(data.input_tokens+data.output_tokens)+' tokens</span><button class="link" data-tab="reviews">核验本次回答 ↗</button></div>';
   }
   out.innerHTML=html+candidates(data.hits,!data.page);
 }catch(e){out.innerHTML='<p class="warn">'+esc(e.message)+'</p>'}finally{busy(false)}
}
function showReviews(){
 $('export').disabled=!logs.length;
 $('reviewList').innerHTML=logs.map((r,i)=>'<article><div class="row"><strong>'+esc(r.document)+'　'+esc(r.question)+'</strong><select aria-label="核验结论" data-decision="'+i+'">'+['未核验','有依据','引用不符','应当拒答','拒答合理','遗漏答案'].map(d=>'<option '+(r.decision===d?'selected':'')+'>'+d+'</option>').join('')+'</select></div><p>'+esc(r.answer)+'　'+(r.page?'PDF 第 '+r.page+' 页':esc(r.reason))+'</p>'+(r.quote?'<div class="quote">'+esc(r.quote)+'</div>':'')+'<textarea rows="2" aria-label="核验说明" data-note="'+i+'" placeholder="写下你核对的原句、发现的问题或修改意见…">'+esc(r.note)+'</textarea></article>').join('')||'<p class="empty">还没有问答记录。先在阅读工作台向论文提问。</p>';
}
$('reviewList').oninput=e=>{const d=e.target.dataset;if(d.note!==undefined)logs[d.note].note=e.target.value;if(d.decision!==undefined)logs[d.decision].decision=e.target.value};
$('export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(logs,null,2)],{type:'application/json'}));a.download='论文核验记录.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
async function showMetrics(){
 metrics=metrics||await api('/metrics');
 const b=metrics.summary;
 $('plot').innerHTML=[['候选页命中率','retrieved','positive'],['引用命中率','cited','positive'],['页码与答案同时命中','supported_keyword','positive'],['无依据回答率 ↓','unsupported_answers','negative'],['任务通过率','success','total']].map(([label,key,base])=>
 '<div class="plotrow"><b>'+label+'</b><div>'+['head','rag'].map(m=>{
   const x=b[m],pct=(x[key]/x[base]*100).toFixed(1);
   return '<div class="track '+m+'"><i style="width:'+pct+'%"></i><strong>'+(m==='rag'?'检索':'开头')+'　'+x[key]+' / '+x[base]+'　'+pct+'%</strong></div>'
 }).join('')+'</div></div>').join('')+'<p class="plotnote">前 3 项分母为 20 道有答案题。无依据回答率指 6 道无依据题中仍作答的比例，越低越好。通过要求页码正确且答案匹配关键词，或无依据时拒答。数据来自仓库 results。</p>';
 const filter=$('filter').value;
 $('detail').innerHTML=metrics.cases.map(c=>{
   const rows=metrics.scores.filter(r=>r.id===c.id), rag=rows.find(r=>r.mode==='rag');
   if(filter!=='全部'&&filter!==c.group&&!(filter==='检索组未通过'&&!rag.ok))return '';
   return '<details><summary>'+c.id+'　'+esc(c.question)+'　<span class="'+(!rag.ok?'warn':'tag')+'">'+(rag.ok?'通过':'未通过')+'</span></summary><p>参考页码　'+(c.pages.join('、')||'无依据，应拒答')+'</p>'+rows.map(r=>'<p><b>'+(r.mode==='rag'?'检索组':'开头组')+'</b>　'+esc(r.answer)+'　'+(r.page?'第 '+r.page+' 页':esc(r.reason))+'</p>'+(r.quote?'<p class="snippet">'+esc(r.quote)+'</p>':'')).join('')+'</details>'
 }).join('')
}
document.addEventListener('click',e=>{const d=e.target.dataset;if(d.tab)tab(d.tab);if(d.q){$('question').value=d.q;$('question').focus()}if(d.page){showPage(+d.page);if(innerWidth<900)$('view').scrollIntoView({behavior:'smooth'})}});
$('filter').onchange=showMetrics;
$('example').onchange=e=>loadPaper(e.target.value);
$('upload').onclick=()=>$('file').click();
$('file').onchange=e=>{const f=e.target.files[0];if(f){if(f.size>16777216)flash('文件不能超过 16 MB');else loadPaper('upload',f)}e.target.value=''};
$('questions').onchange=e=>{if(e.target.value)$('question').value=e.target.value;e.target.value=''};
$('page').onchange=e=>showPage(+e.target.value);
$('next').onclick=()=>showPage(current+1);$('prev').onclick=()=>showPage(current-1);
$('zoom').onclick=()=>{$('zoom').textContent=$('scan').classList.toggle('big')?'适宽':'放大'};
$('ask').onclick=()=>query('ask');$('search').onclick=()=>query('search');
$('question').onkeydown=e=>{if(e.ctrlKey&&e.key==='Enter')query('ask')};
api('/status').then(r=>{$('status').textContent=r.ready?'Qwen3 4B · 本机运行':'模型离线 · 可检索';$('status').className=r.ready?'ok':''}).catch(()=>{$('status').textContent='模型状态未知'});
loadPaper('bert');
