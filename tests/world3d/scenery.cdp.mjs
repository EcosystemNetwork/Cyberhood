// The wild scenery in the running game: nothing stands on anything else, every place, door and floor can
// still be walked to, the trail joins the docks road to the Avenues, and a campfire mends you.
// Saves a picture of each place to out/. Alone on its map (nomp), so it can run beside other browser tests.
// PART=world or PART=mine runs half of it.
import assert from 'node:assert/strict';
import { launch, sleep, BASE } from './harness.mjs';

const { player, kill } = await launch();
const open = async (A, area) => {
  await A.go(`${BASE}/game/world3d/?area=${area}&hour=${process.env.HOUR || 13}&nomp=1${process.env.QUERY || ''}`);
  assert.ok(await A.ev(`new Promise((r) => { const t = setInterval(() => { if (window.__world3d && __world3d.free) { clearInterval(t); r(true); } }, 200); setTimeout(() => r(false), 60000); })`), `${area} loads`);
  await sleep(600);
  assert.deepEqual(await A.ev(`__world3d.sceneryClash`), [], `${area}: pieces standing on something`);
};
// can you walk from where you start to within `near` tiles of (x, z)?
const reach = (A, x, z, near = 2) => A.ev(`(() => { const P = __world3d.P; for (let r = 0; r <= ${near}; r++) for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) if (__world3d.walkable(Math.floor(P.x), Math.floor(P.z), Math.floor(${x}) + dx, Math.floor(${z}) + dz)) return true; return false; })()`);
const shoot = async (A, name, x, z, yaw, dist = 11, pitch = 0.42) => {
  await A.ev(`__world3d.monsters.forEach((m) => { m.dead = true; }); __world3d.tp(${x}, ${z}, ${yaw}); __world3d.cam(${dist}, ${pitch}); 1`); await sleep(1300);
  await A.shot(`scenery_${name}.png`);
};
try {
  const A = await player('Rover'), PART = process.env.PART;
  if (PART !== 'mine') {
  await open(A, 'fields');
  const places = await A.ev(`__world3d.places`);
  assert.ok(places.length >= 7);
  for (const p of places) assert.ok(await reach(A, p.x, p.z, 5), `${p.title} can be reached`);
  for (const [n, x, z] of [['docks road', 48, 58], ['the Avenues', 99, 25], ['city', 120, 73], ['mine door', 132, 121], ['arena', 145, 70], ['docks pier', 20, 80], ['shrine steps', 30, 16]]) assert.ok(await reach(A, x, z), n);
  // the title follows you in, and a fire mends you
  await A.ev(`__world3d.monsters.forEach((m) => { m.dead = true; }); __world3d.tp(84.5, 30.2, 0); 1`); await sleep(500);
  assert.equal(await A.ev(`document.getElementById('areaTitle').textContent`), "Travellers' Camp");
  const hp = `parseInt(document.getElementById('hpText').textContent.replace(/^HP /, ''), 10)`;
  await A.ev(`__world3d.setHp(20); 1`); await sleep(2500);
  assert.equal(await A.ev(hp), 20, 'not straight after being hurt');
  await sleep(5500);
  assert.ok(await A.ev(hp) > 20, 'rested');
  const shots = [['moonpond', 30.5, 17.5, 0, 9, 0.35], ['ruins', 64.5, 30.5, 0, 11], ['arch', 54.5, 31.2, -Math.PI / 2, 8, 0.25], ['camp', 84.5, 34.6, 0, 9], ['goblins', 31.5, 42, 0], ['hollow', 14.5, 41.5, 0, 10],
    ['woodcutter', 79.5, 69, 0, 8], ['beach', 7, 68.5, Math.PI, 9], ['wreck', 73.5, 103, 0.7, 11], ['shore', 89.5, 108, 3.6, 11], ['circle', 126.5, 111, 0, 9], ['garden', 107.5, 100, 0, 8], ['pedlar', 126.5, 99, 0, 8]];
  for (const s of shots) await shoot(A, ...s);
  await A.ev(`__world3d.setHp(100); 1`);
  await A.key('KeyM', 'm'); await sleep(900); await A.shot('scenery_map.png'); await A.key('KeyM', 'm');
  }
  if (PART !== 'world') for (const [area, spots] of [['cave', [['mine1', 22, 45, 0]]], ['cave_b1', [['mine2', 62, 41, 0.5]]], ['cave_b2', [['bones', 16.5, 29.5, 0.6], ['eggs', 38.5, 31, Math.PI]]]]) {
    await open(A, area);
    for (const l of await A.ev(`__world3d.ladders.map((l) => ({ x: l.x, y: l.y + 1 }))`)) assert.ok(await reach(A, l.x, l.y), `${area}: ladder at ${l.x},${l.y}`);
    for (const s of spots) await shoot(A, ...s);
  }
  console.log('PASS');
} finally { kill(); }
process.exit(0);
