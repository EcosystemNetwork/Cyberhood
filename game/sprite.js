/* ============================================================================
   Character sprite renderer, Gen-3 / GBA style to match the map art (player.webp).

   Everything is drawn procedurally on a 40 x 48 grid of material keys, so skin,
   hair and every piece of gear can be swapped. A shading pass then gives each
   region a top-left highlight and a bottom-right shade (2px on wide parts), hair
   and hats cast a shadow on the face, and every empty pixel touching the sprite
   becomes a dark outline tinted from its neighbour. Output is a cached PNG <img>;
   show it at whole-number scales (40, 80, 120, 160px wide) to keep pixels crisp.
   ============================================================================ */
(function (root) {
  const W = 40, H = 48;
  const SKINS = ['#f6d3b3', '#e8b48a', '#c98c5a', '#9a6238', '#6b4428'];
  const HAIRS = ['#2a2630', '#6b3f1d', '#e0b85c', '#b4432e', '#dcd8d0', '#3f5ba0'];

  const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const mix = (a, b, t) => { const B = hex(b); return '#' + hex(a).map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join(''); };
  const lite = (c) => mix(c, '#fff4dc', 0.28);
  const dark = (c) => mix(c, '#2a1840', 0.38);          // shadows shift toward purple, like the map art
  const line = (c) => mix(c, '#100a18', 0.8);

  /* ---------- body: shirt / sleeves / legs per armour piece ---------- */
  const OUTFITS = {
    bare:         { tex: 'cloth', shirt: '#d23c34', sleeves: 'short', pants: '#34509e', boots: '#3b3640', extra: 'tee' },
    steel_armor:  { tex: 'plate', shirt: '#a3acb9', sleeve: '#7d8696', sleeves: 'long', gloves: '#8f98a6', pants: '#6a7280', boots: '#7f8896', belt: '#5a4632', buckle: '#e0b450', extra: 'knight' },
    mage_robe:    { tex: 'fold', shirt: '#5b3f9a', sleeves: 'wide', boots: '#2e2244', belt: '#d9b04f', robe: true, extra: 'robe' },
    ranger_tunic: { tex: 'cloth', shirt: '#4f8a3c', sleeves: 'long', bracer: '#7a5230', pants: '#7a5a3a', boots: '#4a3020', bootTop: 40, belt: '#6b4a2e', buckle: '#e0b450', extra: 'ranger' },
    rogue_tunic:  { tex: 'cloth', shirt: '#3c3c4a', sleeves: 'long', bracer: '#26232e', pants: '#2c2c38', boots: '#1f1d26', bootTop: 41, belt: '#2a2430', buckle: '#9aa3b0', extra: 'rogue' },
    chainmail:    { tex: 'mail', shirt: '#9aa3b0', sleeve: '#8a93a2', sleeves: 'long', gloves: '#8a93a2', pants: '#5a6270', boots: '#4a4450', belt: '#5a4632', buckle: '#c8ccd4', extra: 'chain' },
    pirate_coat:  { tex: 'cloth', shirt: '#b02a2c', sleeves: 'long', pants: '#2a2a34', boots: '#1f1d26', bootTop: 39, belt: '#1a1620', buckle: '#e0b450', extra: 'coat' },
    farmer_overalls: { tex: 'cloth', shirt: '#d8573f', sleeves: 'short', pants: '#3f62a8', boots: '#6b4226', extra: 'overalls' },
    silkweave_robe: { tex: 'fold', shirt: '#f2dbe6', sleeves: 'wide', boots: '#a52a3e', belt: '#a52a3e', robe: true, extra: 'robe' },
    golem_plate:  { tex: 'plate', shirt: '#6d6a78', sleeve: '#565364', sleeves: 'long', gloves: '#565364', pants: '#4a4756', boots: '#5d5a6a', belt: '#3a3846', buckle: '#4fe0ff', extra: 'golem' },
  };
  // Footwear recolours the boots themselves, so it works in every walk frame.
  const FEET_COLOR = { leather_boots: '#6b4226', swift_sandals: '#b07a46', iron_greaves: '#8f98a6', dragons_stride: '#7a1a24', sea_boots: '#26232e', shadow_treads: '#3a1a5a', garden_clogs: '#3f9a4a', silk_slippers: '#e88ab4' };

  const EXTRAS = {
    tee(d) { d.fill(18, 23, 21, 23, 'skinArm'); d.fill(19, 24, 20, 24, 'skinArm'); },
    knight(d) {
      d.fill(13, 35, 26, 36, 'mail');
      d.fill(17, 25, 22, 36, 'tabard'); d.fill(19, 28, 20, 29, 'emblem');
      d.sym(10, 23, 13, 23, 'pauldron'); d.sym(9, 24, 13, 26, 'pauldron');
    },
    robe(d) {
      d.fill(13, 35, 26, 37, 'body'); d.fill(12, 38, 27, 40, 'body'); d.fill(11, 41, 28, 44, 'body');
      d.fill(19, 24, 20, 43, 'trim'); d.fill(11, 44, 28, 44, 'trim'); d.sym(9, 33, 13, 33, 'trim');
      d.fill(14, 45, 18, 45, 'boot'); d.fill(21, 45, 25, 45, 'boot');
    },
    overalls(d) { d.fill(16, 27, 23, 34, 'pants'); d.sym(16, 23, 17, 27, 'pants'); d.px(16, 27, 'button'); d.px(23, 27, 'button'); },
    golem(d) { d.sym(9, 22, 13, 26, 'rock'); d.fill(16, 26, 23, 32, 'rock'); d.fill(19, 28, 20, 30, 'core'); },
    ranger(d) {
      d.fill(13, 35, 26, 36, 'body'); d.fill(19, 36, 20, 36, 'pants');
      for (let i = 0; i < 12; i++) { const y = 24 + Math.floor(i * 0.75); d.px(14 + i, y, 'strap'); d.px(14 + i, y + 1, 'strap'); }
    },
    rogue(d) { d.fill(15, 22, 24, 24, 'scarf'); d.fill(14, 25, 15, 29, 'scarf'); d.fill(23, 35, 25, 37, 'pouch'); },
    chain(d) { for (let y = 24; y <= 32; y++) for (let x = 13; x <= 26; x++) if ((x + y) % 2 === 0) d.px(x, y, 'mailDot'); },
    coat(d) {
      d.fill(13, 35, 15, 41, 'body'); d.fill(24, 35, 26, 41, 'body');                 // coat tails over the trousers
      d.fill(17, 23, 18, 28, 'lapel'); d.fill(21, 23, 22, 28, 'lapel'); d.sym(10, 32, 12, 33, 'lapel');
      [[17, 30], [22, 30], [17, 32], [22, 32]].forEach(([x, y]) => d.px(x, y, 'button'));
    },
  };

  function body(d, f) {
    if (!f.robe) {
      const top = f.bootTop || 43;
      d.fill(13, 35, 26, 36, 'pants'); d.fill(13, 37, 18, top - 1, 'pants'); d.fill(21, 37, 26, top - 1, 'pants');
      d.fill(13, top, 18, 44, 'boot'); d.fill(12, 45, 18, 45, 'boot');
      d.fill(21, top, 26, 44, 'boot'); d.fill(21, 45, 27, 45, 'boot');
    }
    d.span(23, 14, 25, 'body'); d.fill(13, 24, 26, 34, 'body');
    d.sym(11, 24, 12, 24, 'arm');
    if (f.sleeves === 'wide') { d.sym(10, 25, 12, 30, 'arm'); d.sym(9, 31, 13, 33, 'arm'); }
    else d.sym(10, 25, 12, f.sleeves === 'short' ? 27 : 33, 'arm');
    if (f.sleeves === 'short') d.sym(10, 28, 12, 33, 'skinArm');
    if (f.bracer) d.sym(10, 31, 12, 33, 'bracer');
    d.fill(10, 34, 12, 35, 'hand'); d.fill(11, 36, 12, 36, 'hand');      // left hand; the right one goes on after the weapon
    if (f.belt) { d.fill(13, 33, 26, 34, 'belt'); if (f.buckle) d.fill(19, 33, 20, 34, 'buckle'); }
    d.fill(17, 22, 22, 22, 'neck');
    EXTRAS[f.extra](d);
  }

  /* ---------- head ---------- */
  function face(d, o) {
    d.rows(7, [[15, 24], [14, 25]], 'skin'); d.fill(13, 9, 26, 18, 'skin'); d.rows(19, [[14, 25], [15, 24], [16, 23]], 'skin');
    if (o.hs === 'bald') { d.rows(4, [[16, 23], [14, 25], [13, 26], [13, 26], [13, 26]], 'skin'); d.fill(15, 12, 16, 12, 'brow'); d.fill(23, 12, 24, 12, 'brow'); }
    d.sym(12, 14, 12, 16, 'ear');
    d.fill(15, 14, 16, 16, 'eye'); d.fill(23, 14, 24, 16, 'eye'); d.px(16, 14, 'eyeHi'); d.px(24, 14, 'eyeHi');
    d.fill(19, 19, 20, 19, 'mouth');
    d.px(14, 17, 'blush'); d.px(25, 17, 'blush');
  }

  // Big messy anime hair like the map sprite. Under a helm / hat / hood only the long locks show.
  function hair(d, o, capped) {
    if (o.hs === 'bald') return;
    if (!capped) {
      d.rows(1, [
        [[17, 18], [23, 24]],
        [[13, 14], [16, 19], [22, 25]],
        [[11, 27]],
        [[10, 29]],
        [[9, 30]],
      ], 'hair');
      d.fill(8, 6, 31, 10, 'hair');
      d.rows(11, [
        [[8, 14], [16, 19], [21, 24], [26, 31]],
        [[8, 13], [17, 18], [22, 23], [27, 31]],
        [[8, 12], [27, 31]],
        [[9, 12], [27, 30]],
        [[9, 11], [28, 30]],
        [[10, 10], [29, 29]],
      ], 'hair');
      d.sym(7, 6, 7, 9, 'hair'); d.px(6, 8, 'hair'); d.px(33, 7, 'hair'); d.px(10, 2, 'hair');   // stray spikes
      [[14, 6], [15, 7], [20, 4], [21, 5], [26, 7], [27, 8]].forEach(([x, y]) => d.px(x, y, 'hairDk'));   // strand lines
      d.rows(4, [[13, 16], [12, 13]], 'hairHi'); d.rows(5, [[21, 22]], 'hairHi');
    }
    if (o.hs === 'long') {
      d.sym(10, 12, 12, 28, 'hair'); d.sym(13, 12, 13, 15, 'hair'); d.sym(11, 29, 12, 29, 'hair');
      d.sym(11, 17, 11, 20, 'hairDk');
    }
  }

  function hood(d) {
    d.rows(2, [[18, 21], [15, 24], [13, 26]], 'hood'); d.fill(11, 5, 28, 10, 'hood');
    d.sym(10, 11, 13, 22, 'hood');
    d.fill(14, 11, 25, 11, 'hoodIn'); d.sym(14, 12, 14, 12, 'hoodIn');
    d.fill(11, 22, 28, 25, 'hood'); d.sym(10, 23, 10, 25, 'hood');     // capelet over the shoulders
  }

  const HEADS = {
    iron_helm(d) {
      d.rows(1, [[20, 22], [19, 24], [18, 24]], 'plume');
      d.rows(4, [[16, 23], [14, 25], [13, 26]], 'helm'); d.fill(12, 7, 27, 11, 'helm'); d.fill(12, 12, 27, 12, 'helmDark');
      d.sym(12, 13, 13, 18, 'helm'); d.fill(19, 13, 20, 15, 'helm');
      d.px(16, 6, 'helmHi'); d.px(15, 7, 'helmHi'); d.px(15, 8, 'helmHi');
      d.px(14, 12, 'rivet'); d.px(25, 12, 'rivet');
    },
    wizard_hat(d) {
      d.rows(1, [[23, 25], [21, 24], [19, 23], [18, 23], [17, 23], [16, 23], [15, 24]], 'hat');
      d.fill(14, 8, 25, 9, 'hatBand');
      d.rows(10, [[10, 29], [7, 32], [9, 30]], 'brim');
      d.px(20, 5, 'star');
    },
    ranger_hood: hood,
    rogue_hood(d) { hood(d); d.rows(17, [[14, 25], [14, 25], [14, 25], [15, 24], [16, 23]], 'mask'); },
    gold_crown(d) {
      d.fill(13, 3, 14, 5, 'crown'); d.fill(19, 2, 20, 5, 'crown'); d.fill(25, 3, 26, 5, 'crown');
      d.fill(13, 6, 26, 7, 'crown'); d.fill(19, 6, 20, 6, 'gem'); d.px(16, 6, 'gem2'); d.px(23, 6, 'gem2');
    },
    pirate_tricorn(d) {
      d.rows(2, [[15, 24], [13, 26], [12, 27], [12, 27], [11, 28]], 'tricorn');
      d.rows(7, [[6, 33], [8, 31], [17, 22]], 'tricorn');
      d.span(8, 8, 31, 'tricornTrim'); d.fill(19, 4, 20, 5, 'skull'); d.px(18, 4, 'skull'); d.px(21, 4, 'skull');
    },
    horned_helm(d) {
      [[11, 8], [10, 7], [9, 6], [8, 5], [8, 4], [7, 3], [7, 2]].forEach(([x, y]) => d.sym(x, y, x + 1, y, 'horn'));
      d.rows(4, [[16, 23], [14, 25], [13, 26]], 'helm'); d.fill(12, 7, 27, 11, 'helm');
      d.fill(12, 11, 27, 11, 'hornBand'); d.fill(19, 12, 20, 15, 'helm');
      d.px(16, 6, 'helmHi'); d.px(15, 7, 'helmHi');
    },
    straw_hat(d) {
      d.rows(2, [[16, 23], [14, 25], [13, 26], [13, 26]], 'straw'); d.fill(12, 6, 27, 7, 'strawBand');
      d.rows(8, [[8, 31], [6, 33]], 'straw');
    },
    laurel_circlet(d) {
      for (const [x, y] of [[12, 9], [13, 7], [15, 6], [17, 6]]) { d.sym(x, y, x + 1, y, 'leafGold'); d.sym(x, y - 1, x, y - 1, 'leafLime'); }
    },
  };

  /* ---------- weapons (right hand) ---------- */
  function sword(d) {
    d.px(30, 11, 'blade'); d.fill(30, 12, 31, 31, 'blade'); d.fill(30, 13, 30, 30, 'bladeHi');
    d.fill(28, 32, 33, 32, 'guard'); d.fill(30, 33, 31, 38, 'grip'); d.fill(30, 39, 31, 39, 'guard');
  }
  const sparks = (d, pts) => pts.forEach(([x, y]) => d.px(x, y, 'spark'));
  const WEAPONS = {
    iron_sword: sword,
    ember_blade(d) { sword(d); sparks(d, [[33, 14], [27, 19], [33, 23], [28, 27], [34, 29]]); },
    shadow_dagger(d) {
      d.px(30, 25, 'blade'); d.fill(30, 26, 31, 31, 'blade'); d.fill(30, 27, 30, 30, 'bladeHi');
      d.fill(29, 32, 32, 32, 'guard'); d.fill(30, 33, 31, 37, 'grip'); d.fill(30, 38, 31, 38, 'guard');
    },
    oak_staff(d) {
      d.fill(30, 6, 31, 44, 'staff'); d.fill(29, 6, 32, 6, 'staff');
      d.rows(1, [[30, 31], [29, 32], [29, 32], [29, 32], [30, 31]], 'orb'); d.px(30, 2, 'orbHi');
      sparks(d, [[27, 3], [34, 2], [34, 7]]);
    },
    hunter_bow(d) {
      d.fill(30, 23, 30, 44, 'string');
      for (let y = 22; y <= 45; y++) { const k = Math.abs(y - 34), x = 32 - Math.round(k * k / 55); d.fill(x, y, x + 1, y, 'bow'); }
    },
    cutlass(d) {
      for (let y = 13; y <= 31; y++) { const x = 30 + Math.round(((31 - y) / 18) ** 2 * 3); d.fill(x, y, x + 1, y, 'blade'); d.px(x, y, 'bladeHi'); }
      d.fill(28, 32, 33, 32, 'guard'); d.fill(28, 33, 28, 36, 'guard'); d.fill(33, 33, 33, 35, 'guard');   // basket guard
      d.fill(30, 33, 31, 38, 'grip');
    },
    sunblade(d) { sword(d); d.fill(29, 31, 32, 33, 'sun'); sparks(d, [[33, 12], [27, 16], [34, 21], [28, 25]]); },
    garden_scythe(d) {
      d.fill(30, 8, 31, 44, 'staff'); d.fill(29, 7, 31, 8, 'towerShield');
      [[32, 34, 6], [33, 36, 7], [35, 38, 8], [37, 39, 9], [38, 39, 10], [39, 39, 11]].forEach(([a, b, y]) => d.fill(a, y, b, y, 'steel'));
    },
    copper_axe(d) {
      d.fill(30, 18, 31, 42, 'staff');
      d.rows(18, [[32, 35], [32, 36], [32, 37], [32, 37], [32, 37], [32, 36], [32, 35]], 'copper'); d.fill(29, 20, 31, 23, 'copper');
    },
    war_hammer(d) {
      d.fill(30, 22, 31, 43, 'grip'); d.fill(26, 15, 35, 21, 'towerShield'); d.fill(25, 14, 26, 22, 'steel'); d.fill(35, 14, 36, 22, 'steel');
      d.fill(30, 15, 31, 21, 'guard');
    },
    crystal_spear(d) {
      d.fill(30, 10, 31, 45, 'ironStaff'); d.fill(29, 10, 32, 10, 'guard');
      d.rows(1, [[30, 31], [30, 31], [29, 32], [29, 32], [29, 32], [28, 33], [29, 32], [30, 31], [30, 31]], 'iceGem');
    },
    moon_staff(d) {
      d.fill(30, 9, 31, 44, 'ironStaff');
      d.rows(1, [[29, 32], [28, 30], [27, 29], [27, 28], [27, 29], [28, 30], [29, 32]], 'moon'); d.fill(31, 4, 32, 5, 'crystal');
      sparks(d, [[34, 2], [35, 6]]);
    },
    apprentice_wand(d) { WEAPONS.fire_wand(d); },
    fire_wand(d) {
      d.fill(30, 24, 31, 38, 'wand'); d.fill(29, 37, 32, 37, 'guard');
      d.rows(20, [[30, 31], [29, 32], [29, 32], [30, 31]], 'wandGem');
      sparks(d, [[27, 19], [34, 20], [33, 25]]);
    },
    inferno_staff(d) {
      d.fill(30, 7, 31, 44, 'staffDark'); d.px(28, 5, 'guard'); d.px(33, 5, 'guard'); d.px(28, 4, 'guard'); d.px(33, 4, 'guard');
      d.rows(1, [[30, 31], [29, 32], [29, 32], [29, 32], [30, 31]], 'flameOrb'); d.px(30, 2, 'flameHi');
      sparks(d, [[27, 2], [34, 1], [34, 6], [26, 6]]);
    },
    void_blade(d) { sword(d); sparks(d, [[33, 12], [27, 17], [34, 24]]); },
    composite_bow(d) {
      d.fill(30, 23, 30, 44, 'string');
      for (let y = 22; y <= 45; y++) { const k = Math.abs(y - 34), x = 32 - Math.round(k * k / 55); d.fill(x, y, x + 1, y, 'bowDark'); }
      d.px(33, 21, 'bowDark'); d.px(33, 46, 'bowDark'); // the recurved tips
    },
    ice_wand(d) {
      d.fill(30, 24, 31, 38, 'iceWand'); d.fill(29, 37, 32, 37, 'guard');
      d.rows(20, [[30, 31], [29, 32], [29, 32], [30, 31]], 'iceGem');
      sparks(d, [[27, 19], [34, 20], [33, 25]]);
    },
    thunder_staff(d) {
      d.fill(30, 7, 31, 44, 'ironStaff'); d.px(28, 5, 'guard'); d.px(33, 5, 'guard');
      d.rows(1, [[30, 31], [29, 32], [29, 32], [29, 32], [30, 31]], 'boltOrb'); d.px(30, 2, 'boltHi');
      [[27, 3], [26, 4], [34, 6], [35, 7]].forEach(([x, y]) => d.px(x, y, 'boltOrb')); // crackle
    },
    boomerang(d) {
      for (let i = 0; i < 6; i++) { d.px(30 + i, 32 - i, 'boomerang'); d.px(31 + i, 32 - i, 'boomerang'); }
      for (let i = 0; i < 5; i++) { d.px(36, 27 + i, 'boomerang'); d.px(37, 27 + i, 'boomerang'); }
      d.px(32, 30, 'boomBand'); d.px(36, 30, 'boomBand');
    },
    trident(d) {
      d.fill(30, 7, 31, 44, 'tridentShaft');
      d.fill(28, 6, 33, 7, 'prong'); d.fill(28, 1, 28, 5, 'prong'); d.fill(33, 1, 33, 5, 'prong'); d.fill(30, 0, 31, 5, 'prong');
    },
  };

  /* ---------- eyewear ---------- */
  const EYEWEAR = {
    round_specs(d) {
      d.fill(14, 13, 17, 16, 'lens'); d.fill(22, 13, 25, 16, 'lens');
      d.fill(15, 14, 16, 15, 'lensIn'); d.fill(23, 14, 24, 15, 'lensIn');
      d.fill(18, 14, 21, 14, 'lensBridge');
      d.px(13, 14, 'lensBridge'); d.px(26, 14, 'lensBridge');
    },
    bloom_shades(d) {
      d.fill(13, 13, 18, 16, 'petal'); d.fill(21, 13, 26, 16, 'petal'); d.fill(15, 12, 16, 17, 'petal'); d.fill(23, 12, 24, 17, 'petal');
      d.fill(15, 14, 16, 15, 'seedLens'); d.fill(23, 14, 24, 15, 'seedLens');
    },
    eyepatch(d) {
      for (let x = 12; x <= 27; x++) d.px(x, 12 - Math.round((x - 12) / 15), 'patchStrap');
      d.fill(14, 13, 17, 16, 'patch');
    },
    sun_goggles(d) {
      d.fill(14, 13, 17, 16, 'goggle'); d.fill(22, 13, 25, 16, 'goggle');
      d.fill(15, 14, 16, 15, 'goggleLens'); d.fill(23, 14, 24, 15, 'goggleLens');
      d.fill(18, 14, 21, 14, 'goggle'); d.fill(12, 14, 13, 14, 'goggleStrap'); d.fill(26, 14, 27, 14, 'goggleStrap');
    },
  };

  /* ---------- left hand ---------- */
  const LHANDS = {
    wooden_shield(d) {
      d.fill(7, 28, 9, 28, 'shield');
      d.fill(6, 29, 10, 32, 'shield');
      d.fill(7, 33, 9, 33, 'shield');
      d.fill(7, 29, 8, 30, 'shieldHi');
      d.px(8, 31, 'shieldBoss');
    },
    ships_compass(d) {
      d.rows(30, [[7, 9], [6, 10], [6, 10], [6, 10], [7, 9]], 'compass');
      d.fill(7, 31, 9, 33, 'compassFace'); d.px(8, 31, 'needle'); d.px(8, 32, 'needle');
    },
    iron_buckler(d) { d.rows(29, [[7, 9], [6, 10], [6, 10], [7, 9]], 'buckler'); d.fill(8, 30, 8, 31, 'bucklerBoss'); },
    tower_shield(d) {
      d.fill(5, 25, 10, 38, 'towerShield'); d.fill(6, 26, 9, 37, 'towerFace');
      d.fill(7, 28, 8, 34, 'towerTrim'); d.fill(6, 30, 9, 30, 'towerTrim');
    },
    bark_shield(d) {
      d.rows(28, [[7, 9], [6, 10], [6, 10], [6, 10], [6, 10], [7, 9]], 'staff');
      d.px(8, 29, 'leafLime'); d.px(7, 30, 'leafLime'); d.px(9, 30, 'leafLime'); d.px(8, 31, 'leafLime');
    },
    golem_guard(d) {
      d.rows(26, [[6, 9], [5, 10], [5, 11], [5, 11], [5, 11], [5, 11], [5, 10], [6, 9]], 'rock'); d.fill(7, 28, 9, 31, 'core');
    },
    aegis(d) {
      d.rows(27, [[6, 10], [5, 11], [5, 11], [5, 11], [6, 10], [7, 9], [8, 8]], 'aegis');
      d.fill(6, 28, 10, 31, 'aegisFace'); d.fill(8, 29, 8, 30, 'aegisHi');
    },
    mirror_shield(d) {
      d.rows(28, [[7, 9], [6, 10], [6, 10], [6, 10], [6, 10], [7, 9]], 'mirrorRim');
      d.fill(7, 29, 9, 32, 'mirror'); d.px(7, 29, 'mirrorHi'); d.px(8, 30, 'mirrorHi');
    },
    tome_of_sparks(d) {
      d.fill(6, 30, 11, 35, 'tome'); d.fill(7, 31, 10, 34, 'tomePage'); d.fill(8, 31, 8, 34, 'tome');
      sparks(d, [[5, 28], [12, 29]]);
    },
    lantern(d) {
      d.fill(9, 36, 9, 37, 'lantern'); d.fill(7, 38, 11, 38, 'lantern');
      d.fill(7, 39, 11, 42, 'lanternGlow'); d.fill(7, 43, 11, 43, 'lantern');
    },
    crystal_orb(d) { d.rows(29, [[7, 9], [6, 10], [6, 10], [6, 10], [7, 9]], 'crystal'); d.px(7, 30, 'crystalHi'); d.fill(7, 34, 9, 35, 'guard'); },
    captains_hook(d) {
      d.fill(10, 34, 12, 35, 'cuff');
      d.fill(11, 36, 11, 38, 'hook'); d.px(10, 39, 'hook'); d.px(9, 39, 'hook'); d.px(8, 38, 'hook'); d.px(8, 37, 'hook');
    },
  };

  /* Any hand item goes in either hand. A right-hand weapon carried in the left hand is the same
     drawing mirrored across the sprite, and an off-hand item carried in the right likewise. */
  const mirror = (d) => ({
    px: (x, y, m) => d.px(W - 1 - x, y, m),
    fill: (x0, y0, x1, y1, m) => d.fill(W - 1 - x1, y0, W - 1 - x0, y1, m),
    span: (y, a, b, m) => d.span(y, W - 1 - b, W - 1 - a, m),
    rows: (y0, list, m) => d.rows(y0, list.map((sp) => (Array.isArray(sp[0]) ? sp : [sp]).map(([a, b]) => [W - 1 - b, W - 1 - a])), m),
    sym: d.sym,
  });
  // what goes in the right hand: a weapon as drawn, or an off-hand item mirrored over
  const rightItem = (id) => WEAPONS[id] || (LHANDS[id] ? (d) => LHANDS[id](mirror(d)) : null);
  // a weapon in the LEFT hand (off-hand items there are drawn by LHANDS as before)
  const leftWeapon = (id) => (!LHANDS[id] && WEAPONS[id] ? (d) => WEAPONS[id](mirror(d)) : null);

  /* ---------- feet overlays ---------- */
  const FEET_VIS = {
    winged_boots(d) {
      d.fill(9, 40, 10, 40, 'wing'); d.fill(8, 41, 9, 41, 'wing'); d.fill(9, 42, 11, 42, 'wing'); d.fill(8, 43, 9, 43, 'wing');
      d.px(9, 40, 'wingHi'); d.px(10, 40, 'wingHi');
      d.fill(29, 40, 30, 40, 'wing'); d.fill(30, 41, 31, 41, 'wing'); d.fill(28, 42, 30, 42, 'wing'); d.fill(30, 43, 31, 43, 'wing');
      d.px(29, 40, 'wingHi'); d.px(30, 40, 'wingHi');
    },
    shadow_treads(d) { [[11, 44], [10, 43], [9, 45], [28, 44], [29, 43], [30, 45]].forEach(([x, y]) => d.px(x, y, 'smoke')); },
  };

  /* ---------- pets ---------- */
  const PETS = {
    baby_slime(d) {
      d.fill(34, 40, 35, 40, 'slime');
      d.fill(33, 41, 36, 41, 'slime');
      d.fill(32, 42, 37, 43, 'slime');
      d.fill(33, 44, 36, 44, 'slime');
      d.px(33, 41, 'slimeHi'); d.px(34, 41, 'slimeHi');
      d.px(34, 42, 'slimeEye'); d.px(36, 42, 'slimeEye');
    },
    parrot(d) {   // perched on the shoulder away from the weapon hand
      d.rows(16, [[9, 10], [8, 11], [8, 11], [8, 11], [8, 10], [8, 9]], 'parrot');
      d.fill(8, 18, 9, 20, 'parrotWing'); d.fill(8, 22, 9, 23, 'parrotWing');
      d.px(12, 17, 'beak'); d.px(10, 17, 'parrotEye');
    },
    baby_golem(d) {
      d.rows(35, [[33, 36], [33, 36], [33, 36], [32, 37], [31, 38], [31, 38], [32, 37], [32, 37]], 'rock');
      d.fill(32, 43, 33, 45, 'rock'); d.fill(36, 43, 37, 45, 'rock');
      d.px(33, 36, 'core'); d.px(36, 36, 'core'); d.fill(34, 39, 35, 40, 'core');
    },
    spiderling(d) {
      d.rows(39, [[33, 36], [32, 37], [32, 37], [33, 36]], 'spider');
      [[31, 39], [30, 40], [30, 41], [31, 42], [30, 43], [30, 44], [38, 39], [39, 40], [39, 41], [38, 42], [39, 43], [39, 44]].forEach(([x, y]) => d.px(x, y, 'spider'));
      d.px(33, 41, 'krakenEyeS'); d.px(36, 41, 'krakenEyeS');
    },
    baby_kraken(d) {
      d.rows(39, [[33, 36], [32, 37], [32, 37], [32, 37]], 'kraken');
      [[32, 43], [32, 44], [34, 43], [34, 44], [35, 43], [35, 44], [37, 43], [37, 44], [31, 45], [33, 45], [36, 45], [38, 45]].forEach(([x, y]) => d.px(x, y, 'kraken'));
      d.px(33, 41, 'krakenEye'); d.px(36, 41, 'krakenEye');
    },
  };

  /* ---------- materials ---------- */
  const CAST = new Set(['straw', 'strawBand', 'hair', 'helm', 'helmDark', 'hat', 'hatBand', 'brim', 'hood', 'hoodIn', 'crown', 'tricorn', 'tricornTrim', 'hornBand']);

  function materials(o, f, eq) {
    const skin = SKINS[o.skin] || SKINS[1], hc = HAIRS[o.hc] || HAIRS[0];
    const rogue = eq.head === 'rogue_hood';
    const BLADES = { ember_blade: ['#ff5a2e', '#ffd36e'], shadow_dagger: ['#8d93c4', '#dfe3ff'], void_blade: ['#6a3ad8', '#d8c8ff'], sunblade: ['#ffc03a', '#fff4c0'] };
    const blade = BLADES[eq.rhand] || BLADES[eq.lhand] || ['#c3ccd8', '#f4f8fc'];
    return {
      skin: { c: skin }, ear: { c: skin }, skinArm: { c: skin }, hand: { c: f.gloves || skin },
      neck: { c: dark(skin), flat: true },
      eye: { c: '#1a1422', flat: true, base: 'skin' }, eyeHi: { c: '#ffffff', flat: true, base: 'skin' },
      mouth: { c: mix(skin, '#8a2c2c', 0.4), flat: true, base: 'skin' },
      blush: { c: mix(skin, '#ff7a7a', 0.22), flat: true, base: 'skin' },
      brow: { c: dark(hc), flat: true, base: 'skin' },
      hair: { c: hc }, hairBack: { c: dark(hc) }, hairHi: { c: mix(hc, '#ffffff', 0.38), flat: true, base: 'hair' },
      hairDk: { c: dark(dark(hc)), flat: true, base: 'hair' },

      body: { c: f.shirt, tex: f.tex }, arm: { c: f.sleeve || f.shirt, tex: f.tex }, pants: { c: f.pants || f.shirt, tex: f.tex === 'fold' ? 'cloth' : f.tex },
      boot: { c: FEET_COLOR[eq.feet] || f.boots, tex: 'leather' },
      pantsFar: { c: dark(f.pants || f.shirt), tex: 'cloth' }, bootFar: { c: dark(FEET_COLOR[eq.feet] || f.boots), tex: 'leather' },
      belt: { c: f.belt || f.shirt }, buckle: { c: f.buckle || '#e0b450', flat: true, base: 'belt' }, bracer: { c: f.bracer || f.shirt },
      trim: { c: '#d9b04f' }, pauldron: { c: '#b4bcc8' }, tabard: { c: '#b2363a', tex: 'cloth' }, emblem: { c: '#e8c060', flat: true, base: 'tabard' },
      mail: { c: '#7d8696' }, strap: { c: '#6b4a2e' }, scarf: { c: '#5a3570' }, pouch: { c: '#6b4a2e' },

      helm: { c: '#a9b2bf', tex: 'plate' }, helmDark: { c: '#6e7684' }, helmHi: { c: '#eef2f7', flat: true, base: 'helm' },
      rivet: { c: '#e0b450', flat: true, base: 'helmDark' }, plume: { c: '#c23b3b', tex: 'feather' },
      hat: { c: '#5b3f9a', tex: 'fold' }, hatBand: { c: '#d9b04f' }, brim: { c: '#4e3588' }, star: { c: '#ffe680', flat: true, base: 'hat' },
      hood: { c: rogue ? '#3c3c4a' : '#4f8a3c', tex: 'cloth' }, hoodIn: { c: rogue ? '#1c1a24' : '#24381d', flat: true }, mask: { c: '#26252f' },
      crown: { c: '#e0b450' }, gem: { c: '#e0302a', flat: true, base: 'crown' }, gem2: { c: '#3a7bd5', flat: true, base: 'crown' },

      blade: { c: blade[0] }, bladeHi: { c: blade[1], flat: true, base: 'blade' },
      guard: { c: eq.rhand === 'shadow_dagger' ? '#3c3646' : '#d9b04f' }, grip: { c: '#5a3a22' },
      staff: { c: '#7a5230' }, orb: { c: '#4fc3ff' }, orbHi: { c: '#e8fbff', flat: true, base: 'orb' },
      bow: { c: '#8b5e3c' }, string: { c: '#efe6cf', flat: true, noLine: true },
      quiver: { c: '#7a5230' }, fletch: { c: '#eae4d6' },
      spark: { c: eq.rhand === 'oak_staff' || eq.rhand === 'apprentice_wand' ? '#9fe6ff' : '#ffc46a', flat: true, noLine: true, a: 0.85 },
      wand: { c: '#6a3a24' }, wandGem: { c: eq.rhand === 'apprentice_wand' ? '#6fd8ff' : '#ff6a2e' },
      staffDark: { c: '#3a1a14' }, flameOrb: { c: '#ff6a2e' }, flameHi: { c: '#ffe08a', flat: true, base: 'flameOrb' },

      lens: { c: '#1a1422' }, lensIn: { c: '#2a3a5a', flat: true, base: 'lens' },
      lensBridge: { c: '#a0a8b4', flat: true, base: 'skin' },
      shield: { c: '#8b6b3e' }, shieldHi: { c: '#c9a664', flat: true, base: 'shield' },
      shieldBoss: { c: '#a0a8b4', flat: true, base: 'shield' },
      slime: { c: '#5ec45e' }, slimeHi: { c: '#a0e8a0', flat: true, base: 'slime' },
      slimeEye: { c: '#1a1422', flat: true, base: 'slime' },
      wing: { c: '#f0e8d8' }, wingHi: { c: '#ffffff', flat: true, base: 'wing' },

      mailDot: { c: '#7d8696', flat: true, base: 'body' },
      lapel: { c: '#f2e8d0' }, button: { c: '#e0b450', flat: true, base: 'body' },
      tricorn: { c: '#24222c' }, tricornTrim: { c: '#d9a934', flat: true, base: 'tricorn' }, skull: { c: '#f2ead8', flat: true, base: 'tricorn' },
      horn: { c: '#efe6d0' }, hornBand: { c: '#d9b04f' },
      tridentShaft: { c: '#2aa0a8' }, prong: { c: '#e0b450' },
      bowDark: { c: '#5a3a5a' },
      iceWand: { c: '#cfe2ee' }, iceGem: { c: '#9ae8ff' },
      ironStaff: { c: '#3a3a48' }, boltOrb: { c: '#fff27a' }, boltHi: { c: '#ffffff', flat: true, base: 'boltOrb' },
      boomerang: { c: '#b0703a' }, boomBand: { c: '#c8383a', flat: true, base: 'boomerang' },
      buckler: { c: '#a0a8b4' }, bucklerBoss: { c: '#e0b450', flat: true, base: 'buckler' },
      towerShield: { c: '#9aa3b0' }, towerFace: { c: '#2e4a8a' }, towerTrim: { c: '#e0b450', flat: true, base: 'towerFace' },
      aegis: { c: '#e0b450' }, aegisFace: { c: '#3a6ad8' }, aegisHi: { c: '#fff2b0', flat: true, base: 'aegisFace' },
      mirror: { c: '#dff3ff' }, mirrorRim: { c: '#e0b450' }, mirrorHi: { c: '#ffffff', flat: true, base: 'mirror' },
      tome: { c: '#6a2a8a' }, tomePage: { c: '#f2ead8', flat: true, base: 'tome' },
      lantern: { c: '#3a3640' }, lanternGlow: { c: '#ffd84a' },
      crystal: { c: '#9a8ae8' }, crystalHi: { c: '#e8e0ff', flat: true, base: 'crystal' },
      patch: { c: '#1a1620', flat: true, base: 'skin' }, patchStrap: { c: '#26232e', flat: true, base: 'skin' },
      goggle: { c: '#b0802a' }, goggleLens: { c: '#f0a030', flat: true, base: 'goggle' }, goggleStrap: { c: '#6b4a2e', flat: true, base: 'skin' },
      compass: { c: '#c8962a' }, compassFace: { c: '#f2ead8', flat: true, base: 'compass' }, needle: { c: '#d43a3a', flat: true, base: 'compass' },
      cuff: { c: '#6b4a2e' }, hook: { c: '#c3ccd8' },
      smoke: { c: '#9a6ae0', flat: true, noLine: true, a: 0.75 },
      parrot: { c: '#d43a3a' }, parrotWing: { c: '#3a6ad8' }, beak: { c: '#efe6d0', flat: true, base: 'parrot' },
      parrotEye: { c: '#1a1422', flat: true, base: 'parrot' },
      kraken: { c: '#8a5ab4' }, krakenEye: { c: '#ffffff', flat: true, base: 'kraken' },
      straw: { c: '#e2bd62', tex: 'cloth' }, strawBand: { c: '#c23b3b' }, leafGold: { c: '#e6c83a' }, leafLime: { c: '#8ac43a' },
      petal: { c: '#ffc93a' }, seedLens: { c: '#5a3320', flat: true, base: 'petal' },
      sun: { c: '#ffe27a' }, steel: { c: '#c3ccd8' }, copper: { c: '#d07a3c' }, moon: { c: '#dfe4f6' },
      rock: { c: '#7a7788' }, core: { c: '#4fe0ff', flat: true, base: 'rock' },
      spider: { c: '#5a2a3e' }, krakenEyeS: { c: '#ffffff', flat: true, base: 'spider' },
    };
  }

  /* ---------- paint ---------- */
  function paint(o) {
    const g = new Array(W * H).fill(null);
    const px = (x, y, m) => { if (x >= 0 && y >= 0 && x < W && y < H) g[y * W + x] = m; };
    const fill = (x0, y0, x1, y1, m) => { for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) px(x, y, m); };
    const span = (y, a, b, m) => fill(a, y, b, y, m);
    const d = {
      px, fill, span,
      rows: (y0, list, m) => list.forEach((s, i) => (Array.isArray(s[0]) ? s : [s]).forEach(([a, b]) => span(y0 + i, a, b, m))),
      sym: (x0, y0, x1, y1, m) => { fill(x0, y0, x1, y1, m); fill(W - 1 - x1, y0, W - 1 - x0, y1, m); },
    };
    const eq = o.equipment || {};
    const f = OUTFITS[eq.body] || OUTFITS.bare;
    const weapon = rightItem(eq.rhand), weaponL = leftWeapon(eq.lhand);

    if (o.hs === 'long') fill(10, 12, 29, 31, 'hairBack');
    if (eq.rhand === 'hunter_bow') { fill(7, 20, 9, 31, 'quiver'); fill(7, 17, 9, 19, 'fletch'); px(8, 16, 'fletch'); }
    body(d, f);
    if (LHANDS[eq.lhand]) LHANDS[eq.lhand](d);
    if (FEET_VIS[eq.feet]) FEET_VIS[eq.feet](d);
    face(d, o);
    if (EYEWEAR[eq.eyes]) EYEWEAR[eq.eyes](d);
    hair(d, o, eq.head && eq.head !== 'gold_crown' && eq.head !== 'laurel_circlet' && !!HEADS[eq.head]);
    if (HEADS[eq.head]) HEADS[eq.head](d);
    if (weapon) { weapon(d); fill(28, 34, 31, 36, 'hand'); }
    else { fill(27, 34, 29, 35, 'hand'); fill(27, 36, 28, 36, 'hand'); }
    if (weaponL) { weaponL(d); fill(8, 34, 11, 36, 'hand'); } // the left hand closes over its grip
    if (PETS[eq.pet]) PETS[eq.pet](d);
    return { g, M: materials(o, f, eq) };
  }

  function render(o) {
    const { g, M } = paint(o);
    const at = (x, y) => (x >= 0 && y >= 0 && x < W && y < H ? g[y * W + x] : null);
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const ctx = c.getContext('2d');
    ctx.fillStyle = 'rgba(18, 10, 30, 0.3)';                  // ground shadow
    ctx.fillRect(11, 46, 18, 1); ctx.fillRect(14, 47, 12, 1);
    const img = ctx.getImageData(0, 0, W, H), out = img.data;
    const put = (i, col, a = 1) => {
      const [r, gg, b] = hex(col), k = i * 4, t = a + (out[k + 3] / 255) * (1 - a);
      out[k] = r; out[k + 1] = gg; out[k + 2] = b; out[k + 3] = Math.round(t * 255);
    };

    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const k = at(x, y), i = y * W + x;
      if (k) {
        const m = M[k];
        if (m.flat) { put(i, m.c, m.a || 1); continue; }
        const same = (dx, dy) => { const n = at(x + dx, y + dy); return n === k || (n && M[n].base === k); };
        let col = m.c;
        if (k === 'skin' && CAST.has(at(x, y - 1))) col = dark(m.c);
        else if (!same(1, 0) || !same(0, 1) || (!same(2, 0) && same(-2, 0))) col = dark(m.c);
        else if (!same(-1, 0) || !same(0, -1)) col = lite(m.c);
        put(i, col);
      } else {
        for (const [dx, dy] of [[0, 1], [0, -1], [-1, 0], [1, 0]]) {
          const n = at(x + dx, y + dy);
          if (n && !M[n].noLine) { put(i, line(M[n].base ? M[M[n].base].c : M[n].c)); break; }
        }
      }
    }
    ctx.putImageData(img, 0, 0);
    return c;
  }

  const cache = new Map();
  function html(o) {
    const eq = o.equipment || {};
    const key = [o.skin, o.hc, o.hs, eq.head, eq.eyes, eq.body, eq.rhand, eq.lhand, eq.feet, eq.pet].join('|');
    if (!cache.has(key)) cache.set(key, render(o).toDataURL());
    return `<img class="sprite" src="${cache.get(key)}" width="${W}" height="${H}" alt="" draggable="false">`;
  }

  // --- Direction + walk-frame rendering for map sprites ---

  function paintDir(o, dir, frame) {
    // Frame 2 is the other foot: front/back views mirror frame 1's legs, the side view
    // keeps the stride but darkens the other leg so it reads as the far one.
    if (frame === 2 && dir !== 'right') {
      var s = paintDir(o, dir, 1), sg = s.g.slice();
      var LEG = { pants: 1, boot: 1, pantsFar: 1, bootFar: 1 };
      if (dir === 'left') {
        for (var i = 35 * W; i < W * H; i++) {
          var m = sg[i];
          if (m === 'pants' || m === 'boot') sg[i] = (i % W) < 19 ? m + 'Far' : m;
          else if (m === 'pantsFar' || m === 'bootFar') sg[i] = m.slice(0, -3);
        }
      } else {
        for (var yy2 = 37; yy2 < H; yy2++) {
          var row = sg.slice(yy2 * W, yy2 * W + W);
          for (var xx2 = 0; xx2 < W; xx2++) {
            if (LEG[row[xx2]]) sg[yy2 * W + xx2] = null;
          }
          for (var xx3 = 0; xx3 < W; xx3++) if (LEG[row[xx3]]) sg[yy2 * W + (W - 1 - xx3)] = row[xx3];
        }
      }
      return { g: sg, M: s.M };
    }
    if (dir === 'right') {
      var r = paintDir(o, 'left', frame);
      var fg = new Array(W * H).fill(null);
      for (var yy = 0; yy < H; yy++) for (var xx = 0; xx < W; xx++) fg[yy * W + (W - 1 - xx)] = r.g[yy * W + xx];
      return { g: fg, M: r.M };
    }
    if (dir === 'down' && frame === 0) return paint(o);

    var g = new Array(W * H).fill(null);
    var px = function (x, y, m) { if (x >= 0 && y >= 0 && x < W && y < H) g[y * W + x] = m; };
    var fill = function (x0, y0, x1, y1, m) { for (var yy = y0; yy <= y1; yy++) for (var xx = x0; xx <= x1; xx++) px(xx, yy, m); };
    var span = function (y, a, b, m) { fill(a, y, b, y, m); };
    var d = {
      px: px, fill: fill, span: span,
      rows: function (y0, list, m) { list.forEach(function (s, i) { (Array.isArray(s[0]) ? s : [s]).forEach(function (ab) { span(y0 + i, ab[0], ab[1], m); }); }); },
      sym: function (x0, y0, x1, y1, m) { fill(x0, y0, x1, y1, m); fill(W - 1 - x1, y0, W - 1 - x0, y1, m); },
    };

    var eq = o.equipment || {};
    var f = OUTFITS[eq.body] || OUTFITS.bare;
    var weapon = rightItem(eq.rhand), weaponL = leftWeapon(eq.lhand);
    var capped = eq.head && eq.head !== 'gold_crown' && eq.head !== 'laurel_circlet' && !!HEADS[eq.head];

    if (dir === 'left') {
      paintLeftView(d, o, f, eq, frame, capped);
      return { g: g, M: materials(o, f, eq) };
    }

    // Down frame 1 or Up — shared torso + arms
    if (o.hs === 'long') fill(10, 12, 29, 31, 'hairBack');
    if (eq.rhand === 'hunter_bow') { fill(7, 20, 9, 31, 'quiver'); fill(7, 17, 9, 19, 'fletch'); px(8, 16, 'fletch'); }

    if (!f.robe) {
      var top = f.bootTop || 43;
      fill(13, 35, 26, 36, 'pants');
      if (frame === 0) {
        fill(13, 37, 18, top - 1, 'pants'); fill(21, 37, 26, top - 1, 'pants');
        fill(13, top, 18, 44, 'boot'); fill(12, 45, 18, 45, 'boot');
        fill(21, top, 26, 44, 'boot'); fill(21, 45, 27, 45, 'boot');
      } else {
        fill(13, 38, 18, Math.min(top, 44), 'pants');
        fill(13, Math.min(top + 1, 45), 18, 45, 'boot'); fill(12, 46, 18, 46, 'boot');
        fill(21, 36, 26, Math.max(top - 2, 36), 'pants');
        fill(21, Math.max(top - 1, 37), 26, 43, 'boot'); fill(21, 44, 27, 44, 'boot');
      }
    }

    d.span(23, 14, 25, 'body'); fill(13, 24, 26, 34, 'body');
    d.sym(11, 24, 12, 24, 'arm');
    if (f.sleeves === 'wide') { d.sym(10, 25, 12, 30, 'arm'); d.sym(9, 31, 13, 33, 'arm'); }
    else d.sym(10, 25, 12, f.sleeves === 'short' ? 27 : 33, 'arm');
    if (f.sleeves === 'short') d.sym(10, 28, 12, 33, 'skinArm');
    if (f.bracer) d.sym(10, 31, 12, 33, 'bracer');
    fill(10, 34, 12, 35, 'hand'); fill(11, 36, 12, 36, 'hand');
    if (f.belt) { fill(13, 33, 26, 34, 'belt'); if (f.buckle) fill(19, 33, 20, 34, 'buckle'); }
    fill(17, 22, 22, 22, 'neck');
    EXTRAS[f.extra](d);
    if (LHANDS[eq.lhand]) LHANDS[eq.lhand](d);
    if (FEET_VIS[eq.feet]) FEET_VIS[eq.feet](d);

    if (dir === 'up') {
      d.rows(7, [[15, 24], [14, 25]], 'skin'); fill(13, 9, 26, 18, 'skin');
      d.rows(19, [[14, 25], [15, 24], [16, 23]], 'skin');
      if (o.hs === 'bald') {
        d.rows(4, [[16, 23], [14, 25], [13, 26], [13, 26], [13, 26]], 'skin');
      } else {
        fill(13, 7, 26, 20, 'hair');
        d.rows(1, [[[17, 18], [23, 24]], [[13, 14], [16, 19], [22, 25]], [[11, 27]], [[10, 29]], [[9, 30]]], 'hair');
        fill(8, 6, 31, 10, 'hair');
        d.sym(8, 11, 13, 16, 'hair');
        d.sym(7, 6, 7, 9, 'hair'); px(6, 8, 'hair'); px(33, 7, 'hair'); px(10, 2, 'hair');
        [[16, 9], [20, 7], [24, 9], [18, 14], [22, 13]].forEach(function (p) { px(p[0], p[1], 'hairDk'); });
        d.rows(5, [[21, 22]], 'hairHi'); d.rows(4, [[13, 16]], 'hairHi');
      }
      if (o.hs === 'long') {
        d.sym(10, 12, 12, 28, 'hair'); d.sym(13, 12, 13, 15, 'hair');
        d.sym(11, 29, 12, 29, 'hair'); d.sym(11, 17, 11, 20, 'hairDk');
      }
      if (HEADS[eq.head]) HEADS[eq.head](d);
    } else {
      face(d, o);
      if (EYEWEAR[eq.eyes]) EYEWEAR[eq.eyes](d);
      hair(d, o, capped);
      if (HEADS[eq.head]) HEADS[eq.head](d);
    }

    if (weapon) { weapon(d); fill(28, 34, 31, 36, 'hand'); }
    else { fill(27, 34, 29, 35, 'hand'); fill(27, 36, 28, 36, 'hand'); }
    if (weaponL) { weaponL(d); fill(8, 34, 11, 36, 'hand'); }
    if (PETS[eq.pet]) PETS[eq.pet](d);

    return { g: g, M: materials(o, f, eq) };
  }

  function paintLeftView(d, o, f, eq, frame, capped) {
    if (!f.robe) {
      var top = f.bootTop || 43;
      d.fill(14, 35, 24, 36, 'pants');
      if (frame === 0) {
        d.fill(14, 37, 18, top - 1, 'pants'); d.fill(20, 37, 24, top - 1, 'pants');
        d.fill(14, top, 18, 44, 'boot'); d.fill(13, 45, 18, 45, 'boot');
        d.fill(20, top, 24, 44, 'boot'); d.fill(20, 45, 25, 45, 'boot');
      } else {
        d.fill(12, 37, 16, Math.min(top, 44), 'pants');
        d.fill(12, Math.min(top + 1, 45), 16, 45, 'boot'); d.fill(11, 46, 16, 46, 'boot');
        d.fill(22, 36, 26, Math.max(top - 2, 36), 'pantsFar');
        d.fill(22, Math.max(top - 1, 37), 26, 43, 'bootFar'); d.fill(22, 44, 27, 44, 'bootFar');
      }
    }
    d.span(23, 15, 24, 'body'); d.fill(13, 24, 25, 34, 'body');
    d.fill(10, 24, 12, 24, 'arm');
    if (f.sleeves === 'wide') { d.fill(9, 25, 12, 30, 'arm'); d.fill(8, 31, 12, 33, 'arm'); }
    else d.fill(9, 25, 12, f.sleeves === 'short' ? 27 : 33, 'arm');
    if (f.sleeves === 'short') d.fill(9, 28, 12, 33, 'skinArm');
    if (f.bracer) d.fill(9, 31, 12, 33, 'bracer');
    d.fill(9, 34, 11, 35, 'hand'); d.fill(10, 36, 11, 36, 'hand');
    if (f.belt) { d.fill(13, 33, 25, 34, 'belt'); if (f.buckle) d.fill(18, 33, 19, 34, 'buckle'); }
    d.fill(16, 22, 21, 22, 'neck');
    if (f.extra === 'tee') { d.fill(11, 23, 12, 23, 'skinArm'); }
    else if (f.extra === 'knight') {
      d.fill(13, 35, 25, 36, 'mail');
      d.fill(16, 25, 22, 36, 'tabard'); d.fill(18, 28, 19, 29, 'emblem');
      d.fill(8, 23, 12, 23, 'pauldron'); d.fill(7, 24, 12, 26, 'pauldron');
    } else if (f.extra === 'robe') {
      d.fill(13, 35, 25, 37, 'body'); d.fill(12, 38, 26, 40, 'body'); d.fill(11, 41, 27, 44, 'body');
      d.fill(18, 24, 19, 43, 'trim'); d.fill(11, 44, 27, 44, 'trim');
      d.fill(14, 45, 17, 45, 'boot'); d.fill(21, 45, 24, 45, 'boot');
    } else if (f.extra === 'ranger') {
      d.fill(13, 35, 25, 36, 'body');
      for (var i = 0; i < 10; i++) { var y = 24 + Math.floor(i * 0.75); d.px(14 + i, y, 'strap'); }
    } else if (f.extra === 'rogue') {
      d.fill(14, 22, 23, 24, 'scarf'); d.fill(13, 25, 14, 29, 'scarf');
      d.fill(22, 35, 24, 37, 'pouch');
    }

    d.rows(7, [[13, 23], [12, 24]], 'skin');
    d.fill(11, 9, 25, 18, 'skin');
    d.rows(19, [[12, 24], [13, 23], [14, 22]], 'skin');
    d.fill(10, 14, 10, 16, 'ear');
    d.fill(13, 14, 14, 16, 'eye'); d.px(14, 14, 'eyeHi');
    d.fill(15, 19, 16, 19, 'mouth');
    d.px(12, 17, 'blush');

    if (o.hs !== 'bald') {
      if (!capped) {
        d.rows(1, [[[16, 17], [22, 23]], [[15, 18], [21, 25]], [[14, 28]], [[13, 29]], [[12, 30]]], 'hair');
        d.fill(11, 6, 31, 10, 'hair');
        d.fill(25, 11, 31, 15, 'hair'); d.fill(26, 16, 30, 17, 'hair'); d.fill(27, 18, 29, 18, 'hair');
        d.fill(11, 11, 14, 13, 'hair');
        d.px(10, 7, 'hair'); d.px(32, 7, 'hair');
        [[14, 7], [20, 5], [26, 8]].forEach(function (p) { d.px(p[0], p[1], 'hairDk'); });
        d.rows(5, [[21, 22]], 'hairHi'); d.rows(4, [[12, 14]], 'hairHi');
      }
      if (o.hs === 'long') {
        d.fill(25, 12, 28, 28, 'hair'); d.fill(26, 29, 28, 29, 'hair');
        d.fill(26, 17, 26, 20, 'hairDk');
      }
    } else if (!capped) {
      d.rows(4, [[14, 22], [12, 24], [11, 25], [11, 25], [11, 25]], 'skin');
      d.fill(13, 12, 14, 12, 'brow');
    }
    if (HEADS[eq.head]) HEADS[eq.head](d);
  }

  // --- HD (2x) map sprites ---
  // The material grid is doubled with Scale2x (smooths stair-step diagonals and
  // silhouettes), then shaded at 80 x 96: a 1px deep shade + 1px shade on the
  // bottom-right of every region, a 1px highlight + 1px light on the top-left,
  // a specular glint on metal, strands in the hair and a tinted iris.
  const METALS = new Set(['helm', 'helmDark', 'blade', 'pauldron', 'mail', 'guard', 'crown', 'hook', 'prong', 'shieldBoss', 'lens']);
  const deep = (c) => mix(dark(c), '#140c22', 0.3);
  const glint = (c) => mix(lite(c), '#ffffff', 0.45);

  // Surface detail for the inside of a region (edges are already shaded).
  const TEX = {
    plate: (c, x, y) => (y % 9 === 0 ? dark(c) : y % 9 === 1 ? lite(c) : c),
    mail: (c, x, y) => ((x + y * 2) % 4 === 0 ? dark(c) : (x + y * 2) % 4 === 2 ? lite(c) : c),
    fold: (c, x, y) => (x % 9 === 0 ? dark(c) : x % 9 === 1 ? mix(c, dark(c), 0.4) : x % 9 === 3 && y % 2 ? mix(c, lite(c), 0.5) : c),
    cloth: (c, x, y) => ((x + y) % 4 === 0 && (x - y) % 4 === 0 ? mix(c, dark(c), 0.35) : c),
    leather: (c, x, y) => ((x * 7 + y * 3) % 11 === 0 ? lite(c) : c),
    feather: (c, x, y) => ((x - y) % 3 === 0 ? mix(c, dark(c), 0.45) : c),
  };

  function scale2x(g) {
    var w = W * 2, out = new Array(w * H * 2).fill(null);
    var at = function (x, y) { return (x >= 0 && y >= 0 && x < W && y < H ? g[y * W + x] : null); };
    for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
      var P = at(x, y), A = at(x, y - 1), B = at(x + 1, y), C = at(x - 1, y), D = at(x, y + 1);
      var o = (y * 2) * w + x * 2;
      out[o] = C === A && C !== D && A !== B ? A : P;
      out[o + 1] = A === B && A !== C && B !== D ? B : P;
      out[o + w] = D === C && D !== B && C !== A ? C : P;
      out[o + w + 1] = B === D && B !== A && D !== C ? D : P;
    }
    return out;
  }

  function renderHD(gm) {
    var w = W * 2, h = H * 2, g = scale2x(gm.g), M = gm.M;
    var at = function (x, y) { return (x >= 0 && y >= 0 && x < w && y < h ? g[y * w + x] : null); };
    var c = document.createElement('canvas'); c.width = w; c.height = h;
    var ctx = c.getContext('2d');
    ctx.fillStyle = 'rgba(18, 10, 30, 0.3)';      // ground shadow, rounded
    ctx.fillRect(24, 92, 32, 2); ctx.fillRect(20, 93, 40, 1); ctx.fillRect(28, 94, 24, 2);
    var img = ctx.getImageData(0, 0, w, h), out = img.data;
    var put = function (i, col, a) {
      if (a === undefined) a = 1;
      var rgb = hex(col), k = i * 4, t = a + (out[k + 3] / 255) * (1 - a);
      out[k] = rgb[0]; out[k + 1] = rgb[1]; out[k + 2] = rgb[2]; out[k + 3] = Math.round(t * 255);
    };
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var k = at(x, y), i = y * w + x;
      if (k) {
        var m = M[k];
        if (m.flat) {
          var fc = m.c;
          if (k === 'eye' && at(x, y - 3) === 'eye' && at(x, y + 1) !== 'eye') fc = '#4a3a7a';   // iris catches light at the bottom
          put(i, fc, m.a || 1);
          continue;
        }
        var same = function (dx, dy) { var n = at(x + dx, y + dy); return n === k || (n && M[n].base === k); };
        var col = m.c;
        if (k === 'skin' && (CAST.has(at(x, y - 1)) || CAST.has(at(x, y - 2)))) col = dark(m.c);
        else if (!same(1, 0) || !same(0, 1)) col = deep(m.c);
        else if (!same(2, 0) || !same(0, 2) || (!same(4, 0) && same(-4, 0))) col = dark(m.c);
        else if (!same(-1, 0) || !same(0, -1)) col = METALS.has(k) ? glint(m.c) : mix(lite(m.c), '#ffffff', 0.12);
        else if (!same(-2, 0) || !same(0, -2)) col = lite(m.c);
        else if (METALS.has(k) && !same(-4, -4) && same(4, 4)) col = glint(m.c);   // specular streak near the top-left
        else if ((k === 'hair' || k === 'hairBack') && (x * 3 + y) % 7 === 0) col = mix(m.c, dark(m.c), 0.6);
        else if (m.tex) col = TEX[m.tex](m.c, x, y);
        put(i, col);
      } else {
        for (var di = 0; di < 4; di++) {
          var dd = [[0, 1], [0, -1], [-1, 0], [1, 0]][di];
          var n = at(x + dd[0], y + dd[1]);
          if (n && !M[n].noLine) { put(i, line(M[n].base ? M[M[n].base].c : M[n].c)); break; }
        }
      }
    }
    ctx.putImageData(img, 0, 0);
    return c;
  }

  function renderDir(o, dir, frame, hd) {
    var gm = paintDir(o, dir, frame), g = gm.g, M = gm.M;
    if (hd) return renderHD(gm);
    var at = function (x, y) { return (x >= 0 && y >= 0 && x < W && y < H ? g[y * W + x] : null); };
    var c = document.createElement('canvas'); c.width = W; c.height = H;
    var ctx = c.getContext('2d');
    ctx.fillStyle = 'rgba(18, 10, 30, 0.3)';
    ctx.fillRect(11, 46, 18, 1); ctx.fillRect(14, 47, 12, 1);
    var img = ctx.getImageData(0, 0, W, H), out = img.data;
    var put = function (i, col, a) {
      if (a === undefined) a = 1;
      var rgb = hex(col), k = i * 4, t = a + (out[k + 3] / 255) * (1 - a);
      out[k] = rgb[0]; out[k + 1] = rgb[1]; out[k + 2] = rgb[2]; out[k + 3] = Math.round(t * 255);
    };
    for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
      var k = at(x, y), i = y * W + x;
      if (k) {
        var m = M[k];
        if (m.flat) { put(i, m.c, m.a || 1); continue; }
        var same = function (dx, dy) { var n = at(x + dx, y + dy); return n === k || (n && M[n].base === k); };
        var col = m.c;
        if (k === 'skin' && CAST.has(at(x, y - 1))) col = dark(m.c);
        else if (!same(1, 0) || !same(0, 1) || (!same(2, 0) && same(-2, 0))) col = dark(m.c);
        else if (!same(-1, 0) || !same(0, -1)) col = lite(m.c);
        put(i, col);
      } else {
        for (var di = 0; di < 4; di++) {
          var dd = [[0, 1], [0, -1], [-1, 0], [1, 0]][di];
          var n = at(x + dd[0], y + dd[1]);
          if (n && !M[n].noLine) { put(i, line(M[n].base ? M[M[n].base].c : M[n].c)); break; }
        }
      }
    }
    ctx.putImageData(img, 0, 0);
    return c;
  }

  // hd = true gives the 80 x 96 versions (show them at half the size of the normal ones).
  function renderAll(o, hd) {
    var r = {};
    ['down', 'up', 'left', 'right'].forEach(function (dir) {
      r[dir + '_0'] = renderDir(o, dir, 0, hd);
      r[dir + '_1'] = renderDir(o, dir, 1, hd);
      r[dir + '_2'] = renderDir(o, dir, 2, hd);
    });
    return r;
  }

  root.SPRITE = { W, H, SKINS, HAIRS, render, html, renderDir, renderAll };
})(this);
