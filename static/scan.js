import {day} from './form.js';
const $=s=>document.querySelector(s);
const key=r=>JSON.stringify([r.setId,r.slot,r.stars,r.main,Object.entries(r.subs).sort()]);
const pending=(item,source)=>({...item,source,pending:true,date:day(),hit:false});

export function connect({api,add,notify,rows,reload}){
  const zone=$('#dropzone'), state=$('#scan-state'), video=document.createElement('video');
  const canvas=document.createElement('canvas'), context=canvas.getContext('2d');
  let active, timer, busy=false, received=0;
  let native=false, revision=0, updating=false;
  async function sync(changes){
    if(updating && !changes)return;
    updating=true;
    try {
      const info=await api('capture',changes?'POST':'GET',changes);
      if(!info.supported)return;
      $('#native').hidden=false;
      native=info.running;
      $('#sound').checked=info.sound;
      $('#auto').checked=info.auto;
      $('#background span').textContent=native?'停止后台采集':'原神后台采集';
      $('#background').disabled=!!active || info.message==='正在停止';
      $('#stream').disabled=native || !!active;
      const counts='已入库 '+info.saved+' 件 · 待确认 '+info.pending+' 件';
      $('#native-state').textContent=info.message==='未开启'?'':info.message+' · '+counts;
      if(!active && !busy){
        $('#live').hidden=!native;
        state.textContent=native?(info.resolution||'连接中'):'本地识别';
        if(native)$('#live span').textContent='后台采集 · '+info.message+' · '+counts;
      }
      if(info.revision!==revision){
        await reload();
        revision=info.revision;
      }
    }catch(e){
      if(changes)notify(e.message);
      if(native)$('#live span').textContent='后台采集连接中断';
    }finally{updating=false}
  }
  $('#background').onclick=()=>sync({running:!native});
  $('#auto').onchange=e=>sync({auto:e.target.checked});
  $('#sound').onchange=e=>sync({sound:e.target.checked});
  sync();
  setInterval(()=>{if(!document.hidden)sync()},1500);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)sync()});
  const seen=new Set();
  async function recognize(blob,source,stream){
    const {item,message}=await api('recognize','POST',blob);
    if(stream && stream!==active) return;
    if(!item) return message;
    const signature=key(item);
    if(stream && seen.has(signature))return '已识别，等待下一件';
    const duplicate=rows().some(r=>r.date===day() && key(r)===signature);
    if(duplicate){
      if(stream) seen.add(signature);
      return '已跳过当日相同记录';
    }
    await add([pending(item,source)]);
    if(stream)seen.add(signature);
    return '';
  }
  async function images(files){
    if(!files.length) return;
    if(busy || active || native)return notify('请先结束当前采集');
    busy=true;
    let added=0, message='';
    try{
      for(let i=0;i<files.length;i++){
        state.textContent=`识别中 ${i+1} / ${files.length}`;
        try{
          message=await recognize(files[i],'image');
          if(!message)added++;
        }catch(e){message=e.message}
      }
    }finally{
      busy=false;
      state.textContent='本地识别';
      $('#photos').value='';
      notify(files.length===1 && message?message:`新增待确认 ${added} 件，跳过 ${files.length-added} 张`);
    }
  }
  $('#photos').onchange=e=>images([...e.target.files]);
  zone.onclick=()=>$('#photos').click();
  zone.ondragover=e=>{e.preventDefault();zone.classList.add('drag')};
  zone.ondragleave=()=>zone.classList.remove('drag');
  zone.ondrop=e=>{e.preventDefault();zone.classList.remove('drag');images([...e.dataTransfer.files])};
  window.addEventListener('paste',e=>{
    if(!document.querySelector('dialog[open]') && e.clipboardData.files.length){
      e.preventDefault(); images([...e.clipboardData.files]);
    }
  });

  function stop(){
    clearTimeout(timer);
    active?.getTracks().forEach(t=>t.stop());
    video.srcObject=null;
    canvas.width=0;
    active=null;
    $('#stream').disabled=false;
    $('#live').hidden=true;
    state.textContent='本地识别';
  }
  async function frame(stream){
    if(active!==stream)return;
    if(video.videoWidth && video.videoHeight){
      const scale=Math.min(1,1920/video.videoWidth,1440/video.videoHeight);
      canvas.width=Math.round(video.videoWidth*scale);
      canvas.height=Math.round(video.videoHeight*scale);
      context.drawImage(video,0,0,canvas.width,canvas.height);
      try{
        const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',0.94));
        if(active!==stream)return;
        const info=await recognize(blob,'window',stream);
        if(active!==stream)return;
        if(!info) received++;
        $('#live span').textContent=`采集中 · 已收 ${received} 件 · ${info||'已加入待确认'}`;
      }catch(e){
        if(active===stream){stop();notify(e.message)}
        return;
      }
    }
    timer=setTimeout(()=>frame(stream),1100);
  }
  $('#stream').onclick=async()=>{
    if(busy)return notify('截图识别中');
    if(!navigator.mediaDevices?.getDisplayMedia)return notify('当前浏览器不支持窗口采集，请使用桌面版 Chrome 或 Edge');
    $('#stream').disabled=true;
    try{
      active=await navigator.mediaDevices.getDisplayMedia({video:{displaySurface:'window',frameRate:3},audio:false,monitorTypeSurfaces:'exclude'});
      const track=active.getVideoTracks()[0];
      if(track.getSettings().displaySurface!=='window'){
        stop();notify('仅支持单个窗口，请在窗口列表中选择原神');return;
      }
      track.onended=stop;
      video.muted=true; video.srcObject=active;
      await video.play();
      if(!active)return;
      received=0;seen.clear();
      $('#live span').textContent='采集中 · 正在识别';
      $('#live').hidden=false;
      state.textContent='窗口采集中';
      frame(active);
    }catch(e){
      stop();notify(e.name==='NotAllowedError'?'未授权窗口采集':'无法采集该窗口，请尝试截图导入');
    }
  };
  $('#stop').onclick=()=>active?stop():sync({running:false});
  window.addEventListener('pagehide',()=>{if(active)stop()});

  const dialog=$('#compare-modal'), delta=$('#delta'), submit=$('#analyze-good');
  let result;
  function clear(){
    result=null;
    submit.textContent='对比背包';
    delta.textContent='统计范围：新增的 +0 圣遗物';
  }
  $('#compare').onclick=()=>{$('#good-form').reset();clear();dialog.showModal()};
  $('#good-form').onchange=clear;
  $('#good-form').onsubmit=async e=>{
    e.preventDefault();
    submit.disabled=true;
    try{
      if(result?.items.length){
        const today=new Set(rows().filter(r=>r.date===day()).map(key));
        const batch=result.items.map(item=>({...pending(item,'good'),warning:today.has(key(item))?'今日有相同记录，请核实':''}));
        await add(batch);
        dialog.close();
        location.hash='inbox';
        notify('新增待确认 '+batch.length+' 件');
        return;
      }
      const data={};
      for(const name of ['before','after']){
        const file=$('#'+name).files[0];
        data[name]=JSON.parse((await file.text()).replace(/^\uFEFF/,''));
        if(data[name]?.format!=='GOOD')throw new Error('需要 GOOD 格式的背包文件');
        data[name]={format:'GOOD',artifacts:data[name].artifacts};
      }
      result=await api('compare','POST',data);
      delta.textContent=`+0 库存 ${result.before} → ${result.after} 件，新增 ${result.items.length} 件，无法解析 ${result.skipped} 件`;
      if(result.items.length)submit.textContent='加入待确认';
    }catch(e){delta.textContent=e instanceof SyntaxError?'文件不是有效的 JSON':e.message}
    finally{submit.disabled=false}
  };
}
