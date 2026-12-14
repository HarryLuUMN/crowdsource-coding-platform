const fs = require('node:fs');
const path = require('node:path');

// Python chooses this module from the trusted registry, never from participant source.
const checkerPath = path.resolve(process.argv[2]);
const root = path.resolve(__dirname, '..');
if (!checkerPath.startsWith(root + path.sep) || !checkerPath.endsWith('.cjs')) {
  throw new Error('The checker must be a module in this repository.');
}
const {ast, data} = JSON.parse(fs.readFileSync(0, 'utf8'));
const {check} = require(checkerPath);
// The checker interprets compiled expressions through the bounded model, not eval.
process.stdout.write(JSON.stringify(check(ast, data)));
