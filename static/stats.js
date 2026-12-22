import {icon,art} from './form.js';

export const double = r=>'critRate_' in r.subs && 'critDMG_' in r.subs;
export const full = r=>Object.keys(r.subs).length===4;
const rate = (n,d)=>d? (100*n/d).toFixed(1).replace(/\.0$/,'')+'%' : '—';
export const sources = {manual:'手动',image:'截图',window:'窗口',good:'背包对比'};
const known = rows=>rows.filter(r=>Object.keys(r.subs).length>0);
export const subText = (r,c)=>Object.entries(r.subs).map(([k,v])=>{
  const name=c.stats[k];
  return v===null?name:name.replace('%','')+'+'+v+(k.endsWith('_')?'%':'');
});
export function summary(rows){
  const details=known(rows);
  const metrics=[
    ['layers-3','掉落总数',rows.length,'件',null],
    ['crosshair','双暴',details.filter(double).length,'件',details.length],
    ['list-plus','初始四词条',details.filter(full).length,'件',details.length],
    ['sparkles','标记出货',rows.filter(r=>r.hit).length,'件',rows.length]
  ];
  return metrics.map(([symbol,title,n,unit,d])=>`<div class="metric">
    <div class="metric-icon">${icon(symbol)}</div>
    <div><span>${title}</span><div><b>${n}</b> ${unit}
      ${d!==null?`<span class="percent" title="占 ${d} 件${title==='标记出货'?'已记录':'有副词条的'}样本">${rate(n,d)}</span>`:''}</div></div>
  </div>`).join('');
}
function chart(title, items, n, note=''){
  return `<section><div class="section-title"><h2>${title}</h2><small>${note || n+' 件'}</small></div>
    ${items.map(([name,count,img])=>`<div class="chart-row">
      <div>${img||''}${name}</div>
      <div class="track"><div style="width:${n?count/n*100:0}%"></div></div>
      <strong>${count}</strong><span>${rate(count,n)}</span>
    </div>`).join('') || '<p class="blank">暂无样本</p>'}</section>`;
}
export function analysis(rows,c,slot){
  const details = known(rows);
  const mains = rows.filter(r=>r.slot===slot);
  const order = a=>a.sort((a,b)=>b[1]-a[1]);
  const sets = order(c.sets.map(s=>[s.name,rows.filter(r=>r.setId===s.id).length,art(s.id,s.pieces.findIndex(Boolean))]).filter(([,n])=>n));
  return `<div class="charts">
    ${chart('部位分布',c.slots.map((name,i)=>[name,rows.filter(r=>r.slot===i).length,art(15001,i)]),rows.length)}
    ${chart('套装分布',sets,rows.length)}
    <div class="main-chart">
      <select id="slot-chart" aria-label="主词条部位">${c.slots.map((s,i)=>`<option value="${i}" ${i===slot?'selected':''}>${s}</option>`).join('')}</select>
      ${chart('主词条分布',order(c.mains[slot].map(k=>[c.stats[k],mains.filter(r=>r.main===k).length])),mains.length)}
    </div>
    ${chart('副词条出现率',order(Object.keys(c.subs).map(k=>[c.stats[k],details.filter(r=>k in r.subs).length])), details.length,'有副词条 '+details.length+' 件')}
  </div>`;
}
export function exportCsv(rows,c,filename) {
  const data=[['日期','套装','名称','部位','星级','主词条','副词条1','副词条2','副词条3','副词条4','双暴','初始四词条','标记出货','来源','待激活']];
  for(const r of rows){
    const s=c.byId[r.setId], subs=subText(r,c);
    const yn=value=>subs.length?Number(value):'';
    data.push([r.date,s.name,s.pieces[r.slot],c.slots[r.slot],r.stars,c.stats[r.main],
      ...Array.from({length:4},(_,i)=>subs[i]||''),yn(double(r)),yn(full(r)),Number(r.hit),sources[r.source],
      subText({subs:r.inactive||{}},c).join(' · ')]);
  }
  const csv=data.map(row=>row.map(cell=>'"'+String(cell).replaceAll('"','""')+'"').join(',')).join('\r\n');
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
  link.download=filename;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
