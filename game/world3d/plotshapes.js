/* ============================================================================
   Plain shapes for the newer crops and plot decorations, drawn when the
   Blender models (tools/blender/props.py: crop_<id>, crop_<id>_young, and one per
   building) didn't load or are switched off with ?blender=0.

   `put` is the world's shape stamper: put(material, shape, colour, x, y, z,
   sx, sy, sz, rx, ry, rz). Crops stand on their mound at the tile's centre;
   decorations on the middle of their footprint, front towards +z.
   ============================================================================ */

const TAU = Math.PI * 2;
const ringOf = (n, r, fn, turn = 0) => { for (let i = 0; i < n; i++) { const a = turn + (i / n) * TAU; fn(Math.cos(a) * r, Math.sin(a) * r, a, i); } };

// id -> (put, ripe): the plant half grown, or ready to harvest
export const CROP_SHAPES = {
  strawberry(put, ripe) {
    ringOf(6, 0.15, (x, z, a, i) => put('toon', 'sph', i % 2 ? '#3f9a36' : '#56b544', x, 0.16, z, 0.13, 0.05, 0.1, 0, -a, 0.3));
    if (ripe) ringOf(5, 0.26, (x, z) => put('toon', 'sph', '#e8303c', x, 0.12, z, 0.06, 0.075, 0.06), 0.4);
    else ringOf(3, 0.18, (x, z) => put('toon', 'sph', '#ffffff', x, 0.22, z, 0.04, 0.02, 0.04), 0.4);
  },
  tomato(put, ripe) {
    const h = ripe ? 0.85 : 0.5;
    put('toon', 'cyl', '#a8743c', 0, h / 2 + 0.05, 0, 0.02, h + 0.1, 0.02);
    for (let i = 0; i < 5; i++) put('toon', 'sph', i % 2 ? '#3f9a36' : '#4fb03e', Math.cos(i * 2.4) * 0.12, 0.2 + (i / 5) * h * 0.8, Math.sin(i * 2.4) * 0.12, 0.15, 0.1, 0.15);
    for (let i = 0; i < 6; i++) put('toon', 'sph', ripe ? '#e63a2a' : '#a8c84a', Math.cos(i * 2.4 + 1) * 0.2, 0.2 + (i / 6) * h * 0.75, Math.sin(i * 2.4 + 1) * 0.2, ripe ? 0.075 : 0.035);
  },
  corn(put, ripe) {
    const h = ripe ? 1.25 : 0.7;
    ringOf(3, 0.13, (x, z, a, i) => {
      put('toon', 'cyl', '#6fae3e', x, h / 2, z, 0.025, h, 0.025);
      for (const s of [-1, 1]) put('toon', 'sph', '#5aa83a', x + s * 0.12, h * 0.55, z, 0.17, 0.02, 0.045, 0, i, s * 0.6);
      if (ripe) { put('toon', 'sph', '#ffd23a', x + Math.cos(a) * 0.06, h * 0.62, z + Math.sin(a) * 0.06, 0.05, 0.13, 0.05); put('toon', 'sph', '#e0b860', x, h + 0.06, z, 0.03, 0.1, 0.03); }
    });
  },
  sunflower(put, ripe) {
    const h = ripe ? 1.3 : 0.7;
    put('toon', 'cyl', '#5a9a36', 0, h / 2, 0, 0.03, h, 0.03);
    for (const s of [-1, 1]) put('toon', 'sph', '#5aa83a', s * 0.15, h * 0.45, 0, 0.16, 0.025, 0.09, 0, 0, s * 0.5);
    if (!ripe) { put('toon', 'sph', '#7ac844', 0, h, 0.02, 0.09); return; }
    for (let i = 0; i < 12; i++) { const a = (i / 12) * TAU; put('toon', 'sph', i % 2 ? '#ffc93a' : '#ffb01f', Math.cos(a) * 0.2, h + Math.sin(a) * 0.2, 0.05, 0.09, 0.045, 0.02, 0, 0, a); }
    put('toon', 'cyl', '#5a3320', 0, h, 0.07, 0.14, 0.05, 0.14, Math.PI / 2, 0, 0);
  },
};

// The plot decorations, for BUILD_MODELS. (planter, well and lamp share the town's props.)
export const decorShapes = (put) => ({
  planter() {
    put('toon', 'box', '#a56b3e', 0, 0.17, 0, 0.85, 0.34, 0.45);
    put('toon', 'box', '#5a3a22', 0, 0.35, 0, 0.75, 0.03, 0.36);
    for (let i = 0; i < 7; i++) put('toon', 'sph', ['#ff6ad5', '#ffd23a', '#5ab4ff', '#ffffff'][i % 4], -0.33 + i * 0.11, 0.47 + (i % 2) * 0.06, (i % 3 - 1) * 0.1, 0.07);
  },
  jack_lantern() {
    ringOf(8, 0.13, (x, z, a, i) => put('toon', 'sph', i % 2 ? '#ff8a1a' : '#f47a14', x, 0.26, z, 0.2, 0.25, 0.2));
    put('toon', 'cyl', '#5a7a2a', 0, 0.55, 0, 0.04, 0.15, 0.04);
    for (const s of [-1, 1]) put('glow', 'box', '#ffe27a', s * 0.12, 0.33, 0.31, 0.08, 0.08, 0.04);
    put('glow', 'box', '#ffe27a', 0, 0.19, 0.32, 0.26, 0.05, 0.04);
  },
  campfire() {
    ringOf(8, 0.36, (x, z) => put('toon', 'sph', '#a29d92', x, 0.07, z, 0.11, 0.09, 0.11));
    for (const r of [0, 1.05, 2.1]) put('toon', 'cyl', '#6a4426', 0, 0.12, 0, 0.05, 0.56, 0.05, Math.PI / 2, 0, r);
    put('glow', 'cone', '#ff8a2a', 0, 0.36, 0, 0.17, 0.46, 0.17);
    put('glow', 'cone', '#ffe08a', 0, 0.3, 0, 0.09, 0.3, 0.09);
  },
  lamp() {
    put('toon', 'cyl', '#383a42', 0, 1.1, 0, 0.05, 2.2, 0.05);
    put('glow', 'box', '#ffe08a', 0, 2.35, 0, 0.24, 0.3, 0.24);
    put('toon', 'cone', '#383a42', 0, 2.6, 0, 0.25, 0.2, 0.25);
  },
  beehive() {
    put('toon', 'box', '#8a5a36', 0, 0.2, 0, 0.6, 0.06, 0.6);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) put('toon', 'cyl', '#6a4426', sx * 0.24, 0.1, sz * 0.24, 0.03, 0.2, 0.03);
    [0.27, 0.29, 0.26, 0.2, 0.11].forEach((r, i) => put('toon', 'sph', i % 2 ? '#e8b850' : '#f0c868', 0, 0.3 + i * 0.12, 0, r, 0.09, r));
    put('toon', 'sph', '#3a2418', 0, 0.36, 0.27, 0.06, 0.05, 0.03);
  },
  well() {
    ringOf(10, 0.78, (x, z, a) => put('toon', 'box', '#a29d92', x, 0.4, z, 0.26, 0.8, 0.46, 0, -a, 0));
    put('toon', 'cyl', '#2c5a86', 0, 0.62, 0, 0.7, 0.02, 0.7);
    for (const s of [-1, 1]) { put('toon', 'box', '#5a3a22', s * 0.78, 1.45, 0, 0.14, 1.45, 0.16); put('toon', 'box', '#b04a34', 0, 2.35, s * 0.36, 2.1, 0.07, 0.95, s * 0.62, 0, 0); }
  },
  windmill() {
    put('toon', 'cyl', '#a29d92', 0, 0.25, 0, 1.15, 0.5, 1.15);
    [[1.0, 0.9], [0.9, 1.7], [0.8, 2.5]].forEach(([r, y]) => put('toon', 'cyl', '#f0e4cc', 0, y, 0, r, 0.82, r));
    put('toon', 'cone', '#c4553a', 0, 3.35, 0, 0.98, 0.95, 0.98);
    put('toon', 'box', '#7a4428', 0, 0.85, 1.0, 0.55, 1.1, 0.1);
    put('toon', 'cyl', '#5a3a22', 0, 2.6, 1.0, 0.09, 0.5, 0.09, Math.PI / 2, 0, 0);
    for (let i = 0; i < 4; i++) { const a = 0.5 + i * Math.PI / 2; put('toon', 'box', '#f2ead8', Math.cos(a) * 0.85, 2.6 + Math.sin(a) * 0.85, 1.22, 1.3, 0.34, 0.03, 0, 0, a); }
  },
});
