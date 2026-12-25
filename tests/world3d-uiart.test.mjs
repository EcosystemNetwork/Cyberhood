// Every item, block, building and UI symbol the game shows has its Blender-rendered icon.
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { EMOJI_ICON, art, artful, EMOJI_ART } from '../game/lib/uiart.js';
import { CONSUMABLES } from '../game/world3d/shops.js';
import { FARM_ITEMS, BUILDS } from '../game/world3d/farm.js';
import { BLOCK_IDS } from '../game/world3d/blocks.js';
import { GUILD_ITEMS, CLASSES, PROFS } from '../game/world3d/guild.js';

const GAME = createRequire(import.meta.url)('../game/items.js');
const ROOT = new URL('../', import.meta.url);
const page = readFileSync(new URL('game/world3d/index.html', ROOT), 'utf8');
const has = (id) => existsSync(new URL(`game/assets/icons/${id}.webp`, ROOT));

test('every item has an icon', () => {
  const loot = [...page.match(/const LOOT = \{([\s\S]*?)\n\};/)[1].matchAll(/(\w+): \{ name:/g)].map((m) => m[1]);
  assert.ok(loot.length >= 8);
  const wear = [...readFileSync(new URL('game/lib/glbhero.js', ROOT), 'utf8').match(/GEAR_INFO = \{([\s\S]*?)\n\};/)[1].matchAll(/^\s+(\w+): \{/gm)].map((m) => m[1]);
  assert.ok(wear.length >= 4);
  const ids = [...Object.keys(GAME.ITEMS), ...Object.keys(CONSUMABLES), ...Object.keys(FARM_ITEMS), ...Object.keys(GUILD_ITEMS), ...loot, ...wear,
    ...BLOCK_IDS.map((b) => 'block_' + b), ...Object.keys(BUILDS).map((b) => 'build_' + b), ...Object.values(EMOJI_ART)];
  assert.deepEqual(ids.filter((id) => !has(id) && !EMOJI_ICON[id]), []);
});

test('every icon a page names exists', () => {
  for (const f of ['game/world3d/index.html', 'game/sea3d/index.html', 'game/index.html', 'game/lib/uiart.js']) {
    const src = readFileSync(new URL(f, ROOT), 'utf8');
    for (const [, id] of src.matchAll(/assets\/icons\/(\w+)\.webp/g)) assert.ok(has(id), `${f}: ${id}`);
    for (const [, id] of src.matchAll(/['"](ui_\w+)['"]/g)) assert.ok(has(id), `${f}: ${id}`);
  }
});

test('guild classes and trades swap their emoji for art', () => {
  for (const c of [...Object.values(CLASSES), ...Object.values(PROFS)]) assert.match(artful(c.emoji), /^<img [^>]+>$/, c.name);
  assert.equal(artful('Lv 3 · plain'), 'Lv 3 · plain');
  assert.match(art('apple'), /icons\/apple\.webp/);
});
