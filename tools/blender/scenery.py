"""The wild places' scenery (game/world3d/scenery.js): camps, ruins, shrines, wrecks and mine finds, in one .glb.

Same conventions as props.py, whose shapes, colours, occlusion bake, export and contact sheet are reused:
vertex-coloured, no textures, <name> (toon shaded), <name>__glow (unlit) and <name>__gem (faceted), origin
on the ground at the footprint's centre, 1 unit = 1 tile, front -Y here (+Z in Three.js).

    blender -b -P tools/blender/scenery.py -- game/assets3d/props_wild.glb                 all of them
    blender -b -P tools/blender/scenery.py -- <out>.glb --sheet <image.png> [--only a,b]   plus a contact sheet
"""
import math
import random
import sys
from pathlib import Path

from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# props.py builds and exports as soon as it is run, so take its definitions now and its build loop at the end
CUT = "\nbpy.ops.wm.read_factory_settings(use_empty=True)\nscene = "
_defs, _run, _rest = (HERE / "props.py").read_text().partition(CUT)
assert _run, "props.py no longer ends in its build loop; update scenery.py"
KIT = {"__name__": "props_kit", "__file__": str(HERE / "props.py")}
exec(compile(_defs, "props.py", "exec"), KIT)
C, b, ball, rod, ring, rock, shard, flame, leaf, around, two_sided = (
    KIT[k] for k in ("C", "b", "ball", "rod", "ring", "rock", "shard", "flame", "leaf", "around", "two_sided"))
lathe, ARGV = KIT["lathe"], KIT["ARGV"]
PI = math.pi

WOOD, DARK, PALE, BEAM = C("#a56b3e"), C("#6a4426"), C("#c99560"), C("#5a3a22")
IRON, STEEL, GOLD = C("#383a42"), C("#a3adb8"), C("#e0b048")
RUIN, RUIN_D, RUIN_L, MOSS = C("#aaa798"), C("#8b887b"), C("#c4c0b0"), C("#6f9e45")
ROCK_, ROCK_D = C("#8f8b86", "flat"), C("#75716f", "flat")
LEAF, LEAF_D = C("#4fae3e"), C("#3c9436")
ROPE, WHITE, CANVAS, BONE = C("#d3b27c"), C("#f4efe4"), C("#ead9b4"), C("#ece2c8")
RED, BLUE, HIDE, HIDE_D = C("#c8453a"), C("#3f78c0"), C("#a5804f"), C("#7d5d38")
SAND, SAND_D = C("#ecd094"), C("#d9b878")
MOON, EMBER = C("#7af0ff", "glow"), C("#ffb84a", "glow")


def cloth(quads, col, thick=0.025):
    """Stiff cloth from outward-wound quads (or triangles), seen from both sides."""
    for q in quads:
        q = [Vector(v) for v in q]
        n = (q[1] - q[0]).cross(q[2] - q[0]).normalized() * thick
        two_sided("cloth", q, [v - n for v in q], [tuple(range(len(q)))], col)


def drum(x, y, z, r, h, col, n=10):
    lathe([(r, 0), (r, h)], (x, y, z), col, n)


# ------------------------------------------------------------------ camps

def _tent(col, trim, w=1.25, d=1.35, h=1.75):
    top = (0, 0, h)
    for s in (-1, 1):
        a, c, r0, r1 = (s * w, -d, 0.02), (s * w, d, 0.02), (0, -d, h), (0, d, h)
        cloth([(a, c, r1, r0) if s > 0 else (c, a, r0, r1)], col)
        k = 0.13  # the hem
        e, f = (s * (w + 0.03), -d - 0.01, 0), (s * (w + 0.03), d + 0.01, 0)
        g, j = (s * (w * (1 - k) + 0.03), -d - 0.01, h * k), (s * (w * (1 - k) + 0.03), d + 0.01, h * k)
        cloth([(e, f, j, g) if s > 0 else (f, e, g, j)], trim)
        cloth([((0, -d - 0.02, h - 0.05), (s * w * 0.95, -d - 0.02, 0.02), (s * w * 0.42, -d - 0.16, 0.02))[::s]], trim)  # the flaps, tied back
        for y in (-d, d):  # guy ropes
            rod((s * w * 0.52, y, h * 0.5), (s * (w + 0.42), y * 1.12, 0.03), 0.011, ROPE, 4)
            rod((s * (w + 0.4), y * 1.12, 0.15), (s * (w + 0.45), y * 1.12, -0.05), 0.026, DARK, 5)
    cloth([((w, d, 0.02), (-w, d, 0.02), (0, d, h))], col)
    for y in (-d - 0.03, d + 0.03):
        rod((0, y, 0), (0, y, h + 0.16), 0.035, WOOD, 6)
    rod((0, -d - 0.12, h + 0.02), (0, d + 0.12, h + 0.02), 0.035, WOOD, 6)
    b((w * 1.3, d * 1.5, 0.05), (0, 0.15, 0.03), C("#7a4a3a"), 0.01)
    b((0.55, 0.3, 0.13), (-0.35, 0.9, 0.12), WHITE, 0.05)
    b((0.7, 1.25, 0.08), (-0.35, 0.3, 0.09), BLUE, 0.03)


def tent():
    _tent(CANVAS, C("#b5583e"))


def tent_goblin():
    _tent(HIDE, HIDE_D, 1.1, 1.1, 1.5)
    for x, z, r in ((0.55, 0.62, 0.17), (-0.62, 0.5, 0.2), (-0.3, 1.0, 0.13)):  # patches
        s = 1 if x > 0 else -1
        ring(r * 0.6, 0.02, (x + s * 0.03, -0.25, z), C("#5f7a3a"), 7, 4, (0, s * 0.94, 0))
    for s in (-1, 1):  # horns on the ridge
        rod((0, -1.16, 1.55), (s * 0.24, -1.2, 1.74), 0.05, BONE, 6, 0.035)
        rod((s * 0.24, -1.2, 1.74), (s * 0.26, -1.22, 1.98), 0.035, BONE, 6, 0.005)


def log_seat():
    lathe([(0.17, -0.75), (0.19, -0.72), (0.18, 0), (0.19, 0.72), (0.17, 0.75)], (0, 0, 0.19), BEAM, 9, (0, PI / 2, 0))
    for s in (-1, 1):
        lathe([(0.15, -0.012), (0.15, 0.012)], (s * 0.755, 0, 0.19), PALE, 9, (0, PI / 2, 0))
        lathe([(0.08, -0.016), (0.08, 0.016)], (s * 0.755, 0, 0.19), WOOD, 9, (0, PI / 2, 0))
    b((0.5, 0.3, 0.03), (0.2, 0, 0.375), RED, 0.012)


def wood_pile():
    random.seed(3)
    for row, n in enumerate((5, 4, 3)):
        for i in range(n):
            x, z, r = (i - (n - 1) / 2) * 0.3, 0.15 + row * 0.255, 0.142 + random.uniform(-0.01, 0.006)
            lathe([(r, -0.5), (r, 0.5)], (x, random.uniform(-0.05, 0.05), z), random.choice((BEAM, DARK)), 8, (PI / 2, 0, 0))
            for y in (-0.56, 0.56):
                lathe([(r * 0.86, -0.02), (r * 0.86, 0.02)], (x, y, z), PALE, 8, (PI / 2, 0, 0))
    for s in (-1, 1):
        rod((s * 0.82, 0, 0), (s * 0.8, 0, 0.85), 0.045, WOOD, 6)


def chop_block():
    lathe([(0.36, 0), (0.31, 0.1), (0.3, 0.44)], (0, 0, 0), BEAM, 11)
    drum(0, 0, 0.43, 0.27, 0.025, PALE, 11)
    ring(0.15, 0.008, (0, 0, 0.457), WOOD, 11, 3)
    rod((0.02, 0, 0.5), (0.52, -0.08, 0.95), 0.026, WOOD, 6)  # the axe, left in the block
    b((0.26, 0.05, 0.17), (0.03, 0, 0.5), STEEL, 0.015, (0, 0.72, 0))
    for x, y, a in ((0.55, 0.35, 0.4), (-0.52, 0.25, 1.4), (-0.42, -0.45, 2.3), (0.4, -0.5, 0.1)):
        b((0.36, 0.13, 0.11), (x, y, 0.055), PALE, 0.012, (0, 0, a))


def drying_rack():
    for s in (-1, 1):
        for y in (-0.3, 0.3):
            rod((s * 0.9, y, 0), (s * 0.9, -y * 0.2, 1.45), 0.035, WOOD, 6)
    rod((-1.05, 0, 1.36), (1.05, 0, 1.36), 0.03, DARK, 6)
    for i in range(5):  # fish
        x, col = -0.66 + i * 0.33, C(("#8fb4c8", "#c89a78", "#9ab8a0")[i % 3])
        rod((x, 0, 1.36), (x, 0, 1.2), 0.008, ROPE, 3)
        ball(0.12, (x, 0, 0.98), col, (0.75, 0.3, 1.7), 8)
        cloth([((x - 0.1, 0.012, 0.68), (x + 0.1, 0.012, 0.68), (x, 0.012, 0.83))], col)


def wagon():
    """A covered traveller's wagon, its shafts resting on the ground."""
    b((1.2, 2.1, 0.09), (0, 0.1, 0.62), WOOD, 0.015)
    for s in (-1, 1):
        for k in range(2):
            b((0.06, 2.1, 0.17), (s * 0.6, 0.1, 0.76 + k * 0.19), WOOD if k else PALE, 0.012)
        rod((s * 0.36, -0.95, 0.6), (s * 0.3, -2.0, 0.06), 0.035, DARK, 6)
        for y in (-0.55, 0.75):
            ring(0.4, 0.045, (s * 0.74, y, 0.44), DARK, 16, 5, (0, PI / 2, 0))
            lathe([(0.09, -0.07), (0.09, 0.07)], (s * 0.74, y, 0.44), IRON, 8, (0, PI / 2, 0))
            for i in range(4):
                a = i * PI / 4
                v = Vector((0, math.cos(a), math.sin(a))) * 0.39
                c = Vector((s * 0.74, y, 0.44))
                rod(c - v, c + v, 0.02, WOOD, 4)
    for y in (-0.55, 0.75):
        rod((-0.74, y, 0.44), (0.74, y, 0.44), 0.04, IRON, 6)
    n = 8  # the canvas hood
    arc = [(0.66 * math.cos(PI * i / n), 0.95 + 0.86 * math.sin(PI * i / n)) for i in range(n + 1)]
    ys = (-1.0, -0.25, 0.5, 1.2)
    for j in range(3):
        cloth([((arc[i][0], ys[j], arc[i][1]), (arc[i][0], ys[j + 1], arc[i][1]), (arc[i + 1][0], ys[j + 1], arc[i + 1][1]), (arc[i + 1][0], ys[j], arc[i + 1][1]))
               for i in range(n)], CANVAS if j % 2 else C("#dcc797"))
    for y in ys:
        for i in range(n):
            rod((arc[i][0] * 1.01, y, arc[i][1]), (arc[i + 1][0] * 1.01, y, arc[i + 1][1]), 0.022, WOOD, 4)
    b((0.5, 0.45, 0.4), (-0.25, -0.5, 0.87), PALE, 0.02)
    ball(0.26, (0.26, -0.55, 0.86), HIDE, (1, 1, 0.9), 9)


# ------------------------------------------------------------------ the goblins' camp

def goblin_totem():
    drum(0, 0, 0, 0.26, 0.12, RUIN_D, 8)
    for i, (z, col, k) in enumerate(((0.1, C("#6f8f3c"), 1.1), (0.78, C("#a5553a"), 1), (1.44, C("#c79a3e"), 0.9))):
        b((0.5 * k, 0.46 * k, 0.62 * k), (0, 0, z + 0.32), col, 0.05)
        for s in (-1, 1):
            ball(0.085 * k, (s * 0.12 * k, -0.235 * k, z + 0.43), WHITE, (1, 0.5, 1), 7)
            ball(0.04 * k, (s * 0.12 * k, -0.275 * k, z + 0.42), IRON, (1, 0.5, 1), 6)
            rod((s * 0.09, -0.24 * k, z + 0.2), (s * 0.09, -0.27 * k, z + 0.09), 0.03, BONE, 5, 0.004)
            if i == 1:
                b((0.62, 0.05, 0.26), (s * 0.5, 0.02, z + 0.4), HIDE_D, 0.03, (0, -s * 0.35, 0))
            else:
                rod((s * 0.24 * k, 0, z + 0.4), (s * 0.48 * k, 0, z + 0.62), 0.07, col, 6, 0.012)
        b((0.28 * k, 0.06, 0.07), (0, -0.23 * k, z + 0.2), IRON, 0.015)
    for s in (-1, 1):
        rod((s * 0.1, 0, 2.0), (s * 0.24, 0, 2.42), 0.05, BONE, 6, 0.008)


def palisade():
    random.seed(8)
    for i in range(7):
        x, h = -0.86 + i * 0.287, 1.35 + random.uniform(-0.18, 0.2)
        lathe([(0.13, 0), (0.125, h), (0.006, h + 0.3)], (x, random.uniform(-0.04, 0.04), 0), random.choice((WOOD, BEAM, DARK)), 7, (random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), 0))
    for z in (0.45, 1.05):
        rod((-1.0, -0.15, z), (1.0, -0.15, z + 0.04), 0.035, ROPE, 5)


# ------------------------------------------------------------------ the old ruins

def _block_wall(w, rows, seed, broken=True):
    random.seed(seed)
    h = 0.34
    for r in range(rows):
        x = -w / 2 + (0.0 if r % 2 else -0.12)
        while x < w / 2 - 0.1:
            L = min(random.uniform(0.42, 0.7), w / 2 - x)
            top = rows * (0.45 + 0.55 * math.sin((x + w / 2) / w * PI * 0.8 + 0.5)) if broken else rows
            if r < top:
                b((L - 0.02, 0.42 + random.uniform(-0.03, 0.03), h - 0.02), (x + L / 2, 0, h * (r + 0.5)), random.choice((RUIN, RUIN_D, RUIN_L)), 0.035)
                if r >= top - 1.4 and random.random() < 0.7:
                    b((L * 0.85, 0.4, 0.05), (x + L / 2, 0.01, h * (r + 1)), MOSS, 0.02)
            x += L


def ruin_wall():
    _block_wall(2.8, 5, 4)
    for x, y, s in ((-1.1, -0.55, 0.2), (0.9, -0.5, 0.24), (1.2, 0.5, 0.17)):
        b((s * 1.8, s * 1.3, s), (x, y, s / 2), RUIN, 0.03, (0, 0, x * 2))


def _column(h, broken):
    b((0.86, 0.86, 0.16), (0, 0, 0.08), RUIN_D, 0.03)
    lathe([(0.4, 0.16), (0.4, 0.24), (0.33, 0.32), (0.3, h), ], (0, 0, 0), RUIN_L, 12)
    for i, a, x, y in around(8, 0.31):
        rod((x, y, 0.36), (x * 0.94, y * 0.94, h - 0.08), 0.032, RUIN, 4)
    if broken:
        rock((0.3, 0.3, 0.16), (0, 0, h), RUIN, 5, 1)
        lathe([(0.29, -0.4), (0.29, 0.4)], (0.85, -0.35, 0.28), RUIN_L, 12, (PI / 2, 0, 0.7))
    else:
        lathe([(0.32, h), (0.42, h + 0.14), (0.42, h + 0.2)], (0, 0, 0), RUIN, 12)
        b((0.92, 0.92, 0.16), (0, 0, h + 0.27), RUIN_L, 0.03)
    for i, a, x, y in around(5, 0.36, 0.4):  # ivy up one side
        if i < 3:
            for k in range(4):
                z = 0.25 + k * 0.3 + i * 0.1
                leaf((x * 0.92, y * 0.92, z), (x * 1.35, y * 1.35, z - 0.1), 0.09, LEAF if k % 2 else LEAF_D, face=(x, y, 0.6))


def ruin_column():
    _column(2.7, False)


def ruin_column_broken():
    _column(1.25, True)


def ruin_arch():
    for s in (-1, 1):
        for i in range(5):
            b((0.62, 0.62, 0.42), (s * 1.2, 0, 0.21 + i * 0.43), (RUIN, RUIN_L, RUIN_D)[(i + s) % 3], 0.04)
        b((0.8, 0.8, 0.14), (s * 1.2, 0, 2.2), RUIN_D, 0.03)
    n = 9
    for i in range(n):
        a = PI * (i + 0.5) / n
        if i == 6:  # one stone has fallen out
            b((0.42, 0.55, 0.5), (0.5, -0.85, 0.2), RUIN, 0.04, (0.3, 0.2, 0.5))
            continue
        b((0.4, 0.56, 0.5 if i != n // 2 else 0.62), (1.2 * math.cos(a), 0, 2.27 + 1.2 * math.sin(a)), GOLD if i == n // 2 else (RUIN, RUIN_L)[i % 2], 0.03, (0, PI / 2 - a, 0))
    for x, k in ((-1.5, 6), (-1.0, 4), (1.45, 3)):
        for j in range(k):
            z = 2.2 - j * 0.27
            leaf((x, -0.34, z), (x + 0.09 * (-1) ** j, -0.44, z - 0.3), 0.11, (LEAF, LEAF_D)[j % 2], face=(0, -1, 0.3))
    b((0.7, 0.6, 0.06), (-1.2, 0, 2.3), MOSS, 0.02)


def ruin_statue():
    """A moss-grown knight leaning on a sword, one arm lost to time."""
    b((1.1, 1.1, 0.3), (0, 0, 0.15), RUIN_D, 0.04)
    b((0.86, 0.86, 0.3), (0, 0, 0.45), RUIN, 0.04)
    b((0.5, 0.03, 0.13), (0, -0.44, 0.46), GOLD, 0.01)
    lathe([(0.34, 0.6), (0.29, 0.9), (0.22, 1.3), (0.31, 1.62), (0.27, 1.86), (0.11, 1.94)], (0, 0, 0), RUIN_L, 10)
    ball(0.2, (0, 0, 2.12), RUIN_L, (1, 1, 1.12), 10)
    lathe([(0.215, 2.1), (0.215, 2.2), (0.13, 2.36), (0.01, 2.43)], (0, 0, 0), RUIN, 10)
    b((0.05, 0.06, 0.3), (0, -0.21, 2.14), RUIN_D, 0.01)
    b((0.32, 0.05, 0.05), (0, -0.2, 2.12), RUIN_D, 0.01)
    for s in (-1, 1):
        ball(0.17, (s * 0.31, 0, 1.76), RUIN, n=8)
    rod((-0.33, -0.02, 1.72), (-0.27, -0.28, 1.45), 0.085, RUIN_L, 7)
    rod((-0.27, -0.28, 1.45), (-0.02, -0.4, 1.5), 0.075, RUIN_L, 7)
    rod((0.35, 0, 1.72), (0.41, -0.03, 1.55), 0.09, RUIN_L, 7)
    b((0.11, 0.04, 0.86), (0, -0.41, 1.03), RUIN, 0.012)
    b((0.4, 0.07, 0.07), (0, -0.41, 1.47), RUIN_D, 0.015)
    rod((0, -0.41, 1.5), (0, -0.41, 1.68), 0.035, RUIN_D, 6)
    for x, y, z, r in ((0.32, 0.02, 1.9, 0.12), (-0.1, 0.05, 2.38, 0.1), (0.3, -0.25, 0.62, 0.16), (-0.36, 0.2, 0.62, 0.14)):
        ball(r, (x, y, z), MOSS, (1, 1, 0.35), 7)


def standing_stone():
    rock((0.42, 0.26, 1.15), (0, 0, 0.75), RUIN_D, 3)
    rock((0.24, 0.2, 0.14), (0.42, -0.2, 0.06), ROCK_D, 1, 1)
    ball(0.26, (0.02, 0.02, 1.72), MOSS, (1, 0.7, 0.35), 8)


def rune_stone():
    """A standing stone whose carving still glows."""
    b((0.72, 0.36, 1.7), (0, 0, 0.8), RUIN_D, 0.1, (0.04, 0.03, 0))
    b((0.62, 0.34, 0.24), (0.02, 0.03, 1.7), RUIN, 0.08, (0.04, 0.12, 0))
    ring(0.17, 0.022, (0, -0.2, 1.28), MOON, 12, 4, (PI / 2, 0, 0))
    for z, w in ((0.92, 0.26), (0.74, 0.16), (0.56, 0.26)):
        b((w, 0.03, 0.04), (0, -0.2, z), MOON, 0)
    b((0.04, 0.03, 0.52), (0, -0.2, 0.8), MOON, 0)
    for x, y, r in ((-0.36, -0.1, 0.16), (0.34, 0.12, 0.19)):
        ball(r, (x, y, 0.04), MOSS, (1, 1, 0.5), 7)


def moon_shrine():
    """The spring's shrine: a stepped dais, a stone crescent and a crystal floating in it."""
    for i, (r, h) in enumerate(((1.35, 0.16), (1.05, 0.32), (0.74, 0.48))):
        lathe([(r, 0), (r, h - 0.03), (r - 0.04, h)], (0, 0, 0), (RUIN_D, RUIN, RUIN_L)[i], 12)
    ring(0.88, 0.02, (0, 0, 0.325), MOON, 24, 3)
    n = 13
    for i in range(n):  # the crescent, thick at the foot and fine at the horns
        a = -PI / 2 + (i - (n - 1) / 2) * 0.36
        k = 1 - abs(i - (n - 1) / 2) / ((n - 1) / 2 + 0.7)
        b((0.32, 0.12 + 0.2 * k, 0.1 + 0.28 * k), (0.72 * math.cos(a), 0.1, 1.35 + 0.72 * math.sin(a)), RUIN_L if i % 2 else WHITE, 0.03, (0, -a - PI / 2, 0))
    shard(0.5, 0.15, (0, 0.05, 1.38), C("#8ae8ff", "gem"))
    shard(0.24, 0.15, (0, 0.05, 1.4), C("#8ae8ff", "gem"), (PI, 0))
    for i, a, x, y in around(4, 1.18, PI / 4):
        lathe([(0.075, 0.16), (0.075, 0.32)], (x, y, 0), WHITE, 7)
        flame((x, y, 0.33), 0.14)


def stone_lantern():
    b((0.44, 0.44, 0.12), (0, 0, 0.06), RUIN_D, 0.03)
    lathe([(0.12, 0.1), (0.09, 0.55), (0.16, 0.66)], (0, 0, 0), RUIN, 8)
    b((0.4, 0.4, 0.07), (0, 0, 0.69), RUIN_L, 0.02)
    b((0.24, 0.24, 0.26), (0, 0, 0.85), EMBER, 0)
    for x in (-0.14, 0.14):
        for y in (-0.14, 0.14):
            b((0.06, 0.06, 0.27), (x, y, 0.85), RUIN, 0.01)
    lathe([(0.36, 0.98), (0.3, 1.05), (0.09, 1.2), (0.05, 1.3), (0.004, 1.34)], (0, 0, 0), RUIN_D, 4, (0, 0, PI / 4))
    ball(0.15, (0.12, 0.05, 1.1), MOSS, (1, 1, 0.35), 7)


# ------------------------------------------------------------------ the deep woods

def _mushroom(x, y, h, r, cap, spots, gill, lean=0.0):
    top = (x + lean, y, h)
    lathe([(r * 0.3, 0), (r * 0.2, h * 0.3), (r * 0.17, h * 0.8), (r * 0.22, h)], (x, y, 0), C("#efe3cc"), 9, (0, math.atan2(lean, h), 0))
    lathe([(r * 0.2, -0.02), (r * 0.94, 0.0), (r, r * 0.1), (r * 0.9, r * 0.36), (r * 0.55, r * 0.6), (0.004, r * 0.7)], top, cap, 13)
    lathe([(r * 0.86, -0.035), (r * 0.86, -0.012)], top, gill, 13)
    ring(r * 0.2, r * 0.035, (x + lean * 0.72, y, h * 0.72), WHITE, 9, 4)
    if spots:
        for i, a, sx, sy in around(6, r * 0.7, x * 3):
            k = r * (0.13 if i % 2 else 0.09)
            ball(k, (top[0] + sx, y + sy, h + r * 0.49), spots, (1, 1, 0.5), 7)
        ball(r * 0.15, (top[0] + r * 0.08, y, h + r * 0.68), spots, (1, 1, 0.4), 7)


def mushroom_giant():
    _mushroom(0, 0, 1.7, 1.0, RED, WHITE, C("#f0d8b8"), 0.12)
    _mushroom(0.72, -0.45, 0.7, 0.42, RED, WHITE, C("#f0d8b8"), 0.05)
    _mushroom(-0.6, -0.5, 0.42, 0.28, C("#d8663f"), WHITE, C("#f0d8b8"))


def mushroom_glow():
    g, cap = C("#6affd0", "glow"), C("#3a6f9c")
    _mushroom(0, 0, 1.45, 0.72, cap, g, g, -0.1)
    _mushroom(-0.55, -0.4, 0.75, 0.38, C("#4a58a8"), g, g)
    _mushroom(0.5, -0.35, 0.45, 0.27, cap, g, g, 0.05)


def mushroom_ring():
    random.seed(2)
    for i, a, x, y in around(11, 1.15):
        k = random.uniform(0.75, 1.25)
        x, r = x * random.uniform(0.94, 1.06), 0.13 * k
        rod((x, y, 0), (x, y, 0.17 * k), 0.035 * k, WHITE, 5)
        lathe([(r * 0.6, 0.15 * k), (r, 0.17 * k), (r * 0.7, 0.24 * k), (0.004, 0.28 * k)], (x, y, 0), C(("#d8a45a", "#c8553f", "#e0c890")[i % 3]), 8)


def fallen_tree():
    lathe([(0.42, -1.6), (0.36, -1.3), (0.33, 0.4), (0.27, 1.7)], (0, 0, 0.33), BEAM, 10, (0, PI / 2, 0))
    lathe([(0.24, -0.02), (0.24, 0.02)], (1.7, 0, 0.33), PALE, 10, (0, PI / 2, 0))
    for i, a, y, z in around(7, 0.62, 0.3):  # the torn-up roots
        rod((-1.5, y * 0.4, 0.33 + z * 0.4), (-1.85 - 0.12 * (i % 2), y * 1.1, max(0.02, 0.36 + z * 1.1)), 0.1, DARK, 5, 0.02)
    rod((0.5, 0, 0.55), (0.85, 0.3, 1.15), 0.09, BEAM, 6, 0.05)
    rod((0.95, -0.15, 0.4), (1.35, -0.75, 0.62), 0.07, BEAM, 6, 0.03)
    for x, k in ((-1.0, 1.0), (-0.35, 1.2), (0.25, 0.8), (1.2, 0.7)):
        ball(0.3 * k, (x, 0.03, 0.6), MOSS, (1.3, 0.8, 0.36), 8)
    for i in range(4):  # shelf fungus
        lathe([(0.15 - i * 0.015, 0), (0.12, 0.05), (0.01, 0.07)], (-0.75 + i * 0.27, -0.34, 0.3 + 0.1 * (i % 2)), C("#e0a35a"), 8)
    for x, y in ((0.6, -0.55), (-0.4, 0.6)):
        for i, a, fx, fy in around(6, 0.4, x):
            leaf((x, y, 0.03), (x + fx, y + fy, 0.3), 0.07, LEAF_D if i % 2 else LEAF, 0.05)


def lily_pads():
    random.seed(6)
    for i, (x, y, r) in enumerate(((-0.55, 0.1, 0.33), (0.1, -0.45, 0.27), (0.5, 0.2, 0.36), (-0.1, 0.55, 0.23), (-0.75, -0.55, 0.2))):
        a0 = random.uniform(0, 6)
        rim = [(x + r * math.cos(a0 + 0.25 + 5.8 * k / 12), y + r * math.sin(a0 + 0.25 + 5.8 * k / 12), 0.035) for k in range(13)]
        cloth([[(x, y, 0.03)] + rim], (LEAF, LEAF_D)[i % 2], 0.012)
        if i in (0, 2):
            for j, a, px, py in around(7, 0.13, i):
                leaf((x, y, 0.05), (x + px, y + py, 0.17), 0.045, C("#f7b6d6" if j % 2 else "#fbd9e8"), face=(-px, -py, 0.4))
            ball(0.04, (x, y, 0.08), GOLD, n=6)


def reeds():
    random.seed(4)
    for i in range(13):
        x, y, h = random.uniform(-0.38, 0.38), random.uniform(-0.38, 0.38), random.uniform(0.75, 1.35)
        t = (x * 1.35, y * 1.35, h)
        if i % 3 == 0:
            rod((x, y, 0), t, 0.014, LEAF_D, 4)
            rod((t[0], t[1], h - 0.04), (t[0] * 1.03, t[1] * 1.03, h + 0.2), 0.04, BEAM, 6)
        else:
            leaf((x, y, 0), t, 0.035, LEAF if i % 2 else LEAF_D, -0.04, face=(0.3, -1, 0.2))


# ------------------------------------------------------------------ the beach

def shipwreck():
    """The bow half of a ship, on her side in the sand: ribs, a few planks, a snapped mast."""
    N = 7
    def rib(t, a):  # t 0 at the break to 1 at the stem, a from keel up either side
        w, h = 1.55 * (1 - t ** 2.2) + 0.05, 1.5 + 0.75 * t * t
        return Vector((w * math.sin(a), 2.2 - 4.4 * t, 0.12 + h * (1 - math.cos(a)) * 0.95))
    M = Matrix.Rotation(0.3, 4, "Y")
    P = lambda t, a: tuple(M @ rib(t, a) + Vector((0, 0, 0.12)))
    for i in range(N):
        t = i / (N - 1) * 0.94
        for s in (-1, 1):
            top = (1.5, 1.25, 1.45, 0.95, 1.5, 1.5, 1.5)[(i + (s > 0) * 3) % 7]
            pts = [P(t, s * top * k / 5) for k in range(6)]
            for p, q in zip(pts, pts[1:]):
                rod(p, q, 0.075, BEAM, 5)
    for s in (-1, 1):  # what is left of her planking
        for j in range(6):
            a0, a1 = 0.16 + j * 0.215, 0.35 + j * 0.215
            lo = (0, 0.12, 0, 0.3, 0.16, 0.45)[j] if s < 0 else (0, 0.3, 0.14, 0.5, 0.36, 0.62)[j]
            cuts = [lo + (0.94 - lo) * k / 4 for k in range(5)]
            for t0, t1 in zip(cuts, cuts[1:]):
                q = [P(t0, s * a0), P(t1, s * a0), P(t1, s * a1), P(t0, s * a1)]
                cloth([q if s < 0 else q[::-1]], (WOOD, C("#8a5a38"), C("#7a6a58"))[(j + (s > 0)) % 3], 0.06)
    keel = [P(k / 6 * 0.98, 0) for k in range(7)]
    for p, q in zip(keel, keel[1:]):
        rod(p, q, 0.1, DARK, 6)
    rod(P(0.96, 0), P(0.99, 1.75), 0.1, DARK, 6)
    rod((0.35, 0.5, 0.3), (1.25, 0.3, 2.5), 0.12, WOOD, 8, 0.1)
    for i, a, x, y in around(5, 0.08):
        rod((1.25 + x, 0.3 + y, 2.45), (1.29 + x * 1.5, 0.3 + y * 1.5, 2.72), 0.03, PALE, 4, 0.004)
    rod((0.55, -0.6, 1.75), (1.75, 1.15, 1.85), 0.05, WOOD, 6)
    cloth([((0.62, -0.5, 1.72), (1.15, 0.28, 1.78), (1.22, 0.3, 0.95), (0.78, -0.42, 0.75)), ((1.15, 0.28, 1.78), (1.66, 1.02, 1.82), (1.6, 0.9, 1.2), (1.22, 0.3, 0.95))], CANVAS)
    for x, y, r, z in ((-1.35, 1.2, 0.75, 0.0), (1.5, -0.3, 0.8, 0.0), (0.2, 2.1, 0.6, 0.0), (-0.75, -1.3, 0.6, 0.0)):
        ball(r, (x, y, z), SAND, (1.3, 1, 0.3), 10)


def driftwood():
    rod((-0.85, 0.05, 0.12), (0.2, -0.05, 0.16), 0.1, C("#b8a78e"), 7, 0.08)
    rod((0.2, -0.05, 0.16), (0.95, 0.15, 0.3), 0.08, C("#b8a78e"), 7, 0.02)
    rod((-0.2, 0, 0.15), (0.05, 0.45, 0.42), 0.05, C("#c9b9a0"), 6, 0.012)
    rod((0.3, -0.03, 0.18), (0.5, -0.4, 0.3), 0.045, C("#a89880"), 6, 0.012)
    ball(0.3, (-0.6, 0.05, 0), SAND, (1.4, 1, 0.3), 8)


def beach_umbrella():
    rod((0.35, 0.25, 0), (0.25, 0.2, 2.0), 0.03, WHITE, 7)
    n, R, c = 10, 1.15, Vector((0.25, 0.2, 2.02))
    for i in range(n):
        a0, a1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        p = lambda a, r, z: c + Vector((r * math.cos(a), r * math.sin(a), z))
        col = RED if i % 2 else WHITE
        cloth([(p(a0, R, -0.36), p(a1, R, -0.36), p(a1, R * 0.55, -0.07), p(a0, R * 0.55, -0.07)), (p(a0, R * 0.55, -0.07), p(a1, R * 0.55, -0.07), c + Vector((0, 0, 0.05)))], col)
    ball(0.05, c + Vector((0, 0, 0.08)), GOLD, n=6)
    for i in range(5):  # a striped towel
        b((0.72, 0.29, 0.025), (-0.5, -0.62 + i * 0.29, 0.02), BLUE if i % 2 else WHITE, 0.004)
    b((0.5, 0.24, 0.1), (-0.5, 0.52, 0.08), C("#ffd15a"), 0.04)
    ball(0.17, (0.45, -0.6, 0.17), WHITE, n=10)
    ring(0.165, 0.014, (0.45, -0.6, 0.17), RED, 12, 4, (0.6, 0.3, 0))
    ring(0.165, 0.014, (0.45, -0.6, 0.17), BLUE, 12, 4, (-0.7, 1.1, 0))


def sandcastle():
    lathe([(0.85, 0), (0.75, 0.07), (0.004, 0.09)], (0, 0, 0), SAND, 12)
    b((0.68, 0.68, 0.34), (0, 0, 0.22), SAND_D, 0.02)
    for x in (-0.36, 0.36):
        for y in (-0.36, 0.36):
            lathe([(0.17, 0.05), (0.14, 0.5), (0.17, 0.52), (0.17, 0.58)], (x, y, 0), SAND, 9)
            for i, a, p, q in around(5, 0.13):
                b((0.06, 0.06, 0.07), (x + p, y + q, 0.61), SAND, 0.005, (0, 0, a))
    lathe([(0.2, 0.38), (0.17, 0.78), (0.21, 0.81), (0.01, 1.08)], (0, 0, 0), SAND, 10)
    rod((0, 0, 1.03), (0, 0, 1.36), 0.011, WOOD, 4)
    cloth([((0, 0, 1.34), (0, 0, 1.17), (0.21, 0, 1.25))], RED, 0.01)
    b((0.17, 0.04, 0.2), (0, -0.345, 0.17), BEAM, 0.02)
    lathe([(0.1, 0), (0.14, 0.23)], (0.78, -0.45, 0), BLUE, 9)
    rod((-0.75, -0.5, 0.03), (-0.45, -0.68, 0.05), 0.02, WOOD, 5)
    b((0.17, 0.13, 0.03), (-0.83, -0.46, 0.04), RED, 0.012, (0, 0, -0.55))


def shells():
    def star(x, y, r, col, turn):
        for i, a, p, q in around(5, r, turn):
            rod((x, y, 0.03), (x + p, y + q, 0.018), r * 0.3, col, 5, r * 0.07)
        ball(r * 0.34, (x, y, 0.03), col, (1, 1, 0.6), 7)
    star(-0.25, 0.12, 0.2, C("#f0793f"), 0.4)
    star(0.33, -0.22, 0.13, C("#e8557a"), 1.0)
    for x, y, a, col in ((0.24, 0.27, 0.5, "#f7d9c4"), (-0.1, -0.32, 2.2, "#f4b8a4")):  # scallops
        for i in range(5):
            t = a + (i - 2) * 0.33
            rod((x, y, 0.02), (x + 0.15 * math.cos(t), y + 0.15 * math.sin(t), 0.045), 0.012, C(col), 5, 0.034)
    lathe([(0.07, 0), (0.08, 0.05), (0.05, 0.12), (0.045, 0.15), (0.004, 0.26)], (-0.42, -0.2, 0.06), C("#ecc9a0"), 8, (PI / 2, 0, 0.8))


def lobster_pots():
    def pot(x, y, z, turn):
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z")
        T = lambda *v: tuple(M @ Vector(v))
        b((0.62, 0.42, 0.04), (x, y, z + 0.02), WOOD, 0.006, (0, 0, turn))
        for k in (-0.29, 0, 0.29):
            arc = [T(k, 0.2 * math.cos(PI * i / 6), 0.04 + 0.32 * math.sin(PI * i / 6)) for i in range(7)]
            for p, q in zip(arc, arc[1:]):
                rod(p, q, 0.018, PALE, 4)
        for i in range(1, 6):
            v, w = 0.2 * math.cos(PI * i / 6), 0.04 + 0.32 * math.sin(PI * i / 6)
            rod(T(-0.3, v, w), T(0.3, v, w), 0.013, WOOD if i % 2 else DARK, 4)
    pot(-0.2, 0.12, 0, 0.2)
    pot(0.42, -0.2, 0, 1.2)
    pot(-0.08, 0.05, 0.37, -0.25)
    ring(0.17, 0.03, (-0.35, -0.4, 0.03), ROPE, 12, 4)
    ring(0.12, 0.03, (-0.35, -0.4, 0.07), ROPE, 12, 4)
    for s, col in ((0, RED), (1, WHITE)):
        lathe([(0.02, 0), (0.11, 0.09), (0.11, 0.14)] if not s else [(0.11, 0.14), (0.08, 0.24), (0.015, 0.29)], (0.05, -0.52, 0), col, 8)


def boat_upturned():
    """A rowing boat hauled up and turned over for the winter."""
    n, m = 9, 6
    def P(i, j):
        t = i / (n - 1) * 2 - 1
        w = 0.58 * (1 - abs(t) ** 2.6) + 0.015
        a = PI * j / m
        return (w * math.cos(a), t * 1.45, 0.08 + (0.5 - 0.1 * t * t) * math.sin(a) ** 0.8)
    for i in range(n - 1):
        cloth([(P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)) for j in range(m)], WHITE if i in (0, n - 2) else (BLUE if i % 2 else C("#386cae")), 0.03)
    for i in range(n - 1):
        p, q = P(i, m // 2), P(i + 1, m // 2)
        rod((p[0], p[1], p[2] + 0.02), (q[0], q[1], q[2] + 0.02), 0.035, WOOD, 5)
        for j in (0, m):
            rod(P(i, j), P(i + 1, j), 0.035, WOOD, 5)
    for x, a in ((0.85, 0.1), (1.0, -0.06)):  # her oars
        rod((x, -0.9, 0.04), (x + a, 0.75, 0.05), 0.024, PALE, 5)
        b((0.13, 0.42, 0.03), (x + a * 1.1, 0.92, 0.05), PALE, 0.012)


def tide_pool():
    lathe([(0.8, 0.03), (0.004, 0.035)], (0, 0, 0), C("#4c9ad0", "gem"), 14)
    random.seed(9)
    for i, a, x, y in around(11, 0.88):
        s = random.uniform(0.16, 0.3)
        rock((s, s * 0.9, s * 0.8), (x, y, s * 0.3), ROCK_ if i % 3 else ROCK_D, i, 1)
    for x, y, col in ((-0.3, 0.2, "#e8557a"), (0.35, -0.15, "#f0a040")):  # anemones
        for i, a, p, q in around(8, 0.09):
            rod((x, y, 0.03), (x + p, y + q, 0.15), 0.018, C(col), 4, 0.008)
    for x, y, r in ((0.8, 0.35, 0.12), (-0.75, -0.42, 0.14)):
        ball(r, (x, y, 0.22), LEAF_D, (1.2, 1, 0.5), 7)


def sea_arch():
    """A weathered rock arch you can walk under."""
    n = 13
    for i in range(n):
        a = PI * i / (n - 1)
        k = 1 - 0.35 * math.sin(a)
        rock((0.8 * k, 0.75 * k, 0.72 * k), (2.05 * math.cos(a), 0.12 * math.sin(i * 2.1), 0.25 + 2.35 * math.sin(a)), ROCK_ if i % 3 else ROCK_D, i + 2, 2)
    rock((0.55, 0.5, 0.4), (2.6, -0.65, 0.1), ROCK_D, 21, 1)
    rock((0.4, 0.45, 0.3), (-2.55, -0.7, 0.1), ROCK_, 22, 1)
    for x, z, r in ((0.2, 3.1, 0.55), (-0.7, 2.95, 0.4), (1.0, 2.75, 0.35)):
        ball(r, (x, 0, z), MOSS, (1.2, 0.8, 0.3), 8)


# ------------------------------------------------------------------ the mine

def dragon_bones():
    """Something very large died here long ago."""
    spine = [Vector((0.25 * math.sin(i * 0.5), 1.9 - i * 0.42, 0.62 + 0.12 * math.sin(i * 0.6))) for i in range(9)]
    for i, p in enumerate(spine):
        ball(0.15, p, BONE, (1, 0.9, 1), 7)
        rod(p, p + Vector((0, 0.06, 0.28)), 0.05, BONE, 5, 0.01)
        if i:
            rod(spine[i - 1], p, 0.08, C("#d6cbae"), 5)
        if 1 <= i <= 6:
            k = 0.95 - abs(i - 3) * 0.13
            for s in (-1, 1):
                pts = [p + Vector((s * k * math.sin(t) * 0.95, 0, -(1 - math.cos(t)) * 0.36 + 0.02)) for t in (0, 0.55, 1.1, 1.65, 2.2)]
                for j, (u, v) in enumerate(zip(pts, pts[1:])):
                    rod(u, v, 0.055 - j * 0.009, BONE, 5, 0.046 - j * 0.01)
    h = spine[-1] + Vector((0, -0.55, -0.1))  # the skull
    ball(0.36, h, BONE, (0.95, 1.05, 0.8), 10)
    b((0.4, 0.62, 0.24), h + Vector((0, -0.5, -0.1)), BONE, 0.08)
    b((0.34, 0.6, 0.09), h + Vector((0, -0.42, -0.36)), C("#d6cbae"), 0.03, (0.14, 0, 0))
    for s in (-1, 1):
        ball(0.1, h + Vector((s * 0.2, -0.27, 0.07)), IRON, (0.8, 0.7, 1), 7)
        ball(0.03, h + Vector((s * 0.1, -0.8, 0.01)), IRON, n=5)
        rod(h + Vector((s * 0.2, 0.15, 0.2)), h + Vector((s * 0.45, 0.62, 0.52)), 0.085, C("#cbbb94"), 6, 0.01)
        for k in range(3):
            q = h + Vector((s * 0.16, -0.42 - k * 0.15, -0.2))
            rod(q, q + Vector((0, 0, -0.13)), 0.03, WHITE, 5, 0.003)


def spider_eggs():
    silk = C("#e6e2ee")
    for x, y, r in ((0, 0.05, 0.36), (-0.42, -0.14, 0.24), (0.4, -0.1, 0.27), (0.05, -0.42, 0.18)):
        ball(r, (x, y, r * 0.95), silk, (1, 1, 1.2), 10)
        ring(r * 0.93, 0.014, (x, y, r), C("#c9c2d8"), 12, 3, (0.4, 0.3, 0))
    ball(0.09, (0.12, -0.27, 0.5), C("#ff5a6a", "glow"), (1, 0.4, 1), 6)
    ball(0.07, (-0.47, -0.36, 0.32), C("#ff5a6a", "glow"), (1, 0.4, 1), 6)
    for i, a, x, y in around(9, 0.95, 0.2):
        rod((x * 0.3, y * 0.3, 0.35), (x, y, 0.0), 0.012, silk, 3)


def lantern_post():
    rod((0, 0, 0), (0, 0, 1.9), 0.065, BEAM, 7)
    rod((-0.02, 0, 1.78), (0.52, 0, 1.78), 0.045, BEAM, 6)
    rod((0, 0, 1.42), (0.3, 0, 1.76), 0.03, DARK, 5)
    rod((0.45, 0, 1.75), (0.45, 0, 1.6), 0.01, IRON, 4)
    drum(0.45, 0, 1.22, 0.1, 0.04, IRON, 8)
    lathe([(0.075, 1.26), (0.09, 1.38), (0.07, 1.5)], (0.45, 0, 0), EMBER, 8)
    lathe([(0.12, 1.5), (0.03, 1.6)], (0.45, 0, 0), IRON, 8)
    for i, a, x, y in around(4, 0.095):
        rod((0.45 + x, y, 1.25), (0.45 + x, y, 1.5), 0.01, IRON, 4)
    for i, a, x, y in around(5, 0.13):
        rock((0.11, 0.1, 0.09), (x, y, 0.04), ROCK_D, i, 1)


def geode():
    """A split boulder full of amethyst."""
    for s, x in ((-1, -0.58), (1, 0.6)):
        rock((0.34, 0.5, 0.55), (x + s * 0.12, 0.16, 0.3), ROCK_D, 5 + s, 2)
    random.seed(12)
    for i in range(13):
        a, r = random.uniform(-0.75, 0.75), random.uniform(0.4, 0.85)
        shard(r, 0.095, (a * 0.5, random.uniform(-0.38, 0.25), 0.04), C(("#b06aff", "#d49aff", "#8a4ae0")[i % 3], "gem"), (random.uniform(-0.25, 0.4), a * 0.8), i)
    rock((0.18, 0.16, 0.12), (0.2, -0.62, 0.05), ROCK_, 2, 1)
    shard(0.18, 0.05, (-0.25, -0.55, 0), C("#b06aff", "gem"), (0.9, 0.3))


ALL = [tent, tent_goblin, log_seat, wood_pile, chop_block, drying_rack, wagon, goblin_totem, palisade,
       ruin_wall, ruin_column, ruin_column_broken, ruin_arch, ruin_statue, standing_stone, rune_stone, moon_shrine, stone_lantern,
       mushroom_giant, mushroom_glow, mushroom_ring, fallen_tree, lily_pads, reeds,
       shipwreck, driftwood, beach_umbrella, sandcastle, shells, lobster_pots, boat_upturned, tide_pool, sea_arch,
       dragon_bones, spider_eggs, lantern_post, geode]
if "--only" in ARGV:
    _only = ARGV[ARGV.index("--only") + 1].split(",")
    ALL = [f for f in ALL if f.__name__ in _only]
KIT["ALL"] = ALL
exec(compile("import bpy" + _run + _rest, "props.py (build loop)", "exec"), KIT)
