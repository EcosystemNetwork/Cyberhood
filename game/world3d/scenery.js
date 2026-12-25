/* ============================================================================
   The wild places: camps, ruins, shrines, wrecks and mine finds. Edit freely.

   A piece is [model, x, z, turn], in tiles, x and z being its middle. Models come
   from props_wild.glb (tools/blender/scenery.py) and props.glb. SOLID says which
   part of a model you bump into; one that isn't there is walked through. The
   world lists use the stitched overworld's tiles, the mine lists each floor's own.

   Pieces go down before the trees, so the forest grows around them.
   ============================================================================ */

const TURN = Math.PI / 2;

// model -> boxes you bump into: [middle x, middle z, half width, half depth], in the model's own frame
export const SOLID = {
  tent: [[0, 0, 1.1, 1.2]], tent_goblin: [[0, 0, 1, 1]], log_seat: [[0, 0, 0.7, 0.2]], wood_pile: [[0, 0, 0.85, 0.5]], chop_block: [[0, 0, 0.3, 0.3]],
  drying_rack: [[0, 0, 0.9, 0.2]], wagon: [[0, -0.1, 0.7, 1.05]], campfire: [[0, 0, 0.35, 0.35]], scarecrow: [[0, 0, 0.2, 0.2]],
  goblin_totem: [[0, 0, 0.3, 0.3]], palisade: [[0, 0, 0.95, 0.15]],
  ruin_wall: [[0, 0, 1.4, 0.2]], ruin_column: [[0, 0, 0.4, 0.4]], ruin_column_broken: [[0, 0, 0.4, 0.4]], ruin_statue: [[0, 0, 0.5, 0.5]],
  ruin_arch: [[-1.2, 0, 0.3, 0.3], [1.2, 0, 0.3, 0.3]],
  standing_stone: [[0, 0, 0.35, 0.25]], rune_stone: [[0, 0, 0.35, 0.2]], moon_shrine: [[0, 0, 1.1, 1.1]], stone_lantern: [[0, 0, 0.2, 0.2]],
  mushroom_giant: [[0, 0, 0.3, 0.3]], mushroom_glow: [[0, 0, 0.3, 0.3]], fallen_tree: [[0, 0, 1.5, 0.3]],
  shipwreck: [[0, 0, 1.2, 2.1]], sandcastle: [[0, 0, 0.45, 0.45]], lobster_pots: [[0, 0, 0.5, 0.3]], boat_upturned: [[0, 0, 0.4, 1.3]],
  sea_arch: [[-2.1, 0, 0.5, 0.5], [2.1, 0, 0.5, 0.5]],
  dragon_bones: [[0, 0, 0.8, 1.7], [0, 2.1, 0.2, 0.6]], spider_eggs: [[0, 0, 0.5, 0.4]], lantern_post: [[0, 0, 0.1, 0.1]], geode: [[0, 0, 0.8, 0.4]],
};

/** The tiles a piece blocks: every tile whose middle is in or right beside one of its boxes, and at least the one it stands on. */
export function footprint([key, x, z, turn = 0]) {
  const out = new Map(), c = Math.cos(turn), s = Math.sin(turn), edge = 0.25;
  for (const [bx, bz, hw, hd] of SOLID[key] || []) {
    const mx = x + bx * c + bz * s, mz = z - bx * s + bz * c, r = Math.ceil(Math.hypot(hw, hd) + 1);
    const add = (tx, tz) => out.set(`${tx},${tz}`, [tx, tz]);
    add(Math.floor(mx), Math.floor(mz));
    for (let tz = Math.floor(mz) - r; tz <= mz + r; tz++) for (let tx = Math.floor(mx) - r; tx <= mx + r; tx++) {
      const dx = tx + 0.5 - mx, dz = tz + 0.5 - mz;
      if (Math.abs(dx * c - dz * s) <= hw + edge && Math.abs(dx * s + dz * c) <= hd + edge) add(tx, tz);
    }
  }
  return [...out.values()];
}

// `n` pieces of one model on a ring round (x, z), each facing the middle; `gap` leaves out some, by number
const ringOf = (key, n, x, z, r, { from = 0, gap = [] } = {}) => Array.from({ length: n }, (_, i) => from + (i / n) * Math.PI * 2)
  .filter((a, i) => !gap.includes(i)).map((a) => [key, x + Math.sin(a) * r, z + Math.cos(a) * r, a + Math.PI]);

/* ---------- the overworld ---------- */
// The Wilds used to be a sealed wood. A trail now runs from the docks road, past the goblins and the
// Moonpond, through the Old Ruins and the travellers' camp, and out onto the Avenues' middle street.
export const TRAILS = [ // [x1, z1, x2, z2, half width]
  [48, 58, 48, 46, 1.1], [48, 46, 43, 38, 1.0], [43, 38, 39, 29, 1.0], [39, 29, 47, 32.5, 0.9], [47, 32.5, 57, 31, 0.9], [57, 31, 70, 30, 1.0],
  [70, 30, 80, 25.5, 1.0], [80, 25.5, 99, 25, 1.1],
  [43, 38, 31, 42.5, 0.9], [31, 42.5, 21, 40, 0.7], // to the goblins, and past them to the Hollow
  [39, 29, 38, 19, 0.7], [38, 19, 31, 16.6, 0.7],   // round the pond to the shrine
];

export const PLACES = [ // named spots: the area title changes within r tiles, and the world map marks them
  { title: 'Moonpond', x: 30, z: 20, r: 9.5 },
  { title: 'Old Ruins', x: 64.5, z: 30, r: 7.5 },
  { title: 'Travellers\' Camp', x: 84.5, z: 30, r: 5.5 },
  { title: 'Goblin Camp', x: 31, z: 42, r: 6.5 },
  { title: 'Glowcap Hollow', x: 14.5, z: 40, r: 7 },
  { title: 'Stone Circle', x: 126.5, z: 108.5, r: 4 },
  { title: 'Wreck Beach', x: 71, z: 101, r: 7 },
];

const CLEARINGS = [[65, 31, 8], [84.5, 31, 6.5], [31, 42.5, 6], [14.5, 40.5, 7], [30, 14, 7], [126.5, 108.5, 4.4]];

export const WORLD_SCENERY = [
  // the Moonpond and its shrine
  ['moon_shrine', 30.5, 13.5], ['rune_stone', 25.5, 13.5, 0.7], ['rune_stone', 35.5, 13.5, -0.7], ['standing_stone', 27.5, 11.5, 0.3], ['standing_stone', 33.5, 11.5, -0.3],
  ['stone_lantern', 28.5, 16.5], ['stone_lantern', 33.5, 15.5], ['stone_lantern', 39.5, 20.5], ['stone_lantern', 37.5, 27.5],
  ['mushroom_glow', 23.5, 28.5, 0.4], ['mushroom_glow', 22.5, 16.5, 2], ['mushroom_ring', 26.5, 29.5],
  ['lily_pads', 27.6, 21.2, 0.4], ['lily_pads', 32.6, 23.4, 2.2], ['lily_pads', 31, 20.2, 4],
  ['reeds', 24.6, 23.6], ['reeds', 25.4, 24.4, 1], ['reeds', 34.9, 19.8, 2], ['reeds', 35.4, 20.6, 3], ['reeds', 29, 25.7, 4],
  // the Old Ruins: a hall with the trail for its aisle
  ['ruin_arch', 58.5, 31, TURN], ['ruin_column', 61.5, 27.5], ['ruin_column', 64.5, 26.5], ['ruin_column', 67.5, 27.5], ['ruin_column_broken', 61.5, 34.5, 0.5],
  ['ruin_column_broken', 67.5, 33.5, 2.4], ['ruin_statue', 64.5, 23.5], ['ruin_wall', 61, 24.5, 0.1], ['ruin_wall', 68.3, 24.5, -0.12],
  ['ruin_wall', 64.5, 37.5, Math.PI], ['ruin_wall', 71.5, 34.5, -TURN], ['stone_lantern', 60.5, 29.5], ['stone_lantern', 69.5, 28.5],
  ['fallen_tree', 57.5, 36.5, 0.5], ['mushroom_ring', 64.5, 34.5],
  // the travellers' camp
  ['tent', 81.5, 29.5, 0.7], ['tent', 88, 29.5, -0.8], ['campfire', 84.5, 31.5], ['log_seat', 84.5, 33.5, Math.PI], ['log_seat', 82.5, 32.5, 1.2], ['log_seat', 86.5, 32.5, -1.2],
  ['wagon', 89, 33.5, -0.5], ['wood_pile', 80.5, 34.5, 0.4], ['chop_block', 82.5, 35.5], ['drying_rack', 86.5, 36, 0.2], ['barrel', 87.5, 34.5], ['crate', 86.5, 28.5], ['signpost', 82.5, 27.5],
  // the goblins' camp
  ['tent_goblin', 28, 39, 0.8], ['tent_goblin', 34, 38.5, -0.7], ['tent_goblin', 28.5, 46, 2.4], ['goblin_totem', 31.5, 38.5], ['campfire', 31.5, 45.5], ['log_seat', 33.5, 45.5, -TURN],
  ['palisade', 36.5, 44.5, 2.2], ['palisade', 35, 46.8, 2.8], ['palisade', 32, 48.2, Math.PI], ['palisade', 25.5, 43.5, 1.4], ['bones', 30.5, 44.2, 1], ['bones', 34.5, 41.2, 2], ['sack', 26.5, 40.5], ['chest', 30.5, 47.5, Math.PI],
  // Glowcap Hollow
  ...ringOf('mushroom_glow', 6, 14.5, 40.5, 4.6, { from: 0.5, gap: [1] }), ['mushroom_ring', 14.5, 40.5], ['mushroom_giant', 9.5, 36.5, 0.6], ['mushroom_giant', 19.5, 45.5, 2], ['mushroom_giant', 17.5, 34.5, 4], ['fallen_tree', 9.5, 44.5, 0.6],
  // Taproot Woods: the woodcutter's yard, and what the forest keeps
  ['wood_pile', 80.5, 66.5], ['chop_block', 78.5, 67.5, 0.6], ['fallen_tree', 66.5, 74.5, 0.3], ['mushroom_giant', 86.5, 74.5, 1], ['mushroom_ring', 85.5, 78.5], ['mushroom_giant', 62.5, 66.5, 3],
  ['lily_pads', 59, 60.6, 1], ['lily_pads', 61.8, 62.4, 3], ['reeds', 57.2, 62.6], ['reeds', 63.8, 60, 2],
  // the harbour beach
  ['beach_umbrella', 8.5, 70.5, 0.4], ['sandcastle', 6.5, 72.5, 0.3], ['boat_upturned', 3.5, 68.5, 0.5], ['lobster_pots', 36.5, 70.5, 0.3], ['drying_rack', 11.5, 63.5, 0.2], ['beach_umbrella', 43.5, 67.5, 2.8], ['driftwood', 45.4, 72.6, 0.4],
  ['shells', 4.2, 73.2, 1], ['shells', 9.4, 72.6, 3], ['shells', 38.5, 71.6, 2], ['shells', 44.2, 71.2, 5], ['tide_pool', 40.2, 73.2, 1],
  // the long shore
  ['shipwreck', 70.5, 100.5, 0.5], ['driftwood', 66.5, 98.6, 0.8], ['driftwood', 88.2, 113.4, 2.4], ['driftwood', 75.6, 105.4, 1.2], ['chest', 74.5, 99.5, -0.6], ['barrel', 67.5, 97.5], ['bones', 73.2, 104.5, 1],
  ['tent', 83, 101.5, 0.3], ['campfire', 85.5, 104.5], ['log_seat', 87.5, 104.5, -TURN], ['boat_upturned', 79.5, 107.5, 1.1], ['lobster_pots', 82.5, 109.5, 0.5], ['beach_umbrella', 87.5, 110.5, 0.5], ['sandcastle', 90.5, 112.5, 0.2],
  ['sea_arch', 95, 115.5, 0.5], ['tide_pool', 77.4, 106.8], ['shells', 72.6, 102.8, 2], ['shells', 85.2, 111.4], ['shells', 80.6, 109.2, 4], ['shells', 92.4, 114.6, 1], ['reeds', 57.4, 89.6], ['reeds', 58.4, 90.2, 2],
  // Taproot Fields: the stone circle, a pedlar's wagon and a kitchen garden
  ...ringOf('standing_stone', 7, 126.5, 108.5, 2.9, { from: 0.45, gap: [3] }), ['rune_stone', 126.5, 108.5],
  ['wagon', 126.5, 96.5, 0.5], ['barrel', 128.5, 95.5], ['sack', 128.5, 97.5], ['signpost', 119.5, 105.5],
  ['scarecrow', 107.5, 97.5], ['crop_pumpkin', 105.5, 98.5], ['crop_pumpkin', 106.5, 98.5, 1], ['crop_pumpkin', 105.5, 97.5, 2], ['crop_corn', 105.5, 96.5], ['crop_corn', 106.5, 96.5, 1], ['crop_corn', 108.5, 96.5, 2],
  ['crop_tomato', 108.5, 98.5], ['crop_tomato', 109.5, 98.5, 1], ['crop_sunflower', 109.5, 96.5], ['crop_sunflower', 109.5, 97.5, 0.3],
  ['reeds', 107.4, 93.2], ['reeds', 107.8, 92.4, 1], ['lily_pads', 100, 94.4], ['lily_pads', 103.4, 93, 2],
];

// The Wilds can be walked now, so they get something to meet: goblins at home, and more of the locals.
const WILD_SPAWN = [
  { type: 'goblin', box: [24, 34, 40, 50] }, { type: 'goblin', box: [24, 34, 40, 50] }, { type: 'goblin', box: [24, 34, 40, 50] },
  { type: 'shroom', box: [6, 30, 24, 50] }, { type: 'shroom', box: [6, 30, 24, 50] },
];

/* ---------- the mine ---------- */
export const MINE_SCENERY = {
  cave: [
    ['lantern_post', 25.5, 44.5, Math.PI], ['lantern_post', 11.5, 37.5], ['lantern_post', 32.5, 29.5], ['lantern_post', 51.5, 36.5], ['lantern_post', 64.5, 31.5, Math.PI],
    ['lantern_post', 58.5, 17.5, Math.PI], ['lantern_post', 34.5, 7.5], ['lantern_post', 17.5, 8.5], ['lantern_post', 9.5, 19.5, Math.PI],
    ['geode', 18.5, 45.5, 0.4], ['geode', 53.5, 13.5, -0.5], ['geode', 24.5, 5.5, 0.2], ['mushroom_glow', 9.5, 42.5], ['mushroom_glow', 41.5, 24.5, 1], ['mushroom_glow', 65.5, 28.5, 2], ['wood_pile', 19.5, 36.5, 0.2],
  ],
  cave_b1: [
    ['lantern_post', 66.5, 41.5, Math.PI], ['lantern_post', 9.5, 14.5], ['lantern_post', 38.5, 26.5], ['lantern_post', 44.5, 41.5],
    ['geode', 63.5, 10.5, -0.3], ['geode', 26.5, 32.5, 0.5], ['geode', 11.5, 34.5, 0.2], ['mushroom_glow', 28.5, 35.5], ['mushroom_glow', 17.5, 42.5, 1], ['mushroom_glow', 7.5, 12.5, 2], ['mushroom_glow', 62.5, 42.5, 3],
    ['spider_eggs', 54.5, 47.5], ['spider_eggs', 58.5, 46.5, 1],
  ],
  cave_b2: [
    ['dragon_bones', 13.5, 25.5, 0.7], ['spider_eggs', 41.5, 27.5], ['spider_eggs', 42.5, 33.5, 1], ['spider_eggs', 38.5, 37.5, 2], ['spider_eggs', 31.5, 36.5, 4],
    ['ruin_column', 24.5, 11.5], ['ruin_column', 32.5, 11.5], ['ruin_column_broken', 20.5, 13.5, 2], ['ruin_column_broken', 37.5, 12.5, 0.6], ['ruin_statue', 28.5, 10.5],
    ['mushroom_glow', 8.5, 18.5], ['mushroom_glow', 43.5, 19.5, 1], ['mushroom_glow', 26.5, 46.5, 2], ['geode', 15.5, 17.5, 0.4], ['geode', 40.5, 43.5, -0.6],
  ],
};

/** Adds all of it to the page's areas: `world` is the stitched overworld, `areas` holds the mine floors. */
export function dress(world, areas) {
  world.scenery = WORLD_SCENERY;
  world.places = PLACES;
  world.paths.push(...TRAILS);
  world.clearings.push(...CLEARINGS);
  world.spawn.push(...WILD_SPAWN);
  for (const [k, list] of Object.entries(MINE_SCENERY)) areas[k].scenery = list;
}

/* ---------- resting by a fire ---------- */
export const REST = { reach: 2.6, calm: 5000, perSec: 4 }; // tiles from the fire, ms since you were last hurt, HP a second

/** HP a second you get back at (x, z), given the fires around and when you were last hurt. */
export const restRate = (x, z, fires, now, hurtAt) =>
  (now - hurtAt >= REST.calm && fires.some(([fx, fz]) => Math.hypot(x - fx, z - fz) <= REST.reach) ? REST.perSec : 0);
