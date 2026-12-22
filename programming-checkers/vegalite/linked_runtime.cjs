// Execute trusted pinned Vega libraries, never eval participant JavaScript.
// Participant input is a JSON grammar; every external data load is disabled.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const sandbox = {console:{log(){},warn(){},error(){}}, setTimeout, clearTimeout, structuredClone};
vm.createContext(sandbox);
for (const file of ['vega-5.30.0.min.js','vega-lite-5.21.0.min.js']) {
  vm.runInContext(fs.readFileSync(path.join(input.platform,'static/vendor',file),'utf8'),sandbox);
}
const {vega,vegaLite}=sandbox;
const tests=[];
const add=(id,label,passed,message)=>tests.push({id,label,passed:!!passed,message:passed?'Requirement satisfied.':message});
const plain=value=>JSON.parse(JSON.stringify(value));
let view,cases=0;
function suppliedData(node){
  let found=0;
  const walk=value=>{
    if(Array.isArray(value))return value.forEach(walk);
    if(!value||typeof value!=='object')return;
    if('datasets' in value)throw Error('Load the sales data from /sales-data.json.');
    if(value.data){
      if(JSON.stringify(value.data)!==JSON.stringify({url:'/sales-data.json'}))throw Error('Use /sales-data.json as the data source.');
      value.data={values:input.data};found++;
    }
    for(const child of Object.values(value))walk(child);
  };
  walk(node);
  if(!found)throw Error('Load /sales-data.json rather than precomputed chart values.');
}
function sceneItems(){
  const items=[];const visit=item=>{items.push(item);for(const child of item.items||[])visit(child);};
  visit(view.scenegraph().root);return items;
}
function panelTitles(panel){
  const found=new Set();
  const visit=item=>{
    if(String(item.text??'').trim()){
      if(item.mark?.role==='title-text')found.add('title');
      if(item.mark?.role==='axis-title'){
        const scale=item.mark.group.datum.scale;
        if(/(^|_)x$/.test(scale))found.add('x');
        if(/(^|_)y$/.test(scale))found.add('y');
      }
    }
    for(const child of item.items||[])visit(child);
  };
  if(panel)visit(panel);
  return found;
}
function paintAlpha(paint){
  if(!paint||paint==='none'||paint==='transparent')return 0;
  // Reuse the pinned runtime's CSS color parser, including rgba/hsla and
  // short/long alpha hex colors, rather than guessing visibility from strings.
  const alpha=vega.expressionFunction('rgb')(paint).opacity;
  return Number.isFinite(alpha)?alpha:0;
}
function visibleMark(item){
  const fill=paintAlpha(item.fill)*(item.fillOpacity??1);
  const stroke=paintAlpha(item.stroke)*(item.strokeOpacity??1)*(item.strokeWidth??0);
  return (item.opacity??1)>0&&(fill>0||stroke>0);
}
(async()=>{
  const spec=plain(input.spec);
  try { suppliedData(spec); }
  catch(error) { add('supplied-data','Supplied sales dataset',false,error.message);return; }
  if(input.mode==='easy'){
    const compiled=vegaLite.compile(spec).spec;
    view=new vega.View(vega.parse(compiled),{renderer:'none',loader:{load:()=>Promise.reject(Error('External resources are disabled.'))}});
    await view.runAsync();
    const bars=sceneItems().filter(item=>item.mark?.role==='mark'&&item.mark.marktype==='rect');
    // The compact compilation evidence omits fill/stroke opacity, so inspect
    // the actual scenegraph too: invisible but correctly sized bars must fail.
    if(bars.length>=3)add('visible-bars','All three bars are visible.',bars.length===3&&bars.every(item=>item.width>0&&item.height>0&&visibleMark(item)),'Show three visible bars.');
    const separate=bars.every((a,i)=>bars.slice(i+1).every(b=>
      a.x+a.width<=b.x+1e-6||b.x+b.width<=a.x+1e-6||
      a.y+a.height<=b.y+1e-6||b.y+b.height<=a.y+1e-6));
    if(bars.length>=2)add('separate-bars','The bars are displayed separately.',separate,'Place the bars apart so they do not overlap.');
    const titles=panelTitles(view.scenegraph().root);
    add('chart-title','Your chart has a title.',titles.has('title'),'Give your chart a title.');
    add('x-title','The horizontal axis has a title.',titles.has('x'),'Give the horizontal axis a title.');
    add('y-title','The vertical axis has a title.',titles.has('y'),'Give the vertical axis a title.');
    cases=1;return;
  }
})().catch(error=>add('runtime','Interactive chart execution',false,error.message)).finally(()=>{if(view)view.finalize();process.stdout.write(JSON.stringify({tests,runtime_cases:cases}));});
