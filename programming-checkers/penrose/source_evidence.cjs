// Parse with Penrose itself: comments and unused rules do not prove indexed code.
// Expanded statements retain their originating source locations.
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');

(async () => {

try {
  const {source, platform} = JSON.parse(fs.readFileSync(0, 'utf8'));
  if (typeof source !== 'string' || !source.trim() || source.length > 100000) {
    throw new Error('Provide the compiled Substance source, limited to 100,000 characters.');
  }
  const {parseSubstance, compileSubstance, compileDomain, showError} = await import(
    pathToFileURL(path.join(platform, 'node_modules/@penrose/core/dist/index.js')).href
  );
  const domain = compileDomain(fs.readFileSync(path.join(platform, 'static/penrose-domain.dsl'), 'utf8'));
  if (domain.isErr()) throw new Error(showError(domain.error));
  const parsed = parseSubstance(source);
  if (parsed.isErr()) throw new Error(showError(parsed.error));
  const compiled = compileSubstance(source, domain.value);
  if (compiled.isErr()) throw new Error(showError(compiled.error));

  process.stdout.write(JSON.stringify({
    ok: true,
    objects: Object.fromEntries(compiled.value.objs),
    original: parsed.value.statements,
    statements: compiled.value.ast.statements,
  }));
} catch (error) {
  process.stdout.write(JSON.stringify({ok: false, error: error.message}));
}
})();
