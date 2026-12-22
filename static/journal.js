import {form, icon, art, hydrate, day} from './form.js';
import {summary, analysis, exportCsv, sources, subText, double, full} from './stats.js';
import {connect} from './scan.js';

const $=s=>document.querySelector(s);
const pages={home:'掉落总览',analysis:'数据分析',history:'记录明细',inbox:'待确认'};
let page='home', records=[], catalog, slot=2, pageNo=0, mode='', toastTimer;
const limit=30;
function notify(text){
  clearTimeout(toastTimer);
  $('#toast').textContent=text;
  $('#toast').hidden=false;
  toastTimer=setTimeout(()=>$('#toast').hidden=true,3800);
}
async function api(path, method='GET', data){
  const binary=data instanceof Blob;
  const response=await fetch('/api/'+path,{method,
    headers:{'X-Journal':'1','Content-Type':binary?'application/octet-stream':'application/json'},
    body:binary?data:JSON.stringify(data)});
  const out=await response.json().catch(()=>null);
  if(!response.ok) throw new Error(out?.error || '请求失败，请刷新后重试');
  return out;
}
window.addEventListener('unhandledrejection',e=>{
  const message=e.reason.message || '操作失败';
  if($('#editor').open || $('#compare-modal').open) alert(message);
  else notify(message);
});
function filtered(){
  const duration=Number($('#days').value);
  const from=duration===-1?$('#from').value:duration?day(duration-1):'';
  const to=duration===-1?$('#to').value:'';
  const set=Number($('#set-filter').value),stars=Number($('#star-filter').value);
  return records.filter(r=>!r.pending&&(!from||r.date>=from)&&(!to||r.date<=to)&&
    (!set||r.setId===set)&&(!stars||r.stars===stars));
}
function byMode(rows) {
  const predicate={double,full,hit:r=>r.hit,unknown:r=>!Object.keys(r.subs).length};
  return mode?rows.filter(predicate[mode]):rows;
}
const action=(id,act,ico,title,cls='')=>`<button class="icon plain ${cls}" data-action="${act}" data-id="${id}" aria-label="${title}" title="${title}">${icon(ico)}</button>`;
function empty(text){
  return `<div class="empty">${icon('package-open')}<span>${text}</span></div>`;
}
function recent(rows){
  return rows.slice(0,4).map(r=>`<button class="recent-row plain" data-action="edit" data-id="${r.id}">
    ${art(r.setId,r.slot)}<div><strong>${catalog.byId[r.setId].pieces[r.slot]}</strong>
    <small>${catalog.stats[r.main]} · ${catalog.slots[r.slot]}</small></div>
    ${r.hit?icon('sparkles'):''}<span class="stars">${'★'.repeat(r.stars)}</span></button>`).join('') || empty('暂无掉落记录');
}
function table(all){
  const inbox=page==='inbox';
  const rows=inbox?all:byMode(all);
  pageNo=Math.max(0,Math.min(pageNo,Math.ceil(rows.length/limit)-1));
  $('#list').innerHTML=`<div class="section-title"><small>共 ${rows.length} 件</small>
    ${inbox?'':`<select id="mode" aria-label="记录类型">${Object.entries({'':'全部记录',hit:'标记出货',double:'双暴',full:'初始四词条',unknown:'未记录副词条'}).map(([k,v])=>`<option value="${k}" ${mode===k?'selected':''}>${v}</option>`).join('')}</select>`}
    </div>
    ${rows.length?`<div class="table-scroll"><table><thead><tr><th>掉落日期</th><th>圣遗物</th><th>星级</th><th>主词条</th><th>副词条</th><th>来源</th><th>操作</th></tr></thead><tbody>${
    rows.slice(pageNo*limit,pageNo*limit+limit).map(r=>`<tr>
      <td>${r.date}</td>
      <td><div class="item">${art(r.setId,r.slot)}<div><strong>${catalog.byId[r.setId].pieces[r.slot]}</strong><small>${catalog.byId[r.setId].name} · ${catalog.slots[r.slot]}</small></div></div></td>
      <td class="stars">${r.stars} ★</td>
      <td>${catalog.stats[r.main]||'待补充'}</td>
      <td class="sub-text">${subText(r,catalog).join(' · ')||'未记录'}
        ${Object.keys(r.inactive||{}).length?`<small>待激活：${subText({subs:r.inactive},catalog).join(' · ')}</small>`:''}
        ${r.warning?`<small class="caution" data-note="${r.id}"></small>`:''}</td>
      <td>${sources[r.source]}</td>
      <td><div class="actions">
      ${inbox&&!r.warning?action(r.id,'accept','check','确认入库','link'):''}
      ${action(r.id,'mark','sparkles',r.hit?'取消出货':'标记出货',r.hit?'marked':'')}
      ${action(r.id,'edit','pencil-line',inbox?'核对并入库':'编辑')}
      ${action(r.id,'delete','trash-2','删除','danger')}
      </div></td>
    </tr>`).join('')}</tbody></table></div>`:empty(inbox?'暂无待确认的圣遗物':'暂无符合条件的记录')}
    ${rows.length>limit?`<div class="pagination"><button data-step="-1" class="icon" aria-label="上一页" ${pageNo===0?'disabled':''}>${icon('chevron-left')}</button>
      ${pageNo+1} / ${Math.ceil(rows.length/limit)}
      <button data-step="1" class="icon" aria-label="下一页" ${(pageNo+1)*limit>=rows.length?'disabled':''}>${icon('chevron-right')}</button></div>`:''}`;
  document.querySelectorAll('[data-note]').forEach(el=>el.textContent=rows.find(r=>r.id===el.dataset.note).warning);
}
function refresh(){
  const pending=records.filter(r=>r.pending);
  const rows=filtered(), inbox=page==='inbox';
  $('#count').textContent=pending.length;
  $('#filters').hidden=inbox;
  $('#dates').hidden=$('#days').value!=='-1';
  $('#unfilter').hidden=!Number($('#days').value)&&!$('#set-filter').value&&!$('#star-filter').value;
  $('#output').disabled=inbox || !(page==='history'?byMode(rows):rows).length;
  $('#review-all').hidden=!inbox;
  $('#review-all').disabled=!pending.some(r=>!r.warning);
  $('#summary').hidden=inbox;
  $('#summary').innerHTML=summary(rows);
  $('#workspace').hidden=page!=='home';
  $('#analysis').hidden=page!=='analysis';
  $('#list').hidden=!(page==='history'||inbox);
  if(page==='home') $('#latest').innerHTML=recent(rows);
  if(page==='analysis') $('#analysis').innerHTML=analysis(rows,catalog,slot);
  if(!$('#list').hidden) table(inbox?pending:rows);
  hydrate();
}
function navigate(next){
  $('#toast').hidden=true;
  page=Object.hasOwn(pages,next)?next:'home';
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===page));
  $('h1').textContent=pages[page];
  pageNo=0;
  mode='';
  refresh();
}
async function add(rows){
  const inserted=await api('records','POST',rows);
  records=[...inserted.reverse(),...records];
  refresh();
  return inserted;
}
async function update(row){
  const saved=await api('records/'+row.id,'PUT',row);
  records=records.map(item=>item.id===row.id?saved:item);
  refresh();
}
function manual(){
  form($('#manual'),catalog,async data=>{
    const [entry]=await add([data]);
    notify(filtered().includes(entry)?'已记录 · '+catalog.byId[entry.setId].pieces[entry.slot]:'已记录，当前筛选条件未包含这件圣遗物');
  });
}
function edit(row){
  $('#editor h2').textContent=row.pending?'核对掉落':'编辑记录';
  form($('#modify'),catalog,async data=>{
    await update(data);
    $('#editor').close();
    notify(row.pending?'已确认入库':'已保存');
  },row);
  $('#editor').showModal();
}
document.addEventListener('click',async e=>{
  const b=e.target.closest('button');
  if(!b) return;
  const {action,id,page:next,step}=b.dataset;
  if(b.hasAttribute('data-close')) b.closest('dialog').close();
  if(next) location.hash=next;
  if(step){pageNo+=Number(step); refresh()}
  if(!action) return;
  const row=records.find(r=>r.id===id);
  if(action==='edit') edit(row);
  if(action==='accept') await update({...row,pending:false});
  if(action==='mark') await update({...row,hit:!row.hit});
  if(action==='delete'&&confirm('删除这件「'+catalog.byId[row.setId].pieces[row.slot]+'」的记录？')){
    await api('records/'+id,'DELETE');
    records=records.filter(r=>r.id!==id);
    refresh();
  }
});
$('#review-all').onclick=async()=>{
  const entries=records.filter(r=>r.pending&&!r.warning);
  if(!confirm('确认将 '+entries.length+' 件无警告的圣遗物计入统计？')) return;
  const ids=new Set(entries.map(r=>r.id));
  await api('accept','POST',[...ids]);
  records.forEach(r=>{if(ids.has(r.id))r.pending=false});
  refresh();
};
$('#filters').onchange=()=>{pageNo=0;refresh()};
$('#unfilter').onclick=()=>{
  for(const s of $('#filters').querySelectorAll('select'))s.selectedIndex=0;
  pageNo=0; refresh();
};
$('#list').onchange=e=>{if(e.target.id==='mode'){mode=e.target.value;pageNo=0;refresh()}};
$('#analysis').onchange=e=>{slot=Number(e.target.value);refresh()};
$('#output').onclick=()=>exportCsv(page==='history'?byMode(filtered()):filtered(),catalog,'圣遗物掉落-'+day()+'.csv');
$('#reset').onclick=()=>{localStorage.removeItem('lastSet');manual()};
async function init(){
  hydrate();
  catalog=await api('catalog');
  catalog.byId=Object.fromEntries(catalog.sets.map(a=>[a.id,a]));
  records=await api('records');
  $('#online').textContent='本地存储';
  $('#set-filter').add(new Option('全部套装',''));
  for(const a of catalog.sets)$('#set-filter').add(new Option(a.name,a.id));
  for(let n=5;n>0;n--)$('#star-filter').add(new Option(n+' 星',n));
  $('#from').value=day(6); $('#to').value=day();
  $('#from').max=$('#to').max=day();
  window.onhashchange=()=>navigate(location.hash.slice(1));
  manual();
  navigate(location.hash.slice(1));
  connect({api,add,notify,rows:()=>records,reload:async()=>{
    records=await api('records');
    refresh();
  }});
}
init().catch(e=>{$('#online').textContent='连接失败';notify(e.message)});
