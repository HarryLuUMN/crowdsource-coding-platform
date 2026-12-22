// Adapter for the pinned Vega APIs. Python supplies the spec and each edit to replay.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const sandbox = {console: {log() {}, warn() {}, error() {}}, setTimeout, clearTimeout, structuredClone};
vm.createContext(sandbox);
for (const file of ['vega-5.30.0.min.js', 'vega-lite-5.21.0.min.js']) {
  const library = path.join(input.platform, 'static/vendor', file);
  vm.runInContext(fs.readFileSync(library, 'utf8'), sandbox);
}
const {vega, vegaLite} = sandbox;
const rgb = vega.expressionFunction('rgb');
const definitions = new Map();
let view;

function indexMarks(group) {
  for (const mark of group.marks || []) {
    if (mark.name) definitions.set(mark.name, mark);
    indexMarks(mark);
  }
}

function readMark(item) {
  const mark = {name: item.mark.name, type: item.mark.marktype, channels: {}, datum: {}};
  for (const key of input.properties) mark[key] = item[key];
  for (const key of input.fields) mark.datum[key] = item.datum?.[key];
  for (const key of ['fill', 'stroke']) {
    if (item[key]) mark[key + 'Alpha'] = rgb(item[key]).opacity;
  }
  const update = definitions.get(mark.name)?.encode?.update;
  for (const key of input.channels) {
    const encoding = update?.[key] ?? update?.[key + 'c'];
    if (encoding?.field) {
      const value = vega.field(encoding.field)(item.datum);
      mark.channels[key] = value?.getTime ? value.getTime() : value;
    }
  }
  return mark;
}

function readScene() {
  const marks = [];
  const titles = [];
  function visit(item, parents) {
    const role = item.mark?.role;
    if (role === 'mark') marks.push(readMark(item));
    if (role === 'title-text' || role === 'axis-title') {
      const scale = item.mark.group?.datum?.scale;
      titles.push({role, scale, text: String(item.text ?? ''), parents});
    }
    if (item.items) {
      const path = parents.concat(item.mark?.name);
      for (const child of item.items) visit(child, path);
    }
  }
  visit(view.scenegraph().root, []);
  return {marks, titles};
}

async function render() {
  const compiled = vegaLite.compile(input.spec).spec;
  view = new vega.View(vega.parse(compiled), {
    renderer: 'none',
    loader: {load: () => Promise.reject(Error('External resources are disabled.'))},
  });
  await view.runAsync();
  indexMarks(compiled);
  if (!input.edits) {
    const scene = readScene();
    scene.definitions = compiled.marks;
    scene.signals = compiled.signals;
    return scene;
  }

  const frames = [];
  for (const edit of input.edits) {
    if (edit.records) {
      const changes = vega.changeset().remove(() => true).insert(edit.records);
      view.change(input.store, changes);
    }
    if (edit.signal) view.signal(edit.signal, edit.value);
    if (edit.records || edit.signal) await view.runAsync();
    if (edit.capture) {
      const {marks} = readScene();
      // Copy mutable Vega data before the next edit changes it.
      const snapshot = JSON.stringify({marks, store: view.data(input.store)});
      frames.push(JSON.parse(snapshot));
    }
  }
  return {frames};
}

render()
  .then(output => process.stdout.write(JSON.stringify(output)))
  .catch(error => process.stdout.write(JSON.stringify({runtimeError: error.message})))
  .finally(() => view?.finalize());
