/* ============================================================================
   The Wilds in the browser: random encounters (wisps, races, lost cubs, torn
   maps, singing stones, thieves), golden acorns, the Elder Oak, and the marks
   over the heads of people with quests.

   The rules are wilds.js, the same file the server runs. They're applied here at
   once and sent on (act); the server's state replaces ours when it answers. An
   encounter is only yours: other players have their own.
   ============================================================================ */
import { GIVERS, ACORNS, ACORN, VISIT, STONES, ELDER, STEP_REACH, SIDE_DAY, THIEF_SPEED, TIRED_XP, inWilds, sidePlan, sidePay, along, lengthOf, normWild, wildAction } from './wilds.js';

const STONE_COLORS = ['#ff6a8a', '#ffd23a', '#6aff8a', '#5ac8ff', '#c88aff'];
const TRIP = 1.2; // seconds the thief stumbles at each bend

export function createWildView(d) {
  /* d = { THREE, scene, field, P, toon, seeThrough(mat), part, SPH, eyes, makeMonster, clientMs(), serverNow(), act(a), save(), refresh(), toast(msg),
           floatText, burst, sfx, quests(), openGiver(g), nameOf(id), boxEl, fainted(), face(x, z) } */
  const { THREE, scene, P, part, SPH, toon } = d;
  d.field.wild = normWild(d.field.wild);
  const W = () => d.field.wild;
  let live = null;  // what's on the ground for the encounter running or on offer
  let t = 0, slow = 0, told = -1, boxText = '';
  const near = (x, z, r) => Math.hypot(P.x - x, P.z - z) < r;
  const add = (bag, id, n) => { bag[id] = (bag[id] || 0) + n; if (bag[id] <= 0) delete bag[id]; };

  function act(a) {
    const before = W().n, ctx = { now: d.serverNow(), dev: true, clock: () => true, add, quest: (ev, key) => d.quests() && d.quests().note(ev, key) };
    a.at = d.clientMs();
    const paid = W().day[0] === Math.floor(ctx.now / 86400000) ? W().day[1] : 0, why = wildAction(W(), d.field, a, ctx);
    if (why) return why;
    d.act(a); d.save(); d.refresh();
    if (a.t === 'w_step' && W().n > before) { // that was the last step
      const r = sidePay(before), full = paid < SIDE_DAY;
      d.toast(full ? `${sidePlan(before).name}: done! +${r.gold} gold, +${r.xp} XP${r.item ? `, ${d.nameOf(r.item)}` : ''}` : `${sidePlan(before).name}: done! +${TIRED_XP} XP. That's all the gold the forest has today.`);
      d.sfx.play('win');
      d.burst(P.x, 1.4, P.z, '#ffd23a', 18);
    }
    return '';
  }

  /* ---------- bits to look at ---------- */
  const glow = (color, opacity = 1) => new THREE.MeshBasicMaterial({ color, transparent: opacity < 1, opacity });
  const GOLD = toon({ color: '#ffcf3a', emissive: '#7a5200' }), RING = new THREE.TorusGeometry(1.3, 0.09, 8, 28), CONE = new THREE.ConeGeometry(1, 1, 8), CYL = new THREE.CylinderGeometry(1, 1, 1, 14);
  const markTex = {};
  function markSprite(ch) {
    const tex = markTex[ch] ||= (() => {
      const c = document.createElement('canvas'); c.width = c.height = 64;
      const g = c.getContext('2d');
      g.font = "400 58px 'Lilita One', sans-serif"; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineWidth = 9; g.lineJoin = 'round';
      g.strokeStyle = '#3a1a00'; g.strokeText(ch, 32, 34); g.fillStyle = '#ffd23a'; g.fillText(ch, 32, 34);
      return new THREE.CanvasTexture(c);
    })();
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthWrite: false }));
    s.scale.setScalar(0.95);
    return s;
  }
  function makeFox(size = 1) {
    const root = new THREE.Group(), g = new THREE.Group(), fur = toon({ color: '#e8762a' }), white = toon({ color: '#fff4e4' }), dark = toon({ color: '#3a2018' });
    root.add(g); g.scale.setScalar(size);
    part(SPH, fur, g, 0, 0.34, 0, 0.17, 0.16, 0.32);
    part(SPH, white, g, 0, 0.28, 0.16, 0.12, 0.12, 0.16);
    part(SPH, fur, g, 0, 0.54, 0.32, 0.17, 0.15, 0.17);
    part(CONE, white, g, 0, 0.5, 0.52, 0.07, 0.18, 0.06).rotation.x = Math.PI / 2;
    part(SPH, dark, g, 0, 0.51, 0.61, 0.03);
    for (const s of [-1, 1]) part(CONE, fur, g, s * 0.1, 0.72, 0.3, 0.06, 0.16, 0.04);
    d.eyes(g, 0.075, 0.58, 0.45, 0.032);
    const legs = [[-1, 1], [1, 1], [-1, -1], [1, -1]].map(([x, z]) => part(CYL, dark, g, x * 0.09, 0.12, z * 0.18, 0.035, 0.24, 0.035));
    const tail = new THREE.Group(); tail.position.set(0, 0.38, -0.28); g.add(tail);
    part(SPH, fur, tail, 0, 0.08, -0.2, 0.1, 0.1, 0.24); part(SPH, white, tail, 0, 0.14, -0.4, 0.07, 0.07, 0.1);
    return { root, pose(run) { legs.forEach((l, i) => { l.rotation.x = run ? Math.sin(t * 16 + (i % 3 ? Math.PI : 0)) * 0.7 : 0; }); g.position.y = run ? Math.abs(Math.sin(t * 16)) * 0.06 : 0; tail.rotation.y = Math.sin(t * (run ? 9 : 3)) * 0.3; } };
  }
  const place = (o, x, y, z) => { o.position.set(x, y, z); return o; };

  // the Elder Oak: a trunk three tiles wide with its crown well above the camera
  {
    const g = new THREE.Group(), bark = d.seeThrough(toon({ color: '#6a4628' })), moss = toon({ color: '#5a8a3a' }), leaf = ['#3f9a3a', '#58b848', '#2f7f34'].map((c) => d.seeThrough(toon({ color: c })));
    part(new THREE.CylinderGeometry(0.75, 1.35, 9, 12), bark, g, 0, 4.5, 0);
    for (let i = 0; i < 7; i++) { const a = i / 7 * 6.283; part(CONE, bark, g, Math.sin(a) * 1.15, 0.5, Math.cos(a) * 1.15, 0.45, 1.5, 0.45).rotation.set(Math.cos(a) * -0.5, 0, Math.sin(a) * 0.5); }
    part(SPH, moss, g, 0.5, 1.6, 0.95, 0.5, 0.7, 0.2);
    for (let i = 0; i < 11; i++) { const a = i * 2.4, r = i ? 1.6 + (i % 4) * 0.8 : 0; part(SPH, leaf[i % 3], g, Math.sin(a) * r, 9.6 + (i % 3) * 1.1 + (i ? 0 : 1.4), Math.cos(a) * r, 2.5, 1.9, 2.5); }
    for (let i = 0; i < 9; i++) { const a = i * 2.1; part(SPH, GOLD, g, Math.sin(a) * 3.4, 8 + (i % 3) * 0.5, Math.cos(a) * 3.4, 0.14, 0.19, 0.14).castShadow = false; }
    scene.add(place(g, ELDER.x + 0.5, 0, ELDER.z + 0.5));
  }
  const acorns = ACORNS.map(([x, z]) => {
    const g = new THREE.Group();
    part(SPH, GOLD, g, 0, 0, 0, 0.15, 0.2, 0.15); part(SPH, toon({ color: '#8a5a2a' }), g, 0, 0.13, 0, 0.17, 0.09, 0.17); part(CYL, toon({ color: '#5a3a1a' }), g, 0, 0.25, 0, 0.025, 0.1, 0.025);
    scene.add(place(g, x, 0.4, z));
    return g;
  });
  const marks = GIVERS.map((g) => ({ g, ch: '', s: null }));
  const lamps = STONES.map(([x, z], i) => { const m = new THREE.Mesh(SPH, glow(STONE_COLORS[i], 0.9)); m.scale.setScalar(0.16); scene.add(place(m, x, 2.15, z)); return { m, lit: 0 }; });
  const light = (i, secs = 0.45) => { lamps[i].lit = secs; d.sfx.play('chill'); d.burst(STONES[i][0], 2.1, STONES[i][1], STONE_COLORS[i], 5); };

  /* ---------- the encounter on the ground ---------- */
  function clear() { if (live) live.g.removeFromParent(); live = null; }
  function stage(on) { // what should be out there now: an offer (on = false) or the encounter itself
    clear();
    const plan = sidePlan(W().n), g = new THREE.Group();
    scene.add(g);
    live = { n: W().n, on, plan, g, t: 0 };
    const put = (o, [x, z], y = 0) => { g.add(place(o, x, y, z)); return o; };
    if (!on) {
      live.mark = put(markSprite('!'), plan.start, 2);
      live.disc = put(new THREE.Mesh(RING, glow('#ffd23a', 0.7)), plan.start, 0.06); live.disc.rotation.x = Math.PI / 2; live.disc.scale.setScalar(0.7);
      return;
    }
    if (plan.k === 'wisps') live.wisps = plan.spots.map((s) => { const m = new THREE.Mesh(SPH, glow('#baffea')); m.scale.setScalar(0.15); const halo = new THREE.Mesh(SPH, glow('#5affd8', 0.25)); halo.scale.setScalar(2.2); m.add(halo); return put(m, s, 1); });
    if (plan.k === 'race') {
      live.rings = plan.spots.map((s, i) => { const m = put(new THREE.Mesh(RING, glow(i === plan.spots.length - 1 ? '#ff9ae4' : '#ffd23a', 0.9)), s, 1.3), q = i ? plan.spots[i - 1] : plan.start; m.rotation.y = Math.atan2(s[0] - q[0], s[1] - q[1]); return m; });
      live.fox = makeFox(); put(live.fox.root, plan.start);
    }
    if (plan.k === 'stray') { live.fox = makeFox(0.62); live.at = W().side.done.length ? [P.x - 1, P.z] : [...plan.spots[0]]; put(live.fox.root, live.at); }
    if (plan.k === 'thief') { live.mob = d.makeMonster('goblin'); part(SPH, toon({ color: '#a8824a' }), live.mob.g, 0, 0.8, -0.35, 0.28, 0.32, 0.26); put(live.mob.g, plan.start); }
    if (plan.k === 'song') { live.show = 0; live.next = 1; }
    if (plan.k === 'dig') live.cold = 0;
  }
  const secsLeft = () => Math.max(0, live.plan.secs - (d.clientMs() - W().side.t0) / 1000);
  function start() {
    const p = live.plan, why = act({ t: 'w_start' });
    if (why) return;
    d.sfx.play('claim'); stage(true); d.toast(p.name);
    if (p.path) d.face(...p.path[1]); // look the way the fox or the thief is about to run
  }
  function quit(msg) { act({ t: 'w_quit' }); clear(); if (msg) d.toast(msg); d.sfx.play('nope'); }
  function step(i, extra) {
    const why = act({ t: 'w_step', i, ...extra });
    if (why) return false;
    if (W().side) d.sfx.play('pickup'); else clear();
    return true;
  }
  const HOTNESS = [[1.6, 'Right here!'], [4, 'Hot'], [9, 'Warm'], [20, 'Cool'], [Infinity, 'Cold']];
  const digging = () => HOTNESS.find(([r]) => near(...live.plan.spots[0], r))[1];

  function play(dt) {
    const p = live.plan, side = W().side;
    live.t += dt;
    if (secsLeft() <= 0) return quit(`${p.name}: too slow this time. Something else will turn up.`);
    if (p.k === 'wisps') live.wisps.forEach((m, i) => {
      if (side.done.includes(i)) { m.visible = false; return; }
      const [x, z] = p.spots[i];
      m.position.set(x + Math.sin(t * 1.3 + i * 2) * 0.9, 1 + Math.sin(t * 2.6 + i) * 0.25, z + Math.cos(t * 1.1 + i) * 0.9);
      if (near(m.position.x, m.position.z, 0.95)) { d.burst(m.position.x, 1, m.position.z, '#5affd8', 8); m.visible = false; step(i); }
    });
    else if (p.k === 'race') {
      const i = side.done.length, end = lengthOf(p.path), at = Math.min(end, (d.clientMs() - side.t0) / 1000 * end / p.secs + 3), [x, z] = along(p.path, at), [nx, nz] = along(p.path, Math.min(end, at + 0.5));
      live.fox.root.position.set(x, 0, z); if (at < end) live.fox.root.rotation.y = Math.atan2(nx - x, nz - z); live.fox.pose(at < end);
      live.rings.forEach((m, j) => { m.visible = j >= i && j < i + 3; m.material.opacity = j === i ? 0.95 : 0.3; m.scale.setScalar(j === i ? 1 + Math.sin(t * 6) * 0.05 : 0.8); });
      if (near(...p.spots[i], 1.7)) { d.burst(...[p.spots[i][0], 1.3, p.spots[i][1]], '#ffd23a', 10); step(i); }
    } else if (p.k === 'stray') {
      const r = live.fox.root;
      if (!side.done.length) {
        live.fox.pose(false);
        if ((live.cry = (live.cry || 0) - dt) <= 0) { live.cry = 3; const far = Math.hypot(P.x - live.at[0], P.z - live.at[1]); if (far < 26) { d.floatText(live.at[0], 1.3, live.at[1], 'yip!', '#ffd8a0'); d.sfx.play('ask', { dist: far }); } }
        if (near(...live.at, 1.8)) { step(0); d.toast('The cub trusts you. Lead it home!'); }
      } else {
        const dx = P.x - r.position.x, dz = P.z - r.position.z, far = Math.hypot(dx, dz), go = far > 1.5 && far < 14;
        if (go) { const v = Math.min(far - 1.4, dt * (far > 4 ? 8 : 5)); r.position.x += dx / far * v; r.position.z += dz / far * v; r.rotation.y = Math.atan2(dx, dz); }
        live.fox.pose(go);
        live.lost = far >= 14;
        const [hx, hz] = p.spots[1];
        if (near(hx, hz, STEP_REACH) && Math.hypot(r.position.x - hx, r.position.z - hz) < 4) step(1);
      }
    } else if (p.k === 'thief') {
      // along its way at a jog, stumbling at every bend; it has a head start of nine tiles
      const s = (d.clientMs() - side.t0) / 1000, legs = p.path.slice(1).map((q, i) => Math.hypot(q[0] - p.path[i][0], q[1] - p.path[i][1]));
      let left = s * THIEF_SPEED + 9, at = 0, trip = false;
      for (const l of legs) { if (left < l) { at += Math.max(0, left); break; } at += l; left -= l; if (left < TRIP * THIEF_SPEED) { trip = true; break; } left -= TRIP * THIEF_SPEED; }
      const end = lengthOf(p.path), [x, z] = along(p.path, at), [nx, nz] = along(p.path, Math.min(end, at + 0.5)), m = live.mob;
      m.g.position.set(x, trip ? 0 : Math.abs(Math.sin(t * 12)) * 0.12, z); if (!trip && at < end) m.g.rotation.y = Math.atan2(nx - x, nz - z);
      m.g.rotation.z = trip ? Math.sin(t * 20) * 0.15 : 0;
      live.at = [x, z];
      if (near(x, z, 1.35)) { d.burst(x, 0.8, z, '#ffd23a', 14); step(0, { x: +x.toFixed(2), z: +z.toFixed(2) }); } else if (at >= end - 0.1) quit('The thief got away with it. Next time!');
    } else if (p.k === 'song' && live.show >= 0) { // the stones play their tune, one after another
      if ((live.next -= dt) <= 0) { if (live.show < p.seq.length) { light(p.seq[live.show++]); live.next = 0.75; } else { live.show = -1; d.toast('Your turn: touch them in the same order'); } }
    }
  }
  function touch(i) {
    light(i);
    if (i === live.plan.seq[W().side.done.length]) { step(W().side.done.length); return; }
    d.toast('Wrong stone. Listen again...'); d.sfx.play('nope'); live.show = 0; live.next = 1.4; // it plays the whole tune again; you go on from where you were
  }

  /* ---------- what F does here ---------- */
  function action() {
    if (live && !live.on && near(...live.plan.start, 2.2)) return { text: `Press F: ${live.plan.name}`, btn: '\u{2728} Help out', run: start };
    if (live && live.on && live.plan.k === 'song' && live.show < 0) {
      const i = STONES.findIndex(([x, z]) => near(x, z, 1.7));
      if (i >= 0) return { text: 'Press F to touch the stone', btn: '\u{2728} Touch', run: () => touch(i) };
    }
    if (live && live.on && live.plan.k === 'dig' && inWilds(P.x, P.z)) return { text: `Press F to dig \u{00B7} ${digging()}`, btn: '\u{26CF} Dig', run: () => {
      if ((live.cold || 0) > t) return;
      live.cold = t + 0.7;
      d.sfx.play('dig'); d.burst(P.x, 0.2, P.z, '#8a5a36', 12);
      if (near(...live.plan.spots[0], 1.6)) step(0); else d.floatText(P.x, 1.6, P.z, `Nothing. ${digging()}...`, '#ffd8a0');
    } };
    const g = GIVERS.find((q) => near(q.x, q.z, 2.4));
    return g ? { text: `Press F to talk to ${g.name}`, btn: '\u{1F4DC} Talk', run: () => d.openGiver(g) } : null;
  }

  /** What the maps should mark: [{ x, z, ch, color }]. */
  function mapMarks() {
    const out = marks.filter((m) => m.ch).map((m) => ({ x: m.g.x, z: m.g.z, ch: m.ch, color: '#ffd23a' }));
    if (live && !live.on) out.push({ x: live.plan.start[0], z: live.plan.start[1], ch: '!', color: '#7affe0' });
    if (live && live.on) {
      const p = live.plan, k = W().side.done.length;
      const at = p.k === 'race' ? p.spots[k] : p.k === 'thief' ? live.at : p.k === 'stray' && k ? p.spots[1] : null;
      if (at) out.push({ x: at[0], z: at[1], ch: '\u{2605}', color: '#7affe0' });
      else if (p.site && p.k !== 'song') out.push({ x: VISIT[p.site].x, z: VISIT[p.site].z, ch: '?', color: '#7affe0' });
    }
    return out;
  }

  function drawBox() { // the banner under the top chip
    let html = '';
    if (live && live.on && W().side) {
      const p = live.plan, k = W().side.done.length, s = Math.ceil(secsLeft());
      const more = p.k === 'dig' ? digging() : p.k === 'stray' ? (!k ? 'Listen for the yips' : live.lost ? 'It lost sight of you: go back' : 'Lead the cub home') : p.k === 'thief' ? 'Catch it!' : `${k} / ${p.spots.length}`;
      html = `<b>${p.name}</b> <i class="${s < 10 ? 'low' : ''}">${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}</i> <em>${more}</em><small>${p.text}</small><button type="button" aria-label="Give up">\u{2715}</button>`;
    }
    if (html === boxText) return;
    boxText = html; d.boxEl.innerHTML = html; d.boxEl.hidden = !html;
  }
  d.boxEl.addEventListener('click', (e) => { if (e.target.closest('button') && W().side) quit('Another time, then.'); });

  function tick(dt) {
    t += dt;
    if (W().side) { if (!live || !live.on || live.n !== W().n) stage(true); play(dt); }
    else if (live && (live.on || live.n !== W().n)) clear();
    if (live && !live.on) {
      live.mark.position.y = 2 + Math.sin(t * 3) * 0.15; live.disc.scale.setScalar(0.7 + Math.sin(t * 3) * 0.08);
      if (!inWilds(P.x, P.z)) clear();
    }
    acorns.forEach((g, i) => { g.visible = !W().acorns.includes(i); if (g.visible) { g.rotation.y = t * 2; g.position.y = 0.42 + Math.sin(t * 2.4 + i) * 0.07; } });
    lamps.forEach((l) => { l.lit = Math.max(0, l.lit - dt); l.m.scale.setScalar(l.lit ? 0.42 : 0.13); });
    for (const m of marks) if (m.s) m.s.position.y = 2.75 + Math.sin(t * 2.5) * 0.08;
    if ((slow -= dt) > 0) return;
    slow = 0.2; // the rest needn't run every frame
    drawBox();
    const q = d.quests();
    for (const m of marks) {
      const ch = q ? q.markOf(m.g.id) : '';
      if (ch === m.ch) continue;
      if (m.s) m.s.removeFromParent();
      m.ch = ch; m.s = ch ? markSprite(ch) : null;
      if (m.s) scene.add(place(m.s, m.g.x, 2.75, m.g.z));
    }
    if (d.fainted() || !inWilds(P.x, P.z)) return;
    if (!W().side && !live && d.serverNow() >= W().next + 2000) {
      stage(false);
      if (told !== W().n) { told = W().n; const s = live.plan.start; d.toast(`Something stirs near ${Object.values(VISIT).reduce((a, b) => (Math.hypot(b.x - s[0], b.z - s[1]) < Math.hypot(a.x - s[0], a.z - s[1]) ? b : a)).title}`); d.sfx.play('ask'); }
    }
    ACORNS.forEach(([x, z], i) => {
      if (W().acorns.includes(i) || !near(x, z, ACORN.reach) || act({ t: 'w_acorn', i })) return;
      d.toast(`Golden acorn! ${W().acorns.length} of ${ACORNS.length} found`); d.sfx.play('coin'); d.burst(x, 0.6, z, '#ffd23a', 12);
    });
    if (q) for (const id of q.toVisit()) { const v = VISIT[id]; if (near(v.x, v.z, v.r) && !act({ t: 'w_visit', p: id })) { d.floatText(P.x, 2.2, P.z, v.title, '#ffe066'); d.sfx.play('pickup'); } }
  }
  // The server's word came in.
  function sync(wild) { d.field.wild = normWild(wild); }
  return { tick, action, mapMarks, sync, get live() { return live; }, state: W, start, touch };
}
