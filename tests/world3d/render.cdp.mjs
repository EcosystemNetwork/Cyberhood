// Graphics presets, render-target sizes and the frame-rate governor, on land and at sea.
//   PORT=8137 node game-dev-server.js, then: node tests/world3d/render.cdp.mjs
import assert from 'node:assert/strict';
import { launch, sleep, BASE } from './harness.mjs';

const { player, kill } = await launch();
// each player is its own browser context, so the cases run side by side
async function open(name, dpr, path, hook, before = '1') {
  const p = await player(name);
  await p.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: dpr, mobile: false });
  await p.ev(before);
  p.boot = async () => {
    await p.go('about:blank'); // the old page's hook must not answer for the new one
    await p.go(BASE + path);
    assert.ok(await p.ev(`new Promise((r) => { const t = setInterval(() => { if (window.${hook}) { clearInterval(t); r(true); } }, 100); setTimeout(() => r(false), 40000); })`), `${name} boots`);
    return p.gfx();
  };
  p.gfx = () => p.ev(`${hook}.gfx()`);
  return p;
}
const LAND = '/game/world3d/?area=fields&hour=13&nomp=1', SEA = '/game/sea3d/?';
try {
  await Promise.all([
    (async () => {
      const A = await open('Red', 2, LAND + '&governor=0', '__world3d');
      let g = await A.boot();
      assert.deepEqual([g.preset, g.shadowMap, g.bloom, g.pixelRatio], ['high', 2048, true, 2]);
      assert.equal(g.bloomW, 1280, 'bloom starts at half of the 2560 px frame, not double-scaled');
      await A.ev(`document.getElementById('gfxBtn').click(); 1`);
      g = await A.gfx();
      assert.deepEqual([g.preset, g.shadowMap, g.bloom, g.pixelRatio], ['low', 1024, false, 1.25]);
      assert.equal(await A.ev(`document.querySelector('#gfxBtn .lbl').textContent.trim()`), 'Low');
      await sleep(400);
      await A.shot('render-low-switched.png'); // no canvas MSAA here: goes through the composer
      assert.equal((await A.boot()).preset, 'low', 'the choice survives a reload');
      await sleep(400);
      await A.shot('render-low.png');
      // a resize keeps the preset's pixel ratio
      await A.send('Emulation.setDeviceMetricsOverride', { width: 1000, height: 600, deviceScaleFactor: 2, mobile: false });
      await sleep(300);
      assert.equal(await A.ev(`document.getElementById('scene').width`), 1250);
      console.log('presets ok');
    })(),
    (async () => {
      const B = await open('Sea', 2, SEA + 'governor=0', '__sea3d');
      const g = await B.boot();
      assert.deepEqual([g.preset, g.bloomW, g.pixelRatio], ['high', 1280, 2]);
      await B.ev(`localStorage.setItem('w3d.gfx', 'low'); 1`);
      const l = await B.boot();
      assert.deepEqual([l.preset, l.bloom, l.shadowMap, l.pixelRatio], ['low', false, 1024, 1.25], 'the choice made ashore holds at sea');
      await B.shot('render-sea-low.png');
      console.log('sea ok');
    })(),
    (async () => {
      const C = await open('Slow', 1, LAND + '&gfx=high', '__world3d');
      await C.boot();
      // hold the main thread so every frame runs long: the governor must react, and stop at its floor
      await C.ev(`(function slow() { const t = performance.now(); while (performance.now() - t < 45); requestAnimationFrame(slow); })(); 1`);
      let g;
      for (let i = 0; i < 60 && (g = await C.gfx()).scale === 1; i++) await sleep(250);
      assert.ok(g.scale < 1 && g.scale >= 0.68, JSON.stringify(g));
      assert.ok(Math.abs(g.pixelRatio - g.scale) < 1e-6, 'the scale reaches the renderer');
      console.log('governor ok', g.scale);
    })(),
  ]);
} finally { kill(); }
process.exit(0);
