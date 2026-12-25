// Highcrown's shops (shops.js) and rooms (capital_rooms.js): what is sold exists and is priced
// safely, and every room can be walked.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { SHOPS, SELL, RECIPES, CONSUMABLES } from '../game/world3d/shops.js';
import { applyAction, newEcon, shopPrice, BAG_ITEMS, NON_IMPORTABLE } from '../game/world3d/economy.js';
import { CAPITAL } from '../game/world3d/capital.js';
import { CAPITAL_ROOMS } from '../game/world3d/capital_rooms.js';

const GAME = createRequire(import.meta.url)('../game/items.js');
const KEEPERS = { 'Crumb & Crown Bakery': 'Marta', "Threadneedle's Tailors": 'Osric', "Hobb's Butchery": 'Hobb', 'Moonwort Apothecary': 'Sister Yew',
  'The Gilded Ring': 'Lysa', 'Quill & Candle Books': 'Emeric', 'Royal Armoury': 'Dame Hild', 'The Crowned Stag': 'Pella' };
const FOODS = ['bread', 'cheese', 'mulled_cider', 'sausage', 'honey_cake', 'meat_pie', 'stew', 'roast_fowl'];

/* ---------- shops ---------- */
test('each capital shop is a building in the city, with its keeper', () => {
  const names = CAPITAL.objects.map((o) => o[5]);
  for (const [name, keeper] of Object.entries(KEEPERS)) {
    assert.equal(SHOPS[name]?.keeper, keeper, name);
    assert.ok(SHOPS[name].greeting && SHOPS[name].stock.length, name);
    assert.equal(names.filter((n) => n === name).length, 1, `${name} in capital.js`);
  }
  for (const n of ['Royal Bank', "Merchants' Guild"]) assert.ok(!(n in SHOPS), `${n} sells nothing`);
});

test('every shop stocks only real things, once each, at a whole price', () => {
  for (const [name, { stock }] of Object.entries(SHOPS)) {
    assert.equal(new Set(stock.map(([id]) => id)).size, stock.length, name);
    for (const [id, price] of stock) {
      assert.ok(GAME.ITEMS[id] || BAG_ITEMS.has(id), `${name}: ${id}`);
      assert.ok(Number.isInteger(price) && price > 0, `${name}: ${id}`);
    }
  }
});

test('the server sells everything the capital stocks, at the listed price', () => {
  const isGear = (id) => !!GAME.ITEMS[id];
  for (const shop of Object.keys(KEEPERS)) for (const [id, price] of SHOPS[shop].stock) {
    const s = { econ: newEcon(), owned: [], farm: null }, ctx = { now: Date.UTC(2026, 0, 5), isGear, owner: 'Hero' };
    s.econ.gold = price - 1;
    assert.equal(applyAction(s, { t: 'buy', shop, id, n: 1 }, ctx), 'not enough gold', id);
    s.econ.gold = price;
    assert.equal(applyAction(s, { t: 'buy', shop, id, n: 1 }, ctx), '', `${shop}: ${id}`);
    assert.equal(s.econ.gold, 0);
    if (isGear(id)) { assert.deepEqual(s.owned, [id]); continue; }
    assert.equal(s.econ.bag[id], 1);
    if (id in SELL) { assert.equal(applyAction(s, { t: 'sell', id, n: 1 }, ctx), ''); assert.ok(s.econ.gold < price, id); }
  }
});

test('the capital never undercuts the town, and sells nothing that can go on-chain', () => {
  for (const shop of Object.keys(KEEPERS)) for (const [id, price] of SHOPS[shop].stock) {
    assert.ok(!NON_IMPORTABLE.has(id), id);
    const town = Object.keys(SHOPS).filter((s) => !(s in KEEPERS)).map((s) => shopPrice(s, id)).filter(Boolean);
    if (town.length) assert.ok(price >= Math.min(...town), `${id} is cheaper than anywhere in Taproot`);
  }
});

/* The cheapest gold anything can be had for by buying alone: its lowest shop price, or a recipe
   whose every part can itself be bought (repeated until nothing gets cheaper). */
const boughtCost = (() => {
  const cost = {};
  for (const { stock } of Object.values(SHOPS)) for (const [id, p] of stock) cost[id] = Math.min(cost[id] ?? Infinity, p);
  for (let changed = true; changed;) {
    changed = false;
    for (const r of RECIPES) {
      const c = (Object.entries(r.needs).reduce((sum, [id, n]) => sum + n * (cost[id] ?? Infinity), r.gold || 0)) / (r.qty || 1);
      if (c < (cost[r.id] ?? Infinity) - 1e-9) { cost[r.id] = c; changed = true; }
    }
  }
  return cost;
})();

test('nothing sells for as much as it can be bought or crafted from bought goods for', () => {
  const bad = Object.entries(SELL).filter(([id, pay]) => pay >= (boughtCost[id] ?? Infinity)).map(([id, pay]) => `${id}: costs ${boughtCost[id]}, sells for ${pay}`);
  assert.deepEqual(bad, []);
});

test('no recipe is worth more than bought goods put into it, whatever the rest came from', () => {
  // every part a shop stocks counts at its price, and a part found in the wild at what it would have sold for
  const bad = RECIPES.filter((r) => Object.keys(r.needs).some((id) => boughtCost[id] !== undefined)).filter((r) => {
    const spent = Object.entries(r.needs).reduce((sum, [id, n]) => sum + n * (boughtCost[id] ?? SELL[id] ?? 0), r.gold || 0);
    return (SELL[r.id] || 0) * (r.qty || 1) >= spent;
  });
  assert.deepEqual(bad.map((r) => r.id), []);
});

test('food heals less for its gold than a Health Potion, and has a name and an emoji', () => {
  const price = Object.fromEntries(Object.keys(KEEPERS).flatMap((s) => SHOPS[s].stock));
  const potion = CONSUMABLES.health_potion.heal / shopPrice('Potion Shop', 'health_potion');
  for (const id of FOODS) {
    const c = CONSUMABLES[id];
    assert.ok(c.name && /\p{Extended_Pictographic}/u.test(c.emoji) && c.heal > 0 && !c.smoke, id);
    assert.ok(c.heal / price[id] < potion, `${id}: ${c.heal / price[id]} HP a gold against ${potion}`);
    assert.ok(id in SELL && !GAME.ITEMS[id], id);
  }
  // one id keeps one price across the capital
  for (const s of Object.keys(KEEPERS)) for (const [id, p] of SHOPS[s].stock) assert.equal(p, price[id], id);
});

/* ---------- rooms ---------- */
const FOOTPRINT = { throne: [3, 2], long_table: [4, 2], pew: [3, 1], altar: [3, 1], pillar: [1, 1], candelabra: [1, 1], bar_counter: [4, 1], keg_rack: [2, 1], round_table: [2, 2],
  armour_stand: [1, 1], wall_banner: [1, 1], stained_window: [2, 1], fireplace: [2, 1], shelf: [2, 1], table: [2, 2], barrel: [1, 1], chest: [1, 1], crate: [1, 1] };

/** The room as index.html blocks it: a ring of wall with the way out, the furniture, the people. */
function plan(A) {
  const [W, H] = A.size, [g0, g1] = A.exits[0].range, clashes = [];
  const grid = Array.from({ length: H }, (_, y) => Array.from({ length: W }, (_, x) => (x === 0 || y === 0 || x === W - 1 || (y === H - 1 && (x < g0 || x > g1)) ? 'wall' : null)));
  const fill = (what, x, y) => { if (!Number.isInteger(x) || !Number.isInteger(y) || grid[y]?.[x] !== null) clashes.push(`${what} on ${grid[y]?.[x]} at ${x},${y}`); else grid[y][x] = what; };
  for (const [key, x, y, w, h] of A.objects) for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) fill(key, i, j);
  for (const [name, , x, y] of A.npcs) fill(name, Math.floor(x), Math.floor(y));
  const seen = new Set(), q = [[A.start.x, A.start.y]];
  while (q.length) { const [x, y] = q.pop(), k = `${x},${y}`; if (seen.has(k) || grid[y]?.[x] !== null) continue; seen.add(k); q.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]); }
  return { clashes, grid, seen, reach: (x, y) => seen.has(`${Math.floor(x)},${Math.floor(y)}`) };
}

test('the three rooms have the shape index.html expects', () => {
  assert.deepEqual(Object.keys(CAPITAL_ROOMS), ['throne', 'cathedral', 'stag']);
  for (const [id, A] of Object.entries(CAPITAL_ROOMS)) {
    assert.ok(A.indoor && A.title && A.treeKind(0, 0));
    for (const k of ['paths', 'ponds', 'tall', 'bushes', 'stumps', 'flowers', 'trees', 'spawn']) assert.deepEqual(A[k], [], `${id}.${k}`);
    assert.equal(A.exits.length, 1);
    assert.equal(A.exits[0].edge, 's');
    assert.equal(A.exits[0].name, 'Highcrown');
    assert.equal(A.exits[0].href, `/game/world3d/?area=capital&from=${id}`);
    assert.ok(CAPITAL.arrive[id] && CAPITAL.doors.some((d) => d.href.includes(`area=${id}&`)), `${id} has a door in the city`);
    for (const [key, , , w, h] of A.objects) assert.deepEqual([w, h], FOOTPRINT[key], key);
  }
});

test('nothing in a room overlaps, and all of it can be walked to', () => {
  for (const [id, A] of Object.entries(CAPITAL_ROOMS)) {
    const { clashes, reach, seen } = plan(A), [g0, g1] = A.exits[0].range;
    assert.deepEqual(clashes, [], id);
    assert.ok(reach(A.start.x, A.start.y), `${id} start`);
    assert.ok(reach(A.arrive.capital.x, A.arrive.capital.y), `${id} arrive`);
    for (let x = g0; x <= g1; x++) assert.ok(reach(x, A.size[1] - 1), `${id} way out at ${x}`);
    // you can stand in front of everyone, near enough for them to speak (2.4 tiles): the tile before them, or across a counter
    for (const [name, , x, y] of A.npcs) assert.ok([1, 2].some((d) => reach(x, y + d)), `${id}: the front of ${name}`);
    const spare = A.size.reduce((a, b) => a * b, 1);
    assert.ok(seen.size > spare * 0.3, `${id} has room to walk`);
  }
});

test('the bar opens the Crowned Stag, with Pella behind it', () => {
  const A = CAPITAL_ROOMS.stag, bar = A.objects.filter((o) => o[5]);
  assert.deepEqual(bar.map((o) => [o[0], o[5]]), [['bar_counter', 'The Crowned Stag']]);
  const [, x, y, w, h, , turn] = bar[0], spot = [x + w / 2 + Math.sin(turn || 0) * (h / 2 + 0.7), y + h / 2 + Math.cos(turn || 0) * (h / 2 + 0.7)]; // shopSpots in index.html
  assert.ok(plan(A).reach(...spot));
  const [, , px, py] = A.npcs.find(([n]) => n === SHOPS['The Crowned Stag'].keeper);
  assert.ok(Math.hypot(px - spot[0], py - spot[1]) < 2.4);
});

test('everyone in the rooms wears things that exist, and says something short', () => {
  for (const A of Object.values(CAPITAL_ROOMS)) for (const [name, sub, , , look, line] of A.npcs) {
    assert.ok(look.skin >= 0 && look.skin < 5 && look.hc >= 0 && look.hc < 6 && ['short', 'long', 'bald'].includes(look.hs), name);
    for (const [slot, id] of Object.entries(look.equipment)) assert.ok(GAME.ITEMS[id] && GAME.fits(GAME.ITEMS[id], slot), `${name}: ${id} in ${slot}`);
    assert.ok(sub && line && line.length <= 100, `${name}: ${line.length}`);
  }
});
