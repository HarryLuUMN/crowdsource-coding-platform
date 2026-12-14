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

    // Bounds identify the two inputs, so answers may choose their own variable
    // names and may place the three readouts in any order.
    const binding = control => control?.properties?.value?.type === 'variable' && model.mutable.has(control.properties.value.value) ? control.properties.value.value : null;
    const isSlider = (control, min, max, initial) => kind(control) === 'range' && binding(control) && !model.evaluate(control.properties.disabled, {}) && model.evaluate(control.properties.min, {}) === min && model.evaluate(control.properties.max, {}) === max && [undefined, 1].includes(model.evaluate(control.properties.step, {})) && model.evaluate(control.properties.value, {}) === initial;
    const quantities = model.controls.filter(control => isSlider(control, 0, 10, 0));
    const prices = model.controls.filter(control => isSlider(control, 1, 20, 5));
    const controlsOK = model.controls.length === 2 && quantities.length === 1 && prices.length === 1 && binding(quantities[0]) !== binding(prices[0]);
    const tests = [test('controls', 'Two independent quantity and unit-price sliders', controlsOK, 'Use enabled sliders with bounds 0–10 and 1–20, step 1, starting at 0 and 5, bound to distinct mutable variables.')];
    const placementOK = controlsOK && sections.get(quantities[0].id) === 'choose your quantity' && sections.get(prices[0].id) === 'set the unit price' && displays.filter(node => sections.get(node.id) === 'review your total').length >= 3;
    tests.push(test('placement', 'Controls and results appear in the supplied article sections', placementOK, 'Place the quantity and price sliders under their corresponding headings and the three readouts under Review Your Total.'));
    if (!controlsOK) return tests;

    let visibilityOK = true;
    const quantityVar = binding(quantities[0]);
    const priceVar = binding(prices[0]);
    const initial = {[quantityVar]:0, [priceVar]:5};
    // A var stores an initial value; only derived/inline expressions should
    // calculate live results from the bound inputs. The simulator alone would
    // otherwise recalculate a var initializer and overestimate its reactivity.
    const initializersOK = declarations.every(node => {
      const accessed = new Set();
      model.evaluate(node.properties.value, initial, new Set(), accessed);
      return !accessed.has(quantityVar) && !accessed.has(priceVar);
    });
    tests.push(test('reactive-declarations', 'Live calculations use reactive expressions', initializersOK, 'Use derived or inline expressions for calculations from the sliders, rather than initializing another var from them.'));
    if (!initializersOK) return tests;
    const readouts = displays.filter(node => sections.get(node.id) === 'review your total');
    const candidates = Array.from({length:3}, () => new Set(readouts.map(node => node.id)));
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
      visibilityOK &&= shown.visibleControls.size === 2 && shown.visibleControls.has(quantities[0].id) && shown.visibleControls.has(prices[0].id);
      const expected = [quantity, price, quantity * price];
      const requiredDependencies = [[quantityVar], [priceVar], quantity === 0 ? [quantityVar] : [quantityVar, priceVar]];
      const matching = expected.map(() => new Set());
      const visibleReadouts = new Set();
      for (const node of readouts) {
        if (!isVisible(node, overrides)) continue;
        visibleReadouts.add(node.id);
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
        expected.forEach((target, i) => {
          if (Number.isFinite(value) && Math.abs(value - target) < 0.011 && requiredDependencies[i].every(name => accessed.has(name))) matching[i].add(node.id);
        });
      }
      matching.forEach((matches, i) => {
        for (const id of visibleReadouts) if (!matches.has(id)) candidates[i].delete(id);
      });
      outputStates.push(matching);
    }
    const outputOK = outputStates.every(matching => [...matching[0]].some(quantity => candidates[0].has(quantity) && [...matching[1]].some(price => candidates[1].has(price) && quantity !== price && [...matching[2]].some(total => candidates[2].has(total) && total !== quantity && total !== price))));
    tests.push(test('visible-controls', 'Both sliders remain available while values change', visibilityOK, 'Keep both input controls visible for every quantity and price.'));
    tests.push(test('reactive-results', 'Quantity, price, and total update for every input combination', outputOK, 'Show the current quantity, unit price, and their product as three reactive numeric outputs.'));
    return tests;
  } catch (error) {
    return [test('program', 'Safe, evaluable calculator', false, error.message)];
  }
}

module.exports = {check};
