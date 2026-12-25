// Every body, feet and eye item shows on the GLB heroes: glboutfit.js / glbextras.js / glbhero.js have a look for it.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const ROOT = new URL('../', import.meta.url), read = (f) => readFileSync(new URL(f, ROOT), 'utf8');
const { ITEMS } = createRequire(import.meta.url)('../game/items.js');
const outfit = read('game/lib/glboutfit.js'), extras = read('game/lib/glbextras.js'), hero = read('game/lib/glbhero.js');
const keys = (src, name) => [...src.match(new RegExp(`${name} = \\{([\\s\\S]*?)\\n\\};`))[1].matchAll(/^ {2}(\w+)(?::|\()/gm), ...src.match(new RegExp(`${name} = \\{([\\s\\S]*?)\\n\\};`))[1].matchAll(/[,}] (\w+): \{ (?:boots|cloth)/g)].map((m) => m[1]);
const of = (slot) => Object.keys(ITEMS).filter((id) => ITEMS[id].slot === slot);

test('every armour and robe has a look, and every look is an item', () => assert.deepEqual(keys(outfit, 'BODY_LOOK').sort(), of('body').sort()));
test('every pair of boots has a look', () => {
  const own = [...hero.match(/GEAR_FOR_ITEM = \{(.*)\}/)[1].matchAll(/(\w+):/g)].map((m) => m[1]);
  assert.deepEqual([...keys(outfit, 'FEET_LOOK'), ...own.filter((id) => ITEMS[id].slot === 'feet')].sort(), of('feet').sort());
});
test('every eye item has a look', () => assert.deepEqual(keys(extras, 'EYES').sort(), of('eyes').sort()));
