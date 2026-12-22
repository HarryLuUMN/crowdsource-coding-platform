// Render the input states requested by Python. No expected values or scoring rules live here.
const fs = require('node:fs');
const {createModel, kind} = require('../../shared/idyll_model.cjs');
const {createScalarModel} = require('./idyll_scalar_model.cjs');

function calculatorSnapshot(model, inputs) {
  const controls = [];
  const variables = Object.create(null);
  const initial = Object.keys(inputs).length === 0;
  let shown = {visibleControls: new Set(), displays: [], text: ''};
  if (!initial) {
    shown = model.render(inputs);
    for (const name of model.mutable) {
      const reads = new Set();
      model.evaluate(model.definitions.get(name), inputs, new Set(), reads);
      variables[name] = [...reads];
    }
  }
  for (const node of model.controls) {
    const control = {id: node.id, visible: shown.visibleControls.has(node.id)};
    for (const key of ['value', 'min', 'max', 'step', 'disabled']) {
      control[key] = model.evaluate(node.properties?.[key], inputs);
    }
    controls.push(control);
  }
  return {controls, displays: shown.displays, variables, text: shown.text};
}

function storySnapshot(model, inputs) {
  const shown = model.state(inputs);
  const variables = Object.create(null);
  const steps = Object.create(null);
  if (Object.keys(inputs).length === 0) {
    for (const [name, node] of model.definitions) {
      if (node.type !== 'var') continue;
      const initial = shown.read(node.properties.value);
      variables[name] = {value: initial.value, accessed: [...initial.accessed]};
    }
    for (const {node} of model.nodes) {
      if (kind(node) === 'step') steps[node.id] = shown.read(node.properties.index).value;
    }
  }

  const visible = [];
  for (const item of shown.visible) {
    const ancestors = [];
    const dependencies = Object.create(null);
    for (const [property, names] of Object.entries(item.dependencies)) {
      dependencies[property] = [...names];
    }
    // Record dependencies of both the displayed value and branches that make it visible.
    const reads = new Set(dependencies.value || dependencies.var);
    for (const parent of item.ancestors) {
      ancestors.push(parent.id);
      if (item.name !== 'display') continue;
      let condition;
      if (kind(parent) === 'conditional') condition = parent.properties?.if;
      if (kind(parent) === 'switch') condition = parent.properties?.value;
      if (condition) {
        for (const name of shown.read(condition).accessed) reads.add(name);
      }
    }
    visible.push({
      id: item.node.id, name: item.name, props: item.props, ancestors, dependencies,
      rendered: item.rendered, reads: [...reads],
    });
  }
  return {visible, text: shown.text, textByContainer: shown.textByContainer, variables, steps};
}

function render(request) {
  let model;
  let snapshot;
  if (request.mode === 'calculator') {
    model = createScalarModel(request.ast);
    snapshot = calculatorSnapshot;
  } else {
    model = createModel(request.ast, request.data);
    snapshot = storySnapshot;
  }
  const frames = [];
  let bytes = 0;
  for (const inputs of request.choices) {
    const frame = JSON.stringify(snapshot(model, inputs));
    bytes += Buffer.byteLength(frame);
    if (bytes > 32 * 1024 * 1024) throw Error('Rendered article exceeds the supported limit.');
    frames.push(frame);
  }
  return '[' + frames.join(',') + ']';
}

try {
  const request = JSON.parse(fs.readFileSync(0, 'utf8'));
  process.stdout.write(render(request));
} catch (error) {
  process.stdout.write(JSON.stringify({error: error.message}));
}
