// Armour, robes, boots and eye gear on the GLB heroes (lib/glboutfit.js, lib/glbextras.js), in the anim lab:
// every item shows, stays on the body through a run and a swing, and is quick to put on.
// Pictures land in out/outfit_*.png.
import assert from 'node:assert/strict';
import { launch, BASE } from './harness.mjs';

const { player, kill } = await launch();
const lab = async (p, q) => {
  await p.go(`${BASE}/game/world3d/anim-lab.html?${q}&w=420&h=480&zoom=1.4`);
  const t = await p.ev(`new Promise((r) => { const i = setInterval(() => { if (/READY|ERROR/.test(document.title)) { clearInterval(i); r(document.title + ' ' + document.getElementById('hud').textContent); } }, 100); setTimeout(() => r('TIMEOUT'), 30000); })`);
  assert.match(t, /^READY/, `${q}: ${t}`);
};
// the outfit's pieces: how many, and how far any point drawn strays from the nearest joint (m)
const LOOK = `(() => { const { THREE, hero } = __lab, v = new THREE.Vector3(), j = []; hero.root.updateMatrixWorld(true); let n = 0, far = 0, bad = 0, drawn = 0;
  hero.root.traverse((o) => { if (o.isBone) j.push(o.getWorldPosition(new THREE.Vector3())); });
  hero.root.traverse((o) => { if (o.name !== 'outfit') return; n++; o.skeleton.update(); const p = o.geometry.attributes.position, e = o.geometry.attributes.aEdge;
    for (let i = 0; i < p.count; i += 3) { if (e.getX(i) <= 0) continue; drawn++; o.applyBoneTransform(i, v.fromBufferAttribute(p, i)); v.applyMatrix4(o.matrixWorld); if (!Number.isFinite(v.x + v.y + v.z)) { bad++; continue; } far = Math.max(far, Math.min(...j.map((q) => q.distanceTo(v)))); } });
  return { n, far, bad, drawn }; })()`;
try {
  const P = await Promise.all(['A', 'B', 'C'].map((n) => player(n)));
  for (const p of P) await p.send('Emulation.setDeviceMetricsOverride', { width: 420, height: 480, deviceScaleFactor: 1, mobile: false });
  await lab(P[0], 'hero=human&mode=idle&t=0.1');
  const L = await P[0].ev(`(async () => { const o = await import('/game/lib/glboutfit.js'), x = await import('/game/lib/glbextras.js'); const f = Object.entries(o.FEET_LOOK); return { body: Object.keys(o.BODY_LOOK), feet: f.map(([k]) => k), shins: f.filter(([, v]) => v.pieces).map(([k]) => k), eyes: x.EYEWEAR }; })()`);
  const jobs = [];
  for (const b of L.body) { jobs.push([`${b}_front`, `hero=human&view=front&mode=idle&move=0&t=0.4&body=${b}`, 1], [`${b}_run`, `hero=human&view=side&mode=run&t=0.55&body=${b}&wear=leather_pants,leather_boots,medieval_tunic`, 1], [`${b}_rogue`, `hero=rogue&view=front&mode=attack&move=0&eq=iron_sword&t=0.17&body=${b}`, 1]); }
  for (const f of L.feet) jobs.push([f, `hero=human&view=side&mode=run&t=0.5&feet=${f}`, L.shins.includes(f) ? 2 : 0]);
  for (const e of L.eyes) for (const h of ['human', 'rogue']) jobs.push([`${e}_${h}`, `hero=${h}&view=front&mode=idle&move=0&t=0.4&ly=1.42&cy=1.42&zoom=4&eyes=${e}&hood=0`, 0, 'eyes']);
  jobs.push(['chain_coif', 'hero=human&view=front&mode=idle&move=0&t=0.4&ly=1.42&cy=1.42&head=chain_coif&body=chainmail', 2], ['rogue_hood', 'hero=human&view=front&mode=idle&move=0&t=0.4&head=rogue_hood', 0]);
  await Promise.all(P.map(async (p, i) => { for (let k = i; k < jobs.length; k += P.length) {
    const [name, q, least, eyes] = jobs[k]; await lab(p, q);
    const r = await p.ev(LOOK);
    assert.ok(r.n >= least && !r.bad && r.far < 0.42 && (!least || r.drawn > 50), `${name}: ${JSON.stringify(r)}`);
    if (eyes) { const d = await p.ev(`(() => { const { THREE, hero } = __lab; let b; hero.root.updateMatrixWorld(true); hero.root.traverse((o) => { if (o.isBone && /Head$/.test(o.name)) b = o; }); const g = b.children.find((c) => !c.isBone && c.type === 'Group'); if (!g) return null; const c = new THREE.Box3().setFromObject(g), y = (c.min.y + c.max.y) / 2; return { y, w: c.max.x - c.min.x }; })()`); assert.ok(d && d.y > 1.3 && d.y < 1.52 && d.w < 0.25, `${name} on the face: ${JSON.stringify(d)}`); }
    await p.shot(`outfit_${name}.png`);
  } }));
  // putting one on: the first time (fitted), then again (from the cache)
  await lab(P[0], 'hero=human&mode=idle&t=0.1');
  const ms = await P[0].ev(`(async () => { const { makeGlbHero, START_WEAR } = await import('/game/lib/glbhero.js'); const time = (body) => { const t = performance.now(); makeGlbHero({ wear: START_WEAR.human, equipment: { body, feet: 'iron_greaves' } }).dispose?.(); return performance.now() - t; }; return { plain: time('none'), first: time('steel_armor'), again: time('steel_armor') }; })()`);
  console.log('ms to build a hero:', JSON.stringify(ms));
  assert.ok(ms.first < 1500 && ms.again < ms.plain + 120, JSON.stringify(ms));
  console.log(`PASS (${jobs.length} looks)`);
} finally { kill(); }
process.exit(0);
