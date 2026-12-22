const {createModel, kind, sameRows, empty, test} = require('../shared/idyll_model.cjs');

const CATEGORIES = ['Books', 'Games', 'Music'];
const STAGES = ['Overview', 'Focus', 'Average', 'Threshold'];

function check(ast, data) {
  const {state, mutable, nodes} = createModel(ast, data);
  const defaults = state({});
  const controls = defaults.visible.filter(item => item.name === 'select' || item.name === 'range');
  const select = controls.filter(item => item.name === 'select');
  const range = controls.filter(item => item.name === 'range');
  const binding = item => item?.node.properties?.value?.type === 'variable' && mutable.has(item.node.properties.value.value) ? item.node.properties.value.value : null;
  const optionValues = item => Array.isArray(item.props.options) ? item.props.options.map(option => typeof option === 'string' ? option : option?.value) : [];
  const expectedOptions = CATEGORIES;
  const exactOptions = select.length === 1 && JSON.stringify(optionValues(select[0])) === JSON.stringify(expectedOptions);
  const categoryVar = binding(select[0]);
  const thresholdVar = binding(range[0]);
  const enabled = item => item && !item.props.disabled && !item.props.multiple;
  const controlOK = controls.length === 2 && exactOptions && categoryVar && thresholdVar && categoryVar !== thresholdVar && enabled(select[0]) && enabled(range[0]) && range[0].props.min === 0 && range[0].props.max === 500 && range[0].props.step === 10 && select[0].props.value === 'Books' && range[0].props.value === 150;
  const staticCharts = nodes.filter(item => kind(item.node) === 'chart');
  const staticScrollers = nodes.filter(item => kind(item.node) === 'scroller');
  const staticPinned = nodes.filter(item => kind(item.node) === 'pinned');
  const chart = defaults.visible.find(item => item.name === 'chart');
  const chartShape = staticCharts.length === 1 && chart && chart.props.type === 'line' && chart.props.x === 'month' && chart.props.y === 'sales' && chart.props.color === 'category';
  const scroller = staticScrollers[0];
  const pinned = staticPinned[0];
  const stageProp = scroller?.node.properties?.step;
  const stageVar = stageProp?.type === 'variable' && mutable.has(stageProp.value) ? stageProp.value : null;
  const steps = nodes.filter(item => kind(item.node) === 'step');
  const declaredStepIndexes = steps.map(item => item.node.properties?.index?.value);
  const directChildren = scroller?.node.children || [];
  const directStoryChildren = directChildren.filter(node => node.type === 'component' && ['step', 'pinned'].includes(kind(node)));
  const topologyOK = staticScrollers.length === 1 && staticPinned.length === 1 && stageVar && stageVar !== categoryVar && stageVar !== thresholdVar && defaults.read({type:'variable',value:stageVar}).value === 0 && pinned.ancestors.at(-1) === scroller.node && directStoryChildren.length === 5 && steps.length === 4 && JSON.stringify(declaredStepIndexes) === '[0,1,2,3]' && steps.every(item => item.ancestors.at(-1) === scroller.node && !item.ancestors.includes(pinned.node)) && chartShape && chart.ancestors.includes(pinned.node) && controls.every(item => item.ancestors.includes(pinned.node));
  const scaffoldOK = topologyOK && controlOK;
  const tests = [test('scaffold', 'Provided scroll-story scaffold', scaffoldOK, 'Retain the supplied enabled category Select (Books, Games, Music; initially Books), threshold Range (0–500, step 10; initially 150), and Scroller bound to a distinct variable initially 0. Keep four direct Step sections indexed 0–3 and one direct Pinned region containing the controls and line Chart (month, sales, category).')];
  if (!scaffoldOK) return tests;
  const months = [...new Set(data.map(row => row.month))].sort();
  const averages = months.map(month => ({month, sales: data.filter(row => row.month === month).reduce((total,row) => total + row.sales, 0) / data.filter(row => row.month === month).length}));
  let stageValid = true;
  const valid = [true, true, true, true];
  const details = [
    'Overview must show all sales records without category focus, a reference line, or highlights.',
    'Focus must keep all sales records visible and focus the currently selected category, without a reference line or highlights.',
    'Average must show only the selected category and a monthly reference mean computed across all categories, with no highlights.',
    'Threshold must show only the selected category and highlight exactly its records with sales strictly greater than the threshold, with no reference line.',
  ];
  const thresholds = [...new Set([0,150,500,...data.flatMap(row => [row.sales - 1,row.sales,row.sales + 1])])].filter(value => value >= 0 && value <= 500);
  const stages = [0,1,2,3,2,1,0];
  for (const category of CATEGORIES) for (const threshold of thresholds) for (const stage of stages) {
    try {
      const shown = state({[categoryVar]:category,[thresholdVar]:threshold,[stageVar]:stage});
      const charts = shown.visible.filter(item => item.name === 'chart');
      const display = shown.visible.filter(item => item.name === 'display' && item.props.role === 'stage');
      const currentControls = shown.visible.filter(item => item.name === 'select' || item.name === 'range');
      const current = charts[0];
      stageValid &&= display.length === 1 && display[0].rendered === STAGES[stage] && display[0].ancestors.includes(pinned.node) && display[0].dependencies.value?.has(stageVar);
      let correct = charts.length === 1 && currentControls.length === 2 && currentControls.every(enabled) && currentControls.find(item => item.name === 'select')?.props.value === category && currentControls.find(item => item.name === 'range')?.props.value === threshold && current?.props.type === 'line' && current.props.x === 'month' && current.props.y === 'sales' && current.props.color === 'category' && current.ancestors.includes(pinned.node) && current.dependencies.data?.has('sales');
      if (current) {
        const selected = data.filter(row => row.category === category);
        correct &&= sameRows(current.props.data, stage <= 1 ? data : selected);
        correct &&= stage === 1 ? current.props.focus === category : current.props.focus === undefined || current.props.focus === '' || stage >= 2 && current.props.focus === category;
        if (stage === 2) {
          const reference = current.props.reference;
          correct &&= Array.isArray(reference) && reference.length === averages.length && averages.every(expected => reference.filter(row => row?.month === expected.month && Number.isFinite(row.sales) && Math.abs(row.sales - expected.sales) < 0.000001).length === 1) && current.dependencies.reference?.has('sales');
        } else correct &&= empty(current.props.reference);
        correct &&= stage === 3 ? sameRows(current.props.highlight, selected.filter(row => row.sales > threshold)) : empty(current.props.highlight);
      }
      valid[stage] &&= Boolean(correct);
    } catch (error) {
      stageValid = false;
      valid[stage] = false;
      details[stage] = error.message;
    }
  }
  tests.push(test('stage-display', 'Reactive stage name in the pinned region', stageValid, 'Bind the pinned Display role:"stage" to the current step: Overview, Focus, Average, Threshold for steps 0, 1, 2, 3, including when scrolling back.'));
  const ids = ['overview', 'focus', 'average', 'threshold'];
  const labels = ['Overview: all sales records', 'Focus: selected category with all records', 'Average: selected category and monthly means', 'Threshold: selected category and strict-threshold highlights'];
  for (let stage = 0; stage < STAGES.length; stage++) tests.push(test(ids[stage], labels[stage], valid[stage], details[stage]));
  return tests;
}

module.exports = {check};
