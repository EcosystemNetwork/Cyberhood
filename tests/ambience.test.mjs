// The place loops: every file is there and listed, and each place sounds like itself.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.addEventListener = () => {};
const { LOOPS, sceneMix } = await import('../game/lib/ambience.js');

test('the files, the player and tools/sfx/ambience.json agree', () => {
  const json = JSON.parse(readFileSync(new URL('../tools/sfx/ambience.json', import.meta.url), 'utf8'));
  assert.deepEqual(Object.keys(json.loops).sort(), [...LOOPS].sort());
  assert.deepEqual(readdirSync(new URL('../game/assets/ambience/', import.meta.url)).sort(), [...LOOPS, 'music'].map((n) => n + '.mp3').sort());
});
test('mine, rooms and the arena each play only their own loop', () => {
  assert.deepEqual(sceneMix({ mine: true, night: 1 }), { mine: 1 });
  assert.deepEqual(sceneMix({ room: true, town: 1 }), { room: 1 });
  assert.deepEqual(sceneMix({ pit: true, town: 1 }), { crowd: 1 });
});
test('outdoors blends by place and time', () => {
  assert.deepEqual(sceneMix({}), { meadow: 1 });
  assert.deepEqual(sceneMix({ night: 1 }), { night: 1 });
  const day = sceneMix({ town: 1 }), dark = sceneMix({ town: 1, night: 1 });
  assert.ok(day.town > day.meadow && dark.town < day.town && dark.night > dark.town);
  const beach = sceneMix({ shore: 1 });
  assert.ok(beach.shore > beach.meadow && beach.meadow > 0);
  for (const town of [0, 1]) for (const shore of [0, 0.5, 1]) for (const night of [0, 0.5, 1])
    for (const [k, v] of Object.entries(sceneMix({ town, shore, night }))) assert.ok(LOOPS.includes(k) && v > 0 && v <= 1, `${k} ${v}`);
});
