/* ============================================================================
   citylife.js: the watch and the townsfolk of Highcrown.

     const life = createCityLife({ makeHero, removeHero, rng, posts, patrols, strolls, people, isBlocked });
     each frame: life.update(dt, now, { px, pz, cx, cz, viewDist, night });
     life.list -> [{ x, z, heading, name, sub, line, kind: 'guard' | 'citizen', visible }]

   Everyone is simulated all the time as plain numbers; that is cheap. Heroes are not (about 77
   draw calls each), so at most maxHeroes exist, lent to whoever is nearest the player. They are
   built one a frame at most, only when needed. A citizen without a hero has no fixed look: they
   take whichever citizen hero is spare. A guard always needs a guard's.

   `visible` means "has a hero on screen": ignore entries where it is false (some are at home for
   the night). `people` may be the capital_people.js module, or part of it, plus `citizens`, the
   number of townsfolk. No three.js in here: hero.root is only moved, turned and hidden.
   ============================================================================ */
import * as PEOPLE from './capital_people.js';

const TAU = Math.PI * 2, STEP = 0.1;
const WALK = 0, PAUSE = 1, CHAT = 2;
const PATROL_V = 1.45, FILE = 1.25, PAIR = 0.36; // marching speed, gap in file, half the gap abreast
const BODY = 0.2;                                // half a person's width, kept out of blocked tiles
// hero3d.js strides are short at a stroll and its cadence follows dt. Feeding it a slower clock makes
// it take fewer, longer steps over the same ground. Kept under 3, where it starts kicking up dust.
const GAIT_V = 2.6;
const REBUILD_NEAR = 16;
const wrap = (a) => a - TAU * Math.round(a / TAU);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

export function createCityLife({
  makeHero, removeHero = (h) => { h.dispose && h.dispose(); h.root.removeFromParent && h.root.removeFromParent(); },
  rng = Math.random, posts = [], patrols = [], strolls = [], people = {}, isBlocked = () => false, maxHeroes = 14,
}) {
  const DATA = { citizens: 30, ...PEOPLE, ...people };
  const pick = (a) => a[Math.floor(rng() * a.length)];
  const span = (a, b) => a + rng() * (b - a);
  const tile = (x, z) => isBlocked(Math.floor(x), Math.floor(z));
  const clear = (x, z) => !tile(x - BODY, z - BODY) && !tile(x + BODY, z - BODY) && !tile(x - BODY, z + BODY) && !tile(x + BODY, z + BODY);

  const list = [], walkers = [], sentries = [], squads = [];
  function person(kind, x, z, heading, name, sub, line, look) {
    const p = {
      x, z, heading, name, sub, line, kind, visible: false,
      look, slot: null, away: false, near: false, eye: null, // eye: what the head turns to
      ox: x, oz: z, gait: 1, rank: 0, inView: false, wait: false,
      home: heading, ax: 0, az: 0,                           // sentries: facing, and a point straight ahead
      back: 0, side: 0, dodge: 0,                            // patrols: place in the formation, step aside
      road: null, s: 0, l: 0, dir: 1, lane: 0, v: 0, pace: 0, state: WALK, t: 0, next: 0, cool: 0, stuck: 0, mate: null, nod: 0, order: 0,
    };
    list.push(p);
    return p;
  }

  /* ---------- the watch ---------- */
  let guards = 0;
  const guard = (x, z, heading) => person('guard', x, z, heading, `Guard ${DATA.GUARD_NAMES[guards++ % DATA.GUARD_NAMES.length]}`, 'of the City Watch', pick(DATA.GUARD_LINES), 0);
  function sentry(x, z, turn) {
    const p = guard(x, z, turn);
    p.ax = x + Math.sin(turn) * 9; p.az = z + Math.cos(turn) * 9;
    sentries.push(p);
  }
  for (const [x, z, turn] of posts) if (!tile(x, z)) sentry(x, z, turn);

  /** The closed walk of a patrol, `lane` to the right of the plan's line, corners rounded: points every STEP. */
  function march(path, lane, round) {
    const n = path.length, raw = [], legs = path.map(([x, z], i) => {
      const [x2, z2] = path[(i + 1) % n], d = Math.hypot(x2 - x, z2 - z);
      return { x, z, d, h: Math.atan2(x2 - x, z2 - z) };
    });
    const put = (x, z, h) => raw.push([x - Math.cos(h) * lane, z + Math.sin(h) * lane, h]);
    const cuts = legs.map((b, i) => { // how much each corner takes off the legs that meet there
      const a = legs[(i + n - 1) % n], turn = wrap(b.h - a.h), t = Math.tan(Math.abs(turn) / 2);
      return Math.abs(turn) > 3 ? { turn: Math.PI, r: 0, t: 0 } : { turn, r: Math.min(round, Math.min(a.d, b.d) * 0.45 / (t || 1)), t };
    });
    legs.forEach((leg, i) => {
      const a = cuts[i].r * cuts[i].t, b = leg.d - cuts[(i + 1) % n].r * cuts[(i + 1) % n].t, c = cuts[(i + 1) % n];
      const sx = Math.sin(leg.h), sz = Math.cos(leg.h), k = Math.max(1, Math.ceil((b - a) / 0.05));
      for (let j = 0; j <= k; j++) put(leg.x + sx * (a + (b - a) * j / k), leg.z + sz * (a + (b - a) * j / k), leg.h);
      const ex = leg.x + sx * b, ez = leg.z + sz * b, g = Math.sign(c.turn) * c.r, m = Math.max(1, Math.ceil(Math.abs(c.turn) / 0.04));
      for (let j = 1; j < m; j++) { const h = leg.h + c.turn * j / m; put(ex + g * (sz - Math.cos(h)), ez + g * (Math.sin(h) - sx), h); }
    });
    raw.push(raw[0]);
    const xs = [], zs = [], hs = [];
    let gone = 0, at = 0;
    for (let i = 1; i < raw.length; i++) {
      const [x1, z1, h1] = raw[i - 1], [x2, z2, h2] = raw[i], d = Math.hypot(x2 - x1, z2 - z1);
      for (; at < gone + d; at += STEP) { const f = (at - gone) / d; xs.push(x1 + (x2 - x1) * f); zs.push(z1 + (z2 - z1) * f); hs.push(h1 + wrap(h2 - h1) * f); }
      gone += d;
    }
    return { n: xs.length, len: xs.length * STEP, xs, zs, hs };
  }
  const spot = { x: 0, z: 0, h: 0 };
  /** Where the walk is at length s, `side` to its right. */
  function along(w, s, side) {
    let u = (s % w.len) / STEP; if (u < 0) u += w.n;
    const i = Math.floor(u) % w.n, j = (i + 1) % w.n, f = u - Math.floor(u);
    const h = w.hs[i] + wrap(w.hs[j] - w.hs[i]) * f;
    spot.x = w.xs[i] + (w.xs[j] - w.xs[i]) * f - Math.cos(h) * side;
    spot.z = w.zs[i] + (w.zs[j] - w.zs[i]) * f + Math.sin(h) * side;
    spot.h = h;
    return spot;
  }
  const allClear = (w, side) => { for (let s = 0; s < w.len; s += STEP) { along(w, s, side); if (!clear(spot.x, spot.z)) return false; } return true; };

  patrols.forEach(({ size, path }, no) => {
    // two abreast on the right of the road if it is wide enough, else in file, else nearer the middle
    let walk = null, abreast = false;
    for (const pairs of size % 2 ? [false] : [true, false]) for (const lane of [0.75, 0.5, 0.25, 0]) for (const round of [2, 1.2, 0.6, 0]) {
      if (walk) continue;
      const w = march(path, lane, round);
      if (pairs ? allClear(w, PAIR) && allClear(w, -PAIR) : allClear(w, 0)) { walk = w; abreast = pairs; }
    }
    if (!walk) { // no way round: they keep watch at the first free corners instead
      path.filter(([x, z]) => clear(x, z)).slice(0, size).forEach(([x, z]) => sentry(x, z, 0));
      return;
    }
    const q = { walk, abreast, s: walk.len * ((no * 0.37) % 1), v: PATROL_V, held: 0, aside: false, members: [] };
    for (let i = 0; i < size; i++) {
      const back = (abreast ? i >> 1 : i) * FILE, side = abreast ? (i % 2 ? PAIR : -PAIR) : 0;
      along(walk, q.s - back, side);
      const p = guard(spot.x, spot.z, spot.h);
      p.back = back; p.side = side;
      q.members.push(p);
    }
    squads.push(q);
  });

  /* ---------- the townsfolk ---------- */
  const roads = strolls.map(([x1, z1, x2, z2]) => {
    const len = Math.hypot(x2 - x1, z2 - z1), ux = (x2 - x1) / len, uz = (z2 - z1) / len;
    return { x: x1, z: z1, len, ux, uz, nx: -uz, nz: ux }; // n: to the right, walking from 1 to 2
  });
  {
    const total = roads.reduce((a, r) => a + r.len, 0), n = roads.length ? DATA.citizens : 0, first = Math.floor(rng() * DATA.CITIZEN_NAMES.length);
    for (let i = 0; i < n; i++) {
      let at = ((i + rng() * 0.8) / n) * total, k = 0; // spread evenly over all the streets
      while (k < roads.length - 1 && at > roads[k].len) at -= roads[k++].len;
      const r = roads[k], dir = rng() < 0.5 ? 1 : -1, lane = span(0.35, 0.95), l = 0;
      for (let tries = 0; tries < 60 && !clear(r.x + r.ux * at, r.z + r.uz * at); tries++) at = rng() * r.len;
      const x = r.x + r.ux * at, z = r.z + r.uz * at;
      if (!clear(x, z)) continue;
      const look = i % DATA.CITIZEN_LOOKS.length;
      const p = person('citizen', x, z, Math.atan2(r.ux * dir, r.uz * dir), DATA.CITIZEN_NAMES[(first + i) % DATA.CITIZEN_NAMES.length], DATA.CITIZEN_LOOKS[look].sub || 'of Highcrown', pick(DATA.CITIZEN_LINES), look);
      Object.assign(p, { road: r, s: at, l, dir, lane, pace: span(1.05, 1.5), next: span(5, 25), cool: span(0, 15), order: rng() });
      walkers.push(p);
    }
  }

  function turnTo(p, h, dt, rate = 6) { p.heading = wrap(p.heading + clamp(wrap(h - p.heading) * Math.min(1, dt * 8), -rate * dt, rate * dt)); }
  function turnRound(p) { p.dir = -p.dir; p.stuck = 0; }
  const player = { x: 0, z: 0 }, front = { x: 0, z: 0 };

  function talk(a, b) {
    a.mate = b; b.mate = a; a.state = b.state = CHAT;
    a.t = b.t = span(4, 10); a.nod = span(0.3, 1.2); b.nod = a.nod + span(1, 2);
  }
  function part(p) {
    const m = p.mate;
    for (const q of m ? [p, m] : [p]) { q.mate = null; q.state = WALK; q.cool = span(25, 60); }
  }

  function stepWalker(p, dt) {
    const r = p.road;
    p.cool -= dt;
    if (p.state === CHAT) {
      p.v = 0; p.eye = p.mate;
      turnTo(p, Math.atan2(p.mate.x - p.x, p.mate.z - p.z), dt, 4);
      if ((p.nod -= dt) <= 0) { p.nod = span(2, 4); if (p.slot) p.slot.hero.emote('happy', 0.9); }
      if ((p.t -= dt) <= 0) part(p);
      return;
    }
    if (p.state === PAUSE) {
      p.v = 0;
      turnTo(p, p.home, dt, 2);
      if ((p.t -= dt) <= 0) { p.state = WALK; p.next = span(10, 30); }
      return;
    }
    if ((p.next -= dt) <= 0) { p.state = PAUSE; p.t = span(2, 6); p.home = p.heading + span(-1.3, 1.3); return; }
    if (p.dir > 0 ? p.s > r.len - 0.05 : p.s < 0.05) turnRound(p);

    // keep right, and swing wide of whoever is in the way (the player above all)
    let want = p.lane * p.dir, close = 2.1, stop = false;
    for (const o of list) {
      const dx = o.x - p.x; if (dx > 2 || dx < -2) continue;
      const dz = o.z - p.z; if (dz > 2 || dz < -2 || o === p || o.away) continue;
      if (o.road && !p.away && p.cool <= 0 && o.cool <= 0 && o.state === WALK && dx * dx + dz * dz < 1.7 * 1.7 && dx * dx + dz * dz > 0.6) {
        if (rng() < 0.55) { talk(p, o); return; }
        p.cool = span(8, 20);
      }
      const a = (dx * r.ux + dz * r.uz) * p.dir, b = dx * r.nx + dz * r.nz;
      if (a > 0 && a < close && Math.abs(b) < 0.7) { close = a; want = p.l + b + (b > 0 || (b === 0 && p.dir < 0) ? -0.8 : 0.8); }
    }
    const dx = player.x - p.x, dz = player.z - p.z, a = (dx * r.ux + dz * r.uz) * p.dir, b = dx * r.nx + dz * r.nz;
    if (a > -0.3 && a < 2.4 && Math.abs(b) < 0.95) { want = p.l + b + (b > 0 || (b === 0 && p.dir < 0) ? -1 : 1); stop = a > 0 && a < 0.75 && Math.abs(b) < 0.5; }
    want = clamp(want, -1.6, 1.6);

    // the first line that is open a step ahead
    const s2 = clamp(p.s + p.dir * 0.9, 0, r.len), px = r.x + r.ux * s2, pz = r.z + r.uz * s2;
    let line = NaN;
    for (let k = 0; k < 5; k++) {
      const c = k === 0 ? want : k === 1 ? want * 0.5 : k === 2 ? 0 : k === 3 ? -want * 0.5 : -want;
      if (clear(px + r.nx * c, pz + r.nz * c)) { line = c; break; }
    }
    const facing = Math.atan2(r.ux * p.dir, r.uz * p.dir), off = Math.abs(wrap(facing - p.heading));
    const go = stop || line !== line || off > 1.2 ? 0 : p.pace;
    p.v += (go - p.v) * Math.min(1, dt * 6);
    if (line !== line) line = p.l;
    const side = clamp(line - p.l, -dt * 0.75, dt * 0.75) * (off > 1.2 ? 0 : 1);
    let s = clamp(p.s + p.dir * p.v * dt, 0, r.len), l = p.l + side;
    const free = (s1, l1) => clear(r.x + r.ux * s1 + r.nx * l1, r.z + r.uz * s1 + r.nz * l1);
    if (!free(s, l)) { if (free(s, p.l)) l = p.l; else if (free(p.s, l)) s = p.s; else { s = p.s; l = p.l; p.v = 0; } }
    const moved = Math.abs(s - p.s) > dt * 0.2;
    p.stuck = moved || off > 1.2 ? 0 : p.stuck + dt;
    p.s = s; p.l = l;
    p.x = r.x + r.ux * s + r.nx * l; p.z = r.z + r.uz * s + r.nz * l;
    const lean = moved ? Math.atan2(p.x - p.ox, p.z - p.oz) : facing;
    turnTo(p, Math.abs(wrap(lean - facing)) < 1 ? lean : facing, dt, 5);
    if (p.stuck > 2) turnRound(p);
  }

  function stepSquad(q, dt) {
    let ahead = false, near = false;
    for (const p of q.members) {
      const dx = player.x - p.x, dz = player.z - p.z, fx = Math.sin(p.heading), fz = Math.cos(p.heading), a = dx * fx + dz * fz, b = dx * fz - dz * fx;
      if (dx * dx + dz * dz < 16) near = true;
      if (a > 0 && a < 1.5 && Math.abs(b) < 0.7) ahead = true;
    }
    if (!near) { q.aside = false; q.held = 0; }
    // someone in the way: halt, wait a moment, then go round
    let halt = false;
    if (ahead && !q.aside) { halt = true; q.held += dt; if (q.held > 1.8) q.aside = true; }
    for (const p of q.members) {
      let want = 0;
      if (q.aside) {
        along(q.walk, q.s - p.back, p.side);
        const dx = player.x - spot.x, dz = player.z - spot.z, sh = Math.sin(spot.h), ch = Math.cos(spot.h), a = dx * sh + dz * ch, b = -dx * ch + dz * sh; // b: how far to the right
        if (a > -1.2 && a < 2.2 && Math.abs(b) < 1) {
          const one = b > 0 ? b - 1 : b + 1, two = b > 0 ? b + 1 : b - 1;
          const open = (d) => { for (let e = 0; e < 1.3; e += 0.6) { along(q.walk, q.s - p.back + e, p.side + d); if (!clear(spot.x, spot.z)) return false; } return true; };
          want = open(one) ? one : open(two) ? two : 0;
          if (!want && a > 0 && a < 1) halt = true;
          else if (a > 0 && a < 0.8 && Math.abs(p.dodge - want) > 0.4) halt = true;
        }
      }
      p.dodge += clamp(want - p.dodge, -dt * 1.1, dt * 1.1);
    }
    q.v += ((halt ? 0 : PATROL_V) - q.v) * Math.min(1, dt * 9);
    if (halt && q.v < 0.05) q.v = 0;
    q.s = (q.s + q.v * dt) % q.walk.len;
    for (const p of q.members) {
      along(q.walk, q.s - p.back, p.side + p.dodge);
      if (p.dodge && !clear(spot.x, spot.z)) { p.dodge = 0; along(q.walk, q.s - p.back, p.side); }
      p.x = spot.x; p.z = spot.z;
      turnTo(p, spot.h, dt, 7);
      p.eye = halt ? player : null;
    }
  }

  /* ---------- heroes: lent to whoever is nearest ---------- */
  const slots = []; // { hero, kind, look, who }
  let swapWait = 0;
  const suits = (s, p) => s.kind === p.kind && (p.kind === 'citizen' || s.look === p.look);
  function build(p) {
    const hero = makeHero((p.kind === 'guard' ? DATA.GUARD_LOOKS : DATA.CITIZEN_LOOKS)[p.look]);
    // a light that comes and goes makes three.js rebuild every shader; the lamp glows without it
    const lights = [];
    if (hero.root.traverse) hero.root.traverse((o) => { if (o.isLight) lights.push(o); });
    lights.forEach((o) => o.removeFromParent());
    hero.root.visible = false;
    const s = { hero, kind: p.kind, look: p.look, who: null, used: false };
    slots.push(s);
    return s;
  }
  const pose = { lookAt: null };
  function lend(s, p) {
    s.who = p; p.slot = s; p.visible = true; p.gait = 1;
    if (p.kind === 'citizen' && p.look !== s.look) { p.look = s.look; p.sub = DATA.CITIZEN_LOOKS[s.look].sub || p.sub; }
    const { hero } = s;
    hero.root.position.set(p.x, 0, p.z);
    hero.root.rotation.y = p.heading;
    // the rig measures its speed from how it moved: let it settle before anyone sees the jump
    pose.lookAt = null;
    if (s.used) for (let i = 0; i < 18; i++) hero.update(0.05, pose);
    s.used = true;
    hero.root.visible = true;
  }
  function release(p) { const s = p.slot; s.who = null; s.hero.root.visible = false; p.slot = null; p.visible = false; }
  function drop(s) { slots.splice(slots.indexOf(s), 1); removeHero(s.hero); }

  function castHeroes(ctx, dt) {
    const { cx, cz, viewDist } = ctx, far = viewDist * viewDist, keep = (viewDist + 3) * (viewDist + 3);
    swapWait -= dt;
    for (const p of list) {
      const d = (p.x - cx) * (p.x - cx) + (p.z - cz) * (p.z - cz);
      p.rank = Math.sqrt((p.x - player.x) * (p.x - player.x) + (p.z - player.z) * (p.z - player.z));
      p.wait = false;
      p.inView = !p.away && d < (p.slot ? keep : far);
      if (p.slot && !p.inView) release(p);
    }
    for (let round = 0; round < 6; round++) {
      let p = null;
      for (const o of list) if (o.inView && !o.slot && !o.wait && (!p || o.rank < p.rank)) p = o;
      if (!p) return;
      let s = null, spare = null, same = null, last = null;
      for (const o of slots) {
        if (!o.who) { if (suits(o, p)) { if (!s || o.look === p.look) s = o; } else spare = o; }
        else { if (!last || o.who.rank > last.who.rank) last = o; if (suits(o, p) && (!same || o.who.rank > same.who.rank)) same = o; }
      }
      if (s) { lend(s, p); continue; }
      if (slots.length < maxHeroes) { lend(build(p), p); return; }
      // all in use: take one only from someone clearly further off, and not every frame
      if (swapWait <= 0 && same && same.who.rank > p.rank + 4) { swapWait = 0.15; release(same.who); lend(same, p); return; }
      // the wrong kind of hero: throwing one away to build another costs a hitch, so only for someone close by
      if (swapWait <= 0 && p.rank < REBUILD_NEAR) {
        const o = spare || (last && last.who.rank > p.rank + 7 ? last : null);
        if (o) { swapWait = 0.8; if (o.who) release(o.who); drop(o); lend(build(p), p); return; }
      }
      p.wait = true; // not this frame; see if the next nearest can be served
    }
  }

  /** The rig's stride phase, read back from its hips (hero3d.js: yaw sin * 0.16, roll -cos * 0.035). */
  function phase(hero) {
    const body = hero.root.children && hero.root.children[0], hips = body && body.children && body.children[0];
    if (!hips || !hips.rotation) return NaN;
    const y = hips.rotation.y / 0.16, z = -hips.rotation.z / 0.035;
    return y * y + z * z < 0.02 ? NaN : Math.atan2(y, z);
  }
  function show(p, dt, lead) {
    const { hero } = p.slot, dx = p.x - p.ox, dz = p.z - p.oz, v = Math.sqrt(dx * dx + dz * dz) / dt;
    hero.root.position.set(p.x, 0, p.z);
    hero.root.rotation.y = p.heading;
    p.gait += ((v > 0.15 ? clamp(v / GAIT_V, 0.35, 1) : 1) - p.gait) * Math.min(1, dt * 6);
    let k = p.gait;
    if (lead === lead && v > 0.5) { // fall into step: hurry the stride until it matches the leader's
      const e = lead - phase(hero), late = e - TAU * Math.floor(e / TAU);
      if (late > TAU - 1) k *= 1 - Math.min(0.1, (TAU - late) * 0.3); else if (late > 0) k *= 1 + Math.min(0.45, late * 0.4);
    }
    pose.lookAt = p.eye;
    hero.update(dt * k, pose);
  }

  /* ---------- a frame ---------- */
  function update(rawDt, now, ctx) {
    const dt = clamp(rawDt, 0.001, 0.05), night = ctx.night || 0; // the rig clamps dt the same way
    player.x = ctx.px; player.z = ctx.pz;
    for (const p of list) { p.ox = p.x; p.oz = p.z; p.eye = null; }

    for (const p of sentries) {
      const d = Math.hypot(player.x - p.x, player.z - p.z);
      const h = d < 3.5 ? wrap(Math.atan2(player.x - p.x, player.z - p.z) - p.home) : 0;
      const seen = d < 3.5 && Math.abs(h) < 2;
      p.eye = seen ? player : null;
      turnTo(p, p.home + (seen ? clamp(h, -0.35, 0.35) : 0), dt, 2);
    }
    for (const q of squads) stepSquad(q, dt);
    for (const p of walkers) {
      const d = Math.hypot(player.x - p.x, player.z - p.z);
      // most go home for the night, but never while you are looking
      const homely = p.order > 1 - 0.7 * clamp((night - 0.25) * 2, 0, 1);
      if (homely !== p.away && !p.slot && (homely || d > ctx.viewDist * 0.6)) { p.away = homely; if (homely && p.mate) part(p); }
      stepWalker(p, dt);
      if (!p.eye && d < 4) p.eye = player;
      if (d < 2.4 && !p.near) { p.near = true; if (p.slot) p.slot.hero.emote('happy', 1.2); }
      else if (d > 7 && p.near) { p.near = false; p.line = pick(DATA.CITIZEN_LINES); }
    }
    for (const q of squads) { const p = q.members[0]; if (!p.slot) p.look = night > 0.5 ? 1 : 0; }

    castHeroes(ctx, dt);
    for (const q of squads) {
      let lead = NaN;
      for (const p of q.members) if (p.slot) { show(p, dt, lead); if (lead !== lead) lead = phase(p.slot.hero); }
    }
    for (const p of sentries) if (p.slot) {
      if (!p.eye) { front.x = p.ax; front.z = p.az; p.eye = front; } // eyes front, or the rig glances about
      show(p, dt, NaN);
    }
    for (const p of walkers) if (p.slot) show(p, dt, NaN);
  }

  function dispose() {
    for (const p of list) if (p.slot) release(p);
    while (slots.length) drop(slots[slots.length - 1]);
  }
  return { update, list, dispose };
}
