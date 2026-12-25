/* ============================================================================
   UI art: the Blender-rendered icons in /game/assets/icons (tools/blender/ui_icons.py).

   art(id) is an <img> for an item id or a ui_* symbol. artful(html) swaps the emoji the
   data files use as shorthand (guild classes, trades, action buttons) for the same art,
   so those files stay readable and an emoji without art just shows as it is.
   Pure strings, no DOM: tests/world3d-uiart.test.mjs checks every id has its file.
   ============================================================================ */
// ids with no rendered icon yet: their emoji, drawn as an image so it sizes like the rest
export const EMOJI_ICON = { bread: '\u{1F35E}', cheese: '\u{1F9C0}', mulled_cider: '\u{1F377}', sausage: '\u{1F32D}', honey_cake: '\u{1F370}', meat_pie: '\u{1F967}', stew: '\u{1F372}', roast_fowl: '\u{1F357}' };
export const ICON_URL = (id) => (EMOJI_ICON[id]
  ? `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><text x="32" y="50" font-size="48" text-anchor="middle">${EMOJI_ICON[id]}</text></svg>`)}`
  : `/game/assets/icons/${id}.webp`);
export const art = (id, cls = '') => `<img class="art${cls ? ' ' + cls : ''}" src="${ICON_URL(id)}" alt="" draggable="false">`;

export const EMOJI_ART = {
  '\u{1F4B0}': 'ui_gold', '\u{1F3C6}': 'ui_trophy', '\u{26A1}': 'ui_bolt', '\u{1F43E}': 'ui_paw', '\u{1F4DC}': 'ui_quest', '\u{1F9ED}': 'ships_compass',
  // the sea's prompt chip
  '\u{2693}': 'ui_anchor', '\u{1F3DD}': 'ui_island', '\u{1F381}': 'ui_gold', '\u{1F4E6}': 'ui_gold',
  // action buttons
  '\u{26F5}': 'ui_sail', '\u{1F3F0}': 'ui_guild', '\u{1F4A7}': 'root_dew', '\u{1F6D2}': 'ui_shop', '\u{1F528}': 'ui_hammer', '\u{1F331}': 'moonleaf',
  '\u{1F3E0}': 'build_clubhouse', '\u{1F48E}': 'build_altar', '\u{1F9FA}': 'wheat', '\u{1F9F1}': 'block_stone', '\u{1F333}': 'apple',
  // guild classes and trades
  '\u{1F6E1}': 'wooden_shield', '\u{1F3F9}': 'hunter_bow', '\u{1F52E}': 'crystal_orb', '\u{1F5E1}': 'shadow_dagger', '\u{1F3F4}\u{200D}\u{2620}': 'pirate_tricorn',
  '\u{2728}': 'mystic_monocle', '\u{2694}': 'ui_swords', '\u{26CF}': 'ui_pickaxe', '\u{1F33E}': 'wheat', '\u{1F3A3}': 'minnow', '\u{1F344}': 'spore_cap',
  '\u{1F95A}': 'pet_egg', '\u{1F9C3}': 'stamina_tonic', '\u{1F37A}': 'ui_trophy', '\u{2139}': 'tome_of_sparks',
};
const RE = new RegExp(`(${Object.keys(EMOJI_ART).sort((a, b) => b.length - a.length).join('|')})\u{FE0F}?`, 'gu');
export const artful = (html) => html.replace(RE, (_, e) => art(EMOJI_ART[e], 'inl'));

// Rarity colours dark enough to read on the shops' parchment (the bright ones are for dark panels).
export const RARITY_INK = { common: '#6a5f58', uncommon: '#23752f', rare: '#2458b8', legendary: '#9a5a00', mythic: '#8a24c8' };
