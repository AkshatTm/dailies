// Runs the shared display vectors against formatClaim. Compiled by tsconfig.test.json, run with node.
import { strict as assert } from 'assert';
import { readFileSync } from 'fs';
import { resolve } from 'path';
import { displayNumber, formatClaim, type Display } from '../src/format';

type Vector = { name: string; value: number | string; display: Display | null; text: string; number: string | null };

// compiled to .test-dist/test/, so the repo root is three levels up
const file = resolve(__dirname, '../../../tests/vectors/display.json');
const vectors: Vector[] = JSON.parse(readFileSync(file, 'utf-8'));
assert.ok(vectors.length > 10, 'vectors missing');

for (const v of vectors) {
  const claim = { value: v.value, display: v.display };
  assert.equal(formatClaim(claim), v.text, v.name);
  const n = displayNumber(claim);
  if (v.number === null) {
    assert.equal(n, null, v.name);
  } else {
    assert.equal(Number(n), Number(v.number), v.name);
  }
}
console.log(`format vectors: ${vectors.length} passed`);
