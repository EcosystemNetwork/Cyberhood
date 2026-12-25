import test from 'node:test';
import assert from 'node:assert/strict';
import { CAPITAL as C, CAPITAL_SIZE, GUARD_POSTS, PATROLS, STROLLS, CITY_KINDS } from '../game/world3d/capital.js';

const [W, H] = CAPITAL_SIZE;
const grid = Array.from({ length: H }, () => Array(W).fill(null));
const clashes = [];
for (const [key, x, y, w, h, , turn] of C.objects) for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) {
  if (key === 'gatehouse' && (Math.abs(Math.sin(turn)) > 0.7 ? j - y >= 3 && j - y < 9 : i - x >= 3 && i - x < 9)) continue; // the passage
  if (i < 0 || j < 0 || i >= W || j >= H || grid[j][i]) clashes.push(`${key} on ${grid[j]?.[i]} at ${i},${j}`);
  else grid[j][i] = key;
}
const planks = (x, y) => C.planks.some(([a, b, c, d]) => x >= a && x <= c && y >= b && y <= d);
const open = (x, y) => x >= 0 && y >= 0 && x < W && y < H && !grid[y][x] && !(C.sea(x + 0.5, y + 0.5) && !planks(x, y));
const seen = new Set();
{
  const q = [[C.start.x, C.start.y]];
  while (q.length) { const [x, y] = q.pop(), k = `${x},${y}`; if (seen.has(k) || !open(x, y)) continue; seen.add(k); q.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]); }
}
const reach = (x, y) => seen.has(`${Math.floor(x)},${Math.floor(y)}`);

test('nothing in the city plan overlaps or leaves the map', () => assert.deepEqual(clashes, []));
test('no building stands in the moat', () => {
  const wet = C.objects.filter(([, x, y, w, h]) => { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (C.sea(i + 0.5, j + 0.5)) return true; return false; });
  assert.deepEqual(wet.map((o) => o.slice(0, 3)), []);
});
test('every door, arrival spot and guard post can be reached from the south gate', () => {
  for (const d of C.doors) assert.ok(reach(d.x, d.y), `door ${d.name}`);
  for (const [k, p] of Object.entries(C.arrive)) assert.ok(reach(p.x, p.y), `arrive ${k}`);
  for (const [x, y] of GUARD_POSTS) assert.ok(reach(x, y), `post ${x},${y}`);
});
test('you can walk up to the front of every named building', () => {
  for (const [key, x, y, w, h, name, t] of C.objects) if (name) assert.ok(reach(x + w / 2 + Math.sin(t) * (w / 2 + 0.7), y + h / 2 + Math.cos(t) * (h / 2 + 0.7)), `${key} ${name}`);
});
test('patrols and strolls never cross a wall', () => {
  const legs = [...PATROLS.flatMap(({ path }) => path.map((p, i) => [...p, ...path[(i + 1) % path.length]])), ...STROLLS];
  for (const [x1, y1, x2, y2] of legs) {
    const n = Math.ceil(Math.hypot(x2 - x1, y2 - y1) * 4) || 1;
    for (let i = 0; i <= n; i++) { const x = x1 + (x2 - x1) * i / n, y = y1 + (y2 - y1) * i / n; assert.ok(reach(x, y), `leg ${[x1, y1, x2, y2]} blocked at ${x.toFixed(1)},${y.toFixed(1)} by ${grid[Math.floor(y)]?.[Math.floor(x)]}`); }
  }
});
test('the wall ring is closed: nothing gets out except through a gate', () => {
  const gates = C.objects.filter(([k]) => k === 'gatehouse');
  assert.equal(gates.length, 4);
  const shut = new Set(seen); // walk again with the outer gates shut
  shut.clear();
  const isGate = (x, y) => gates.some(([, a, b, w, h]) => b !== 48 && x >= a && x < a + w && y >= b && y < b + h), q = [[C.start.x, C.start.y]];
  while (q.length) { const [x, y] = q.pop(), k = `${x},${y}`; if (shut.has(k) || !open(x, y) || isGate(x, y)) continue; shut.add(k); q.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]); }
  assert.ok(!shut.has('68,100'));
});
test('every kind used has a size', () => {
  for (const [key, , , w, h, , t] of C.objects) if (CITY_KINDS[key]) { const k = CITY_KINDS[key], s = Math.abs(Math.sin(t)) > 0.7; assert.deepEqual([w, h], s ? [k.h, k.w] : [k.w, k.h], key); }
});
