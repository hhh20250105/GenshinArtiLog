import * as lucide from 'lucide';
import { writeFileSync } from 'node:fs';

function svg([tag,attributes,children=[]]){
  const attrs=Object.entries(attributes).map(([key,value])=>key+'="'+value+'"').join(' ');
  return '<'+tag+' '+attrs+'>'+children.map(svg).join('')+'</'+tag+'>';
}
const names=['MonitorPlay','Square','Plus','Download','ImagePlus','ChartNoAxesCombined',
  'GitCompareArrows','Pencil','Trash2','Check','Sparkles','Inbox','List','CircleCheck',
  'Power','Layers','FilterX','Crosshair','ListPlus','Settings2','PanelBottomClose','ChevronDown',
  'LayoutGrid','BookOpen','CircleAlert','Volume2','FolderOpen','Play'];
writeFileSync('static/desktop-icons.json', JSON.stringify(Object.fromEntries(
  names.map(name=>[name,svg(lucide[name])])),null,2)+'\n');
