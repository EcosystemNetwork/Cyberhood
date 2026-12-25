/* ============================================================================
   Armour, robes and boots on the GLB heroes (glbhero.js): what the equipped body and feet items look
   like. No model files: a plate is a grid shrunk onto whatever the hero wears there (tunic, bare arm,
   trousers), standing a little off it, so it fits any body and bends with it. Its outline is not
   cut along the grid: every vertex knows how far inside the edge it is, and the shader drops what is
   outside and paints the trim along it.

   All measures are in the bind (T) pose as parts of the body's height: x to the hero's left, y up from
   the soles, z forward from the body's middle.
   ============================================================================ */
import * as THREE from 'three';

const { min, max, abs, hypot } = Math;
const KIND = { cloth: 0, plate: 1, mail: 2, rock: 3, leather: 4, plaid: 5 };

// ---- where each piece sits: how far (x, y, z) is inside it (below 0 is outside)
const neck = (x, y) => hypot(x, (y - 0.86) * 0.9) - 0.066;
const ZONE = {
  chest: (x, y) => min(y - 0.585, 0.835 - y, 0.13 - abs(x) - max(0, y - 0.72) * 0.1, neck(x, y)),
  vest: (x, y, z) => min(y - 0.53, 0.84 - y, 0.135 - abs(x), neck(x, y) - 0.004, z > 0 ? abs(x) - 0.012 - max(0, y - 0.68) * 0.25 : 1),
  coat: (x, y, z) => min(y - 0.56, 0.85 - y, 0.15 - abs(x), neck(x, y) + 0.012, z > 0 ? abs(x) - 0.03 - max(0, y - 0.66) * 0.16 : 1),
  bib: (x, y, z) => (z < 0 ? min(0.015 - abs(abs(x) - 0.05), y - 0.57, 0.86 - y)
    : max(min(0.066 - abs(x), y - 0.57, 0.735 - y), min(0.013 - abs(abs(x) - 0.055), y - 0.7, 0.86 - y))),
  shirt: (x, y) => min(y - 0.47, 0.85 - y, 0.142 - abs(x), neck(x, y) + 0.01), // for a hero with no tunic on
  coif: (x, y, z) => min(y - 0.835, z > 0 ? (hypot(x / 0.041, (y - 0.926) / 0.054) - 1) * 0.045 : 1),
  belt: (x, y) => 0.016 - abs(y - 0.59),
  shoulder: (x, y) => min(abs(x) - 0.112, 0.2 - abs(x), y - 0.765),
  forearm: (x) => min(abs(x) - 0.262, 0.365 - abs(x)),
  sleeve: (x) => min(abs(x) - 0.115, 0.372 - abs(x)),
  thigh: (x, y, z, f) => min(0.44 - y, y - 0.345, f - 0.005),
  knee: (x, y, z, f) => min(0.034 - abs(y - 0.29), f - 0.018),
  shin: (x, y, z, f) => min(y - 0.055, 0.215 - y, f + 0.012),
};
const LIMB = { shoulder: 'arm', forearm: 'arm', sleeve: 'arm', thigh: 'leg', knee: 'leg', shin: 'leg' };

// ---- what each item puts on. cloth / pants / cloak: colour the worn tunic, trousers, cloak (kind: how
// it is drawn). pieces: [zone, { c, trim, kind, out (how far it stands off), glow }]. gown: a skirt.
const STEEL = { c: '#8f99a8', trim: '#d8a943', kind: 'plate' }, EMBER = { c: '#a83c1e', trim: '#ffc04a', kind: 'plate', glow: '#ff7a1e' };
const STONE = { c: '#7d7a8a', trim: '#565364', kind: 'rock', glow: '#4fe0ff' }, HIDE = { c: '#7a4f2c', trim: '#4a2e18', kind: 'leather' };
const full = (m, out = 0.011) => [['chest', { ...m, out }], ['shoulder', { ...m, out: out + 0.006 }], ['forearm', { ...m, out: 0.009 }], ['thigh', { ...m, out: 0.008 }], ['knee', { ...m, out: 0.014 }]];
const BELT = (c, trim = c) => ['belt', { c, trim, kind: 'leather', out: 0.019 }];
export const BODY_LOOK = {
  steel_armor: { cloth: '#8f2f33', pants: '#4d525e', pieces: [...full(STEEL), BELT('#5a4632')] },
  phoenix_plate: { cloth: '#5a1c1c', pants: '#3b2224', pieces: [...full(EMBER), BELT('#3a1a14', '#ffc04a')] },
  golem_plate: { cloth: '#3f3c4a', pants: '#3f3c4a', pieces: full(STONE, 0.02) },
  chainmail: { cloth: '#a3adba', kind: 'mail', pants: '#5a5148', pieces: [['sleeve', { c: '#8c96a4', trim: '#5f6876', kind: 'mail', out: 0.006 }], BELT('#5a4632')] },
  leather_vest: { cloth: '#c9b48c', pants: '#5b4630', pieces: [['vest', { ...HIDE, out: 0.007 }], ['forearm', { ...HIDE, out: 0.005 }], BELT('#3c2715')] },
  ranger_tunic: { shirt: '#4a6b38', pieces: [['forearm', { ...HIDE, out: 0.005 }], BELT('#5b3d22')] },
  rogue_tunic: { cloth: '#34343f', pants: '#2b2b35', cloak: '#2f2a3c', pieces: [['forearm', { c: '#3a3644', trim: '#8a6fc0', kind: 'leather', out: 0.005 }], BELT('#5a3570')] },
  pirate_coat: { cloth: '#e4d9bf', pants: '#2c2c36', pieces: [['coat', { c: '#a8282c', trim: '#dcab45', kind: 'cloth', out: 0.008 }], ['sleeve', { c: '#a8282c', trim: '#dcab45', kind: 'cloth', out: 0.012 }], BELT('#1d1a22')],
    gown: { c: '#a8282c', trim: '#dcab45', hem: 0.27, open: 0.055, wide: 0.9 } },
  farmer_overalls: { cloth: '#c04a38', kind: 'plaid', pants: '#4168a8', pieces: [['bib', { c: '#4168a8', trim: '#d0a860', kind: 'leather', out: 0.006 }], BELT('#4168a8')] },
  mage_robe: { cloth: '#5b3f9a', pants: '#2e2244', cloak: '#4a3580', pieces: [['chest', { c: '#5b3f9a', trim: '#d9b04f', kind: 'cloth', out: 0.005 }], ['sleeve', { c: '#5b3f9a', trim: '#d9b04f', kind: 'cloth', out: 0.01, flare: 0.034 }], BELT('#d9b04f')], gown: { c: '#5b3f9a', trim: '#d9b04f', hem: 0.1, open: 0, wide: 1 } },
  silkweave_robe: { cloth: '#d8aec4', pants: '#7a2a3c', cloak: '#a52a3e', pieces: [['chest', { c: '#d8aec4', trim: '#b8324a', kind: 'cloth', out: 0.005 }], ['sleeve', { c: '#d8aec4', trim: '#b8324a', kind: 'cloth', out: 0.01, flare: 0.04 }], BELT('#b8324a', '#e0b450')], gown: { c: '#d8aec4', trim: '#b8324a', hem: 0.08, open: 0.012, wide: 1.06 } },
};
// boots: colours the worn boots; pieces as above; wings: a pair at each ankle
export const FEET_LOOK = {
  swift_sandals: { boots: '#c08a4a' }, silk_slippers: { boots: '#e6b8d0' }, garden_clogs: { boots: '#5f8a3e' }, sea_boots: { boots: '#27506e' },
  windrunner_boots: { boots: '#4aa79c' }, shadow_treads: { boots: '#2c2838' },
  winged_boots: { boots: '#d8d2c4', wings: '#ffffff' }, hermes_sandals: { boots: '#d9ac48', wings: '#fff3cc' },
  iron_greaves: { boots: '#565c68', pieces: [['shin', { ...STEEL, trim: '#6e7684', out: 0.008 }]] },
  dragons_stride: { boots: '#5a1f1c', pieces: [['shin', { ...EMBER, c: '#7a241e', out: 0.009 }]] },
};
/** The colour a hood item gives the cloak it is the hood of. */
export const HOOD_LOOK = { rogue_hood: '#34323f' };

// ---- material: the source's own (lit as glbhero.js set it up), recoloured by its brightness and patterned
const FRAG = /* glsl */`
uniform vec3 uTint, uTrim, uGlow; uniform float uAmt, uTrimW; varying vec3 vB, vBN; varying float vE;
float oHash(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
float oNoise(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(oHash(i), oHash(i + vec3(1,0,0)), f.x), mix(oHash(i + vec3(0,1,0)), oHash(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(oHash(i + vec3(0,0,1)), oHash(i + vec3(1,0,1)), f.x), mix(oHash(i + vec3(0,1,1)), oHash(i + vec3(1,1,1)), f.x), f.y), f.z); }
`;
const PAINT = (kind, shell) => /* glsl */`
  float oLit = 0.0;
  { if (vE < 0.0) discard;
    vec2 oP = abs(vBN.y) > 0.7 ? vB.xz : abs(vBN.x) > 0.7 ? vB.zy : vB.xy; // the surface, laid flat
    float oFar = clamp(fwidth(oP.y) * 220.0, 0.0, 1.0), oL = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
    vec3 oC = uTint;
    ${shell ? '' : 'oC *= clamp(0.55 + oL * 4.5, 0.4, 1.5);'}
    ${{
      cloth: 'oC *= 0.93 + 0.1 * oNoise(vB * vec3(90.0, 260.0, 90.0));',
      plate: `oC *= 0.84 + 0.24 * oNoise(vB * 55.0);
        float oY = vB.y; if (abs(vB.x) < 0.15 && oY > 0.58) { // the breastplate: overlapping bands up to the ribs, a keel down the front
          float oT = fract((oY - 0.585) / 0.034); if (oY < 0.687) oC *= mix(0.5, 1.12, smoothstep(0.0, 0.16, oT)) * (1.0 - 0.18 * oT);
          else oC *= 1.0 - 0.35 * (1.0 - smoothstep(0.0, 0.004, abs(oY - 0.687)));
          if (vBN.z > 0.0 && oY > 0.687) oC *= 1.0 - 0.4 * (1.0 - smoothstep(0.0, 0.0035, abs(vB.x))); }
        else if (abs(vB.x) > 0.105 && oY > 0.7) { float oT = fract((abs(vB.x) - 0.112) / 0.029); oC *= mix(0.5, 1.1, smoothstep(0.0, 0.14, oT)); }`,
      leather: 'oC *= 0.78 + 0.34 * oNoise(vB * 120.0);',
      plaid: 'vec2 oS = smoothstep(0.42, 0.5, abs(fract(oP * 34.0) - 0.5)) + smoothstep(0.3, 0.32, abs(fract(oP * 17.0 + 0.25) - 0.5)) * 0.7; oC *= 1.12 - 0.36 * oS.x - 0.36 * oS.y;',
      mail: `vec2 oQ = oP * vec2(95.0, 120.0); vec2 oA = fract(oQ) - 0.5, oB = fract(oQ + 0.5) - 0.5;
        float oR = max(1.0 - smoothstep(0.0, 0.16, abs(length(oA) - 0.4)), 1.0 - smoothstep(0.0, 0.16, abs(length(oB) - 0.4))); oC *= mix(0.42 + 0.85 * oR, 0.82, oFar);`,
      rock: `float oN = oNoise(vB * 34.0) * 0.65 + oNoise(vB * 90.0) * 0.35; oC *= 0.6 + 0.75 * oN;
        float oK = abs(oNoise(vB * 17.0 + 3.0) - 0.5); oC *= smoothstep(0.0, 0.05, oK) * 0.7 + 0.3; oLit = 1.0 - smoothstep(0.004, 0.022, oK);`,
    }[kind]}
    ${shell ? `if (!gl_FrontFacing) oC *= 0.55; if (vE < uTrimW) { oC = uTrim * (0.8 + 0.24 * oNoise(vB * 80.0)); oLit = 0.0; }
    oC *= 1.0 - 0.45 * (1.0 - smoothstep(0.0, 0.0022, abs(vE - uTrimW)));
    ${kind === 'plate' ? 'oLit = (1.0 - smoothstep(0.0, 0.004, abs(vE - uTrimW - 0.005))) * 0.8;' : ''}
    ${kind === 'leather' ? 'if (abs(vE - uTrimW * 0.5) < 0.0011 && fract((oP.x + oP.y) * 90.0) > 0.4) oC = mix(uTrim * 2.2, vec3(0.8, 0.7, 0.5), 0.5);' : ''}` : ''}
    diffuseColor.rgb = mix(diffuseColor.rgb, oC, uAmt);
  }`;
function paint(src, { c, trim = c, kind = 'cloth', glow, amt = 1, trimW = 0.0075, top = 9 }, shell) {
  const m = src.clone(), k = shell || KIND[kind] !== undefined ? kind : 'cloth', fill = src.emissiveIntensity ?? 0.22;
  if (shell) { m.map = m.emissiveMap = m.normalMap = m.roughnessMap = m.metalnessMap = m.aoMap = null; m.color.set('#ffffff'); m.side = THREE.DoubleSide; }
  const metal = k === 'plate' ? 0.55 : k === 'mail' ? 0.3 : 0;
  m.onBeforeCompile = (s, r) => {
    src.onBeforeCompile(s, r);
    Object.assign(s.uniforms, { uTint: { value: new THREE.Color(c) }, uTrim: { value: new THREE.Color(trim) }, uGlow: { value: new THREE.Color(glow || '#000000') }, uAmt: { value: amt }, uTrimW: { value: trimW }, uTop: { value: top } });
    s.vertexShader = `${shell ? 'attribute float aEdge;' : 'uniform float uTop;'} varying vec3 vB, vBN; varying float vE;\n` + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      vB = position * ${(1 / m.userData.bodyH || 1).toFixed(5)}; vBN = normal; vE = ${shell ? 'aEdge' : 'uTop - vB.y'};`);
    s.fragmentShader = FRAG + s.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>\n${PAINT(k, shell)}`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance = diffuseColor.rgb * ${fill.toFixed(3)} + uGlow * oLit * 0.9;
        ${metal ? `{ vec3 oV = normalize(vViewPosition), oRf = reflect(-oV, normal); // no env map: a sky above, dark ground, a bright horizon
          float oSky = smoothstep(-0.25, 0.75, oRf.y), oHz = exp(-pow((oRf.y - 0.12) * 5.0, 2.0));
          totalEmissiveRadiance += diffuseColor.rgb * (oSky * 0.3 + oHz * 0.75) * ${metal.toFixed(2)}; diffuseColor.rgb *= ${(1 - metal * 0.55).toFixed(2)}; }` : ''}`);
  };
  m.customProgramCacheKey = () => `outfit-${k}-${shell ? 1 : 0}-${m.userData.bodyH}-${src.customProgramCacheKey()}`;
  return m;
}

// ---- shrink-wrap: a tube of points round a line through the body, each standing on the outermost
// surface there. (The clothes are sculpts full of loose folds; plates cut from them come out in rags.)
const NAME = (b) => b.name.replace(/^mixamorig:?/, '');
const WRAPS = new WeakMap(), SHAPES = new WeakMap(); // by the first source's geometry: copies of a hero share it, so each is made once
const cache = (map, o, key, make) => { const all = map.get(o.geometry) || map.set(o.geometry, {}).get(o.geometry); return key in all ? all[key] : (all[key] = make()); };
// from, to: the line's ends; front: which way angle 0 points; take(x, y, z, bone name): is this vertex part of it?
function wrap(sources, H, { from, to, front, take, calm = 0, close = false, U = 72, R = 24 }) {
  const Y = to.clone().sub(from), long = Y.length(), Z = front.clone(); Y.divideScalar(long);
  Z.addScaledVector(Y, -Z.dot(Y)).normalize();
  const X = new THREE.Vector3().crossVectors(Y, Z), rad = new Float32Array(U * (R + 1)).fill(-1), names = [], W = [], p = new THREE.Vector3(), q = [0, 0, 0].map(() => new THREE.Vector3());
  const hit = (v, put) => {
    p.copy(v).sub(from); const t = p.dot(Y) / long; if (t < -0.03 || t > 1.03) return;
    const x = p.dot(X), z = p.dot(Z), r = hypot(x, z), u = ((Math.round(Math.atan2(x, z) / (2 * Math.PI) * U) % U) + U) % U, i = Math.min(R, max(0, Math.round(t * R))) * U + u;
    if (r > rad[i]) { rad[i] = r; W[i] = put; }
  };
  for (const o of sources) {
    const g = o.geometry, pos = g.attributes.position, { skinIndex: si, skinWeight: sw } = g.attributes, idx = g.index.array, bn = o.skeleton.bones.map(NAME), ok = new Uint8Array(pos.count), own = new Array(pos.count);
    for (let i = 0; i < pos.count; i++) {
      let b = 0, w = -1; for (let k = 0; k < 4; k++) if (sw.getComponent(i, k) > w) { w = sw.getComponent(i, k); b = si.getComponent(i, k); }
      ok[i] = !/^cape/.test(bn[b]) && take(pos.getX(i) / H, pos.getY(i) / H, pos.getZ(i) / H, bn[b]) ? 1 : 0;
      if (ok[i]) own[i] = [0, 1, 2, 3].map((k) => [bn[si.getComponent(i, k)], sw.getComponent(i, k)]).filter(([n, x]) => x > 0 && !/^cape/.test(n));
    }
    for (let i = 0; i < idx.length; i += 3) {
      const t = [idx[i], idx[i + 1], idx[i + 2]]; if (!(ok[t[0]] && ok[t[1]] && ok[t[2]])) continue;
      t.forEach((j, k) => q[k].fromBufferAttribute(pos, j));
      const n = Math.min(12, Math.ceil(max(q[0].distanceTo(q[1]), q[1].distanceTo(q[2]), q[2].distanceTo(q[0])) / H / 0.006)); // big triangles are sampled inside too
      for (let a = 0; a <= n; a++) for (let b = 0; b <= n - a; b++) { const c = n - a - b; hit(new THREE.Vector3().addScaledVector(q[0], a / n).addScaledVector(q[1], b / n).addScaledVector(q[2], c / n), own[t[a >= b && a >= c ? 0 : b >= c ? 1 : 2]]); }
    }
  }
  const N = rad.length, at = (r, u) => Math.min(R, max(0, r)) * U + ((u + U) % U), seen = rad.filter((r) => r >= 0).length;
  if (seen < N * 0.25) return null;
  for (let left = N - seen, k = 0; left > 0 && k < 200; k++) { // holes take their neighbours' average
    const fill = [];
    for (let r = 0; r <= R; r++) for (let u = 0; u < U; u++) { const i = at(r, u); if (rad[i] >= 0) continue; const nb = [at(r, u - 1), at(r, u + 1), at(r - 1, u), at(r + 1, u)].filter((j) => rad[j] >= 0); if (nb.length) fill.push([i, nb.reduce((s, j) => s + rad[j], 0) / nb.length, W[nb[0]]]); }
    fill.forEach(([i, r, w]) => { rad[i] = r; W[i] = w; left--; });
  }
  // bone weights, softened so neighbouring points move together
  W.forEach((w) => w.forEach(([n]) => { if (!names.includes(n)) names.push(n); }));
  let D = W.map((w) => { const a = new Float32Array(names.length); w.forEach(([n, x]) => { a[names.indexOf(n)] += x; }); return a; });
  const blur = (get, make) => { const out = new Array(N); for (let r = 0; r <= R; r++) for (let u = 0; u < U; u++) out[at(r, u)] = make([[r, u, 4], [r, u - 1, 2], [r, u + 1, 2], [r - 1, u, 2], [r + 1, u, 2]].map(([a, b, k]) => [get[at(a, b)], k / 12])); return out; };
  for (let k = 0; k < 4; k++) D = blur(D, (l) => { const a = new Float32Array(names.length); for (const [v, x] of l) for (let i = 0; i < a.length; i++) a[i] += v[i] * x; return a; });
  // what the arms carry stays at the shoulders: lower down it is a stray weight of the sculpt's, and would tear off as the arm drops
  if (calm) for (let r = 0; r <= R; r++) if ((from.y + Y.y * long * r / R) / H < calm) for (let u = 0; u < U; u++) { const a = D[at(r, u)]; let lost = 0, k = names.indexOf('Spine1'); names.forEach((n, i) => { if (/Arm|Shoulder/.test(n)) { lost += a[i]; a[i] = 0; } }); if (k < 0) { k = names.push('Spine1') - 1; } if (lost) { const b = new Float32Array(names.length); b.set(a.subarray(0, Math.min(a.length, names.length))); b[k] += lost; D[at(r, u)] = b; } }
  // spikes (a holster, a loose strap) don't pull the plate out with them
  if (!close) for (let r = 0; r <= R; r++) { const line = Array.from({ length: U }, (_, u) => rad[at(r, u)]); for (let u = 0; u < U; u++) { let m = 0; for (let k = -6; k <= 6; k++) m += line[(u + k + U) % U] / 13; rad[at(r, u)] = Math.min(line[u], m * 1.22); } }
  // hard: bridges the folds; soft: follows them
  const soften = (n) => { let r = Array.from(rad); for (let k = 0; k < n; k++) r = blur(r, (l) => l.reduce((s, [v, x]) => s + v * x, 0)).map((v, i) => max(v, rad[i])); for (let k = 0; k < 3; k++) r = blur(r, (l) => l.reduce((s, [v, x]) => s + v * x, 0)); return r; };
  if (close) { const cap = (r) => r.map((v, i) => { const t = Math.floor(i / U) / R; return v * Math.sqrt(max(0, 1 - Math.pow(max(0, (t - 0.84) / 0.16), 3))); }); return { U, R, long, from, X, Y, Z, names, D, at, soft: cap(soften(10)), hard: cap(soften(24)) }; } // rounds off to a point
  return { U, R, long, from, X, Y, Z, names, D, at, soft: soften(3), hard: soften(24) };
}
// A wrap's points inside a zone, as a skinned sheet for the skeleton of `o`
function sheet(w, o, H, zc, inside, { out, flare = 0, kind }) {
  const { U, R, D, names } = w, bn = o.skeleton.bones.map(NAME), rad = kind === 'cloth' || kind === 'mail' ? w.soft : w.hard, pos = [], edge = [], si = [], sw = [], idx = [], p = new THREE.Vector3(), d = new THREE.Vector3();
  for (let r = 0; r <= R; r++) for (let u = 0; u <= U; u++) {
    const i = w.at(r, u), a = (u / U) * 2 * Math.PI, t = r / R;
    d.copy(w.X).multiplyScalar(Math.sin(a)).addScaledVector(w.Z, Math.cos(a));
    p.copy(w.from).addScaledVector(w.Y, t * w.long).addScaledVector(d, rad[i]);
    const e = inside(p.x / H, p.y / H, p.z / H - zc, d.dot(w.Z) * rad[i] / H), lift = Math.min(1, max(0, e / 0.012));
    let push = out * (0.45 + 0.55 * lift);
    if (flare) push += flare * Math.pow(t, 1.8) * (d.y < 0 ? 1 - d.y : 0.6); // a wide sleeve hangs from the arm
    if (kind === 'rock') push += Math.sin(p.x / H * 95) * Math.sin(p.y / H * 80 + 1) * Math.sin(p.z / H * 85) * 0.007 * lift;
    p.addScaledVector(d, push * H);
    pos.push(p.x, p.y, p.z); edge.push(e);
    const top = Array.from(D[i], (x, k) => [bn.indexOf(names[k]), x]).filter(([b]) => b >= 0).sort((a, b) => b[1] - a[1]).slice(0, 4), sum = top.reduce((s, x) => s + x[1], 0) || 1;
    for (let k = 0; k < 4; k++) { si.push(top[k] ? top[k][0] : 0); sw.push(top[k] ? top[k][1] / sum : 0); }
  }
  for (let r = 0; r < R; r++) for (let u = 0; u < U; u++) { const i = r * (U + 1) + u, j = i + U + 1; if (max(edge[i], edge[i + 1], edge[j], edge[j + 1]) > 0) idx.push(i, i + 1, j, i + 1, j + 1, j); }
  return idx.length ? skinned(pos, edge, si, sw, idx, U + 1) : null;
}
function skinned(pos, edge, si, sw, idx, row) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('aEdge', new THREE.Float32BufferAttribute(edge, 1));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4));
  g.setIndex(idx); g.computeVertexNormals();
  const n = g.attributes.normal, a = new THREE.Vector3(), b = new THREE.Vector3(); // one smooth normal where the tube closes
  for (let i = 0; i < n.count; i += row) { const j = i + row - 1; a.fromBufferAttribute(n, i).add(b.fromBufferAttribute(n, j)).normalize(); n.setXYZ(i, a.x, a.y, a.z); n.setXYZ(j, a.x, a.y, a.z); }
  return g;
}
// ---- a skirt that starts from the wrapped waist and is carried by the thighs and shins
function gown(o, H, zc, waist, { hem, open, wide, slim }) {
  const bn = o.skeleton.bones.map(NAME), bone = (n) => max(0, bn.indexOf(n)), { U } = waist, TOP = 0.6, R = 22, pos = [], edge = [], si = [], sw = [], idx = [];
  const row = Math.round((TOP * H - waist.from.y) / waist.long * waist.R);
  for (let r = 0; r <= R; r++) for (let u = 0; u <= U; u++) {
    const t = r / R, y = TOP + (hem - TOP) * t, a = (u / U) * Math.PI * 2, len = (TOP - y) / 0.5, base = waist.hard[waist.at(row, u)] / H + 0.006;
    const round = base + (0.112 - base) * Math.min(1, len * 2), rad = (round + 0.082 * wide * Math.pow(len, 0.7)) * (1 + 0.06 * Math.min(1, t * 1.6) * Math.cos(a * 14));
    const x = Math.sin(a) * rad * (1 + (slim ? -0.12 : 0.1) * len), z = Math.cos(a) * rad;
    pos.push(x * H, y * H, (z + zc) * H);
    edge.push(min(y - hem, open && z > 0 ? abs(x) - open * (0.5 + 0.7 * t) : 1));
    const leg = Math.min(1, len * 1.7) * 0.86, left = THREE.MathUtils.smoothstep(x, -0.11, 0.11), low = THREE.MathUtils.smoothstep(0.34 - y, 0, 0.2) * 0.62, shin = leg * low * abs(left - 0.5) * 2;
    si.push(bone('Hips'), bone('LeftUpLeg'), bone('RightUpLeg'), bone(left > 0.5 ? 'LeftLeg' : 'RightLeg'));
    sw.push(1 - leg, (leg - shin) * left, (leg - shin) * (1 - left), shin);
    if (r < R && u < U) { const i = r * (U + 1) + u, j = i + U + 1; idx.push(i, j, i + 1, i + 1, j, j + 1); }
  }
  return skinned(pos, edge, si, sw, idx, U + 1);
}
function wings(model, c) {
  model.updateMatrixWorld(true);
  const feather = new THREE.SphereGeometry(1, 10, 6), mat = new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: 0.3, roughness: 0.8 });
  for (const [n, side] of [['Left', 1], ['Right', -1]]) {
    const b = model.getObjectByName(`mixamorig${n}Foot`) || model.getObjectByName(`mixamorig:${n}Foot`);
    if (!b) continue;
    const g = new THREE.Group(), p = b.getWorldPosition(new THREE.Vector3());
    for (let i = 0; i < 4; i++) { const f = new THREE.Mesh(feather, mat); f.position.set(side * (0.062 + 0.006 * i), 0.035 + 0.026 * i, -0.045 - 0.012 * i); f.scale.set(0.007, 0.016, 0.055 + 0.011 * i); f.rotation.x = 0.35 + 0.16 * i; f.rotation.y = -side * 0.35; g.add(f); }
    new THREE.Matrix4().makeTranslation(p.x, p.y, p.z).premultiply(b.matrixWorld.clone().invert()).decompose(g.position, g.quaternion, g.scale);
    b.add(g);
  }
}

/** Puts the look of the equipped body, feet and hood items on a GLB hero. model still in its bind pose;
    skins: its body meshes. Worn clothes are found by name (tunic, pants, boots, cape, hood, cowl). */
export function dressOutfit({ model, skins, eq }) {
  const body = BODY_LOOK[eq.body], feet = FEET_LOOK[eq.feet], cloak = HOOD_LOOK[eq.head] || (body && body.cloak);
  if (!body && !feet && !cloak && eq.head !== 'chain_coif') return;
  const box = new THREE.Box3(), worn = { tunic: [], pants: [], boots: [], cloak: [] };
  for (const o of skins) { o.geometry.computeBoundingBox(); box.union(o.geometry.boundingBox); }
  const H = box.max.y;
  model.traverse((o) => { if (!o.isSkinnedMesh || skins.includes(o)) return; const m = /^(tunic|pants|boots)/.exec(o.name); if (m) worn[m[1]].push(o); else if (/^(cape|hood|cowl)/.test(o.name)) worn.cloak.push(o); });
  // the middle of the body, front to back, at the hips
  const hips = (skins[0].skeleton.bones.findIndex((b) => /Hips$/.test(b.name))), zc = hips < 0 ? 0 : new THREE.Matrix4().copy(skins[0].skeleton.boneInverses[hips]).invert().elements[14] / H;
  const colour = (list, look) => { for (const o of list) { const one = (m) => { m.userData.bodyH = H; return paint(m, look, false); }; o.material = Array.isArray(o.material) ? o.material.map(one) : one(o.material); } };
  const add = (from, geo, look) => {
    const src = [].concat(from.material)[0]; src.userData.bodyH = H;
    const m = new THREE.SkinnedMesh(geo, paint(src, look, true));
    m.name = 'outfit'; m.frustumCulled = false; m.receiveShadow = from.receiveShadow;
    from.parent.add(m); m.position.copy(from.position); m.quaternion.copy(from.quaternion); m.scale.copy(from.scale);
    m.bind(from.skeleton, from.bindMatrix);
    return m;
  };
  // where the joints are in the bind pose
  const holder = skins.find((o) => o.skeleton.bones.some((b) => /LeftLeg$/.test(b.name)) && o.skeleton.bones.some((b) => /LeftHand$/.test(b.name))) || skins[0], bn = holder.skeleton.bones.map(NAME);
  const joint = (n) => { const i = bn.indexOf(n); return i < 0 ? null : new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().copy(holder.skeleton.boneInverses[i]).invert()); };
  const V = (x, y, z) => new THREE.Vector3(x, y, z), tag = [...worn.tunic, ...worn.pants, ...worn.boots].map((o) => o.name).join();
  const all = [...skins, ...worn.tunic, ...worn.pants, ...worn.boots];
  const torso = () => cache(WRAPS, holder, `torso ${tag}`, () => wrap(all, H, { from: V(0, 0.5 * H, zc * H), to: V(0, 0.87 * H, zc * H), front: V(0, 0, 1), U: 96, R: 40, calm: 0.72, take: (x, y, z, b) => abs(x) < 0.15 && !/(Hand|ForeArm|Head\w*)$/.test(b) }));
  const head = () => cache(WRAPS, holder, `head ${tag}`, () => wrap(all, H, { from: V(0, 0.825 * H, zc * H), to: V(0, 1.012 * H, zc * H), front: V(0, 0, 1), U: 64, R: 36, close: true, take: (x, y, z, b) => abs(x) < (y < 0.87 ? 0.062 : 0.11) && !/(Hand|Arm)$/.test(b) }));
  const limb = (kind, side) => cache(WRAPS, holder, `${kind} ${side} ${tag}`, () => {
    const s = side === 'Left' ? 1 : -1;
    if (kind === 'arm') { const a = joint(`${side}Arm`), h = joint(`${side}Hand`); return a && h && wrap(all, H, { from: a.clone().lerp(h, -0.06), to: h, front: V(0, 0, 1), U: 40, R: 44, take: (x, y, z, b) => x * s > 0.08 && /(Arm|Shoulder|Hand|Spine\d?)$/.test(b) }); }
    const a = joint(`${side}UpLeg`), f = joint(`${side}Foot`); return a && f && wrap(all.filter((o) => !worn.tunic.includes(o)), H, { from: a, to: f, front: V(0, 0, 1), U: 40, R: 44, take: (x, y, z, b) => x * s > -0.004 && y < 0.56 && /(Leg|Foot|Hips)$/.test(b) });
  });
  const bare = body && !worn.tunic.length && (body.cloth || body.shirt);
  const pieces = [...(bare ? [['shirt', { c: bare, trim: '#' + new THREE.Color(bare).multiplyScalar(0.6).getHexString(), kind: body.kind || 'cloth', out: 0.003 }]] : []), ...((body && body.pieces) || []), ...((feet && feet.pieces) || []), ...(eq.head === 'chain_coif' ? [['coif', { c: '#8c96a4', trim: '#5f6876', kind: 'mail', out: 0.009 }]] : [])]
    .map(([zone, p]) => [zone, !worn.cloak.length ? p : zone === 'shoulder' ? { ...p, out: 0.003 } : zone === 'sleeve' ? { ...p, out: p.out / 2 } : /^(chest|vest|coat)$/.test(zone) ? { ...p, front: true } : p]); // slim enough to go under a cloak, which covers the back
  for (const [zone, p] of pieces) for (const side of LIMB[zone] ? ['Left', 'Right'] : ['']) {
    const w = side ? limb(LIMB[zone], side) : zone === 'coif' ? head() : torso();
    const geo = w && cache(SHAPES, holder, [tag, zone, side, p.out, p.flare, p.kind, p.front].join(), () => sheet(w, holder, H, zc, p.front ? (x, y, z, f) => min(ZONE[zone](x, y, z, f), z + 0.01) : ZONE[zone], p));
    if (geo) add(holder, geo, p);
  }
  const skirt = body && body.gown && (worn.cloak.length ? { ...body.gown, wide: body.gown.wide * 0.3, slim: true } : body.gown); // hangs straighter under a cloak
  if (skirt && torso()) add(holder, cache(SHAPES, holder, ['gown', tag, skirt.hem, skirt.open, skirt.wide].join(), () => gown(holder, H, zc, torso(), skirt)), { ...skirt, kind: 'cloth', trimW: 0.012 }).castShadow = true;
  if (body && body.cloth) colour(worn.tunic, { c: body.cloth, kind: body.kind || 'cloth' });
  if (body && body.pants) colour(worn.pants, { c: body.pants, kind: 'cloth', top: worn.tunic.length ? 0.5 : 9 });
  if (feet && feet.boots) colour(worn.boots, { c: feet.boots, kind: 'leather', amt: 0.85 });
  if (cloak) colour(worn.cloak, { c: cloak, kind: 'cloth', amt: 0.88 });
  if (feet && feet.wings) wings(model, feet.wings);
}
