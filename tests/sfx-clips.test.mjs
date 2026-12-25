// Every recording sfx.js expects is there, nothing extra ships, and each has a drawn stand-in.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.addEventListener = () => {};
const { CLIPS, SOUNDS } = await import('../game/lib/sfx.js');
const expected = Object.entries(CLIPS).flatMap(([k, n]) => Array.from({ length: n }, (_, i) => `${k}-${i + 1}.mp3`)).sort();

test('CLIPS matches the files in game/assets/sfx', () => {
  assert.deepEqual(readdirSync(new URL('../game/assets/sfx/', import.meta.url)).sort(), expected);
});
test('CLIPS matches tools/sfx/sounds.json', () => {
  const { sounds } = JSON.parse(readFileSync(new URL('../tools/sfx/sounds.json', import.meta.url), 'utf8'));
  assert.deepEqual(Object.fromEntries(Object.entries(sounds).map(([k, s]) => [k, s.takes.length])), CLIPS);
});
test('every recording has a drawn version to fall back on', () => {
  for (const k of Object.keys(CLIPS)) assert.equal(typeof SOUNDS[k], 'function', k);
});
