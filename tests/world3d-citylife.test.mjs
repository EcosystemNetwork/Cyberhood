import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { CAPITAL as C, CAPITAL_SIZE, GUARD_POSTS, PATROLS, STROLLS } from '../game/world3d/capital.js';
import * as PEOPLE from '../game/world3d/capital_people.js';
import { createCityLife } from '../game/world3d/citylife.js';

const { ITEMS } = createRequire(import.meta.url)('../game/items.js');
const { KEEPERS, KEEPER_TURN, GUARD_LOOKS, GUARD_LINES, CITIZEN_LOOKS, CITIZEN_LINES } = PEOPLE;

// the blocked grid, built the way world3d-capital.test.mjs and index.html do
const [W, H] = CAPITAL_SIZE;
const grid = Array.from({ length: H }, () => Array(W).fill(null));
for (const [key, x, y, w, h, , turn] of C.objects) for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) {
  if (key === 'gatehouse' && (Math.abs(Math.sin(turn)) > 0.7 ? j - y >= 3 && j - y < 9 : i - x >= 3 && i - x < 9)) continue;
  grid[j][i] = key;
}
for (const [x, y] of [...C.trees, ...C.bushes]) if (grid[y]) grid[y][x] ||= 'plant';
const planks = (x, y) => C.planks.some(([a, b, c, d]) => x >= a && x <= c && y >= b && y <= d);
const inside = (x, y) => x >= 0 && y >= 0 && x < W && y < H;
const wet = (x, y) => C.sea(x + 0.5, y + 0.5) && !planks(x, y);
const bare = (x, y) => inside(x, y) && !grid[y][x] && !wet(x, y);
const taken = new Set(KEEPERS.map(([, , x, z]) => `${Math.floor(x)},${Math.floor(z)}`));
const isBlocked = (x, y) => !bare(x, y) || taken.has(`${x},${y}`);
const flood = (open) => {
  const seen = new Set(), q = [[C.start.x, C.start.y]];
  while (q.length) { const [x, y] = q.pop(), k = `${x},${y}`; if (seen.has(k) || !open(x, y)) continue; seen.add(k); q.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]); }
  return seen;
};
const seeded = (s) => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

function world({ seed = 1, ...more } = {}) {
  const heroes = new Set(), log = { built: 0, most: 0, frame: 0, perFrame: 0, looks: new Set() };
  const makeHero = (look) => {
    log.built++; log.perFrame = Math.max(log.perFrame, ++log.frame); log.looks.add(look);
    const h = { root: { visible: true, position: { x: 0, y: 0, z: 0, set(x, y, z) { this.x = x; this.y = y; this.z = z; } }, rotation: { y: 0 } }, update() {}, emote() {} };
    heroes.add(h); log.most = Math.max(log.most, heroes.size);
    return h;
  };
  const life = createCityLife({ makeHero, removeHero: (h) => assert.ok(heroes.delete(h)), rng: seeded(seed), posts: GUARD_POSTS, patrols: PATROLS, strolls: STROLLS, isBlocked, ...more });
  return { life, heroes, log };
}
const DT = 1 / 30, ctxAt = (x, z, night = 0, viewDist = 45) => ({ px: x, pz: z, cx: x, cz: z + 8, viewDist, night });
// the player walks the city: gate, square, bank, market, castle
const TOUR = [[67, 118], [67, 72], [58, 69], [31, 69], [31, 88], [50, 88.5], [67, 88.5], [68, 60], [68, 40], [68, 60], [105, 69], [106.5, 35]];
function tour(t, speed = 4) {
  let d = (t * speed) % TOUR.reduce((a, p, i) => a + (i ? Math.hypot(p[0] - TOUR[i - 1][0], p[1] - TOUR[i - 1][1]) : 0), 0);
  for (let i = 1; i < TOUR.length; i++) { const [a, b] = [TOUR[i - 1], TOUR[i]], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (d <= l) return [a[0] + (b[0] - a[0]) * d / l, a[1] + (b[1] - a[1]) * d / l]; d -= l; }
  return TOUR[0];
}

test('keepers stand on free tiles you can walk to, and block no door, street or gate', () => {
  const open = flood((x, y) => !isBlocked(x, y)), streets = [...STROLLS, ...PATROLS.flatMap(({ path }) => path.map((p, i) => [...p, ...path[(i + 1) % path.length]]))];
  assert.equal(taken.size, KEEPERS.length, 'one keeper to a tile');
  for (const [name, sub, x, z, look, line] of KEEPERS) {
    const tx = Math.floor(x), tz = Math.floor(z);
    assert.ok(bare(tx, tz), `${name} on ${grid[tz][tx]}`);
    assert.ok([[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => open.has(`${tx + a},${tz + b}`)), `${name} out of reach`);
    assert.ok(sub && line && line.length < 120 && look.equipment, name);
    for (const d of C.doors) assert.ok(tx < d.x || tx >= d.x + d.w || Math.abs(tz - d.y) > 2, `${name} in the way of ${d.name}`);
    for (const p of Object.values(C.arrive)) assert.ok(Math.hypot(p.x - tx, p.y - tz) > 1, `${name} on an arrival spot`);
    for (const [a, b] of GUARD_POSTS) assert.ok(Math.hypot(a - x, b - z) > 1, `${name} by a post`);
    for (const [x1, y1, x2, y2] of streets) {
      const l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2, f = Math.max(0, Math.min(1, ((x - x1) * (x2 - x1) + (z - y1) * (y2 - y1)) / l2));
      assert.ok(Math.hypot(x1 + (x2 - x1) * f - x, y1 + (y2 - y1) * f - z) > 1.2, `${name} stands in a street`);
    }
  }
  for (const n of Object.keys(KEEPER_TURN)) assert.ok(KEEPERS.some(([k]) => k === n), n);
});
test('every named building has a keeper beside its front, not before the middle of it', () => {
  for (const [key, x, y, w, h, name, t] of C.objects) if (name) {
    const fx = x + w / 2 + Math.sin(t) * w / 2, fz = y + h / 2 + Math.cos(t) * h / 2, half = (Math.abs(Math.sin(t)) > 0.7 ? h : w) / 2;
    const near = KEEPERS.map(([n, , a, b]) => ({ n, out: (a - fx) * Math.sin(t) + (b - fz) * Math.cos(t), side: Math.abs((a - fx) * Math.cos(t) - (b - fz) * Math.sin(t)) }))
      .filter((k) => k.out > -2 && k.out < 2 && k.side < half + 1.2);
    assert.ok(near.length, `${key} ${name} has nobody`);
    for (const k of near) assert.ok(k.side >= 1, `${k.n} blocks the front of ${name}`);
  }
});
test('every look uses items that exist, in the right slot', () => {
  for (const look of [...KEEPERS.map((k) => k[4]), ...GUARD_LOOKS, ...CITIZEN_LOOKS]) {
    assert.ok(look.skin >= 0 && look.skin < 5 && look.hc >= 0 && look.hc < 6 && ['short', 'long', 'bald'].includes(look.hs));
    for (const [slot, id] of Object.entries(look.equipment)) assert.equal(ITEMS[id]?.slot, slot, id);
    assert.ok(!look.equipment.pet, 'pets live outside the hero and would not hide with it');
  }
  assert.ok(GUARD_LINES.length > 5 && CITIZEN_LINES.length > 8);
});

test('five minutes: nobody on a blocked tile, no jumps, the hero pool holds', () => {
  const { life, heroes, log } = world();
  assert.equal(life.list.filter((p) => p.kind === 'citizen').length, 30);
  assert.equal(life.list.filter((p) => p.kind === 'guard').length, GUARD_POSTS.length + PATROLS.reduce((a, p) => a + p.size, 0));
  const was = life.list.map((p) => ({ x: p.x, z: p.z, h: p.heading })), went = life.list.map(() => 0);
  let shown = 0, flips = 0, vis = life.list.map(() => false);
  for (let f = 0; f < 9000; f++) {
    log.frame = 0;
    const [x, z] = tour(f * DT);
    life.update(DT, f * DT * 1000, ctxAt(x, z, f > 6000 ? 1 : 0));
    let n = 0;
    life.list.forEach((p, i) => {
      if (isBlocked(Math.floor(p.x), Math.floor(p.z))) assert.fail(`${p.name} on ${grid[Math.floor(p.z)][Math.floor(p.x)]} at ${p.x.toFixed(2)},${p.z.toFixed(2)}, frame ${f}`);
      const d = Math.hypot(p.x - was[i].x, p.z - was[i].z), w = Math.abs(Math.atan2(Math.sin(p.heading - was[i].h), Math.cos(p.heading - was[i].h)));
      if (!(d < 4.5 * DT)) assert.fail(`${p.name} jumped ${d}`);
      if (!(w < 7.5 * DT)) assert.fail(`${p.name} spun ${w}`);
      went[i] += d; was[i].x = p.x; was[i].z = p.z; was[i].h = p.heading;
      if (p.visible) n++;
      if (p.visible !== vis[i]) { flips++; vis[i] = p.visible; }
    });
    const on = [...heroes].filter((h) => h.root.visible).length;
    if (on !== n || on > 14) assert.fail(`${on} heroes shown, ${n} people visible`);
    shown = Math.max(shown, n);
  }
  assert.ok(log.most <= 14 && shown > 10, `${log.most} heroes, ${shown} shown`);
  assert.equal(log.perFrame, 1);
  assert.ok(log.looks.size <= GUARD_LOOKS.length + CITIZEN_LOOKS.length);
  life.list.forEach((p, i) => { if (p.kind === 'citizen') assert.ok(went[i] > 60, `${p.name} only walked ${went[i].toFixed(0)}`); });
  console.log(`# heroes built ${log.built}, visibility changes ${flips} in 5 minutes of a non-stop tour`);
  life.dispose();
  assert.equal(heroes.size, 0);
});
test('standing still, nobody flickers', () => {
  const { life } = world({ seed: 5 });
  const last = new Map();
  let quick = 0;
  for (let f = 0; f < 3600; f++) {
    life.update(DT, 0, ctxAt(67, 74));
    for (const p of life.list) { const l = last.get(p) || { v: p.visible, f: -999 }; if (l.v !== p.visible) { if (f > 60 && f - l.f < 30) quick++; l.v = p.visible; l.f = f; } last.set(p, l); }
  }
  assert.equal(quick, 0);
});
test('patrols keep their formation all the way round', () => {
  const { life } = world({ seed: 3 });
  const guards = life.list.filter((p) => p.kind === 'guard').slice(GUARD_POSTS.length);
  for (let f = 0; f < 6000; f++) {
    life.update(DT, 0, ctxAt(20, 25));
    let at = 0;
    for (const { size } of PATROLS) {
      for (let i = 1; i < size; i++) { const a = guards[at + i - 1], b = guards[at + i], d = Math.hypot(a.x - b.x, a.z - b.z); if (d < 0.5 || d > 1.35) assert.fail(`${a.name} and ${b.name} ${d.toFixed(2)} apart, frame ${f}`); }
      at += size;
    }
  }
});
test('a patrol halts for a player in its way, then goes round', () => {
  const { life } = world({ seed: 3 });
  const g = life.list[GUARD_POSTS.length];
  life.update(DT, 0, ctxAt(20, 25));
  const px = g.x + Math.sin(g.heading) * 4, pz = g.z + Math.cos(g.heading) * 4;
  let halted = 0, nearest = 9, x = g.x, z = g.z;
  for (let f = 0; f < 600; f++) {
    life.update(DT, 0, ctxAt(px, pz));
    if (Math.hypot(g.x - x, g.z - z) < 0.002) halted++;
    x = g.x; z = g.z; nearest = Math.min(nearest, Math.hypot(px - x, pz - z));
  }
  assert.ok(halted > 20 && halted < 200, `halted ${halted} frames`);
  assert.ok(nearest > 0.5, `came within ${nearest}`);
  assert.ok(Math.hypot(px - x, pz - z) > 5, 'marched on');
});
test('citizens step round a standing player, and stop to chat', () => {
  const { life } = world({ seed: 9 });
  let nearest = 9;
  const town = life.list.filter((p) => p.kind === 'citizen'), talked = new Set();
  for (let f = 0; f < 9000; f++) {
    life.update(DT, 0, ctxAt(30.5, 80));
    for (const p of town) { if (f > 150) nearest = Math.min(nearest, Math.hypot(p.x - 30.5, p.z - 80)); if (p.mate) talked.add(p); }
  }
  assert.ok(nearest > 0.45, `came within ${nearest}`);
  assert.ok(talked.size > 5, `${talked.size} talked`);
});
test('at night the streets empty and the patrols march on', () => {
  const { life, log } = world({ seed: 2 });
  let day = 0, late = 0;
  const out = () => life.list.filter((p) => p.kind === 'citizen' && !p.away).length;
  for (let f = 0; f < 300; f++) life.update(DT, 0, ctxAt(67, 100, 0));
  day = out();
  for (let f = 0; f < 6000; f++) { const [x, z] = tour(f * DT); life.update(DT, 0, ctxAt(x, z, 1)); }
  late = out();
  assert.equal(day, 30);
  assert.ok(late > 2 && late < 18, `${late} out at night`);
  assert.ok(log.looks.has(GUARD_LOOKS[1]), 'a lantern in every patrol');
  const g = life.list[GUARD_POSTS.length], x = g.x, z = g.z;
  for (let f = 0; f < 60; f++) life.update(DT, 0, ctxAt(20, 25, 1));
  assert.ok(Math.hypot(g.x - x, g.z - z) > 1);
});
test('the same seed gives the same city', () => {
  const run = () => { const { life } = world({ seed: 42 }); for (let f = 0; f < 1500; f++) { const [x, z] = tour(f * DT); life.update(DT, 0, ctxAt(x, z)); } return life.list.map((p) => [p.x, p.z, p.heading, p.name, p.line, p.visible]); };
  assert.deepEqual(run(), run());
});
test('a blocked patrol loop or a long frame does no harm', () => {
  const wall = (x, y) => isBlocked(x, y) || (y === 80 && x > 60 && x < 72);
  const { life } = world({ isBlocked: wall });
  for (let f = 0; f < 900; f++) { life.update(f % 50 ? DT : 3, 0, ctxAt(67, 85)); for (const p of life.list) assert.ok(!wall(Math.floor(p.x), Math.floor(p.z)), p.name); }
});
test('it is cheap', () => {
  const { life } = world();
  const n = 6000, t = [];
  for (let f = 0; f < n; f++) { const [x, z] = tour(f * DT), c = ctxAt(x, z), t0 = performance.now(); life.update(DT, 0, c); t.push(performance.now() - t0); }
  const mean = t.reduce((a, b) => a + b, 0) / n; t.sort((a, b) => a - b);
  console.log(`# update: ${mean.toFixed(4)} ms mean, ${t[n * 0.99 | 0].toFixed(4)} ms p99`);
  assert.ok(mean < 1, `${mean} ms`);
});
