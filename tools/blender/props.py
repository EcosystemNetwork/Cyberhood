"""Street, harbour, farm, room and mine props, built in Blender for the Three.js world.

These replace the shapes game/world3d builds from boxes and spheres (BUILD, TOWN_BUILD, PROPS,
BUILD_MODELS). One .glb holds them all; the game merges each placed copy into its static batch, so
they cost no textures and no extra draw calls. Colour is per vertex with ambient occlusion baked in.

    blender -b -P tools/blender/props.py -- game/assets3d/props.glb            all of them
    blender -b -P tools/blender/props.py -- <out>.glb --sheet <image.png>      plus a contact sheet
    ... --only crop_corn,windmill                                             only some of them

A prop is up to three meshes, one per batch material in the game: <name> (toon shaded), <name>__glow
(unlit) and <name>__gem (faceted, faintly emissive). The frame is the code-built shapes': origin on
the ground at the footprint's centre, 1 unit = 1 tile, front -Y here (+Z in Three.js).
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, str(Path(__file__).resolve().parent))
import town  # noqa: E402  (the shared shapes; builds nothing on import)
from town import extrude, join, lathe, mesh, moved, paint  # noqa: E402

ARGV = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(ARGV[0]).resolve()
SHEET = Path(ARGV[ARGV.index("--sheet") + 1]).resolve() if "--sheet" in ARGV else None
PARTS = town.PARTS
PI = math.pi


# ------------------------------------------------------------------ colour and shapes

def C(color, kind="solid"):
    """A colour as the callable the shape helpers take. kind: solid, flat (faceted), glow, gem."""
    def make():
        name = f"{kind}{color}"
        m = bpy.data.materials.get(name)
        if not m:
            m = bpy.data.materials.new(name)
            m["hex"], m["kind"] = color, kind
        return m
    return make


WOOD, DARK, PALE, BEAM = C("#a56b3e"), C("#6a4426"), C("#c99560"), C("#5a3a22")
IRON, STEEL, GOLD = C("#383a42"), C("#a3adb8"), C("#e0b048")
STONE, STONE_D, STONE_L = C("#a29d92"), C("#857f75"), C("#bbb6aa")
LEAF, LEAF_D, LEAF_L = C("#4fae3e"), C("#3c9436"), C("#69c24e")
ROPE, WHITE, CANVAS = C("#d3b27c"), C("#f4efe4"), C("#f2ead8")
WATER = C("#5a9ae0")
FLAME, FLAME_IN = C("#ff8a2a", "glow"), C("#ffe08a", "glow")


def b(size, loc, col, bevel=0.015, rot=(0, 0, 0)):
    return town.box(size, loc, col, bevel, rot, 1)


def ball(r, loc, col, scale=(1, 1, 1), n=10):
    prof = [(r * math.sin(PI * j / (n // 2 + 1)) + 0.0005, -r * math.cos(PI * j / (n // 2 + 1))) for j in range(n // 2 + 2)]
    o = lathe(prof, (0, 0, 0), col, n)
    o.matrix_world = Matrix.Translation(loc) @ Matrix.Diagonal((*scale, 1))
    return o


def rod(p, q, r, col, n=6, r2=None):
    """A round bar from p to q, r2 its far-end radius."""
    p, q = Vector(p), Vector(q)
    o = lathe([(r, 0), (r2 or r, (q - p).length)], (0, 0, 0), col, n)
    o.matrix_world = Matrix.Translation(p) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o


def ring(R, r, loc, col, n=14, k=6, rot=(0, 0, 0)):
    vs = [((R + r * math.cos(v)) * math.cos(u), (R + r * math.cos(v)) * math.sin(u), r * math.sin(v))
          for u in (2 * PI * i / n for i in range(n)) for v in (2 * PI * j / k for j in range(k))]
    fs = [(i * k + j, (i + 1) % n * k + j, (i + 1) % n * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(n) for j in range(k)]
    return mesh("ring", vs, fs, col, loc, rot)


def rock(size, loc, col, seed=0, sub=2):
    """A weathered stone: a noisy, faceted ball flattened where it meets the ground."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1)
    o = bpy.context.object
    for v in o.data.vertices:
        n = noise.noise(v.co * 1.3 + Vector((seed * 7.1, seed * 3.3, 0)))
        v.co *= 1 + 0.42 * n
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    o.location = loc
    for v in o.data.vertices:
        v.co.z = max(v.co.z, -loc[2] - 0.02)
    o.data.materials.append(col())
    PARTS.append(o)
    return o


def shard(h, r, loc, col, tilt=(0, 0), turn=0.0):
    """A six-sided crystal: a waisted prism with an off-centre point."""
    n = 6
    rings = [(r * 0.72, 0), (r, h * 0.3), (r * 0.86, h * 0.74)]
    vs = [(q * math.cos(2 * PI * i / n), q * math.sin(2 * PI * i / n), z) for q, z in rings for i in range(n)] + [(r * 0.14, r * 0.08, h)]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(2) for i in range(n)]
    fs += [(2 * n + i, 2 * n + (i + 1) % n, 3 * n) for i in range(n)] + [tuple(range(n))]
    o = mesh("shard", vs, fs, col)
    o.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Rotation(turn, 4, "Z")
    return o


def flame(loc, h):
    x, y, z = loc
    lathe([(h * 0.2, 0), (h * 0.3, h * 0.25), (h * 0.17, h * 0.62), (0.004, h)], loc, FLAME, 7)
    lathe([(h * 0.1, 0), (h * 0.16, h * 0.18), (h * 0.08, h * 0.42), (0.003, h * 0.66)], (x, y - h * 0.16, z), FLAME_IN, 6)


def cask(loc=(0, 0, 0), r=0.32, h=0.84, lid=True):
    x, y, z = loc
    staves = (WOOD, C("#99623a"), C("#b07544"))
    n, prof = 12, [(0.82, 0), (0.95, 0.22), (1, 0.5), (0.95, 0.78), (0.82, 1)]
    for i in range(n):  # a stave each, so the tones alternate
        a0, a1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        vs = [(x + r * k * math.cos(a), y + r * k * math.sin(a), z + h * t) for k, t in prof for a in (a0, a1)] + [(x, y, z), (x, y, z + h * 0.96)]
        fs = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(4)] + [(0, 1, 10), (9, 8, 11)]
        me = bpy.data.meshes.new("stave")
        me.from_pydata(vs, [], fs)
        o = bpy.data.objects.new("stave", me)
        bpy.context.collection.objects.link(o)
        me.materials.append(staves[i * 5 % 3]())
        PARTS.append(o)
    for t, k in ((0.13, 0.905), (0.87, 0.905), (0.36, 0.985), (0.64, 0.985)):
        lathe([(r * k + 0.012, z + h * t - 0.025), (r * k + 0.012, z + h * t + 0.025)], (x, y, 0), IRON, n)
    if lid:
        lathe([(r * 0.78, 0), (r * 0.78, 0.015)], (x, y, z + h * 0.965), DARK, n)


# ------------------------------------------------------------------ the props

def barrel():
    cask()


def crate():
    s, h = 0.74, 0.7
    b((s - 0.08, s - 0.08, h - 0.06), (0, 0, h / 2), DARK, 0)
    for k in range(4):
        with moved((0, 0, 0), k * PI / 2):
            for i in range(4):
                b((s - 0.06, 0.05, 0.145), (0, -s / 2 + 0.03, 0.095 + i * 0.17), PALE if (i + k) % 2 else WOOD, 0.01)
            for sx in (-1, 1):
                b((0.09, 0.07, h), (sx * (s / 2 - 0.045), -s / 2 + 0.015, h / 2), DARK, 0.012)
            b((0.08, 0.04, 0.78), (0, -s / 2 - 0.005, h / 2), DARK, 0.008, rot=(0, 0.79, 0))
    for i in range(4):
        b((s, 0.165, 0.05), (0, -s / 2 + 0.095 + i * 0.183, h + 0.01), WOOD if i % 2 else PALE, 0.01)


def sack():
    cloth, tie = C("#d8ba84"), C("#8a5a32")
    lathe([(0.2, 0), (0.33, 0.06), (0.36, 0.2), (0.3, 0.38), (0.14, 0.5), (0.09, 0.54), (0.15, 0.62), (0.12, 0.64)], (0, 0, 0), cloth, 12)
    ring(0.1, 0.022, (0, 0, 0.54), tie, 10, 5)
    lathe([(0.17, 0), (0.27, 0.05), (0.28, 0.16), (0.2, 0.27), (0.08, 0.32), (0.11, 0.38)], (0.26, -0.2, 0), C("#cba970"), 10)


def cannon():
    for sx in (-1, 1):  # carriage cheeks, stepped to the rear, on four trucks
        extrude([(-0.62, 0.14), (0.6, 0.14), (0.6, 0.52), (0.1, 0.56), (-0.12, 0.42), (-0.36, 0.42), (-0.4, 0.3), (-0.62, 0.3)], 0.09, (sx * 0.24, 0, 0), WOOD, rot=(0, 0, -PI / 2), bevel=0.012)
        for y in (-0.42, 0.42):
            lathe([(0.15, -0.045), (0.16, 0), (0.15, 0.045)], (sx * 0.35, y, 0.16), DARK, 12, rot=(0, PI / 2, 0))
            lathe([(0.05, -0.06), (0.05, 0.06)], (sx * 0.36, y, 0.16), IRON, 8, rot=(0, PI / 2, 0))
    b((0.42, 1.0, 0.08), (0, 0, 0.24), DARK)
    tube = [(0.03, -0.72), (0.09, -0.7), (0.05, -0.62), (0.17, -0.55), (0.21, -0.48), (0.21, -0.36), (0.19, -0.34), (0.18, 0.0), (0.2, 0.02), (0.2, 0.08), (0.165, 0.1), (0.14, 0.66), (0.19, 0.74), (0.19, 0.82), (0.1, 0.84), (0.095, 0.6)]
    lathe(tube, (0, 0.02, 0.6), IRON, 14, rot=(PI / 2 - 0.12, 0, 0))
    lathe([(0.045, -0.33), (0.045, 0.33)], (0, -0.08, 0.6), IRON, 8, rot=(0, PI / 2, 0))
    for x, y, z in ((0.62, 0.25, 0.1), (0.62, 0.05, 0.1), (0.78, 0.15, 0.1), (0.67, 0.15, 0.26)):
        ball(0.1, (x, y, z), IRON, n=10)


def rope_coil():
    for i, R in enumerate((0.32, 0.31, 0.29, 0.26)):
        ring(R, 0.052, (0.01 * i, 0.012 * (i % 2), 0.05 + i * 0.085), ROPE if i % 2 else C("#c4a26c"), 16, 6)
    rod((0.3, -0.05, 0.05), (0.55, -0.32, 0.04), 0.045, ROPE)


def anchor():
    with moved((0, 0, 0)):
        rod((0, 0.1, 0.12), (0, -0.02, 0.95), 0.05, IRON, 8, 0.04)
        b((0.62, 0.08, 0.09), (0, 0, 0.8), WOOD, 0.02)
        ring(0.1, 0.025, (0, -0.03, 1.04), IRON, 12, 6, rot=(PI / 2, 0, 0))
        pts = [(0.42 * math.sin(a), 0.1, 0.5 - 0.42 * math.cos(a)) for a in (-1.25 + 2.5 * i / 8 for i in range(9))]
        for p, q in zip(pts, pts[1:]):
            rod(p, q, 0.05, IRON, 7)
        for s in (-1, 1):
            extrude([(-0.1, -0.08), (0.1, -0.08), (0.0, 0.16)], 0.05, (s * 0.41, 0.1, 0.42), IRON, rot=(0, -s * 0.5, 0), bevel=0.01)
    for i in range(6):  # a few links of chain on the ground
        ring(0.055, 0.017, (0.12 + i * 0.085, -0.2 - 0.05 * math.sin(i), 0.04), STEEL, 8, 5, rot=(PI / 2 * (i % 2), 0, 0.3))


def chest():
    w, d, h = 0.84, 0.54, 0.34
    b((w, d, h), (0, 0, h / 2 + 0.02), WOOD, 0.02)
    lid = [(-d / 2, 0), (-d / 2, 0.06), (-d * 0.36, 0.17), (0, 0.22), (d * 0.36, 0.17), (d / 2, 0.06), (d / 2, 0)]
    extrude(lid, w, (0, 0, h + 0.03), C("#965f35"), rot=(0, 0, PI / 2), bevel=0.01)
    band = [(-d / 2 - 0.015, -0.37), (-d / 2 - 0.015, 0.065), (-d * 0.36 - 0.01, 0.185), (0, 0.237), (d * 0.36 + 0.01, 0.185), (d / 2 + 0.015, 0.065), (d / 2 + 0.015, -0.37)]
    for x in (-w / 2 + 0.05, 0, w / 2 - 0.05):
        extrude(band, 0.07, (x, 0, h + 0.03), GOLD, rot=(0, 0, PI / 2))
    b((w + 0.02, d + 0.02, 0.035), (0, 0, h + 0.03), GOLD, 0.008)
    b((0.15, 0.05, 0.17), (0, -d / 2 - 0.025, h), GOLD, 0.02)
    b((0.035, 0.02, 0.07), (0, -d / 2 - 0.052, h - 0.01), C("#ffe56a", "glow"), 0)


def bollard():
    lathe([(0.2, 0), (0.2, 0.05), (0.14, 0.08), (0.12, 0.32), (0.17, 0.42), (0.2, 0.5), (0.16, 0.58), (0.05, 0.6)], (0, 0, 0), IRON, 12)
    for i in range(3):
        ring(0.15, 0.03, (0, 0, 0.13 + i * 0.055), ROPE, 12, 5, rot=(0.04 * (i - 1), 0, 0))


def buoy():
    lathe([(0.1, -0.25), (0.3, -0.12), (0.36, 0.02), (0.33, 0.12)], (0, 0, 0), C("#e23c46"), 14)
    lathe([(0.33, 0.12), (0.28, 0.24)], (0, 0, 0), WHITE, 14)
    lathe([(0.28, 0.24), (0.12, 0.34)], (0, 0, 0), C("#e23c46"), 14)
    for i in range(4):
        a = PI / 4 + i * PI / 2
        rod((0.2 * math.cos(a), 0.2 * math.sin(a), 0.26), (0.05 * math.cos(a), 0.05 * math.sin(a), 0.7), 0.014, IRON, 5)
    lathe([(0.1, 0.52), (0.1, 0.54)], (0, 0, 0), IRON, 10)
    ball(0.075, (0, 0, 0.76), C("#ffe56a", "glow"), n=8)


def palm():
    x, z, prev = 0.0, 0.0, None
    for i in range(9):  # ringed trunk, leaning
        r = 0.2 - i * 0.011
        nx, nz = 0.012 * (i + 1) ** 1.9, (i + 1) * 0.405
        o = lathe([(r * 0.86, 0), (r, math.hypot(nx - x, nz - z) + 0.03)], (0, 0, 0), C("#b98858") if i % 2 else C("#a87849"), 8)
        o.matrix_world = Matrix.Translation((x, 0, z)) @ (Vector((nx - x, 0, nz - z))).to_track_quat("Z", "Y").to_matrix().to_4x4()
        x, z = nx, nz
    for i in range(9):  # arching fronds, creased down the middle
        a, L, up = 2 * PI * i / 9 + 0.2 * (i % 2), 1.5 + 0.2 * (i % 3), 0.42 if i % 2 else 0.16
        prof = [(L * t, up * math.sin(PI * min(1, t * 1.25)) - 0.95 * t ** 2.2, 0.27 * math.sin(PI * (0.12 + 0.86 * t))) for t in (j / 6 for j in range(7))]
        vs = []
        for d, hh, w in prof:
            vs += [(d, -w, hh - w * 0.45), (d, 0, hh), (d, w, hh - w * 0.45), (d, 0, hh - 0.035)]
        fs = []
        for j in range(6):
            p, q = 4 * j, 4 * j + 4
            fs += [(p, q, q + 1, p + 1), (p + 1, q + 1, q + 2, p + 2), (p + 2, q + 2, q + 3, p + 3), (p + 3, q + 3, q, p)]
        o = mesh("frond", vs, fs + [(0, 1, 2, 3), (24, 27, 26, 25)], C(("#45b844", "#37a53b", "#5ac44c")[i % 3], "flat"))
        o.matrix_world = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(a, 4, "Z")
    for a in (0.4, 2.3, 4.6):
        ball(0.12, (x + 0.16 * math.cos(a), 0.16 * math.sin(a), z - 0.1), C("#6a3f26"), n=8)


def bush():
    random.seed(4)
    for x, y, z, r, c in ((0, 0, 0.28, 0.38, LEAF), (0.26, -0.1, 0.26, 0.28, LEAF_L), (-0.27, -0.08, 0.24, 0.28, LEAF_D), (0.05, 0.24, 0.27, 0.28, LEAF_D), (0.02, -0.12, 0.47, 0.25, LEAF_L), (-0.16, 0.1, 0.45, 0.22, LEAF)):
        o = rock((r, r, r * 0.86), (x, y, z), c, random.random() * 9)
        o.data.materials[0] = c()
    for i in range(9):
        a, h = i * 2.4, 0.25 + (i % 3) * 0.13
        ball(0.032, (0.36 * math.cos(a) * (1.05 - h * 0.6), 0.34 * math.sin(a) * (1.05 - h * 0.6), h + 0.04), C("#e8485a"), n=6)


def _stump(h):
    n = 11
    prof = lambda i, t: (0.27 + 0.13 * (1 - t) ** 3) * (1 + 0.09 * math.cos(3 * i * 2 * PI / n + 1) * (1.4 - t))
    vs = [(prof(i, t) * math.cos(2 * PI * i / n), prof(i, t) * math.sin(2 * PI * i / n), h * t) for t in (0, 0.25, 0.6, 1) for i in range(n)]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(3) for i in range(n)] + [tuple(range(3 * n, 4 * n))]
    mesh("stump", vs, fs + [tuple(range(n))], C("#80502f"))
    for r, z, c in ((0.245, 0.0, "#e3bd84"), (0.17, 0.006, "#cfa268"), (0.12, 0.012, "#e3bd84"), (0.05, 0.018, "#cfa268")):
        lathe([(r, h - 0.01), (r * 0.98, h + 0.012 + z)], (0, 0, 0), C(c), n)
    for a in (0.6, 2.5, 4.4):
        rod((0.24 * math.cos(a), 0.24 * math.sin(a), 0.1), (0.52 * math.cos(a), 0.52 * math.sin(a), 0.0), 0.075, C("#734628"), 6, 0.025)


def stump_tall():
    _stump(0.68)
    for i, (z, a) in enumerate(((0.3, -1.2), (0.42, -0.9), (0.24, -0.75))):  # shelf mushrooms
        ball(0.09, (0.3 * math.cos(a), 0.3 * math.sin(a), z), C("#e8a04a"), (1, 1, 0.4), n=8)


def stump_short():
    _stump(0.34)
    rod((0.05, -0.03, 0.4), (0.3, -0.24, 0.8), 0.022, WOOD)  # an axe left in it
    extrude([(-0.12, -0.05), (0.06, -0.035), (0.06, 0.035), (-0.12, 0.08)], 0.035, (0.05, -0.03, 0.4), STEEL, rot=(0, 0.5, 0.7))


def log():
    lathe([(0.3, -0.9), (0.33, -0.86), (0.31, 0), (0.34, 0.86), (0.31, 0.9)], (0, 0, 0.31), C("#80502f"), 11, rot=(0, PI / 2, 0))
    for s in (-1, 1):
        for r, k in ((0.27, 0.905), (0.18, 0.912), (0.09, 0.919)):
            lathe([(r, 0), (r, 0.012)], (s * k, 0, 0.31), C("#e3bd84" if r != 0.18 else "#cfa268"), 11, rot=(0, PI / 2, 0))
    rod((0.35, 0, 0.5), (0.48, -0.12, 0.82), 0.07, C("#80502f"), 6, 0.045)
    for x, z in ((-0.4, 0.62), (-0.25, 0.63), (0.1, 0.62)):
        ball(0.13, (x, 0.02, z - 0.02), LEAF, (1.3, 1, 0.35), n=8)


def boulder():
    rock((0.5, 0.45, 0.4), (0, 0, 0.24), C("#a19c93", "flat"), 1)
    rock((0.24, 0.22, 0.2), (0.36, -0.24, 0.1), C("#8a857c", "flat"), 2)
    rock((0.13, 0.12, 0.1), (-0.36, -0.3, 0.05), C("#96918a", "flat"), 3, 1)
    ball(0.2, (-0.05, 0.02, 0.56), LEAF, (1.25, 1.1, 0.3), n=8)


def signpost():
    b((0.12, 0.12, 1.3), (0, 0, 0.65), BEAM, 0.02)
    lathe([(0.1, 0), (0.01, 0.12)], (0, 0, 1.3), BEAM, 4, rot=(0, 0, PI / 4))
    extrude([(-0.45, -0.18), (0.36, -0.18), (0.52, 0), (0.36, 0.18), (-0.45, 0.18)], 0.06, (0, -0.08, 1.05), PALE, bevel=0.015)
    for x in (-0.03, 0.03):
        ball(0.018, (x * 2, -0.12, 1.05), IRON, n=6)
    for x, y in ((0.1, -0.08), (-0.12, 0.05)):
        rock((0.11, 0.1, 0.08), (x, y, 0.04), C("#96918a", "flat"), x * 9, 1)


def fence_bay():
    """One tile of fence along X: the left post and the two rails to the next one."""
    b((0.13, 0.13, 0.92), (-0.5, 0, 0.46), C("#7f5232"), 0.018)
    lathe([(0.1, 0), (0.012, 0.09)], (-0.5, 0, 0.92), C("#7f5232"), 4, rot=(0, 0, PI / 4))
    for i, z in enumerate((0.34, 0.68)):
        b((1.02, 0.055, 0.115), (0, -0.05, z), C("#b57b4b") if i else C("#a87043"), 0.016, rot=(0, 0.012 * (1 if i else -1), 0))


def fence_post():
    b((0.13, 0.13, 0.92), (0, 0, 0.46), C("#7f5232"), 0.018)
    lathe([(0.1, 0), (0.012, 0.09)], (0, 0, 0.92), C("#7f5232"), 4, rot=(0, 0, PI / 4))


def gate_pillar():
    random.seed(2)
    for i in range(5):  # coursed stone
        s = 0.36 - (0.0 if i else -0.06)
        b((s, s, 0.225), (0, 0, 0.115 + i * 0.23), (STONE, STONE_D, STONE_L)[i % 3], 0.025)
    b((0.46, 0.46, 0.08), (0, 0, 1.19), STONE_D, 0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b((0.03, 0.03, 0.24), (sx * 0.09, sy * 0.09, 1.34), IRON, 0)
    b((0.13, 0.13, 0.18), (0, 0, 1.33), C("#ffe08a", "glow"), 0)
    lathe([(0.18, 0), (0.02, 0.14)], (0, 0, 1.45), IRON, 4, rot=(0, 0, PI / 4))


def plot_sign():
    for s in (-1, 1):
        b((0.09, 0.09, 1.7), (s * 0.66, 0.02, 0.85), BEAM, 0.015)
        lathe([(0.075, 0), (0.01, 0.08)], (s * 0.66, 0.02, 1.7), BEAM, 4, rot=(0, 0, PI / 4))
    for i in range(3):
        b((1.5, 0.07, 0.2), (0, -0.05, 1.14 + i * 0.205), (WOOD, C("#b37a49"), WOOD)[i], 0.016)
    b((1.26, 0.03, 0.44), (0, -0.09, 1.345), C("#ecd3a0"), 0.01)


# ------------------------------------------------------------------ town

def streetlamp():
    lathe([(0.19, 0), (0.19, 0.07), (0.13, 0.12), (0.12, 0.3), (0.075, 0.38), (0.05, 0.5), (0.045, 2.2), (0.08, 2.24), (0.04, 2.3), (0.05, 2.4)], (0, 0, 0), IRON, 8)
    b((0.5, 0.035, 0.035), (0, 0, 2.12), IRON, 0)
    for s in (-1, 1):
        ball(0.04, (s * 0.25, 0, 2.12), GOLD, n=6)
    lathe([(0.1, 0), (0.17, 0.05)], (0, 0, 2.4), IRON, 4, rot=(0, 0, PI / 4))
    lathe([(0.12, 0), (0.18, 0.34)], (0, 0, 2.46), C("#ffe08a", "glow"), 4, rot=(0, 0, PI / 4))
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod((sx * 0.09, sy * 0.09, 2.44), (sx * 0.135, sy * 0.135, 2.81), 0.014, IRON, 4)
    lathe([(0.27, 0), (0.25, 0.04), (0.08, 0.2), (0.05, 0.27)], (0, 0, 2.8), IRON, 4, rot=(0, 0, PI / 4))
    ball(0.045, (0, 0, 3.1), GOLD, n=6)


def fountain():
    n = 16
    lathe([(1.5, 0), (1.5, 0.12), (1.4, 0.16), (1.38, 0.44), (1.5, 0.5), (1.5, 0.6), (1.26, 0.6), (1.24, 0.3)], (0, 0, 0), STONE, n)
    for i in range(8):  # dressed piers round the basin
        a = (i + 0.5) / 8 * 2 * PI
        b((0.13, 0.3, 0.5), (1.41 * math.cos(a), 1.41 * math.sin(a), 0.33), STONE_L, 0.03, rot=(0, 0, a))
    lathe([(1.27, 0.46), (1.27, 0.5)], (0, 0, 0), WATER, n)
    lathe([(0.42, 0.3), (0.42, 0.62), (0.26, 0.7), (0.16, 0.95), (0.2, 1.2), (0.14, 1.32), (0.3, 1.42), (0.66, 1.52), (0.74, 1.64), (0.68, 1.68), (0.6, 1.62)], (0, 0, 0), STONE_L, n)
    lathe([(0.63, 1.6), (0.63, 1.63)], (0, 0, 0), C("#7db8f0"), n)
    lathe([(0.1, 1.55), (0.12, 1.8), (0.09, 1.95), (0.2, 2.03), (0.27, 2.12), (0.24, 2.14)], (0, 0, 0), STONE, 10)
    lathe([(0.21, 2.1), (0.15, 2.2), (0.045, 2.52), (0.012, 2.62)], (0, 0, 0), C("#dff2ff"), 8)
    for i in range(8):  # water spilling from the upper bowl
        a = i / 8 * 2 * PI
        pts = [((0.7 + 0.34 * t) * math.cos(a), (0.7 + 0.34 * t) * math.sin(a), 1.66 + 0.12 * t - 1.27 * t * t) for t in (0, 0.33, 0.66, 1)]
        for p, q in zip(pts, pts[1:]):
            rod(p, q, 0.03, C("#cfe8ff"), 5, 0.036)
        ring(0.1, 0.018, (1.04 * math.cos(a), 1.04 * math.sin(a), 0.505), C("#dff2ff"), 8, 4)


def well():
    random.seed(8)
    for k in range(4):  # coursed stone ring
        n = 12
        for i in range(n):
            a = (i + 0.5 * (k % 2)) / n * 2 * PI
            b((0.24, 0.43, 0.2), (0.78 * math.cos(a), 0.78 * math.sin(a), 0.1 + k * 0.205), random.choice((STONE, STONE_D, STONE_L)), 0.025, rot=(0, 0, a))
    lathe([(0.7, 0.62), (0.7, 0.64)], (0, 0, 0), C("#2c5a86"), 14)
    for s in (-1, 1):
        b((0.14, 0.16, 1.45), (s * 0.78, 0, 1.45), BEAM, 0.02)
        b((0.09, 0.09, 0.5), (s * 0.68, 0, 2.02), BEAM, 0.01, rot=(0, s * -0.75, 0))
    rod((-0.95, 0, 1.55), (0.95, 0, 1.55), 0.055, WOOD, 8)
    for i in range(5):
        ring(0.065, 0.017, (-0.08 + i * 0.035, 0, 1.55), ROPE, 9, 4, rot=(0, PI / 2, 0))
    rod((0.95, 0, 1.55), (0.95, -0.22, 1.42), 0.022, IRON)
    rod((0.95, -0.22, 1.42), (1.12, -0.22, 1.42), 0.026, WOOD)
    rod((0, -0.06, 1.55), (0, -0.06, 1.2), 0.012, ROPE, 5)
    cask((0, -0.06, 0.93), 0.13, 0.22, False)
    ring(0.11, 0.012, (0, -0.06, 1.15), IRON, 10, 4, rot=(0, PI / 2, 0))
    tiles = (C("#b04a34"), C("#a2412d"), C("#bd5640"))
    for s in (-1, 1):
        for i in range(4):
            for j in range(5):
                t = (i + 0.5) / 4
                b((0.43, 0.27, 0.045), (-0.86 + j * 0.43, s * (0.04 + t * 0.72), 2.62 - t * 0.56), tiles[(i * 2 + j) % 3], 0.01, rot=(-s * 0.62, 0, 0))
    rod((-1.12, 0, 2.66), (1.12, 0, 2.66), 0.06, C("#7f3222"), 7)


def bench():
    for i in range(3):
        b((1.15, 0.12, 0.05), (0, -0.16 + i * 0.135, 0.43), WOOD if i % 2 else C("#b37a49"), 0.012)
    for i in range(2):
        b((1.15, 0.045, 0.13), (0, 0.2 + i * 0.03, 0.62 + i * 0.17), WOOD if i % 2 else C("#b37a49"), 0.012, rot=(-0.16, 0, 0))
    for s in (-1, 1):
        extrude([(-0.24, 0), (-0.18, 0), (-0.13, 0.36), (0.14, 0.36), (0.2, 0), (0.27, 0), (0.22, 0.4), (0.31, 0.9), (0.25, 0.9), (0.17, 0.42), (-0.2, 0.42)], 0.06, (s * 0.46, 0, 0), IRON, rot=(0, 0, PI / 2))
        rod((s * 0.46, -0.2, 0.42), (s * 0.46, -0.2, 0.62), 0.022, IRON)
        b((0.07, 0.42, 0.04), (s * 0.46, 0.0, 0.64), DARK, 0.012)


def planter():
    w, d = 0.92, 0.58
    b((w - 0.08, d - 0.08, 0.34), (0, 0, 0.21), C("#4a3322"), 0)
    for sy in (-1, 1):
        for i in range(2):
            b((w, 0.05, 0.17), (0, sy * d / 2, 0.13 + i * 0.18), WOOD if i else C("#99623a"), 0.012)
    for sx in (-1, 1):
        for i in range(2):
            b((0.05, d, 0.17), (sx * w / 2, 0, 0.13 + i * 0.18), WOOD if i else C("#99623a"), 0.012)
        for sy in (-1, 1):
            b((0.09, 0.09, 0.46), (sx * w / 2, sy * d / 2, 0.23), DARK, 0.015)
    random.seed(3)
    for i in range(8):
        x, y = -0.33 + (i % 4) * 0.22, -0.12 + (i // 4) * 0.24
        rock((0.17, 0.16, 0.14), (x, y, 0.44), (LEAF, LEAF_D, LEAF_L)[i % 3], i, 1)
    cols = ("#ff7aa8", "#ffffff", "#ffe066", "#c08aff")
    for i in range(10):
        x, y, z = -0.36 + (i % 5) * 0.18, -0.15 + (i // 5) * 0.24 + random.uniform(-0.04, 0.04), 0.62 + random.uniform(-0.02, 0.06)
        for k in range(5):
            a = k / 5 * 2 * PI
            ball(0.036, (x + 0.042 * math.cos(a), y + 0.042 * math.sin(a), z), C(cols[i % 4]), (1, 1, 0.5), n=5)
        ball(0.026, (x, y, z + 0.018), GOLD, n=5)


def banner():
    lathe([(0.17, 0), (0.17, 0.08), (0.07, 0.14)], (0, 0, 0), STONE_D, 8)
    rod((0, 0, 0.1), (0, 0, 3.0), 0.04, BEAM, 7)
    lathe([(0.03, 0), (0.07, 0.08), (0.0, 0.24)], (0, 0, 3.0), GOLD, 6)
    rod((-0.06, 0, 2.86), (0.74, 0, 2.86), 0.025, BEAM)
    ball(0.045, (0.76, 0, 2.86), GOLD, n=6)
    n, cloth = 6, C("#2f55b0")  # swallow-tailed cloth, rippling
    wave = lambda t: 0.05 * math.sin(t * 5) * t
    for x0, x1, y, c in ((0.08, 0.68, 0, cloth), (0.08, 0.13, -0.006, GOLD), (0.63, 0.68, -0.006, GOLD)):
        vs = [(x, wave(i / n) + y + o, 2.84 - 1.25 * i / n) for o in (-0.012, 0.012) for i in range(n + 1) for x in (x0, x1)]
        k = 2 * (n + 1)
        fs = [(2 * i + o, 2 * i + 1 + o, 2 * i + 3 + o, 2 * i + 2 + o) for o in (0, k) for i in range(n)]
        fs += [(2 * i + s, 2 * i + 2 + s, 2 * i + 2 + s + k, 2 * i + s + k) for s in (0, 1) for i in range(n)] + [(0, 1, 1 + k, k), (k - 2, k - 1, 2 * k - 1, 2 * k - 2)]
        mesh("cloth", vs, fs, c)
    for s in (-1, 1):
        extrude([(0, 0), (s * 0.3, 0), (s * 0.3, -0.2)], 0.024, (0.38, wave(1), 1.59), cloth)
    with moved((0.38, wave(0.4) - 0.03, 2.33)):  # a sprouting taproot, the town's badge
        extrude([(-0.09, 0.06), (0.09, 0.06), (0.05, -0.1), (0, -0.24), (-0.05, -0.1)], 0.02, (0, 0, 0), GOLD)
        for s in (-1, 1):
            extrude([(0, 0.06), (s * 0.14, 0.12), (s * 0.17, 0.24), (s * 0.05, 0.18)], 0.02, (0, 0, 0), GOLD)


def cave_entrance():
    random.seed(12)
    cols = [C(c, "flat") for c in ("#8d8a96", "#7d7a88", "#9b98a2")]
    for i in range(9):  # an arch of boulders
        a = PI * i / 8
        rock((0.62, 0.62, 0.56), (-math.cos(a) * 1.72, 0.12 + random.uniform(-0.1, 0.1), math.sin(a) * 1.55 + 0.25), cols[i % 3], i + 3)
    rock((2.1, 0.85, 1.55), (0, 0.85, 0.75), cols[1], 21, 3)
    for x, y, s in ((-1.75, -0.6, 0.3), (1.8, -0.5, 0.36), (1.45, -0.8, 0.18)):
        rock((s, s, s * 0.75), (x, y, s * 0.4), cols[2], x)
    b((1.9, 0.5, 1.5), (0, 0.12, 0.75), C("#0d0713"), 0)
    for s in (-1, 1):  # timber portal
        b((0.2, 0.2, 1.6), (s * 0.92, -0.2, 0.8), BEAM, 0.025, rot=(0, s * -0.05, 0))
        b((0.12, 0.12, 0.5), (s * 0.72, -0.2, 1.42), BEAM, 0.012, rot=(0, s * -0.8, 0))
    b((2.3, 0.24, 0.24), (0, -0.2, 1.68), WOOD, 0.03)
    for x in (-0.3, 0.3):  # rails running in
        b((0.05, 1.1, 0.05), (x, -0.45, 0.06), STEEL, 0)
    for y in (-0.85, -0.5, -0.2):
        b((0.9, 0.13, 0.04), (0, y, 0.02), DARK, 0)
    rod((0.62, -0.36, 1.58), (0.62, -0.36, 1.42), 0.01, IRON, 4)
    b((0.12, 0.12, 0.17), (0.62, -0.36, 1.33), C("#ffd27a", "glow"), 0)
    lathe([(0.1, 0), (0.02, 0.07)], (0.62, -0.36, 1.42), IRON, 6)
    for x, h, t in ((-1.98, 0.8, 0.25), (-1.82, 0.5, -0.2), (2.02, 0.95, -0.25), (2.2, 0.55, 0.3)):
        shard(h, 0.13, (x, -0.72, 0), C("#7ac8ff" if x < 0 else "#a08aff", "gem"), (0.1, t))


# ------------------------------------------------------------------ boats (float at z = 0; bow is the front, -Y)

def hull(L, B, dark, side, stripe, rail, deck=0.5, sheer=0.3, draft=0.5):
    """Lofted hull: L long, B wide; the deck sits at height deck. Returns (half-width, rail height) by position t, stern 0 to bow 1."""
    ns = 12
    hw = lambda t: B / 2 * min(1, 0.78 + 0.6 * t) * (1 - max(0, (t - 0.5) / 0.5) ** 2.4) + 0.02
    top = lambda t: deck + 0.2 + sheer * (max(0, t - 0.55) / 0.45) ** 1.8 + sheer * 0.55 * max(0, 0.3 - t) / 0.3
    y = lambda t: L / 2 - L * t
    ys = lambda t, z: y(t) - 0.24 * max(0, t - 0.8) / 0.2 * (z + draft) * B / 2.4  # the stem rakes forward
    levels = [(-1, 0.1, dark), (-0.6, 0.62, dark), (0.0, 0.93, side), (0.55, 1.0, stripe), (0.72, 1.01, side), (1.0, 1.02, None)]

    def pt(t, k, s):
        f, w, _ = levels[k]
        z = f * draft * (1 - 0.35 * max(0, t - 0.7) / 0.3) if f < 0 else f * top(t)
        return (s * hw(t) * w, ys(t, z), z)
    for k in range(len(levels) - 1):
        for s in (-1, 1):
            vs = [pt(i / ns, kk, s) for i in range(ns + 1) for kk in (k, k + 1)]
            fs = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) if s > 0 else (2 * i + 1, 2 * i + 3, 2 * i + 2, 2 * i) for i in range(ns)]
            me = bpy.data.meshes.new("strake")
            me.from_pydata(vs, [], [f[::-1] for f in fs])
            o = bpy.data.objects.new("strake", me)
            bpy.context.collection.objects.link(o)
            me.materials.append(levels[k][2]())
            PARTS.append(o)
    outline = [pt(0, k, 1) for k in range(len(levels))] + [pt(0, k, -1) for k in range(len(levels) - 1, -1, -1)]
    mesh("transom", [(x, yy + o, z) for o in (0, 0.06) for x, yy, z in outline], [tuple(range(12)), tuple(range(12, 24))] + [(i, (i + 1) % 12, 12 + (i + 1) % 12, 12 + i) for i in range(12)], side)
    # planked deck and the inner face of the bulwark
    n = max(4, round(B / 0.26))
    tones = (C("#c08e5c"), C("#b38150"), C("#c99867"))
    for j in range(n):
        u0, u1 = -1 + 2 * j / n, -1 + 2 * (j + 1) / n
        vs = [(u * hw(i / ns) * 0.99, ys(i / ns, deck), deck) for i in range(ns + 1) for u in (u0, u1)]
        me = bpy.data.meshes.new("deck")
        me.from_pydata(vs, [], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1)[::-1] for i in range(ns)])
        o = bpy.data.objects.new("deck", me)
        bpy.context.collection.objects.link(o)
        me.materials.append(tones[j % 3]())
        PARTS.append(o)
    for s in (-1, 1):
        for i in range(ns):  # rail cap, and planking inside
            p, q = Vector(pt(i / ns, 5, s)), Vector(pt((i + 1) / ns, 5, s))
            m, d = (p + q) / 2, q - p
            r = 0.05 if B > 1 else 0.035
            o = b((r * 1.9, d.length + 0.02, r), (0, 0, 0), rail, 0)
            o.matrix_world = Matrix.Translation(m) @ d.to_track_quat("Y", "Z").to_matrix().to_4x4()
            h = (p.z - deck)
            o = b((0.04, d.length + 0.01, h), (0, 0, 0), side, 0)
            o.matrix_world = Matrix.Translation((m.x - s * 0.035, m.y, deck + h / 2)) @ Vector((d.x, d.y, 0)).to_track_quat("Y", "Z").to_matrix().to_4x4()
    b((hw(0) * 2.05, 0.09, 0.06), (0, y(0), top(0)), rail, 0.01)
    rod((0, ys(1, -draft * 0.5), -draft * 0.6), (0, ys(1, top(1)) - 0.03, top(1) + 0.12), 0.05 if B > 1 else 0.03, dark, 6)
    return hw, top, y


def sail(w, h, loc, col, belly=0.28, stripe=None):
    """A square sail filled from astern (toward -Y); loc is the middle of its head."""
    nx, nz = 6, 6
    f = lambda i, j: ((i / nx - 0.5) * w * (1 + 0.1 * j / nz), -belly * math.sin(PI * i / nx) ** 0.7 * math.sin(PI * (0.15 + 0.8 * j / nz)), -h * j / nz + 0.06 * h * math.sin(PI * i / nx) * (j / nz) ** 3)
    n = (nx + 1) * (nz + 1)
    idx = lambda i, j: j * (nx + 1) + i
    for rows, c in (((0, 1, 4, 5) if stripe else range(nz), col), ((2, 3) if stripe else (), stripe)):
        if not rows:
            continue
        vs = [(x + loc[0], y + loc[1] + o, z + loc[2]) for o in (0, 0.03) for j in range(nz + 1) for i in range(nx + 1) for x, y, z in (f(i, j),)]
        fs = [(idx(i, j) + o, idx(i + 1, j) + o, idx(i + 1, j + 1) + o, idx(i, j + 1) + o)[::1 if o else -1] for o in (0, n) for j in rows for i in range(nx)]
        me = bpy.data.meshes.new("sail")
        me.from_pydata(vs, [], fs)
        o = bpy.data.objects.new("sail", me)
        bpy.context.collection.objects.link(o)
        me.materials.append(c())
        PARTS.append(o)


def pirate_ship():
    L, B = 5.6, 2.4
    hull_d, side, red = C("#33211a"), C("#6b3b26"), C("#8e2c26")
    hw, top, y = hull(L, B, hull_d, side, red, GOLD, sheer=0.5, draft=0.55)
    # stern castle with lit windows and a railed quarterdeck
    b((1.86, 1.25, 0.86), (0, L / 2 - 0.72, 0.93), side, 0.03)
    b((2.06, 1.42, 0.09), (0, L / 2 - 0.72, 1.4), C("#4b2a1b"), 0.02)
    for x in (-0.55, 0, 0.55):
        b((0.38, 0.06, 0.38), (x, L / 2 - 0.08, 1.02), GOLD, 0.012)
        b((0.28, 0.06, 0.28), (x, L / 2 - 0.06, 1.02), C("#ffd27a", "glow"), 0)
    b((0.46, 0.06, 0.68), (0, L / 2 - 1.36, 0.84), C("#4b2a1b"), 0.015)
    ball(0.03, (0.14, L / 2 - 1.41, 0.84), GOLD, n=6)
    for s in (-1, 1):
        for i in range(5):
            rod((s * 0.95, L / 2 - 0.12 - i * 0.3, 1.44), (s * 0.95, L / 2 - 0.12 - i * 0.3, 1.7), 0.022, GOLD, 5)
        b((0.07, 1.34, 0.05), (s * 0.95, L / 2 - 0.72, 1.72), side, 0.01)
        lathe([(0.05, 0), (0.08, 0.12), (0.05, 0.2)], (s * 0.8, L / 2 + 0.06, 1.45), C("#ffd27a", "glow"), 6)
    ring(0.2, 0.025, (0, L / 2 - 1.0, 1.78), WOOD, 12, 5, rot=(PI / 2, 0, 0))  # the wheel
    b((0.1, 0.1, 0.4), (0, L / 2 - 0.93, 1.6), DARK, 0.01)
    for i in range(4):
        a = i * PI / 4
        rod((-0.28 * math.cos(a), L / 2 - 1.0, 1.78 - 0.28 * math.sin(a)), (0.28 * math.cos(a), L / 2 - 1.0, 1.78 + 0.28 * math.sin(a)), 0.013, WOOD, 4)
    # gun ports
    for s in (-1, 1):
        for i in range(4):
            yy = 0.95 - i * 0.62
            t = 0.5 - yy / L
            b((0.06, 0.27, 0.22), (s * (hw(t) + 0.005), yy, 0.3), GOLD, 0)
            b((0.08, 0.2, 0.16), (s * (hw(t) + 0.005), yy, 0.3), C("#17100d"), 0)
            rod((s * (hw(t) - 0.1), yy, 0.3), (s * (hw(t) + 0.2), yy, 0.31), 0.055, IRON, 7)
    # masts, spars and black sails with a red band
    black, band = C("#2c2730"), C("#c0323a")
    for yy, h, w, k in ((1.0, 4.3, 2.0, 1.0), (-1.05, 4.6, 2.3, 1.1)):
        rod((0, yy, 0.4), (0, yy, h), 0.09, DARK, 8, 0.05)
        for z, ww, sh in ((h - 0.35, w * 0.72, 1.0), (h - 1.55, w, 1.45)):
            rod((-ww / 2 - 0.12, yy - 0.1, z), (ww / 2 + 0.12, yy - 0.1, z), 0.04, DARK, 6)
            sail(ww, sh, (0, yy - 0.13, z - 0.03), black, 0.32, band if ww == w else None)
        lathe([(0.12, 0), (0.24, 0.05), (0.27, 0.24), (0.24, 0.24), (0.21, 0.07)], (0, yy, h - 0.28), WOOD, 9)
        extrude([(0, 0), (0.5, -0.1), (0, -0.24)], 0.02, (0.03, yy, h + 0.24), band)
        rod((0, yy, h), (0, yy, h + 0.28), 0.02, DARK, 5)
        for s in (-1, 1):  # shrouds
            for d in (-0.2, 0.05, 0.3):
                rod((s * (hw(0.5 - yy / L) - 0.02), yy + d, 0.72), (s * 0.06, yy, h - 0.35), 0.01, ROPE, 3)
    with moved((0, -1.05 - 0.13 - 0.36, 2.42)):  # skull on the mainsail
        ball(0.2, (0, 0, 0), WHITE, (1, 0.35, 0.95), n=10)
        b((0.2, 0.09, 0.14), (0, 0, -0.2), WHITE, 0.02)
        for s in (-1, 1):
            ball(0.055, (s * 0.08, -0.06, -0.02), C("#17100d"), (1, 0.5, 1), n=7)
            rod((-0.3, -0.0, s * 0.18 - 0.28), (0.3, -0.0, -s * 0.18 - 0.28), 0.028, WHITE, 5)
    rod((0, -L / 2 + 0.3, 0.95), (0, -L / 2 - 1.05, 1.5), 0.065, DARK, 7, 0.035)  # bowsprit
    rod((0, -L / 2 - 1.0, 1.48), (0, -1.05, 4.2), 0.01, ROPE, 3)
    ball(0.13, (0, -L / 2 - 0.42, 0.82), GOLD, (0.8, 1.2, 1), n=8)
    for x, yy in ((0.6, 0.35), (0.82, 0.12)):
        cask((x, yy, 0.5), 0.15, 0.36)
    b((0.7, 0.6, 0.08), (0, -0.05, 0.54), DARK, 0.015)
    for i in range(4):
        b((0.05, 0.56, 0.03), (-0.24 + i * 0.16, -0.05, 0.59), PALE, 0)


def sloop():
    L, B = 2.8, 1.4
    hw, top, y = hull(L, B, C("#4a2c1c"), C("#8a5432"), WHITE, C("#b57b4b"), sheer=0.28, draft=0.42)
    rod((0, -0.12, 0.4), (0, -0.12, 3.7), 0.06, DARK, 8, 0.035)
    # mainsail aft of the mast on its boom, and a jib to the bow
    rod((0, -0.1, 1.05), (0.12, 1.36, 1.12), 0.035, DARK, 6)
    n = 6
    for tri, belly, c in ((((0, -0.05, 3.45), (0.02, -0.02, 1.16), (0.12, 1.3, 1.2)), 0.17, CANVAS), (((0, -0.2, 3.0), (0, -L / 2 - 0.3, 0.98), (0.05, -0.28, 1.05)), 0.14, C("#e2644a"))):
        A, T, K = (Vector(p) for p in tri)
        g = lambda i, j: A + (T - A) * (i / n) + (K - T) * (j / n) + Vector((belly * math.sin(PI * i / n) * math.sin(PI * (j + 0.6) / (n + 1)), 0, 0))
        for o, flip in ((0.0, 1), (0.024, -1)):
            ids, vs, fs = {}, [], []
            for i in range(n + 1):
                for j in range(i + 1):
                    ids[i, j] = len(vs)
                    vs.append(g(i, j) + Vector((o, 0, 0)))
            for i in range(n):
                for j in range(i + 1):
                    fs.append((ids[i, j], ids[i + 1, j], ids[i + 1, j + 1])[::flip])
                    if j < i:
                        fs.append((ids[i, j], ids[i + 1, j + 1], ids[i, j + 1])[::flip])
            me = bpy.data.meshes.new("sail")
            me.from_pydata(vs, [], fs)
            s = bpy.data.objects.new("sail", me)
            bpy.context.collection.objects.link(s)
            me.materials.append(c())
            PARTS.append(s)
    rod((0, -L / 2 + 0.15, 0.85), (0, -L / 2 - 0.42, 0.99), 0.04, DARK, 6)
    extrude([(0, 0), (0.42, -0.08), (0, -0.18)], 0.016, (0.02, -0.12, 3.74), C("#e2644a"))
    rod((0, -0.12, 3.6), (0, -L / 2 - 0.4, 0.99), 0.009, ROPE, 3)
    for s in (-1, 1):
        rod((s * (hw(0.54) - 0.03), -0.02, 0.7), (0, -0.12, 3.2), 0.009, ROPE, 3)
    b((B * 0.8, 0.24, 0.05), (0, 0.72, 0.68), PALE, 0.012)
    rod((0, L / 2 - 0.5, 0.82), (0, L / 2 + 0.04, 0.74), 0.022, WOOD, 5)  # tiller and rudder
    b((0.05, 0.22, 0.85), (0, L / 2 + 0.13, 0.35), DARK, 0.01)
    cask((-0.36, 0.28, 0.5), 0.13, 0.3)
    for i in range(3):
        ring(0.13, 0.024, (0.34, -0.55, 0.53 + i * 0.04), ROPE, 10, 4)


def rowboat():
    hw, top, y = hull(1.7, 0.84, C("#4a6a8a"), C("#5b87ad"), WHITE, C("#b57b4b"), deck=0.22, sheer=0.16, draft=0.25)
    for yy in (-0.3, 0.22):
        b((0.74, 0.17, 0.035), (0, yy, 0.37), PALE, 0.008)
    for s in (-1, 1):  # shipped oars
        rod((s * 0.18, 0.72, 0.42), (s * 0.3, -0.5, 0.46), 0.018, WOOD, 5)
        b((0.09, 0.26, 0.02), (s * 0.31, -0.6, 0.465), PALE, 0.006)


# ------------------------------------------------------------------ farm plots

def altar():
    ring_c = C("#5affd8", "glow")
    for i, (s, z) in enumerate(((1.84, 0.09), (1.36, 0.27))):
        b((s, s, 0.18), (0, 0, z), STONE_D if i else STONE, 0.035)
    ring(0.52, 0.02, (0, 0, 0.37), ring_c, 20, 4)
    lathe([(0.36, 0.36), (0.36, 0.44), (0.24, 0.52), (0.2, 0.9), (0.28, 1.02), (0.42, 1.08), (0.44, 1.18), (0.38, 1.2)], (0, 0, 0), STONE_L, 12)
    for a in range(4):
        with moved((0, 0, 0), a * PI / 2 + PI / 4):
            rod((0.24, 0, 1.18), (0.33, 0, 1.42), 0.025, GOLD, 5)
            rod((0.33, 0, 1.42), (0.22, 0, 1.62), 0.025, GOLD, 5, 0.008)
    shard(0.72, 0.19, (0, 0, 1.24), ring_c, turn=0.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            h = 0.2 + 0.06 * (sx == sy)
            lathe([(0.055, 0), (0.05, h), (0.03, h + 0.01)], (sx * 0.56, sy * 0.56, 0.36), WHITE, 8)
            flame((sx * 0.56, sy * 0.56, 0.37 + h), 0.13)
            for t in range(3):  # carved runes up the plinth's corners
                b((0.05, 0.012, 0.05), (sx * (0.3 + t * 0.16), -0.683, 0.27), ring_c, 0, rot=(0, 0.78, 0))
    lathe([(0.1, 0), (0.17, 0.07), (0.15, 0.075)], (0.42, -0.45, 0.36), WOOD, 10)
    for a in range(5):
        ball(0.04, (0.42 + 0.07 * math.cos(a * 1.3), -0.45 + 0.07 * math.sin(a * 1.3), 0.44), C("#e8485a"), n=6)


def clubhouse():
    W, D, H, F = 2.6, 2.2, 1.75, -1.1
    random.seed(6)
    b((W + 0.2, D + 0.2, 0.24), (0, 0, 0.12), STONE_D, 0.03)
    b((W - 0.1, D - 0.1, H - 0.2), (0, 0, 0.2 + (H - 0.2) / 2), C("#8a5c38"), 0)
    tones = (C("#c48d58"), C("#b57e4b"), C("#cf9a65"))
    for i in range(8):  # log-cabin courses with crossed ends
        z = 0.24 + 0.19 * (i + 0.5)
        for s in (-1, 1):
            rod((-W / 2 - 0.12, s * D / 2, z), (W / 2 + 0.12, s * D / 2, z), 0.1, tones[i % 3], 7)
            rod((s * W / 2, -D / 2 - 0.12, z + 0.05), (s * W / 2, D / 2 + 0.12, z + 0.05), 0.1, tones[(i + 1) % 3], 7)
    extrude([(-D / 2, H - 0.06), (D / 2, H - 0.06), (0, H + D / 2 - 0.02)], W - 0.02, (0, 0, 0), tones[2], rot=(0, 0, PI / 2))
    for s in (-1, 1):
        rows, run, top = 6, D / 2 + 0.34, H + D / 2 + 0.1
        for i in range(rows):
            t = (i + 0.5) / rows
            for k in range(6):
                b((0.52, run * 1.414 / rows + 0.06, 0.05), (-1.3 + 0.52 * k, s * run * t, top - run * t), C(("#c4553a", "#b84a32", "#cc6040")[(i * 2 + k) % 3]), 0.01, rot=(-s * (PI / 4 - 0.04), 0, 0))
        b((3.1, run * 1.4, 0.03), (0, s * run / 2, top - run / 2 - 0.05), DARK, 0, rot=(-s * PI / 4, 0, 0))
    rod((-1.62, 0, H + D / 2 + 0.13), (1.62, 0, H + D / 2 + 0.13), 0.075, C("#8a3826"), 8)
    b((0.34, 0.34, 1.0), (0.8, 0.45, H + 0.95), STONE, 0.02)
    b((0.44, 0.44, 0.09), (0.8, 0.45, H + 1.48), STONE_D, 0.015)
    # door under a round club badge, a lit window with flowers, a lantern, a bench and a flag
    b((0.8, 0.1, 1.3), (-0.45, F - 0.08, 0.85), BEAM, 0.02)
    for i in range(3):
        b((0.2, 0.06, 1.16), (-0.66 + i * 0.21, F - 0.13, 0.82), C("#8a5230"), 0.01)
    ball(0.035, (-0.22, F - 0.18, 0.82), GOLD, n=6)
    b((1.0, 0.36, 0.14), (-0.45, F - 0.26, 0.07), STONE, 0.02)
    lathe([(0.17, 0), (0.17, 0.05)], (0.12, F - 0.1, 1.42), GOLD, 14, rot=(PI / 2, 0, 0))
    lathe([(0.125, 0), (0.125, 0.07)], (0.12, F - 0.1, 1.42), C("#e8409e"), 14, rot=(PI / 2, 0, 0))
    b((0.72, 0.1, 0.66), (0.62, F - 0.09, 1.15), BEAM, 0.015)
    b((0.56, 0.05, 0.5), (0.62, F - 0.125, 1.15), C("#ffe2a0", "glow"), 0)
    b((0.04, 0.05, 0.5), (0.62, F - 0.145, 1.15), BEAM, 0)
    b((0.56, 0.05, 0.04), (0.62, F - 0.145, 1.15), BEAM, 0)
    b((0.74, 0.18, 0.15), (0.62, F - 0.2, 0.74), DARK, 0.015)
    for i in range(6):
        ball(0.075, (0.34 + i * 0.112, F - 0.2, 0.84), LEAF if i % 2 else LEAF_L, n=6)
        ball(0.04, (0.34 + i * 0.112, F - 0.26, 0.91), C(("#ff6ad5", "#ffd23a", "#7ab8ff", "#ffffff")[i % 4]), n=6)
    b((0.03, 0.24, 0.03), (-1.0, F - 0.2, 1.52), IRON, 0)
    lathe([(0.05, 0), (0.075, 0.09), (0.05, 0.18)], (-1.0, F - 0.3, 1.3), C("#ffd890", "glow"), 7)
    lathe([(0.09, 0), (0.02, 0.07)], (-1.0, F - 0.3, 1.47), IRON, 7)
    rod((-1.15, 0, H + 0.9), (-1.15, 0, H + 2.1), 0.022, IRON, 5)
    extrude([(0, 0), (0.55, -0.05), (0.42, -0.18), (0.55, -0.33), (0, -0.36)], 0.025, (-1.13, 0, H + 2.08), C("#e8409e"))


def scarecrow():
    rod((0, 0, 0), (0, 0, 1.6), 0.045, DARK, 7)
    rod((-0.62, 0, 1.33), (0.62, 0, 1.36), 0.035, DARK, 6)
    shirt, straw = C("#4a74cc"), C("#e8c860")
    lathe([(0.25, 0), (0.24, 0.1), (0.2, 0.4), (0.12, 0.52)], (0, 0, 0.92), shirt, 9)
    for s in (-1, 1):
        rod((s * 0.12, 0, 1.36), (s * 0.5, 0, 1.33), 0.085, shirt, 7, 0.1)
        for k in range(5):
            rod((s * 0.48, 0, 1.33), (s * 0.68, 0.06 * math.cos(k * 1.3), 1.33 + 0.07 * math.sin(k * 1.3)), 0.014, straw, 4, 0.006)
    for k in range(9):
        a = k / 9 * 2 * PI
        rod((0.16 * math.cos(a), 0.16 * math.sin(a), 0.95), (0.26 * math.cos(a), 0.26 * math.sin(a), 0.76), 0.02, straw, 4, 0.008)
    b((0.13, 0.03, 0.13), (-0.08, -0.215, 1.14), C("#d8583e"), 0, rot=(0.12, 0.1, 0))
    ring(0.12, 0.035, (0, 0, 1.45), C("#d8583e"), 9, 5)
    ball(0.19, (0, 0, 1.62), C("#e9cf96"), (1, 0.95, 1.05), n=10)
    for s in (-1, 1):
        ball(0.026, (s * 0.07, -0.172, 1.66), C("#2a2028"), n=5)
    lathe([(0.03, 0), (0.004, 0.15)], (0, -0.17, 1.61), C("#ff8a2a"), 6, rot=(PI / 2, 0, 0))
    b((0.14, 0.02, 0.018), (0, -0.172, 1.54), C("#2a2028"), 0)
    lathe([(0.36, 0), (0.37, 0.025), (0.2, 0.06), (0.17, 0.2), (0.08, 0.33), (0.03, 0.35)], (0, 0, 1.73), C("#c39a45"), 11, rot=(0.08, 0.1, 0))
    lathe([(0.2, 0.05), (0.19, 0.11)], (0, 0, 1.73), C("#a83a30"), 11, rot=(0.08, 0.1, 0))


# ------------------------------------------------------------------ rooms

def craft_table():
    W, D, T = 2.7, 1.5, 0.95  # centred a little toward the front, pegboard behind
    cy = -0.2
    for i in range(5):
        b((W, D / 5 - 0.012, 0.11), (0, cy - D / 2 + D * (i + 0.5) / 5, T), (WOOD, C("#99623a"), C("#b07544"))[i % 3], 0.015)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b((0.15, 0.15, T - 0.05), (sx * (W / 2 - 0.12), cy + sy * (D / 2 - 0.12), (T - 0.05) / 2), BEAM, 0.02)
        b((0.09, D - 0.3, 0.09), (sx * (W / 2 - 0.12), cy, 0.24), BEAM, 0.01)
    b((W - 0.25, D - 0.35, 0.05), (0, cy, 0.3), DARK, 0.01)
    b((W, 0.09, 1.55), (0, 0.45, 1.75), BEAM, 0.02)
    for i in range(4):
        b((W - 0.16, 0.04, 0.33), (0, 0.4, 1.19 + i * 0.35), PALE if i % 2 else C("#b98450"), 0.01)
    # on the board: saw, chisels, coiled rope, square, hammer
    extrude([(0, 0), (0.62, 0.06), (0.62, 0.12), (0, 0.24)], 0.02, (-1.15, 0.36, 1.9), STEEL)
    ring(0.09, 0.03, (-1.2, 0.36, 2.02), DARK, 10, 5, rot=(PI / 2, 0, 0))
    for i in range(3):
        rod((-0.3 + i * 0.13, 0.36, 2.15), (-0.3 + i * 0.13, 0.36, 1.98), 0.026, C("#b0402e"), 6)
        b((0.035, 0.015, 0.22), (-0.3 + i * 0.13, 0.36, 1.87), STEEL, 0)
    for r in (0.17, 0.12):
        ring(r, 0.026, (0.36, 0.35, 1.98), ROPE, 14, 5, rot=(PI / 2, 0, 0))
    rod((0.95, 0.35, 1.62), (0.95, 0.35, 2.1), 0.025, WOOD, 6)
    b((0.28, 0.09, 0.11), (0.95, 0.35, 2.13), IRON, 0.015)
    # on the bench
    z = T + 0.055
    b((0.24, 0.3, 0.16), (-1.05, -0.62, z + 0.08), IRON, 0.02)
    b((0.24, 0.1, 0.1), (-1.05, -0.84, z + 0.12), IRON, 0.015)
    rod((-1.05, -0.86, z + 0.09), (-1.05, -1.0, z + 0.09), 0.02, STEEL, 6)
    lathe([(0.05, -0.3), (0.05, 0.3)], (0.78, -0.55, z + 0.05), CANVAS, 8, rot=(0, PI / 2, 0.3))
    b((0.5, 0.34, 0.012), (0.62, -0.2, z + 0.006), CANVAS, 0, rot=(0, 0, -0.12))
    for x, y, c, s in ((1.12, 0.1, "#5ab4ff", 1), (0.93, 0.18, "#6aff8a", 0.8), (1.14, -0.14, "#ff6a8a", 0.7)):
        lathe([(0.05 * s, 0), (0.1 * s, 0.05 * s), (0.1 * s, 0.13 * s), (0.035 * s, 0.2 * s), (0.035 * s, 0.27 * s)], (x, y, z), C(c), 9)
        lathe([(0.04 * s, 0), (0.035 * s, 0.05 * s)], (x, y, z + 0.27 * s), DARK, 6)
    for i in range(5):
        ring(0.05, 0.012, (-0.55 + i * 0.05, -0.75 + 0.05 * (i % 2), z + 0.012), PALE, 7, 4)
    for R in (0.34, 0.26):
        ring(R, 0.014, (0, -0.15, z + 0.012), C("#7ae0ff", "glow"), 20, 4)
    for i in range(6):
        a = i * PI / 3
        b((0.05, 0.05, 0.01), (0.3 * math.cos(a), -0.15 + 0.3 * math.sin(a), z + 0.012), C("#7ae0ff", "glow"), 0, rot=(0, 0, a))
    shard(0.36, 0.09, (0, -0.15, z + 0.25), C("#7ac8ff", "gem"), turn=0.2)


def shelf():
    W, H, D, y0 = 1.8, 2.5, 0.46, 0.1
    b((W - 0.05, 0.05, H - 0.1), (0, y0 + D / 2 - 0.02, H / 2), C("#7d5230"), 0)
    for s in (-1, 1):
        b((0.1, D, H), (s * (W / 2 - 0.05), y0, H / 2), DARK, 0.015)
    for z in (0.1, 0.72, 1.3, 1.88, H - 0.04):
        b((W - 0.1, D - 0.04, 0.06), (0, y0, z), WOOD, 0.01)
    b((W + 0.1, D + 0.08, 0.09), (0, y0, H + 0.02), DARK, 0.02)
    random.seed(9)
    x = -0.74
    while x < 0.42:  # a row of books, one leaning
        w, h = random.uniform(0.06, 0.12), random.uniform(0.3, 0.42)
        b((w - 0.008, 0.27, h), (x + w / 2, y0 - 0.05, 1.33 + h / 2), C(random.choice(("#8a2a24", "#2f4ea0", "#3f7a3a", "#a8743f", "#5b3a7c"))), 0.008)
        x += w
    b((0.08, 0.27, 0.36), (0.55, y0 - 0.05, 1.51), C("#c08a3a"), 0.008, rot=(0, -0.3, 0))
    for i, c in enumerate(("#c06aff", "#5ab4ff", "#ff4a6a", "#6aff8a", "#ffd23a")):
        lathe([(0.07, 0), (0.1, 0.04), (0.1, 0.18), (0.05, 0.25), (0.05, 0.3)], (-0.62 + i * 0.31, y0 - 0.05, 0.75), C(c), 9)
        lathe([(0.055, 0), (0.05, 0.05)], (-0.62 + i * 0.31, y0 - 0.05, 1.05), DARK, 7)
    ball(0.13, (-0.5, y0 - 0.05, 2.06), C("#ece2c8"), (0.85, 1, 1), n=9)  # a skull
    b((0.13, 0.12, 0.08), (-0.5, y0 - 0.12, 1.95), C("#ece2c8"), 0.015)
    for s in (-1, 1):
        ball(0.033, (-0.5 + s * 0.05, y0 - 0.17, 2.07), C("#2a2028"), n=6)
    b((0.5, 0.28, 0.24), (0.3, y0 - 0.04, 2.03), WOOD, 0.02)
    b((0.53, 0.31, 0.06), (0.3, y0 - 0.04, 2.17), C("#965f35"), 0.015)
    b((0.08, 0.03, 0.09), (0.3, y0 - 0.2, 2.11), GOLD, 0.01)
    for i in range(3):
        lathe([(0.055, -0.24), (0.055, 0.24)], (-0.35 + i * 0.13, y0 - 0.02, 0.19), CANVAS, 7, rot=(PI / 2, 0, 0))
    cask((0.45, y0 - 0.02, 0.13), 0.16, 0.42)


def fireplace():
    random.seed(5)
    y0 = 0.15
    tones = (STONE, STONE_D, STONE_L)
    b((1.9, 0.6, 2.5), (0, y0 + 0.05, 1.25), C("#6f6a62"), 0)
    for s in (-1, 1):  # rubble jambs
        for k in range(6):
            for j in range(2 if k % 2 else 1):
                w = 0.44 if k % 2 == 0 else 0.215
                x = s * (0.77 + (0 if k % 2 == 0 else (j - 0.5) * 0.225))
                b((w, 0.7, 0.205), (x, y0, 0.11 + k * 0.215), random.choice(tones), 0.03)
    for k in range(4):  # chimney breast
        n = 4 - (k % 2)
        for j in range(n):
            w = 1.96 / n
            b((w - 0.015, 0.66, 0.25), (-0.98 + w * (j + 0.5), y0, 1.68 + k * 0.265), random.choice(tones), 0.03)
    for k in range(5):
        for j in range(2):
            w = 0.5 if k % 2 else (0.36, 0.64)[j]
            x = (-0.25 + 0.5 * j) if k % 2 else (-0.32, 0.18)[j]
            b((w - 0.015, 0.5, 0.17), (x, y0 + 0.08, 2.78 + k * 0.18), random.choice(tones), 0.025)
    b((1.1, 0.5, 1.12), (0, y0 - 0.06, 0.62), C("#17100c"), 0)
    for i in range(5):  # arch stones
        a = PI * (0.18 + 0.16 * i)
        b((0.26, 0.72, 0.2), (0.56 * -math.cos(a), y0 - 0.02, 1.06 + 0.2 * math.sin(a)), STONE_L if i == 2 else STONE, 0.03, rot=(0, a - PI / 2, 0))
    b((2.3, 0.52, 0.14), (0, y0 - 0.16, 1.5), BEAM, 0.025)
    b((1.9, 0.5, 0.08), (0, y0 - 0.5, 0.04), STONE_D, 0.02)
    for x, y, r in ((-0.05, -0.18, 0.25), (0.08, -0.24, -0.35), (0.0, -0.12, 0.0)):
        o = lathe([(0.07, -0.36), (0.075, 0.36)], (0, 0, 0), C("#6a4228"), 7)
        o.matrix_world = Matrix.Translation((x, y0 + y - 0.1, 0.15 + (0.1 if r == 0 else 0))) @ Matrix.Rotation(r, 4, "Z") @ Matrix.Rotation(PI / 2, 4, "Y")
    for x, h in ((0, 0.62), (-0.2, 0.4), (0.21, 0.44)):
        flame((x, y0 - 0.3, 0.2), h)
    lathe([(0.05, 0), (0.05, 0.2)], (-0.85, y0 - 0.2, 1.57), WHITE, 7)
    flame((-0.85, y0 - 0.2, 1.78), 0.11)
    b((0.3, 0.05, 0.26), (0.0, y0 - 0.14, 1.72), GOLD, 0.012, rot=(-0.12, 0, 0))
    b((0.22, 0.05, 0.18), (0.0, y0 - 0.155, 1.72), C("#6aa0d8"), 0, rot=(-0.12, 0, 0))
    lathe([(0.05, 0), (0.09, 0.07), (0.06, 0.16), (0.075, 0.2)], (0.8, y0 - 0.2, 1.57), C("#3f7aa8"), 9)


def bed():
    W, L = 1.55, 2.65
    for s in (-1, 1):
        b((0.09, L, 0.22), (s * W / 2, 0, 0.36), DARK, 0.015)
        for y in (-L / 2, L / 2):
            h = 1.15 if y > 0 else 0.7
            b((0.14, 0.14, h), (s * W / 2, y, h / 2), BEAM, 0.02)
            ball(0.085, (s * W / 2, y, h + 0.05), BEAM, n=8)
    for i in range(3):
        b((W, 0.06, 0.2), (0, L / 2, 0.5 + i * 0.23), WOOD if i % 2 else C("#99623a"), 0.015)
    b((W, 0.06, 0.26), (0, -L / 2, 0.45), WOOD, 0.015)
    b((W - 0.1, L - 0.1, 0.2), (0, 0, 0.5), WHITE, 0.06)
    quilt = (C("#b8322e"), C("#d8a84a"), C("#a02a28"), C("#e8d8b0"))
    n, m = 5, 6  # a patchwork quilt, hanging over the sides
    for i in range(n):
        for j in range(m):
            b((1.6 / n - 0.004, 1.75 / m - 0.004, 0.09), (-0.8 + 1.6 * (i + 0.5) / n, -L / 2 + 0.12 + 1.75 * (j + 0.5) / m, 0.63), quilt[(i + j * 2) % 4], 0.018)
    for s in (-1, 1):
        for j in range(m):
            b((0.045, 1.75 / m - 0.004, 0.26), (s * 0.81, -L / 2 + 0.12 + 1.75 * (j + 0.5) / m, 0.53), quilt[(j + (s > 0)) % 4], 0.012)
    b((1.62, 0.22, 0.05), (0, 0.5, 0.67), WHITE, 0.02)
    o = b((1.0, 0.5, 0.2), (0, 0.97, 0.7), WHITE, 0.08, rot=(0.14, 0, 0))
    o.modifiers["bevel"].segments = 2


def table():
    lathe([(0.8, 0), (0.84, 0.03), (0.82, 0.075)], (0, 0, 0.71), WOOD, 18)
    lathe([(0.55, 0), (0.55, 0.004)], (0, 0, 0.785), C("#b07544"), 18)
    lathe([(0.13, 0), (0.08, 0.14), (0.12, 0.35), (0.08, 0.5), (0.2, 0.62)], (0, 0, 0.1), DARK, 9)
    for i in range(3):
        a = i * 2 * PI / 3 + PI / 2
        rod((0, 0, 0.17), (0.48 * math.cos(a), 0.48 * math.sin(a), 0.03), 0.055, DARK, 6, 0.04)
    for s in (-1, 1):  # stools
        lathe([(0.24, 0), (0.26, 0.03), (0.24, 0.06)], (s * 1.0, -0.1, 0.4), WOOD, 12)
        for i in range(3):
            a = i * 2 * PI / 3 + 0.4
            rod((s * 1.0 + 0.13 * math.cos(a), -0.1 + 0.13 * math.sin(a), 0.41), (s * 1.0 + 0.22 * math.cos(a), -0.1 + 0.22 * math.sin(a), 0), 0.03, DARK, 6)
    lathe([(0.11, 0), (0.1, 0.02), (0.03, 0.03)], (0.2, -0.1, 0.785), GOLD, 10)
    lathe([(0.04, 0), (0.038, 0.2)], (0.2, -0.1, 0.8), WHITE, 7)
    flame((0.2, -0.1, 1.01), 0.12)
    lathe([(0.09, 0), (0.095, 0.17)], (-0.32, 0.1, 0.785), WOOD, 9)  # a mug, bread on a board
    lathe([(0.08, 0), (0.05, 0.03)], (-0.32, 0.1, 0.95), C("#fff6e0"), 9)
    ring(0.055, 0.014, (-0.43, 0.1, 0.87), DARK, 8, 4, rot=(PI / 2, 0, 0))
    b((0.42, 0.24, 0.025), (-0.1, -0.42, 0.8), PALE, 0.008, rot=(0, 0, 0.2))
    ball(0.1, (-0.1, -0.42, 0.86), C("#c98a45"), (1.5, 0.8, 0.75), n=9)


# ------------------------------------------------------------------ the mine

CAVE = [C(c, "flat") for c in ("#5a4e78", "#4c4169", "#655987")]


def _crystals(a, c):
    rock((0.8, 0.45, 0.2), (0, 0, 0.1), CAVE[1], 5)
    A, B_ = C(a, "gem"), C(c, "gem")
    for i, (x, y, h, r, tx, ty) in enumerate(((0, 0, 1.75, 0.22, 0.04, 0.05), (-0.4, -0.08, 1.15, 0.17, 0.05, -0.35), (0.42, 0.05, 1.3, 0.18, -0.06, 0.33),
                                              (0.17, -0.24, 0.85, 0.13, 0.3, 0.15), (-0.18, 0.2, 1.0, 0.15, -0.28, -0.12), (0.66, -0.12, 0.55, 0.1, 0.2, 0.6), (-0.66, 0.02, 0.6, 0.1, 0.0, -0.62))):
        shard(h, r, (x, y, 0.08), B_ if i % 2 else A, (tx, ty), i)


def crystal_blue():
    _crystals("#7ac8ff", "#a8e4ff")


def crystal_purple():
    _crystals("#a08aff", "#d0b8ff")


def crystal():
    rock((0.42, 0.4, 0.2), (0, 0, 0.08), C("#8a857c", "flat"), 4)
    for i, (x, y, h, r, tx, ty, c) in enumerate(((0, 0, 1.45, 0.19, 0, 0.08, "#7ac8ff"), (0.24, -0.08, 0.9, 0.13, 0.12, 0.42, "#a08aff"), (-0.22, 0.03, 0.85, 0.12, -0.05, -0.42, "#8ad8ff"), (0.02, -0.22, 0.5, 0.09, 0.45, 0, "#a08aff"))):
        shard(h, r, (x, y, 0.08), C(c, "gem"), (tx, ty), i)


def _spike(h, r, loc, col, seed):
    n, prof = 8, []
    for k in range(6):
        t = k / 5
        prof.append((r * (1 - t) ** 0.8 * (1 + 0.13 * math.sin(k * 2.4 + seed)) + 0.012, h * t))
    x, y, z = loc
    vs = [(x + q * (1 + 0.12 * math.sin(3 * i + seed + k)) * math.cos(2 * PI * i / n), y + q * (1 + 0.12 * math.sin(3 * i + seed + k)) * math.sin(2 * PI * i / n), z + zz) for k, (q, zz) in enumerate(prof) for i in range(n)]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(5) for i in range(n)] + [tuple(range(n)), tuple(range(5 * n, 6 * n))]
    mesh("spike", vs, fs, col)


def stalagmite_big():
    _spike(2.25, 0.42, (0, 0, 0), CAVE[0], 1)
    _spike(1.15, 0.24, (0.33, -0.16, 0), CAVE[2], 2)
    _spike(0.8, 0.2, (-0.3, -0.14, 0), CAVE[1], 3)
    _spike(0.5, 0.15, (0.05, -0.38, 0), CAVE[2], 4)
    rock((0.5, 0.45, 0.1), (0, 0, 0.03), CAVE[1], 7, 1)


def stalagmite_small():
    _spike(1.0, 0.27, (0, 0, 0), CAVE[0], 5)
    _spike(0.52, 0.16, (0.25, -0.1, 0), CAVE[2], 6)
    _spike(0.3, 0.12, (-0.2, -0.18, 0), CAVE[1], 7)


def boulders():
    rock((0.56, 0.52, 0.5), (-0.38, 0, 0.36), CAVE[0], 11)
    rock((0.45, 0.42, 0.4), (0.42, -0.12, 0.28), CAVE[1], 12)
    rock((0.28, 0.27, 0.24), (0.04, -0.4, 0.15), CAVE[2], 13)
    rock((0.14, 0.13, 0.11), (0.74, -0.42, 0.06), CAVE[0], 14, 1)


def _node(col, kind):
    rock((0.62, 0.52, 0.52), (-0.28, 0.04, 0.38), CAVE[0], 15)
    rock((0.48, 0.42, 0.4), (0.4, -0.02, 0.27), CAVE[1], 16)
    rock((0.2, 0.2, 0.16), (0.1, -0.44, 0.09), CAVE[2], 17, 1)
    m = C(col, kind)
    for i, (x, y, z, s, tx, ty) in enumerate(((-0.5, -0.38, 0.45, 0.13, 1.1, -0.4), (-0.24, -0.42, 0.62, 0.16, 0.9, 0.1), (-0.1, -0.4, 0.34, 0.12, 1.3, 0.3), (0.24, -0.36, 0.4, 0.13, 1.0, -0.2),
                                              (0.48, -0.34, 0.32, 0.15, 1.0, 0.5), (-0.36, -0.12, 0.88, 0.13, 0.3, -0.3), (0.42, -0.08, 0.62, 0.12, 0.3, 0.3))):
        if kind == "gem":
            shard(s * 2.3, s * 0.62, (x, y + 0.05, z - 0.05), m, (tx, ty), i)
        else:
            rock((s, s * 0.8, s * 0.85), (x, y, z), m, 20 + i, 1)


def node_gold():
    _node("#ffc62e", "flat")


def node_iron():
    _node("#c3ccd8", "flat")


def node_crystal():
    _node("#7ac8ff", "gem")


def minecart():
    zt, zb = 0.8, 0.32
    for sy in (-1, 1):  # flared, iron-bound plank sides
        for i in range(3):
            t = (i + 0.5) / 3
            b((1.12 + 0.22 * t, 0.06, 0.155), (0, sy * (0.31 + 0.09 * t), zb + (zt - zb) * t), (WOOD, C("#8f5c37"), WOOD)[i], 0.012, rot=(-sy * 0.19, 0, 0))
        for x in (-0.42, 0, 0.42):
            b((0.07, 0.03, 0.54), (x, sy * 0.395, 0.56), IRON, 0, rot=(-sy * 0.19, 0, 0))
        b((1.42, 0.07, 0.06), (0, sy * 0.42, zt), IRON, 0.012)
    for sx in (-1, 1):
        b((0.06, 0.72, zt - zb), (sx * 0.62, 0, (zt + zb) / 2), C("#8f5c37"), 0.012, rot=(0, sx * 0.2, 0))
        b((0.07, 0.9, 0.06), (sx * 0.69, 0, zt), IRON, 0.012)
        rod((sx * 0.62, 0, 0.3), (sx * 0.82, 0, 0.3), 0.035, IRON, 6)
        for sy in (-1, 1):
            lathe([(0.17, -0.03), (0.17, 0.01), (0.2, 0.012), (0.2, 0.035)], (sx * 0.38, sy * 0.36, 0.2), IRON, 12, rot=(sy * PI / 2, 0, 0))
            lathe([(0.05, -0.05), (0.05, 0.05)], (sx * 0.38, sy * 0.36, 0.2), STEEL, 7, rot=(PI / 2, 0, 0))
    b((1.2, 0.6, 0.07), (0, 0, 0.3), IRON, 0)
    b((1.22, 0.7, 0.08), (0, 0, 0.7), CAVE[1], 0)
    random.seed(7)
    for i in range(12):
        x, y = random.uniform(-0.5, 0.5), random.uniform(-0.26, 0.26)
        gold = i % 2
        s = random.uniform(0.09, 0.15)
        rock((s, s, s * 0.85), (x, y, 0.77 + 0.1 * (1 - abs(x) * 1.6)), C("#ffc62e", "flat") if gold else CAVE[i % 3], i, 1)


def glowshrooms():
    for x, y, k, t in ((0, 0, 1.0, 0.1), (0.24, -0.13, 0.7, 0.25), (-0.2, -0.17, 0.6, -0.25), (0.08, 0.2, 0.5, 0.1), (-0.12, 0.12, 0.35, -0.1)):
        lathe([(0.045 * k, 0), (0.028 * k, 0.12 * k), (0.032 * k, 0.26 * k)], (x, y, 0), C("#e8f0ff"), 7, rot=(0, t, 0))
        lathe([(0.03 * k, 0.21 * k), (0.15 * k, 0.21 * k), (0.155 * k, 0.24 * k), (0.115 * k, 0.32 * k), (0.03 * k, 0.36 * k)], (x, y, 0), C("#5affd8", "glow"), 10, rot=(0, t, 0))


def bones():
    bone = C("#ece4d0")
    for (p, q) in (((-0.3, -0.1, 0.05), (0.18, 0.1, 0.05)), ((-0.1, 0.2, 0.04), (0.24, -0.2, 0.09))):
        rod(p, q, 0.028, bone, 6)
        d = (Vector(q) - Vector(p)).normalized().cross(Vector((0, 0, 1))) * 0.03
        for e in (p, q):
            for s in (-1, 1):
                ball(0.042, Vector(e) + d * s, bone, n=6)
    ball(0.13, (0.32, 0.16, 0.13), bone, (0.85, 1.05, 0.95), n=9)
    b((0.13, 0.1, 0.08), (0.32, 0.04, 0.05), bone, 0.015)
    for s in (-1, 1):
        ball(0.036, (0.32 + s * 0.05, 0.035, 0.14), C("#241c2c"), n=6)


def pickaxe():
    with moved((0, 0, 0), 0.5):
        rod((-0.42, 0, 0.04), (0.4, 0, 0.07), 0.028, WOOD, 7)
        pts = [(0.37 - 0.13 * (abs(t) ** 2), 0.34 * t, 0.07) for t in (-1, -0.5, 0, 0.5, 1)]
        for p, q in zip(pts, pts[1:]):
            tip = 0.012
            a, c = (tip if abs(p[1]) > 0.3 else 0.042), (tip if abs(q[1]) > 0.3 else 0.042)
            rod(p, q, a, STEEL, 5, c)
        b((0.1, 0.1, 0.09), (0.37, 0, 0.07), IRON, 0.012)


def beam():
    for s in (-1, 1):
        b((0.27, 0.27, 2.5), (s * 2.35, 0, 1.25), C("#7a4c2c"), 0.03)
        b((0.4, 0.4, 0.14), (s * 2.35, 0, 0.07), C("#5f5478"), 0.03)
        b((0.17, 0.17, 0.95), (s * 2.02, 0, 2.12), C("#6c4226"), 0.02, rot=(0, s * -0.8, 0))
        for z in (0.55, 2.2):
            b((0.3, 0.3, 0.06), (s * 2.35, 0, z), IRON, 0)
    b((5.1, 0.3, 0.3), (0, 0, 2.6), C("#7a4c2c"), 0.035)
    rod((0, -0.17, 2.55), (0, -0.17, 2.36), 0.012, IRON, 5)
    lathe([(0.1, 0), (0.03, 0.08)], (0, -0.17, 2.3), IRON, 7)
    lathe([(0.055, 0), (0.08, 0.08), (0.06, 0.17)], (0, -0.17, 2.13), C("#ffc45a", "glow"), 7)
    lathe([(0.09, 0), (0.08, 0.03)], (0, -0.17, 2.1), IRON, 7)


# ------------------------------------------------------------------ plots: crops and decorations
# crop_<id>_young and crop_<id> (ripe) stand on the mound the game draws under them. A full plot is
# 96 crops, so they stay light: a few hundred triangles each.

GOLDLEAF, HUSK, SOILGREEN = C("#f4c94a"), C("#9cc65a"), C("#5a9a36")


def two_sided(name, front, back, faces, col):
    """A thin sheet seen from both sides. mesh() guesses which way an open sheet faces, so put the faces back as given."""
    vs, n = [tuple(v) for v in list(front) + list(back)], len(front)
    fs = list(faces) + [tuple(v + n for v in reversed(f)) for f in faces]
    o = mesh(name, vs, fs, col)
    o.data.clear_geometry()
    o.data.from_pydata(vs, [], fs)
    return o


def leaf(base, tip, w, col, sag=0.0, fold=0.25, face=(0, 0, 1)):
    """A flat, folded leaf from base to tip, its flat side towards `face`; sag bends its middle down."""
    p, q = Vector(base), Vector(tip)
    d = q - p
    side = d.cross(Vector(face))
    side = (side if side.length > 1e-4 else Vector((1, 0, 0))).normalized() * w
    up = side.cross(d).normalized() * w * fold
    vs, rows = [], ((0, 0.25), (0.35, 1), (0.7, 0.8), (1, 0.02))
    for t, k in rows:
        c = p + d * t + Vector((0, 0, -sag * 4 * t * (t - 1)))
        vs += [c - side * k + up * k, c, c + side * k + up * k]
    fs = []
    for i in range(len(rows) - 1):
        a = i * 3
        fs += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]
    back = [v - up.normalized() * 0.006 for v in vs]  # a hair apart, or each side sits in the other's shadow
    return two_sided("leaf", vs, back, fs, col)


def around(n, r, turn=0.0):
    for i in range(n):
        a = turn + i / n * 2 * PI
        yield i, a, r * math.cos(a), r * math.sin(a)


def carrot_top(n, h, spread):
    for i, a, x, y in around(n, spread):
        tip = (x, y, 0.06 + h * (0.85 + 0.15 * (i % 2)))
        rod((x * 0.1, y * 0.1, 0.06), tip, 0.012, LEAF_D, 4, 0.006)
        for k in (0.45, 0.7, 0.95):
            c = Vector(tip) * k
            for s in (-1, 1):
                t = a + s * 1.0
                leaf(c, c + Vector((math.cos(t) * 0.09, math.sin(t) * 0.09, 0.05)), 0.026, LEAF if s > 0 else LEAF_L)


def crop_carrot_young():
    carrot_top(5, 0.26, 0.13)


def crop_carrot():
    carrot_top(7, 0.42, 0.22)
    lathe([(0.14, 0), (0.15, 0.06), (0.11, 0.13), (0.03, 0.15)], (0, 0, 0.05), C("#ff8a2a"), 9)


def wheat_stand(n, h, ripe):
    random.seed(11)
    for i in range(n):
        a, r = i * 2.4, 0.05 + (i % 3) * 0.08
        x, y, z = r * math.cos(a), r * math.sin(a), h * random.uniform(0.88, 1.08)
        tx, ty = x * 1.5, y * 1.5
        rod((x, y, 0.03), (tx, ty, z), 0.011, C("#e0bc58") if ripe else C("#8ac84a"), 4, 0.008)
        leaf((x, y, z * 0.3), (x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), z * 0.55), 0.018, C("#d8b450") if ripe else LEAF_L, 0.04)
        if ripe:
            lathe([(0.012, 0), (0.044, 0.05), (0.036, 0.13), (0.004, 0.21)], (tx, ty, z - 0.02), C("#f6d468") if i % 2 else C("#ecc24e"), 5)


def crop_wheat_young():
    wheat_stand(9, 0.42, False)


def crop_wheat():
    wheat_stand(11, 0.68, True)


def vine(n, r, w):
    for i, a, x, y in around(n, r):
        rod((0, 0, 0.05), (x * 0.8, y * 0.8, 0.14), 0.013, SOILGREEN, 4)
        leaf((x * 0.6, y * 0.6, 0.13), (x * 1.6, y * 1.6, 0.1), w, (LEAF, LEAF_D, LEAF_L)[i % 3], 0.05)


def crop_pumpkin_young():
    vine(6, 0.19, 0.085)
    ball(0.075, (0.06, -0.05, 0.13), C("#c8d84a"), n=7)


def ribbed(r, h, loc, cols, n=8):
    """A pumpkin: lobes round a hollow top."""
    for i, a, x, y in around(n, r * 0.52):
        ball(r * 0.55, (loc[0] + x, loc[1] + y, loc[2]), cols[i % 2], (1, 1, h / (r * 1.1)), n=7)


def crop_pumpkin():
    vine(6, 0.24, 0.1)
    ribbed(0.25, 0.4, (0, 0, 0.23), (C("#ff8a1a"), C("#f27812")))
    rod((0, 0, 0.36), (0.05, 0.02, 0.5), 0.035, SOILGREEN, 5, 0.026)


def crop_strawberry_young():
    for i, a, x, y in around(6, 0.12):
        leaf((x * 0.3, y * 0.3, 0.07), (x * 2.0, y * 2.0, 0.17), 0.055, (LEAF, LEAF_D, LEAF_L)[i % 3], 0.05)
    for i, a, x, y in around(3, 0.14, 0.5):
        ball(0.035, (x, y, 0.22), WHITE, (1, 1, 0.5), n=5)
        ball(0.015, (x, y, 0.24), GOLD, n=5)


def crop_strawberry():
    for i, a, x, y in around(9, 0.13):
        leaf((x * 0.3, y * 0.3, 0.08), (x * 2.2, y * 2.2, 0.14 + 0.12 * (i % 2)), 0.066, (LEAF, LEAF_D, LEAF_L)[i % 3], 0.07)
    for i, a, x, y in around(5, 0.29, 0.35):
        rod((x * 0.4, y * 0.4, 0.16), (x, y, 0.19), 0.008, LEAF_L, 4)
        lathe([(0.004, 0), (0.045, 0.045), (0.062, 0.1), (0.035, 0.13)], (x, y, 0.05), C("#ea2f3c") if i % 2 else C("#d8232f"), 7)
        lathe([(0.055, 0), (0.012, 0.022)], (x, y, 0.172), LEAF_D, 5)


def tomato_plant(h, fruit, r, col):
    rod((0.03, 0.02, 0), (0.03, 0.02, h + 0.12), 0.016, WOOD, 5)
    rod((0, 0, 0.04), (0.01, 0, h), 0.018, SOILGREEN, 5, 0.01)
    n = 9
    for i in range(n):
        a, z = i * 2.4, 0.16 + i / n * (h - 0.16)
        k = 0.27 * (1 - 0.35 * i / n)
        leaf((0, 0, z), (k * math.cos(a), k * math.sin(a), z + 0.02), 0.07, (LEAF, LEAF_D, LEAF_L)[i % 3], 0.05)
    for i in range(fruit):
        a, z = i * 2.4 + 1.1, 0.17 + i / fruit * (h - 0.25)
        x, y = 0.17 * math.cos(a), 0.17 * math.sin(a)
        ball(r, (x, y, z), col if i % 3 else C("#f0602a"), (1, 1, 0.88), n=7)
        lathe([(r * 0.6, 0), (0.008, 0.016)], (x, y, z + r * 0.78), LEAF_D, 5)


def crop_tomato_young():
    tomato_plant(0.5, 3, 0.034, C("#a8c84a"))


def crop_tomato():
    tomato_plant(0.86, 7, 0.07, C("#e2352a"))


def corn_stand(h, ears):
    for i, a, x, y in around(3, 0.13, 0.4):
        k = h * (1, 0.9, 0.96)[i]
        rod((x, y, 0.03), (x * 1.1, y * 1.1, k), 0.026, C("#74b244"), 5, 0.016)
        for j in range(4):
            t, z = a + j * 2.6, k * (0.25 + j * 0.18)
            leaf((x, y, z), (x + 0.26 * math.cos(t), y + 0.26 * math.sin(t), z + 0.03), 0.034, LEAF if j % 2 else C("#62b03e"), 0.09)
        if ears:
            ex, ey = x + 0.055 * math.cos(a), y + 0.055 * math.sin(a)
            tilt = (ex + 0.05 * math.cos(a), ey + 0.05 * math.sin(a), k * 0.56 + 0.26)
            rod((ex, ey, k * 0.56), tilt, 0.05, C("#ffd23a"), 7, 0.022)
            for s in (-1, 1):
                leaf((ex, ey, k * 0.53), (ex + 0.07 * math.cos(a + s * 1.4), ey + 0.07 * math.sin(a + s * 1.4), k * 0.56 + 0.17), 0.045, HUSK)
            for j in range(4):
                t = j / 4 * 2 * PI
                rod((x * 1.1, y * 1.1, k), (x * 1.1 + 0.07 * math.cos(t), y * 1.1 + 0.07 * math.sin(t), k + 0.14), 0.008, C("#e4bc62"), 4)


def crop_corn_young():
    corn_stand(0.68, False)


def crop_corn():
    corn_stand(1.24, True)


def crop_sunflower_young():
    rod((0, 0, 0.03), (0, -0.02, 0.62), 0.022, SOILGREEN, 5)
    for i in range(5):
        a, z = i * 2.4, 0.16 + i * 0.09
        leaf((0, 0, z), (0.2 * math.cos(a), 0.2 * math.sin(a), z + 0.05), 0.065, LEAF if i % 2 else LEAF_D, 0.04)
    ball(0.075, (0, -0.03, 0.65), LEAF_L, n=7)


def crop_sunflower():
    rod((0, 0.02, 0.03), (0, 0, 1.18), 0.03, SOILGREEN, 6, 0.022)
    rod((0, 0, 1.17), (0, -0.07, 1.27), 0.022, SOILGREEN, 5)
    for i in range(6):
        a, z = i * 2.4 + 0.5, 0.24 + i * 0.14
        leaf((0, 0, z), (0.27 * math.cos(a), 0.27 * math.sin(a), z + 0.03), 0.09, LEAF if i % 2 else LEAF_D, 0.06)
    with moved((0, -0.08, 1.28)):
        for ring_, n, r, col in ((0, 13, 0.29, C("#ffb81f")), (1, 13, 0.25, C("#ffd23f"))):
            for i, a, x, z in around(n, r, ring_ * 0.24):
                leaf((x * 0.4, -0.02 * ring_, z * 0.4), (x, -0.02 - 0.03 * ring_, z), 0.046, col, face=(0, -1, 0))
        lathe([(0.135, 0), (0.13, 0.04), (0.07, 0.065), (0.004, 0.07)], (0, 0, 0), C("#5a3320"), 12, rot=(PI / 2, 0, 0))
        ring(0.105, 0.018, (0, -0.045, 0), C("#8a5a2a"), 12, 4, rot=(PI / 2, 0, 0))


def jack_lantern():
    ribbed(0.33, 0.54, (0, 0, 0.28), (C("#ff8a1a"), C("#ef7410")), 10)
    rod((0, 0, 0.48), (0.07, 0.03, 0.68), 0.05, C("#6a8a34"), 6, 0.036)
    lit = C("#ffd95a", "glow")
    for s in (-1, 1):
        extrude([(-0.055, 0), (0.055, 0), (0, 0.095)], 0.03, (s * 0.12, -0.352, 0.33), lit)
    extrude([(-0.17, 0.05), (-0.09, 0.02), (-0.06, 0.055), (-0.02, 0.015), (0.03, 0.05), (0.07, 0.02), (0.17, 0.05), (0.1, -0.05), (0.03, -0.075), (0, -0.04), (-0.04, -0.075), (-0.1, -0.05)], 0.03, (0, -0.362, 0.21), lit)


def campfire():
    for i, a, x, y in around(9, 0.37):
        rock((0.12, 0.1, 0.1), (x, y, 0.05), (STONE, STONE_D, STONE_L)[i % 3], i, 1)
    lathe([(0.3, 0), (0.29, 0.03)], (0, 0, 0), C("#3a322e"), 10)
    for i, a, x, y in around(5, 0.24, 0.3):
        rod((x, y, 0.05), (-x * 0.12, -y * 0.12, 0.36), 0.045, (WOOD, DARK)[i % 2], 6, 0.034)
        ball(0.035, (x * 0.7, y * 0.7, 0.05), C("#ff5a1a", "glow"), n=5)
    flame((0, 0, 0.1), 0.58)
    flame((0.1, 0.05, 0.08), 0.36)
    flame((-0.1, 0.02, 0.08), 0.32)


def beehive():
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod((sx * 0.26, sy * 0.26, 0), (sx * 0.2, sy * 0.2, 0.32), 0.032, DARK, 6)
    b((0.66, 0.62, 0.06), (0, 0, 0.33), WOOD, 0.015)
    prof = (0.25, 0.285, 0.285, 0.255, 0.2, 0.125, 0.05)
    for i, r in enumerate(prof):  # coils of straw rope
        ring(r, 0.056, (0, 0, 0.41 + i * 0.082), C("#ecc062") if i % 2 else C("#dba845"), 14, 6)
    lathe([(0.25, 0.37), (0.28, 0.5), (0.24, 0.72), (0.1, 0.9)], (0, 0, 0), C("#b98a38"), 12)
    lathe([(0.075, 0), (0.07, 0.03)], (0, -0.31, 0.5), C("#33200f"), 10, rot=(PI / 2, 0, 0))
    b((0.2, 0.12, 0.025), (0, -0.36, 0.41), PALE, 0.006)
    for x, y, z in ((0.3, -0.33, 0.72), (-0.27, -0.36, 0.88), (0.1, -0.42, 0.6)):
        ball(0.034, (x, y, z), C("#ffc62a"), (1.35, 1, 1), n=6)
        ring(0.03, 0.009, (x, y, z), C("#2a1c14"), 7, 4, rot=(0, PI / 2, 0))
        for s in (-1, 1):
            leaf((x, y, z + 0.02), (x + 0.02, y + s * 0.05, z + 0.07), 0.02, WHITE)


def windmill():
    n = 10
    lathe([(1.2, 0), (1.22, 0.1), (1.14, 0.16), (1.1, 0.55), (1.16, 0.6), (1.16, 0.68)], (0, 0, 0), STONE, n)
    random.seed(5)
    for i, a, x, y in around(14, 1.13):
        b((0.1, 0.3, 0.16), (x, y, random.choice((0.24, 0.42))), random.choice((STONE_D, STONE_L)), 0.02, rot=(0, 0, a))
    lathe([(1.04, 0.66), (0.86, 1.9), (0.74, 2.8)], (0, 0, 0), C("#f3e8d2"), n)
    for i, a, x, y in around(n, 1):  # timber ribs up the corners
        rod((x * 1.04, y * 1.04, 0.66), (x * 0.75, y * 0.75, 2.8), 0.042, BEAM, 5)
    for r, z in ((0.905, 1.65), (0.76, 2.74)):
        ring(r, 0.05, (0, 0, z), BEAM, n, 5)
    lathe([(0.98, 2.76), (0.9, 2.86), (0.5, 3.38), (0.06, 3.72), (0.004, 3.74)], (0, 0, 0), C("#b8462f"), n)
    for k, (r, z) in enumerate(((0.95, 2.82), (0.74, 3.08), (0.52, 3.37))):
        ring(r, 0.036, (0, 0, z), C("#8f3422"), n, 4)
    ball(0.075, (0, 0, 3.78), GOLD, n=8)
    b((0.62, 0.16, 1.2), (0, -1.0, 0.72), BEAM, 0.02)  # door
    for i in range(4):
        b((0.115, 0.06, 1.06), (-0.18 + i * 0.12, -1.09, 0.68), WOOD if i % 2 else C("#99623a"), 0.008)
    ball(0.032, (0.17, -1.13, 0.68), GOLD, n=6)
    b((0.9, 0.4, 0.12), (0, -1.22, 0.06), STONE_L, 0.02)
    b((0.38, 0.12, 0.42), (0, -0.84, 1.92), BEAM, 0.015)  # window, lit from inside
    b((0.27, 0.05, 0.31), (0, -0.89, 1.92), C("#ffe2a0", "glow"), 0)
    b((0.03, 0.07, 0.31), (0, -0.9, 1.92), BEAM, 0)
    rod((0, -0.5, 2.52), (0, -1.24, 2.52), 0.085, DARK, 8)
    ball(0.13, (0, -1.24, 2.52), IRON, n=8)
    for i in range(4):  # sails: a spar, laths and canvas
        with_a = 0.42 + i * PI / 2
        c, s = math.cos(with_a), math.sin(with_a)
        P = lambda u, v, y: (u * c - v * s, y, 2.52 + u * s + v * c)
        rod(P(0, 0, -1.22), P(1.5, 0, -1.22), 0.036, BEAM, 5, 0.024)
        vs = [P(0.34, 0.03, -1.21), P(1.46, 0.03, -1.21), P(1.46, 0.36, -1.13), P(0.34, 0.36, -1.13)]
        two_sided("sail", vs, [(x, y + 0.012, z) for x, y, z in vs], [(0, 1, 2, 3)], CANVAS)
        for k in range(5):
            u = 0.34 + k * 0.28
            rod(P(u, 0, -1.235), P(u, 0.37, -1.15), 0.014, WOOD, 4)
        rod(P(0.34, 0.37, -1.145), P(1.46, 0.37, -1.145), 0.014, WOOD, 4)


ALL = [barrel, crate, sack, cannon, rope_coil, anchor, chest, bollard, buoy, palm, bush, stump_tall, stump_short, log, boulder, crystal, signpost,
       fence_bay, fence_post, gate_pillar, plot_sign, streetlamp, fountain, well, bench, planter, banner, cave_entrance, pirate_ship, sloop, rowboat,
       altar, clubhouse, scarecrow, craft_table, shelf, fireplace, bed, table, crystal_blue, crystal_purple, stalagmite_big, stalagmite_small,
       boulders, node_gold, node_iron, node_crystal, minecart, glowshrooms, bones, pickaxe, beam,
       crop_carrot_young, crop_carrot, crop_wheat_young, crop_wheat, crop_pumpkin_young, crop_pumpkin, crop_strawberry_young, crop_strawberry,
       crop_tomato_young, crop_tomato, crop_corn_young, crop_corn, crop_sunflower_young, crop_sunflower, jack_lantern, campfire, beehive, windmill]
if "--only" in ARGV:  # name,name: just these, for a quick look (write it somewhere else, not over props.glb)
    _only = ARGV[ARGV.index("--only") + 1].split(",")
    ALL = [f for f in ALL if f.__name__ in _only]


# ------------------------------------------------------------------ bake + export

def out_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True  # the exporter only writes colours a material uses
    n = m.node_tree.nodes.new("ShaderNodeVertexColor")
    n.layer_name = "Col"
    m.node_tree.links.new(n.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    return m


def bake_ao(o):
    a = o.data.color_attributes.new("ao", "FLOAT_COLOR", "CORNER")
    o.data.color_attributes.active_color = a
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="AO")
    buf = np.empty(len(o.data.loops) * 4, np.float32)
    o.data.color_attributes["ao"].data.foreach_get("color", buf)
    o.data.color_attributes.remove(o.data.color_attributes["ao"])
    return buf.reshape(-1, 4)[:, 0]


def make(fn, mats):
    """Build one prop; returns its meshes."""
    PARTS.clear()
    random.seed(1)
    fn()
    bpy.context.view_layer.update()
    kinds = {}
    for o in PARTS:
        k = o.data.materials[0]["kind"]
        kinds.setdefault("solid" if k == "flat" else k, []).append(o)
    out = []
    for kind, objs in kinds.items():
        o = join(objs, fn.__name__ + ("" if kind == "solid" else f"__{kind}"))
        slots = [m for m in o.data.materials]
        if kind == "solid":
            bpy.ops.object.shade_auto_smooth(angle=math.radians(50))
            bpy.ops.object.convert(target="MESH")
            facet = [m["kind"] == "flat" for m in slots]
            for p in o.data.polygons:
                if facet[p.material_index]:
                    p.use_smooth = False
        else:
            bpy.ops.object.shade_flat()
        out.append((kind, o, slots))
    for kind, o, slots in out:
        base = [hexc(m["hex"]) for m in slots]
        if kind == "solid":
            ao = bake_ao(o)
            idx = [p.material_index for p in o.data.polygons for _ in p.loop_indices]
            shade = 0.5 + 0.5 * ao
            a = o.data.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
            cols = np.ones((len(idx), 4), np.float32)
            cols[:, :3] = np.array(base)[idx, :3] * shade[:, None]
            a.data.foreach_set("color", cols.ravel())
            o.data.color_attributes.active_color = a
            o.data.color_attributes.render_color_index = 0
        else:  # lit shapes: a shade darker underneath, so they still read as solid
            paint(o, lambda p: [c * (0.85 + 0.15 * p.normal.z) for c in base[p.material_index][:3]])
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.materials.clear()
        o.data.materials.append(mats[kind])
    return [o for _, o, _ in out]


hexc = town.hexc


def contact_sheet(groups):
    s = bpy.context.scene
    cols, cell = 9, 3.4
    for i, objs in enumerate(groups):
        lo = [min(min((o.matrix_world @ v.co)[k] for v in o.data.vertices) for o in objs) for k in range(3)]
        hi = [max(max((o.matrix_world @ v.co)[k] for v in o.data.vertices) for o in objs) for k in range(3)]
        k = min(2.6 / max(hi[0] - lo[0], hi[1] - lo[1], (hi[2] - lo[2]) * 0.95), 2.4)
        M = Matrix.Translation(((i % cols) * cell, -(i // cols) * cell * 1.35, 0)) @ Matrix.Rotation(0.5, 4, "Z") @ Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
        for o in objs:
            o.hide_render = False
            o.matrix_world = M
    rows = math.ceil(len(groups) / cols)
    cx, cy = (cols - 1) * cell / 2, -(rows - 1) * cell * 1.35 / 2
    bpy.ops.mesh.primitive_plane_add(size=200, location=(cx, cy, -0.01))
    bpy.context.object.data.materials.append(town.plain("floor", "#b9c2b0"))
    s.world = bpy.data.worlds.new("sky")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs["Color"].default_value = hexc("#cfe0f0")
    s.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    bpy.ops.object.light_add(type="SUN", rotation=(0.75, 0.1, -0.6))
    bpy.context.object.data.energy = 2.6
    s.view_settings.view_transform = "Standard"
    s.cycles.samples, s.cycles.use_denoising = 12, True
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale = "ORTHO", cols * cell + 0.6
    d = Vector((0, 0.72, -0.69))
    cam.location = Vector((cx, cy, 1.0)) - d * 60
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    s.camera = cam
    s.render.resolution_x, s.render.resolution_y = 1980, int(1980 * (rows * 1.35 * 0.72 + 0.35) / cols)
    s.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 32
scene.render.bake.target = "VERTEX_COLORS"
scene.world = bpy.data.worlds.new("w")
scene.world.light_settings.distance = 0.6
mats = {k: out_material(k) for k in ("solid", "glow", "gem")}
groups = []
for fn in ALL:
    objs = make(fn, mats)
    for o in objs:
        o.hide_render = True  # out of the next one's occlusion
    groups.append(objs)
    print(f"PROP {fn.__name__}: " + ", ".join(f"{o.name} {sum(len(p.vertices) - 2 for p in o.data.polygons)}" for o in objs))
bpy.ops.object.select_all(action="DESELECT")
for objs in groups:
    for o in objs:
        o.select_set(True)
OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_vertex_color="ACTIVE", export_texcoords=False)
print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")
if SHEET:
    contact_sheet(groups)
