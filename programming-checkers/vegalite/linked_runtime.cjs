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
  const update=marks.get(item.mark.name)?.encode?.update;
  const encoded=update?.[key]??update?.[key+'c'];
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
  collect(spec);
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
  const point=units.find(unit=>['point','circle','square'].includes(markType(unit)));
  const bar=units.find(unit=>markType(unit)==='bar');
  add('compiles','Your visualization runs without errors.',true,'');
  add('scatterplot','A scatterplot is displayed.',point,'Show a scatterplot of prices by month.');
  add('bars','A bar chart is displayed.',bar,'Show a bar chart of total sales by category.');
  if(!point||!bar)return;
  if(units.length!==2){add('views','Two charts',false,'Show just one scatterplot and one bar chart.');return;}
  // Discover source names instead of assuming the reference answer's names.
  // Unnamed units receive names solely to locate their compiled scene marks.
  point.name||='checker_monthly_scatter';bar.name||='checker_category_totals';
  const sliders=parameters.filter(p=>p.bind?.input==='range');
  const slider=sliders[0];
  const brushes=parameters.filter(p=>(typeof p.select==='string'?p.select:p.select?.type)==='interval');
  const brush=brushes.find(p=>same(p.select?.encodings||[],['x']))||brushes[0];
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
  if(pointGroup===barGroup){add('views','Two charts',false,'Display the two charts separately.');return;}
  const titlesFor=group=>panelTitles(sceneItems().find(item=>item.mark?.name===group?.name&&item.items));
  const scatterTitles=titlesFor(pointGroup),barTitles=titlesFor(barGroup);
  add('scatter-title','The scatterplot has a title.',scatterTitles.has('title'),'Give the scatterplot a title.');
  add('bar-title','The bar chart has a title.',barTitles.has('title'),'Give the bar chart a title.');
  add('scatter-axes','Both axes of the scatterplot have titles.',scatterTitles.has('x')&&scatterTitles.has('y'),'Give both axes of the scatterplot titles.');
  add('bar-axes','Both axes of the bar chart have titles.',barTitles.has('x')&&barTitles.has('y'),'Give both axes of the bar chart titles.');
  if(sliders.length!==1){add('slider','Minimum price slider',false,'Include one slider for the minimum price.');return;}
  add('slider-default','The minimum price slider starts at $120.',slider.value===120,'Start the slider at $120.');
  add('slider-min','The slider’s lowest price is $0.',slider.bind.min===0,'Set the lowest price to $0.');
  add('slider-max','The slider’s highest price is $250.',slider.bind.max===250,'Set the highest price to $250.');
  add('slider-step','The slider moves in $10 increments.',slider.bind.step===10,'Move the slider in $10 increments.');
  const failed=new Set();
  const sourceX=point.encoding?.x?.field;
  const storeName=brush&&`${brush.name}_store`;
  // A matching parameter name is insufficient: a brush declared on the bars
  // projects category, not month. Verify the compiler's actual source-view
  // scope and tuple fields before simulating selections. This also accepts
  // ancestor parameters with an explicit views target on the scatterplot.
  const tupleFields=brush&&pointGroup?.signals?.find(signal=>signal.name===`${brush.name}_tuple_fields`)?.value;
  const brushTargetsPoints=sourceX&&Array.isArray(tupleFields)&&tupleFields.length===1&&tupleFields[0].field===sourceX&&tupleFields[0].channel==='x'&&tupleFields[0].type==='R';
  add('brush-target','Dragging across the scatterplot selects a range of months.',brushTargetsPoints,'Let readers drag across the scatterplot to select months only.');
  if(!brushTargetsPoints)return;
  add('clear','Double-clicking the scatterplot clears the month selection.',brush.select.clear===undefined||brush.select.clear==='dblclick','Clear the month selection when the reader double-clicks the scatterplot.');
  const pointStates=new Set(),barStates=new Set();
  const unselectedPoints=new Map(),unselectedBars=new Map();
  function assertState(threshold,range,phase){
    const eligible=input.data.filter(row=>row.sales>=threshold);
    const monthOf=row=>Number(String(row.month).slice(5,7));
    const selected=eligible.filter(row=>!range||monthOf(row)>=range[0]&&monthOf(row)<=range[1]);
    const points=pointMarks(),bars=barMarks();
    // Compare each position against its own record. A wrong x value need
    // not mean the plotted price or price filter is also wrong.
    const records=points.map(item=>[item.datum.month,item.datum.sales,item.datum.category]);
    const expected=eligible.map(row=>[row.month,row.sales,row.category]);
    if(range){
      if(!same(records,unselectedPoints.get(threshold)))failed.add('context');
    }else{
      if(!same(records,expected))failed.add('point-filter');
      unselectedPoints.set(threshold,records);
    }
    if(!range&&phase==='slider')pointStates.add(normalize(records));
    const inside=[],outside=[];
    for(const item of points){
      if(channel(item,'x',marks)!==monthOf(item.datum))failed.add('month');
      if(channel(item,'y',marks)!==item.datum.sales)failed.add('price');
      const alpha=(item.opacity??1)*((item.fill&&item.fill!=='transparent')?(item.fillOpacity??1):(item.strokeOpacity??1));
      if(!(alpha>0&&visibleMark(item)&&(item.size??0)>0&&Number.isFinite(item.x)&&Number.isFinite(item.y)))failed.add('context');
      const month=channel(item,'x',marks);(!range||month>=range[0]&&month<=range[1]?inside:outside).push(alpha);
    }
    if(range&&inside.length&&outside.length&&!(Math.min(...inside)>Math.max(...outside)))failed.add('context');
    const palette=new Map();
    for(const item of points){const category=item.datum.category,color=item.fill&&item.fill!=='transparent'?item.fill:item.stroke;if(palette.has(category)&&palette.get(category)!==color)failed.add('category-colors');palette.set(category,color);}
    if(new Set(palette.values()).size!==palette.size)failed.add('category-colors');
    const totals=new Map();for(const row of selected)totals.set(row.category,(totals.get(row.category)||0)+row.sales);
    const observed=[];
    for(const item of bars){
      const x=channel(item,'x',marks),y=channel(item,'y',marks);
      const category=typeof x==='string'?x:y,total=typeof x==='number'?x:y;observed.push([category,total]);
      if(!(item.width>0&&item.height>0&&visibleMark(item)))failed.add('bars');
      if(!tooltipNumbers(item.tooltip).some(n=>Number.isFinite(n)&&Math.abs(n-total)<1e-6))failed.add('tooltip');
    }
    // Independently sum the raw records after both filters. These observations
    // reject mean, pre-brush aggregation, duplicate categories and stale bars.
    // Compare opening and clearing to the same slider setting without a
    // selection. A pricing error alone should not flag both gestures.
    if(!range&&phase==='slider'){
      barStates.add(normalize(observed));
      unselectedBars.set(threshold,observed);
    }
    if(!same(observed,[...totals])){
      if(!totals.size)failed.add('empty-bars');
      else if(range)failed.add('totals');
      else if(phase==='slider')failed.add('bar-filter');
      else if(phase==='cleared'&&!same(observed,unselectedBars.get(threshold)))failed.add('cleared-totals');
    }
    if(phase==='initial')openingBars=observed;
    if(!checkBrushPersistence(plain(view.data(storeName)),range).passed)failed.add('persistence');
    cases++;
  }
  let openingBars;
  assertState(slider.value,null,'initial');
  // All reachable slider values cover >= boundaries. The fractional brush
  // intentionally matches no months, which differs from having no brush.
  for(const range of [null,[2,4],[1,6],[3.2,3.8]]){
    const records=range?[{unit:point.name,fields:plain(tupleFields),values:[range]}]:[];
    view.change(storeName,vega.changeset().remove(()=>true).insert(records));await view.runAsync();
    for(let threshold=0;threshold<=250;threshold+=10){view.signal(slider.name,threshold);await view.runAsync();assertState(threshold,range,'slider');}
  }
  if(unselectedBars.has(slider.value)&&!same(openingBars,unselectedBars.get(slider.value)))failed.add('initial-totals');
  // Emptying the actual selection store models the configured clear gesture.
  // Delivery of pointer events remains a separate browser integration check.
  view.change(storeName,vega.changeset().remove(()=>true));view.signal(slider.name,130);await view.runAsync();assertState(130,null,'cleared');
  if(pointStates.size<2)failed.add('update-points');
  if(barStates.size<2)failed.add('update-bars');
  if(failed.has('bars'))Object.assign(tests.find(test=>test.id==='bars'),{passed:false,message:'Make every bar visible.'});
  for(const [id,label,message] of [
    ['month','The scatterplot shows the correct month for each item.','Use the month number for each item.'],
    ['price','The scatterplot shows the correct price for each item.','Show each item’s price from the sales data.'],
    ['category-colors','Different categories have different colors.','Use a different color for each category.'],
    ['point-filter','The scatterplot shows items at or above the minimum price.','Show all items priced at or above the minimum and hide those below it.'],
    ['bar-filter','The bars include only items at or above the minimum price.','Add up only items priced at or above the minimum.'],
    ['context','Points outside the selected months stay visible but faded.','Fade the points outside the selected months while keeping them visible.'],
    ['totals','Each bar shows the category total for the selected months.','Add up sales for each category within the selected months.'],
    ['tooltip','Hovering over each bar shows the correct total.','Show the current total when the reader points to a bar.'],
    ['initial-totals','The bars initially show totals for all months.','Include all months before the reader selects a range.'],
    ['cleared-totals','Clearing the selection restores totals for all months.','After clearing, include all months that meet the minimum price.'],
    ['update-points','Changing the minimum price updates the scatterplot.','Update the scatterplot when the reader changes the minimum price.'],
    ['update-bars','Changing the minimum price updates the bars.','Update the bars when the reader changes the minimum price.'],
    ['persistence','Changing the minimum price keeps the selected months.','Keep the selected months when the minimum price changes.'],
    ['empty-bars','No bars appear when no items match.','Remove the bars when no items match.'],
  ])add(id,label,!failed.has(id),message);
})().catch(error=>add('runtime','Interactive chart execution',false,error.message)).finally(()=>{if(view)view.finalize();process.stdout.write(JSON.stringify({tests,runtime_cases:cases}));});
