/* ============================================================================
   Highcrown, the walled capital: the whole city plan as data (tiles; x east, y south).

   index.html draws it like any other area. The south gate opens on the road down
   to the Avenues; the King's Road runs north through Market Square and Crown
   Square, over the moat and into the castle.

     y  10-13   north wall             x  10-13 / 122-125   west and east walls
     y  16-51   castle (x 46-89), moat round it
     y  68      High Street, west gate to east gate
     y  88,106  Baker's Row and Tanner's Row
     y 122-125  south wall and the main gate

   An object is [key, x, y, w, h, name, turn]: x, y, w, h are the tiles it covers on the map.
   Models face +y (south) at turn 0; PI faces north, PI/2 east, -PI/2 west.
   Building kinds and their sizes are CITY_KINDS; small things are models in props_city.glb.
   ============================================================================ */

const N = Math.PI, E = Math.PI / 2, W = -Math.PI / 2;
export const CAPITAL_SIZE = [136, 140];

// kind -> footprint in tiles facing south, sign height, and the [width, height, depth, centre x] box
// that stops the camera and shots. Same meaning as TOWN_KINDS in models3d.js.
export const CITY_KINDS = {
  // tools/blender/castle.py
  city_wall: { w: 8, h: 2, sign: 7, solid: [8, 5, 1.6, 0] },
  wall_tower: { w: 4, h: 4, sign: 11, solid: [3.6, 9, 3.6, 0] },
  gatehouse: { w: 12, h: 4, sign: 10.5, solid: null }, // open passage: index.html blocks only the two flanks
  castle_keep: { w: 20, h: 14, sign: 17.5, solid: [19, 12, 13, 0] },
  castle_tower: { w: 5, h: 5, sign: 17, solid: [4.4, 14, 4.4, 0] },
  barracks: { w: 10, h: 6, sign: 6.5, solid: [9.3, 4.5, 5.3, 0] },
  // tools/blender/civic.py
  cathedral: { w: 12, h: 20, sign: 14, solid: [11, 11, 19, 0] },
  shop_bakery: { w: 6, h: 5, sign: 6.4, solid: [5.3, 5, 4.2, 0] },
  shop_tailor: { w: 6, h: 5, sign: 6.4, solid: [5.3, 5, 4.2, 0] },
  shop_butcher: { w: 6, h: 5, sign: 6.4, solid: [5.3, 5, 4.2, 0] },
  shop_apothecary: { w: 6, h: 5, sign: 6.4, solid: [5.3, 5, 4.2, 0] },
  shop_jeweller: { w: 6, h: 5, sign: 6.4, solid: [5.3, 5, 4.2, 0] },
  shop_books: { w: 6, h: 5, sign: 6.4, solid: [5.3, 5, 4.2, 0] },
  bank: { w: 8, h: 6, sign: 6.8, solid: [7.3, 5, 5.2, 0] },
  inn: { w: 9, h: 6, sign: 7.6, solid: [8.3, 6, 5.2, 0] },
  // tools/blender/houses.py
  townhouse_a: { w: 4, h: 4, sign: 7, solid: [3.5, 5.5, 3.4, 0] },
  townhouse_b: { w: 4, h: 4, sign: 7, solid: [3.5, 5.5, 3.4, 0] },
  townhouse_c: { w: 4, h: 4, sign: 7, solid: [3.5, 5.5, 3.4, 0] },
  townhouse_d: { w: 4, h: 4, sign: 7, solid: [3.5, 5.5, 3.4, 0] },
  stable: { w: 8, h: 5, sign: 5, solid: [7.3, 3.5, 4.2, 0] },
  windmill: { w: 4, h: 4, sign: 9, solid: [3, 7, 3, 0] },
  monument: { w: 4, h: 4, sign: 7, solid: [2.6, 5, 2.6, 0] }, // the first king, on a stepped plinth
};

const objects = [];
const add = (key, x, y, w, h, name = null, turn = 0) => objects.push([key, x, y, w, h, name, turn]);
/** Places a kind by its map corner, swapping its footprint when it is turned sideways. */
const place = (key, x, y, turn = 0, name = null) => {
  const k = CITY_KINDS[key], side = Math.abs(Math.sin(turn)) > 0.7;
  add(key, x, y, side ? k.h : k.w, side ? k.w : k.h, name, turn);
};

/* ---------- walls ---------- */
/** One side of a wall ring from tile `at`: W = wall (8), T = tower (4), G = gatehouse (12). */
function wallRun(pattern, at, line, axis, turn) {
  for (const c of pattern) {
    const kind = { W: 'city_wall', T: 'wall_tower', G: 'gatehouse' }[c], off = c === 'W' ? 1 : 0;
    if (axis === 'x') place(kind, at, line + off, turn); else place(kind, line + off, at, turn);
    at += CITY_KINDS[kind].w;
  }
}
const HALF = 'WTWWWTW';
wallRun(`T${HALF}WT${HALF}T`, 10, 10, 'x', N);
wallRun(`T${HALF}G${HALF}T`, 10, 122, 'x', 0);
wallRun(`${HALF}G${HALF}`, 14, 10, 'y', W);
wallRun(`${HALF}G${HALF}`, 14, 122, 'y', E);
// the castle's own ring
wallRun('TWWTWWT', 46, 16, 'x', N);
wallRun('TWTGTWT', 46, 48, 'x', 0);
wallRun('WWTW', 20, 46, 'y', W);
wallRun('WWTW', 20, 86, 'y', E);

/* ---------- the castle ---------- */
place('castle_keep', 58, 21, 0, 'Highcrown Castle');
place('castle_tower', 52, 21);
place('castle_tower', 79, 21);
place('barracks', 51, 37, E, 'Royal Barracks');
place('stable', 80, 38, W, 'Royal Stables');

/* ---------- streets of buildings ---------- */
let houseNo = 0;
const HOUSES = ['townhouse_a', 'townhouse_c', 'townhouse_b', 'townhouse_d', 'townhouse_b', 'townhouse_a', 'townhouse_d', 'townhouse_c'];
/** Buildings side by side from x0; `front` is the row of tiles their doors are in. 'H' = the next house, '_' = a gap. */
function row(x0, front, turn, items) {
  let x = x0;
  for (const it of items) {
    const [key, name] = it === 'H' ? [HOUSES[houseNo++ % HOUSES.length]] : Array.isArray(it) ? it : [it];
    if (key === '_') { x += 2; continue; }
    const k = CITY_KINDS[key] || { armoury: { w: 6, h: 4 }, hall: { w: 9, h: 6 } }[key];
    add(key, x, turn === N ? front : front - k.h + 1, k.w, k.h, name, turn);
    x += k.w;
  }
}
const H = (n) => Array(n).fill('H');
// High Street, north side
row(38, 64, 0, [['shop_bakery', 'Crumb & Crown Bakery'], ['shop_tailor', "Threadneedle's Tailors"], 'H']);
row(81, 64, 0, [['shop_jeweller', 'The Gilded Ring'], ['shop_books', 'Quill & Candle Books'], 'H', 'H']);
row(108, 64, 0, H(3));
// High Street, south side
row(16, 72, N, H(3));
row(32, 72, N, [['shop_butcher', "Hobb's Butchery"], ['shop_apothecary', 'Moonwort Apothecary'], 'H']);
row(52, 72, N, [['bank', 'Royal Bank'], 'H']);
row(75, 72, N, [['inn', 'The Crowned Stag']]);
row(88, 72, N, [['armoury', 'Royal Armoury'], ['hall', "Merchants' Guild"]]);
row(108, 72, N, H(3));
// Baker's Row, both sides
row(16, 85, 0, H(3)); row(32, 85, 0, H(4)); row(52, 85, 0, H(3)); row(73, 85, 0, H(3)); row(88, 85, 0, H(4)); row(108, 85, 0, H(3));
row(32, 90, N, H(4)); row(52, 90, N, H(2)); row(77, 90, N, H(2)); row(88, 90, N, H(4));
// Tanner's Row, both sides
row(32, 103, 0, H(4)); row(52, 103, 0, H(2)); row(77, 103, 0, H(2)); row(88, 103, 0, H(4));
row(16, 108, N, H(3)); row(32, 108, N, H(4)); row(52, 108, N, H(3)); row(73, 108, N, H(3)); row(88, 108, N, H(4)); row(108, 108, N, H(3));
// the west field is the city stables, the east one the storehouses
place('stable', 17, 91, N, 'City Stables');
add('barn', 109, 91, 6, 4, 'Grain Store', N);
// cathedral close, and the nobles' quarter east of the castle
place('cathedral', 20, 38, 0, "St. Aldwyn's Cathedral");
row(97, 31, 0, H(2)); row(109, 31, 0, H(3)); row(97, 36, N, H(2)); row(109, 36, N, H(3));
row(97, 47, 0, H(2)); row(109, 47, 0, H(3)); row(97, 52, N, H(2)); row(109, 52, N, H(3));
// outside the walls
place('windmill', 28, 130, 0, 'Old Mill');
place('windmill', 104, 130);

/* ---------- squares and street furniture (props_city.glb, or the shapes the town already has) ---------- */
place('monument', 66, 66, 0);
[[59, 62], [76, 62], [58, 65], [77, 65]].forEach(([x, y]) => add('bench', x, y, 1, 1));
[[61, 63], [74, 63], [57, 70], [77, 70]].forEach(([x, y]) => add('flower_bed', x, y, 2, 1));
// Market Square: tents in a ring, the well in the middle
add('well', 67, 95, 2, 2);
[['market_tent_red', 61, 92, E], ['market_tent_blue', 61, 98, E], ['market_tent_green', 72, 92, W], ['market_tent_gold', 72, 98, W]].forEach(([k, x, y, t]) => add(k, x, y, 3, 3, null, t));
[['cart', 60, 96, 2, 1], ['crate_stack', 75, 96, 1, 1], ['barrel', 60, 91, 1, 1], ['barrel', 75, 91, 1, 1], ['notice_board', 64, 89, 2, 1]].forEach((o) => add(...o));
// King's Road, High Street and the row streets are lit
for (const y of [59, 80, 86, 104, 112, 118, 128, 134]) for (const x of [64, 71]) add('street_lantern', x, y, 1, 1);
for (const x of [18, 34, 48, 88, 100, 114]) for (const y of [65, 70]) add('street_lantern', x, y, 1, 1);
for (const x of [31, 48, 87, 104]) for (const y of [95, 99]) add('street_lantern', x, y, 1, 1);
for (const y of [22, 40, 56]) for (const x of [108]) add('street_lantern', x, y, 1, 1);
// banners and braziers at every way in
[[62, 57], [73, 57], [61, 120], [74, 120], [62, 127], [73, 127]].forEach(([x, y]) => add('banner_tall', x, y, 1, 1));
[[60, 57], [75, 57], [60, 127], [75, 127], [64, 36], [71, 36], [15, 63], [15, 72], [120, 63], [120, 72]].forEach(([x, y]) => add('brazier', x, y, 1, 1));
// the castle ward: training yard and a parade of hedges
[[59, 39], [59, 42], [59, 45]].forEach(([x, y]) => add('training_dummy', x, y, 1, 1));
[['weapon_rack', 61, 37, 2, 1], ['archery_target', 61, 46, 1, 1], ['hay_bale', 78, 39, 1, 1], ['hay_bale', 78, 45, 1, 1], ['trough', 77, 42, 2, 1]].forEach((o) => add(...o));
[[63, 39], [72, 39], [63, 43], [72, 43]].forEach(([x, y]) => add('topiary', x, y, 1, 1));
// the churchyard, stable field, storehouse yard
for (let i = 0; i < 12; i++) add('gravestone', 18 + (i % 6) * 2 + (i > 5 ? 1 : 0), i > 5 ? 32 : 28, 1, 1);
[['hay_bale', 17, 98], ['hay_bale', 18, 100], ['hay_bale', 26, 97]].forEach(([k, x, y]) => add(k, x, y, 1, 1));
add('cart', 20, 100, 2, 1); add('trough', 26, 92, 2, 1); add('cart', 116, 97, 2, 1);
[['crate_stack', 109, 97], ['crate_stack', 111, 99], ['barrel', 113, 97], ['barrel', 114, 99], ['sack', 110, 101]].forEach(([k, x, y]) => add(k, x, y, 1, 1));

/* ---------- the area ---------- */
const trees = [];
for (let i = 0; i < 140; i += 2) { trees.push([0, i], [5, i], [134, i], [129, i]); if (i < 136) trees.push([i, 0], [i, 5]); if (i < 60 || i > 74 && i < 136) trees.push([i, 138], [i, 135]); }
[[19, 20], [25, 18], [31, 22], [37, 18], [33, 30], [97, 18], [103, 20], [110, 17], [116, 20], [119, 26], [98, 41], [111, 41], [118, 41], [18, 116], [28, 118], [40, 116], [54, 118], [80, 117], [94, 116], [104, 118], [112, 116],
  [35, 79], [43, 79], [55, 79], [76, 80], [92, 79], [100, 79], [111, 79], [35, 96], [41, 97], [54, 96], [80, 96], [92, 96], [99, 97], [23, 79], [37, 40], [38, 50], [20, 104], [115, 103], [22, 128], [44, 129], [52, 130], [84, 129], [96, 132], [114, 128]].forEach((p) => trees.push(p));
const inKeep = (x, y) => x >= 46 && x < 90 && y >= 16 && y < 52;

const GUARD = { body: 'steel_armor', head: 'iron_helm', feet: 'iron_greaves', rhand: 'iron_sword', lhand: 'tower_shield' };
export const CAPITAL = {
  title: 'Highcrown',
  size: CAPITAL_SIZE,
  town: true,
  pave: true,
  sky: 'day',
  capital: true,
  paths: [
    [68, 56, 68, 140, 3], [0, 68, 136, 68, 2.4], [68, 68, 68, 68, 9], [68, 96, 68, 96, 8.5], // King's Road, High Street and their squares
    [18, 88, 118, 88, 1.4], [18, 106, 118, 106, 1.4],
    [30, 68, 30, 112, 1.4], [50, 68, 50, 112, 1.4], [86, 68, 86, 112, 1.4], [106, 18, 106, 112, 1.4],
    [36, 20, 36, 68, 1.2], [96, 34, 120, 34, 1.2], [96, 50, 120, 50, 1.2],
    [26, 62, 26, 66, 5.5], // before the cathedral
    [68, 36, 68, 52, 3.2], [68, 41.5, 68, 41.5, 6.5], [58, 41, 78, 41, 1.6], // the castle ward
  ],
  ponds: [], tall: [],
  sea: (x, y) => x >= 42 && x < 94 && y >= 14.6 && y < 56 && !inKeep(x, y), // the moat
  planks: [[65, 51, 70, 56, 'dock']], // the bridge over it
  objects,
  start: { x: 67, y: 130 },
  bushes: [[34, 24], [34, 36], [18, 24], [100, 24], [116, 24], [98, 57], [112, 57], [19, 102], [117, 94], [40, 79], [96, 79]],
  stumps: [],
  flowers: [[33, 58], [39, 57], [57, 58], [79, 58], [95, 58], [62, 129], [73, 130], [24, 103], [54, 80], [82, 80], [98, 24], [112, 24]],
  trees,
  treeKind: (x, y) => ((x * 7 + y * 13) % 5 < 2 ? 'tree_pine' : (x + y) % 3 ? 'tree_round' : 'tree_oak'),
  exits: [{ edge: 's', range: [65, 70], href: '/game/world3d/?area=avenues&from=capital', name: 'Taproot Avenues' }],
  doors: [
    { x: 66, y: 35, w: 4, h: 1, href: '/game/world3d/?area=throne&from=capital', name: 'Throne Room' },
    { x: 25, y: 58, w: 2, h: 1, href: '/game/world3d/?area=cathedral&from=capital', name: "St. Aldwyn's Cathedral" },
    { x: 79, y: 71, w: 1, h: 1, href: '/game/world3d/?area=stag&from=capital', name: 'The Crowned Stag' },
  ],
  arrive: { avenues: { x: 67, y: 135 }, throne: { x: 67, y: 38 }, cathedral: { x: 25, y: 61 }, stag: { x: 79, y: 69 } },
  spawn: [],
  npcs: [], // filled from capital_people.js
};

/* ---------- the watch: where guards stand, and the loops they walk ---------- */
// [x, y, facing] in tile coordinates (.5 = the middle of a tile); facing as for objects
export const GUARD_POSTS = [
  [65.5, 120.5, N], [70.5, 120.5, N], [65.5, 127.5, 0], [70.5, 127.5, 0],   // south gate
  [64.5, 57.5, 0], [71.5, 57.5, 0], [64.5, 46.5, N], [71.5, 46.5, N],       // castle gate
  [65.5, 37.5, 0], [70.5, 37.5, 0],                                         // keep doors
  [15.5, 65.5, E], [15.5, 70.5, E], [120.5, 65.5, W], [120.5, 70.5, W],     // west and east gates
  [54.5, 70.8, N], [59.5, 70.8, N],                                         // the bank
];
// closed loops of waypoints; every leg must be walkable in a straight line
export const PATROLS = [
  { size: 3, path: [[65.4, 70], [65.4, 88.5], [50.5, 88.5], [50.5, 68.5], [65.4, 68.5]] },
  { size: 2, path: [[86.5, 68.5], [86.5, 88.5], [106.5, 88.5], [106.5, 68.5]] },
  { size: 2, path: [[30.5, 68.5], [50.5, 68.5], [50.5, 106.5], [30.5, 106.5]] },
  { size: 2, path: [[86.5, 88.5], [86.5, 106.5], [106.5, 106.5], [106.5, 88.5]] },
  { size: 2, path: [[106.5, 34.5], [106.5, 66.5]] },
  { size: 2, path: [[66.5, 47], [66.5, 58.5], [69.5, 58.5], [69.5, 47]] },
];
// streets townsfolk stroll along: [x1, y1, x2, y2]
export const STROLLS = [
  [18, 68.5, 58, 68.5], [78, 68.5, 118, 68.5], [66, 78, 66, 88], [70, 78, 70, 88], [20, 88.5, 60, 88.5], [77, 88.5, 118, 88.5],
  [20, 106.5, 118, 106.5], [30.5, 70, 30.5, 106], [50.5, 70, 50.5, 106], [86.5, 70, 86.5, 106], [106.5, 20, 106.5, 106], [36.5, 22, 36.5, 66],
  [66, 105, 66, 120], [70, 105, 70, 120], [64.5, 93, 71.5, 93], [64.5, 99, 71.5, 99], [97, 34.5, 119, 34.5], [97, 50.5, 119, 50.5],
];
export const GUARD_LOOK = GUARD;

/* ---------- the maps (minimap and M): roof colours, and what the big map writes ---------- */
export const MAP_ROOFS = {
  city_wall: '#8f897d', wall_tower: '#6f6a62', gatehouse: '#6f6a62', castle_keep: '#3f5f9e', castle_tower: '#2f4a86', barracks: '#a8493a', cathedral: '#5d6b80',
  shop_bakery: '#d9843b', shop_tailor: '#8a5aa8', shop_butcher: '#b5473c', shop_apothecary: '#3f8f6a', shop_jeweller: '#3f73b8', shop_books: '#8a6a3a',
  bank: '#c9a640', inn: '#c8662e', armoury: '#7a4a42', hall: '#4a6fa8', barn: '#9a4a34', stable: '#a8874a', windmill: '#a8713f', monument: '#d8d0bc',
  townhouse_a: '#b5533f', townhouse_b: '#66717f', townhouse_c: '#6f8a55', townhouse_d: '#8a6248',
};
// [text, x, y, size]: 1 = the castle and districts, 2 = a landmark, 3 = a shop
export const MAP_LABELS = [
  ['Highcrown Castle', 68, 28, 1], ["Nobles' Quarter", 108, 42, 1], ['Market Square', 68, 97, 1], ["Tanner's Row", 32, 106, 1], ['Crown Square', 68, 68, 1],
  ['Cathedral', 26, 48, 2], ['Royal Bank', 56, 75, 2], ['Crowned Stag', 79.5, 75, 2], ["Merchants' Guild", 100, 77, 2], ['City Stables', 21, 93.5, 2], ['Grain Store', 112, 93, 2],
  ['Bakery', 41, 60, 3], ['Tailor', 47, 64, 3], ['Jeweller', 84, 60, 3], ['Books', 90, 64, 3], ['Butcher', 35, 73, 3], ['Apothecary', 41, 77, 3], ['Armoury', 91, 73, 3],
];
