/* ============================================================================
   The people of Highcrown, as data: the keepers who stand by their doors, and the
   looks, names and lines citylife.js gives the watch and the townsfolk.
   ============================================================================ */
import { GUARD_LOOK } from './capital.js';

const N = Math.PI, E = Math.PI / 2, W = -Math.PI / 2;
const look = (skin, hc, hs, equipment) => ({ skin, hc, hs, equipment });

// [name, sub, x, z, look, line], the shape of AREAS.*.npcs
export const KEEPERS = [
  // High Street, north side
  ['Marta', 'baker at the Crumb & Crown', 39.5, 65.5, look(1, 3, 'long', { body: 'leather_vest', feet: 'leather_boots' }),
    'Warm loaves! Take one up to the castle gate, the guards never get breakfast.'],
  ['Osric', "tailor, Threadneedle's", 45.5, 65.5, look(0, 4, 'short', { eyes: 'round_specs', body: 'pirate_coat', feet: 'leather_boots' }),
    'A good coat opens doors. Try the big ones, at the top of the King\'s Road.'],
  ['Lysa', 'jeweller at the Gilded Ring', 82.5, 65.5, look(3, 0, 'long', { eyes: 'mystic_monocle', body: 'mage_robe' }),
    'Every stone has a story. The best ones sit in the crown, up in the Throne Room.'],
  ['Emeric', 'bookseller, Quill & Candle', 91.5, 65.5, look(2, 4, 'bald', { eyes: 'round_specs', body: 'mage_robe', lhand: 'tome_of_sparks' }),
    'Read the plinth in Crown Square first. Then come back, and I\'ll tell you what it leaves out.'],
  // High Street, south side
  ['Hobb', "butcher, Hobb's Butchery", 33.5, 71.4, look(1, 1, 'bald', { body: 'leather_vest', feet: 'leather_boots' }),
    'Best sausages in Highcrown. The Crowned Stag buys them by the yard!'],
  ['Sister Yew', 'apothecary at the Moonwort', 39.5, 71.4, look(4, 5, 'long', { body: 'mage_robe' }),
    'Moonwort for sleep, mint for courage. I pick both in the cathedral close.'],
  ['Steward Bram', 'steward of the Royal Bank', 52.6, 71.4, look(3, 4, 'short', { eyes: 'mystic_monocle', body: 'pirate_coat', feet: 'sea_boots' }),
    'Your gold sleeps soundly here. Spend a little in Market Square, just south, and it will dream of you.'],
  ['Rosamund', 'innkeeper of the Crowned Stag', 76.5, 71.4, look(2, 3, 'long', { body: 'ranger_tunic', feet: 'leather_boots' }),
    'Come in, love, the fire is lit and the stew is on. The door\'s right beside me.'],
  ['Dame Hild', 'keeper of the Royal Armoury', 89.5, 71.4, look(1, 2, 'long', { body: 'chainmail', rhand: 'iron_sword', feet: 'iron_greaves' }),
    'Steel first, courage second. Try both on the training dummies in the castle ward.'],
  ['Guildmaster Corvin', "head of the Merchants' Guild", 96.5, 71.4, look(4, 0, 'short', { head: 'pirate_tricorn', body: 'pirate_coat', feet: 'sea_boots' }),
    'Everything has a price, friend. In Market Square, it even has a fair one.'],
  // the castle
  ['Seneschal Aldous', 'keeper of the castle doors', 61.5, 35.6, look(0, 4, 'long', { body: 'mage_robe', rhand: 'oak_staff' }),
    'Wipe your boots, stand up straight, and the Throne Room is just through those doors.'],
  ['Sergeant Brannoc', 'drill sergeant, Royal Barracks', 57.6, 39.5, look(3, 1, 'short', { body: 'chainmail', head: 'chain_coif', rhand: 'iron_sword', feet: 'iron_greaves' }),
    'Recruits! Oh, a visitor. Mind the archery target, some of them can\'t.'],
  ['Wil', 'stablehand at the Royal Stables', 79.5, 40.5, look(1, 2, 'short', { body: 'ranger_tunic', feet: 'leather_boots' }),
    'Shh, the grey one is napping. The hire horses are down at the City Stables, by the west wall.'],
  ['Captain Rowena', 'captain of the guard', 63.5, 60.5, look(2, 0, 'long', { body: 'steel_armor', rhand: 'iron_sword', feet: 'iron_greaves' }),
    'The castle is open to honest folk. Over the bridge, straight on, and keep to the right of my patrols.'],
  // the cathedral close
  ['Father Anselm', "priest of St. Aldwyn's", 23.5, 58.5, look(1, 4, 'bald', { body: 'mage_robe', rhand: 'oak_staff' }),
    'The doors are never locked. Sit a while under the great window, it is lovely at noon.'],
  // squares and quarters
  ['Tobin', 'town crier', 72.5, 65.5, look(0, 1, 'short', { head: 'pirate_tricorn', body: 'pirate_coat', feet: 'leather_boots' }),
    'Hear ye! Castle to the north, market to the south, fresh bread to the west. All is well!'],
  ['Lady Ysolde', 'of the north-east quarter', 104.5, 41.5, look(2, 5, 'long', { head: 'gold_crown', body: 'mage_robe' }),
    'So peaceful up here. When I want noise I go to the Crowned Stag, but do not tell the neighbours.'],
  ['Gaffer Dunn', 'farmer, up for market day', 70.5, 90.5, look(1, 4, 'bald', { head: 'ranger_hood', body: 'ranger_tunic', feet: 'leather_boots' }),
    'Turnips, straight from the field! Flour\'s from the Old Mill, just outside the south gate.'],
  // the yards by the walls, and the mill
  ['Perrin', 'ostler at the City Stables', 18.5, 90.4, look(3, 0, 'short', { body: 'rogue_tunic', feet: 'leather_boots' }),
    'She likes you! Follow Baker\'s Row east and you will reach the market before she finishes that hay.'],
  ['Edda', 'keeper of the Grain Store', 110.5, 90.4, look(4, 1, 'long', { body: 'ranger_tunic', feet: 'leather_boots' }),
    'Enough grain for the whole winter. Marta up on High Street bakes half of it.'],
  ['Old Jory', 'miller of the Old Mill', 32.6, 132.6, look(0, 4, 'short', { eyes: 'eyepatch', body: 'ranger_tunic', feet: 'leather_boots' }),
    'Good wind today. Go on through the south gate, the King\'s Road takes you all the way to the castle.'],
];

// Which way each keeper faces with nobody near (0 south, PI north): away from the wall behind them.
export const KEEPER_TURN = {
  Hobb: N, 'Sister Yew': N, 'Steward Bram': N, Rosamund: N, 'Dame Hild': N, 'Guildmaster Corvin': N, Perrin: N, Edda: N,
  'Sergeant Brannoc': E, Wil: W, 'Old Jory': E,
};

// The second carries a lantern: one guard of each patrol, at night.
const guard = (kit) => look(1, 1, 'short', { ...GUARD_LOOK, ...kit });
export const GUARD_LOOKS = [guard(), guard({ lhand: 'lantern' })];

export const GUARD_NAMES = ['Aldric', 'Bertram', 'Cedany', 'Doran', 'Elswyth', 'Fulke', 'Giles', 'Hawise', 'Ivo', 'Joss', 'Kerrin', 'Lambert', 'Maud', 'Nicol', 'Oswin', 'Piers', 'Quill', 'Reyner', 'Sabin', 'Thea', 'Ulric', 'Verity', 'Warin', 'Ysmay'];
export const GUARD_LINES = [
  'All quiet, traveller. Keep it that way, eh?',
  'Move along, friend. The market is south, down the King\'s Road.',
  'The castle gate is open till the king says otherwise.',
  'Lost? High Street runs gate to gate. Start there.',
  'My feet ache, but the view of the cathedral helps.',
  'No running on the bridge. The moat is colder than it looks.',
  'If you smell bread, you are near the Crumb & Crown.',
  'Captain Rowena is by the castle gate, if you have a complaint.',
  'Stout walls, warm beds. That is Highcrown.',
  'Pint at the Crowned Stag when my watch ends. Not before.',
];

export const CITIZEN_NAMES = ['Alys', 'Bennet', 'Clemence', 'Dickon', 'Emmot', 'Faramond', 'Goda', 'Hamond', 'Isolde', 'Jankin', 'Kit', 'Lettice', 'Milo', 'Nell', 'Odo', 'Petronel', 'Quentin', 'Robin', 'Sibyl', 'Tam', 'Una', 'Vance', 'Wymond', 'Avice', 'Barnaby', 'Cass', 'Drew', 'Edony', 'Flora', 'Gervase', 'Hob', 'Imma', 'Jory', 'Linnet', 'Merrick', 'Noll'];
export const CITIZEN_LINES = [
  'Lovely day for a stroll, isn\'t it?',
  'Have you tried the honey buns at the Crumb & Crown?',
  'They say the first king carved that statue himself. They say a lot.',
  'I only came out for thread, and look at my basket!',
  'The bells of St. Aldwyn\'s can be heard at the Old Mill.',
  'Sister Yew cured my cough in a day. Tasted like a boot, mind.',
  'Market Square is busiest round the well. Hold on to your hat!',
  'I heard music from the Crowned Stag last night. Did you?',
  'Make way for the patrols, they do not stop for gossip.',
  'My cousin works in the castle. Says the kitchens go on forever.',
  'Emeric has a book on dragons. I only looked at the pictures.',
  'One day I\'ll live in the north-east quarter. One day.',
  'Good morning! Or is it evening already?',
  'New in Highcrown? Follow the King\'s Road and you can\'t get lost.',
  'Hobb winked and gave me an extra sausage. Best street in the world.',
  'I love the lanterns at dusk. Stay and see them.',
];
// makeHero looks; `sub` is the line under the name and is ignored by the hero.
export const CITIZEN_LOOKS = [
  { sub: 'a weaver', ...look(1, 1, 'long', { body: 'ranger_tunic', feet: 'leather_boots' }) },
  { sub: 'a carter', ...look(2, 0, 'short', { body: 'rogue_tunic', feet: 'leather_boots' }) },
  { sub: 'a merchant', ...look(3, 0, 'short', { head: 'pirate_tricorn', body: 'pirate_coat', feet: 'leather_boots' }) },
  { sub: 'a scholar', ...look(0, 4, 'short', { eyes: 'round_specs', body: 'mage_robe' }) },
  { sub: 'a noble', ...look(4, 0, 'long', { eyes: 'mystic_monocle', body: 'pirate_coat', feet: 'sea_boots' }) },
  { sub: 'a woodcutter', ...look(0, 3, 'bald', { head: 'ranger_hood', body: 'ranger_tunic', feet: 'leather_boots' }) },
  { sub: 'a washer of linens', ...look(2, 2, 'long', { feet: 'swift_sandals' }) },
  { sub: 'a mason', ...look(3, 1, 'bald', { body: 'rogue_tunic', feet: 'leather_boots' }) },
];
