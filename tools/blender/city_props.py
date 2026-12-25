"""Street and room props of Highcrown, the capital (game/world3d/capital.js), in one .glb.

Same conventions as props.py, whose shapes, colours, occlusion bake and contact sheet are reused here:
vertex-coloured, no textures, <name> (toon shaded) and <name>__glow (unlit), origin on the ground at
the footprint's centre, 1 unit = 1 tile, front -Y here (+Z in Three.js).

    blender -b -P tools/blender/city_props.py -- game/assets3d/props_city.glb                      all of them
    blender -b -P tools/blender/city_props.py -- <out>.glb --sheet <image.png> [--only a,b,c]      plus a contact sheet

wall_banner and stained_window lie flat against the back edge of their tile (y = +0.5, -Z in the game).
"""
import math
import random
import sys
from contextlib import contextmanager
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# props.py builds and exports as soon as it is run, so take only its definitions
_defs, _run, _ = (HERE / "props.py").read_text().partition("\nbpy.ops.wm.read_factory_settings(use_empty=True)\nscene = ")
assert _run, "props.py no longer ends in its build loop; update city_props.py"
KIT = {"__name__": "props_kit", "__file__": str(HERE / "props.py")}
exec(compile(_defs, "props.py", "exec"), KIT)
C, b, rod, ring, rock, flame, ball = (KIT[k] for k in ("C", "b", "rod", "ring", "rock", "flame", "ball"))
town, PARTS, OUT, SHEET, ARGV = (KIT[k] for k in ("town", "PARTS", "OUT", "SHEET", "ARGV"))
extrude, lathe, mesh, moved = town.extrude, town.lathe, town.mesh, town.moved
ONLY = ARGV[ARGV.index("--only") + 1].split(",") if "--only" in ARGV else None
PI = math.pi

WOOD, WOOD_B, DARK, PALE, BEAM = C("#a56b3e"), C("#b37a49"), C("#6a4426"), C("#c99560"), C("#5a3a22")
IRON, STEEL, STEEL_D, GOLD, GOLD_D = C("#383a42"), C("#a9b3be"), C("#7f8995"), C("#e0b048"), C("#b98a30")
STONE, STONE_D, STONE_L = C("#a29d92"), C("#857f75"), C("#bdb7aa")
LEAF, LEAF_D, LEAF_L = C("#4fae3e"), C("#3c9436"), C("#69c24e")
ROPE, WHITE, CREAM, PARCH = C("#d3b27c"), C("#f4efe4"), C("#f2ead8"), C("#efe0b6")
WATER = C("#5a9ae0")
ROYAL, ROYAL_D, CRIMSON = C("#2f55b0"), C("#24428c"), C("#a8323a")
STRAW, STRAW_D, STRAW_L = C("#dcb650", "flat"), C("#c39a3c", "flat"), C("#ecca6c", "flat")
CANDLE, FLAME, FLAME_IN = C("#f6ecd0"), C("#ff9a35", "glow"), C("#ffe08a", "glow")


# ------------------------------------------------------------------ cheap shapes

def raw(polys, col):
    """Faces exactly as given, wound counter-clockwise seen from the side that shows."""
    vs, fs = [], []
    for p in polys:
        fs.append(tuple(range(len(vs), len(vs) + len(p))))
        vs += [tuple(v) for v in p]
    me = bpy.data.meshes.new("raw")
    me.from_pydata(vs, [], fs)
    o = bpy.data.objects.new("raw", me)
    bpy.context.collection.objects.link(o)
    me.materials.append(col())
    PARTS.append(o)
    return o


def cloth(polys, col, thick=0.012):
    """The same with a back a little behind the front: cloth and paper, seen from both sides."""
    both = []
    for p in polys:
        p = [Vector(v) for v in p]
        n = (p[1] - p[0]).cross(p[2] - p[0]).normalized() * thick
        both += [p, [v - n for v in reversed(p)]]
    return raw(both, col)


def tube(profile, loc, col, n=12, rot=(0, 0, 0)):
    """lathe() without the end caps, outside only."""
    ang = [2 * PI * i / n for i in range(n)] + [0]
    pt = lambda k, i: (profile[k][0] * math.cos(ang[i]), profile[k][0] * math.sin(ang[i]), profile[k][1])
    vs = [pt(k, i) for k in range(len(profile)) for i in range(n)]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(profile) - 1) for i in range(n)]
    me = bpy.data.meshes.new("tube")
    me.from_pydata(vs, [], fs)
    o = bpy.data.objects.new("tube", me)
    o.location, o.rotation_euler = loc, rot
    bpy.context.collection.objects.link(o)
    me.materials.append(col())
    PARTS.append(o)
    return o


def pip(r, loc, col, scale=(1, 1, 1)):
    """A 20-triangle ball, for fruit, flowers, knobs and heads."""
    return town.sphere(r, loc, col, scale)


def bar(size, loc, col, rot=(0, 0, 0)):
    return b(size, loc, col, 0, rot)


@contextmanager
def placed(M):
    first = len(PARTS)
    yield
    bpy.context.view_layer.update()
    for o in PARTS[first:]:
        o.matrix_world = M @ o.matrix_world


def at(x, y, z, rx=0.0, ry=0.0, rz=0.0, s=1.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Scale(s, 4)


def crown(loc, s, thick=0.03, col=GOLD):
    """The city's badge, flat to the front; s is its width."""
    x, y, z = loc
    pts = [(-0.4, 0), (0.4, 0), (0.5, 0.52), (0.23, 0.26), (0, 0.66), (-0.23, 0.26), (-0.5, 0.52)]
    extrude([(px * s, pz * s) for px, pz in pts], thick, loc, col)
    for px, pz in ((-0.5, 0.55), (0, 0.7), (0.5, 0.55)):
        pip(0.075 * s, (x + px * s, y, z + pz * s), col, (1, 0.6, 1))


def candle(loc, h=0.16, r=0.028):
    x, y, z = loc
    lathe([(r, 0), (r * 0.9, h)], loc, CANDLE, 6)
    lathe([(0.012, 0), (0.026, 0.035), (0.003, 0.11)], (x, y, z + h + 0.004), FLAME_IN, 5)


def tankard(loc, turn=0.0):
    with moved(loc, turn):
        tube([(0.062, 0), (0.055, 0.15)], (0, 0, 0), WOOD_B, 7)
        tube([(0.066, 0.1), (0.064, 0.125)], (0, 0, 0), IRON, 7)
        lathe([(0.058, 0.145), (0.05, 0.185)], (0, 0, 0), WHITE, 6)
        for size, x, z in (((0.05, 0.02, 0.02), 0.08, 0.125), ((0.02, 0.02, 0.09), 0.1, 0.08), ((0.05, 0.02, 0.02), 0.08, 0.035)):
            bar(size, (x, 0, z), IRON)


def goblet(loc):
    lathe([(0.04, 0), (0.012, 0.03), (0.012, 0.08), (0.045, 0.16)], loc, GOLD, 5)


def keg(r, h, loc, rot):
    """A cask of open bands: staves, hoops, and a recessed head at each end."""
    with placed(at(*loc) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[0], 4, "X")):
        tube([(r * 0.78, -h / 2), (r * 0.84, -h / 2), (r * 0.97, -h * 0.2), (r * 0.97, h * 0.2), (r * 0.84, h / 2), (r * 0.78, h / 2)], (0, 0, 0), WOOD, 12)
        for t in (-0.42, -0.2, 0.2, 0.42):
            k = r * (0.98 if abs(t) < 0.3 else 0.885) + 0.008
            tube([(k, t * h - 0.022), (k, t * h + 0.022)], (0, 0, 0), IRON, 12)
        lathe([(r * 0.8, -h * 0.47), (r * 0.8, h * 0.47)], (0, 0, 0), DARK, 12)


def sword(M, l=0.95):
    with placed(M):  # point down from the guard at the origin, flat to the front
        extrude([(-0.035, 0), (0.035, 0), (0.028, -l + 0.12), (0, -l), (-0.028, -l + 0.12)], 0.018, (0, 0, 0), STEEL)
        bar((0.24, 0.045, 0.04), (0, 0, 0.015), GOLD)
        rod((0, 0, 0.03), (0, 0, 0.19), 0.02, DARK, 5)
        pip(0.034, (0, 0, 0.21), GOLD)


# ------------------------------------------------------------------ the streets

def flower_bed():
    b((1.9, 0.86, 0.14), (0, 0, 0.07), STONE_D, 0.02)
    for s in (-1, 1):
        for i in range(4):
            bar((0.45, 0.13, 0.13 + 0.012 * (i % 2)), (-0.7 + i * 0.466, s * 0.385, 0.2), (STONE, STONE_L)[(i + (s > 0)) % 2])
        bar((0.13, 0.66, 0.135), (s * 0.87, 0, 0.2), STONE)
    bar((1.62, 0.64, 0.1), (0, 0, 0.19), C("#4a3322"))
    for i in range(8):
        rock((0.24, 0.19, 0.15), (-0.62 + (i % 4) * 0.41, -0.15 + (i // 4) * 0.3, 0.31 + 0.05 * (i // 4)), (LEAF, LEAF_D, LEAF_L)[i % 3], i, 1)
    cols = [C(c) for c in ("#f2587c", "#ffd84f", "#ffffff", "#a071e0")]
    for i in range(14):
        x, y = -0.7 + (i % 7) * 0.233, (-0.2, 0.13)[i // 7] + random.uniform(-0.05, 0.05)
        pip(0.066, (x, y, 0.47 + 0.09 * (i // 7) + random.uniform(-0.03, 0.03)), cols[(i * 3 + i // 7) % 4], (1, 1, 0.75))


def well():
    tube([(0.92, 0), (0.92, 0.1), (0.8, 0.12), (0.8, 0.66), (0.9, 0.68), (0.9, 0.8), (0.58, 0.8), (0.56, 0.45)], (0, 0, 0), STONE, 12)
    for i in range(12):  # a few proud stones round the drum
        a = 2 * PI * (i + 0.5) / 12
        if i % 4 != 3:
            bar((0.05, 0.3, 0.17), (0.775 * math.cos(a), 0.775 * math.sin(a), (0.24, 0.42, 0.56)[i % 3]), (STONE_L, STONE_D)[i % 2], rot=(0, 0, a))
    raw([[(0.57 * math.cos(2 * PI * i / 12), 0.57 * math.sin(2 * PI * i / 12), 0.52) for i in range(12)]], WATER)
    for s in (-1, 1):
        b((0.13, 0.15, 1.5), (s * 0.72, 0, 1.5), BEAM, 0.015)
        bar((0.08, 0.08, 0.5), (s * 0.55, 0, 2.05), BEAM, rot=(0, s * -0.8, 0))
        bar((0.09, 1.2, 0.09), (s * 0.72, 0, 2.2), BEAM)
        extrude([(-0.72, 2.12), (0.72, 2.12), (0, 2.72)], 0.05, (s * 0.72, 0, 0), WOOD, rot=(0, 0, PI / 2))
        for i in range(3):  # blue tiled roof
            t = (i + 0.5) / 3
            for j in range(3):
                bar((0.61, 0.36, 0.05), (-0.62 + j * 0.62, s * (0.03 + t * 0.8), 2.79 - t * 0.66), (ROYAL, C("#3a62bd"), ROYAL_D)[(i * 2 + j) % 3], rot=(-s * 0.63, 0, 0))
    rod((-0.96, 0, 2.82), (0.96, 0, 2.82), 0.055, ROYAL_D, 6)
    for s in (-1, 1):
        pip(0.06, (s * 0.94, 0, 2.86), GOLD)
    rod((-0.8, 0, 1.55), (0.86, 0, 1.55), 0.05, WOOD, 7)
    rod((-0.2, 0, 1.55), (0.2, 0, 1.55), 0.085, ROPE, 8)
    rod((0.86, 0, 1.55), (0.86, -0.24, 1.42), 0.022, IRON, 5)
    rod((0.86, -0.24, 1.42), (0.98, -0.24, 1.42), 0.03, WOOD, 5)
    rod((0, -0.08, 1.55), (0, -0.08, 1.22), 0.014, ROPE, 5)
    tube([(0.1, 0), (0.14, 0.24), (0.115, 0.24), (0.09, 0.04)], (0, -0.08, 0.92), WOOD_B, 8)  # the bucket
    tube([(0.127, 0.13), (0.133, 0.17)], (0, -0.08, 0.92), IRON, 8)
    for s in (-1, 1):
        rod((s * 0.13, -0.08, 1.15), (0, -0.08, 1.25), 0.011, IRON, 4)


def _tray(x, y, z, w, d, fill, turn=0.0):
    """A shallow box tipped to the front; fill(i, j, u, v) sets goods on its bed."""
    with placed(at(x, y, z, 0.28, 0, turn)):
        bar((w, d, 0.1), (0, 0, 0.05), DARK)
        for s in (-1, 1):
            bar((w + 0.05, 0.03, 0.14), (0, s * d / 2, 0.07), PALE)
            bar((0.03, d, 0.14), (s * w / 2, 0, 0.07), PALE)
        fill()


def _tent(color, dark, goods):
    main, shade = C(color), C(dark)
    P, E, EZ, TOP, n = 1.16, 1.42, 2.0, 2.66, 5  # post spacing, eave reach and height, peak, stripes a side
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod((sx * P, sy * P, 0), (sx * P, sy * P, EZ + 0.02), 0.05, WOOD, 6)
    outer, white, under, hang, hang_w = [], [], [], [], []
    ease = lambda k: (E + (0.0 - E) * k, EZ + (TOP - EZ) * (k ** 1.35))  # the canvas sags between eave and peak
    for t in range(4):
        R = Matrix.Rotation(t * PI / 2, 4, "Z")
        for i in range(n):
            a, c = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
            rows = []
            for k in (0, 0.5, 1):
                e, z = ease(k)
                rows.append([R @ Vector((a * e, -e, z)), R @ Vector((c * e, -e, z))])
            q = [[rows[0][0], rows[0][1], rows[1][1], rows[1][0]], [rows[1][0], rows[1][1], rows[2][0]]]
            (white if (i + t) % 2 else outer).extend(q)
            under.extend([[v - Vector((0, 0, 0.03)) for v in reversed(p)] for p in q])
            y = -E - 0.004
            flap = [R @ Vector(v) for v in ((a * E, y, EZ - 0.17), ((a * 0.5 + c * 0.5) * E, y, EZ - 0.27), (c * E, y, EZ - 0.17), (c * E, y, EZ + 0.01), (a * E, y, EZ + 0.01))]
            (hang_w if (i + t) % 2 else hang).append(flap)
    raw(outer, main), raw(white, CREAM), raw(under, C("#d9ccb0")), cloth(hang, main), cloth(hang_w, CREAM)
    rod((0, 0, TOP - 0.05), (0, 0, TOP + 0.2), 0.025, WOOD, 5)
    pip(0.06, (0, 0, TOP + 0.2), GOLD)
    # the counter across the open front, a back cloth and a shelf behind
    bar((2.4, 0.62, 0.07), (0, -0.92, 0.84), WOOD_B)
    bar((2.24, 0.5, 0.8), (0, -0.9, 0.4), DARK)
    cloth([[(-1.17, -1.24, 0.42), (1.17, -1.24, 0.42), (1.17, -1.24, 0.86), (-1.17, -1.24, 0.86)]], shade)
    raw([[(x0, -1.247, 0.42), (x0 + 0.234, -1.247, 0.42), (x0 + 0.234, -1.247, 0.86), (x0, -1.247, 0.86)] for x0 in (-0.936, -0.468, 0.0, 0.468, 0.936 - 0.001)], main)
    cloth([[(-P, P, 0.1), (P, P, 0.1), (P, P, EZ + 0.08), (-P, P, EZ + 0.08)]], shade, 0.02)
    bar((2.2, 0.36, 0.06), (0, 0.92, 1.05), WOOD)
    for s in (-1, 1):
        bar((0.07, 0.34, 1.02), (s * 0.95, 0.92, 0.51), DARK)
    goods()


def market_tent_red():  # fruit
    def goods():
        for x, col, r in ((-0.8, "#d8342e", 0.075), (-0.27, "#f08a24", 0.075), (0.27, "#7cc23a", 0.075), (0.8, "#7a3f9a", 0.05)):
            def fill(col=C(col), r=r):
                for i in range(3):
                    for j in range(2):
                        pip(r * 1.12, (-0.145 + i * 0.145, -0.1 + j * 0.19, 0.13 + random.uniform(0, 0.02)), col)
            _tray(x, -0.93, 0.89, 0.46, 0.44, fill)
        for x, c in ((-0.6, "#e8c23a"), (0, "#4c9a3c"), (0.6, "#e8c23a")):
            pip(0.17, (x, 0.9, 1.23), C(c), (1.15, 1, 0.95))
        with moved((0.0, -0.1, 0)):
            tube([(0.2, 0), (0.27, 0.34), (0.24, 0.34), (0.2, 0.24)], (0.7, 0.2, 0), PALE, 8)
            for i in range(5):
                pip(0.1, (0.7 + 0.13 * math.cos(i * 1.26), 0.2 + 0.13 * math.sin(i * 1.26), 0.36), C("#d8342e"))
    _tent("#c93a34", "#97282a", goods)


def market_tent_blue():  # the fishmonger
    fish_c = [C(c) for c in ("#8fb4cc", "#e08a72", "#a9b6be")]

    def fish(x, y, z, turn, col, s=1.0):
        with placed(at(x, y, z, 0, 0, turn, s)):
            lathe([(0.012, -0.17), (0.06, -0.05), (0.05, 0.08), (0.008, 0.17)], (0, 0, 0), col, 5, rot=(0, PI / 2, 0))
            extrude([(-0.13, 0.0), (-0.25, 0.07), (-0.21, 0.0), (-0.25, -0.07)], 0.02, (0, 0, 0), col, rot=(PI / 2, 0, 0))

    def goods():
        for k, x in enumerate((-0.74, 0, 0.74)):
            def fill(k=k):
                bar((0.6, 0.4, 0.05), (0, 0, 0.11), C("#dcecf4"))
                for i in range(3):
                    fish(0.03, -0.13 + i * 0.13, 0.17, 0.12 * (i - 1) + (PI if (i + k) % 2 else 0), fish_c[(i + k) % 3], 1.15)
            _tray(x, -0.93, 0.89, 0.66, 0.46, fill)
        rod((-0.9, 0.2, 1.75), (0.9, 0.2, 1.75), 0.02, ROPE, 5)  # drying line
        for i in range(4):
            with placed(at(-0.66 + i * 0.44, 0.2, 1.52, 0, PI / 2)):
                fish(0, 0, 0, 0, fish_c[i % 3], 1.2)
        for x in (-0.55, 0.5):
            tube([(0.17, 0), (0.2, 0.3), (0.17, 0.3), (0.15, 0.1)], (x, 0.9, 1.08), WOOD, 8)
            lathe([(0.17, 0.24), (0.1, 0.34)], (x, 0.9, 1.08), C("#dcecf4"), 7)
    _tent("#2f62b8", "#234888", goods)


def market_tent_green():  # cloth and pots
    def goods():
        cols = [C(c) for c in ("#b03a48", "#e0b048", "#3f6ab8", "#7a4aa0", "#4a9a78", "#e8dcc0")]
        for i in range(5):  # bolts of cloth on the counter, two more on top
            rod((-1.0 + i * 0.2, -1.15, 0.96), (-1.0 + i * 0.2, -0.68, 0.96), 0.085, cols[i], 8)
        for i in range(3):
            rod((-0.9 + i * 0.2, -1.12, 1.11), (-0.9 + i * 0.2, -0.7, 1.11), 0.085, cols[(i + 3) % 6], 8)
        for x, c, s in ((0.3, "#c4693c", 1), (0.62, "#4d7fae", 0.8), (0.92, "#d9a15a", 1.05)):
            lathe([(0.08 * s, 0), (0.15 * s, 0.12 * s), (0.13 * s, 0.22 * s), (0.06 * s, 0.29 * s), (0.085 * s, 0.34 * s)], (x, -0.93, 0.875), C(c), 9)
        for i in range(6):  # folded piles on the shelf
            b((0.46, 0.28, 0.1), (-0.62 + (i % 3) * 0.62, 0.92, 1.13 + 0.105 * (i // 3)), cols[(i * 2 + i // 3) % 6], 0.02)
        for x, c in ((-0.55, cols[0]), (0.05, cols[2]), (0.65, cols[1])):  # lengths hung at the back
            cloth([[(x - 0.2, 1.06, 1.4), (x + 0.2, 1.06, 1.4), (x + 0.2, 1.06, 2.02), (x - 0.2, 1.06, 2.02)]], c)
    _tent("#3f8f4a", "#2c6a38", goods)


def market_tent_gold():  # bread and cheese
    crust, crust_l, cheese = C("#c07a35"), C("#d99a4e"), C("#f0c44c")

    def goods():
        def loaves():
            for i in range(3):
                pip(0.1, (-0.2 + i * 0.2, -0.09, 0.15), crust, (0.95, 1.1, 0.75))
                pip(0.1, (-0.2 + i * 0.2, 0.12, 0.17), crust_l, (0.95, 1.1, 0.75))

        def sticks():
            for i in range(5):
                rod((-0.2 + i * 0.1, -0.2, 0.15), (-0.2 + i * 0.1, 0.22, 0.17), 0.045, (crust_l, crust)[i % 2], 6)
        _tray(-0.8, -0.93, 0.89, 0.62, 0.46, loaves)
        _tray(-0.08, -0.93, 0.89, 0.56, 0.46, sticks)
        lathe([(0.2, 0), (0.21, 0.03), (0.21, 0.13), (0.2, 0.16)], (0.48, -0.92, 0.875), cheese, 10)
        lathe([(0.15, 0), (0.15, 0.12)], (0.5, -0.92, 1.035), C("#e6a63a"), 10)
        extrude([(0, 0), (0.26, 0.05), (0.26, -0.05)], 0.14, (0.8, -1.0, 0.945), cheese, rot=(PI / 2, 0, -0.5))
        lathe([(0.12, 0), (0.12, 0.1)], (0.98, -0.8, 0.875), C("#c8432f"), 9)
        for i in range(6):
            pip(0.13, (-0.8 + i * 0.32, 0.92, 1.16), (crust, crust_l)[i % 2], (1.05, 1, 0.75))
        for x in (-0.7, 0.72):  # flour sacks
            lathe([(0.2, 0), (0.25, 0.12), (0.22, 0.38), (0.09, 0.48), (0.13, 0.56)], (x, 0.1, 0), C("#e3d2a8"), 8)
    _tent("#dba332", "#a87522", goods)


def cart():
    for s in (-1, 1):
        with placed(at(-0.05, s * 0.4, 0.37, PI / 2)):
            tube([(0.3, 0.03), (0.3, -0.03), (0.37, -0.03), (0.37, 0.03), (0.3, 0.03)], (0, 0, 0), IRON, 12)
            for k in range(4):
                bar((0.62, 0.05, 0.03), (0, 0, 0), WOOD_B, rot=(0, 0, k * PI / 4))
            lathe([(0.07, -0.05), (0.07, 0.05)], (0, 0, 0), DARK, 7)
        b((1.2, 0.05, 0.24), (-0.1, s * 0.31, 0.66), WOOD, 0.012, rot=(-s * 0.12, 0, 0))
        bar((1.24, 0.06, 0.05), (-0.1, s * 0.33, 0.8), DARK)
        for x in (-0.6, 0.4):
            bar((0.06, 0.04, 0.34), (x, s * 0.345, 0.67), DARK)
        rod((0.45, s * 0.26, 0.5), (0.97, s * 0.2, 0.4), 0.03, WOOD_B, 6)
    rod((-0.05, -0.42, 0.37), (-0.05, 0.42, 0.37), 0.035, DARK, 6)
    b((1.22, 0.6, 0.06), (-0.1, 0, 0.53), WOOD_B, 0.01)
    bar((0.05, 0.6, 0.24), (-0.71, 0, 0.66), WOOD)
    bar((0.05, 0.6, 0.18), (0.51, 0, 0.62), WOOD)
    bar((0.05, 0.05, 0.42), (0.8, 0, 0.22), DARK)  # its rest
    bar((0.05, 0.44, 0.05), (0.8, 0, 0.42), DARK)
    lathe([(0.17, 0), (0.24, 0.12), (0.2, 0.34), (0.07, 0.44), (0.11, 0.51)], (-0.42, 0.02, 0.56), C("#d8c08c"), 8)
    lathe([(0.17, 0), (0.23, 0.12), (0.19, 0.3), (0.07, 0.38), (0.11, 0.45)], (0.0, 0.06, 0.56), C("#c9ac74"), 8)
    for i in range(6):
        pip(0.09, (0.28 + 0.13 * (i % 2), -0.2 + 0.18 * (i // 2), 0.64 + 0.05 * (i % 2)), C(("#f08a24", "#4c9a3c")[i % 3 == 2]))


def _crate(loc, s, turn, tone):
    with moved(loc, turn):
        bar((s * 0.94,) * 3, (0, 0, s / 2), (WOOD, PALE, WOOD_B)[tone])
        e = 0.07
        for u in (-1, 1):
            for v in (-1, 1):
                k = s / 2 - e / 2
                bar((e, e, s), (u * k, v * k, s / 2), DARK)
                bar((s - 0.1, e, e), (0, u * k, s / 2 + v * k), DARK)
                bar((e, s - 0.1, e), (u * k, 0, s / 2 + v * k), DARK)


def crate_stack():
    _crate((-0.2, 0.18, 0), 0.52, 0.06, 0)
    _crate((0.27, -0.2, 0), 0.4, -0.18, 1)
    _crate((-0.16, 0.16, 0.52), 0.42, 0.35, 2)
    lathe([(0.12, 0), (0.16, 0.08), (0.13, 0.24), (0.05, 0.3), (0.08, 0.35)], (-0.27, -0.3, 0), C("#d8c08c"), 8)


def notice_board():
    for s in (-1, 1):
        b((0.12, 0.12, 2.0), (s * 0.78, 0, 1.0), BEAM, 0.015)
        bar((0.24, 0.24, 0.12), (s * 0.78, 0, 0.06), STONE_D)
        bar((0.07, 0.44, 0.07), (s * 0.78, 0, 1.92), BEAM)
        bar((1.9, 0.34, 0.05), (0, s * 0.14, 2.06), (ROYAL, ROYAL_D)[s > 0], rot=(-s * 0.55, 0, 0))
    rod((-0.96, 0, 2.17), (0.96, 0, 2.17), 0.04, ROYAL_D, 6)
    for i in range(4):
        bar((1.46, 0.06, 0.25), (0, 0, 0.86 + i * 0.26), (WOOD, WOOD_B)[i % 2])
    bar((1.5, 0.1, 0.07), (0, 0, 0.71), DARK)
    bar((1.5, 0.1, 0.07), (0, 0, 1.8), DARK)
    for x, z, w, h, r, c in ((-0.46, 1.38, 0.36, 0.5, 0.05, PARCH), (0.0, 1.22, 0.4, 0.62, -0.03, WHITE), (0.46, 1.48, 0.34, 0.36, 0.08, PARCH), (0.47, 1.02, 0.32, 0.34, -0.09, CREAM), (-0.48, 0.96, 0.32, 0.24, -0.04, WHITE)):
        with placed(at(x, -0.045, z, 0, r)):
            cloth([[(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]], c, 0.008)
            raw([[(-w * 0.34, -0.006, h * q - 0.012), (w * (0.34 - 0.2 * (k % 2)), -0.006, h * q - 0.012), (w * (0.34 - 0.2 * (k % 2)), -0.006, h * q + 0.012), (-w * 0.34, -0.006, h * q + 0.012)]
                 for k, q in enumerate((0.2, 0.05, -0.1, -0.25))], C("#8a7452"))
            pip(0.024, (0, -0.012, h * 0.42), CRIMSON)
    crown((0, -0.06, 1.56), 0.2, 0.02)


def street_lantern():
    lathe([(0.24, 0), (0.24, 0.1), (0.16, 0.16), (0.13, 0.42), (0.16, 0.47), (0.07, 0.54)], (0, 0, 0), IRON, 8)
    lathe([(0.055, 0.5), (0.042, 2.05), (0.085, 2.1), (0.05, 2.15), (0.13, 2.22)], (0, 0, 0), IRON, 7)
    ring(0.062, 0.02, (0, 0, 1.3), GOLD_D, 8, 4)
    for s in (-1, 1):  # a scrolled cross-arm
        for p, q in (((0, 1.82), (0.2, 1.88)), ((0.2, 1.88), (0.27, 1.98)), ((0.27, 1.98), (0.2, 2.04))):
            rod((s * p[0], 0, p[1]), (s * q[0], 0, q[1]), 0.018, IRON, 4)
    lathe([(0.1, 0), (0.155, 0.32)], (0, 0, 2.23), C("#ffc860", "glow"), 6)
    lathe([(0.05, 0), (0.05, 0.02)], (0, 0, 2.551), FLAME_IN, 6)
    for i in range(6):
        a = 2 * PI * i / 6
        rod((0.115 * math.cos(a), 0.115 * math.sin(a), 2.22), (0.172 * math.cos(a), 0.172 * math.sin(a), 2.56), 0.014, IRON, 4)
    lathe([(0.22, 2.55), (0.21, 2.59), (0.08, 2.71), (0.035, 2.74)], (0, 0, 0), IRON, 6)
    pip(0.045, (0, 0, 2.78), GOLD)


def _hung(w, top, length, y, main, trim, tail=0.22, wave=0.05, segs=6, thick=0.014):
    """A hanging swallow-tailed cloth with gold borders, front at y; wave ripples it."""
    yy = lambda t: y - wave * math.sin(t * 5.2) * t
    strip = lambda x0, x1, d, t0=0.0, t1=1.0: [[(x0, yy(a) - d, top - length * a), (x0, yy(c) - d, top - length * c), (x1, yy(c) - d, top - length * c), (x1, yy(a) - d, top - length * a)]
                                               for a, c in ((t0 + (t1 - t0) * i / segs, t0 + (t1 - t0) * (i + 1) / segs) for i in range(segs))]
    k, z, e = w / 2, top - length, yy(1)
    cloth(strip(-k, k, 0) + [[(-k, e, z), (-k, e, z - tail), (0, e, z)], [(0, e, z), (k, e, z - tail), (k, e, z)]], main, thick)
    g = 0.055
    raw(strip(-k, -k + g, 0.006) + strip(k - g, k, 0.006), trim)
    s = tail / k
    raw([[(-k, e - 0.006, z - tail + g * 1.3), (-k, e - 0.006, z - tail), (0, e - 0.006, z), (0, e - 0.006, z + g * 1.3)],
         [(0, e - 0.006, z + g * 1.3), (0, e - 0.006, z), (k, e - 0.006, z - tail), (k, e - 0.006, z - tail + g * 1.3)]], trim)
    return yy


def banner_tall():
    lathe([(0.3, 0), (0.3, 0.12), (0.22, 0.16), (0.2, 0.32), (0.08, 0.38)], (0, 0, 0), STONE, 8)
    rod((0, 0, 0.3), (0, 0, 3.78), 0.045, BEAM, 7)
    lathe([(0.03, 0), (0.085, 0.06), (0.05, 0.12), (0.002, 0.26)], (0, 0, 3.74), GOLD, 6)
    rod((-0.45, -0.07, 3.6), (0.45, -0.07, 3.6), 0.028, GOLD_D, 6)
    for s in (-1, 1):
        pip(0.045, (s * 0.46, -0.07, 3.6), GOLD)
    yy = _hung(0.8, 3.58, 2.1, -0.085, ROYAL, GOLD, 0.26)
    crown((0, yy(0.4) - 0.03, 2.62), 0.44)
    for i, x in enumerate((-0.16, 0.16, 0)):
        with placed(at(x, yy((3.58 - (2.4 if i < 2 else 2.2)) / 2.1) - 0.014, 2.4 if i < 2 else 2.2, 0, PI / 4)):
            bar((0.07, 0.02, 0.07), (0, 0, 0), GOLD)


def brazier():
    for i in range(3):
        a = 2 * PI * i / 3 + PI / 2
        rod((0.34 * math.cos(a), 0.34 * math.sin(a), 0), (0.12 * math.cos(a), 0.12 * math.sin(a), 0.72), 0.03, IRON, 5)
    ring(0.2, 0.016, (0, 0, 0.42), IRON, 9, 4)
    tube([(0.1, 0.66), (0.26, 0.74), (0.31, 0.82), (0.27, 0.82), (0.05, 0.75)], (0, 0, 0), IRON, 10)
    for i in range(10):
        a = 2 * PI * i / 10
        rod((0.29 * math.cos(a), 0.29 * math.sin(a), 0.78), (0.35 * math.cos(a), 0.35 * math.sin(a), 1.12), 0.014, IRON, 4)
    ring(0.345, 0.02, (0, 0, 1.08), IRON, 10, 4)
    for i in range(9):
        a, r = i * 2.4, 0.08 + 0.02 * i
        rock((0.09, 0.09, 0.07), (r * math.cos(a), r * math.sin(a), 0.92), C(("#ff5a1c", "#ff8a2a", "#d63c14")[i % 3], "glow"), i, 1)
    lathe([(0.24, 0.72), (0.27, 0.88)], (0, 0, 0), C("#3a2420"), 8)
    flame((0, 0.02, 0.94), 0.58)
    flame((-0.13, 0.05, 0.92), 0.34)
    flame((0.14, 0.03, 0.92), 0.38)


def training_dummy():
    for t in (0, PI / 2):
        b((0.84, 0.12, 0.1), (0, 0, 0.05), DARK, 0.012, rot=(0, 0, t + PI / 4))
    rod((0, 0, 0.05), (0, 0, 1.2), 0.055, BEAM, 7)
    rod((-0.46, 0, 1.22), (0.46, 0, 1.22), 0.042, BEAM, 6)
    sack = C("#cfae72")
    body = lathe([(0.12, 0.62), (0.21, 0.7), (0.19, 0.92), (0.24, 1.18), (0.2, 1.32), (0.08, 1.38)], (0, 0, 0), sack, 9)
    body.scale = (1.05, 0.8, 1)
    for z, k in ((0.78, 0.212), (1.02, 0.222)):
        o = tube([(k, -0.02), (k, 0.02)], (0, 0, z), ROPE, 9)
        o.scale = (1.05, 0.8, 1)
    ball(0.17, (0, 0, 1.54), sack, (0.95, 0.95, 1.05), 8)
    lathe([(0.185, 1.56), (0.18, 1.66), (0.1, 1.76), (0.01, 1.79)], (0, 0, 0), STEEL_D, 8)
    tube([(0.195, 1.54), (0.195, 1.58)], (0, 0, 0), IRON, 8)
    for s in (-1, 1):
        for r in (-1, 1):
            bar((0.09, 0.012, 0.02), (s * 0.06, -0.162, 1.51), BEAM, rot=(0, r * PI / 4, 0))
        for i in range(4):
            a = i * PI / 2
            rod((s * 0.42, 0.02 * math.cos(a), 1.22 + 0.02 * math.sin(a)), (s * 0.495, 0.05 * math.cos(a), 1.22 + 0.05 * math.sin(a)), 0.014, STRAW, 4)
    for i in range(6):
        a = i * PI / 3
        rod((0.06 * math.cos(a), 0.06 * math.sin(a), 0.66), (0.15 * math.cos(a), 0.12 * math.sin(a), 0.48), 0.022, STRAW, 4, 0.01)
    for r, y, c in ((0.13, -0.195, WHITE), (0.085, -0.205, CRIMSON), (0.035, -0.213, WHITE)):
        lathe([(r, 0), (r, 0.02)], (0, y + 0.02, 1.08), c, 10, rot=(PI / 2, 0, 0))
    with moved((0.36, -0.07, 1.14)):  # a battered shield
        extrude([(-0.13, 0.16), (0.13, 0.16), (0.13, -0.03), (0, -0.21), (-0.13, -0.03)], 0.035, (0, 0, 0), ROYAL)
        pip(0.045, (0, -0.02, 0.02), GOLD)


def weapon_rack():
    for s in (-1, 1):
        rod((s * 0.88, -0.34, 0), (s * 0.88, 0.1, 1.42), 0.045, BEAM, 6)
        rod((s * 0.88, 0.4, 0), (s * 0.88, 0.1, 1.42), 0.045, BEAM, 6)
        bar((0.06, 0.62, 0.06), (s * 0.88, 0.02, 0.3), DARK)
    lean = math.atan2(0.44, 1.42)
    for z in (0.34, 1.12):
        b((1.86, 0.1, 0.08), (0, -0.34 + 0.44 * z / 1.42 - 0.02, z), WOOD, 0.01)
    M = lambda x, z: at(x, -0.34 + 0.44 * z / 1.42 - 0.1, z, -lean)
    sword(M(-0.66, 1.18))
    sword(M(-0.4, 1.18))
    with placed(M(-0.1, 0.12)):  # axe
        rod((0, 0, 0), (0, 0, 1.36), 0.022, WOOD_B, 5)
        for s in (-1, 1):
            extrude([(0, 0.05), (s * 0.13, 0.13), (s * 0.17, 0), (s * 0.13, -0.13), (0, -0.05)], 0.03, (0, 0, 1.2), STEEL)
    with placed(M(0.2, 0.1)):  # spear
        rod((0, 0, 0), (0, 0, 1.55), 0.02, WOOD_B, 5)
        extrude([(-0.02, 0), (-0.055, 0.09), (0, 0.3), (0.055, 0.09), (0.02, 0)], 0.022, (0, 0, 1.55), STEEL)
    with placed(M(0.46, 0.1)):  # halberd
        rod((0, 0, 0), (0, 0, 1.5), 0.022, DARK, 5)
        extrude([(-0.02, 0), (0, 0.32), (0.02, 0)], 0.022, (0, 0, 1.48), STEEL)
        extrude([(0, 0.07), (0.17, 0.14), (0.2, -0.05), (0.13, -0.14), (0, -0.05)], 0.026, (0, 0, 1.36), STEEL)
        extrude([(0, 0.04), (-0.13, 0), (0, -0.04)], 0.026, (0, 0, 1.36), STEEL)
    with placed(M(0.74, 0.62) @ Matrix.Translation((0, -0.05, 0))):  # shield
        lathe([(0.2, 0), (0.2, 0.03), (0.1, 0.06)], (0, 0, 0), ROYAL, 12, rot=(PI / 2, 0, 0))
        tube([(0.215, 0), (0.215, 0.04), (0.18, 0.045)], (0, 0, 0), GOLD, 12, rot=(PI / 2, 0, 0))
        pip(0.05, (0, -0.06, 0), GOLD)


def archery_target():
    for s in (-1, 1):
        rod((s * 0.4, -0.18, 0), (s * 0.12, 0.1, 1.62), 0.035, BEAM, 6)
    rod((0, 0.44, 0), (0, 0.12, 1.55), 0.035, BEAM, 6)
    bar((0.62, 0.06, 0.06), (0, -0.09, 0.5), DARK)
    with placed(at(0, -0.1, 0.98, -0.14)):
        lathe([(0.4, -0.02), (0.45, 0.02), (0.45, 0.1), (0.42, 0.14)], (0, 0.08, 0), STRAW_D, 16, rot=(PI / 2, 0, 0))
        for i, (r, c) in enumerate(((0.4, WHITE), (0.31, ROYAL), (0.21, CRIMSON), (0.11, GOLD))):
            lathe([(r, 0), (r, 0.012)], (0, -0.058 - 0.011 * i, 0), c, 16, rot=(PI / 2, 0, 0))
        for x, z, rx, c in ((0.05, 0.04, 0.12, CRIMSON), (-0.15, 0.1, -0.1, WHITE), (0.12, -0.2, 0.2, CRIMSON)):
            with placed(at(x, -0.08, z, rx)):
                rod((0, 0, 0), (0, -0.28, 0), 0.009, PALE, 4)
                for k in (0, PI / 2):
                    bar((0.055, 0.09, 0.008), (0, -0.24, 0), c, rot=(0, k, 0))


def hay_bale():
    random.seed(4)
    for i, (z, c) in enumerate(((0.12, STRAW_D), (0.32, STRAW), (0.52, STRAW_L))):
        b((0.88 - 0.03 * (i % 2), 0.62 + 0.03 * (i % 2), 0.215), (0, 0, z), c, 0.045, rot=(0, 0, random.uniform(-0.02, 0.02)))
    for x in (-0.23, 0.23):
        for y in (-1, 1):
            bar((0.035, 0.02, 0.62), (x, y * 0.332, 0.32), C("#8a5a34"))
        bar((0.035, 0.66, 0.02), (x, 0, 0.637), C("#8a5a34"))
    for i in range(16):  # stray stalks
        a = random.uniform(0, 2 * PI)
        x, y = 0.4 * math.cos(a), 0.28 * math.sin(a)
        z = random.choice((0.02, 0.62))
        rod((x, y, z), (x * 1.18 + random.uniform(-0.05, 0.05), y * 1.35, z + (0.1 if z > 0.1 else 0.0)), 0.011, (STRAW_L, STRAW)[i % 2], 3)


def trough():
    for s in (-1, 1):
        b((1.74, 0.07, 0.36), (0, s * 0.3, 0.42), WOOD, 0.012, rot=(-s * 0.16, 0, 0))
        b((0.07, 0.62, 0.38), (s * 0.84, 0, 0.42), WOOD_B, 0.012)
        for t in (-1, 1):
            bar((0.1, 0.1, 0.56), (s * 0.7, t * 0.32, 0.28), DARK, rot=(-t * 0.1, 0, 0))
        bar((0.05, 0.74, 0.05), (s * 0.7, 0, 0.2), DARK)
        for x in (-0.35, 0.35):
            bar((0.05, 0.02, 0.36), (x, s * 0.342, 0.42), IRON, rot=(-s * 0.16, 0, 0))
    bar((1.66, 0.56, 0.06), (0, 0, 0.27), DARK)
    bar((1.62, 0.56, 0.04), (0, 0, 0.5), WATER)
    raw([[(x - w, y - 0.012, 0.523), (x + w, y - 0.012, 0.523), (x + w * 0.8, y + 0.012, 0.523), (x - w * 0.8, y + 0.012, 0.523)] for x, y, w in ((-0.4, -0.1, 0.2), (0.3, 0.08, 0.26), (0.62, -0.14, 0.1))], C("#cfe8ff"))


def topiary():
    lathe([(0.2, 0), (0.22, 0.05), (0.3, 0.34), (0.35, 0.36), (0.35, 0.43), (0.28, 0.43)], (0, 0, 0), C("#b8663f"), 10)
    lathe([(0.28, 0.38), (0.27, 0.41)], (0, 0, 0), C("#4a3322"), 10)
    rod((0, 0, 0.4), (0, 0, 1.6), 0.045, BEAM, 6)
    for r, z, s in ((0.41, 0.84, 1), (0.31, 1.38, 2), (0.2, 1.8, 3)):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(0, 0, z))
        o = bpy.context.object
        random.seed(s)
        for v in o.data.vertices:
            v.co *= random.uniform(0.93, 1.05)
        o.data.materials.append((LEAF_D, LEAF_D, LEAF, LEAF_L)[s]())
        PARTS.append(o)


def gravestone():
    b((0.78, 0.42, 0.14), (0, 0.08, 0.07), STONE_D, 0.02)
    arch = lambda w, h: [(-w, 0), (w, 0), (w, h)] + [(w * math.cos(a), h + w * math.sin(a)) for a in (PI * i / 6 for i in range(1, 6))] + [(-w, h)]
    with placed(at(0, 0.1, 0.1, -0.05, 0.035)):
        extrude(arch(0.29, 0.56), 0.17, (0, 0, 0), STONE, bevel=0.02)
        extrude(arch(0.22, 0.5), 0.02, (0, -0.088, 0.08), STONE_L)
        crown((0, -0.1, 0.52), 0.17, 0.014, STONE_D)
        for z, w in ((0.42, 0.28), (0.34, 0.22), (0.26, 0.26)):
            bar((w, 0.014, 0.022), (0, -0.1, z), STONE_D)
    for x, y, s in ((-0.32, -0.08, 0.1), (0.31, 0.0, 0.13), (0.22, -0.13, 0.08)):
        rock((s, s * 0.8, s * 0.6), (x, y, 0.1), LEAF_D, int(x * 50), 1)
    for x, c in ((-0.12, "#ffffff"), (-0.03, "#f2587c"), (0.05, "#ffffff")):
        pip(0.045, (x, -0.17, 0.19), C(c), (1, 1, 0.7))
    rod((-0.1, -0.17, 0.16), (0.12, -0.19, 0.15), 0.02, LEAF, 4)


# ------------------------------------------------------------------ the halls

def throne():
    velvet = C("#2a4ea6")
    for w, d, z in ((2.9, 1.9, 0.08), (2.3, 1.55, 0.24)):
        b((w, d, 0.16), (0, 0.95 - d / 2, z), (STONE_L, STONE)[w < 2.5], 0.02)
    cloth([[(-0.5, -0.952, 0.02), (0.5, -0.952, 0.02), (0.5, -0.952, 0.166), (-0.5, -0.952, 0.166)], [(-0.5, -0.952, 0.166), (0.5, -0.952, 0.166), (0.5, -0.6, 0.166), (-0.5, -0.6, 0.166)],
           [(-0.5, -0.607, 0.166), (0.5, -0.607, 0.166), (0.5, -0.607, 0.327), (-0.5, -0.607, 0.327)], [(-0.5, -0.607, 0.327), (0.5, -0.607, 0.327), (0.5, 0, 0.327), (-0.5, 0, 0.327)]], CRIMSON, 0.006)
    Z = 0.32
    b((1.2, 0.86, 0.36), (0, 0.32, Z + 0.24), GOLD_D, 0.02)
    b((1.0, 0.8, 0.14), (0, 0.27, Z + 0.47), velvet, 0.045)
    with moved((0, 0.76, Z)):  # the high back: a gold frame, buttoned velvet, the crown above
        back = lambda w, h, p: [(-w, 0), (w, 0), (w, h), (w * 0.55, h + p * 0.6), (0, h + p), (-w * 0.55, h + p * 0.6), (-w, h)]
        extrude(back(0.6, 1.78, 0.42), 0.16, (0, 0, 0), GOLD, bevel=0.02)
        extrude(back(0.46, 1.12, 0.34), 0.06, (0, -0.085, 0.56), velvet, bevel=0.02)
        for x, z in ((-0.24, 1.0), (0, 0.85), (0.24, 1.0), (-0.24, 1.4), (0, 1.25), (0.24, 1.4), (0, 1.62)):
            pip(0.03, (x, -0.12, z), GOLD)
        crown((0, -0.02, 2.2), 0.56, 0.08)
        pip(0.055, (0, -0.075, 2.33), CRIMSON)
        for s in (-1, 1):
            rod((s * 0.63, 0, 0), (s * 0.63, 0, 1.95), 0.075, GOLD_D, 7)
            lathe([(0.1, 0), (0.1, 0.06), (0.05, 0.1), (0.09, 0.18), (0.002, 0.36)], (s * 0.63, 0, 1.92), GOLD, 7)
    for s in (-1, 1):
        b((0.16, 0.84, 0.1), (s * 0.6, 0.3, Z + 0.88), GOLD, 0.02)
        bar((0.12, 0.6, 0.05), (s * 0.6, 0.33, Z + 0.945), velvet)
        lathe([(0.08, 0), (0.05, 0.1), (0.055, 0.7), (0.08, 0.84)], (s * 0.6, -0.08, Z), GOLD_D, 7)
        pip(0.1, (s * 0.6, -0.11, Z + 0.93), GOLD)
        lathe([(0.17, 0), (0.17, 0.04), (0.05, 0.1), (0.04, 0.9), (0.13, 0.98), (0.14, 1.02)], (s * 0.98, 0.62, Z), GOLD_D, 7)  # flanking lights
        flame((s * 0.98, 0.62, Z + 1.02), 0.3)


def long_table():
    for i in range(3):
        b((3.7, 0.355, 0.08), (0, -0.36 + i * 0.36, 0.78), (WOOD, WOOD_B)[i % 2], 0.012)
    for s in (-1, 1):
        bar((0.14, 0.84, 0.12), (s * 1.4, 0, 0.68), DARK)
        bar((0.16, 0.16, 0.62), (s * 1.4, 0, 0.36), DARK)
        bar((0.16, 0.9, 0.1), (s * 1.4, 0, 0.05), DARK)
        bar((3.3, 0.28, 0.06), (0, s * 0.8, 0.44), WOOD)  # benches
        for x in (-1.35, 1.35):
            bar((0.1, 0.24, 0.42), (x, s * 0.8, 0.21), DARK)
        cloth([[(s * 1.86, -0.24 * s, 0.5), (s * 1.86, 0.24 * s, 0.5), (s * 1.86, 0.24 * s, 0.832), (s * 1.86, -0.24 * s, 0.832)]], ROYAL)
    bar((2.8, 0.08, 0.1), (0, 0, 0.34), DARK)
    bar((3.71, 0.48, 0.012), (0, 0, 0.826), ROYAL)
    for s in (-1, 1):
        bar((3.72, 0.035, 0.012), (0, s * 0.22, 0.829), GOLD)
        for i in range(4):  # places laid
            x = -1.35 + i * 0.9
            lathe([(0.1, 0), (0.135, 0.022)], (x, s * 0.39, 0.822), STEEL, 8)
            if (i + s) % 2:
                pip(0.055, (x, s * 0.39, 0.86), C("#c07a35"), (1.2, 0.9, 0.7))
            goblet((x + 0.24, s * 0.33, 0.822))
    lathe([(0.2, 0), (0.34, 0.03)], (0, 0, 0.834), GOLD, 10).scale = (1.25, 0.8, 1)  # the roast on its platter
    ball(0.17, (0, 0, 0.96), C("#b5652c"), (1.35, 0.9, 0.8), 8)
    for s in (-1, 1):
        rod((0.12, s * 0.1, 0.95), (0.33, s * 0.13, 0.97), 0.055, C("#a55825"), 5, 0.022)
        pip(0.035, (0.35, s * 0.13, 0.975), WHITE)
        for i in range(2):
            pip(0.04, (-0.26, s * (0.06 + 0.07 * i), 0.89), LEAF)
        x = s * 0.72
        lathe([(0.05, 0), (0.02, 0.05), (0.16, 0.12), (0.17, 0.14)], (x, 0, 0.832), GOLD, 8)  # fruit stand
        for i in range(5):
            pip(0.058, (x + 0.085 * math.cos(i * 1.57), 0.085 * math.sin(i * 1.57), 0.99) if i < 4 else (x, 0, 1.06), C(("#d8342e", "#7cc23a", "#f08a24", "#7a3f9a", "#d8342e")[i]))
        x = s * 1.18
        for k in (-1, 0, 1):
            candle((x + k * 0.1, 0, 0.88 + 0.05 * (k == 0)), 0.17, 0.022)
        bar((0.26, 0.06, 0.05), (x, 0, 0.86), GOLD)
        pip(0.1, (s * 1.6, 0, 0.88), C("#d99a4e"), (1.2, 0.9, 0.65))


def pew():
    b((2.8, 0.4, 0.07), (0, -0.05, 0.46), WOOD_B, 0.012)
    b((2.8, 0.06, 0.52), (0, 0.22, 0.78), WOOD, 0.012, rot=(-0.1, 0, 0))
    bar((2.8, 0.11, 0.07), (0, 0.25, 1.06), DARK)
    bar((2.7, 0.05, 0.24), (0, 0.12, 0.3), DARK)
    for i in range(5):
        bar((0.05, 0.03, 0.46), (-1.08 + i * 0.54, 0.185, 0.78), DARK, rot=(-0.1, 0, 0))
    for s in (-1, 1):
        extrude([(-0.32, 0), (0.36, 0), (0.36, 1.12), (0.27, 1.2), (0.16, 1.1), (0.08, 0.72), (-0.2, 0.68), (-0.3, 0.6)], 0.09, (s * 1.42, 0, 0), DARK, rot=(0, 0, PI / 2), bevel=0.012)
        lathe([(0.07, 0), (0.07, 0.012)], (s * 1.468, 0.24, 0.98), GOLD, 8, rot=(0, s * PI / 2, 0))
    bar((2.5, 0.3, 0.035), (0, -0.07, 0.51), ROYAL)


def altar():
    b((2.9, 0.94, 0.14), (0, 0, 0.07), STONE_D, 0.02)
    b((2.3, 0.62, 0.72), (0, 0.06, 0.5), STONE, 0.02)
    b((2.56, 0.76, 0.12), (0, 0.06, 0.92), STONE_L, 0.02)
    for x in (-1.0, 1.0):
        lathe([(0.12, 0.14), (0.12, 0.2), (0.08, 0.25), (0.08, 0.76), (0.12, 0.84)], (x, -0.27, 0), STONE_L, 8)
    bar((1.5, 0.8, 0.012), (0, 0.05, 0.986), WHITE)
    cloth([[(-0.75, -0.352, 0.36), (0.75, -0.352, 0.36), (0.75, -0.352, 0.99), (-0.75, -0.352, 0.99)]], WHITE)
    raw([[(-0.75, -0.358, 0.36), (0.75, -0.358, 0.36), (0.75, -0.358, 0.44), (-0.75, -0.358, 0.44)], [(-0.3, -0.358, 0.44), (0.3, -0.358, 0.44), (0.3, -0.358, 0.988), (-0.3, -0.358, 0.988)]], ROYAL)
    crown((0, -0.37, 0.6), 0.34, 0.02)
    lathe([(0.14, 0), (0.14, 0.04), (0.04, 0.08), (0.035, 0.34)], (0, 0.24, 0.98), GOLD_D, 8)  # the sun of the city's faith
    lathe([(0.17, -0.02), (0.17, 0.02)], (0, 0.24, 1.52), GOLD, 12, rot=(PI / 2, 0, 0))
    for i in range(12):
        a = 2 * PI * i / 12
        r = 0.32 if i % 2 else 0.25
        p = lambda k, d: (k * math.cos(a + d), k * math.sin(a + d))
        extrude([p(0.16, -0.18), p(r, 0), p(0.16, 0.18)], 0.03, (0, 0.24, 1.52), GOLD)
    for s in (-1, 1):
        for x, h in ((0.92, 0.34), (1.1, 0.22)):
            lathe([(0.065, 0), (0.02, 0.04), (0.05, 0.09)], (s * x, 0.1, 0.98), GOLD, 6)
            candle((s * x, 0.1, 1.07), h, 0.032)
        with placed(at(s * 0.115, -0.1, 1.012, 0.1, -s * 0.12)):  # an open book
            bar((0.23, 0.3, 0.035), (0, 0, 0), PARCH)
            bar((0.24, 0.32, 0.012), (0, 0, -0.022), CRIMSON)
    goblet((-0.5, 0.0, 0.992))


def pillar():
    b((0.94, 0.94, 0.2), (0, 0, 0.1), STONE_D, 0.025)
    lathe([(0.45, 0.2), (0.45, 0.28), (0.38, 0.34), (0.41, 0.42), (0.33, 0.48)], (0, 0, 0), STONE_L, 12)
    n = 16  # a fluted shaft, every other edge set in
    rad = lambda i, z: (0.31 if i % 2 else 0.345) * (1 - 0.06 * (z - 0.48) / 2.1)
    vs = [(rad(i, z) * math.cos(2 * PI * i / n), rad(i, z) * math.sin(2 * PI * i / n), z) for z in (0.46, 1.5, 2.62) for i in range(n)]
    mesh("shaft", vs, [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in (0, 1) for i in range(n)], STONE)
    tube([(0.33, 2.58), (0.36, 2.61), (0.36, 2.67), (0.33, 2.7)], (0, 0, 0), GOLD_D, 12)
    lathe([(0.32, 2.68), (0.35, 2.78), (0.46, 2.94), (0.47, 2.98)], (0, 0, 0), STONE_L, 12)
    for i in range(8):  # carved leaves on the capital
        a = 2 * PI * i / 8
        with moved((0, 0, 0), a):
            extrude([(-0.09, 2.7), (0.09, 2.7), (0.06, 2.86), (0, 2.93), (-0.06, 2.86)], 0.05, (0, -0.4, 0), STONE)
    b((0.94, 0.94, 0.12), (0, 0, 3.04), STONE_L, 0.02)
    b((0.86, 0.86, 0.1), (0, 0, 3.15), STONE_D, 0.015)


def candelabra():
    for i in range(3):
        a = 2 * PI * i / 3 + PI / 2
        rod((0.28 * math.cos(a), 0.28 * math.sin(a), 0.02), (0, 0, 0.26), 0.024, GOLD_D, 5)
        pip(0.045, (0.28 * math.cos(a), 0.28 * math.sin(a), 0.04), GOLD)
    lathe([(0.03, 0.2), (0.06, 0.3), (0.025, 0.36), (0.025, 0.85), (0.06, 0.92), (0.025, 0.98), (0.025, 1.4), (0.07, 1.48)], (0, 0, 0), GOLD_D, 7)
    for i in range(4):
        a = i * PI / 2
        q = [(0.02, 1.18), (0.2, 1.1), (0.33, 1.18), (0.34, 1.36)]
        for (r0, z0), (r1, z1) in zip(q, q[1:]):
            rod((r0 * math.cos(a), r0 * math.sin(a), z0), (r1 * math.cos(a), r1 * math.sin(a), z1), 0.018, GOLD_D, 4)
        lathe([(0.03, 0), (0.07, 0.04)], (0.34 * math.cos(a), 0.34 * math.sin(a), 1.35), GOLD, 7)
        candle((0.34 * math.cos(a), 0.34 * math.sin(a), 1.39), 0.18, 0.032)
    candle((0, 0, 1.48), 0.22, 0.036)


def bar_counter():
    b((3.7, 0.56, 0.1), (0, 0.08, 0.05), DARK, 0.012)
    bar((3.62, 0.5, 0.92), (0, 0.1, 0.56), WOOD)
    b((3.86, 0.78, 0.09), (0, 0.02, 1.05), BEAM, 0.02)
    bar((3.7, 0.06, 0.08), (0, -0.17, 0.97), DARK)
    for i in range(5):
        x = -1.44 + i * 0.72
        bar((0.6, 0.05, 0.62), (x, -0.165, 0.55), WOOD_B)
        bar((0.42, 0.03, 0.44), (x, -0.195, 0.55), DARK)
    for i in range(6):
        bar((0.09, 0.08, 0.86), (-1.8 + i * 0.72, -0.18, 0.52), BEAM)
    rod((-1.8, -0.36, 0.2), (1.8, -0.36, 0.2), 0.026, GOLD, 6)  # foot rail
    for x in (-1.5, 0, 1.5):
        rod((x, -0.36, 0.2), (x, -0.15, 0.12), 0.018, GOLD_D, 4)
    for x, y, t in ((-1.55, -0.1, 0.4), (-1.3, 0.12, 2.6), (-0.25, -0.16, -0.5), (0.1, 0.1, 1.0), (0.35, -0.12, 0.2)):
        tankard((x, y, 1.095), t)
    keg(0.21, 0.5, (1.25, 0.1, 1.36), (PI / 2, 0, 0))
    for y in (-0.05, 0.25):
        bar((0.42, 0.06, 0.12), (1.25, y, 1.15), DARK)
    rod((1.25, -0.13, 1.28), (1.25, -0.26, 1.28), 0.02, GOLD, 5)
    rod((1.25, -0.22, 1.28), (1.25, -0.22, 1.36), 0.014, GOLD, 4)
    lathe([(0.12, 0), (0.15, 0.03)], (-0.75, 0.0, 1.095), STEEL, 8)
    pip(0.09, (-0.75, 0.0, 1.16), C("#c07a35"), (1.2, 0.9, 0.7))
    candle((0.78, 0.18, 1.12), 0.14, 0.035)
    lathe([(0.075, 0), (0.08, 0.03)], (0.78, 0.18, 1.095), GOLD, 7)


def keg_rack():
    for y in (-0.28, 0.28):
        b((1.86, 0.1, 0.1), (0, y, 0.1), DARK, 0.012)
        for x in (-0.88, 0, 0.88):
            extrude([(-0.14, 0), (0.14, 0), (0.05, 0.22), (-0.05, 0.22)], 0.1, (max(-0.8, min(0.8, x)), y, 0.14), BEAM)
    for x, z in ((-0.43, 0.56), (0.43, 0.56), (0, 1.28)):
        keg(0.42, 0.84, (x, 0, z), (PI / 2, 0, 0))
        rod((x, -0.38, z - 0.2), (x, -0.5, z - 0.2), 0.03, GOLD, 6)
        bar((0.09, 0.025, 0.025), (x, -0.46, z - 0.155), GOLD)
        bar((0.26, 0.012, 0.09), (x, -0.4, z + 0.1), PARCH)
    tankard((0.0, -0.36, 0.02), 0.6)


def round_table():
    lathe([(0.56, 0.7), (0.6, 0.72), (0.6, 0.77), (0.58, 0.79)], (0, 0, 0), WOOD_B, 14)
    for x in (-0.3, -0.1, 0.1, 0.3):
        h = math.sqrt(0.57 ** 2 - x * x)
        bar((0.012, 2 * h, 0.004), (x, 0, 0.791), DARK)
    lathe([(0.3, 0), (0.3, 0.06), (0.1, 0.14), (0.08, 0.4), (0.12, 0.64), (0.3, 0.7)], (0, 0, 0), DARK, 8)
    for i in range(4):
        a = PI / 4 + i * PI / 2
        x, y = 0.96 * math.cos(a), 0.96 * math.sin(a)
        lathe([(0.17, 0.42), (0.185, 0.44), (0.18, 0.48)], (x, y, 0), WOOD, 9)
        for k in range(3):
            c = a + k * 2 * PI / 3
            rod((x + 0.15 * math.cos(c), y + 0.15 * math.sin(c), 0), (x + 0.08 * math.cos(c), y + 0.08 * math.sin(c), 0.43), 0.024, DARK, 4)
    tankard((-0.3, -0.12, 0.79), 2.4)
    tankard((0.28, 0.16, 0.79), 0.4)
    lathe([(0.07, 0), (0.075, 0.025)], (0, 0.05, 0.79), GOLD, 7)
    candle((0, 0.05, 0.81), 0.13, 0.034)
    lathe([(0.11, 0), (0.14, 0.03)], (0.12, -0.32, 0.79), STEEL, 8)
    pip(0.075, (0.12, -0.32, 0.85), C("#d99a4e"), (1.2, 0.9, 0.7))


def armour_stand():
    lathe([(0.32, 0), (0.32, 0.07), (0.1, 0.12)], (0, 0, 0), DARK, 10)
    rod((0, 0, 0.1), (0, 0, 1.55), 0.045, BEAM, 6)
    rod((-0.34, 0, 1.36), (0.34, 0, 1.36), 0.04, BEAM, 6)
    flat = lambda o: setattr(o, "scale", (1, 0.72, 1))
    flat(lathe([(0.2, 0.86), (0.25, 1.05), (0.28, 1.22), (0.24, 1.38), (0.12, 1.45)], (0, 0, 0), STEEL, 10))
    flat(tube([(0.215, 0.84), (0.215, 0.9)], (0, 0, 0), GOLD_D, 10))
    flat(tube([(0.23, 0.6), (0.27, 0.6), (0.26, 0.72), (0.21, 0.86)], (0, 0, 0), STEEL_D, 10))  # the skirt
    flat(tube([(0.272, 0.6), (0.272, 0.63)], (0, 0, 0), GOLD, 10))
    extrude([(-0.09, 1.34), (0.09, 1.34), (0.1, 0.9), (0.07, 0.42), (0, 0.36), (-0.07, 0.42), (-0.1, 0.9)], 0.02, (0, -0.215, 0), ROYAL)
    crown((0, -0.232, 1.1), 0.13, 0.014)
    for s in (-1, 1):
        ball(0.135, (s * 0.31, 0, 1.35), STEEL, (1, 1, 0.85), 7)
        tube([(0.142, -0.02), (0.142, 0.02)], (s * 0.31, 0, 1.32), GOLD_D, 7)
        lathe([(0.055, 0.95), (0.075, 1.25)], (s * 0.36, 0, 0), STEEL_D, 7)
        lathe([(0.04, 0.82), (0.062, 0.88), (0.066, 0.97)], (s * 0.36, 0, 0), STEEL, 7)
    lathe([(0.12, 1.5), (0.145, 1.62), (0.14, 1.74), (0.09, 1.83), (0.01, 1.86)], (0, 0, 0), STEEL, 9)
    bar((0.2, 0.02, 0.028), (0, -0.142, 1.68), C("#22242a"))
    extrude([(-0.02, 1.8), (0.02, 1.8), (0.02, 1.52), (-0.02, 1.52)], 0.03, (0, -0.142, 0), GOLD)
    for i in range(4):
        pip(0.07 - 0.008 * i, (0, 0.02 + 0.07 * i, 1.92 - 0.035 * i * i), CRIMSON, (0.6, 1, 1.1))


def wall_banner():
    y = 0.5
    rod((-0.47, y - 0.05, 2.93), (0.47, y - 0.05, 2.93), 0.028, GOLD_D, 6)
    for s in (-1, 1):
        pip(0.045, (s * 0.46, y - 0.05, 2.93), GOLD)
        bar((0.05, 0.05, 0.05), (s * 0.3, y - 0.026, 2.95), IRON)
    _hung(0.84, 2.94, 2.0, y - 0.082, ROYAL, GOLD, 0.3, 0.0, 1, 0.012)
    raw([[(-0.29, y - 0.09, 2.28 - k), (0.29, y - 0.09, 2.28 - k), (0.29, y - 0.09, 2.31 - k), (-0.29, y - 0.09, 2.31 - k)] for k in (0, 0.78)], GOLD)
    extrude([(-0.26, 0.24), (0.26, 0.24), (0.26, -0.06), (0, -0.34), (-0.26, -0.06)], 0.014, (0, y - 0.092, 1.94), ROYAL_D)
    crown((0, y - 0.105, 1.83), 0.36, 0.02)
    with placed(at(0, y - 0.092, 1.2, 0, PI / 4)):
        bar((0.12, 0.014, 0.12), (0, 0, 0), GOLD)


def stained_window():
    B, Z0, Z1, W = 0.5, 0.35, 1.9, 0.72  # wall plane, sill, spring of the arch, half width
    apex = lambda w: math.sqrt((2 * w) ** 2 - w * w)  # a pointed arch struck from its own corners
    def outline(w, z0, n=6):
        right = [(-w + 2 * w * math.cos(a), Z1 + 2 * w * math.sin(a)) for a in (PI / 3 * i / n for i in range(n + 1))]
        return [(w, z0)] + right + [(-x, z) for x, z in reversed(right[:-1])] + [(-w, z0)]
    scale = (2.96 - Z1) / apex(0.86)
    squash = lambda pts: [(x, z if z <= Z1 else Z1 + (z - Z1) * scale) for x, z in pts]
    o, i = squash(outline(0.86, Z0 - 0.02)), squash(outline(W, Z0 + 0.12))
    F, G = B - 0.17, B - 0.07  # face of the surround, plane of the glass
    face, inner, rim = [], [], []
    for k in range(len(o) - 1):
        (ax, az), (bx, bz), (cx, cz), (dx, dz) = o[k], o[k + 1], i[k + 1], i[k]
        face.append([(ax, F, az), (bx, F, bz), (cx, F, cz), (dx, F, dz)])
        inner.append([(dx, F, dz), (cx, F, cz), (cx, G, cz), (dx, G, dz)])
        rim.append([(ax, B, az), (bx, B, bz), (bx, F, bz), (ax, F, az)])
    raw(face, STONE_L), raw(inner, STONE_D), raw(rim, STONE)
    b((1.9, 0.26, 0.16), (0, B - 0.13, Z0 + 0.04), STONE, 0.02)
    # glass: rows that narrow with the arch
    half = lambda z: W if z <= Z1 else max(0.0, -W + math.sqrt(max(0, (2 * W) ** 2 - ((z - Z1) / scale) ** 2)))
    top = Z1 + apex(W) * scale
    zs = [Z0 + 0.12 + (Z1 - Z0 - 0.12) * k / 5 for k in range(6)] + [Z1 + (top - Z1) * k for k in (0.3, 0.6, 0.85, 1.0)]
    pal = ["#3f7cf0", "#f0503c", "#ffc83c", "#46b85a", "#9a5ae0", "#4fc0e8"]
    for r in range(len(zs) - 1):
        z0, z1 = zs[r], zs[r + 1]
        for c in range(6):
            x = lambda q, z: (-1 + 2 * q / 6) * half(z)
            edge = c in (0, 5)
            col = pal[(0, 4)[r % 2]] if edge else pal[(r + min(c, 5 - c) * 2 + (r // 3)) % 6]
            raw([[(x(c, z0), G, z0), (x(c + 1, z0), G, z0), (x(c + 1, z1), G, z1), (x(c, z1), G, z1)]] if half(z1) > 0.01 else [[(x(c, z0), G, z0), (x(c + 1, z0), G, z0), (0, G, z1)]], C(col, "glow"))
    sun = [(math.cos(2 * PI * k / 12), math.sin(2 * PI * k / 12)) for k in range(12)]
    raw([[(0.3 * x, G - 0.012, Z1 + 0.02 + 0.3 * z) for x, z in sun]], C("#2a50c8", "glow"))
    raw([[(0.17 * x, G - 0.018, Z1 + 0.02 + 0.17 * z) for x, z in sun]], C("#ffd95a", "glow"))
    raw([[(0.17 * math.cos(a - 0.22), G - 0.018, Z1 + 0.02 + 0.17 * math.sin(a - 0.22)), (0.28 * math.cos(a), G - 0.018, Z1 + 0.02 + 0.28 * math.sin(a)), (0.17 * math.cos(a + 0.22), G - 0.018, Z1 + 0.02 + 0.17 * math.sin(a + 0.22))] for a in (2 * PI * k / 8 for k in range(8))], C("#ffb03a", "glow"))
    # the leads
    tube([(0.325, 0), (0.325, 0.03), (0.29, 0.03), (0.29, 0)], (0, G - 0.004, Z1 + 0.02), IRON, 12, rot=(PI / 2, 0, 0))
    for z in zs[1:-2]:
        for s in ((-1, 1) if abs(z - Z1 - 0.02) < 0.31 else (0,)):
            x0, x1 = (0.31 * s, half(z) * s) if s else (-half(z), half(z))
            if abs(x1 - x0) > 0.05:
                bar((abs(x1 - x0), 0.02, 0.024), ((x0 + x1) / 2, G - 0.008, z), IRON)
    for s in (-1, 1):
        for q in (1 / 3, 2 / 3):
            bar((0.022, 0.02, Z1 - Z0 - 0.12 - (0.24 if q < 0.5 else 0)), (s * q * W, G - 0.008, (Z1 + Z0 + 0.12 - (0.24 if q < 0.5 else 0)) / 2), IRON)
    bar((0.03, 0.024, Z1 - 0.29 - Z0 - 0.12), (0, G - 0.008, (Z1 - 0.29 + Z0 + 0.12) / 2), IRON)


# name -> footprint in tiles (width, depth)
FOOT = {"flower_bed": (2, 1), "well": (2, 2), "market_tent_red": (3, 3), "market_tent_blue": (3, 3), "market_tent_green": (3, 3), "market_tent_gold": (3, 3),
        "cart": (2, 1), "crate_stack": (1, 1), "notice_board": (2, 1), "street_lantern": (1, 1), "banner_tall": (1, 1), "brazier": (1, 1),
        "training_dummy": (1, 1), "weapon_rack": (2, 1), "archery_target": (1, 1), "hay_bale": (1, 1), "trough": (2, 1), "topiary": (1, 1), "gravestone": (1, 1),
        "throne": (3, 2), "long_table": (4, 2), "pew": (3, 1), "altar": (3, 1), "pillar": (1, 1), "candelabra": (1, 1), "bar_counter": (4, 1), "keg_rack": (2, 1),
        "round_table": (2, 2), "armour_stand": (1, 1), "wall_banner": (1, 1), "stained_window": (2, 1)}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    KIT["scene"] = scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.render.bake.target = "VERTEX_COLORS"
    scene.world = bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 0.6
    mats = {k: KIT["out_material"](k) for k in ("solid", "glow", "gem")}
    groups = []
    for name, (w, d) in FOOT.items():
        if ONLY and name not in ONLY:
            continue
        objs = KIT["make"](globals()[name], mats)
        co = [v.co for o in objs for v in o.data.vertices]
        lo, hi = [min(c[i] for c in co) for i in range(3)], [max(c[i] for c in co) for i in range(3)]
        for o in objs:
            o.hide_render = True  # out of the next one's occlusion
        groups.append(objs)
        over = lo[0] < -w / 2 - 0.005 or hi[0] > w / 2 + 0.005 or lo[1] < -d / 2 - 0.005 or hi[1] > d / 2 + 0.005 or lo[2] < -0.05
        print(f"PROP {name}: " + ", ".join(f"{o.name} {sum(len(p.vertices) - 2 for p in o.data.polygons)}" for o in objs)
              + f" | x {lo[0]:.2f}..{hi[0]:.2f} y {lo[1]:.2f}..{hi[1]:.2f} z {lo[2]:.2f}..{hi[2]:.2f}" + ("  OVER ITS FOOTPRINT" if over else ""))
    bpy.ops.object.select_all(action="DESELECT")
    for objs in groups:
        for o in objs:
            o.select_set(True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                              export_vertex_color="ACTIVE", export_texcoords=False)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")
    if SHEET:
        KIT["contact_sheet"](groups)


if __name__ == "__main__":
    main()
