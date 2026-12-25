"""Backdrop mountains and foothills for the Three.js world, built in Blender.

Replaces the six-sided cone peaks of the day sky ring (game/world3d "backdrop") with
sculpted massifs: a ridged-noise mountain with side summits and gullies, snow that sits
on the high, gentle faces only, slate rock with strata, and green skirts at the foot.
The foothills are low lumpy domes mottled with forest.

Every mesh is unit size: radius 1 at the base, height 1, origin at the centre of the
base. The game scales each instance to the old peak's footprint and height and merges
them all into one flat-shaded mesh, so the backdrop stays one draw call.

Colour is per face (low-poly facets) with ambient occlusion baked on top, stored as
linear vertex colours (COLOR_0).

    blender -b -P tools/blender/mountains.py -- game/assets3d/mountains.glb

Meshes in the file: peak_0 .. peak_3, hill_0 .. hill_2.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

OUT = Path(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "mountains.glb").resolve()


def lin(h):
    """#rrggbb (sRGB, as on screen) -> linear rgb, which is what glTF vertex colours hold."""
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return np.array([f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)])


def mix(a, b, t):
    t = min(1.0, max(0.0, t))
    return a * (1 - t) + b * t


ROCK = [lin("#6a7f9a"), lin("#7f98b4"), lin("#8aa3bd"), lin("#5d7090")]
ROCK_DARK = lin("#46566e")
SNOW = lin("#eef4fb")
SNOW_SHADE = lin("#c9d8ea")
SKIRT = [lin("#4f8a5c"), lin("#5a9466"), lin("#3f7650")]
HILL = [lin("#4f8a5c"), lin("#5a9466"), lin("#62996a"), lin("#6fa56e")]
FOREST = [lin("#2f6a46"), lin("#386f4a"), lin("#2a5e40")]


def disk(rings, segs):
    """A polar grid: a centre vertex and `rings` rings of `segs` vertices out to radius 1,
    so the silhouette at the base is round rather than square."""
    bm = bmesh.new()
    centre = bm.verts.new((0, 0, 0))
    grid = []
    for i in range(1, rings + 1):
        r = i / rings
        row = []
        for j in range(segs):
            a = j / segs * math.tau + (i % 2) * math.pi / segs  # stagger rings: triangles, not slivers
            row.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, 0)))
        grid.append(row)
    for j in range(segs):
        bm.faces.new((centre, grid[0][j], grid[0][(j + 1) % segs]))
    for i in range(rings - 1):
        a, b = grid[i], grid[i + 1]
        for j in range(segs):
            bm.faces.new((a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def peak_height(x, y, seed, summits):
    """Height (0 at the rim, about 1 at the top) of a ridged mountain."""
    r = math.hypot(x, y)
    a = math.atan2(y, x)
    p = Vector((x * 1.7 + seed * 13.1, y * 1.7 - seed * 7.3, seed * 3.7))
    # domain warp so ridges wander instead of running straight out from the top
    w = noise.noise_vector(p * 0.8)
    q = p + w * 0.45
    ridge = noise.ridged_multi_fractal(q * 1.6, 1.0, 2.1, 5, 1.0, 2.0)  # ~0 .. 2.5
    ridge = min(1.0, ridge / 2.2)
    # spurs: a handful of ridges running down from the top, with gullies cut between them
    spurs = 5 + seed % 3
    wob = noise.noise(Vector((r * 2.2 + seed, seed * 0.7, 0))) * 0.9
    spur = abs(math.cos((a + wob + seed) * spurs / 2))  # 1 on a spur, 0 in a gully
    gully = (1 - spur) ** 2.2 * min(1.0, r * 2.4) * (1 - r)
    body = max(0.0, 1 - r) ** 1.15
    h = body * (0.55 + 0.45 * ridge) - gully * 0.34
    for sx, sy, sr, sh in summits:  # side summits: shoulders and a second top
        d = math.hypot(x - sx, y - sy) / sr
        h = max(h, sh * max(0.0, 1 - d) ** 1.4 * (0.75 + 0.4 * ridge))
    h += (noise.noise(p * 3.1) * 0.04) * body  # rough rock
    rim = max(0.0, (r - 0.86) / 0.14)  # bury the rim so it sits in the ground
    return max(h, 0.0) * (1 - rim) - 0.06 * rim


def hill_height(x, y, seed):
    r = math.hypot(x, y)
    p = Vector((x * 1.3 + seed * 5.3, y * 1.3 + seed * 2.9, seed))
    body = max(0.0, 1 - r * r) ** 0.9
    lump = noise.fractal(p, 1.0, 2.0, 4) * 0.22 + noise.noise(p * 4.0) * 0.05
    rim = max(0.0, (r - 0.88) / 0.12)
    return max(0.0, body * (0.82 + lump)) * (1 - rim) - 0.05 * rim


def face_colour_peak(c, n, seed, top):
    """Rock by default; snow on high faces that are not too steep; green skirts at the foot."""
    h = c.z / top
    k = noise.noise(Vector((c.x * 4 + seed, c.y * 4, c.z * 4)))  # -1..1
    steep = 1 - n.z  # 0 flat .. 1 vertical
    band = math.sin(c.z * 26 + k * 2.5)  # strata
    rock = ROCK[int((noise.noise(Vector((c.x * 2.3, c.y * 2.3, seed))) * 0.5 + 0.5) * 3.999)]
    col = mix(rock, ROCK_DARK, 0.28 if band > 0.55 else 0.0)
    col = mix(col, ROCK_DARK, steep * 0.35)  # cliffs read darker
    snowline = 0.46 + k * 0.1 + steep * 0.28
    if h > snowline and n.z > 0.32:
        col = mix(SNOW, SNOW_SHADE, steep * 1.4 + max(0, -k) * 0.3)
    elif h < 0.16 + k * 0.06 and n.z > 0.45:
        col = SKIRT[int((k * 0.5 + 0.5) * 2.999)]
    elif h < 0.24 + k * 0.05:
        col = mix(col, SKIRT[1], 0.35)
    return col


def face_colour_hill(c, n, seed):
    k = noise.noise(Vector((c.x * 3 + seed, c.y * 3, seed * 0.5)))
    f = noise.noise(Vector((c.x * 6.5, c.y * 6.5 + seed, 2.0)))
    col = HILL[int((k * 0.5 + 0.5) * 3.999)]
    if f > 0.12:  # forest patches
        col = FOREST[int((f * 3) % 3)]
    return mix(col, FOREST[2], (1 - n.z) * 0.6)


def build(name, height_fn, colour_fn, rings, segs, ratio, seed):
    bm = disk(rings, segs)
    for v in bm.verts:
        v.co.z = height_fn(v.co.x, v.co.y)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # collapse to an irregular low-poly mesh: big facets on the flanks, detail kept on ridges
    dec = obj.modifiers.new("dec", "DECIMATE")
    dec.ratio = ratio
    bpy.ops.object.modifier_apply(modifier="dec")
    # normalise: base radius 1, height 1, origin on the base centre
    zs = [v.co.z for v in me.vertices]
    top = max(zs)
    for v in me.vertices:
        v.co.z /= top

    me.update()
    cols = np.zeros((len(me.loops), 4))
    for poly in me.polygons:
        c = colour_fn(poly.center, poly.normal)
        for li in poly.loop_indices:
            cols[li, :3] = c
            cols[li, 3] = 1
    return obj, cols


def bake_ao(obj, cols):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.render.bake.target = "VERTEX_COLORS"
    scene.world = scene.world or bpy.data.worlds.new("w")
    obj.data.materials.clear()
    obj.data.materials.append(bpy.data.materials.new(obj.name + "_mat"))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    a = obj.data.color_attributes.new("ao", "FLOAT_COLOR", "CORNER")
    obj.data.color_attributes.active_color = a
    scene.world.light_settings.distance = 0.35
    bpy.ops.object.bake(type="AO")
    ao = np.array([c.color[0] for c in obj.data.color_attributes["ao"].data])
    obj.data.color_attributes.remove(obj.data.color_attributes["ao"])
    out = obj.data.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    shade = 0.55 + 0.45 * ao
    for i, c in enumerate(out.data):
        c.color = (cols[i, 0] * shade[i], cols[i, 1] * shade[i], cols[i, 2] * shade[i], 1.0)
    obj.data.color_attributes.active_color = out
    obj.data.color_attributes.render_color_index = 0


bpy.ops.wm.read_factory_settings(use_empty=True)
objs = []
PEAKS = [  # seed, side summits (x, y, radius, height)
    (1, [(0.38, 0.12, 0.42, 0.62), (-0.3, -0.28, 0.35, 0.48)]),
    (2, [(-0.42, 0.2, 0.4, 0.7)]),
    (3, [(0.3, -0.35, 0.38, 0.55), (-0.35, 0.3, 0.3, 0.42), (0.5, 0.4, 0.25, 0.3)]),
    (4, []),
]
for i, (seed, summits) in enumerate(PEAKS):
    random.seed(seed)
    tops = {}

    def hf(x, y, s=seed, sm=summits):
        return peak_height(x, y, s, sm)

    obj, cols = build(f"peak_{i}", hf, lambda c, n, s=seed: face_colour_peak(c, n, s, 1.0), 34, 72, 0.22, seed)
    bake_ao(obj, cols)
    objs.append(obj)
for i in range(3):
    seed = 20 + i
    obj, cols = build(f"hill_{i}", lambda x, y, s=seed: hill_height(x, y, s), lambda c, n, s=seed: face_colour_hill(c, n, s), 16, 40, 0.35, seed)
    bake_ao(obj, cols)
    objs.append(obj)

# lay them out in a row so the file opens readably in Blender; the game reads each mesh alone
for i, o in enumerate(objs):
    o.location.x = i * 2.5
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", use_selection=True, export_yup=True,
                          export_apply=True, export_vertex_color="ACTIVE", export_normals=False)
for o in objs:
    print(f"{o.name}: {len(o.data.polygons)} faces")
print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")
