/* ============================================================================
   Shops, sell prices and crafting recipes for the 3D world. Edit freely.

   - SHOPS: keyed by the building's sign name in /game/world3d (the object's
     name in AREAS). `stock` is [id, price in gold]; ids are gear from
     /game/items.js (GAME.ITEMS) or consumables below.
   - SELL: what a shop pays for one of each bag item.
   - RECIPES: made at the crafting table in the Workshop. `needs` are bag
     items (monster drops, consumables); `gold` is an extra fee; `qty` makes
     more than one.
   - CONSUMABLES: bag items you can drink / eat for HP (click them in the bag,
     or press H for the best potion you have).
   ============================================================================ */

import { BLOCKS, BLOCK_IDS } from './blocks.js';

export const CONSUMABLES = {
  health_potion: { name: 'Health Potion', heal: 40, emoji: '\u{1F9EA}' },
  big_potion:    { name: 'Big Potion',    heal: 100, emoji: '⚗️' },
  apple:         { name: 'Apple',         heal: 10, emoji: '\u{1F34E}' },
  smoke_bomb:    { name: 'Smoke Bomb',    smoke: 2.5, emoji: '\u{1F4A8}' }, // vanish for a moment (N)
  // Highcrown's kitchens: each heals less for its gold than a Health Potion does
  bread:         { name: 'Crusty Loaf',   heal: 12, emoji: '\u{1F35E}' },
  cheese:        { name: 'Wedge of Cheese', heal: 15, emoji: '\u{1F9C0}' },
  mulled_cider:  { name: 'Mulled Cider',  heal: 18, emoji: '\u{1F377}' },
  sausage:       { name: 'Smoked Sausage', heal: 20, emoji: '\u{1F32D}' },
  honey_cake:    { name: 'Honey Cake',    heal: 25, emoji: '\u{1F370}' },
  meat_pie:      { name: 'Meat Pie',      heal: 35, emoji: '\u{1F967}' },
  stew:          { name: 'Hearty Stew',   heal: 50, emoji: '\u{1F372}' },
  roast_fowl:    { name: 'Roast Fowl',    heal: 80, emoji: '\u{1F357}' },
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
    stock: [['carrot_seed', 2], ['wheat_seed', 3], ['pumpkin_seed', 10]],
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

  // Highcrown, the walled capital (capital.js). The Royal Bank and the Merchants' Guild sell nothing.
  'Crumb & Crown Bakery': {
    keeper: 'Marta',
    greeting: 'Mind the tray, it is hot! Loaves, cakes and pies, all out of the oven this morning.',
    stock: [['bread', 5], ['honey_cake', 10], ['meat_pie', 14]],
  },
  "Threadneedle's Tailors": {
    keeper: 'Osric',
    greeting: 'Arms out, chin up. We will have you looking like somebody by supper.',
    stock: [['ranger_hood', 30], ['rogue_hood', 35], ['wizard_hat', 40], ['ranger_tunic', 70], ['rogue_tunic', 80], ['mage_robe', 80],
      ['leather_vest', 100], ['leather_boots', 25], ['swift_sandals', 100]],
  },
  "Hobb's Butchery": {
    keeper: 'Hobb',
    greeting: 'Best cuts in Highcrown. No, you may not ask what is in the sausage.',
    stock: [['sausage', 8], ['meat_pie', 14], ['roast_fowl', 34]],
  },
  'Moonwort Apothecary': {
    keeper: 'Sister Yew',
    greeting: 'Speak softly, the tinctures are settling. Where does it hurt?',
    stock: [['health_potion', 15], ['big_potion', 45], ['smoke_bomb', 25]],
  },
  'The Gilded Ring': {
    keeper: 'Lysa',
    greeting: 'Look all you like. Fingers off the glass, if you please.',
    stock: [['round_specs', 25], ['ships_compass', 120], ['crystal_orb', 220], ['mystic_monocle', 230], ['gold_crown', 280]],
  },
  'Quill & Candle Books': {
    keeper: 'Emeric',
    greeting: 'Hm? Oh, a customer! Careful with that shelf, it bites. The third book does, anyway.',
    stock: [['tome_of_sparks', 60], ['round_specs', 25], ['lantern', 30], ['apprentice_wand', 45], ['oak_staff', 70]],
  },
  'Royal Armoury': {
    keeper: 'Dame Hild',
    greeting: 'The same steel the watch carries. Look after it and it will look after you.',
    stock: [['iron_sword', 50], ['hunter_bow', 55], ['composite_bow', 110], ['ember_blade', 270], ['iron_buckler', 35], ['tower_shield', 140],
      ['iron_helm', 45], ['chain_coif', 90], ['horned_helm', 240], ['chainmail', 120], ['steel_armor', 160], ['iron_greaves', 70]],
  },
  'The Crowned Stag': {
    keeper: 'Pella',
    greeting: 'Sit anywhere that is not taken. The stew is on and the cider is warm.',
    stock: [['mulled_cider', 8], ['bread', 5], ['cheese', 6], ['sausage', 8], ['stew', 20], ['roast_fowl', 34]],
  },
};

export const SELL = { carrot: 3, wheat: 4, pumpkin: 45, slime_gel: 3, spore_cap: 4, bat_fang: 5, goblin_ear: 8, royal_jelly: 40, health_potion: 6, big_potion: 18, apple: 1, smoke_bomb: 8,
  // brought home by Guild expeditions (guild.js)
  copper_ore: 3, silver_ore: 9, sun_gem: 120, minnow: 2, river_bass: 7, goldfin: 110, moonleaf: 3, glowcap: 90, root_dew: 15,
  pet_egg: 40, stamina_tonic: 6, grand_tonic: 30,
  // Highcrown's food: about a third of what it costs
  bread: 1, cheese: 2, mulled_cider: 2, sausage: 2, honey_cake: 3, meat_pie: 4, stew: 6, roast_fowl: 11 };

export const RECIPES = [
  // the first gear loop: beat a slime and a bat, grab their drops and 10 gold, forge a fire staff
  { id: 'inferno_staff', needs: { slime_gel: 1, bat_fang: 1 }, gold: 10 },
  { id: 'health_potion', needs: { slime_gel: 2, spore_cap: 1 }, gold: 0, qty: 2 },
  { id: 'big_potion', needs: { royal_jelly: 1, slime_gel: 3 }, gold: 10 },
  { id: 'apprentice_wand', needs: { slime_gel: 3, bat_fang: 1 }, gold: 0 },
  { id: 'fire_wand', needs: { spore_cap: 3, bat_fang: 2, goblin_ear: 1 }, gold: 20 },
  // the Dragon Staff: forged from the two giants of the Hollow (Mine B2) and a King Slime's jelly
  { id: 'dragon_staff', needs: { golem_core: 1, queen_silk: 1, royal_jelly: 2 }, gold: 300 },
  // Guild tonics, from what expeditions bring home: give a companion stamina back (guild.js TONICS)
  { id: 'stamina_tonic', needs: { moonleaf: 2, minnow: 1 }, gold: 0 },
  { id: 'grand_tonic', needs: { glowcap: 1, river_bass: 2, moonleaf: 2 }, gold: 15 },
];
