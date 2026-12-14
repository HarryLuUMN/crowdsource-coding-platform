// Parse with Penrose itself: comments and unused rules do not prove indexed code.
// Expanded statements retain their originating source locations.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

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

  const key = node => JSON.stringify(node.start);
  const expanded = compiled.value.ast.statements;
  const predicate = statement => ({name: statement.name.value, args: statement.args.map(arg => arg.value)});
  const indexed = parsed.value.statements.filter(statement => statement.tag === 'StmtSet').map(statement => {
    const generated = expanded.filter(item => key(item) === key(statement.stmt));
    return {
      type: statement.stmt.tag,
      objectType: statement.stmt.type?.name.value,
      names: generated.filter(item => item.tag === 'Decl').map(item => item.name.value),
      predicates: generated.filter(item => item.tag === 'ApplyPredicate').map(predicate),
      hasWhere: Boolean(statement.iset.condition),
    };
  });
  process.stdout.write(JSON.stringify({
    ok: true,
    objects: Object.fromEntries([...compiled.value.objs.entries()].map(([name, type]) => [name, type.name.value])),
    predicates: expanded.filter(item => item.tag === 'ApplyPredicate').map(predicate),
    indexed,
  }));
} catch (error) {
  process.stdout.write(JSON.stringify({ok: false, error: error.message}));
}
