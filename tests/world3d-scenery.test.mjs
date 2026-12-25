// The wild scenery (game/world3d/scenery.js): every piece has a model, stands clear of the others, and
// the campfire rule is what it says. tests/world3d/scenery.cdp.mjs checks it in the running game.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { WORLD_SCENERY, MINE_SCENERY, SOLID, TRAILS, PLACES, REST, footprint, restRate, dress } from '../game/world3d/scenery.js';

const names = (file) => {
  const d = readFileSync(new URL(`../game/assets3d/${file}`, import.meta.url)), n = d.readUInt32LE(12);
  return JSON.parse(d.subarray(20, 20 + n)).nodes.map((x) => x.name.split('__')[0]);
};
const wild = new Set(names('props_wild.glb')), props = new Set(names('props.glb'));
const LISTS = { world: WORLD_SCENERY, ...MINE_SCENERY };

test('every piece has a model, and every model is used', () => {
  const used = new Set(Object.values(LISTS).flat().map(([k]) => k));
  for (const k of used) assert.ok(wild.has(k) || props.has(k), `no model for ${k}`);
  for (const k of Object.keys(SOLID)) assert.ok(wild.has(k) || props.has(k), `SOLID has no model ${k}`);
  assert.deepEqual([...wild].filter((k) => !used.has(k)), []);
  assert.deepEqual([...wild].filter((k) => props.has(k)), [], 'a name in both files would replace the older prop');
});

test('no two solid pieces share a tile, and all are on the map', () => {
  const size = { world: [160, 124], cave: [72, 54], cave_b1: [72, 54], cave_b2: [56, 56] };
  for (const [area, list] of Object.entries(LISTS)) {
    const seen = new Map();
    for (const p of list) {
      assert.ok(p.slice(1).every(Number.isFinite), `${area} ${p}`);
      for (const [x, z] of footprint(p)) {
        assert.ok(x > 0 && z > 0 && x < size[area][0] - 1 && z < size[area][1] - 1, `${area}: ${p} is off the map`);
        assert.ok(!seen.has(`${x},${z}`), `${area}: ${p} overlaps ${seen.get(`${x},${z}`)}`);
        seen.set(`${x},${z}`, p);
      }
    }
  }
});

test('footprints turn with the piece, and arches stay open', () => {
  const at = (p) => footprint(p).map(String).sort();
  assert.deepEqual(at(['palisade', 5.5, 5.5]), ['4,5', '5,5', '6,5']);
  assert.deepEqual(at(['palisade', 5.5, 5.5, Math.PI / 2]), ['5,4', '5,5', '5,6']);
  assert.ok(!at(['ruin_arch', 5.5, 5.5]).includes('5,5'));
  assert.deepEqual(footprint(['shells', 5, 5]), []);
});

test('the trail through the Wilds is unbroken and nothing solid stands in it', () => {
  const key = (x, y) => `${x},${y}`, reached = new Set([key(48, 58)]);
  for (let n = 0; n < TRAILS.length; n++) for (const [x1, y1, x2, y2] of TRAILS) if (reached.has(key(x1, y1))) reached.add(key(x2, y2));
  for (const [, , x, y] of TRAILS) assert.ok(reached.has(key(x, y)), `the trail to ${x},${y} starts nowhere`);
  assert.ok(reached.has(key(99, 25)), 'it comes out on the Avenues');
  const solid = new Set(WORLD_SCENERY.flatMap(footprint).map(String));
  for (const [x1, y1, x2, y2] of TRAILS) for (let t = 0; t <= 1; t += 0.02) {
    const k = [Math.floor(x1 + (x2 - x1) * t), Math.floor(y1 + (y2 - y1) * t)];
    assert.ok(!solid.has(String(k)), `something stands in the trail at ${k}`);
  }
});

test('a fire mends you only close by, and only once you have been left alone', () => {
  const fires = [[10, 10]];
  assert.equal(restRate(11, 10, fires, 10000, 0), REST.perSec);
  assert.equal(restRate(14, 10, fires, 10000, 0), 0);
  assert.equal(restRate(11, 10, fires, 10000, 10000 - REST.calm + 1), 0);
  assert.equal(restRate(11, 10, [], 10000, 0), 0);
});

test('dress() adds to the world without dropping what was there', () => {
  const world = { paths: [1], clearings: [2], spawn: ['slime'] }, areas = { cave: {}, cave_b1: {}, cave_b2: {} };
  dress(world, areas);
  assert.equal(world.paths[0], 1);
  assert.equal(world.paths.length, TRAILS.length + 1);
  assert.equal(world.places, PLACES);
  assert.ok(areas.cave.scenery.length && areas.cave_b1.scenery.length && areas.cave_b2.scenery.length);
});
