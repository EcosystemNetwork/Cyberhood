// Hats, shields, off-hand items and pets on the GLB heroes (lib/glbextras.js), in the anim lab: every one
// loads, a hat sits on the head, a shield stays by the arm through a run and a swing, a pet follows.
// Pictures land in out/extras_*.png.
import assert from 'node:assert/strict';
import { launch, BASE } from './harness.mjs';

const { player, kill } = await launch();
const lab = async (p, q) => {
  await p.go(`${BASE}/game/world3d/anim-lab.html?${q}&w=420&h=480&t=0.4&zoom=1.4`);
  const t = await p.ev(`new Promise((r) => { const i = setInterval(() => { if (/READY|ERROR/.test(document.title)) { clearInterval(i); r(document.title + ' ' + document.getElementById('hud').textContent); } }, 100); setTimeout(() => r('TIMEOUT'), 30000); })`);
  assert.match(t, /^READY/, `${q}: ${t}`);
};
// the middle of what glbextras hung on a bone (its groups are the bone's only unnamed ones), relative to the hero's feet
const HUNG = (bone) => `(() => { const { THREE, hero } = __lab; hero.root.updateMatrixWorld(true); let b; hero.root.traverse((o) => { if (o.isBone && o.name.endsWith('${bone}')) b = o; });
  const g = b.children.find((c) => !c.isBone && c.type === 'Group'); if (!g) return null; const c = new THREE.Box3().setFromObject(g).getCenter(new THREE.Vector3()), w = b.getWorldPosition(new THREE.Vector3());
  return { y: c.y - hero.root.position.y, d: c.distanceTo(w) }; })()`;
try {
  const [A, B, C] = await Promise.all(['A', 'B', 'C'].map((n) => player(n)));
  for (const p of [A, B, C]) await p.send('Emulation.setDeviceMetricsOverride', { width: 420, height: 480, deviceScaleFactor: 1, mobile: false });
  const hats = await A.ev(`(async () => (await import('/game/lib/hero3d.js')).HATS)()`), shields = await A.ev(`(async () => (await import('/game/lib/hero3d.js')).SHIELDS)()`);
  assert.ok(hats.includes('straw_hat') && !hats.includes('ranger_hood') && shields.includes('golem_guard') && !shields.includes('lantern'));
  await Promise.all([
    (async () => { for (const h of hats) { await lab(A, `hero=human&view=front&mode=idle&move=0&head=${h}`); const r = await A.ev(HUNG('Head')); assert.ok(r && r.y > 1.4 && r.y < 1.85, `${h} on the head: ${JSON.stringify(r)}`); await A.shot(`extras_${h}.png`); } })(),
    (async () => { for (const s of shields) for (const m of ['mode=idle&move=0', 'mode=run', 'mode=attack&move=0&eq=war_hammer&t=0.17']) { await lab(B, `hero=human&view=side&lhand=${s}&${m}`); const r = await B.ev(HUNG('LeftForeArm')); assert.ok(r && r.d < 0.45, `${s} by the arm, ${m}: ${JSON.stringify(r)}`); await B.shot(`extras_${s}_${m.slice(5, 8)}.png`); } })(),
    (async () => {
      for (const o of ['lantern', 'crystal_orb', 'tome_of_sparks']) { await lab(C, `hero=human&view=front&mode=idle&move=0&lhand=${o}`); assert.ok(await C.ev(HUNG('LeftHand')), o); await C.shot(`extras_${o}.png`); }
      for (const t of ['baby_golem', 'spiderling', 'forest_fox', 'void_familiar', 'parrot']) for (const hero of ['human', 'rogue']) {
        await lab(C, `hero=${hero}&view=front&mode=run&pet=${t}&t=1.5`);
        if (t !== 'parrot') { const d = await C.ev(`(() => { const { hero, scene, THREE } = __lab, g = scene.children.filter((o) => o.type === 'Group' && o !== hero.root); return g.length === 1 ? g[0].position.distanceTo(hero.root.position) : -1; })()`); assert.ok(d > 0.3 && d < 3, `${t} keeps up: ${d}`); }
        await C.shot(`extras_${t}_${hero}.png`);
      }
    })(),
  ]);
  console.log('PASS');
} finally { kill(); }
process.exit(0);
