// The Wilds (game/world3d/wilds.js): encounter plans, and what the server accepts for them.
import test from 'node:test';
import assert from 'node:assert/strict';
import { sidePlan, sidePay, SIDE_KINDS, SIDE_DAY, SIDE_WAIT, ACORNS, GIVERS, VISIT, STONES, WILD_TRAILS, normWild, newWild, dressWilds, lengthOf, TIRED_XP } from '../game/world3d/wilds.js';
import { TRAILS, PLACES, dress, footprint } from '../game/world3d/scenery.js';
import { QUESTS, progress, ready, normQuests } from '../game/world3d/quests.js';
import { applyAction, newEcon, normEcon, freeGold, BAG_ITEMS } from '../game/world3d/economy.js';

const T0 = 1_800_000_000_000;
function player({ dev = false } = {}) {
  const s = { econ: newEcon(), owned: [], farm: null }, ctx = { now: T0, dev, sent: T0, isGear: () => false, rand: () => 0.5 };
  // `dt` ms pass, for the player and the server alike
  const run = (a, dt = 0) => { ctx.now += dt; ctx.sent = ctx.now; return applyAction(s, { at: ctx.now, ...a }, ctx); };
  return { s, ctx, run, w: s.econ.wild };
}
const step = (n, i) => { const p = sidePlan(n); return { t: 'w_step', i, ...(p.k === 'thief' ? { x: p.path[1][0], z: p.path[1][1] } : {}) }; };
// plays encounter after encounter, taking a fair time over each step
function finish(q) {
  const n = q.w.n, p = sidePlan(n), each = Math.min(20000, p.secs * 900 / p.spots.length);
  assert.equal(q.run({ t: 'w_start' }, SIDE_WAIT), '', `start ${n}`);
  p.spots.forEach((_, i) => assert.equal(q.run(step(n, i), each), '', `${p.k} ${n} step ${i}`));
  return p;
}
const world = () => { const w = { paths: [], clearings: [], spawn: [], npcs: [] }; dress(w, { cave: {}, cave_b1: {}, cave_b2: {} }); dressWilds(w); return w; };

test('every six encounters are all six kinds, and plans never change', () => {
  for (let b = 0; b < 30; b++) assert.deepEqual(new Set(Array.from({ length: 6 }, (_, i) => sidePlan(b * 6 + i).k)), new Set(SIDE_KINDS));
  assert.deepEqual(sidePlan(17), sidePlan(17));
  for (let n = 0; n < 300; n++) { const p = sidePlan(n); assert.ok(p.spots.length && p.spots.flat().every(Number.isFinite) && p.secs > 6 && p.start.every(Number.isFinite)); assert.ok(!sidePay(n).item || BAG_ITEMS.has(sidePay(n).item)); }
});
test('races and thieves can be beaten on foot with some sprinting, not by strolling', () => {
  for (let n = 0; n < 200; n++) { const p = sidePlan(n); if (p.k !== 'race') continue; const v = lengthOf(p.path) / p.secs; assert.ok(v > 4.2 && v < 5.4, `${n}: ${v}`); }
});
test('a fair player finishes every kind and is paid in bound gold', () => {
  const q = player(), seen = new Set();
  let gold = 0;
  for (let i = 0; i < 12; i++) { gold += sidePay(q.w.n).gold; seen.add(finish(q).k); }
  assert.equal(seen.size, 6);
  assert.equal(q.s.econ.gold, gold);
  assert.equal(freeGold(q.s.econ), 0);
});
test('past the daily limit it pays a little XP only, until midnight UTC', () => {
  const q = player();
  q.w.day = [Math.floor(T0 / 86400000), SIDE_DAY];
  finish(q);
  assert.equal(q.s.econ.gold, 0); assert.equal(q.s.econ.xp, TIRED_XP);
  q.ctx.now += 86400000;
  finish(q);
  assert.ok(q.s.econ.gold > 0);
});
test('no teleporting, no skipping, no rushing, no lateness', () => {
  const far = [...Array(200).keys()].find((n) => sidePlan(n).k === 'race');
  const at = (n) => { const q = player(); q.w.n = n; assert.equal(q.run({ t: 'w_start' }), ''); return q; };
  assert.equal(at(far).run(step(far, 1), 1000), 'out of order');
  assert.equal(at(far).run(step(far, 0), 10), 'moved too fast');
  assert.equal(at(far).run(step(far, 0), 400000), 'too late');
  assert.equal(at(far).run({ t: 'w_start' }), 'already on one');
  const thief = [...Array(200).keys()].find((n) => sidePlan(n).k === 'thief');
  assert.equal(at(thief).run({ t: 'w_step', i: 0, x: 150, z: 100 }, 5000), 'bad step');
  assert.equal(at(thief).run({ t: 'w_step', i: 0 }, 5000), 'bad step');
  const q = at(far); assert.equal(q.run({ t: 'w_quit' }), ''); assert.equal(q.w.n, far + 1); assert.equal(q.run({ t: 'w_start' }), 'too soon');
  assert.equal(q.run({ t: 'w_start', at: q.ctx.now + 60000 }), 'too fast', 'a clock running ahead');
  assert.equal(q.run({ t: 'w_quit' }), 'nothing to quit');
});
test('each acorn pays once, and you have to walk between them', () => {
  const q = player();
  assert.equal(q.run({ t: 'w_acorn', i: 0 }), '');
  assert.equal(q.run({ t: 'w_acorn', i: 0 }), 'already found');
  assert.equal(q.run({ t: 'w_acorn', i: 6 }, 100), 'moved too fast');
  assert.equal(q.run({ t: 'w_acorn', i: 6 }, 30000), '');
  for (const i of [-1, 99, 'x', undefined]) assert.equal(q.run({ t: 'w_acorn', i }), 'no such acorn');
  q.run({ t: 'q_take', id: 'acorns_few' });
  assert.equal(q.s.econ.qlog.on.acorns_few, 2, 'the ones you already had count');
});
test('Trailblazer wants six different places', () => {
  const q = player(), log = q.s.econ.qlog;
  assert.equal(q.run({ t: 'q_take', id: 'trailblazer' }), '');
  for (const p of ['pond', 'pond', 'camp', 'ruins']) assert.equal(q.run({ t: 'w_visit', p }, 60000), '');
  assert.equal(progress(log, 'trailblazer'), 2);
  assert.equal(q.run({ t: 'q_claim', id: 'trailblazer' }), 'not finished');
  for (const p of ['oak', 'stones', 'dell', 'wagon']) q.run({ t: 'w_visit', p }, 60000);
  assert.ok(ready(log, 'trailblazer') && ready(normQuests(log), 'trailblazer'));
  assert.equal(q.run({ t: 'q_claim', id: 'trailblazer' }), '');
  assert.equal(q.run({ t: 'w_visit', p: 'constructor' }), 'no such place');
});
test('quests name real givers and places; encounters count for them', () => {
  for (const [id, Q] of Object.entries(QUESTS)) {
    if (Q.at) assert.equal(GIVERS.find((g) => g.id === Q.at)?.name, Q.giver, id);
    if (Q.goal.ev === 'visit') for (const k of [].concat(Q.goal.key)) assert.ok(VISIT[k], `${id}: ${k}`);
    if (Q.goal.each) assert.equal(Q.goal.n, Q.goal.key.length);
  }
  const q = player(); q.run({ t: 'q_take', id: 'odd_jobs' });
  for (let i = 0; i < 3; i++) finish(q);
  assert.equal(q.run({ t: 'q_claim', id: 'odd_jobs' }), '');
});
test('saved state is cleaned, and older saves get a fresh one', () => {
  assert.deepEqual(normWild({ n: -1, side: { t0: 'x' }, acorns: [1, 1, 99, 'a'], day: 3, pos: [1] }), { ...newWild(), acorns: [1] });
  assert.deepEqual(normEcon({ gold: 1 }).wild, newWild());
});
test('the new trails join the old ones, and nothing solid stands in any of them or under an acorn or a person', () => {
  const w = world(), key = (x, y) => `${x},${y}`, all = [...TRAILS, ...WILD_TRAILS], reached = [[48, 58]];
  const segs = new Set(all);
  for (let grew = true; grew;) { grew = false; for (const s of segs) if (reached.some(([x, y]) => distTo(x, y, s) < 1.6)) { for (let t = 0; t <= 1; t += 0.02) reached.push([s[0] + (s[2] - s[0]) * t, s[1] + (s[3] - s[1]) * t]); segs.delete(s); grew = true; } else if (Math.hypot(s[0] - 84, s[1] - 15.5) < 0.1 && reached.some(([x, y]) => Math.hypot(x - 80, y - 12.3) < 1)) { reached.push([84, 15.5]); grew = true; } }
  assert.equal(segs.size, 0, 'a trail starts nowhere');
  const solid = new Map(), clash = [];
  for (const p of w.scenery) for (const [x, z] of footprint(p)) { if (solid.has(key(x, z))) clash.push([p, solid.get(key(x, z))]); solid.set(key(x, z), p); }
  assert.deepEqual(clash, []);
  for (let z = 10; z <= 12; z++) for (let x = 61; x <= 63; x++) solid.set(key(x, z), 'the oak');
  for (const [x1, y1, x2, y2] of WILD_TRAILS) for (let t = 0; t <= 1; t += 0.01) { const k = key(Math.floor(x1 + (x2 - x1) * t), Math.floor(y1 + (y2 - y1) * t)); assert.ok(!solid.has(k), `${solid.get(k)} stands in the trail at ${k}`); }
  for (const [x, z] of [...ACORNS, ...GIVERS.map((g) => [g.x, g.z])]) assert.ok(!solid.has(key(Math.floor(x), Math.floor(z))), `${solid.get(key(Math.floor(x), Math.floor(z)))} at ${x},${z}`);
  assert.equal(PLACES.length, 7, 'scenery.js keeps its own lists');
  assert.equal(STONES.length, 5);
});
function distTo(x, y, [x1, y1, x2, y2]) { const dx = x2 - x1, dy = y2 - y1, t = Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy))); return Math.hypot(x - x1 - dx * t, y - y1 - dy * t); }
