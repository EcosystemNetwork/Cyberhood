// The Wilds in the running game, signed in to a real account on the dev server: everything can be walked
// to, all six kinds of encounter can be played to the end, acorns and quests pay, and the server agrees.
//   CHROME_ANGLE=gl BASE=http://localhost:8191 node tests/world3d/wilds.cdp.mjs
import assert from 'node:assert/strict';
import { launch, sleep, BASE } from './harness.mjs';
import { sidePlan, ACORNS, GIVERS, VISIT, SITES } from '../../game/world3d/wilds.js';

const { player, kill } = await launch();
try {
  const A = await player('Rover');
  const up = await A.ev(`fetch('/api/game/signup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: 'w' + Date.now().toString(36), password: 'forest-walk-9' }) }).then((r) => r.json())`);
  const key = up.session || up.token || up.key;
  assert.match(key || '', /^[a-f0-9]{64}$/, `signup: ${JSON.stringify(up).slice(0, 200)}`);
  await A.ev(`localStorage.setItem('taproot_session', '${key}'); 1`);
  await A.go(`${BASE}/game/world3d/?area=fields&hour=13&nomp=1`);
  assert.ok(await A.ev(`new Promise((r) => { const t = setInterval(() => { if (window.__world3d && __world3d.wild()) { clearInterval(t); r(true); } }, 200); setTimeout(() => r(false), 45000); })`), 'loads');
  await sleep(1500);
  await A.ev(`window.refused = []; Ledger.on('rejected', (all) => refused.push(...all.filter(([a]) => /^[qw]_/.test(a.t)))); __world3d.monsters.forEach((m) => { m.dead = true; }); 1`);
  assert.deepEqual(await A.ev(`__world3d.sceneryClash`), []);

  // everything can be walked to: one flood fill from where you start
  const spots = [...ACORNS.map((p, i) => [`acorn ${i}`, ...p, 0.9]), ...GIVERS.map((g) => [g.id, g.x, g.z, 1.6]), ...Object.entries(VISIT).map(([k, v]) => [k, v.x, v.z, v.r - 1]), ...Object.entries(SITES).map(([k, p]) => [`site ${k}`, ...p, 0.8])];
  for (let n = 0; n < 240; n++) { const p = sidePlan(n); if (p.k !== 'thief') p.spots.forEach((s, i) => spots.push([`${p.k} ${n}.${i}`, ...s, p.k === 'wisps' ? 1.2 : 1.2])); }
  const missed = await A.ev(`(() => { const w = __world3d, P = w.P, seen = new Set(), q = [[Math.floor(P.x), Math.floor(P.z)]], key = (x, z) => x + ',' + z; seen.add(key(...q[0]));
    while (q.length) { const [x, z] = q.pop(); for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const k = key(x + a, z + b); if (!seen.has(k) && w.free(x + a + 0.5, z + b + 0.6)) { seen.add(k); q.push([x + a, z + b]); } } }
    const cells = [...seen].map((k) => k.split(',').map(Number));
    return ${JSON.stringify(spots)}.filter(([, x, z, r]) => !cells.some(([a, b]) => Math.hypot(a + 0.5 - x, b + 0.6 - z) <= r)).map(([n, x, z]) => n + ' ' + x.toFixed(1) + ',' + z.toFixed(1)); })()`);
  assert.deepEqual(missed, [], 'out of reach');

  const track = () => A.ev(`document.getElementById('questTrack').textContent`), W = `__world3d.wild()`, tp = (x, z, yaw = 0) => A.ev(`__world3d.tp(${x}, ${z}, ${yaw}); 1`);
  // Hazel has work; taking it from her starts the log
  await tp(85.5, 30.3); await sleep(600);
  assert.match(await A.ev(`__world3d.action()`) || '', /Ranger Hazel/);
  await A.shot('wilds_hazel.png');
  await A.key('KeyF', 'f'); await sleep(200);
  assert.equal(await A.ev(`document.getElementById('shopTitle').textContent`), 'Ranger Hazel');
  await A.shot('wilds_talk.png');
  for (const id of ['odd_jobs', 'trailblazer']) await A.ev(`document.querySelector('#shopList [data-id="${id}"]').click(); 1`);
  await A.key('Escape');
  assert.match(await track(), /Odd Jobs 0\/3/);

  // every kind of encounter, played by turning up where it happens
  const kinds = [...Array(6).keys()].map(sidePlan);
  for (let n = 0; n < 6; n++) {
    const p = kinds[n];
    await tp(...p.start); // walk in on it once the wait is over (cut short here)
    await A.ev(`${W}.state().next = 0; 1`);
    await sleep(500);
    assert.match(await A.ev(`__world3d.action()`) || '', new RegExp(p.name.slice(0, 6)), `offer ${n}`);
    if (n < 2) await A.shot(`wilds_offer_${n}.png`);
    await A.ev(`__world3d.runAction(); 1`); await sleep(350);
    assert.ok(await A.ev(`!!${W}.state().side`), `${p.k} starts`);
    assert.equal(await A.ev(`document.getElementById('sideBox').hidden`), false);
    await A.shot(`wilds_${p.k}.png`);
    if (p.k === 'race') for (const s of p.spots) { await tp(...s); await sleep(130); }
    if (p.k === 'wisps') await A.ev(`new Promise((r) => { const t = setInterval(() => { const w = ${W}, L = w.live; if (!w.state().side) { clearInterval(t); r(1); return; } const i = L.wisps.findIndex((m) => m.visible); if (i >= 0) __world3d.tp(L.wisps[i].position.x, L.wisps[i].position.z, 0); }, 60); setTimeout(() => { clearInterval(t); r(0); }, 8000); })`);
    if (p.k === 'thief') await A.ev(`new Promise((r) => { const t = setInterval(() => { const L = ${W}.live; if (!${W}.state().side) { clearInterval(t); r(1); } else if (L.at) __world3d.tp(L.at[0], L.at[1], 0); }, 60); setTimeout(() => { clearInterval(t); r(0); }, 6000); })`);
    if (p.k === 'stray') { await tp(p.spots[0][0] + 0.5, p.spots[0][1]); await sleep(400); await A.shot('wilds_cub.png'); await A.ev(`${W}.live.fox.root.position.set(${p.spots[1][0]}, 0, ${p.spots[1][1]}); __world3d.tp(${p.spots[1]}, 0); 1`); }
    if (p.k === 'dig') { await sleep(100); await A.ev(`__world3d.runAction(); 1`); assert.ok(await A.ev(`!!${W}.state().side`), 'digging elsewhere finds nothing'); await sleep(900); await tp(...p.spots[0]); await sleep(200); assert.match(await A.ev(`__world3d.action()`), /Right here/); await A.ev(`__world3d.runAction(); 1`); }
    if (p.k === 'song') { await sleep(5200); await A.ev(`${W}.touch(${(p.seq[0] + 1) % 5}); 1`); assert.equal(await A.ev(`${W}.state().side.done.length`), 0, 'a wrong stone'); await sleep(5800);
      for (const s of p.spots) { await tp(s[0], s[1] + 1.2); await sleep(150); assert.match(await A.ev(`__world3d.action()`) || '', /stone/); await A.ev(`__world3d.runAction(); 1`); } }
    await sleep(400);
    assert.equal(await A.ev(`${W}.state().n`), n + 1, `${p.k} finished`);
    await A.ev(`Ledger.flush().then(() => 1)`); await sleep(300);
    const why = await A.ev(`refused.splice(0)`);
    assert.deepEqual(why, [], `the server agrees about the ${p.k}`);
    const e = await A.ev(`Ledger.cached().econ`);
    assert.equal(e.wild.n, n + 1); assert.ok(e.gold > 0); assert.equal(e.qlog.on.odd_jobs, Math.min(3, n + 1));
  }
  // acorns and places count, and the server agrees
  await tp(...ACORNS[0]); await sleep(500); await tp(62, 16.5); await sleep(600);
  await A.ev(`Ledger.flush().then(() => 1)`); await sleep(300);
  const e = await A.ev(`Ledger.cached().econ`);
  assert.ok(e.wild.acorns.includes(0)); assert.ok(e.qlog.on.trailblazer & 4, 'the Elder Oak was visited');
  const look = async (name, x, z, yaw, dist = 11, pitch = 0.35) => { await A.ev(`__world3d.tp(${x}, ${z}, ${yaw}); __world3d.cam(${dist}, ${pitch}); 1`); await sleep(1100); await A.shot(`wilds_at_${name}.png`); };
  await look('oak', 62, 18, 0, 13, 0.2); await look('stones', 84, 16.5, 0); await look('dell', 80, 46, 0); await look('wagon', 58, 46, 0); await look('rest', 12.5, 16.5, 0);
  await A.key('KeyM', 'm'); await sleep(700); await A.shot('wilds_map.png');
  console.log('PASS');
} finally { kill(); }
process.exit(0);
