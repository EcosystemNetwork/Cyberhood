/* ============================================================================
   Hats, eye gear, shields, off-hand items and pets on the GLB heroes (glbhero.js), drawn with the
   toon hero's own shapes (hero3d.js) and fitted to whichever body is wearing them.

   The toon shapes are built for a round head of radius HEAD and a small hand, so
   the head is measured (hair and all) and the hat scaled to it; a shield is strapped
   to the forearm, anything else is held in the hand. Call it with the hero posed on
   idle's first frame: everything is measured in that pose, then rides its bone.
   ============================================================================ */
import * as THREE from 'three';
import { heroToon as toon, buildHeadgear, buildOffhand, isOffhand, buildParrot, makePet, HATS, SHIELDS } from './hero3d.js';

const HEAD = 0.29, TOP = 0.325; // the toon head with its hair: half its width, and how far its crown is above its middle
const SHIELD_SIZE = 1.15;

/** Is this worn on a GLB hero's head instead of the cloak's raised hood? (Hoods come as cloth gear; the coif is made by glboutfit.js.) */
export const isHat = (id) => HATS.includes(id) || id === 'chain_coif';

// geometry -> where the hat goes, in the head bone's frame: every copy of a body shares its geometry
const HEAD_FIT = new WeakMap();
function headFit(root, head, bodies) {
  const key = bodies[0].geometry;
  if (HEAD_FIT.has(key)) return HEAD_FIT.get(key);
  const inv = root.matrixWorld.clone().invert(), v = new THREE.Vector3(), box = new THREE.Box3();
  for (const o of bodies) {
    const { position: pos, skinIndex: si, skinWeight: sw } = o.geometry.attributes, h = o.skeleton.bones.indexOf(head);
    o.skeleton.update();
    for (let i = 0; i < pos.count; i++) {
      let w = 0;
      for (let k = 0; k < 4; k++) if (si.getComponent(i, k) === h) w += sw.getComponent(i, k);
      if (w < 0.6) continue;
      o.applyBoneTransform(i, v.fromBufferAttribute(pos, i));
      box.expandByPoint(v.applyMatrix4(o.matrixWorld).applyMatrix4(inv));
    }
  }
  if (box.isEmpty()) return null;
  const c = box.getCenter(new THREE.Vector3()), s = Math.max(box.max.x - box.min.x, (box.max.z - box.min.z) * 0.9) / 2 / HEAD;
  const m = new THREE.Matrix4().compose(new THREE.Vector3(c.x, box.max.y - TOP * s, c.z + 0.05 * s), new THREE.Quaternion(), new THREE.Vector3(s, s, s));
  m.premultiply(root.matrixWorld).premultiply(head.matrixWorld.clone().invert());
  HEAD_FIT.set(key, m);
  return m;
}
// How far the cloth worn over an arm reaches from `p` along `dir` (hero frame), within r of that line:
// a shield goes outside a cloak, not under it.
function clothReach(cloth, inv, p, dir, r) {
  const v = new THREE.Vector3();
  let far = 0;
  for (const o of cloth) {
    if (!o.visible) continue;
    o.skeleton.update();
    const pos = o.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      o.applyBoneTransform(i, v.fromBufferAttribute(pos, i));
      v.applyMatrix4(o.matrixWorld).applyMatrix4(inv).sub(p);
      const t = v.dot(dir);
      if (t > far && v.lengthSq() - t * t < r * r) far = t;
    }
  }
  return Math.min(far, 0.3);
}
// ---- eye gear, built in half eye-distances round the middle of the eyes: x to the hero's left, z out of
// the face. h: the head there ({ w: half its width, back: how far behind the eyes it ends })
const shine = (c, ei = 1) => toon(c, { emissive: c, ei }), GOLD = '#e0b450';
const EYES = {
  round_specs(g, h) { rims(g, h, '#c8a040', '#bfe6ff', 0.2); },
  bloom_shades(g, h) {
    rims(g, h, '#7a4a2a', '#4a2a1c', 0.8);
    for (const x of [-1, 1]) for (let i = 0; i < 10; i++) { const a = (i / 10) * 2 * Math.PI; bit(g, new THREE.SphereGeometry(1, 8, 6), toon('#ffc93a'), [x + Math.cos(a) * 0.86, Math.sin(a) * 0.86, 0.1], [0.27, 0.15, 0.07]).rotation.z = a; }
  },
  shadow_visor(g, h) {
    const band = (r, t, m) => { const o = bit(g, new THREE.CylinderGeometry(1, 1, t, 32, 1, true, -1.25, 2.5), m, [0, 0, 0.5 - h.w * 1.02], [h.w * r, 1, h.w * r]); return o; };
    band(1.1, 1.25, toon('#1a1830', { side: THREE.DoubleSide })); band(1.12, 0.2, shine('#4ae8ff', 1.6));
  },
  mystic_monocle(g) {
    bit(g, new THREE.TorusGeometry(0.8, 0.1, 8, 28), toon(GOLD), [1, 0, 0.35]); bit(g, new THREE.CircleGeometry(0.78, 24), toon('#c8a0ff', { opacity: 0.35, emissive: '#8a5aff', ei: 0.5 }), [1, 0, 0.35]);
    const c = new THREE.CatmullRomCurve3([[1.75, -0.2, 0.3], [2.1, -1.8, -0.2], [2.4, -3.4, -1.4]].map((p) => new THREE.Vector3(...p))); bit(g, new THREE.TubeGeometry(c, 10, 0.05, 5), toon(GOLD), [0, 0, 0]);
  },
  dragons_gaze(g, h) {
    for (const x of [-1, 1]) { bit(g, new THREE.SphereGeometry(1, 14, 10), toon('#5a1512'), [x * 1.05, 0.05, 0.05], [0.95, 0.55, 0.3]).rotation.z = x * 0.28; bit(g, new THREE.SphereGeometry(1, 14, 10), shine('#ff8a1e', 2), [x * 1.05, 0.05, 0.2], [0.68, 0.32, 0.22]).rotation.z = x * 0.28; bit(g, new THREE.SphereGeometry(1, 8, 8), toon('#1a0806'), [x * 1.05, 0.05, 0.37], [0.09, 0.3, 0.08]); }
    bit(g, new THREE.BoxGeometry(0.7, 0.2, 0.2), toon('#5a1512'), [0, 0, 0.2]); strap(g, h, '#5a1512', 0.1);
  },
  eyepatch(g, h) { bit(g, new THREE.SphereGeometry(1, 18, 12), toon('#1a1620'), [1, -0.05, 0], [0.92, 0.85, 0.42]); strap(g, h, '#26232e', 0.1, 0.16); },
  sun_goggles(g, h) {
    for (const x of [-1, 1]) { bit(g, new THREE.CylinderGeometry(0.92, 0.98, 0.7, 24), toon('#8a5f22'), [x, 0, 0.1]).rotation.x = Math.PI / 2; bit(g, new THREE.CylinderGeometry(0.72, 0.72, 0.1, 24), shine('#f0a030', 0.7), [x, 0, 0.45]).rotation.x = Math.PI / 2; }
    strap(g, h, '#6b4a2e', 0.2);
  },
};
function bit(g, geo, mat, p, s) { const m = new THREE.Mesh(geo, mat); m.position.set(...p); if (s) m.scale.set(...s); g.add(m); return m; }
function rims(g, h, c, lens, opacity) {
  for (const x of [-1, 1]) {
    bit(g, new THREE.TorusGeometry(0.8, 0.075, 8, 28), toon(c), [x, 0, 0.35]); bit(g, new THREE.CircleGeometry(0.78, 24), toon(lens, { opacity }), [x, 0, 0.34]);
    bit(g, new THREE.BoxGeometry(0.1, 0.1, h.w + 0.6), toon(c), [x * (h.w + 1.75) / 2, 0.15, 0.2 - h.w / 2]).rotation.y = x * -Math.atan((h.w - 1.7) / (h.w + 0.6)); // the arms, back to the ears
  }
  bit(g, new THREE.BoxGeometry(0.42, 0.09, 0.09), toon(c), [0, 0.15, 0.4]);
}
function strap(g, h, c, thick, lean = 0) {
  const o = bit(g, new THREE.TorusGeometry(1, 0.035, 6, 48), toon(c), [0, 0.1, -h.back / 2 + 0.05], [h.w * 1.04, h.back / 2 + 0.12, thick / 0.035]);
  o.rotation.set(Math.PI / 2, lean, 0);
}
export const EYEWEAR = Object.keys(EYES);
// The eyes' place in the bind pose, as a part of the body's height, on each kind of body: one skin (human) or many pieces (rogue)
const EYE_AT = (bodies) => (bodies.length > 1 ? { y: 0.929, x: 0.021 } : { y: 0.9385, x: 0.0205 });
function addEyewear(id, head, bodies) {
  const own = bodies.filter((o) => o.skeleton.bones.includes(head)), box = new THREE.Box3(), v = new THREE.Vector3();
  for (const o of bodies) { o.geometry.computeBoundingBox(); box.union(o.geometry.boundingBox); }
  const H = box.max.y, at = EYE_AT(bodies), h = new THREE.Box3(); let front = -Infinity, mid = 0;
  for (const o of own) {
    const { position: pos, skinIndex: si, skinWeight: sw } = o.geometry.attributes, b = o.skeleton.bones.indexOf(head);
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i); if (Math.abs(v.y / H - at.y) > 0.014) continue;
      let w = 0; for (let k = 0; k < 4; k++) if (si.getComponent(i, k) === b) w += sw.getComponent(i, k);
      if (w < 0.6) continue;
      h.expandByPoint(v); if (Math.abs(Math.abs(v.x / H) - at.x) < 0.009) front = Math.max(front, v.z);
    }
  }
  if (h.isEmpty() || !Number.isFinite(front)) return;
  mid = (h.min.x + h.max.x) / 2; const e = at.x * H;
  const inv = own[0].skeleton.boneInverses[own[0].skeleton.bones.indexOf(head)];
  EYES[id](mount(head, new THREE.Matrix4().compose(v.set(mid, at.y * H, front), new THREE.Quaternion(), new THREE.Vector3(e, e, e)).premultiply(inv)), { w: (h.max.x - h.min.x) / 2 / e, back: (front - h.min.z) / e });
}
const mount = (bone, m) => { const g = new THREE.Group(); m.decompose(g.position, g.quaternion, g.scale); bone.add(g); return g; };

/** Adds the hat and off-hand items in `eq`. Returns { hat, pet }: the hat's group, and a pet to move with followPet(), or null. */
export function addExtras({ root, bone, bodies, cloth, eq }) {
  root.updateMatrixWorld(true);
  let hat = null;
  const head = bone('Head');
  if (head && HATS.includes(eq.head)) {
    const m = headFit(root, head, bodies);
    if (m) buildHeadgear(eq.head, hat = mount(head, m));
  }
  if (head && EYES[eq.eyes]) addEyewear(eq.eyes, head, bodies);
  const inv = root.matrixWorld.clone().invert(), at = (b) => b.getWorldPosition(new THREE.Vector3()).applyMatrix4(inv);
  for (const [slot, name, side] of [['rhand', 'Right', -1], ['lhand', 'Left', 1]]) {
    const hand = bone(`${name}Hand`), fore = bone(`${name}ForeArm`), id = eq[slot], shield = SHIELDS.includes(id);
    if (!hand || !fore) continue;
    const h = at(hand), up = at(fore).sub(h).normalize(), on = shield ? fore : hand; // up: along the arm, wrist to elbow
    if (!shield && !isOffhand(id)) continue;
    const M = new THREE.Matrix4();
    if (shield) { // +x (the shield's face) out to the side, its height along the arm
      const x = new THREE.Vector3(side, 0, 0.25);
      x.sub(up.clone().multiplyScalar(x.dot(up))).normalize();
      M.makeBasis(x, up, new THREE.Vector3().crossVectors(x, up)).scale(new THREE.Vector3(SHIELD_SIZE, SHIELD_SIZE, SHIELD_SIZE));
      const p = at(fore).lerp(h, 0.62), out = clothReach(cloth, inv, p, x, 0.2);
      M.setPosition(p.addScaledVector(x, out ? out - 0.07 : 0));
    } else {
      const dir = new THREE.Vector3(side * 0.5, 0, 1).normalize(), out = clothReach(cloth, inv, h, dir, 0.1);
      M.makeTranslation(h.x + dir.x * (out && out + 0.04), h.y - 0.05, h.z + dir.z * (out && out + 0.04));
    }
    M.premultiply(root.matrixWorld).premultiply(on.matrixWorld.clone().invert());
    const g = mount(on, M);
    buildOffhand(id, g);
  }
  let pet = null;
  if (eq.pet === 'parrot') { // on the left shoulder, on top of whatever is worn there
    const chest = bone('Spine2') || bone('Spine1'), p = at(bone('LeftArm')), // rides the chest: the arm swings
      up = clothReach([...cloth, ...bodies], inv, p, new THREE.Vector3(0, 1, 0), 0.05);
    const M = new THREE.Matrix4().makeTranslation(p.x, p.y + up, p.z).premultiply(root.matrixWorld).premultiply(chest.matrixWorld.clone().invert());
    buildParrot(mount(chest, M));
  } else if (eq.pet) pet = makePet(eq.pet);
  return { hat, pet };
}
