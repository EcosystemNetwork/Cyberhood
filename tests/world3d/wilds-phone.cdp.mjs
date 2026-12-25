// The quest button, tracker and encounter banner on a phone: on screen, and not on top of each other or the rest of the HUD.
import assert from 'node:assert/strict';
import { launch, sleep, BASE } from './harness.mjs';
const { player, kill } = await launch();
try {
  const A = await player('Rover', { mobile: true });
  await A.go(`${BASE}/game/world3d/?area=fields&hour=13&nomp=1`);
  assert.ok(await A.ev(`new Promise((r) => { const t = setInterval(() => { if (window.__world3d && __world3d.wild()) { clearInterval(t); r(true); } }, 200); setTimeout(() => r(false), 40000); })`));
  await A.ev(`__world3d.monsters.forEach((m) => { m.dead = true; }); __world3d.quests().act({ t: 'q_take', id: 'odd_jobs' }); __world3d.quests().act({ t: 'q_take', id: 'trailblazer' }); const s = __world3d.wild().state(); s.n = 0; s.next = 0; s.side = null; 1`);
  const { sidePlan } = await import('../../game/world3d/wilds.js');
  const apart = async (when) => {
    const hit = await A.ev(`(() => { const all = ['.tl', '#questBtn', '#questTrack', '#sideBox', '#nearChip', '.mini', '.pills', '#bagBtn', '#guildBtn', '#chatBtn', '#soundBtn', '#gfxBtn', '.combat'].map((s) => [s, document.querySelector(s)]).filter(([, e]) => e && e.getClientRects().length).map(([s, e]) => [s, e.getBoundingClientRect()]);
      const out = []; for (const [s, r] of all) if (r.left < 0 || r.right > innerWidth + 1) out.push(s + ' off screen');
      all.forEach(([a, p], i) => all.slice(i + 1).forEach(([b, q]) => { if (p.left < q.right - 2 && q.left < p.right - 2 && p.top < q.bottom - 2 && q.top < p.bottom - 2) out.push(a + ' x ' + b); })); return out; })()`);
    await A.shot(`wilds_phone_${when}.png`);
    assert.deepEqual(hit, [], when);
  };
  await A.ev(`__world3d.tp(${sidePlan(0).start}, 0); 1`); await sleep(900);
  await apart('offer');
  await A.ev(`__world3d.runAction(); 1`); await sleep(500);
  await apart('playing');
  console.log('PASS');
} finally { kill(); }
process.exit(0);
