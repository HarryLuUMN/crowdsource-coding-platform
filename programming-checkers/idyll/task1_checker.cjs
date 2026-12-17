const {createScalarModel} = require('../shared/idyll_scalar_model.cjs');
const formatNumber = require('d3-format').format;

const kind = node => String(node.name || '').toLowerCase().replace(/-/g, '');
const test = (id, label, passed, message) => ({id, label, passed: Boolean(passed), message: passed ? 'Requirement satisfied.' : message});

// The unit accepts a compiled Idyll AST, not executable participant JavaScript.
// The scalar model interprets only its bounded arithmetic/conditional subset.
function check(ast, data) {
  try {
    const model = createScalarModel(ast);
    const sections = new Map();
    const displays = [];
    const declarations = [];
    const ancestors = new Map();
    let heading = '';
    let nodes = 0;
    const text = node => node.type === 'textnode' ? node.value : (node.children || []).map(text).join(' ');
    const inspect = (node, depth = 0, parents = []) => {
      if (!node || typeof node !== 'object' || ++nodes > 3000 || depth > 60) throw Error('Program structure exceeds the supported limit.');
      for (const key of Object.keys(node.properties || {})) {
        if (['style', 'class', 'classname', 'hidden', 'inert', 'aria-hidden', 'dangerouslysetinnerhtml'].includes(key.toLowerCase()) || /^on/i.test(key)) throw Error('Use visible, unstyled built-in components without event handlers.');
      }
      if (/^h[12]$/.test(kind(node))) heading = text(node).trim().toLowerCase();
      sections.set(node.id, heading);
      ancestors.set(node.id, parents);
      if (node.type === 'var') declarations.push(node);
      if (['display', 'dynamic'].includes(kind(node))) displays.push(node);
      for (const child of node.children || []) inspect(child, depth + 1, [...parents, node]);
    };
    inspect(ast);

    const tests = [test('program', 'Your article runs without errors.', true)];
    const binding = control => control?.properties?.value?.type === 'variable' && model.mutable.has(control.properties.value.value) ? control.properties.value.value : null;
    const sliders = model.controls.filter(control => kind(control) === 'range');
    const prop = (control, key, state = {}) => model.evaluate(control?.properties?.[key], state);
    // Match by bounds first so a misplaced slider gets a placement error.
    const findSlider = (min, max, section) =>
      sliders.find(node => prop(node, 'min') === min && prop(node, 'max') === max) ||
      sliders.find(node => sections.get(node.id) === section);
    const quantitySlider = findSlider(0, 10, 'choose your quantity');
    const priceSlider = findSlider(1, 20, 'set the unit price');
    function checkSlider(node, id, name, section, min, max, start, currency) {
      tests.push(test(id === 'quantity' ? 'controls' : 'price-placement', `The ${name} slider appears under “${section}.”`,
        node && sections.get(node.id) === section.toLowerCase() && !prop(node, 'disabled') && binding(node),
        `Add a working ${name} slider under “${section}.”`));
      if (!node) return;
      const checkValue = (key, target, label, message) => {
        const value = prop(node, key);
        tests.push(test(`${id}-${key}`, label, value === target || (key === 'step' && value === undefined), message));
      };
      checkValue('value', start, `The ${name} slider starts at ${currency}${start}.`, `Start the ${name} slider at ${currency}${start}.`);
      checkValue('min', min, `The minimum ${name} is ${currency}${min}.`, `Set the minimum ${name} to ${currency}${min}.`);
      checkValue('max', max, `The maximum ${name} is ${currency}${max}.`, `Set the maximum ${name} to ${currency}${max}.`);
      checkValue('step', 1, `The ${name} slider moves in steps of ${currency}1.`, `Make the ${name} slider move in steps of ${currency}1.`);
    }
    checkSlider(quantitySlider, 'quantity', 'quantity', 'Choose Your Quantity', 0, 10, 0, '');
    checkSlider(priceSlider, 'price', 'price', 'Set the Unit Price', 1, 20, 5, '$');
    const quantityVar = binding(quantitySlider);
    const priceVar = binding(priceSlider);
    if (!quantityVar || !priceVar) return tests;
    const independent = model.controls.length === 2 && quantityVar !== priceVar;
    tests.push(test('independent-price', 'Changing the quantity keeps the selected price.', independent, 'Give the price its own slider so changing the quantity keeps the price unchanged.'));
    tests.push(test('independent-quantity', 'Changing the price keeps the selected quantity.', independent, 'Give the quantity its own slider so changing the price keeps the quantity unchanged.'));
    if (!independent) return tests;
    const initial = {[quantityVar]:0, [priceVar]:5};
    // A var stores an initial value; only derived/inline expressions should
    // calculate live results from the bound inputs. The simulator alone would
    // otherwise recalculate a var initializer and overestimate its reactivity.
    const initializersOK = declarations.every(node => {
      const accessed = new Set();
      model.evaluate(node.properties.value, initial, new Set(), accessed);
      return !accessed.has(quantityVar) && !accessed.has(priceVar);
    });
    if (!initializersOK) return [test('program', 'Your article runs without errors.', false, 'Make calculations update as the sliders move instead of calculating them only when the article opens.')];
    let visibleResults = true;
    const sliderChecks = {
      quantity: {node: quantitySlider, min: 0, max: 10, placement: 'controls'},
      price: {node: priceSlider, min: 1, max: 20, placement: 'price-placement'},
    };
    const byId = new Map(tests.map(unit => [unit.id, unit]));
    const fail = (id, message) => {
      if (byId.get(id).passed) Object.assign(byId.get(id), {passed: false, message});
    };
    const candidates = Array.from({length:3}, () => new Set(displays.map(node => node.id)));
    const zeroCandidates = new Set(candidates[2]);
    const outputStates = [];
    const isVisible = (node, overrides) => ancestors.get(node.id).every(parent => {
      if (kind(parent) === 'conditional') return Boolean(model.evaluate(parent.properties?.if, overrides));
      if (kind(parent) !== 'switch') return true;
      const value = model.evaluate(parent.properties?.value, overrides);
      const chosen = (parent.children || []).find(child => kind(child) === 'case' && model.evaluate(child.properties?.test, overrides) === value) || (parent.children || []).find(child => kind(child) === 'default');
      return chosen === node || ancestors.get(node.id).includes(chosen);
    });
    // All 220 integer combinations include zero quantity and both endpoints.
    // Branches may use different node IDs, but a candidate must be correct in
    // every state where it is visible. Otherwise a bag of every possible fixed
    // answer could pass by supplying a different matching constant each time.
    for (let quantity = 0; quantity <= 10; quantity++) for (let price = 1; price <= 20; price++) {
      const overrides = {[quantityVar]:quantity, [priceVar]:price};
      const shown = model.render(overrides);
      for (const [id, slider] of Object.entries(sliderChecks)) {
        if (!shown.visibleControls.has(slider.node.id) || prop(slider.node, 'disabled', overrides)) fail(slider.placement, `Keep the ${id} slider available for every selection.`);
        for (const key of ['min', 'max', 'step']) {
          const value = prop(slider.node, key, overrides);
          const setting = {min: 'minimum', max: 'maximum', step: 'step size'}[key];
          if (value !== (slider[key] ?? 1) && !(key === 'step' && value === undefined)) {
            fail(`${id}-${key}`, `Keep the ${id} slider’s ${setting} at ${id === 'price' ? '$' : ''}${slider[key] ?? 1} for every selection.`);
          }
        }
      }
      const expected = [quantity, price, quantity * price];
      const requiredDependencies = [[quantityVar], [priceVar], quantity === 0 ? [quantityVar] : [quantityVar, priceVar]];
      const matching = expected.map(() => new Set());
      const values = new Map();
      const visible = new Set();
      for (const node of displays) {
        if (!isVisible(node, overrides)) continue;
        visible.add(node.id);
        const accessed = new Set();
        const property = kind(node) === 'dynamic' && node.properties?.display ? node.properties.display : node.properties?.value || node.properties?.var;
        const raw = model.evaluate(property, overrides, new Set(), accessed);
        // A literal zero inside a quantity-dependent branch is reactive through
        // its visibility, even though that particular Display has no formula.
        for (const parent of ancestors.get(node.id)) {
          const condition = kind(parent) === 'conditional' ? parent.properties?.if : kind(parent) === 'switch' ? parent.properties?.value : null;
          if (condition) model.evaluate(condition, overrides, new Set(), accessed);
        }
        const format = model.evaluate(node.properties?.format, overrides) || '0.2f';
        const rendered = typeof raw === 'number' ? formatNumber(format)(raw) : String(raw);
        const numericText = rendered.replace(/[$,]/g, '').trim();
        const value = numericText ? Number(numericText) : NaN;
        if (Number.isFinite(value)) values.set(node.id, value);
        expected.forEach((target, i) => {
          if (Number.isFinite(value) && Math.abs(value - target) < 0.011 && requiredDependencies[i].every(name => accessed.has(name))) matching[i].add(node.id);
        });
      }
      matching.forEach((matches, i) => {
        const ids = i === 2 && quantity === 0 ? zeroCandidates : candidates[i];
        for (const id of visible) if (!matches.has(id)) ids.delete(id);
      });
      visibleResults &&= [...values.keys()].filter(id => sections.get(id) === 'review your total').length >= 3;
      outputStates.push({quantity, price, matching, values});
    }
    const hasOutput = candidates.map((ids, i) => outputStates.every(({matching}) => [...matching[i]].some(id => ids.has(id))));
    const hasTotal = ({matching, quantity}) => [...matching[0]].some(q => candidates[0].has(q) &&
      [...matching[1]].some(p => candidates[1].has(p) && p !== q &&
        [...matching[2]].some(t => (quantity ? candidates[2] : zeroCandidates).has(t) && t !== p && t !== q)));
    const totalOK = outputStates.every(state => !state.quantity || (hasOutput[0] && hasOutput[1]
      ? hasTotal(state) : [...state.matching[2]].some(id => candidates[2].has(id))));
    // Separate a wrong formula from a total that never changes. Recognize
    // alternative branches by excluding the two individual slider displays.
    const totals = ({values, matching}) => [...values].filter(([id]) =>
      matching[2].has(id) && candidates[2].has(id) || !candidates[0].has(id) && !candidates[1].has(id));
    const changes = (before, after) => totals(before).some(([id, value]) =>
      after.values.has(id) ? after.values.get(id) !== value : totals(after).some(([, next]) => next !== value));
    const zeroOK = outputStates.filter(state => state.quantity === 0).every(state =>
      hasOutput[0] && hasOutput[1] ? hasTotal(state) : totals(state).some(([id]) => state.matching[2].has(id)));
    const quantityUpdates = outputStates.every((state, i) => !state.quantity || changes(outputStates[i - 20], state));
    const priceUpdates = outputStates.every((state, i) => !state.quantity || state.price === 1 || changes(outputStates[i - 1], state));
    tests.push(test('display-quantity', 'The displayed quantity matches the quantity slider.', hasOutput[0], 'Show the quantity selected on the quantity slider.'));
    tests.push(test('display-price', 'The displayed unit price matches the price slider.', hasOutput[1], 'Show the price selected on the price slider.'));
    tests.push(test('reactive-results', 'The total cost equals the quantity multiplied by the unit price.', totalOK, 'Multiply the selected quantity by the selected unit price to show the total cost.'));
    tests.push(test('zero-total', 'The total cost is $0 when the quantity is 0.', zeroOK, 'Show $0 for the total when the quantity is 0.'));
    tests.push(test('quantity-updates-total', 'Changing the quantity immediately updates the total cost.', quantityUpdates, 'Update the total cost whenever the quantity changes.'));
    tests.push(test('price-updates-total', 'Changing the unit price immediately updates the total cost.', priceUpdates, 'Update the total cost whenever the price changes for a nonzero quantity.'));
    const placed = outputStates.every(({matching}) => matching.every((ids, i) =>
      !hasOutput[i] || [...ids].some(id => candidates[i].has(id) && sections.get(id) === 'review your total')));
    tests.push(test('placement', 'The quantity, unit price, and total remain visible under “Review Your Total.”', visibleResults && placed, 'Keep the quantity, unit price, and total visible under “Review Your Total.”'));
    return tests;
  } catch {
    return [test('program', 'Your article runs without errors.', false, 'Check the calculator code so it runs for every quantity and price.')];
  }
}

module.exports = {check};
