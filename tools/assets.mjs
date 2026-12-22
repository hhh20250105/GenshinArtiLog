import db from 'genshin-db';
import { copyFileSync, mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const english = Object.fromEntries(db.artifacts('names', {matchCategories:true}).map(name => [db.artifacts(name).id, name]));
db.setOptions({queryLanguages: ['ChineseSimplified'], resultLanguage: 'ChineseSimplified'});
const slots = ['flower', 'plume', 'sands', 'goblet', 'circlet'];
const sets = db.artifacts('names', {matchCategories: true}).map(name => {
  const a = db.artifacts(name);
  return { name, id: a.id, english: english[a.id], stars: a.rarityList, pieces: slots.map(k => a[k]?.name ?? null) };
}).sort((a, b) => Math.max(...b.stars) - Math.max(...a.stars) || b.id - a.id);
mkdirSync('static/icons', {recursive:true});
writeFileSync('static/sets.json', JSON.stringify(sets,null,2)+'\n');
copyFileSync('node_modules/lucide/dist/umd/lucide.min.js','static/lucide.js');
copyFileSync('node_modules/lucide/LICENSE','static/lucide-license.txt');

const queue = [sets.find(a => a.id === 15001), ...sets.filter(a=>a.id !== 15001)]
  .flatMap(a => slots.map((k,i) => [a,i,db.artifacts(a.name).images['filename_'+k]]))
  .filter(([a,i,file])=>a.pieces[i] && file);
const fetchFile = promisify(execFile);
let downloaded = 0;
async function worker() {
  while (queue.length) {
    const [a,i,file] = queue.shift();
    const path = 'static/icons/'+a.id+'-'+i+'.png';
    if(existsSync(path)) continue;
    try {
      const {stdout} = await fetchFile('curl.exe', ['-fsSL','--max-time','12','--retry','1','https://enka.network/ui/'+file+'.png'], {encoding:'buffer'});
      if(stdout.toString('ascii',1,4)!=='PNG') throw new Error('not PNG');
      writeFileSync(path, stdout);
      downloaded++;
    } catch { console.log('Use slot fallback:',file); }
  }
}
await Promise.all(Array.from({length:6},worker));
console.log(sets.length, 'sets,',downloaded,'new icons');
