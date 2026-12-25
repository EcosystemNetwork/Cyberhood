/* ============================================================================
   Inside Highcrown (capital.js): the throne room, St. Aldwyn's Cathedral and the
   Crowned Stag. Same shape as AREAS.workshop in index.html.

   An object is [key, x, y, w, h, name, turn] in tiles; a person is
   [name, what they do, x, y, look, line], standing at the middle of a tile (.5).
   The outer ring of tiles is wall, with the way out in the south side.
   Side windows sit at y 4, 9, 14 and 19, so nothing tall hangs there.
   The stone halls are an odd number of tiles wide, so a throne or an altar three
   tiles wide stands exactly on the carpet down the middle.
   ============================================================================ */
import { GUARD_LOOK } from './capital.js';

const N = Math.PI, E = Math.PI / 2, W = -Math.PI / 2;
const at = (key, w, h, spots, turn = 0) => spots.map(([x, y]) => [key, x, y, w, h, null, turn]);

const room = ({ id, size, exit, start, ...rest }) => ({
  indoor: true,
  size,
  paths: [], ponds: [], tall: [], bushes: [], stumps: [], flowers: [], trees: [], treeKind: () => 'tree_pine',
  start,
  exits: [{ edge: 's', range: exit, href: `/game/world3d/?area=capital&from=${id}`, name: 'Highcrown' }],
  arrive: { capital: { ...start } },
  spawn: [],
  ...rest,
});

export const CAPITAL_ROOMS = {
  throne: room({
    id: 'throne',
    title: 'The Throne Room',
    size: [21, 18],
    exit: [9, 11],
    start: { x: 10, y: 15 },
    objects: [
      ['throne', 9, 1, 3, 2],
      ...at('pillar', 1, 1, [4, 7, 10, 13].flatMap((y) => [[6, y], [14, y]])),
      ...at('wall_banner', 1, 1, [[3, 1], [5, 1], [15, 1], [17, 1]]),
      ...at('wall_banner', 1, 1, [[1, 6], [1, 11]], E),
      ...at('wall_banner', 1, 1, [[19, 6], [19, 11]], W),
      ...at('candelabra', 1, 1, [[7, 1], [13, 1], [6, 15], [14, 15]]),
      ...at('armour_stand', 1, 1, [[1, 2], [1, 16]], E),
      ...at('armour_stand', 1, 1, [[19, 2], [19, 16]], W),
    ],
    npcs: [
      ['King Aldric', 'King of Highcrown', 8.5, 3.5, { skin: 1, hc: 4, hs: 'short', equipment: { head: 'gold_crown', body: 'steel_armor', feet: 'iron_greaves' } },
        'You have walked a long road to stand on my carpet. Be welcome, and wipe your boots.'],
      ['Queen Maren', 'Queen of Highcrown', 12.5, 3.5, { skin: 2, hc: 3, hs: 'long', equipment: { head: 'gold_crown', body: 'mage_robe' } },
        'He gives the speeches. I read the letters. Bring me news worth reading.'],
      ['Ser Odo', 'throne guard', 5.5, 3.5, { skin: 3, hc: 0, hs: 'short', equipment: { ...GUARD_LOOK } },
        'Three paces from the throne. I count them.'],
      ['Ser Wynn', 'throne guard', 15.5, 3.5, { skin: 0, hc: 2, hs: 'short', equipment: { ...GUARD_LOOK } },
        'Hands where I can see them, friend.'],
      ['Chancellor Voss', "keeper of the king's ledgers", 13.5, 6.5, { skin: 1, hc: 4, hs: 'bald', equipment: { eyes: 'round_specs', body: 'rogue_tunic', lhand: 'tome_of_sparks' } },
        'Petitions on the left, complaints in the moat.'],
    ],
  }),

  cathedral: room({
    id: 'cathedral',
    title: "St. Aldwyn's Cathedral",
    size: [19, 22],
    exit: [8, 10],
    start: { x: 9, y: 19 },
    objects: [
      ...at('stained_window', 2, 1, [[3, 1], [6, 1], [11, 1], [14, 1]]),
      ['wall_banner', 9, 1, 1, 1],
      ['altar', 8, 3, 3, 1],
      ...at('candelabra', 1, 1, [[6, 3], [12, 3], [6, 19], [12, 19]]),
      ...at('pillar', 1, 1, [6, 11, 16].flatMap((y) => [[1, y], [17, y]])),
      // two blocks of pews facing the altar, with the aisle between them
      ...at('pew', 3, 1, [7, 9, 11, 13, 15, 17].flatMap((y) => [[2, y], [5, y], [11, y], [14, y]]), N),
    ],
    npcs: [
      ['Father Emmon', 'high priest of St. Aldwyn', 9.5, 2.5, { skin: 2, hc: 4, hs: 'bald', equipment: { body: 'mage_robe', rhand: 'oak_staff' } },
        'Sit a while. The candles do not mind who you are, and neither do I.'],
    ],
  }),

  stag: room({
    id: 'stag',
    title: 'The Crowned Stag',
    size: [18, 14],
    exit: [8, 9],
    start: { x: 8, y: 11 },
    objects: [
      ['shelf', 1, 1, 2, 1], ...at('keg_rack', 2, 1, [[3, 1], [5, 1]]),
      ['bar_counter', 3, 3, 4, 1, 'The Crowned Stag'], // the shop opens in front of it (shops.js)
      ['barrel', 1, 3, 1, 1], ['barrel', 1, 5, 1, 1],
      ...at('wall_banner', 1, 1, [[8, 1], [11, 1]]),
      ['fireplace', 13, 1, 2, 1],
      ['long_table', 11, 5, 4, 2],
      ...at('round_table', 2, 2, [[2, 7], [5, 10], [12, 9]]),
      ...at('candelabra', 1, 1, [[16, 1], [1, 12], [16, 12]]),
      ['crate', 16, 10, 1, 1], ['chest', 1, 10, 1, 1],
    ],
    npcs: [
      ['Pella', 'landlady of the Crowned Stag', 4.5, 2.5, { skin: 1, hc: 3, hs: 'long', equipment: { body: 'leather_vest', feet: 'leather_boots' } },
        'What will it be? And if Tam sings the one about the goat again, he is out.'],
      ['Tam Larkspur', 'a bard, by his own account', 11.5, 3.5, { skin: 0, hc: 2, hs: 'long', equipment: { head: 'ranger_hood', body: 'ranger_tunic', feet: 'leather_boots' } },
        'I know nine songs about dragons and one about a goat. The goat one is better.'],
      ['Old Bramwell', 'a regular', 4.5, 8.5, { skin: 1, hc: 4, hs: 'short', equipment: { eyes: 'eyepatch', body: 'rogue_tunic' } },
        'I helped build that north wall. Well. I carried a brick.'],
      ['Nessa', 'a carter off the King\'s Road', 12.5, 7.5, { skin: 3, hc: 0, hs: 'long', equipment: { body: 'leather_vest', feet: 'leather_boots' } },
        'Two days from the Avenues with a wobbly wheel. I have earned this stew.'],
    ],
  }),
};
