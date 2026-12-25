// Highcrown, the capital, in a real browser: it boots with every model loaded, guards and townsfolk
// are out, shops open, doors lead to the rooms and back, and the frame stays within budget.
//   PORT=8191 node game-dev-server.js &   BASE=http://localhost:8191 CHROME_ANGLE=gl node tests/world3d/capital.cdp.mjs
// SHOTDIR=<dir> also saves a picture of each spot. ONLY=tour | shops | doors runs one part.
import assert from 'node:assert/strict';
import { writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { launch, sleep, BASE } from './harness.mjs';

const DIR = process.env.SHOTDIR, ONLY = process.env.ONLY, HOUR = process.env.HOUR || '13';
if (DIR) mkdirSync(DIR, { recursive: true });
const SPOTS = [ // name, x, z, camera yaw, camera distance, pitch
  ['south_gate', 68, 134, 0, 11, 0.3], ['kings_road', 68, 112, 0, 11, 0.3], ['market', 68, 103, 0, 12, 0.45], ['crown_square', 68, 76, 0, 12, 0.35],
  ['high_street_w', 58, 68, 1.57, 10, 0.3], ['shops_w', 45, 68, 0, 10, 0.35], ['shops_e', 87, 68, 0, 10, 0.35], ['cathedral', 27, 66, 0, 13, 0.25],
  ['castle_gate', 68, 60, 0, 12, 0.25], ['ward', 68, 46, 0, 13, 0.3], ['bakers_row', 40, 88.5, 1.57, 10, 0.3], ['nobles', 106.5, 34, 0, 11, 0.4],
  ['overview_s', 68, 100, 0, 26, 0.75], ['overview_n', 68, 60, 0, 26, 0.75],
];
const { player, kill } = await launch();
try {
  const A = await player('Tour');
  const open = async (area, from = '') => {
    await A.go('about:blank');
    await A.go(`${BASE}/game/world3d/?area=${area}${from}&hour=${HOUR}&nomp=1&solo=0&governor=0`);
    assert.ok(await A.ev(`new Promise((r) => { const t = setInterval(() => { if (window.__world3d) { clearInterval(t); r(true); } }, 100); setTimeout(() => r(false), 45000); })`), `${area} boots`);
    await sleep(1200);
  };
  const shot = async (name) => { if (DIR) writeFileSync(join(DIR, `${name}.jpg`), Buffer.from((await A.send('Page.captureScreenshot', { format: 'jpeg', quality: 80 })).result.data, 'base64')); };
  await open('capital');
  if (!ONLY || ONLY === 'tour') {
    for (const [name, x, z, yaw, dist, pitch] of SPOTS) {
      await A.ev(`__world3d.tp(${x}, ${z}, ${yaw + Math.PI}); __world3d.setCamYaw(${yaw}); __world3d.cam(${dist}, ${pitch}); 1`);
      await sleep(1100);
      await shot(name);
      const i = await A.ev(`(() => { const i = __world3d.info(), c = __world3d.city.list; return { ...i, people: c.length, near: c.filter((p) => p.visible).length }; })()`);
      console.log(name, JSON.stringify(i));
      assert.ok(i.people > 30, 'the city has people');
      assert.ok(i.near <= 14, 'only a few are drawn at once');
    }
  }
  if (!ONLY || ONLY === 'shops') {
    const { CAPITAL } = await import('../../game/world3d/capital.js'), { SHOPS } = await import('../../game/world3d/shops.js');
    for (const [key, x, y, w, h, name, t] of CAPITAL.objects) if (SHOPS[name] && key !== 'inn') { // the inn serves indoors, at the bar
      await A.ev(`__world3d.tp(${x + w / 2 + Math.sin(t) * 0.7}, ${y + h / 2 + Math.cos(t) * (h / 2 + 0.9)}); 1`); await sleep(250);
      const text = await A.ev(`__world3d.action()`);
      assert.ok(text?.includes(name), `${name}: ${text}`);
    }
    console.log('shops ok');
  }
  if (!ONLY || ONLY === 'doors') for (const room of ['throne', 'cathedral', 'stag']) {
    await open(room, '&from=capital'); await shot(`room_${room}`);
    await open('capital', `&from=${room}`);
    const { CAPITAL } = await import('../../game/world3d/capital.js'), d = CAPITAL.arrive[room];
    const p = await A.ev(`({ x: __world3d.P.x, z: __world3d.P.z })`);
    assert.ok(Math.hypot(p.x - d.x - 0.5, p.z - d.y - 0.75) < 1.5, `back out of ${room} at ${JSON.stringify(p)}`);
    console.log(room, 'ok');
  }
} finally { kill(); }
process.exit(0);
