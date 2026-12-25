/* ============================================================================
   The Blender-built town and props (tools/blender/town.py and props.py).

   Two kinds of model, two ways to draw them:
   - Town buildings: a .glb each, with a baked texture and a far version, like
     the cottages. TOWN_KINDS says which file a placed object uses.
   - Props: one .glb of vertex-coloured shapes. The game merges copies into its
     static batch (one mesh per material per map chunk), so a hundred lamps cost
     no extra draw calls.

   Anything that fails to load is simply missing here, and the game falls back
   to the shapes it builds from code.
   ============================================================================ */

// file -> its footprint in tiles, how high its name sign floats, and the box (width, height, depth,
// centre x, in tiles) that keeps the camera and fireballs from passing through; open stalls have none
import { CITY_KINDS } from './capital.js';

export const TOWN_KINDS = {
  ...CITY_KINDS, // Highcrown's walls, castle, shops and terraces
  tavern: { w: 5, h: 3, sign: 6.5, solid: [4.3, 4.6, 2.6, 0] },
  smithy: { w: 6, h: 4, sign: 4.9, solid: [3.2, 3.4, 3.3, -1.05] },
  barn: { w: 6, h: 4, sign: 4.9, solid: [5.3, 3.4, 3.3, 0] },
  hall: { w: 9, h: 6, sign: 9.4, solid: [8.2, 5.4, 4.6, 0] },
  lighthouse: { w: 2, h: 2, sign: 7.4, solid: [1.2, 6, 1.2, 0] },
  stall_fruit: { w: 5, h: 3, sign: 4.0 },
  stall_potion: { w: 5, h: 3, sign: 4.0 },
  stall_seed: { w: 5, h: 3, sign: 4.0 },
  stall_yard: { w: 5, h: 3, sign: 4.0 },
};

/** Which town model a placed object uses, or null. Shops pick their stall by name. */
export function townKind(key, name = '') {
  if (key in CITY_KINDS) return key;
  if (key === 'armoury') return 'smithy';
  if (key === 'shop') return /potion/i.test(name) ? 'stall_potion' : /seed/i.test(name) ? 'stall_seed' : /yard/i.test(name) ? 'stall_yard' : 'stall_fruit';
  return key === 'tavern' || key === 'barn' || key === 'hall' || key === 'lighthouse' ? key : null;
}

/** Scale (x, z) that fits a model to a w x h footprint, never squashing it more than 25% out of shape. */
export function fitScale(kind, w, h) {
  let sx = w / TOWN_KINDS[kind].w, sz = h / TOWN_KINDS[kind].h;
  sx = Math.min(sx, sz * 1.25);
  sz = Math.min(sz, sx * 1.25);
  return [sx, sz];
}

/** Loads the named town buildings: { kind: { near, far, glow } }. */
export async function loadTown(loader, kinds, dir = '/game/assets3d/') {
  const out = {};
  await Promise.all([...new Set(kinds)].map(async (k) => {
    try {
      const { scene } = await loader.loadAsync(`${dir}${k}.glb`);
      const near = scene.getObjectByName(k);
      if (near?.isMesh) out[k] = { near, far: scene.getObjectByName(`${k}_lod`), glow: scene.getObjectByName(`${k}_glow`), mat: null };
    } catch (e) { console.warn(`${k}.glb`, e); }
  }));
  return out;
}

/**
 * Loads the props: { name: [{ kind, geo }] }, kind being the batch material (toon, glow, gem).
 * The geometry matches what the batch merges: not indexed, with position, normal, uv and colour.
 */
export async function loadProps(THREE, loader, url = '/game/assets3d/props.glb') {
  const out = {};
  try {
    const { scene } = await loader.loadAsync(url);
    scene.updateMatrixWorld(true);
    scene.traverse((o) => {
      if (!o.isMesh) return;
      const [name, kind = 'toon'] = o.name.split('__');
      const src = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry, n = src.attributes.position.count, geo = new THREE.BufferGeometry();
      const copy = (from, size) => { const a = new Float32Array(n * size); for (let i = 0; i < n; i++) for (let c = 0; c < size; c++) a[i * size + c] = from.getComponent(i, c); return new THREE.BufferAttribute(a, size); };
      geo.setAttribute('position', copy(src.attributes.position, 3));
      geo.setAttribute('normal', copy(src.attributes.normal, 3));
      geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(n * 2), 2));
      geo.setAttribute('color', copy(src.attributes.color, 3));
      (out[name] ||= []).push({ kind, geo: geo.applyMatrix4(o.matrixWorld) });
    });
  } catch (e) { console.warn('props.glb', e); }
  return out;
}
