// Environment art tour: screenshots of each district from a few camera angles.
// SHOTDIR=<dir> TAG=<prefix> HOUR=13 node tests/world3d/tour.cdp.mjs
import { writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { launch, ready, sleep, BASE } from './harness.mjs';

const DIR = process.env.SHOTDIR || 'tests/world3d/out/tour', TAG = process.env.TAG || 'shot', HOUR = process.env.HOUR || '13';
mkdirSync(DIR, { recursive: true });
const SPOTS = (process.env.SPOTS ? JSON.parse(process.env.SPOTS) : [
  ['fields', 120, 107, 0.6], ['city', 120, 75, 2.4], ['avenues', 120, 44, 0], ['woods', 92, 69, 1.6], ['docks', 30, 69, 1.2], ['shore', 84, 106, 3.4], ['colo', 140, 70, -1.57],
]);
const { player, kill } = await launch();
try {
  const A = await player('Tour');
  await A.go(`${BASE}/game/world3d/?area=fields&hour=${HOUR}&farmfast=1`);
  console.log('ready', await ready(A, 40000));
  await sleep(2500);
  for (const [name, x, z, yaw] of SPOTS) {
    await A.ev(`__world3d.tp(${x}, ${z}, ${yaw}); __world3d.cam(9, 0.32); 1`); await sleep(2200);
    await A.shot('_t.png');
    const r = await A.send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(join(DIR, `${TAG}_${name}_a.png`), Buffer.from(r.result.data, 'base64'));
    await A.ev(`__world3d.cam(26, 0.62); 1`); await sleep(1500);
    const r2 = await A.send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(join(DIR, `${TAG}_${name}_b.png`), Buffer.from(r2.result.data, 'base64'));
  }
  console.log('info', JSON.stringify(await A.ev(`__world3d.info()`)));
} finally { kill(); }
process.exit(0);
