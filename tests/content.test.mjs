// The game's items, crops, cooking and plot buildings fit together: everything can be got, drawn and
// used, and nothing in the farm or the kitchen makes gold out of nothing.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { SHOPS, SELL, RECIPES, CONSUMABLES } from '../game/world3d/shops.js';
import { CROPS, BUILDS } from '../game/world3d/farm.js';
import { CROP_SHAPES, decorShapes } from '../game/world3d/plotshapes.js';
import { applyAction, newEcon, newFarm, rollGearDrop, shopPrice, BAG_ITEMS, CASTERS, SELL_DAY_GOLD } from '../game/world3d/economy.js';

const GAME = createRequire(import.meta.url)('../game/items.js');
const read = (f) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const isGear = (id) => id in GAME.ITEMS;
const NEW_GEAR = ['straw_hat', 'laurel_circlet', 'bloom_shades', 'farmer_overalls', 'silkweave_robe', 'golem_plate', 'garden_scythe', 'copper_axe', 'war_hammer',
  'crystal_spear', 'moon_staff', 'sunblade', 'bark_shield', 'golem_guard', 'garden_clogs', 'silk_slippers', 'baby_golem', 'spiderling'];

test('recipes use real things and make real things', () => {
  for (const r of RECIPES) {
    assert.ok(isGear(r.id) || BAG_ITEMS.has(r.id), r.id);
    for (const k of Object.keys(r.needs)) assert.ok(BAG_ITEMS.has(k), `${r.id} needs ${k}`);
    if (r.food) assert.ok(CONSUMABLES[r.id].heal > 0, r.id);
  }
  assert.equal(new Set(RECIPES.map((r) => r.id)).size, RECIPES.length);
});

test('every new piece of gear can be bought or crafted, and is drawn in 3D and as a sprite', () => {
  const sold = new Set(Object.values(SHOPS).flatMap((s) => s.stock.map(([id]) => id))), made = new Set(RECIPES.map((r) => r.id));
  const hero = read('game/lib/hero3d.js'), sprite = read('game/sprite.js');
  for (const id of NEW_GEAR) {
    assert.ok(isGear(id), id);
    assert.ok(sold.has(id) || made.has(id), `${id} can't be had`);
    for (const src of [hero, sprite]) assert.match(src, new RegExp(`\\b${id}\\b`), id);
  }
});

test('gear drops only ever name real gear in its own slot and rarity', () => {
  const seen = new Set();
  for (let i = 0; i < 20000; i++) {
    const g = rollGearDrop('t' + i, 1 + (i % 10)), it = GAME.ITEMS[g.base];
    assert.ok(it, g.base);
    seen.add(g.base);
  }
  for (const id of ['war_hammer', 'bark_shield', 'straw_hat']) assert.ok(seen.has(id), id);
  assert.ok(!seen.has('sunblade') && !seen.has('golem_plate') && !seen.has('silkweave_robe')); // forged only
});

test("the server's caster table matches what the weapons do", () => {
  const src = read('game/lib/hero3d.js');
  const [, cd, range, aoe] = src.match(/color: '#b8a0ff', cd: ([\d.]+), range: ([\d.]+), aoe: ([\d.]+)/).map(Number);
  assert.deepEqual(CASTERS.moon_staff, { cd, range, aoe });
});

test('cooking never sells for more than its ingredients', () => {
  for (const r of RECIPES.filter((x) => x.food))
    assert.ok(SELL[r.id] * (r.qty || 1) < Object.entries(r.needs).reduce((t, [k, n]) => t + SELL[k] * n, 0) + r.gold, r.id);
});

test('no crop pays better by the minute than wheat, and every seed is sold', () => {
  const rate = (k) => (SELL[k] * CROPS[k].yield - shopPrice('Seed Shop', k + '_seed')) / CROPS[k].grow;
  for (const k of Object.keys(CROPS)) {
    assert.ok(rate(k) > 0 && rate(k) <= rate('wheat') + 1e-9, `${k}: ${rate(k)}`);
    assert.ok(SELL[k] <= SELL_DAY_GOLD);
  }
});

test('a new crop grows, is harvested and cooked; a new building goes up once and refunds what it cost', () => {
  const s = { econ: { ...newEcon(), gold: 1000 }, owned: [], farm: newFarm(1, 'me', 0) };
  const run = (a, now) => applyAction(s, a, { now, isGear, owner: 'me' });
  for (const [i, k] of ['corn', 'corn', 'wheat', 'carrot'].entries()) {
    assert.equal(run({ t: 'buy', shop: 'Seed Shop', id: k + '_seed', n: 1 }, 0), '');
    assert.equal(run({ t: 'plant', i, j: 0, k }, 0), '');
  }
  assert.equal(run({ t: 'harvest', i: 0, j: 0 }, 20 * 60000), 'not ripe');
  for (let i = 0; i < 4; i++) assert.equal(run({ t: 'harvest', i, j: 0 }, 30 * 60000), '');
  assert.equal(run({ t: 'craft', id: 'corn_chowder' }, 31 * 60000), '');
  assert.equal(run({ t: 'use', id: 'corn_chowder' }, 31 * 60000), '');
  const gold = s.econ.gold;
  assert.equal(run({ t: 'build', k: 'windmill', i: 4, j: 4 }, 0), '');
  assert.equal(s.econ.gold, gold - BUILDS.windmill.cost);
  assert.equal(run({ t: 'build', k: 'windmill', i: 10, j: 10 }, 0), 'at the max');
  assert.equal(run({ t: 'plant', i: 5, j: 5, k: 'corn' }, 0), 'spot taken');
  assert.equal(run({ t: 'unbuild', i: 6, j: 6 }, 0), '');
  assert.equal(s.econ.gold, gold);
});

test('crops and decorations have a Blender model and a plain shape to fall back on', () => {
  const raw = readFileSync(new URL('../game/assets3d/props.glb', import.meta.url));
  const gj = JSON.parse(raw.subarray(20, 20 + raw.readUInt32LE(12)));
  const tris = new Map(gj.nodes.filter((n) => n.mesh !== undefined).map((n) => [n.name, gj.meshes[n.mesh].primitives.reduce((t, p) => t + gj.accessors[p.indices].count / 3, 0)]));
  for (const k of Object.keys(CROPS)) for (const id of [`crop_${k}`, `crop_${k}_young`]) assert.ok(tris.get(id) > 0 && tris.get(id) <= 1200, `${id}: ${tris.get(id)}`);
  const GEOS = new Set([...read('game/world3d/index.html').match(/const GEO = \{([\s\S]*?)\n\};/)[1].matchAll(/(\w+): new/g)].map((m) => m[1]));
  let n = 0;
  const put = (kind, geo, color, ...v) => { n++; assert.ok(['toon', 'glow'].includes(kind) && GEOS.has(geo), geo); assert.match(color, /^#[0-9a-f]{6}$/); assert.ok(v.every(Number.isFinite)); };
  const shapes = decorShapes(put), old = ['altar', 'clubhouse', 'scarecrow'];
  for (const k of Object.keys(BUILDS).filter((b) => !old.includes(b))) {
    assert.ok(tris.has(k === 'lamp' ? 'streetlamp' : k), k);
    shapes[k]();
  }
  for (const f of Object.values(CROP_SHAPES)) { f(put, false); f(put, true); }
  assert.ok(n > 100);
});
