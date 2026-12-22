const acorn = require('acorn');
const formatNumber = require('d3-format').format;

function createScalarModel(ast) {
  const definitions = new Map();
  const mutable = new Set();
  const controls = [];
  const declarations = node => {
    if (!node || typeof node !== 'object') return;
    if (node.type === 'var' || node.type === 'derived') {
      const name = node.properties?.name?.value;
      if (typeof name !== 'string' || definitions.has(name)) throw Error('Use unique variable names.');
      definitions.set(name, node.properties.value);
      if (node.type === "var") mutable.add(name);
    }
    if (['range', 'textinput'].includes(String(node.name).toLowerCase().replace(/-/g, ''))) controls.push(node);
    (node.children || []).forEach(declarations);
  };
  declarations(ast);
  const expression = (text, resolve) => {
    const tree = acorn.parseExpressionAt(text, 0, { ecmaVersion: 2020 });
    if (text.slice(tree.end).trim()) throw Error('Only a single expression can be checked.');
    let budget = 500;
    const visit = node => {
      if (--budget < 0) throw Error('Expression is too complex.');
      const both = fn => fn(visit(node.left), visit(node.right));
      switch (node.type) {
        case 'Literal':
          if (!['number', 'string', 'boolean'].includes(typeof node.value)) throw Error('Unsupported literal.');
          return node.value;
        case 'Identifier': return resolve(node.name);
        case 'BinaryExpression':
          switch (node.operator) {
            case '+': return both((a,b)=>a+b); case '-': return both((a,b)=>a-b);
            case '*': return both((a,b)=>a*b); case '/': return both((a,b)=>a/b);
            case '%': return both((a,b)=>a%b); case '**': return both((a,b)=>a**b);
            case '<': return both((a,b)=>a<b); case '<=': return both((a,b)=>a<=b);
            case '>': return both((a,b)=>a>b); case '>=': return both((a,b)=>a>=b);
            case '==': return both((a,b)=>a==b); case '===': return both((a,b)=>a===b);
            case '!=': return both((a,b)=>a!=b); case '!==': return both((a,b)=>a!==b);
          }
          break;
        case 'LogicalExpression':
          if (node.operator === '&&') return visit(node.left) && visit(node.right);
          if (node.operator === '||') return visit(node.left) || visit(node.right);
          break;
        case 'UnaryExpression':
          if (node.operator === '-') return -visit(node.argument);
          if (node.operator === '+') return +visit(node.argument);
          if (node.operator === '!') return !visit(node.argument);
          break;
        case 'ConditionalExpression': return visit(node.test) ? visit(node.consequent) : visit(node.alternate);
        case 'CallExpression': {
          const target = node.callee;
          const functions = { round: Math.round, floor: Math.floor, ceil: Math.ceil, abs: Math.abs, min: Math.min, max: Math.max, pow: Math.pow };
          if (target.type === 'MemberExpression' && !target.computed && target.object.type === 'Identifier' && target.object.name === 'Math' && Object.hasOwn(functions, target.property.name)) {
            return functions[target.property.name](...node.arguments.map(visit));
          }
          break;
        }
      }
      throw Error(`This expression uses ${node.type}, which the task checker cannot safely evaluate. Use arithmetic, comparisons, conditional expressions and Math helpers.`);
    };
    return visit(tree);
  };
  const evaluate = (property, overrides, trail = new Set(), accessed = new Set()) => {
    if (!property) return undefined;
    const resolve = name => {
      if (Object.hasOwn(overrides, name)) { accessed.add(name); return overrides[name]; }
      if (!definitions.has(name)) throw Error(`Unknown variable: ${name}`);
      if (trail.has(name)) throw Error('Circular variable definitions.');
      return evaluate(definitions.get(name), overrides, new Set([...trail, name]), accessed);
    };
    if (property.type === 'value') return property.value;
    if (property.type === 'variable') return resolve(property.value);
    if (property.type === 'expression') return expression(property.value, resolve);
    throw Error('Unsupported property expression.');
  };
  function render(overrides) {
    const displays = [];
    const visibleControls = new Set();
    let text = '';

    function visit(node, conditions) {
      if (node.type === 'textnode') {
        text += String(node.value) + ' ';
        return;
      }
      if (node.type !== 'component') return;
      const name = String(node.name).toLowerCase().replace(/-/g, '');
      const props = node.properties || {};
      if (name === 'conditional') {
        conditions = new Set(conditions);
        if (!evaluate(props.if, overrides, new Set(), conditions)) return;
      }
      if (props.style) throw Error('Custom styles are unsupported.');
      if (name === 'range' || name === 'textinput') visibleControls.add(node.id);
      if (name === 'display' || name === 'dynamic') {
        const direct = new Set();
        let property = props.value || props.var;
        if (name === 'dynamic' && props.display) property = props.display;
        const value = evaluate(property, overrides, new Set(), direct);
        const format = evaluate(props.format, overrides) || '0.2f';
        let rendered = String(value);
        if (typeof value === 'number') rendered = formatNumber(format)(value);
        const digits = rendered.replace(/[$,]/g, '').trim();
        const number = Number(digits);
        const reads = new Set([...direct, ...conditions]);
        const display = {id: node.id, value: null, reads: [...reads], direct_reads: [...direct]};
        if (digits && Number.isFinite(number)) display.value = number;
        displays.push(display);
        text += rendered + ' ';
      }
      if (name === 'switch') {
        const inputs = new Set(conditions);
        const value = evaluate(props.value, overrides, new Set(), inputs);
        let fallback;
        for (const child of node.children || []) {
          const kind = String(child.name).toLowerCase();
          if (kind === 'case' && evaluate(child.properties?.test, overrides) === value) {
            visit(child, inputs);
            return;
          }
          if (kind === 'default' && !fallback) fallback = child;
        }
        if (fallback) visit(fallback, inputs);
        return;
      }
      for (const child of node.children || []) visit(child, conditions);
    }
    visit(ast, new Set());
    return {displays, text, visibleControls};
  }
  for (const name of definitions.keys()) evaluate({type:'variable',value:name}, {});
  return {controls, mutable, definitions, evaluate, render};
}

module.exports = {createScalarModel};
