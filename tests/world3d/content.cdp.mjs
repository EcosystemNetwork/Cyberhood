// The newer crops, plot decorations and gear in the running game: a planted plot with everything on
// it, the crafting table's tabs, and a line-up of heroes wearing the gear. Saves pictures to out/.
// Alone on its map (nomp), so it can run beside other browser tests.
import assert from 'node:assert/strict';
import { launch, sleep, BASE } from './harness.mjs';

const { player, kill } = await launch();
try {
  const A = await player('Red');
  await A.go(`${BASE}/game/world3d/?area=avenues&farmfast=1&hour=13&nomp=1${process.env.QUERY || ''}`);
  assert.ok(await A.ev(`new Promise((r) => { const t = setInterval(() => { if (window.__world3d && __world3d.farms) { clearInterval(t); r(true); } }, 200); setTimeout(() => r(false), 60000); })`));
  const p = await A.ev(`(() => { const q = __world3d.plots.find((x) => x.id === 1); return { i0: q.i0, j0: q.j0 }; })()`);
  await A.ev(`__world3d.claimPlot(__world3d.plots.find((x) => x.id === 1)); 1`);
  assert.equal(await A.ev(`__world3d.myFarm().id`), 1);
  // every crop, half grown and ripe, and one of every new decoration
  const { crops, builds } = await A.ev(`(async () => {
    const { CROPS, BUILDS } = await import('/game/world3d/farm.js'), f = __world3d.myFarm(), now = Date.now();
    Object.keys(CROPS).forEach((k, i) => { for (let j = 0; j < 2; j++) { f.crops[(5 + i) + ',' + (8 + j)] = { k, t: now - 1e9 }; f.crops[(5 + i) + ',' + (11 + j)] = { k, t: now - CROPS[k].grow * 600 }; } });
    for (const k of Object.keys(CROPS)) __world3d.field().bag[k + '_seed'] = 5;
    Object.assign(__world3d.field().bag, { corn: 2, wheat: 1, carrot: 1 }); __world3d.field().gold = 900;
    return { crops: Object.keys(CROPS).length, builds: Object.keys(BUILDS).length - 3 };
  })()`);
  await A.ev(`__world3d.tp(${p.i0 + 8.5}, ${p.j0 + 5.5}, Math.PI); 1`); await sleep(2500);
  assert.equal(await A.ev(`document.querySelectorAll('#seedBar .seed').length`), crops, 'a seed for every crop');
  const hud = (on) => A.ev(`[...document.body.children].forEach((e) => { if (e.tagName !== 'CANVAS' && !e.querySelector('canvas#c, canvas#game')) e.style.visibility = '${on ? '' : 'hidden'}'; }); 1`);
  await hud(false); await sleep(300);
  await A.shot('content_crops.png');
  await A.ev(`(async () => {
    const { BUILDS } = await import('/game/world3d/farm.js'), f = __world3d.myFarm();
    f.crops = {}; f.builds = [];
    let x = 1;
    for (const k of Object.keys(BUILDS).filter((b) => !['altar', 'clubhouse', 'scarecrow'].includes(b))) { f.builds.push({ k, i: x, j: 9, r: 2 }); x += BUILDS[k].size + 1; }
  })()`);
  await A.ev(`__world3d.tp(${p.i0 + 9}, ${p.j0 + 6}, Math.PI); 1`); await sleep(1500);
  await A.shot('content_decor.png');
  await hud(true);
  await A.key('Digit7', '7'); await sleep(200);
  assert.match(await A.ev(`document.querySelector('#seedBar .on').textContent`), /Sunflower/);
  await A.key('KeyG', 'g'); await sleep(500);
  assert.equal(await A.ev(`document.querySelectorAll('#buildBar .seed').length`), 3 + 6 + builds);
  await A.shot('content_buildbar.png');
  await A.key('KeyG', 'g');
  // the crafting table: each tab, and cooking something
  const tab = async (t) => { await A.ev(`document.querySelector('#shopTabs [data-tab="${t}"]').click(); 1`); await sleep(500); await A.shot(`content_craft_${t}.png`); };
  await A.ev(`__world3d.openCraft(); 1`); await sleep(200);
  await tab('potions'); await tab('food');
  await A.ev(`document.querySelector('[data-act="craft"][data-id="corn_chowder"]').click(); 1`);
  assert.equal(await A.ev(`__world3d.field().bag.corn_chowder`), 1);
  await tab('gear');
  await A.ev(`document.getElementById('shopClose').click(); 1`);
  const broken = await A.ev(`[...document.images].filter((i) => i.complete && !i.naturalWidth).map((i) => i.src)`);
  assert.deepEqual(broken, []);

  // the gear, on the code-built hero
  const errors = await A.ev(`(async () => {
    const THREE = await import('three'), { makeHero3D } = await import('/game/lib/hero3d.js');
    const LOOKS = [
      { head: 'straw_hat', body: 'farmer_overalls', rhand: 'garden_scythe', feet: 'garden_clogs', eyes: 'bloom_shades' }, { head: 'laurel_circlet', body: 'farmer_overalls', rhand: 'copper_axe', lhand: 'bark_shield' },
      { body: 'golem_plate', rhand: 'war_hammer', lhand: 'golem_guard', pet: 'baby_golem' }, { body: 'golem_plate', rhand: 'crystal_spear', head: 'laurel_circlet', eyes: 'bloom_shades' },
      { body: 'silkweave_robe', rhand: 'moon_staff', feet: 'silk_slippers', pet: 'spiderling' }, { body: 'silkweave_robe', rhand: 'sunblade', lhand: 'garden_scythe' }];
    const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(26, 2.4, 0.1, 50), out = [];
    scene.background = new THREE.Color('#8fb7a8');
    scene.add(new THREE.HemisphereLight('#ffffff', '#8a7aa0', 1.6)); const sun = new THREE.DirectionalLight('#fff2d8', 2.4); sun.position.set(3, 5, 6); scene.add(sun);
    LOOKS.forEach((equipment, i) => { try {
      const h = makeHero3D({ skin: 1, hc: i % 5, hs: 'short', equipment }); h.root.position.x = (i - 2.5) * 1.25; h.root.rotation.y = -0.25; scene.add(h.root);
      for (let k = 0; k < 20; k++) h.update?.(0.03, { scene });
    } catch (e) { out.push(e.message); } });
    cam.position.set(0, 1.1, 7.6); cam.lookAt(0, 0.72, 0);
    const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); r.setSize(1280, 533); r.render(scene, cam);
    Object.assign(r.domElement.style, { position: 'fixed', left: 0, top: 0, zIndex: 9999 }); r.domElement.id = 'lineup'; document.body.appendChild(r.domElement);
    // and the 2D sprites
    const d = document.createElement('div'); d.style.cssText = 'position:fixed;left:0;top:533px;z-index:9999;width:1280px;height:187px;background:#e8d8b0;display:flex;justify-content:space-around;zoom:1';
    d.innerHTML = LOOKS.map((equipment) => SPRITE.html({ skin: 1, hc: 1, hs: 'short', equipment }).replace('width="40" height="48"', 'style="width:160px;height:187px;image-rendering:pixelated"')).join(''); document.body.appendChild(d);
    return out;
  })()`);
  assert.deepEqual(errors, []);
  await sleep(400);
  await A.shot('content_gear.png');
  console.log('PASS');
} finally { kill(); }
process.exit(0);
