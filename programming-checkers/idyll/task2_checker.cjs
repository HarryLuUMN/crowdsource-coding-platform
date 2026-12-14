const {createModel, kind, sameRows, empty, test} = require('../shared/idyll_model.cjs');

const CATEGORIES = ['Books', 'Games', 'Music'];
const STAGES = ['Overview', 'Focus', 'Threshold'];
const number = item => {
  const rendered = String(item.rendered).replace(/[$,]/g, '').trim();
  return rendered ? Number(rendered) : NaN;
};

// The shared model interprets compiled AST expressions with a bounded evaluator;
// this unit never evals participant JavaScript or relies on answer variable names.
function check(ast, data) {
  try {
    const model = createModel(ast, data);
    const defaults = model.state({});
    const ofKind = name => model.nodes.filter(item => kind(item.node) === name);
    const scrollers = ofKind('scroller');
    const steps = ofKind('step');
    const pinned = ofKind('pinned');
    const charts = ofKind('chart');
    const binding = node => node?.properties?.value?.type === 'variable' && model.mutable.has(node.properties.value.value) ? node.properties.value.value : null;
    const scroll = scrollers[0]?.node;
    const stepProperty = scroll?.properties?.step;
    const stepVar = stepProperty?.type === 'variable' && model.mutable.has(stepProperty.value) ? stepProperty.value : null;
    const belongsTo = (item, ancestor) => item?.ancestors.includes(ancestor);
    const layoutOK = scrollers.length === 1 && pinned.length === 1 && steps.length === 3 && charts.length === 1 && stepVar && defaults.read(stepProperty).value === 0 && belongsTo(pinned[0], scroll) && steps.every(item => belongsTo(item, scroll) && !belongsTo(item, pinned[0].node)) && steps.map(item => defaults.read(item.node.properties.index).value).sort().join(',') === '0,1,2' && belongsTo(charts[0], pinned[0].node);
    const controls = defaults.visible.filter(item => ['select', 'range'].includes(item.name));
    const selects = controls.filter(item => item.name === 'select');
    const ranges = controls.filter(item => item.name === 'range');
    const categoryVar = binding(selects[0]?.node);
    const thresholdVar = binding(ranges[0]?.node);
    const options = (selects[0]?.props.options || []).map(value => typeof value === 'string' ? value : value?.value);
    const controlsOK = controls.length === 2 && selects.length === 1 && ranges.length === 1 && options.length === 3 && [...options].sort().join(',') === [...CATEGORIES].sort().join(',') && categoryVar && thresholdVar && new Set([categoryVar, thresholdVar, stepVar]).size === 3 && controls.every(item => !item.props.disabled && belongsTo(item, pinned[0]?.node)) && selects[0].props.value === 'Books' && ranges[0].props.value === 150 && ranges[0].props.min === 0 && ranges[0].props.max === 500 && ranges[0].props.step === 10;
    const tests = [
      test('layout', 'Three article stages and one shared pinned chart', layoutOK, 'Use one bound Scroller starting at 0, Step indices 0–2, and one Pinned region containing the shared chart.'),
      test('controls', 'Independent category and threshold controls', controlsOK, 'Place an enabled Books/Games/Music Select and a 0–500 Range (step 10) in Pinned, starting at Books and 150 with distinct mutable bindings.'),
    ];
    if (!layoutOK || !controlsOK) return tests;

    const mutableDeclarations = [];
    const collectDeclarations = node => {
      if (node.type === 'var') mutableDeclarations.push(node);
      for (const child of node.children || []) collectDeclarations(child);
    };
    collectDeclarations(ast);
    // Mutable initial values are not live data formulas in the browser. Require
    // derived/inline calculations when any interactive input is a dependency.
    const initializersOK = mutableDeclarations.every(node => {
      const dependencies = defaults.read(node.properties?.value).accessed;
      return ![stepVar, categoryVar, thresholdVar].some(name => dependencies.has(name));
    });
    tests.push(test('reactive-declarations', 'Live calculations use reactive expressions', initializersOK, 'Use derived or inline calculations for values depending on scrolling or controls; var declares only their initial state.'));
    if (!initializersOK) return tests;

    // Discover semantic readouts by their behavior over every state. Roles such
    // as stage/count/total are optional metadata, not hidden grading requirements.
    let stageOK = true;
    const summaryStates = [];
    const countCandidates = new Set(ofKind('display').map(item => item.node.id));
    const totalCandidates = new Set(countCandidates);
    const nonThresholdDisplays = new Set();
    let chartOK = true;
    let stateOK = true;
    let emptyOK = true;
    // Sweep all slider ticks, including values equal to real sales. Revisiting
    // Focus and Overview models backward navigation with selections unchanged.
    for (const category of CATEGORIES) for (let threshold = 0; threshold <= 500; threshold += 10) for (const stage of [0, 1, 2, 1, 0]) {
      const shown = model.state({[categoryVar]:category, [thresholdVar]:threshold, [stepVar]:stage});
      const eligible = stage === 0 ? data : data.filter(row => row.category === category);
      // Strict > is intentional: a sale equal to the threshold is not highlighted.
      const highlighted = stage === 2 ? eligible.filter(row => row.sales > threshold) : [];
      const total = highlighted.reduce((sum, row) => sum + row.sales, 0);
      const currentCharts = shown.visible.filter(item => item.name === 'chart');
      const currentControls = shown.visible.filter(item => ['select', 'range'].includes(item.name));
      const chart = currentCharts[0];
      chartOK &&= currentCharts.length === 1 && belongsTo(chart, pinned[0].node) && chart.props.type === 'line' && (chart.props.x ?? 'month') === 'month' && (chart.props.y ?? 'sales') === 'sales' && (chart.props.color ?? 'category') === 'category' && sameRows(chart.props.data, eligible) && sameRows(chart.props.highlight ?? [], highlighted) && empty(chart.props.reference) && !chart.props.focus && chart.dependencies.data?.has('sales');
      const currentSteps = shown.visible.filter(item => item.name === 'step');
      stateOK &&= shown.visible.filter(item => item.name === 'scroller').length === 1 && shown.visible.filter(item => item.name === 'pinned').length === 1 && currentSteps.length === 3 && currentSteps.map(item => item.props.index).sort().join(',') === '0,1,2' && currentSteps.every(item => belongsTo(item, scroll)) && currentControls.length === 2 && currentControls.every(item => !item.props.disabled && belongsTo(item, pinned[0].node)) && currentControls.find(item => item.name === 'select')?.props.value === category && currentControls.find(item => item.name === 'range')?.props.value === threshold && shown.read(stepProperty).value === stage;
      const displays = shown.visible.filter(item => item.name === 'display' && belongsTo(item, pinned[0].node));
      // The current stage may be a derived string or a literal in one of three
      // conditional branches. Grade visible behavior rather than source shape.
      const stageReadouts = displays.filter(item => STAGES.includes(item.rendered));
      stageOK &&= stageReadouts.length === 1 && stageReadouts[0].rendered === STAGES[stage];
      if (stage === 2) {
        const dataDriven = item => {
          const dependencies = new Set(item.dependencies.value || item.dependencies.var);
          for (const ancestor of item.ancestors) {
            const condition = kind(ancestor) === 'conditional' ? ancestor.properties?.if : kind(ancestor) === 'switch' ? ancestor.properties?.value : null;
            if (condition) shown.read(condition).accessed.forEach(name => dependencies.add(name));
          }
          return dependencies.has('sales');
        };
        // A literal zero is allowed in a data-dependent empty branch. Blank
        // text is never a numeric zero, and count/total need distinct readouts.
        const matches = expected => new Set(displays.filter(item => dataDriven(item) && Number.isFinite(number(item)) && Math.abs(number(item) - expected) < 0.011).map(item => item.node.id));
        const countMatches = matches(highlighted.length);
        const totalMatches = matches(total);
        // Hidden branch readouts remain eligible. A visible readout that is
        // wrong in any state cannot masquerade as a summary in another state.
        for (const item of displays) {
          if (!countMatches.has(item.node.id)) countCandidates.delete(item.node.id);
          if (!totalMatches.has(item.node.id)) totalCandidates.delete(item.node.id);
        }
        summaryStates.push({count:countMatches, total:totalMatches});
      } else displays.forEach(item => nonThresholdDisplays.add(item.node.id));
      const messages = shown.text.replace(/\s+/g, ' ').match(/No sales exceed the threshold\./g) || [];
      emptyOK &&= messages.length === (stage === 2 && highlighted.length === 0 ? 1 : 0);
    }
    const summariesOK = summaryStates.every(({count, total}) => [...count].some(countId => countCandidates.has(countId) && !nonThresholdDisplays.has(countId) && [...total].some(totalId => totalCandidates.has(totalId) && totalId !== countId && !nonThresholdDisplays.has(totalId))));
    tests.push(test('chart-stages', 'Correct data and strict-threshold highlights in all three stages', chartOK, 'Overview shows every record; Focus and Threshold keep all selected-category records, and only Threshold highlights sales strictly above the slider.'));
    tests.push(test('stage-name', 'Current stage name follows scrolling', stageOK, 'Show Overview, Focus, or Threshold from the current bound step.'));
    tests.push(test('highlight-summary', 'Threshold-only highlighted count and sales total', summariesOK, 'Show distinct reactive count and total readouts in Threshold only, with 0 and 0 when no records qualify.'));
    tests.push(test('empty-message', 'One empty-highlight message, only when needed', emptyOK, 'Show No sales exceed the threshold. exactly once in Threshold when no records exceed the threshold.'));
    tests.push(test('state-preservation', 'Controls remain independent across forward and backward stages', stateOK, 'Keep both controls available and preserve the current category, threshold, and step as other inputs change.'));
    return tests;
  } catch (error) {
    return [test('program', 'Safe, evaluable scroll story', false, error.message)];
  }
}

module.exports = {check};
