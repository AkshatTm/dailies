// Runs the shared display vectors against formatClaim. Compiled by tsconfig.test.json, run with node.
import { strict as assert } from 'assert';
import { readFileSync } from 'fs';
import { resolve } from 'path';
import { buildSrt } from '../src/srt';
import { musicVolume } from '../src/audio';
import { countUpFrames, displayNumber, formatClaim, type Display } from '../src/format';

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
// the StatCard count-up settles before the scene is half over, for every allowed scene length (1 to 20 s)
for (const fps of [24, 30, 60]) {
  for (let seconds = 1; seconds <= 20; seconds += 0.5) {
    const frames = Math.round(seconds * fps);
    const settle = countUpFrames(fps, frames);
    assert.ok(settle >= 1 && settle <= frames * 0.4 && settle <= Math.round(fps * 1.5), `${fps} fps, ${seconds} s`);
  }
}
assert.equal(countUpFrames(30, 180), 45);

const srtVectors: { name: string; scenes: { duration_s: number; vo?: string }[]; srt: string }[] = JSON.parse(
  readFileSync(resolve(__dirname, '../../../tests/vectors/srt.json'), 'utf-8'),
);
for (const v of srtVectors) {
  assert.equal(buildSrt(v.scenes), v.srt, v.name);
}
console.log(`srt vectors: ${srtVectors.length} passed`);

// the mix: full music, ducked under speech, faded out in the last second
assert.equal(musicVolume(1, 60, []), 0.25);
assert.ok(Math.abs(musicVolume(5, 60, [[4, 6]]) - 0.08) < 1e-9);
assert.ok(musicVolume(3.9, 60, [[4, 6]]) < 0.25 && musicVolume(3.9, 60, [[4, 6]]) > 0.08);
assert.equal(musicVolume(60, 60, []), 0);
assert.ok(Math.abs(musicVolume(59.5, 60, []) - 0.125) < 1e-9);

console.log(`format vectors: ${vectors.length} passed`);
