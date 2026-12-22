const option = (v,label,selected) => `<option value="${v}" ${selected?'selected':''}>${label}</option>`;
export const icon = name => `<i data-lucide="${name}"></i>`;
export const hydrate = () => lucide.createIcons({attrs:{'stroke-width':1.85}});
export const art = (id,slot) => `<img src="/static/icons/${id}-${slot}.png" alt="">`;
export const day = (daysAgo=0) => {
  const d = new Date();
  d.setDate(d.getDate()-daysAgo);
  return [d.getFullYear(),d.getMonth()+1,d.getDate()].map(n=>String(n).padStart(2,'0')).join('-');
};
export function form(el, catalog, save, original) {
  const {stats, slots, subs, sets, mains, byId} = catalog;
  const max = a => Math.max(...a.stars);
  const defaultSet = byId[localStorage.lastSet] || byId[15001];
  const r = original ? structuredClone(original) : {
    date:day(),setId:defaultSet.id,slot:defaultSet.pieces.findIndex(Boolean),stars:max(defaultSet),
    main:'',subs:{},hit:false,source:'manual'
  };
  const find = s=>el.querySelector(s);
  function render() {
    const set = byId[r.setId];
    if(!set.pieces[r.slot]) r.slot = set.pieces.findIndex(Boolean);
    const choices = mains[r.slot];
    if(!choices.includes(r.main)) r.main = choices.length===1 ? choices[0] : '';
    delete r.subs[r.main];
    const keys = Object.keys(r.subs);
    const limit = Math.min(4,r.stars-1);
    const min = Math.max(0,r.stars-2);
    el.innerHTML=`
      ${original?.warning?`<p class="warn"></p>`:''}
      <div class="two">
      <label>圣遗物套装<select name="setId">${sets.map(a=>option(a.id,a.name,a.id===set.id)).join('')}</select></label>
      <label>星级<select name="stars" class="stars">${[...set.stars].reverse().map(n=>option(n,'★'.repeat(n),r.stars===n)).join('')}</select></label>
      </div>
      <div><div class="label">部位</div>
      <div class="slots">${slots.map((s,i)=>`<button type="button" data-slot="${i}" aria-pressed="${r.slot===i}" ${set.pieces[i]?'':'disabled'}>
        ${art(set.pieces[i]?set.id:15001,i)}${s}${r.slot===i?icon('circle-check'):''}</button>`).join('')}</div></div>
      <label>主词条<select name="main" required ${choices.length===1?'disabled':''}>
      ${choices.length===1?'':option('','选择主词条',!r.main)}
      ${choices.map(k=>option(k,stats[k],r.main===k)).join('')}</select></label>
      <div><div class="label">副词条 <small>${keys.length} / ${limit}</small>
        <span class="spacer"></span><small>${keys.length===0?'未记录':keys.length<min?'还需 '+(min-keys.length)+' 条':keys.length>limit?'超出上限':keys.includes('critRate_')&&keys.includes('critDMG_')?'双暴':''}</small></div>
        <div class="chips">${Object.entries(subs).map(([k,name])=>`<button type="button" aria-pressed="${k in r.subs}" data-k="${k}" ${k===r.main || (!(k in r.subs)&&keys.length>=limit)?'disabled':''}>${name}</button>`).join('')}</div>
        ${keys.length?`<div class="values">${keys.map(k=>`<label>${subs[k]}
          <input aria-label="${subs[k]}数值" type="number" data-value="${k}" step="0.1" min="0.1" max="9999" value="${r.subs[k]??''}" placeholder="选填"></label>`).join('')}</div>`:''}
      </div>
      <div class="foot">
        <label class="check"><input type="checkbox" name="hit" ${r.hit?'checked':''}>${icon('sparkles')}标记出货</label>
        <input type="date" name="date" required max="${day()}" value="${r.date}" aria-label="掉落日期">
        <button class="primary" type="submit" ${(keys.length>0&&keys.length<min)||keys.length>limit?'disabled':''}>${icon(original?'check':'plus')}${original?(original.pending?'确认入库':'保存修改'):'记录掉落'}</button>
      </div>`;
    if(original?.warning) find('.warn').textContent=original.warning;
    hydrate();
  }
  el.onclick=e=>{
    const b=e.target.closest('button[type=button]');
    if(!b) return;
    const {k,slot}=b.dataset;
    if(slot!==undefined) r.slot=Number(slot);
    if(k){
      if(k in r.subs) delete r.subs[k]; else r.subs[k]=null;
    }
    render();
  };
  el.oninput=e=>{
    const t=e.target;
    if(t.dataset.value) r.subs[t.dataset.value]=t.value?Number(t.value):null;
    if(t.name==='hit') r.hit=t.checked;
    if(t.name==='date') r.date=t.value;
  };
  el.onchange=e=>{
    const {name,value}=e.target;
    if(name==='setId'){
      r.setId=Number(value);
      const set=byId[r.setId];
      if(!set.stars.includes(r.stars)) r.stars=max(set);
    }else if(name==='stars') r.stars=Number(value);
    else if(name==='main') r.main=value;
    else return;
    render();
  };
  el.onsubmit=async e=>{
    e.preventDefault();
    const submit=find('[type=submit]');
    if(submit.disabled) return;
    submit.disabled=true;
    try {
      await save({...r,pending:false});
      if(!original){
        localStorage.lastSet=r.setId;
        r.subs={}; r.hit=false;
        render();
      }
    }finally{submit.disabled=false}
  };
  render();
}
