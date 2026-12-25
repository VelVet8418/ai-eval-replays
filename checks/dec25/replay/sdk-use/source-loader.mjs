// Load two pinned packages directly from a verified source snapshot.
// Only TypeScript syntax is erased. The official npm dependencies stay external.
import { fileURLToPath } from 'node:url';
import { readFileSync } from 'node:fs';
import { resolve as abs, dirname } from 'node:path';
import ts from 'typescript';
import assert from 'node:assert/strict';
const base = new URL('./probe.mjs', import.meta.url).href;
const root = new URL('./source/', import.meta.url).href;
let files;
const registry = new Map();
const compiled = new Map();
export function initialize({snapshot}) {
  files = JSON.parse(readFileSync(snapshot, 'utf8'));
  for (const p of ['agents-core', 'agents-openai']) {
    const prefix = 'packages/' + p + '/';
    const pkg = JSON.parse(files[prefix + 'package.json']);
    for (const [name, block] of Object.entries(pkg.exports)) {
      const target = (block.node ?? block).import;
      assert.match(target, /^\.\/dist\/.*\.mjs$/);
      const key = pkg.name + (name === '.' ? '' : name.slice(1));
      const path = prefix + target.replace('./dist/', 'src/').replace(/\.mjs$/, '.ts');
      registry.set(key, path);
    }
  }
  // A program-wide emit is needed for type-only re-exports in the Node shims.
  const src = fileURLToPath(root);
  const byName = new Map(Object.keys(files).map(k => [abs(src, k), k]));
  const dirs = new Set();
  for (const file of byName.keys()) {
    for (let d = dirname(file); !dirs.has(d); d = dirname(d)) dirs.add(d);
  }
  const options = {
    module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ESNext,
    moduleResolution: ts.ModuleResolutionKind.Bundler, esModuleInterop: true,
    types: ['node'], skipLibCheck: true, noCheck: true,
    paths: Object.fromEntries([...registry].map(([k,v]) => [k,[abs(src,v).replaceAll('\\','/')]])),
  };
  const host = ts.createCompilerHost(options);
  const old = { ...host };
  host.fileExists = f => byName.has(abs(f)) || old.fileExists(f);
  host.directoryExists = f => dirs.has(abs(f)) || old.directoryExists(f);
  host.readFile = f => byName.has(abs(f)) ? files[byName.get(abs(f))] : old.readFile(f);
  host.getSourceFile = (f, v, ...rest) => byName.has(abs(f)) ?
    ts.createSourceFile(f, files[byName.get(abs(f))], v) : old.getSourceFile(f,v,...rest);
  const program = ts.createProgram([...byName.keys()].filter(f=>f.endsWith('.ts')), options, host);
  const result = program.emit(undefined, (f, js, _bom, _error, inputs) => {
    if (f.endsWith('.js') && inputs?.length === 1) {
      const k = byName.get(abs(inputs[0].fileName));
      if (k) compiled.set(k,js);
    }
  });
  assert.ok(!result.emitSkipped && compiled.size > 200);
}
export async function resolve(id, ctx, next) {
  if (registry.has(id)) return internal(registry.get(id));
  if (id.startsWith('@openai/agents-')) throw Error('Unresolved SDK export ' + id);
  if (ctx.parentURL?.startsWith(root) && id.startsWith('.')) {
    const url = new URL(id, ctx.parentURL);
    assert.ok(url.href.startsWith(root));
    let stem = url.href.slice(root.length).replace(/\.m?js$/, '');
    for (const candidate of [stem + '.ts', stem + '/index.ts', stem]) {
      if (Object.hasOwn(files, candidate)) return internal(candidate);
    }
    throw Error('Missing SDK module ' + stem);
  }
  return next(id, ctx.parentURL?.startsWith(root) ? { ...ctx, parentURL: base } : ctx);
}
function internal(key) {
  assert.ok(Object.hasOwn(files, key), key);
  return { url: root + key, shortCircuit: true };
}
export async function load(url, ctx, next) {
  if (!url.startsWith(root)) return next(url, ctx);
  const fileName = url.slice(root.length);
  assert.ok(compiled.has(fileName),fileName);
  return { format: 'module', source: compiled.get(fileName), shortCircuit: true };
}
