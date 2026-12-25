// UI art tour: screenshots of the HUD and every panel, desktop and phone.
// SHOTDIR=<dir> [MODE=desktop|phone] node tests/world3d/ui.cdp.mjs   (also fails on any item without an icon file)
import { writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { launch, ready, sleep, BASE } from './harness.mjs';

const DIR = process.env.SHOTDIR || 'tests/world3d/out/ui';
mkdirSync(DIR, { recursive: true });
const FIELD = { gold: 640, bag: { slime_gel: 7, spore_cap: 4, bat_fang: 3, goblin_ear: 2, royal_jelly: 1, laurel: 1, golem_core: 1, queen_silk: 1, health_potion: 5, big_potion: 2, apple: 6, smoke_bomb: 2,
  carrot_seed: 9, wheat_seed: 4, pumpkin_seed: 2, carrot: 5, wheat: 8, pumpkin: 1, copper_ore: 3, silver_ore: 2, sun_gem: 1, minnow: 3, river_bass: 2, goldfin: 1, moonleaf: 4, glowcap: 1, root_dew: 2,
  pet_egg: 1, stamina_tonic: 2, grand_tonic: 1, block_planks: 20, block_stone: 12, block_grass: 9, block_glass: 4, block_roof: 6, block_door: 1 } };
const { player, kill } = await launch();
let bad = 0;
try {
  for (const mobile of process.env.MODE ? [process.env.MODE === 'phone'] : [false, true]) {
    const p = await player('Look', { mobile }), tag = mobile ? 'm' : 'd';
    const shot = async (n) => { await sleep(500); const r = await p.send('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(DIR, `${tag}_${n}.png`), Buffer.from(r.result.data, 'base64')); };
    await sleep(1500); await shot('armory');
    await p.go(`${BASE}/game/world3d/?area=city&hour=13&farmfast=1`);
    console.log(tag, 'ready', await ready(p, 60000));
    await sleep(2500);
    await shot('hud');
    // every HUD control is on screen and big enough to hit
    const off = await p.ev(`[...document.querySelectorAll('.actions button, .menus button, .pill, .tl, .mini')].filter((e) => e.offsetParent !== null || getComputedStyle(e).position === 'fixed').filter((e) => e.getClientRects().length).map((e) => [e.id || e.className, e.getBoundingClientRect()]).filter(([, b]) => b.left < 0 || b.top < 0 || b.right > innerWidth + 1 || b.bottom > innerHeight + 1).map(([n, b]) => n + ' ' + [b.left, b.top, b.right, b.bottom].map(Math.round))`);
    console.log(tag, 'view', await p.ev(`[innerWidth, innerHeight, visualViewport.width, visualViewport.height, getComputedStyle(document.querySelector('.combat')).display].join()`));
    if (off.length) { bad++; console.log(tag, 'OFF SCREEN', off); }
    // Fill the bag of the running game (this browser profile only)
    await p.ev(`(() => { const f = __world3d.field(); Object.assign(f.bag, ${JSON.stringify(FIELD.bag)}); f.gold = 640; return 'ok'; })()`).then((r) => console.log(tag, 'bag', r));
    await p.ev(`document.getElementById('bagBtn').dispatchEvent(new PointerEvent('pointerdown', { cancelable: true })); 1`); await shot('bag');
    await p.ev(`document.getElementById('bagPanel').scrollTop = 9999; 1`); await shot('bag2');
    await p.ev(`document.getElementById('bagBtn').dispatchEvent(new PointerEvent('pointerdown', { cancelable: true })); document.getElementById('guildBtn').dispatchEvent(new PointerEvent('pointerdown', { cancelable: true })); 1`); await shot('guild');
    await p.ev(`document.getElementById('shopClose').click(); 1`);
    for (const s of ['Potion Shop', 'The Armoury', "Builder's Yard", 'Craft']) {
      const ok = await p.ev(`(() => { const w = __world3d; if (${s === 'Craft'}) { if (!w.openCraft) return false; w.openCraft(); } else w.openShop(${JSON.stringify(s)}); return true; })()`);
      if (ok) await shot(s.replace(/\W+/g, '_').toLowerCase());
    }
    const broken = await p.ev(`[...document.images].filter((i) => i.complete && !i.naturalWidth && i.offsetParent).map((i) => i.src)`);
    if (broken.length) { bad++; console.log(tag, 'BROKEN', broken); }
  }
} finally { kill(); }
process.exit(bad ? 1 : 0);
