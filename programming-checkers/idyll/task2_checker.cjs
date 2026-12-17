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
    const heading = node => node.type === 'textnode' ? node.value : (node.children || []).map(heading).join('');
    const hasSection = (node, i) => (node.children || []).some(child => /^h[1-6]$/.test(kind(child)) &&
      heading(child).trim().replace(/^\d+\s*\.\s*/, '').toLowerCase() === STAGES[i].toLowerCase());
    const layoutOK = scrollers.length === 1 && steps.length === 3 && stepVar && defaults.read(stepProperty).value === 0 &&
      steps.every((item, i) => belongsTo(item, scroll) && !belongsTo(item, pinned[0]?.node) &&
        defaults.read(item.node.properties.index).value === i && hasSection(item.node, i));
    const selects = defaults.visible.filter(item => item.name === 'select');
    const ranges = defaults.visible.filter(item => item.name === 'range');
    const categoryVar = binding(selects[0]?.node);
    const thresholdVar = binding(ranges[0]?.node);
    const categoriesOK = item => {
      const options = item?.props.options || [];
      const values = options.map(option => typeof option === 'string' ? option : option.value);
      return values.length === 3 && CATEGORIES.every(name => values.includes(name)) &&
        options.every(option => typeof option === 'string' || (option.label ?? option.value) === option.value);
    };
    const slider = ranges[0]?.props;
    const tests = [
      test('program', 'Your article runs without errors.', true),
      test('layout', 'The article shows Overview, Focus, and Threshold in order.', layoutOK,
        'Use the supplied headings and scroll from Overview to Focus to Threshold, starting at Overview.'),
    ];
    const pinnedOK = pinned.length === 1 && belongsTo(pinned[0], scroll);
    const chartPinned = pinnedOK && charts.length === 1 && belongsTo(charts[0], pinned[0].node);
    const controlsPinned = pinnedOK && selects.length === 1 && ranges.length === 1 &&
      [...selects, ...ranges].every(item => belongsTo(item, pinned[0].node) && !item.props.disabled);
    const validBindings = categoryVar && thresholdVar && stepVar && new Set([categoryVar, thresholdVar, stepVar]).size === 3;
    if (!chartPinned || !controlsPinned || !validBindings || !layoutOK) {
      tests.push(test('pinned-chart', 'The chart stays visible on the right.', chartPinned, 'Keep one chart on the right as readers scroll.'));
      tests.push(test('controls', 'Both controls stay visible as readers scroll.', controlsPinned, 'Keep both working controls next to the chart as readers scroll.'));
      if (controlsPinned && !validBindings && stepVar) tests.push(test('keep-target', 'Changing the category keeps the selected sales target.', false, 'Let readers change the category and sales target independently of each other and the current section.'));
      return tests;
    }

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
    if (!initializersOK) return [test('program', 'Your article runs without errors.', false, 'Make the article update as readers scroll or change a setting instead of calculating the results only when the article opens.')];

    // Each failure tracks one observation over all settings. The stage order
    // simulates both scrolling directions without resetting either selection.
    const failed = new Set();
    const verify = (id, passed) => { if (!passed) failed.add(id); };
    const add = (id, label, message) => tests.push(test(id, label, !failed.has(id), message));
    const summaryStates = [];
    const countCandidates = new Set(ofKind('display').map(item => item.node.id));
    const totalCandidates = new Set(countCandidates);
    const nonThresholdDisplays = new Set();
    const zeroCountCandidates = new Set(countCandidates);
    const zeroTotalCandidates = new Set(totalCandidates);
    const previousCategory = new Map();
    const previousTarget = new Map();
    verify('default-category', selects[0].props.value === 'Books');
    verify('default-target', slider.value === 150);
    for (const category of CATEGORIES) for (let threshold = 0; threshold <= 500; threshold += 10) {
      const selected = data.filter(row => row.category === category);
      let previousStage;
      for (const [index, stage] of [0, 1, 2, 1, 0].entries()) {
        const shown = model.state({[categoryVar]:category, [thresholdVar]:threshold, [stepVar]:stage});
        const eligible = stage === 0 ? data : selected;
        const highlighted = stage === 2 ? selected.filter(row => row.sales > threshold) : [];
        const total = highlighted.reduce((sum, row) => sum + row.sales, 0);
        const visible = name => shown.visible.filter(item => item.name === name);
        const [chart] = visible('chart');
        const [select] = visible('select');
        const [range] = visible('range');
        const currentSteps = visible('step');
        const currentStage = shown.read(stepProperty).value === stage;
        verify('layout', visible('scroller').length === 1 && currentSteps.length === 3 &&
          currentSteps.every((item, i) => item.props.index === i && belongsTo(item, scroll)));
        verify('pinned-chart', visible('pinned').length === 1 && chart && belongsTo(chart, pinned[0].node));
        verify('controls', visible('select').length === 1 && visible('range').length === 1 &&
          [select, range].every(item => !item.props.disabled && belongsTo(item, pinned[0].node)));
        verify('categories', categoriesOK(select) && binding(select?.node) === categoryVar);
        verify('keep-target', range?.props.value === threshold);
        verify('min-target', range?.props.min === 0);
        verify('max-target', range?.props.max === 500);
        verify('target-step', range?.props.step === 10);
        verify('keep-category', select?.props.value === category);
        verify('scroll-category', select?.props.value === category && binding(select?.node) === categoryVar);
        verify('scroll-target', range?.props.value === threshold && binding(range?.node) === thresholdVar);

        const props = chart?.props || {};
        const rows = props.data || [];
        const marks = props.highlight || [];
        verify('monthly-sales', props.type === 'line' && (props.x ?? 'month') === 'month' && (props.y ?? 'sales') === 'sales' &&
          chart.dependencies.data?.has('sales') && empty(props.reference));
        verify('colors', chart && (props.color ?? 'category') === 'category' && !props.focus);
        const matches = sameRows(rows, eligible);
        if (stage === 0) {
          verify('overview-categories', CATEGORIES.every(name => rows.some(row => row.category === name)));
          verify('overview-months', matches);
          verify('overview-highlights', !marks.length);
        } else {
          const prefix = stage === 1 ? 'focus' : 'threshold';
          verify(prefix + '-category', rows.length && rows.every(row => row.category === category));
          verify(prefix + '-months', sameRows(rows.filter(row => row.category === category), selected));
          if (stage === 1) verify('focus-highlights', !marks.length);
          else {
            verify('above-target', sameRows(marks.filter(row => row.sales > threshold), highlighted));
            verify('chart-stages', !marks.some(row => row.sales === threshold));
            verify('below-target', !marks.some(row => row.sales < threshold));
          }
        }
        // Detect a view that never responds independently of wrong numbers.
        if (index > 0 && chart && previousStage) {
          const changed = !sameRows(previousStage.rows, rows) || !sameRows(previousStage.marks, marks);
          if (stage === 0 || previousStage.stage === 0 || selected.some(row => row.sales > threshold)) {
            verify(index <= 2 ? 'scroll-forward' : 'scroll-back', currentStage && changed);
          }
        }
        previousStage = {stage, rows, marks};
        if (index < 3 && chart) {
          const key = stage + '-' + threshold;
          const lastRows = previousCategory.get(key);
          if (lastRows) verify('change-category', currentStage && (stage === 0) === sameRows(lastRows, rows));
          previousCategory.set(key, rows);
          if (stage === 2) {
            // Moving from the lowest to the highest target must change highlights.
            if (threshold === 0) previousTarget.set(category, marks);
            if (threshold === 500 && previousTarget.has(category)) verify('change-target', currentStage && !sameRows(previousTarget.get(category), marks));
          }
        }
        const displays = shown.visible.filter(item => item.name === 'display' && belongsTo(item, pinned[0].node));
        // The current stage may be a derived string or a literal in one of three
        // conditional branches. Grade visible behavior rather than source shape.
        const stageReadouts = displays.filter(item => STAGES.includes(item.rendered));
        verify('stage-name', stageReadouts.length === 1 && stageReadouts[0].rendered === STAGES[stage]);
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
          // An incorrect highlight rule already has its own feedback. Test
          // summaries only for selections where the intended marks are present.
          if (!sameRows(marks, highlighted)) continue;
          for (const item of displays) {
            if (!countMatches.has(item.node.id)) (highlighted.length ? countCandidates : zeroCountCandidates).delete(item.node.id);
            if (!totalMatches.has(item.node.id)) (highlighted.length ? totalCandidates : zeroTotalCandidates).delete(item.node.id);
          }
          summaryStates.push({count:countMatches, total:totalMatches, zero: !highlighted.length});
        } else displays.forEach(item => nonThresholdDisplays.add(item.node.id));
        const messages = shown.text.replace(/\s+/g, ' ').match(/No sales exceed the threshold\./g) || [];
        if (stage !== 2) verify('threshold-message', !messages.length);
        else if (highlighted.length) verify('hide-message', !messages.length);
        else verify('empty-message', messages.length === 1);
      }
    }
    const hasCandidate = (ids, candidates) => [...ids].some(id => candidates.has(id));
    const onlyThreshold = (ids, candidates) => [...ids].some(id => candidates.has(id) && !nonThresholdDisplays.has(id));
    for (const {count, total, zero} of summaryStates) {
      const counts = zero ? zeroCountCandidates : countCandidates;
      const totals = zero ? zeroTotalCandidates : totalCandidates;
      const countOK = hasCandidate(count, counts);
      const totalOK = hasCandidate(total, totals);
      if (zero) {
        const zeroCounts = [...count].filter(id => counts.has(id) && !nonThresholdDisplays.has(id));
        if (zeroCounts.length < 2) {
          verify('zero-count', zeroCounts.some(id => countCandidates.has(id)));
          verify('zero-total', zeroCounts.some(id => totalCandidates.has(id) && !countCandidates.has(id)));
        }
      } else {
        verify('highlight-count', countOK);
        verify('highlight-summary', totalOK);
      }
      if (countOK) verify('threshold-count', onlyThreshold(count, counts));
      if (totalOK) verify('threshold-total', onlyThreshold(total, totals));
    }
    if (failed.has('layout')) tests[1] = test('layout', tests[1].label, false, 'Keep Overview, Focus, and Threshold in that order for every selection.');
    add('pinned-chart', 'The chart stays visible on the right.', 'Keep the chart on the right as readers scroll.');
    add('controls', 'Both controls stay visible as readers scroll.', 'Keep both controls available next to the chart as readers scroll.');
    add('monthly-sales', 'The chart shows sales over time.', 'Use a line chart to show monthly sales from sales-data.json.');
    add('colors', 'Different categories appear in different colors.', 'Give each category a different color without fading any of them.');
    add('stage-name', 'The current section’s name is displayed correctly.', 'Show the name of the current section next to the chart.');
    add('categories', 'Readers can choose between Books, Games, and Music.', 'Let readers choose Books, Games, or Music.');
    add('default-category', 'Books is selected when the article opens.', 'Start with Books selected.');
    add('keep-target', 'Changing the category keeps the selected sales target.', 'Keep the selected sales target when the category changes.');
    add('default-target', 'The slider starts at $150.', 'Start the slider at $150.');
    add('min-target', 'The minimum sales target is $0.', 'Set the lowest sales target to $0.');
    add('max-target', 'The maximum sales target is $500.', 'Set the highest sales target to $500.');
    add('target-step', 'The slider moves in $10 increments.', 'Make the slider move in steps of $10.');
    add('keep-category', 'Changing the sales target keeps the selected category.', 'Keep the selected category when the sales target changes.');
    add('overview-categories', 'Overview shows all three categories.', 'Show Books, Games, and Music together in Overview.');
    add('overview-months', 'Overview shows all six months for each category.', 'Show all six months of sales for each category in Overview.');
    add('overview-highlights', 'No months are highlighted in Overview.', 'Remove all highlights from Overview.');
    add('focus-category', 'Focus shows only the selected category.', 'Show only the selected category in Focus.');
    add('focus-months', 'Focus shows all six months of sales.', 'Keep all six months of sales visible in Focus.');
    add('focus-highlights', 'No months are highlighted in Focus.', 'Remove all highlights from Focus.');
    add('threshold-category', 'Threshold shows only the selected category.', 'Show only the selected category in Threshold.');
    add('threshold-months', 'Threshold shows all six months of sales.', 'Keep all six months of sales visible in Threshold, even those below the target.');
    add('above-target', 'Threshold highlights every month above the target.', 'Highlight every month above the target for the chosen category in Threshold.');
    add('chart-stages', 'Months with sales equal to the target are not highlighted.', 'Remove highlights from months that exactly match the sales target.');
    add('below-target', 'Months with sales below the target are not highlighted.', 'Remove highlights from months below the sales target.');
    add('highlight-count', 'The number of highlighted months is correct.', 'Show how many months exceeded the target.');
    add('highlight-summary', 'The combined sales of highlighted months are correct.', 'Add up sales for the months that exceeded the target.');
    add('zero-count', 'The count is zero when no months exceed the target.', 'Show a count of 0 when no months exceed the target.');
    add('zero-total', 'The total is $0 when no months exceed the target.', 'Show a total of $0 when no months exceed the target.');
    add('empty-message', 'The message appears once when no months exceed the target.', 'When no months exceed the target, show “No sales exceed the threshold.” exactly once.');
    add('hide-message', 'The message disappears when a month exceeds the target.', 'Hide “No sales exceed the threshold.” when any month exceeds the target.');
    add('threshold-count', 'The highlighted count appears only in Threshold.', 'Show the number of highlighted months only in Threshold.');
    add('threshold-total', 'The combined sales total appears only in Threshold.', 'Show the combined sales of highlighted months only in Threshold.');
    add('threshold-message', 'The message appears only in Threshold.', 'Show “No sales exceed the threshold.” only in Threshold.');
    add('scroll-forward', 'Scrolling forward updates the chart for the current section.', 'Update the chart as readers scroll to the next section.');
    add('scroll-back', 'Scrolling backward updates the chart for the current section.', 'Restore the matching chart as readers scroll back to a previous section.');
    add('scroll-category', 'Scrolling keeps the selected category.', 'Keep the selected category as readers scroll.');
    add('scroll-target', 'Scrolling keeps the sales target.', 'Keep the selected target as readers scroll.');
    add('change-category', 'Changing the category updates the chart in the current section.', 'Update the chart for the selected category without changing sections.');
    add('change-target', 'Changing the sales target updates highlights in the current section.', 'Update the highlights when the target changes without changing sections.');
    return tests;
  } catch (error) {
    const message = /dataset|Unknown variable: sales/.test(error.message)
      ? 'Load the supplied sales-data.json file for the chart.'
      : 'Check that your article runs in all three sections for every category and sales target.';
    return [test('program', 'Your article runs without errors.', false, message)];
  }
}

module.exports = {check};
