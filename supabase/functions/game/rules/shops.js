/* ============================================================================
   Shops, sell prices and crafting recipes for the 3D world. Edit freely.

   - SHOPS: keyed by the building's sign name in /game/world3d (the object's
     name in AREAS). `stock` is [id, price in gold]; ids are gear from
     /game/items.js (GAME.ITEMS) or consumables below.
   - SELL: what a shop pays for one of each bag item.
   - RECIPES: made at the crafting table in the Workshop. `needs` are bag
     items (monster drops, consumables); `gold` is an extra fee; `qty` makes
     more than one. `food` puts it on the crafting table's Cooking tab.
   - CONSUMABLES: bag items you can drink / eat for HP (click them in the bag,
     or press H for the best potion you have).
   ============================================================================ */

import { BLOCKS, BLOCK_IDS } from './blocks.js';

export const CONSUMABLES = {
  health_potion: { name: 'Health Potion', heal: 40, emoji: '\u{1F9EA}' },
  big_potion:    { name: 'Big Potion',    heal: 100, emoji: '⚗️' },
  apple:         { name: 'Apple',         heal: 10, emoji: '\u{1F34E}' },
  smoke_bomb:    { name: 'Smoke Bomb',    smoke: 2.5, emoji: '\u{1F4A8}' }, // vanish for a moment (N)
  // cooked from what grows on a plot (RECIPES)
  berry_tart:    { name: 'Berry Tart',    heal: 30, emoji: '\u{1F967}' },
  tomato_soup:   { name: 'Tomato Soup',   heal: 50, emoji: '\u{1F372}' },
  corn_chowder:  { name: 'Corn Chowder',  heal: 70, emoji: '\u{1F963}' },
  pumpkin_pie:   { name: 'Pumpkin Pie',   heal: 150, emoji: '\u{1F967}' },
};

export const SHOPS = {
  'Potion Shop': {
    keeper: 'Wren',
    greeting: 'Potions, wands and a little gossip. What will it be?',
    stock: [['health_potion', 15], ['big_potion', 45], ['smoke_bomb', 25], ['apprentice_wand', 45], ['fire_wand', 140], ['ice_wand', 160],
      ['oak_staff', 70], ['thunder_staff', 260], ['tome_of_sparks', 60], ['crystal_orb', 220], ['wizard_hat', 40], ['mage_robe', 80]],
  },
  'The Armoury': {
    keeper: 'Mira',
    greeting: 'Steel for the brave. Bring me goblin ears and we can talk.',
    stock: [['iron_sword', 50], ['wooden_shield', 35], ['iron_helm', 45], ['leather_boots', 25], ['cutlass', 110], ['boomerang', 120],
      ['chainmail', 120], ['steel_armor', 160], ['tower_shield', 140], ['mirror_shield', 240], ['iron_greaves', 70],
      ['hermes_sandals', 220], ['windrunner_boots', 200]],
  },
  'Seed Shop': {
    keeper: 'Farmer Bo',
    greeting: 'Seeds for your plot! Carrots are quick, pumpkins pay best.',
    stock: [['carrot_seed', 2], ['wheat_seed', 3], ['strawberry_seed', 4], ['tomato_seed', 5], ['corn_seed', 6], ['sunflower_seed', 8], ['pumpkin_seed', 10],
      ['straw_hat', 20], ['farmer_overalls', 45], ['garden_clogs', 25], ['garden_scythe', 40]],
  },
  "Builder's Yard": {
    keeper: 'Mason',
    greeting: 'Blocks by the piece! Build whatever you like on your own plot.',
    stock: BLOCK_IDS.map((id) => ['block_' + id, BLOCKS[id].price]),
  },
  'Fruit Stall': {
    keeper: 'Old Fenn',
    greeting: 'Fresh from the fields! Mind the slimes on your way out.',
    stock: [['apple', 4], ['health_potion', 18]],
  },
};

export const SELL = { carrot: 3, wheat: 4, pumpkin: 45, strawberry: 5, tomato: 5, corn: 10, sunflower: 40, slime_gel: 3, spore_cap: 4, bat_fang: 5, goblin_ear: 8, royal_jelly: 40, health_potion: 6, big_potion: 18, apple: 1, smoke_bomb: 8,
  berry_tart: 10, tomato_soup: 14, corn_chowder: 22, pumpkin_pie: 45, // less than the crops in them
  // brought home by Guild expeditions (guild.js)
  copper_ore: 3, silver_ore: 9, sun_gem: 120, minnow: 2, river_bass: 7, goldfin: 110, moonleaf: 3, glowcap: 90, root_dew: 15,
  pet_egg: 40, stamina_tonic: 6, grand_tonic: 30 };

export const RECIPES = [
  // the first gear loop: beat a slime and a bat, grab their drops and 10 gold, forge a fire staff
  { id: 'inferno_staff', needs: { slime_gel: 1, bat_fang: 1 }, gold: 10 },
  { id: 'health_potion', needs: { slime_gel: 2, spore_cap: 1 }, gold: 0, qty: 2 },
  { id: 'big_potion', needs: { royal_jelly: 1, slime_gel: 3 }, gold: 10 },
  { id: 'apprentice_wand', needs: { slime_gel: 3, bat_fang: 1 }, gold: 0 },
  { id: 'fire_wand', needs: { spore_cap: 3, bat_fang: 2, goblin_ear: 1 }, gold: 20 },
  // Guild tonics, from what expeditions bring home: give a companion stamina back (guild.js TONICS)
  { id: 'stamina_tonic', needs: { moonleaf: 2, minnow: 1 }, gold: 0 },
  { id: 'grand_tonic', needs: { glowcap: 1, river_bass: 2, moonleaf: 2 }, gold: 15 },
  // cooking, from the farm
  { id: 'berry_tart', food: true, needs: { strawberry: 2, wheat: 1 }, gold: 0 },
  { id: 'tomato_soup', food: true, needs: { tomato: 3, carrot: 1 }, gold: 0 },
  { id: 'corn_chowder', food: true, needs: { corn: 2, wheat: 1, carrot: 1 }, gold: 0 },
  { id: 'pumpkin_pie', food: true, needs: { pumpkin: 1, wheat: 2 }, gold: 0 },
  // the smithy's bigger work: ores from expeditions, trophies from the arena and the Mine's giants
  { id: 'copper_axe', needs: { copper_ore: 8, goblin_ear: 2 }, gold: 30 },
  { id: 'bark_shield', needs: { moonleaf: 8, spore_cap: 4 }, gold: 30 },
  { id: 'bloom_shades', needs: { sunflower: 2, silver_ore: 1 }, gold: 20 },
  { id: 'laurel_circlet', needs: { laurel: 6, silver_ore: 2 }, gold: 60 },
  { id: 'moon_staff', needs: { moonleaf: 10, glowcap: 1, silver_ore: 4 }, gold: 80 },
  { id: 'war_hammer', needs: { copper_ore: 10, silver_ore: 6, royal_jelly: 2 }, gold: 100 },
  { id: 'crystal_spear', needs: { golem_core: 1, silver_ore: 4 }, gold: 100 },
  { id: 'golem_guard', needs: { golem_core: 1, copper_ore: 8 }, gold: 100 },
  { id: 'silk_slippers', needs: { queen_silk: 1, moonleaf: 4 }, gold: 100 },
  { id: 'baby_golem', needs: { golem_core: 1, pet_egg: 1 }, gold: 50 },
  { id: 'spiderling', needs: { queen_silk: 1, pet_egg: 1 }, gold: 50 },
  { id: 'golem_plate', needs: { golem_core: 3, silver_ore: 8 }, gold: 300 },
  { id: 'silkweave_robe', needs: { queen_silk: 3, sun_gem: 1 }, gold: 300 },
  { id: 'sunblade', needs: { sun_gem: 3, golem_core: 1, laurel: 4 }, gold: 300 },
];
