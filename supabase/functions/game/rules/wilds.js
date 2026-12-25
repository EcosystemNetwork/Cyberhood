/* ============================================================================
   The Taproot Wilds: the deep forest's trails and places, the people who live
   there, the golden acorns, and the random encounters you stumble into.

   An encounter comes from how many you've had (sidePlan(n)), the same way in the
   browser and on the server, so the server knows where each step has to happen
   without being told. It checks that you could have walked there in the time, that
   you weren't too late, and pays at most SIDE_DAY of them a day, in bound gold
   (economy.js freeGold: spent in the game, never traded or withdrawn).

   The same file runs in the browser and on the server (tools/sync-edge-rules.mjs).
   Plain logic, no Three.js and no DOM. What you see is wildview.js.
   ============================================================================ */

/* ---------- the forest ---------- */
// [x1, z1, x2, z2, half width], in the stitched overworld's tiles; these join scenery.js's TRAILS
export const WILD_TRAILS = [
  [54, 31.4, 55, 22, 0.9], [55, 22, 62, 16, 0.9],                                       // the ruins up to the Elder Oak
  [62, 16, 73, 13, 0.9], [73, 13, 80, 12.3, 0.9], [84, 15.5, 88, 19, 0.9], [88, 19, 88, 25, 0.9], // past the Singing Stones, down to the camp
  [62, 16, 48, 12, 0.8], [48, 12, 38, 19, 0.8],                                         // the oak across to the Moonpond
  [31, 16.6, 27, 15, 0.7], [27, 15, 22, 14.4, 0.7], [22, 14.4, 12, 14.5, 0.8], [12, 14.5, 9, 25, 0.7], [9, 25, 13, 34, 0.7], [13, 34, 14.5, 37.5, 0.7], // the far west
  [75, 27.8, 75, 36, 0.9], [75, 36, 80, 42, 0.9], [80, 42, 68, 45, 0.8], [68, 45, 58, 43.5, 0.8], [58, 43.5, 52, 41, 0.8], [52, 41, 46.5, 43.2, 0.8],   // the southern loop
];
export const WILD_CLEARINGS = [[62, 12.5, 6.5], [84, 12, 6.2], [80, 43, 5.8], [58, 43, 5.6], [12, 14, 6]];
export const ELDER = { x: 62, z: 11, half: 1 }; // the Elder Oak: blocks the tiles this far round its middle
export const STONES = Array.from({ length: 5 }, (_, i) => { // the Singing Stones, in order round the ring
  const a = (i + 0.5) / 5 * Math.PI * 2;
  return [84 + Math.sin(a) * 3, 11.5 + Math.cos(a) * 3];
});
export const WILD_PLACES = [
  { id: 'oak', title: 'The Elder Oak', x: 62, z: 13, r: 6.5 },
  { id: 'stones', title: 'Singing Stones', x: 84, z: 12, r: 6 },
  { id: 'dell', title: 'Foxglove Dell', x: 80, z: 43, r: 6 },
  { id: 'wagon', title: 'The Lost Wagon', x: 58, z: 43, r: 6 },
  { id: 'rest', title: 'King\'s Rest', x: 12, z: 14, r: 6 },
];
// places scenery.js made: the names 'visit' quests know them by
const OLD_PLACES = { pond: ['Moonpond', 30, 20, 9.5], ruins: ['Old Ruins', 64.5, 30, 7.5], camp: ['Travellers\' Camp', 84.5, 30, 5.5], goblins: ['Goblin Camp', 31, 42, 6.5], hollow: ['Glowcap Hollow', 14.5, 40, 7] };
export const VISIT = Object.fromEntries([...Object.entries(OLD_PLACES).map(([id, [title, x, z, r]]) => [id, { title, x, z, r }]), ...WILD_PLACES.map((p) => [p.id, p])]);

const WILD_SCENERY = [
  ['stone_lantern', 65.5, 16.5], ['stone_lantern', 67.5, 12.5], ['mushroom_ring', 58.5, 10.5], ['log_seat', 57.5, 12.5, Math.PI / 2], ['mushroom_glow', 66.5, 9.5, 1],
  ...STONES.map(([x, z], i) => ['standing_stone', x, z, (i + 0.5) / 5 * Math.PI * 2 + Math.PI]), ['stone_lantern', 80.5, 15.5], ['mushroom_ring', 84, 11.5],
  ['fallen_tree', 77.5, 45.8, 0.4], ['log_seat', 83.5, 41.5, -1], ['mushroom_giant', 83.5, 46.5, 2], ['mushroom_ring', 80.5, 44.5],
  ['wagon', 58.5, 40.5, 0.8], ['crate', 56.5, 40.5], ['barrel', 60.5, 41.5], ['signpost', 55.5, 44.5], ['bones', 60.8, 44.6, 1],
  ['ruin_statue', 12.5, 10.5], ['ruin_column_broken', 9.5, 11.5, 1], ['ruin_column_broken', 15.5, 11.5, 2], ['chest', 12.5, 12.5], ['mushroom_glow', 8.5, 14.5],
];

// The people of the Wilds. Each gives the quests in quests.js with their id under `at`.
export const GIVERS = [
  { id: 'hazel', name: 'Ranger Hazel', sub: 'quests', x: 85.5, z: 28.5, line: 'These woods are bigger than they look. Walk with me?',
    look: { skin: 3, hc: 2, hs: 'long', equipment: { head: 'ranger_hood', body: 'ranger_tunic', rhand: 'hunter_bow', feet: 'leather_boots' } } },
  { id: 'bramble', name: 'Old Bramble', sub: 'quests', x: 64.5, z: 13.5, line: 'The oak drops gold for those who bother to look down.',
    look: { skin: 1, hc: 5, hs: 'long', equipment: { body: 'mage_robe', rhand: 'oak_staff' } } },
  { id: 'nim', name: 'Nim', sub: 'quests', x: 12.5, z: 39.5, line: 'Shh. The mushrooms are listening.',
    look: { skin: 2, hc: 4, hs: 'short', equipment: { head: 'wizard_hat', eyes: 'round_specs', lhand: 'lantern' } } },
];

// Twelve golden acorns, each found once ever.
export const ACORNS = [[58.5, 8.5], [66.5, 11.5], [87.5, 8.5], [77.5, 41.5], [82.5, 45], [54.5, 42.5], [15.5, 14.5], [9.5, 17.5], [17.5, 42.5], [31.5, 9.5], [68.5, 36], [33.5, 43.5]];
export const ACORN = { gold: 5, xp: 10, reach: 1.3 };

/** Adds the deep forest to the stitched world (after scenery.js dress()). */
export function dressWilds(world) {
  world.paths.push(...WILD_TRAILS);
  world.clearings.push(...WILD_CLEARINGS);
  world.scenery = [...(world.scenery || []), ...WILD_SCENERY];
  world.places = [...(world.places || []), ...WILD_PLACES];
  world.npcs.push(...GIVERS.map((g) => [g.name, g.sub, g.x, g.z, g.look, g.line]));
  world.elder = ELDER;
  world.wilds = true;
}
export const inWilds = (x, z) => x < 96 && z < 51;

/* ---------- random encounters ---------- */
export const SIDE_DAY = 12;        // paid encounters a day; after that you play for a little XP
export const SIDE_WAIT = 45000;    // ms between one ending and the next turning up
export const STEP_REACH = 2.6;     // tiles from a step's spot you can do it from
const SPRINT = 7.4 * 1.25;         // the fastest anyone moves, with frame-timing slack (economy.js)
const LATE = 8000;                 // ms of slack on a time limit: lag
export const THIEF_SPEED = 4.9;

// Where encounters begin: open ground in each place.
export const SITES = { ruins: [64.5, 30.5], oak: [62, 16], stones: [84, 15.5], dell: [80, 42], wagon: [58, 44], rest: [12.5, 14.5], hollow: [14.5, 38], camp: [84.5, 26.5] };
const COURSES = [ // along the trails, for races and runaway thieves
  [[62, 16], [73, 13], [80, 12.3], [84, 15.5], [88, 19], [88, 25]],
  [[80, 25.5], [75, 28], [75, 36], [80, 42], [68, 45], [58, 43.5]],
  [[46.5, 43.2], [43, 38], [39, 29], [47, 32.5], [54, 31.4], [55, 22], [62, 16]],
  [[12, 14.5], [22, 14.4], [31, 16.6], [38, 19], [48, 12], [62, 16]],
];
const DIRS = [['north', 0, -1], ['north-east', 0.7, -0.7], ['east', 1, 0], ['south-east', 0.7, 0.7], ['south', 0, 1], ['south-west', -0.7, 0.7], ['west', -1, 0], ['north-west', -0.7, -0.7]];
export const SIDE_KINDS = ['wisps', 'race', 'stray', 'dig', 'song', 'thief'];

function rng(seed) { // the same small generator as economy.js
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export const lengthOf = (path) => path.slice(1).reduce((s, [x, z], i) => s + Math.hypot(x - path[i][0], z - path[i][1]), 0);
/** The point `d` tiles along a path. */
export function along(path, d) {
  for (let i = 1; i < path.length; i++) {
    const [x0, z0] = path[i - 1], [x1, z1] = path[i], l = Math.hypot(x1 - x0, z1 - z0);
    if (d <= l || i === path.length - 1) { const t = Math.min(1, Math.max(0, d / l)); return [x0 + (x1 - x0) * t, z0 + (z1 - z0) * t]; }
    d -= l;
  }
  return path[0];
}
const offPath = (path, x, z) => { let best = Infinity; for (let d = 0, l = lengthOf(path); d <= l; d += 0.5) { const [a, b] = along(path, d); best = Math.min(best, Math.hypot(a - x, b - z)); } return best; };

/**
 * Encounter number `n`: { k, name, text, start: [x, z], spots: [[x, z]...], secs, any?, path?, seq? }
 * One step per spot, in order unless `any`. Every six in a row are all six kinds, shuffled.
 */
export function sidePlan(n) {
  const block = Math.floor(n / SIDE_KINDS.length), br = rng(block * 7919 + 11), kinds = [...SIDE_KINDS];
  for (let i = kinds.length - 1; i > 0; i--) { const j = Math.floor(br() * (i + 1)); [kinds[i], kinds[j]] = [kinds[j], kinds[i]]; }
  const k = kinds[n % SIDE_KINDS.length], r = rng(Math.imul(n + 1, 0x9e3779b1));
  const pick = (list) => list[Math.floor(r() * list.length)];
  if (k === 'wisps') {
    const site = pick(['ruins', 'oak', 'dell', 'rest', 'stones', 'hollow']), v = VISIT[site], turn = r() * 6.28;
    const spots = Array.from({ length: 6 }, (_, i) => { const a = turn + (i / 6) * 6.28, d = 2.2 + r() * 1.8; return [v.x + Math.sin(a) * d, v.z + Math.cos(a) * d]; });
    return { k, site, name: 'Runaway Wisps', text: 'Six wisps slipped out of their lantern. Catch them before they fade!', start: SITES[site], spots, secs: 50, any: true };
  }
  if (k === 'race') {
    const c = pick(COURSES), path = r() < 0.5 ? c : [...c].reverse(), spots = [];
    for (let d = 9, l = lengthOf(path); d < l + 4; d += 9) spots.push(along(path, Math.min(d, l)));
    return { k, name: 'Fox Run', text: 'A fox wants to race. Run through every ring before the time is up!', start: path[0], path, spots, secs: Math.round(lengthOf(path) / 5.2 + 1) };
  }
  if (k === 'stray') {
    const home = pick(['camp', 'oak', 'dell']), from = pick(['ruins', 'rest', 'wagon', 'stones', 'hollow'].filter((s) => s !== home));
    return { k, site: from, name: 'Lost Cub', text: `A fox cub is lost. Its cries come from near ${VISIT[from].title}. Find it and lead it back here.`, start: SITES[home], spots: [SITES[from], SITES[home]], secs: 240 };
  }
  if (k === 'dig') {
    const start = pick(['wagon', 'camp', 'ruins']), site = pick(['oak', 'dell', 'rest', 'stones'].filter((s) => s !== start)), v = VISIT[site], [dir, dx, dz] = pick(DIRS), d = 3;
    return { k, site, name: 'Torn Map', text: `A scrap of map: "Three paces ${dir} of the middle of ${v.title}." Dig there!`, start: SITES[start], spots: [[v.x + dx * d, v.z + dz * d]], secs: 300 };
  }
  if (k === 'song') {
    const seq = [];
    while (seq.length < 5) { const i = Math.floor(r() * 5); if (i !== seq[seq.length - 1]) seq.push(i); }
    return { k, site: 'stones', name: 'Song of the Stones', text: 'The stones are humming a tune. Watch which ones light up, then touch them in the same order.', start: SITES.stones, spots: seq.map((i) => STONES[i]), seq, secs: 120 };
  }
  const c = pick(COURSES), path = r() < 0.5 ? c : [...c].reverse();
  return { k, name: 'Stop, Thief!', text: 'A goblin is making off with a traveller\'s sack. Run it down before it gets away!', start: path[0], path, spots: [path[path.length - 1]], secs: Math.round(lengthOf(path) / THIEF_SPEED + path.length * 1.2 + 6) };
}
/** What encounter `n` pays. */
export function sidePay(n) {
  const r = rng(Math.imul(n + 3, 0x85ebca77));
  return { gold: 12 + Math.floor(r() * 14), xp: 25 + Math.floor(r() * 16), item: ['', 'health_potion', 'apple', 'smoke_bomb'][Math.floor(r() * 4)] };
}
export const TIRED_XP = 10; // an encounter past the day's SIDE_DAY

/* w: { n: encounters so far, side: { t0, done: [step, ...] } or null, next: ms the next one can start,
        day: [UTC day, paid that day], acorns: [index...], pos: [x, z, ms] } */
export const newWild = () => ({ n: 0, side: null, next: 0, day: [0, 0], acorns: [], pos: null });
export function normWild(w) {
  const o = newWild(), nat = (v) => Number.isSafeInteger(v) && v >= 0;
  if (!w || typeof w !== 'object') return o;
  if (nat(w.n)) o.n = w.n;
  if (Number.isFinite(w.next)) o.next = w.next;
  if (Array.isArray(w.day) && w.day.length === 2 && w.day.every(nat)) o.day = [...w.day];
  if (Array.isArray(w.acorns)) o.acorns = [...new Set(w.acorns.filter((i) => nat(i) && i < ACORNS.length))];
  if (Array.isArray(w.pos) && w.pos.length === 3 && w.pos.every(Number.isFinite)) o.pos = [...w.pos];
  if (w.side && Number.isFinite(w.side.t0) && Array.isArray(w.side.done)) o.side = { t0: w.side.t0, done: w.side.done.filter(nat) };
  return o;
}

/**
 * w_start {} · w_step { i, x?, z? } · w_quit {} · w_acorn { i } · w_visit { p }; all but w_quit carry `at`,
 * the browser's clock. `e` is the economy (gold, bound, xp, bag).
 * ctx: { now, dev, clock(at): is that clock believable, add(bag, id, n), quest(ev, key) }
 * Returns '' when it went through, else why not.
 */
export function wildAction(w, e, a, ctx) {
  const at = Number(a.at), now = ctx.now;
  const end = () => { w.n += 1; w.side = null; w.next = now + SIDE_WAIT; };
  if (a.t === 'w_quit') { if (!w.side) return 'nothing to quit'; end(); return ''; }
  if (!Number.isFinite(at) || !ctx.clock(at)) return 'too fast';
  // could you be at (x, z) by now, from where you last were?
  const go = (x, z, reach) => {
    if (!ctx.dev && w.pos && Math.hypot(x - w.pos[0], z - w.pos[1]) > Math.max(0, at - w.pos[2]) / 1000 * SPRINT + reach * 2) return false;
    w.pos = [x, z, at];
    return true;
  };
  const pay = (gold, xp) => { e.gold = (e.gold || 0) + gold; e.bound = (e.bound || 0) + gold; e.xp = (e.xp || 0) + xp; };
  switch (a.t) {
    case 'w_start': {
      if (w.side) return 'already on one';
      if (!ctx.dev && now < w.next - LATE) return 'too soon';
      const [x, z] = sidePlan(w.n).start;
      if (!go(x, z, STEP_REACH)) return 'moved too fast';
      w.side = { t0: at, done: [] };
      return '';
    }
    case 'w_step': {
      if (!w.side) return 'nothing to do';
      const p = sidePlan(w.n), i = a.i;
      if (at - w.side.t0 > p.secs * 1000 + LATE) return 'too late';
      if (!Number.isInteger(i) || !p.spots[i] || w.side.done.includes(i)) return 'bad step';
      if (!p.any && i !== w.side.done.length) return 'out of order';
      let [x, z] = p.spots[i];
      if (p.k === 'thief') { // caught anywhere along its way
        x = Number(a.x); z = Number(a.z);
        if (![x, z].every(Number.isFinite) || offPath(p.path, x, z) > 3) return 'bad step';
      }
      if (!go(x, z, STEP_REACH)) return 'moved too fast';
      w.side.done.push(i);
      if (w.side.done.length < p.spots.length) return '';
      const day = Math.floor(now / 86400000), paid = w.day[0] === day ? w.day[1] : 0;
      if (paid < SIDE_DAY) {
        const r = sidePay(w.n);
        pay(r.gold, r.xp);
        if (r.item) { if (!e.bag) e.bag = {}; ctx.add(e.bag, r.item, 1); }
        w.day = [day, paid + 1];
      } else pay(0, TIRED_XP);
      end();
      ctx.quest('side', p.k);
      return '';
    }
    case 'w_acorn': {
      const i = a.i;
      if (!Number.isInteger(i) || !ACORNS[i]) return 'no such acorn';
      if (w.acorns.includes(i)) return 'already found';
      if (!go(...ACORNS[i], ACORN.reach)) return 'moved too fast';
      w.acorns.push(i);
      pay(ACORN.gold, ACORN.xp);
      ctx.quest('acorn', '*');
      return '';
    }
    case 'w_visit': {
      const v = Object.prototype.hasOwnProperty.call(VISIT, a.p) ? VISIT[a.p] : null;
      if (!v) return 'no such place';
      if (!go(v.x, v.z, v.r)) return 'moved too fast';
      ctx.quest('visit', a.p);
      return '';
    }
  }
  return 'unknown action';
}
