import { register } from 'node:module';
import assert from 'node:assert/strict';
import ts from 'typescript';
assert.equal(ts.version, '6.0.3');
register('./source-loader.mjs', import.meta.url, {data: {snapshot: process.argv[2]}});
await import('./probe.mjs');
