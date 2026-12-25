// The Blender-built town and props: every model the game asks for is on disk, holds the meshes the
// game looks up, and stays inside its triangle budget.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TOWN_KINDS, townKind, fitScale } from '../game/world3d/models3d.js';

const glb = (name) => {
  const raw = readFileSync(new URL(`../game/assets3d/${name}.glb`, import.meta.url));
  const gj = JSON.parse(raw.subarray(20, 20 + raw.readUInt32LE(12)));
  return new Map(gj.nodes.filter((n) => n.mesh !== undefined).map((n) => [n.name,
    gj.meshes[n.mesh].primitives.reduce((t, p) => t + gj.accessors[p.indices].count / 3, 0)]));
};

test('placed objects map to their town models', () => {
  assert.equal(townKind('armoury', 'The Armoury'), 'smithy');
  assert.equal(townKind('shop', 'Potion Shop'), 'stall_potion');
  assert.equal(townKind('shop', 'Seed Shop'), 'stall_seed');
  assert.equal(townKind('shop', "Builder's Yard"), 'stall_yard');
  assert.equal(townKind('shop', 'Fruit Stall'), 'stall_fruit');
  assert.equal(townKind('tavern'), 'tavern');
  assert.equal(townKind('barrel'), null);
});

test('models are never squashed more than 25% out of shape', () => {
  for (const [w, h] of [[4, 2], [5, 3], [4, 3], [9, 2]]) {
    const [sx, sz] = fitScale('tavern', w, h);
    assert.ok(sx / sz <= 1.2501 && sz / sx <= 1.2501 && sx <= w / 5 + 1e-9 && sz <= h / 3 + 1e-9);
  }
});

for (const kind of Object.keys(TOWN_KINDS)) test(`${kind}.glb has near and far meshes in budget`, () => {
  const m = glb(kind);
  assert.ok(m.get(kind) > 0 && m.get(kind) <= 16000, `${m.get(kind)} triangles`);
  // the castle's flat stonework tears when thinned that far (tools/blender/castle.py), so its far meshes may keep more
  const castle = ['city_wall', 'wall_tower', 'gatehouse', 'castle_keep', 'castle_tower', 'barracks'].includes(kind);
  assert.ok(m.get(`${kind}_lod`) <= m.get(kind) * (castle ? 0.6 : 0.3), `${m.get(`${kind}_lod`)} far triangles`);
});

test('props.glb holds every prop, small ones cheap', () => {
  const m = glb('props');
  for (const k of ['barrel', 'crate', 'palm', 'bush', 'streetlamp', 'fountain', 'well', 'bench', 'planter', 'banner', 'fence_bay', 'fence_post', 'gate_pillar', 'plot_sign',
    'cave_entrance', 'pirate_ship', 'sloop', 'rowboat', 'altar', 'clubhouse', 'scarecrow', 'craft_table', 'shelf', 'fireplace', 'bed', 'table', 'minecart', 'node_gold', 'beam'])
    assert.ok(m.has(k), k);
  for (const k of ['streetlamp', 'fence_bay']) assert.ok(m.get(k) <= 500, `${k}: ${m.get(k)}`); // drawn by the hundred
});
