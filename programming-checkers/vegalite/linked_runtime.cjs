// Execute trusted pinned Vega libraries, never eval participant JavaScript.
// Participant input is a JSON grammar; every external data load is disabled.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {checkBrushPersistence} = require('./selection_state.cjs');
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
const normalize=entries=>JSON.stringify([...entries].sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b))));
const same=(a,b)=>normalize(a)===normalize(b);
const markType=node=>typeof node.mark==='string'?node.mark:node.mark?.type;
const units=[],parameters=[];
let view,cases=0;
function collect(node){
  if(!node||typeof node!=='object')return;
  if(Array.isArray(node.params))parameters.push(...node.params);
  if(node.mark)units.push(node);
  for(const key of ['vconcat','hconcat','concat','layer'])for(const child of node[key]||[])collect(child);
}
function suppliedData(node){
  let found=0;
  const walk=value=>{
    if(Array.isArray(value))return value.forEach(walk);
    if(!value||typeof value!=='object')return;
    if('datasets' in value)throw Error('Load the supplied dataset instead of named inline datasets.');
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
function panelHasTitles(definition){
  if(!definition?.name)return false;
  const panel=sceneItems().find(item=>item.mark?.name===definition?.name&&item.items);
  if(!panel)return false;
  const titles=[];
  const visit=item=>{if(String(item.text??'').trim()&&['title-text','axis-title'].includes(item.mark?.role))titles.push(item);for(const child of item.items||[])visit(child);};
  visit(panel);
  return titles.some(item=>item.mark.role==='title-text')&&titles.filter(item=>item.mark.role==='axis-title').length>=2;
}
function definitions(compiled){
  const found=new Map();const visit=marks=>{for(const mark of marks||[]){if(mark.name)found.set(mark.name,mark);visit(mark.marks);}};
  visit(compiled.marks);return found;
}
function groupForMark(group,name){
  if((group.marks||[]).some(mark=>mark.name===name))return group;
  for(const child of group.marks||[]){const found=groupForMark(child,name);if(found)return found;}
  return null;
}
function channel(item,key,marks){
  const encoded=marks.get(item.mark.name)?.encode?.update?.[key];
  return encoded?.field?vega.field(encoded.field)(item.datum):undefined;
}
function tooltipNumbers(value){
  if(typeof value==='number')return [value];
  if(Array.isArray(value))return value.flatMap(tooltipNumbers);
  if(value&&typeof value==='object')return Object.values(value).flatMap(tooltipNumbers);
  if(typeof value==='string'&&/\d/.test(value)){
    const number=Number(value.replace(/[^\d.\-]/g,''));return Number.isFinite(number)?[number]:[];
  }
  return [];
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
  add('supplied-data','Supplied sales dataset',true,'');collect(spec);
  if(input.mode==='easy'){
    const compiled=vegaLite.compile(spec).spec;
    view=new vega.View(vega.parse(compiled),{renderer:'none',loader:{load:()=>Promise.reject(Error('External resources are disabled.'))}});
    await view.runAsync();
    const bars=sceneItems().filter(item=>item.mark?.role==='mark'&&item.mark.marktype==='rect');
    // The compact compilation evidence omits fill/stroke opacity, so inspect
    // the actual scenegraph too: invisible but correctly sized bars must fail.
    add('visible-bars','Visible category bars',bars.length===3&&bars.every(item=>item.width>0&&item.height>0&&visibleMark(item)),'Draw three visible bars rather than transparent or unpainted rectangles.');
    cases=1;return;
  }
  const point=units.find(unit=>['point','circle','square'].includes(markType(unit)));
  const bar=units.find(unit=>markType(unit)==='bar');
  const twoViews=units.length===2&&point&&bar;
  add('views','Linked scatterplot and category bars',twoViews,'Create one monthly scatterplot and one category-total bar chart.');
  if(!twoViews)return;
  // Discover source names instead of assuming the reference answer's names.
  // Unnamed units receive names solely to locate their compiled scene marks.
  point.name||='checker_monthly_scatter';bar.name||='checker_category_totals';
  const sliders=parameters.filter(p=>p.bind?.input==='range'&&p.bind.min===0&&p.bind.max===250&&p.bind.step===10);
  const slider=sliders[0];
  const brushes=parameters.filter(p=>(typeof p.select==='string'?p.select:p.select?.type)==='interval');
  const brush=brushes.find(p=>same(p.select?.encodings||[],['x']))||brushes[0];
  const sliderValid=sliders.length===1&&slider.value===120;
  const brushValid=brush&&same(brush.select?.encodings||[],['x'])&&(brush.select.clear===undefined||brush.select.clear==='dblclick');
  add('controls','Sales slider and horizontal month brush',sliderValid&&brushValid,'Use the requested slider/default and an x-only brush cleared by double-clicking.');
  if(!slider||!brush||!brushValid)return;
  const compiled=vegaLite.compile(spec).spec;
  view=new vega.View(vega.parse(compiled),{renderer:'none',loader:{load:()=>Promise.reject(Error('External resources are disabled.'))}});
  await view.runAsync();
  const marks=definitions(compiled);
  const pointMarks=()=>sceneItems().filter(i=>i.mark?.role==='mark'&&i.mark.name===`${point.name}_marks`);
  const barMarks=()=>sceneItems().filter(i=>i.mark?.role==='mark'&&i.mark.name===`${bar.name}_marks`);
  const pointGroup=groupForMark(compiled,`${point.name}_marks`);
  const barGroup=groupForMark(compiled,`${bar.name}_marks`);
  // Count titles within each real panel, not globally. A composite heading
  // cannot stand in for a missing chart title or the other panel's axes.
  add('titles','Chart and axis titles',pointGroup!==barGroup&&panelHasTitles(pointGroup)&&panelHasTitles(barGroup),'Give each chart its own title and label both of its axes.');
  const flags={records:true,context:true,totals:true,tooltip:true,persistence:true,colors:true},errors={};
  const fail=(key,message)=>{flags[key]=false;errors[key]||=message;};
  const sourceX=point.encoding?.x?.field;if(!sourceX)throw Error('Encode the scatterplot month number on x.');
  const storeName=`${brush.name}_store`;
  // A matching parameter name is insufficient: a brush declared on the bars
  // projects category, not month. Verify the compiler's actual source-view
  // scope and tuple fields before simulating selections. This also accepts
  // ancestor parameters with an explicit views target on the scatterplot.
  const tupleFields=pointGroup?.signals?.find(signal=>signal.name===`${brush.name}_tuple_fields`)?.value;
  const brushTargetsPoints=Array.isArray(tupleFields)&&tupleFields.length===1&&tupleFields[0].field===sourceX&&tupleFields[0].channel==='x'&&tupleFields[0].type==='R';
  add('brush-target','Month brush belongs to the scatterplot',brushTargetsPoints,'Define the month brush on the scatterplot, not the category bars.');
  if(!brushTargetsPoints)return;
  function assertState(threshold,range){
    const eligible=input.data.filter(row=>row.sales>=threshold);
    const selected=eligible.filter(row=>!range||Number(row.month.slice(5,7))>=range[0]&&Number(row.month.slice(5,7))<=range[1]);
    const points=pointMarks(),bars=barMarks();
    const records=points.map(item=>[channel(item,'x',marks),channel(item,'y',marks),item.datum.category]);
    const expected=eligible.map(row=>[Number(row.month.slice(5,7)),row.sales,row.category]);
    if(!same(records,expected))fail('records','Keep every threshold-matching record at its correct numeric month and sales position.');
    // The source keeps context; only the summary is filtered by the brush.
    // This catches a common but incorrect filter on the source scatterplot.
    const inside=[],outside=[];
    for(const item of points){
      const alpha=(item.opacity??1)*((item.fill&&item.fill!=='transparent')?(item.fillOpacity??1):(item.strokeOpacity??1));
      if(!(alpha>0&&visibleMark(item)&&(item.size??0)>0&&Number.isFinite(item.x)&&Number.isFinite(item.y)))fail('context','Keep qualifying points visible, including context outside the brush.');
      const month=channel(item,'x',marks);(!range||month>=range[0]&&month<=range[1]?inside:outside).push(alpha);
    }
    if(range&&inside.length&&outside.length&&!(Math.min(...inside)>Math.max(...outside)))fail('context','Emphasize selected months and fade the other qualifying points.');
    const palette=new Map();
    for(const item of points){const category=item.datum.category,color=item.fill&&item.fill!=='transparent'?item.fill:item.stroke;if(palette.has(category)&&palette.get(category)!==color)fail('colors','Use consistent category colors.');palette.set(category,color);}
    if(new Set(palette.values()).size!==palette.size)fail('colors','Use different colors for the categories.');
    const totals=new Map();for(const row of selected)totals.set(row.category,(totals.get(row.category)||0)+row.sales);
    const observed=[];
    for(const item of bars){
      const x=channel(item,'x',marks),y=channel(item,'y',marks);
      const category=typeof x==='string'?x:y,total=typeof x==='number'?x:y;observed.push([category,total]);
      if(!(item.width>0&&item.height>0&&visibleMark(item)))fail('totals','Draw visible bars for current category totals.');
      if(!tooltipNumbers(item.tooltip).some(n=>Number.isFinite(n)&&Math.abs(n-totals.get(category))<1e-6))fail('tooltip','Each bar tooltip must include its current total sales.');
    }
    // Independently sum the raw records after both filters. These observations
    // reject mean, pre-brush aggregation, duplicate categories and stale bars.
    if(!same(observed,[...totals]))fail('totals','Sum sales by category after both filters, including empty results.');
    const stored=plain(view.data(storeName));
    const persistence=checkBrushPersistence(stored,range);
    if(!persistence.passed)fail('persistence',persistence.message);
    cases++;
  }
  assertState(120,null);
  // All reachable slider values cover >= boundaries. The fractional brush
  // intentionally matches no months, which differs from having no brush.
  for(const range of [null,[2,4],[1,6],[3.2,3.8]]){
    const records=range?[{unit:point.name,fields:plain(tupleFields),values:[range]}]:[];
    view.change(storeName,vega.changeset().remove(()=>true).insert(records));await view.runAsync();
    for(let threshold=0;threshold<=250;threshold+=10){view.signal(slider.name,threshold);await view.runAsync();assertState(threshold,range);}
  }
  // Emptying the actual selection store models the configured clear gesture.
  // Delivery of pointer events remains a separate browser integration check.
  view.change(storeName,vega.changeset().remove(()=>true));view.signal(slider.name,130);await view.runAsync();assertState(130,null);
  for(const [id,label,key] of [['records','Monthly records and threshold filtering','records'],['category-colors','Category colors','colors'],['context','Emphasis and retained context','context'],['totals','Totals after both filters','totals'],['tooltip','Current total-sales tooltips','tooltip'],['persistence','Brush persistence and clearing','persistence']])add(id,label,flags[key],errors[key]);
})().catch(error=>add('runtime','Interactive chart execution',false,error.message)).finally(()=>{if(view)view.finalize();process.stdout.write(JSON.stringify({tests,runtime_cases:cases}));});
