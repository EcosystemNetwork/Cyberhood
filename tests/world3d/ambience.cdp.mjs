// Background sound in the real game: silent until the first input, the right loop for each
// place, a blend by the sea and after dark, a tune outdoors, and none of it while muted.
import assert from 'node:assert/strict';
import { launch, sleep, BASE } from './harness.mjs';

const { player, kill } = await launch();
try {
  const A = await player('Red');
  const go = async (q) => {
    await A.go(`${BASE}/game/world3d/?${q}&nomp=1`);
    await A.ev(`new Promise((r) => { const t = setInterval(() => { if (window.__world3d) { clearInterval(t); r(1); } }, 200); })`);
    await sleep(1000);
  };
  const state = async () => JSON.parse(await A.ev('JSON.stringify(__world3d.ambience.state)'));
  const until = async (ok, what) => { let s; for (let i = 0; i < 200; i++) { s = await state(); if (ok(s)) return s; await sleep(100); } assert.fail(`${what}: ${JSON.stringify(s)}`); };
  const top = (s) => Object.entries(s.loops).sort((a, b) => b[1] - a[1])[0]?.[0];

  await go('area=fields&hour=13');
  await A.ev(`localStorage.removeItem('taproot_sfx'); __world3d.monsters.forEach((m) => { m.dead = true; }); __world3d.tp(120, 104, Math.PI); 1`);
  assert.deepEqual(await state(), { loops: {}, music: false }, 'silent until the first input');
  await A.key('Space', ' ');
  await until((s) => top(s) === 'meadow', 'meadow in the fields by day');
  await until((s) => s.music, 'a tune starts outdoors');
  await A.ev('__world3d.tp(120, 70, 0); 1');
  await until((s) => top(s) === 'town', 'the market in the city');

  // muted: a fresh page asks for no files at all
  await A.key('KeyO', 'o');
  await go('area=fields&hour=1');
  await A.key('Space', ' '); await sleep(2500);
  assert.deepEqual((await state()).loops, {}, 'nothing plays while muted');
  assert.equal(await A.ev(`performance.getEntriesByType('resource').filter((r) => r.name.includes('/ambience/')).length`), 0, 'and nothing downloads');
  await A.key('KeyO', 'o');
  await until((s) => top(s) === 'night', 'crickets after dark, once unmuted');

  for (const [area, loop] of [['workshop', 'room'], ['cave', 'mine'], ['stands', 'crowd']]) {
    await go(`area=${area}&hour=13`);
    await A.key('Space', ' ');
    const s = await until((x) => top(x) === loop, `${loop} in ${area}`);
    assert.deepEqual(Object.keys(s.loops), [loop], `only ${loop} in ${area}`);
  }
  console.log('ambience: ok');
} finally { kill(); }
