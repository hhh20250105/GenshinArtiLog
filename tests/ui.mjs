import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {chromium} from 'playwright-core';
import {existsSync, mkdirSync, readFileSync} from 'node:fs';
import {setTimeout as sleep} from 'node:timers/promises';
import {once} from 'node:events';
import {createServer} from 'node:net';

mkdirSync('test-output',{recursive:true});
const socket=createServer();
socket.listen(0,'127.0.0.1');
await once(socket,'listening');
const port=socket.address().port;
socket.close();
const host='http://127.0.0.1:'+port;
const server=spawn('.venv/Scripts/python.exe',['app.py','--port',String(port),'--db','test-output/test-'+port+'.db'],{stdio:'inherit',windowsHide:true});
let browser;
try{
  for(let i=0;i<50;i++){
    try{if((await fetch(host)).ok) break}catch{}
    await sleep(150);
  }
  browser=await chromium.launch({channel:'chrome',headless:true});
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  page.setDefaultTimeout(8000);
  const errors=[];
  page.on('pageerror', e=>{console.log(e);errors.push(e.message)});
  page.on('console',m=>{if(m.type()==='error'||m.type()==='warning')console.log(m.text().slice(0,120))});
  page.on('dialog',d=>d.accept());
  await page.goto(host);
  const snap=async name=>page.screenshot({path:'test-output/'+name+'.png',fullPage:true});
  const click=s=>page.locator(s).first().click();
  const text=s=>page.locator(s).first().innerText();
  const until=async (s,v)=>page.waitForFunction(([s,v])=>document.querySelector(s)?.textContent===v,[s,v]);
  await page.waitForSelector('#manual .slots');
  await snap('desktop');
  for (const width of [375,390,760,905,1024,1366]){
    await page.setViewportSize({width,height:850});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
    if(width===375)await snap('mobile');
  }
  await click('[data-slot="3"]');
  await page.selectOption('#manual [name=main]','hydro_dmg_');
  for(const key of ['critRate_','critDMG_','atk_','atk']) await click('#manual [data-k="'+key+'"]');
  await page.fill('#manual [data-value="critRate_"]','3.9');
  await click('#manual [name=hit]');
  await click('#manual button[type=submit]');
  await until('.metric b','1');
  await click('[data-slot="0"]');
  await click('#manual button[type=submit]');
  await until('.metric b','2');
  assert.equal(await text('.percent'),'100%');
  assert.equal(await text('.metric:last-child .percent'),'50%');
  await click('[data-page=analysis]');
  await page.waitForSelector('.charts');
  await page.selectOption('#slot-chart','3');
  assert.match(await text('.main-chart'),/水元素伤害加成/);
  await snap('analysis');
  await click('[data-page=history]');
  await page.waitForSelector('td');
  await click('tbody [data-action=edit]');
  await click('#modify [name=hit]');
  await click('#modify [type=submit]');
  await page.waitForSelector('#editor',{state:'hidden'});
  await until('.metric:last-child b','2');
  await page.selectOption('#mode','double');
  assert.equal(await page.locator('tbody tr').count(),1);
  const downloaded=page.waitForEvent('download');
  await click('#output');
  const file=await downloaded;
  assert.match(readFileSync(await file.path(),'utf8'),/暴击率\+3\.9%/);
  await click('[data-action=delete]');
  await until('.metric b','1');
  await click('nav [data-page=home]');
  await page.waitForSelector('#quick');
  await click('#compare');
  const item={level:0,rarity:5,setKey:'EmblemOfSeveredFate',slotKey:'plume',mainStatKey:'atk',
    substats:[{key:'critDMG_',value:7},{key:'hp_',value:5.8},{key:'hp',value:239}]};
  for(const [name,artifacts] of [['before',[item]],['after',[item,item,{...item,level:12}]]]){
    await page.setInputFiles('#'+name,{name:name+'.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({format:'GOOD',artifacts}))});
  }
  await click('#analyze-good');
  await until('#analyze-good','加入待确认');
  await click('#analyze-good');
  await until('#count','1');
  await click('#review-all');
  await until('#count','0');
  await click('nav [data-page=home]');
  await until('.metric b','2');
  await page.selectOption('#set-filter','15001');
  await until('.metric b','1');
  await click('#unfilter');
  if(existsSync('test-output/sample.jpg')){
    await page.setInputFiles('#photos','test-output/sample.jpg');
    await until('#count','1');
    await until('#scan-state','本地识别');
    await page.setInputFiles('#photos','test-output/sample.jpg');
    await until('#toast','已跳过当日相同记录');
    await click('[data-page=inbox]');
    await click('tbody [data-action=edit]');
    await click('#modify [type=submit]');
    await until('#count','0');
    await click('nav [data-page=home]');
    await until('.metric b','3');
    // Supply a fixture through a canvas stream, without requesting desktop access.
    await page.evaluate(async base64=>{
      const image = new Image();
      image.src=URL.createObjectURL(new Blob([Uint8Array.from(atob(base64),ch=>ch.charCodeAt(0))],{type:'image/jpeg'}));
      await image.decode();
      const canvas=document.createElement('canvas');
      canvas.width=image.width;canvas.height=image.height;
      const draw=()=>canvas.getContext('2d').drawImage(image,0,0);
      navigator.mediaDevices.getDisplayMedia=async()=>{
        const stream=canvas.captureStream(3);
        const track=stream.getVideoTracks()[0];
        track.getSettings=()=>({displaySurface:'window'});
        draw();
        return stream;
      };
    },readFileSync('test-output/sample.jpg').toString('base64'));
    await click('#stream');
    await page.waitForFunction(()=>document.querySelector('#live span').textContent.includes('等待下一件'));
    await click('#stop');
    await until('#count','0');
  }
  await page.reload();
  await page.waitForSelector('.recent-row');
  await snap('populated');
  assert.deepEqual(errors,[]);
  console.log('UI flows passed');
} finally {
  await browser?.close();
  server.kill();
}
