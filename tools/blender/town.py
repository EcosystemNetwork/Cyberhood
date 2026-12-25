"""Town buildings, built in Blender for the Three.js world (game/world3d TOWN_KINDS).

Same style, pipeline and frame as the cottages (cottage.py): walls = tile footprint less 0.7,
1 unit = 1 tile, front facing -Y here, which is +Z (the street) in Three.js.

    tavern       5 x 3 tiles   stone below, jettied timber floor above, glowcap lantern
    smithy       6 x 4 tiles   the Armoury: stone house with an open forge bay
    barn         6 x 4 tiles   red boards, white trim, gambrel roof
    hall         9 x 6 tiles   Hero Hall: dressed stone, blue roof, clock tower over the doors
    lighthouse   2 x 2 tiles   banded tower, gallery and lamp room
    stall_fruit, stall_potion, stall_seed, stall_yard    5 x 3 tiles   one stall, four trades

    blender -b -P tools/blender/town.py -- game/assets3d [name ...]          the game assets
    blender -b -P tools/blender/town.py -- <out_dir> --stills [name ...]     preview renders

Each .glb holds <name> (baked texture), <name>_lod (a quarter of the triangles, same texture) and,
if anything on it is lit, <name>_glow: vertex-coloured faces the game draws unlit.
Stills: <name>.png and orthographic _front/_side/_top.png; "street" sets them all side by side.
"""
import math
import random
import sys
from contextlib import contextmanager
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STILLS = "--stills" in ARGS
ARGS = [a for a in ARGS if a != "--stills"]
OUT = Path(ARGS[0] if ARGS else ".").resolve()

# The cottage kit's materials and helpers. cottage.py builds and exports as soon as it is run,
# so take only its definitions: everything above the loop at the bottom.
_src = (HERE / "cottage.py").read_text()
_defs, _loop, _ = _src.partition("\nfor variant in (")
assert _loop, "cottage.py no longer ends in its build loop; update town.py"
KIT = {"__name__": "cottage_kit", "__file__": str(HERE / "cottage.py")}
exec(compile(_defs, "cottage.py", "exec"), KIT)
box, sphere, cylinder, prism, material, hexc = (KIT[k] for k in ("box", "sphere", "cylinder", "prism", "material", "hexc"))
PARTS, MATS = KIT["PARTS"], KIT["MATS"]


# ------------------------------------------------------------------ materials

def mat(name, color, kind="flat", color2=None, scale=6.0):
    return lambda: material(name, color, kind, color2, scale)


def glow(name, color, strength):
    def make():
        m = material(name, color, scale=3)
        m["glow"] = color
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = hexc(color)
        b.inputs["Emission Strength"].default_value = strength
        return m
    return make


TIMBER = mat("timber", "#5a3a22", "wood", scale=3)
PLANK = mat("plank", "#94663c", "plank", scale=8)
DARKPLANK = mat("darkplank", "#6e4828", "plank", scale=8)
STAVE = mat("stave", "#94663c", "wood", scale=3)  # upright boards: the grain runs up them
DARKSTAVE = mat("darkstave", "#6e4828", "wood", scale=3)
PLASTER = mat("plaster", "#efe2c2", scale=9)
STONE = mat("stone", "#a8a296", "brick", "#8e887c", 3.2)
SLAB = mat("slab", "#8f897e", scale=7)
IRON = mat("iron", "#3b3c42", scale=10)
STEEL = mat("steel", "#aab4c0", scale=10)
GOLD = mat("gold", "#e0b048")
WARM = glow("warmglass", "#ffc466", 0.45)
LEAF = mat("leaf", "#4f9a3a", scale=20)


def shades(name, *cols):
    return [mat(f"{name}{i}", c, scale=12) for i, c in enumerate(cols)]


# ------------------------------------------------------------------ geometry

def mesh(name, verts, faces, m, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location, o.rotation_euler = loc, rot
    bpy.context.collection.objects.link(o)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 1, "ANGLE"
    me.materials.append(m())
    PARTS.append(o)
    return o


def lathe(profile, loc, m, n=12, rot=(0, 0, 0)):
    """Turned shape from (radius, z) points, bottom to top; ends are capped."""
    vs = [(r * math.cos(a), r * math.sin(a), z) for r, z in profile for a in (2 * math.pi * i / n for i in range(n))]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(profile) - 1) for i in range(n)]
    fs += [tuple(range(n)), tuple(range((len(profile) - 1) * n, len(profile) * n))]
    return mesh("lathe", vs, fs, m, loc, rot)


def extrude(outline, depth, loc, m, rot=(0, 0, 0), bevel=0):
    """A flat (x, z) outline given thickness along Y, centred on loc."""
    n = len(outline)
    vs = [(x, y, z) for y in (-depth / 2, depth / 2) for x, z in outline]
    fs = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh("extrude", vs, fs, m, loc, rot, bevel)


@contextmanager
def moved(loc, turn=0.0):
    """Everything built inside is turned about Z, then moved to loc."""
    first = len(PARTS)
    yield
    bpy.context.view_layer.update()
    M = Matrix.Translation(loc) @ Matrix.Rotation(turn, 4, "Z")
    for o in PARTS[first:]:
        o.matrix_world = M @ o.matrix_world


def slope(x0, x1, ridge, eave, tiles, rows, seg=0.62):
    """Shingle rows on one roof slope: ridge and eave are (y, z), the eave lower."""
    (ry, rz), (ey, ez) = ridge, eave
    L, a = math.hypot(ey - ry, ez - rz), math.atan2(ez - rz, abs(ey - ry))
    side = 1 if ey > ry else -1
    box((x1 - x0 - 0.06, L - 0.04, 0.03), ((x0 + x1) / 2, (ry + ey) / 2, (rz + ez) / 2 - 0.045), TIMBER, 0, rot=(side * a, 0, 0))  # boarding under the tiles
    n = max(1, round((x1 - x0) / seg))
    w = (x1 - x0) / n
    for i in range(rows):
        t = (i + 0.5) / rows
        y, z = ry + (ey - ry) * t, rz + (ez - rz) * t
        off = w / 4 * (1 if i % 2 else -1)
        for k in range(n):
            lo, hi = x0 + w * k + off, x0 + w * (k + 1) + off
            lo, hi = (x0 if k == 0 else lo), (x1 if k == n - 1 else hi)  # joints stagger, ends stay flush
            box(((hi - lo) * 0.975, L / rows + 0.08, 0.045), ((lo + hi) / 2, y, z), random.choice(tiles), 0.012, segments=1,
                rot=(side * (a + 0.035) + random.uniform(-0.01, 0.01), random.uniform(-0.008, 0.008), 0))


def gable_roof(W, D, H, tiles, ridge, rows=10, over=0.4, ends=(0.3, 0.3), roll=0.1, seg=0.62):
    """45 degree roof along X over a W x D box with eaves at H. Returns the ridge height."""
    top, run = H + D / 2, D / 2 + over
    for s in (-1, 1):
        slope(-W / 2 - ends[0], W / 2 + ends[1], (0, top + 0.13), (s * run, top + 0.13 - run), tiles, rows, seg)
    cylinder(roll, W + sum(ends) + 0.06, ((ends[1] - ends[0]) / 2, 0, top + 0.06 + roll), ridge, rot=(0, math.pi / 2, 0), verts=8)
    return top


def rafters(W, D, H, tie=True):
    """The timber triangle on both gable ends."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            box((0.1, 0.1, D / 2 * math.sqrt(2) + 0.1), (sx * (W / 2 + 0.03), sy * D / 4, H + D / 4), TIMBER, 0.015, segments=1, rot=(sy * math.pi / 4, 0, 0))
        if tie:
            box((0.1, 0.1, D / 2), (sx * (W / 2 + 0.03), 0, H + D / 4 - 0.05), TIMBER, 0.015, segments=1)


def window(w, h, loc, panes=(2, 2), glass=WARM, turn=0.0, sill=True):
    """Framed window facing -Y (turned about Z), loc on the wall face."""
    with moved(loc, turn):
        box((w, 0.1, h), (0, 0, 0), TIMBER, 0.015, segments=1)
        box((w - 0.18, 0.06, h - 0.18), (0, -0.03, 0), glass, 0)
        for i in range(1, panes[0]):
            box((0.04, 0.05, h - 0.16), (-(w - 0.18) / 2 + (w - 0.18) * i / panes[0], -0.055, 0), TIMBER, 0)
        for i in range(1, panes[1]):
            box((w - 0.16, 0.05, 0.04), (0, -0.055, -(h - 0.18) / 2 + (h - 0.18) * i / panes[1]), TIMBER, 0)
        if sill:
            box((w + 0.1, 0.18, 0.06), (0, -0.07, -h / 2 - 0.02), TIMBER, 0.015, segments=1)


def flower_box(w, loc):
    x, y, z = loc
    box((w, 0.2, 0.16), loc, DARKPLANK, 0.02, segments=1)
    flowers = shades("flower", "#ff7aa8", "#ffe066", "#ffffff", "#c08aff")
    n = max(4, round(w / 0.12))
    for j in range(n):
        fx = x - w / 2 + w * (j + 0.5) / n
        sphere(0.085, (fx, y - 0.01, z + 0.11 + random.uniform(-0.02, 0.03)), LEAF, (1, 1, 0.8))
        if j % 2 == 0:
            sphere(0.05, (fx, y - 0.07, z + 0.17 + random.uniform(0, 0.04)), random.choice(flowers))


def barrel(loc, r=0.27, h=0.68, rot=(0, 0, 0), top=DARKPLANK):
    with moved(loc):
        prof = [(r * 0.8, -h / 2), (r * 0.95, -h / 4), (r, 0), (r * 0.95, h / 4), (r * 0.8, h / 2)]
        parts = [lathe(prof, (0, 0, 0), STAVE), lathe([(r * 0.7, 0), (r * 0.7, 0.01)], (0, 0, h / 2 - 0.004), top)]
        for z in (-0.3, 0.3):
            parts.append(lathe([(r * 0.94, z * h - 0.03), (r * 0.94, z * h + 0.03)], (0, 0, 0), IRON))
        bpy.context.view_layer.update()
        R = Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[0], 4, "X") @ Matrix.Rotation(rot[1], 4, "Y")
        for o in parts:
            o.matrix_world = R @ o.matrix_world


def door(loc, w=0.95, h=1.65):
    """Planked door with iron straps in a timber frame; loc is the foot of the door on the wall."""
    with moved(loc):
        for s in (-1, 1):
            box((0.13, 0.16, h), (s * w / 2, -0.03, h / 2), TIMBER, 0.02, segments=1)
        box((w + 0.3, 0.2, 0.16), (0, -0.04, h + 0.04), TIMBER, 0.025, segments=1)
        n = 4
        for i in range(n):
            box(((w - 0.13) / n - 0.012, 0.07, h - 0.04), (-(w - 0.13) / 2 + (w - 0.13) * (i + 0.5) / n, -0.02, h / 2), mat("door", "#8a5230", "wood", scale=3), 0.012, segments=1)
        for z in (0.3, h - 0.35):
            box((w - 0.2, 0.03, 0.07), (-0.02, -0.065, z), IRON, 0)
        sphere(0.05, (w / 2 - 0.2, -0.09, h * 0.5), GOLD)


def mushroom(loc, s, cap, stem=None, tilt=(0, 0, 0)):
    stem = stem or mat("mstem", "#efe6cf")
    with moved(loc):
        lathe([(0.16 * s, 0), (0.11 * s, 0.25 * s), (0.12 * s, 0.5 * s)], (0, 0, 0), stem, 8, tilt)
        lathe([(0.1 * s, 0.42 * s), (0.44 * s, 0.4 * s), (0.46 * s, 0.5 * s), (0.36 * s, 0.7 * s), (0.18 * s, 0.82 * s), (0.02 * s, 0.85 * s)], (0, 0, 0), cap, 12, tilt)


# ------------------------------------------------------------------ the buildings

GLOWCAP = glow("glowcap", "#4fe0c0", 0.7)


def tavern():
    W, D, G, H = 4.3, 2.3, 2.0, 3.7  # walls, ground floor height, eave height
    F, JET = -D / 2, 0.32            # ground floor front; how far the upper floor steps out
    U, UD, UY = F - JET, D + JET, -JET / 2
    green, ridge = shades("green", "#4f8a3a", "#457c34", "#5c9844"), mat("greenridge", "#33602a", scale=10)

    # ground floor: stone, on a wider footing, with dressed corner stones
    box((W + 0.18, D + 0.18, 0.35), (0, 0, 0.175), SLAB, 0.04)
    box((W, D, G - 0.3), (0, 0, 0.3 + (G - 0.3) / 2), STONE, 0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for i in range(5):
                long = i % 2
                box((0.36 if long else 0.24, 0.24 if long else 0.36, 0.3), (sx * (W / 2 - (0.13 if long else 0.07)), sy * (D / 2 - (0.07 if long else 0.13)), 0.52 + i * 0.32), SLAB, 0.025, segments=1)

    # the jetty: joist ends and a heavy beam carrying the upper floor
    for i in range(9):
        box((0.13, JET + 0.24, 0.15), (-W / 2 + 0.15 + (W - 0.3) * i / 8, F - JET / 2, G - 0.1), TIMBER, 0.02, segments=1)
    for sx in (-1, 1):  # knee braces from the wall to the overhang
        box((0.12, 0.12, 0.62), (sx * (W / 2 - 0.1), F - 0.17, G - 0.36), TIMBER, 0.02, segments=1, rot=(0.6, 0, 0))

    # upper floor: plaster in a timber frame
    box((W, UD, H - G), (0, UY, (G + H) / 2), PLASTER, 0.015)
    with moved((0, UY, 0)):
        prism(-W / 2, W / 2, UD / 2, H - 0.01, H + UD / 2, PLASTER)
        rafters(W, UD, H)
        for sy in (-1, 1):
            for z in (G + 0.05, H):
                box((W + 0.12, 0.14, 0.16), (0, sy * (UD / 2 + 0.01), z), TIMBER, 0.02, segments=1)
            for x in (-W / 2, -W / 6, W / 6, W / 2):
                box((0.15, 0.15, H - G), (x, sy * UD / 2, (G + H) / 2), TIMBER, 0.02, segments=1)
        for sx in (-1, 1):
            for z in (G + 0.05, H):
                box((0.18, UD + 0.1, 0.16), (sx * (W / 2 + 0.01), 0, z), TIMBER, 0.02, segments=1)
        top = gable_roof(W, UD, H, green, ridge, rows=8)
    for s in (-1, 1):  # crossed braces in the middle bay
        box((0.1, 0.06, 1.75), (0, U - 0.03 - 0.012 * s, (G + H) / 2 + 0.03), TIMBER, 0.012, segments=1, rot=(0, s * 0.68, 0))
    for sx in (-1, 1):
        window(0.72, 0.8, (sx * W / 3, U - 0.02, 2.95))
        flower_box(0.74, (sx * W / 3, U - 0.17, 2.42))
        window(0.62, 0.7, (sx * (W / 2 + 0.02), UY, 2.95), turn=sx * math.pi / 2)
    window(0.7, 0.7, (-0.9, D / 2 + 0.02, 2.95), turn=math.pi)
    window(0.7, 0.7, (0.9, D / 2 + 0.02, 2.95), turn=math.pi)

    # attic dormer over the middle bay
    dw, dh = 1.0, 4.12
    with moved((0, U + 0.02, 0)):
        box((dw, 0.9, 0.8), (0, 0.45, dh - 0.4), PLASTER, 0.01, segments=1)
    with moved((0, U + 0.5, 0), -math.pi / 2):  # its ridge runs front to back
        prism(-0.45, 0.45, dw / 2, dh - 0.01, dh + dw / 2, PLASTER)
        gable_roof(0.9, dw, dh, green, ridge, rows=4, over=0.16, ends=(0.3, 0.16), roll=0.055)
    for s in (-1, 1):
        box((0.09, 0.09, 0.82), (s * dw / 2, U + 0.01, dh - 0.36), TIMBER, 0.012, segments=1)
        box((0.09, 0.08, 0.74), (s * dw / 4, U + 0.0, dh + dw / 4), TIMBER, 0.012, segments=1, rot=(0, s * -math.pi / 4, 0))
    window(0.5, 0.5, (0, U - 0.01, dh - 0.08), sill=False)

    # chimney stack up the gable end
    cx = W / 2 + 0.24
    box((0.56, 0.95, 2.1), (cx, 0.25, 1.05), STONE, 0.03)
    box((0.62, 1.0, 0.1), (cx, 0.25, 2.12), SLAB, 0.02, segments=1)
    box((0.46, 0.6, top - 1.4), (cx, 0.25, 2.1 + (top - 1.4) / 2), STONE, 0.03)
    box((0.6, 0.74, 0.12), (cx, 0.25, top + 0.74), SLAB, 0.02, segments=1)
    for y in (0.1, 0.4):
        lathe([(0.11, 0), (0.09, 0.25), (0.11, 0.28)], (cx, y, top + 0.78), mat("pot", "#b5613f"), 10)

    # door, step, lamp and the big taproom window
    door((-0.95, F, 0.16), 1.0, 1.55)
    box((1.4, 0.45, 0.16), (-0.95, F - 0.2, 0.08), SLAB, 0.03)
    window(1.7, 0.95, (0.95, F - 0.02, 1.2), panes=(5, 2))

    # the sign: an iron bracket holding a glowcap lantern
    sx = -W / 2 + 0.14
    box((0.05, 0.75, 0.05), (sx, U - 0.36, 2.72), IRON, 0.01, segments=1)
    box((0.04, 0.04, 0.6), (sx, U - 0.27, 2.5), IRON, 0, rot=(0.85, 0, 0))
    cylinder(0.012, 0.16, (sx, U - 0.6, 2.63), IRON, verts=6)
    mushroom((sx, U - 0.6, 2.08), 0.56, GLOWCAP)

    # out front: ale barrels, a bench, wild glowcaps by the wall
    barrel((1.93, F - 0.24, 0.3), r=0.22, h=0.6)
    barrel((1.46, F - 0.24, 0.3), r=0.22, h=0.6)
    barrel((1.7, F - 0.22, 0.79), rot=(math.pi / 2, 0, 0), h=0.42, r=0.21)
    cylinder(0.025, 0.12, (1.7, F - 0.47, 0.72), GOLD, rot=(math.pi / 2, 0, 0), verts=6)
    box((0.95, 0.26, 0.06), (0.5, F - 0.24, 0.42), PLANK, 0.015, segments=1)
    for s in (-1, 1):
        box((0.07, 0.24, 0.4), (0.5 + s * 0.36, F - 0.24, 0.2), TIMBER, 0.01, segments=1)
    lathe([(0.055, 0), (0.06, 0.14)], (0.3, F - 0.24, 0.45), PLANK, 8)
    lathe([(0.05, 0), (0.062, 0.03), (0.03, 0.06)], (0.3, F - 0.24, 0.585), mat("foam", "#fff6e0"), 8)
    for x, y, s in ((-1.95, F - 0.2, 0.42), (-1.75, F - 0.28, 0.26), (-2.05, F - 0.36, 0.2)):
        mushroom((x, y, 0), s, GLOWCAP)


def sword(loc, rot=(0, 0, 0), s=1.0):
    """Hangs point down from loc, flat to -Y."""
    first = len(PARTS)
    extrude([(-0.045, 0), (0.045, 0), (0.035, -0.72), (0, -0.84), (-0.035, -0.72)], 0.025, (0, 0, 0), STEEL)
    box((0.26, 0.05, 0.05), (0, 0, 0.02), GOLD, 0.01, segments=1)
    cylinder(0.024, 0.2, (0, 0, 0.13), DARKPLANK, verts=6)
    sphere(0.04, (0, 0, 0.25), GOLD)
    bpy.context.view_layer.update()
    M = Matrix.LocRotScale(Vector(loc), Matrix.Rotation(rot[2], 3, "Z") @ Matrix.Rotation(rot[0], 3, "X") @ Matrix.Rotation(rot[1], 3, "Y"), Vector((s, s, s)))
    for o in PARTS[first:]:
        o.matrix_world = M @ o.matrix_world


def shield(loc, s=1.0):
    outline = [(-0.3, 0.32), (0, 0.38), (0.3, 0.32), (0.29, 0), (0.18, -0.25), (0, -0.42), (-0.18, -0.25), (-0.29, 0)]
    sc = lambda k: [(x * s * k, z * s * k) for x, z in outline]
    x, y, z = loc
    extrude(sc(1.0), 0.07, loc, IRON, bevel=0.012)
    extrude(sc(0.84), 0.05, (x, y - 0.035, z), mat("shieldred", "#b03a30"), bevel=0.01)
    box((0.07 * s, 0.04, 0.6 * s), (x, y - 0.06, z - 0.01), GOLD, 0.01, segments=1)
    box((0.42 * s, 0.04, 0.07 * s), (x, y - 0.06, z + 0.09 * s), GOLD, 0.01, segments=1)


def smithy():
    W, D, H = 5.3, 3.3, 2.3
    L, R, F = -W / 2, W / 2, -D / 2
    HW = 3.2                       # the house; the forge bay takes the rest
    hx, bay = L + HW / 2, L + HW   # house centre, and the wall it shares with the bay
    red, ridge = shades("red", "#b8432e", "#a83c2a", "#c65038"), mat("redridge", "#7c2d20", scale=10)
    EMBER = glow("ember", "#ff7a2a", 1.8)
    COAL = mat("coal", "#2b2728", scale=14)

    # the house: stone, with timber only at the eaves and gables
    with moved((hx, 0, 0)):
        box((HW + 0.16, D + 0.16, 0.4), (0, 0, 0.2), SLAB, 0.04)
        box((HW, D, H - 0.3), (0, 0, 0.3 + (H - 0.3) / 2), STONE, 0.02)
        prism(-HW / 2, HW / 2, D / 2, H - 0.01, H + D / 2, PLASTER)
        rafters(HW, D, H)
        for sy in (-1, 1):
            box((HW + 0.1, 0.14, 0.16), (0, sy * (D / 2 + 0.01), H), TIMBER, 0.02, segments=1)
            for sx in (-1, 1):
                for i in range(6):
                    long = i % 2
                    box((0.4 if long else 0.26, 0.26 if long else 0.4, 0.29), (sx * (HW / 2 - (0.15 if long else 0.08)), sy * (D / 2 - (0.08 if long else 0.15)), 0.55 + i * 0.31), SLAB, 0.025, segments=1)
        for sx in (-1, 1):
            box((0.18, D + 0.1, 0.16), (sx * (HW / 2 + 0.01), 0, H), TIMBER, 0.02, segments=1)
            box((0.13, 0.1, 0.9), (sx * (HW / 2 + 0.03), 0, H + D / 4 + 0.35), TIMBER, 0.012, segments=1, rot=(math.pi / 2, 0, 0))
        gable_roof(HW, D, H, red, ridge, rows=11, ends=(0.3, 0.1))  # cut short where the forge roof meets it
    door((-0.55, F, 0.16), 0.95, 1.6)
    box((1.3, 0.45, 0.16), (-0.55, F - 0.22, 0.08), SLAB, 0.03)
    window(0.8, 0.8, (-1.93, F - 0.02, 1.4), panes=(3, 2))
    window(0.7, 0.7, (L - 0.02, 0, 1.5), turn=-math.pi / 2)
    window(0.8, 0.7, (hx, D / 2 + 0.02, 1.5), turn=math.pi)
    shield((-1.29, F - 0.06, 1.5), 0.56)

    # the forge bay: posts, a low back wall and a plank roof leaning off the house
    box((R - bay + 0.05, D + 0.1, 0.1), ((bay + R) / 2, 0, 0.05), SLAB, 0.03)
    hi, lo = 2.72, 2.12  # roof underside at the house and at the posts
    pitch = math.atan2(hi - lo, R - bay)
    for y in (F + 0.1, 0, -F - 0.1):
        box((0.17, 0.17, lo), (R - 0.12, y, lo / 2), TIMBER, 0.025, segments=1)
        box((0.09, 0.09, 0.78), (R - 0.38, y, lo - 0.17), TIMBER, 0.01, segments=1, rot=(0, -math.pi / 4, 0))
        box(((R - bay) / math.cos(pitch) + 0.1, 0.12, 0.14), ((bay + R) / 2 + 0.17, y, (hi + lo) / 2 - 0.07), TIMBER, 0.02, segments=1, rot=(0, pitch, 0))
    box((0.16, D + 0.3, 0.16), (R - 0.12, 0, lo), TIMBER, 0.02, segments=1)
    n = 11
    pw = (D + 0.6) / n
    for i in range(n):
        ln = (R - bay) / math.cos(pitch) + 0.22 + random.uniform(-0.05, 0.05)
        cx = bay + 0.11 + ln * math.cos(pitch) / 2  # from the gable wall down past the posts
        box((ln, pw * 0.96, 0.06), (cx, -(D + 0.6) / 2 + pw * (i + 0.5), (hi + lo) / 2 + 0.08 - (cx - (bay + R) / 2) * math.tan(pitch)), random.choice((PLANK, DARKPLANK)), 0.012, segments=1, rot=(random.uniform(-0.02, 0.02), pitch, 0))
    box((R - bay, 0.2, 1.1), ((bay + R) / 2, -F - 0.1, 0.6), STONE, 0.02)

    # the forge: hearth, live coals, hood and flue
    fx, fy = (bay + R) / 2 - 0.05, 0.85
    box((1.35, 1.0, 0.8), (fx, fy, 0.45), STONE, 0.03)
    box((1.45, 1.1, 0.1), (fx, fy, 0.88), SLAB, 0.025, segments=1)
    box((0.95, 0.7, 0.08), (fx, fy - 0.08, 0.93), EMBER, 0.02, segments=1)
    for i in range(26):
        sphere(random.uniform(0.05, 0.09), (fx + random.uniform(-0.46, 0.46), fy - 0.08 + random.uniform(-0.33, 0.33), 0.96), random.choice((COAL, COAL, EMBER)))
    box((0.5, 0.06, 0.32), (fx, fy - 0.5, 0.48), COAL, 0.01, segments=1)
    hood = [(0.66, 0.5), (0.24, 0.24)]
    vs = [(sx * a, sy * b, z) for (a, b), z in zip(hood, (0, 0.65)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mesh("hood", vs, [(0, 1, 2, 3), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], IRON, (fx, fy + 0.05, 1.65), bevel=0.02)
    for sx in (-1, 1):
        box((0.1, 0.1, 0.8), (fx + sx * 0.55, fy + 0.42, 1.3), IRON, 0.01, segments=1)
    box((0.5, 0.5, 1.75), (fx, fy + 0.05, 3.0), STONE, 0.03)
    box((0.62, 0.62, 0.12), (fx, fy + 0.05, 3.9), SLAB, 0.02, segments=1)

    # anvil on its stump, with a hot blade on it
    ax, ay = 1.45, -0.75
    lathe([(0.3, 0), (0.25, 0.1), (0.24, 0.46)], (ax, ay, 0.1), DARKPLANK, 12)
    box((0.34, 0.24, 0.08), (ax, ay, 0.6), IRON, 0.02, segments=1)
    box((0.18, 0.15, 0.14), (ax, ay, 0.7), IRON, 0.02, segments=1)
    box((0.5, 0.24, 0.13), (ax + 0.03, ay, 0.82), IRON, 0.025, segments=1)
    lathe([(0.105, 0), (0.07, 0.16), (0.012, 0.3)], (ax - 0.2, ay, 0.83), IRON, 8, rot=(0, -math.pi / 2, 0))
    box((0.5, 0.06, 0.025), (ax + 0.12, ay - 0.02, 0.9), EMBER, 0.006, segments=1, rot=(0, 0, 0.25))
    box((0.1, 0.2, 0.09), (ax - 0.12, ay + 0.02, 0.93), STEEL, 0.015, segments=1)  # the hammer, set down
    cylinder(0.018, 0.38, (ax - 0.12, ay - 0.2, 0.92), PLANK, rot=(math.pi / 2, 0, 0), verts=6)

    # quench barrel, finished blades on the house wall, ingots and coal
    barrel((2.2, -0.2, 0.42), r=0.27, h=0.62, top=mat("water", "#5fa8d8"))
    box((0.07, 1.5, 0.09), (bay + 0.06, -0.75, 1.85), TIMBER, 0.012, segments=1)
    for i in range(4):
        sword((bay + 0.13, -1.3 + i * 0.36, 1.78), rot=(0, 0, math.pi / 2), s=0.95)
    for i, (x, z) in enumerate(((0, 0), (0.17, 0), (0.34, 0), (0.085, 0.1), (0.255, 0.1), (0.17, 0.2))):
        box((0.14, 0.36, 0.085), (-2.3 + x, F - 0.2, 0.05 + z), GOLD if i == 5 else STEEL, 0.02, segments=1)
    for i in range(16):
        a, r = random.uniform(0, 6.28), random.uniform(0, 0.26)
        sphere(random.uniform(0.07, 0.12), (2.2 + r * math.cos(a), F + 0.3 + r * math.sin(a), 0.14 + (0.26 - r) * 0.6), COAL)


LIVERY = {  # canvas stripe, its shade; goods are laid out in stall()
    "fruit": "#c8383a",
    "potion": "#7a4aa8",
    "seed": "#3f8a3a",
    "yard": "#c87a2e",
}


def crate(loc, w=0.66, d=0.46, h=0.22, tilt=0.0, fill=None):
    """Slatted crate tipped toward the front; fill(x, y, z) is called on a 4 x 3 grid of its bed."""
    first = len(PARTS)
    box((w, d, 0.04), (0, 0, 0.03), DARKPLANK, 0)
    for s in (-1, 1):
        for z in (0.07, 0.17):
            box((w, 0.03, 0.08), (0, s * d / 2, z), PLANK, 0.006, segments=1)
            box((0.03, d, 0.08), (s * w / 2, 0, z), PLANK, 0.006, segments=1)
    if fill:
        for i in range(4):
            for j in range(3):
                fill(-w / 2 + w * (i + 0.5) / 4, -d / 2 + d * (j + 0.5) / 3, h - 0.02 + random.uniform(-0.015, 0.02))
    bpy.context.view_layer.update()
    M = Matrix.Translation(loc) @ Matrix.Rotation(tilt, 4, "X")
    for o in PARTS[first:]:
        o.matrix_world = M @ o.matrix_world


def bottle(loc, color, s=1.0, tall=False):
    m = mat(f"brew{color[1:]}", color)
    prof = [(0.06, 0), (0.07, 0.02), (0.07, 0.2), (0.03, 0.26), (0.03, 0.33)] if tall else [(0.05, 0), (0.1, 0.05), (0.105, 0.11), (0.06, 0.18), (0.03, 0.21), (0.03, 0.28)]
    lathe([(r * s, z * s) for r, z in prof], loc, m, 8)
    x, y, z = loc
    cylinder(0.034 * s, 0.06 * s, (x, y, z + (prof[-1][1] + 0.02) * s), PLANK, verts=6)


def stall(kind):
    W, D = 4.4, 2.4
    F, B = -D / 2, D / 2
    stripe, cream = mat(f"canvas_{kind}", LIVERY[kind], scale=5), mat("canvas", "#f2ead8", scale=5)

    # frame: four posts, rails, a planked back with a shelf
    top = lambda y: 2.32 + (y - F) / D * 0.62  # the awning rises to the back
    for sx in (-1, 1):
        for y in (F + 0.1, B - 0.1):
            box((0.14, 0.14, top(y) - 0.05), (sx * (W / 2 - 0.1), y, (top(y) - 0.05) / 2), TIMBER, 0.02, segments=1)
        rise = math.atan2(0.62, D)
        box((0.11, D / math.cos(rise), 0.11), (sx * (W / 2 - 0.1), 0, top(0) - 0.07), TIMBER, 0.015, segments=1, rot=(rise, 0, 0))
    for y in (F + 0.1, B - 0.1):
        box((W, 0.1, 0.12), (0, y, top(y) - 0.08), TIMBER, 0.015, segments=1)
    n = 12
    for i in range(n):
        w = (W - 0.3) / n
        box((w * 0.95, 0.06, 2.0 + random.uniform(-0.05, 0.05)), (-(W - 0.3) / 2 + w * (i + 0.5), B - 0.1, 1.05), random.choice((STAVE, DARKSTAVE)), 0.01, segments=1)
    for z in (1.15, 1.7):
        box((W - 0.4, 0.3, 0.05), (0, B - 0.28, z), PLANK, 0.012, segments=1)

    # the awning: one sagging cloth strip per stripe, each ending in a rounded flap
    n = 11
    w, half = (W + 0.36) / n, (W + 0.36) / 2
    y0, y1, th, cuts = B + 0.12, F - 0.42, 0.03, 6
    for i in range(n):
        xa, m = -half + w * i, stripe if i % 2 == 0 else cream
        line = [(y0 + (y1 - y0) * t / cuts, top(y0 + (y1 - y0) * t / cuts) + 0.05 - 0.09 * math.sin(math.pi * t / cuts)) for t in range(cuts + 1)]
        vs = [(x, y, z + dz) for dz in (0, th) for y, z in line for x in (xa, xa + w)]
        k = 2 * (cuts + 1)
        fs = [(2 * j + o, 2 * j + 1 + o, 2 * j + 3 + o, 2 * j + 2 + o) for o in (0, k) for j in range(cuts)]
        fs += [(2 * j + s, 2 * j + 2 + s, 2 * j + 2 + s + k, 2 * j + s + k) for s in (0, 1) for j in range(cuts)] + [(0, 1, 1 + k, k), (k - 2, k - 1, 2 * k - 1, 2 * k - 2)]
        mesh("awning", vs, fs, m)
        flap = [(-w / 2, 0), (-w / 2, -0.17)] + [(-w / 2 * math.cos(a), -0.17 - 0.13 * math.sin(a)) for a in (math.pi * j / 6 for j in range(1, 6))] + [(w / 2, -0.17), (w / 2, 0)]
        extrude(flap, th, (xa + w / 2, y1 + 0.01, line[-1][1] + th), m)

    # the counter
    cy = F + 0.42
    n = 9
    for i in range(n):
        w = (W - 0.5) / n
        box((w * 0.95, 0.06, 0.78), (-(W - 0.5) / 2 + w * (i + 0.5), cy - 0.26, 0.42), random.choice((STAVE, DARKSTAVE)), 0.012, segments=1)
    for sx in (-1, 1):
        box((0.06, 0.52, 0.78), (sx * (W / 2 - 0.27), cy, 0.42), DARKPLANK, 0.012, segments=1)
    box((W - 0.34, 0.74, 0.08), (0, cy, 0.86), PLANK, 0.02, segments=1)

    # the sign over the awning's front edge
    sy, sz = F - 0.2, 2.95
    for s in (-1, 1):
        box((0.07, 0.07, 0.95), (s * 0.5, sy + 0.06, sz - 0.3), TIMBER, 0.01, segments=1)
    box((1.5, 0.08, 0.62), (0, sy, sz), TIMBER, 0.03, segments=1)
    box((1.36, 0.06, 0.48), (0, sy - 0.03, sz), PLANK, 0.02, segments=1)

    counter, xs = 0.9, (-1.5, -0.75, 0, 0.75, 1.5)
    if kind == "fruit":
        fruit = {"apple": ("#d8402e", 0.075), "orange": ("#f0952a", 0.075), "pear": ("#8ac23a", 0.07), "lemon": ("#ffd84a", 0.062), "plum": ("#7a3f8c", 0.065)}

        def filler(k):
            c, r = fruit[k]
            return lambda x, y, z: sphere(r, (x, y, z), mat(k, c), (1, 1, 1.25 if k == "pear" else 1))
        for x, k in zip(xs, fruit):
            crate((x, cy - 0.02, counter + 0.07), tilt=0.28, fill=filler(k))
        for x, k in ((-1.45, "orange"), (1.45, "apple")):
            crate((x, F - 0.12, 0.05), w=0.7, tilt=0.3, fill=filler(k))
        for x, z in ((-0.55, 0.17), (-0.18, 0.18), (0.2, 0.17), (0.0, 0.43)):  # melons
            lathe([(0.19 * math.sin(a) + 0.004, -0.18 * math.cos(a)) for a in (math.pi * j / 7 for j in range(8))], (x, F - 0.12, z), mat("melon", "#4c8f3c", "wood", scale=5), 12)
        for i in range(5):
            crate((-1.6 + i * 0.8, B - 0.3, 1.17), w=0.6, d=0.24)
        for x in (-1.25, 1.25):  # bananas hanging from the front rail
            for j in range(6):
                a = j / 6 * 2 * math.pi
                lathe([(0.012, 0), (0.035, 0.06), (0.038, 0.16), (0.02, 0.26)], (x + 0.05 * math.cos(a), F + 0.22 + 0.05 * math.sin(a), 1.92), mat("banana", "#f6cf3c"), 6, rot=(0.35 * math.sin(a), -0.35 * math.cos(a), 0))
        lathe([(0.02, -0.15), (0.13, -0.09), (0.17, 0.02), (0.13, 0.12), (0.03, 0.1)], (0, sy - 0.1, sz - 0.02), mat("apple", "#d8402e"), 12)
        cylinder(0.014, 0.12, (0, sy - 0.1, sz + 0.14), TIMBER, verts=6)
        sphere(0.06, (0.07, sy - 0.1, sz + 0.16), LEAF, (1.3, 0.6, 0.4))
    elif kind == "potion":
        brews = ("#c06aff", "#5ab4ff", "#ff4a6a", "#6aff8a", "#ffd23a")
        for i in range(11):
            bottle((-1.75 + i * 0.35 + random.uniform(-0.03, 0.03), cy + (0.1 if i % 2 else -0.12), counter), brews[i % 5], random.uniform(0.95, 1.3), tall=i % 3 == 1)
        for row, z in enumerate((1.175, 1.725)):
            for i in range(10):
                bottle((-1.7 + i * 0.378, B - 0.28, z), brews[(i * 2 + row) % 5], 0.95, tall=(i + row) % 2 == 0)
        lathe([(0.08, 0.04), (0.21, 0.1), (0.26, 0.24), (0.22, 0.38), (0.255, 0.42), (0.21, 0.42), (0.2, 0.38)], (-1.4, F - 0.12, 0), IRON, 14)  # a cauldron on the simmer
        brew = glow("brewpot", "#6aff8a", 0.6)
        lathe([(0.21, 0), (0.21, 0.02)], (-1.4, F - 0.12, 0.38), brew, 14)
        for dx, dy, r in ((0.08, 0.05, 0.07), (-0.1, -0.03, 0.05), (0.02, -0.12, 0.04)):
            sphere(r, (-1.4 + dx, F - 0.12 + dy, 0.41), brew)
        for x, s in ((1.2, 0.5), (1.5, 0.34), (1.0, 0.26)):
            mushroom((x, F - 0.12, 0), s, mat("toadstool", "#b04ad0"))
        bottle((0, sy - 0.1, sz - 0.2), "#c06aff", 1.35)
    elif kind == "yard":  # building supplies: one of each block the shop sells
        for i in range(3):  # planks
            for j in range(3 - i % 2):
                box((0.16, 0.6, 0.05), (-1.62 + j * 0.18 + 0.05 * (i % 2), cy, counter + 0.03 + i * 0.055), random.choice((PLANK, DARKPLANK)), 0.008, segments=1)
        for i in range(3):  # dressed stone
            for j in range(3 - i):
                box((0.23, 0.26, 0.14), (-0.98 + j * 0.25 + i * 0.125, cy, counter + 0.07 + i * 0.145), SLAB, 0.02, segments=1)
        box((0.5, 0.04, 0.5), (0.05, cy + 0.12, counter + 0.27), mat("pane", "#a9d8f0"), 0.006, segments=1, rot=(-0.25, 0, 0))
        for s in (-1, 1):
            box((0.05, 0.07, 0.56), (0.05 + s * 0.26, cy + 0.12, counter + 0.27), TIMBER, 0.006, segments=1, rot=(-0.25, 0, 0))
            box((0.56, 0.07, 0.05), (0.05, cy + 0.12 + s * 0.065, counter + 0.27 + s * 0.255), TIMBER, 0.006, segments=1, rot=(-0.25, 0, 0))
        for i in range(5):  # roof tiles
            box((0.4, 0.3, 0.035), (0.78 + random.uniform(-0.02, 0.02), cy, counter + 0.02 + i * 0.04), random.choice(shades("red", "#b8432e", "#a83c2a", "#c65038")), 0.008, segments=1)
        for i, x in enumerate((1.35, 1.6)):
            lathe([(0.1, 0), (0.1, 0.2)], (x, cy, counter), IRON, 8)
            cylinder(0.014, 0.26, (x, cy, counter + 0.26), PLANK, verts=5)
        for i in range(4):  # a bricklayer's stack and a door blank out front
            for j in range(4 - i):
                box((0.2, 0.22, 0.11), (-1.75 + j * 0.215 + i * 0.107, F - 0.14, 0.055 + i * 0.115), mat("brickred", "#b5563c"), 0.012, segments=1)
        for i in range(4):
            box((0.17, 0.05, 1.15), (0.98 + i * 0.18, F + 0.0, 0.6), STAVE, 0.01, segments=1, rot=(-0.16, 0, 0))
        for z in (0.3, 0.9):
            box((0.68, 0.03, 0.06), (1.25, F - 0.03 - (0.6 - z) * 0.16, z), IRON, 0, rot=(-0.16, 0, 0))
        for i in range(8):
            crate((-1.5 + (i % 4), B - 0.3, 1.17 if i < 4 else 1.72), w=0.6, d=0.24, h=0.2)
        box((0.34, 0.1, 0.14), (0, sy - 0.08, sz + 0.1), STEEL, 0.02, segments=1)  # the sign: a hammer
        cylinder(0.03, 0.34, (0, sy - 0.08, sz - 0.08), DARKPLANK, verts=8)
    else:
        seeds = ("#8a6440", "#e8c860", "#6aa83f", "#d88a4a", "#efe2c2")
        cloth = mat("sack", "#c9ab78", scale=16)

        def sack(x, y, z, s, c):
            lathe([(0.15 * s, 0), (0.2 * s, 0.06 * s), (0.2 * s, 0.22 * s), (0.16 * s, 0.3 * s), (0.21 * s, 0.36 * s), (0.17 * s, 0.37 * s), (0.14 * s, 0.31 * s)], (x, y, z), cloth, 10)
            lathe([(0.17 * s, 0.3 * s), (0.12 * s, 0.38 * s), (0.02 * s, 0.42 * s)], (x, y, z), mat(f"seed{c}", c, scale=60), 10)
        for x, c in zip(xs, seeds):
            sack(x, cy, counter, 1.05, c)
        for i, x in enumerate((-1.6, -1.15, 1.15, 1.6)):
            sack(x, F - 0.08, 0, 1.4, seeds[i])

        def sprout(x, y, z, s):
            lathe([(0.075 * s, 0), (0.105 * s, 0.16 * s), (0.12 * s, 0.16 * s), (0.12 * s, 0.2 * s), (0.09 * s, 0.19 * s)], (x, y, z), mat("pot", "#b5613f"), 9)
            cylinder(0.014 * s, 0.18 * s, (x, y, z + 0.26 * s), LEAF, verts=5)
            for t in (-1, 1):
                sphere(0.08 * s, (x + t * 0.075 * s, y, z + 0.36 * s), LEAF, (1.2, 0.7, 0.45))
        for z in (1.175, 1.725):
            for i in range(7):
                sprout(-1.65 + i * 0.55, B - 0.28, z, 0.95)
        for x in (-0.4, 0, 0.4):
            sprout(x, F - 0.12, 0, 1.7)
        for t in (-1, 1):
            sphere(0.17, (t * 0.15, sy - 0.08, sz + 0.07), LEAF, (1.15, 0.35, 0.55))
        cylinder(0.022, 0.3, (0, sy - 0.08, sz - 0.08), LEAF, verts=6)


def barn():
    W, D, H = 5.3, 3.3, 2.1  # walls to the eaves; the gambrel roof breaks at KNEE
    F = -D / 2
    KY, KZ, TOP = D / 2 - 0.55, H + 1.0, H + 1.75
    red = shades("barnred", "#b8372c", "#ab3127", "#c23f33")
    white, dark = mat("trim", "#f1ece0", scale=8), mat("barngap", "#5e1b17")
    slate, ridge = shades("barnslate", "#5b5560", "#524c58", "#665f6a"), mat("barnridge", "#3f3a45")

    box((W + 0.16, D + 0.16, 0.3), (0, 0, 0.15), STONE, 0.03)
    box((W, D, H - 0.2), (0, 0, 0.2 + (H - 0.2) / 2), dark, 0)
    gable = [(-D / 2, H), (D / 2, H), (KY, KZ), (0, TOP), (-KY, KZ)]
    extrude(gable, W, (0, 0, 0), dark, rot=(0, 0, math.pi / 2))

    def boards(n, w, face, turn, height):  # upright boards, each cut to the roof line above it
        with moved(face, turn):
            for i in range(n):
                x = -w / 2 + w * (i + 0.5) / n
                h = height(x)
                box((w / n - 0.025, 0.07, h - 0.28), (x, 0, 0.28 + (h - 0.28) / 2), random.choice(red), 0.012, segments=1)
    def gable_top(x):
        x = abs(x) + 0.12
        return max(H, KZ - (x - KY) * (KZ - H) / (D / 2 - KY)) - 0.02 if x > KY else TOP - x * (TOP - KZ) / KY - 0.04
    boards(18, W, (0, F, 0), 0, lambda x: H)
    boards(18, W, (0, -F, 0), math.pi, lambda x: H)
    boards(12, D, (-W / 2, 0, 0), -math.pi / 2, gable_top)
    boards(12, D, (W / 2, 0, 0), math.pi / 2, gable_top)

    # white trim: corners, eaves, barge boards
    for sx in (-1, 1):
        for sy in (-1, 1):
            box((0.2, 0.2, H - 0.25), (sx * W / 2, sy * D / 2, 0.28 + (H - 0.28) / 2), white, 0.02, segments=1)
            for (ya, za), (yb, zb) in (((D / 2 + 0.05, H - 0.02), (KY, KZ)), ((KY, KZ), (0, TOP))):
                box((0.09, math.hypot(yb - ya, zb - za) + 0.06, 0.16), (sx * (W / 2 + 0.07), sy * (ya + yb) / 2, (za + zb) / 2 - 0.13), white, 0.012, segments=1, rot=(-sy * math.atan2(zb - za, ya - yb), 0, 0))
        box((0.06, D - 0.1, 0.13), (sx * (W / 2 + 0.05), 0, H - 0.05), white, 0.012, segments=1)
    for sy in (-1, 1):
        box((W + 0.1, 0.1, 0.15), (0, sy * (D / 2 + 0.03), H - 0.1), white, 0.015, segments=1)

    for s in (-1, 1):
        slope(-W / 2 - 0.25, W / 2 + 0.25, (s * (KY - 0.04), KZ + 0.09), (s * (D / 2 + 0.36), H - 0.28), slate, 5, seg=0.7)
        slope(-W / 2 - 0.25, W / 2 + 0.25, (0, TOP + 0.12), (s * (KY + 0.08), KZ + 0.06), slate, 5, seg=0.7)
    cylinder(0.08, W + 0.56, (0, 0, TOP + 0.15), ridge, rot=(0, math.pi / 2, 0), verts=8)

    # the big double doors, X-braced
    dw, dh = 1.05, 1.75
    box((2 * dw + 0.3, 0.1, 0.14), (0, F - 0.07, dh + 0.24), white, 0.015, segments=1)
    for s in (-1, 1):
        cx = s * dw / 2
        box((dw - 0.03, 0.08, dh), (cx, F - 0.06, 0.12 + dh / 2), mat("barndoor", "#97291f", "wood", scale=3), 0.01, segments=1)
        for z in (0.2, dh + 0.04):
            box((dw - 0.03, 0.05, 0.12), (cx, F - 0.115, z), white, 0.01, segments=1)
        for t in (-1, 1):
            box((0.11, 0.05, dh), (cx + t * (dw / 2 - 0.07), F - 0.112, 0.12 + dh / 2), white, 0.01, segments=1)
            box((0.1, 0.035, math.hypot(dw - 0.2, dh - 0.2)), (cx, F - 0.105 - 0.008 * t, 0.12 + dh / 2), white, 0.008, segments=1, rot=(0, t * math.atan2(dw - 0.2, dh - 0.2), 0))
        box((0.05, 0.08, 0.22), (s * 0.08, F - 0.15, 1.0), IRON, 0.01, segments=1)
        window(0.62, 0.62, (s * 1.85, F - 0.03, 1.3))
    # hayloft doors in the gables, hay behind the open one, and the hoist
    for sx in (-1, 1):
        with moved((sx * (W / 2 + 0.03), 0, 0), sx * math.pi / 2):
            box((0.95, 0.08, 0.85), (0, 0, H + 0.62), white, 0.015, segments=1)
            box((0.78, 0.08, 0.68), (0, -0.025, H + 0.62), mat("loft", "#e2bd58", "straw", scale=14), 0.02, segments=1)
            box((0.12, 0.75, 0.12), (0, -0.22, TOP - 0.24), TIMBER, 0.015, segments=1)
            cylinder(0.014, 0.42, (0, -0.5, TOP - 0.5), mat("rope", "#cdb07c"), verts=5)
            lathe([(0.05, 0), (0.07, 0.05), (0.03, 0.1)], (0, -0.5, TOP - 0.76), IRON, 7)
    # a weather vane, a round bale and a pitchfork
    cylinder(0.018, 0.6, (1.6, 0, TOP + 0.45), IRON, verts=6)
    extrude([(-0.24, 0), (-0.13, 0.05), (-0.2, 0.2), (-0.02, 0.09), (0.1, 0.12), (0.13, 0.23), (0.2, 0.2), (0.25, 0.14), (0.17, 0.12), (0.12, 0)], 0.03, (1.6, 0, TOP + 0.72), GOLD)
    hay = mat("bale", "#dcb650", "straw", scale=16)
    lathe([(0.3, -0.21), (0.33, -0.17), (0.33, 0.17), (0.3, 0.21)], (2.3, F - 0.16, 0.33), hay, 16, rot=(math.pi / 2, 0, 0.0))
    lathe([(0.13, -0.225), (0.13, 0.225)], (2.3, F - 0.16, 0.33), mat("baleeye", "#b98f36"), 10, rot=(math.pi / 2, 0, 0))
    cylinder(0.018, 1.2, (-1.3, F - 0.2, 0.62), PLANK, rot=(-0.14, 0, 0), verts=6)
    for x in (-0.07, 0, 0.07):
        cylinder(0.01, 0.26, (-1.3 + x, F - 0.1, 1.33), STEEL, rot=(-0.14, 0, 0), verts=5)
    box((0.17, 0.025, 0.025), (-1.3, F - 0.12, 1.21), STEEL, 0)


def hall():
    W, D, H = 8.2, 4.6, 3.7
    CY = 0.35                 # the body sits back, leaving room for the steps
    F = CY - D / 2
    blue, ridge = shades("blue", "#3f5ea8", "#38559a", "#4a6ab6"), mat("blueridge", "#2b4178", scale=10)
    ash = mat("ashlar", "#bdb6a6", "brick", "#aea695", 1.9)
    cloth = mat("hallcloth", "#2f55b0", scale=5)

    def arched(w, h, loc, turn=0.0):  # tall round-headed window in a stone surround
        arch = lambda k: [(-w / 2 * k, -h / 2 * k), (w / 2 * k, -h / 2 * k)] + [(w / 2 * k * math.cos(a), h / 2 * k - w / 2 * k + w / 2 * k * math.sin(a)) for a in (math.pi * i / 8 for i in range(9))]
        with moved(loc, turn):
            extrude(arch(1.0), 0.14, (0, 0, 0), SLAB)
            extrude(arch(0.76), 0.06, (0, -0.06, 0), WARM)
            box((0.045, 0.04, h * 0.74), (0, -0.095, 0), IRON, 0)
            for z in (-0.18, 0.1):
                box((w * 0.74, 0.04, 0.04), (0, -0.095, h * z), IRON, 0)
            box((w + 0.16, 0.24, 0.09), (0, -0.05, -h / 2), SLAB, 0.02, segments=1)

    box((W + 0.5, D + 0.4, 0.36), (0, CY, 0.18), SLAB, 0.05)
    box((W, D, H - 0.3), (0, CY, 0.3 + (H - 0.3) / 2), ash, 0.02)
    box((W + 0.12, D + 0.12, 0.13), (0, CY, 2.02), SLAB, 0.025, segments=1)
    box((W + 0.2, D + 0.2, 0.18), (0, CY, H - 0.05), SLAB, 0.03, segments=1)
    with moved((0, CY, 0)):
        prism(-W / 2, W / 2, D / 2, H - 0.01, H + D / 2, ash)
        top = gable_roof(W, D, H, blue, ridge, rows=8, over=0.35, ends=(0.22, 0.22), seg=1.0)
        for sx in (-1, 1):  # stone copings on the gables, a rose window in each
            for sy in (-1, 1):
                box((0.24, D / 2 * math.sqrt(2) + 0.35, 0.2), (sx * (W / 2 + 0.1), sy * (D / 4 + 0.05), H + D / 4 + 0.02), SLAB, 0.03, segments=1, rot=(-sy * math.pi / 4, 0, 0))
            with moved((sx * (W / 2 + 0.02), 0, H + 0.75), sx * math.pi / 2):
                lathe([(0.5, 0), (0.5, 0.1)], (0, 0, 0), SLAB, 16, rot=(math.pi / 2, 0, 0))
                lathe([(0.38, 0), (0.38, 0.13)], (0, 0, 0), WARM, 16, rot=(math.pi / 2, 0, 0))
                for a in range(3):
                    box((0.78, 0.04, 0.045), (0, -0.14, 0), SLAB, 0, rot=(0, a * math.pi / 3, 0))
            for y in (-1.1, 1.1):
                arched(0.62, 1.2, (sx * (W / 2 + 0.01), y, 1.2), sx * math.pi / 2)
                arched(0.62, 1.1, (sx * (W / 2 + 0.01), y, 2.9), sx * math.pi / 2)
    for sy in (-1, 1):  # stepped buttresses, windows between them
        for x in (-W / 2 + 0.05, -2.55, 2.55, W / 2 - 0.05):
            y = CY + sy * (D / 2 + 0.1)
            box((0.42, 0.42, 2.1), (x, y, 1.05), ash, 0.03, segments=1)
            box((0.34, 0.3, 1.2), (x, y - sy * 0.04, 2.6), ash, 0.03, segments=1)
            box((0.48, 0.46, 0.1), (x, y, 2.12), SLAB, 0.02, segments=1)
            box((0.4, 0.36, 0.1), (x, y - sy * 0.03, 3.24), SLAB, 0.02, segments=1)
        for x in (-3.3, -1.75, 1.75, 3.3) if sy < 0 else (-3.3, -1.75, 0, 1.75, 3.3):
            t = 0 if sy < 0 else math.pi
            arched(0.66, 1.25, (x, CY + sy * (D / 2 + 0.01), 1.2), t)
            arched(0.66, 1.1, (x, CY + sy * (D / 2 + 0.01), 2.9), t)

    # the clock tower, standing over the doors
    TW, TF, TH = 1.9, F - 0.3, 6.7
    ty = TF + TW / 2
    box((TW, TW, TH - 0.3), (0, ty, 0.3 + (TH - 0.3) / 2), ash, 0.03)
    for sx in (-1, 1):
        for i in range(12):
            long = i % 2
            box((0.36 if long else 0.24, 0.24 if long else 0.36, 0.4), (sx * (TW / 2 - (0.13 if long else 0.07)), TF + (0.07 if long else 0.13), 0.58 + i * 0.53), SLAB, 0.025, segments=1)
    for z, k in ((4.55, 0.14), (TH, 0.3)):
        box((TW + k, TW + k, 0.16), (0, ty, z), SLAB, 0.03, segments=1)
    for t in range(4):  # a clock on every face
        with moved((0, ty, 5.6), t * math.pi / 2):
            y = -TW / 2
            lathe([(0.68, 0), (0.68, 0.09), (0.58, 0.12)], (0, y, 0), GOLD, 20, rot=(math.pi / 2, 0, 0))
            lathe([(0.56, 0), (0.56, 0.13)], (0, y, 0), mat("clockface", "#f7f1e2"), 20, rot=(math.pi / 2, 0, 0))
            for h in range(12):
                a = h * math.pi / 6
                box((0.035, 0.03, 0.13 if h % 3 == 0 else 0.07), (0.47 * math.sin(a), y - 0.135, 0.47 * math.cos(a)), IRON, 0, rot=(0, a, 0))
            box((0.05, 0.03, 0.32), (0.13, y - 0.15, 0.09), IRON, 0, rot=(0, 0.97, 0))
            box((0.035, 0.03, 0.44), (-0.09, y - 0.16, 0.19), IRON, 0, rot=(0, -0.43, 0))
            sphere(0.045, (0, y - 0.15, 0), GOLD)
    for i, (r0, r1, h) in enumerate(((1.24, 0.86, 0.42), (0.88, 0.52, 0.52), (0.54, 0.2, 0.6), (0.24, 0.04, 0.45))):  # spire in tiled courses
        z = TH + 0.08 + (0, 0.38, 0.86, 1.42)[i]
        lathe([(r0 * 1.414, 0), (r0 * 1.414, 0.05), (r1 * 1.414, h)], (0, ty, z), blue[i % 3], 4, rot=(0, 0, math.pi / 4))
    cylinder(0.03, 0.5, (0, ty, TH + 2.1), GOLD, verts=6)
    sphere(0.1, (0, ty, TH + 2.0), GOLD)
    extrude([(0, 0), (0.55, -0.07), (0.4, -0.17), (0.55, -0.3), (0, -0.34)], 0.03, (0.02, ty, TH + 2.36), cloth)
    arched(0.5, 1.0, (0, TF - 0.01, 3.55))

    # double doors under a stone arch, up three steps
    arch = lambda w, h: [(-w, 0), (w, 0)] + [(w * math.cos(a), h + w * math.sin(a)) for a in (math.pi * i / 10 for i in range(11))]
    extrude(arch(0.8, 1.5), 0.2, (0, TF - 0.03, 0.34), SLAB, bevel=0.02)
    extrude(arch(0.64, 1.5), 0.1, (0, TF - 0.1, 0.34), mat("halldoor", "#7a4728", "wood", scale=3))
    box((0.03, 0.03, 2.1), (0, TF - 0.155, 1.4), IRON, 0)
    for s in (-1, 1):
        for z in (0.75, 1.65):
            box((0.5, 0.03, 0.08), (s * 0.34, TF - 0.16, z), IRON, 0)
        lathe([(0.07, 0), (0.07, 0.03)], (s * 0.14, TF - 0.15, 1.25), GOLD, 10, rot=(math.pi / 2, 0, 0))
    for i in range(3):
        box((2.5 - i * 0.3, 0.72 - i * 0.2, 0.12), (0, TF - 0.33 + i * 0.1, 0.06 + i * 0.115), SLAB, 0.025, segments=1)
    for s in (-1, 1):  # banners and lanterns either side
        box((0.7, 0.05, 0.05), (s * 2.55, F - 0.36, 3.45), IRON, 0.01, segments=1)
        extrude([(-0.27, 0), (0.27, 0), (0.27, -1.6), (0, -1.36), (-0.27, -1.6)], 0.035, (s * 2.55, F - 0.36, 3.43), cloth)
        extrude([(-0.09, 0.08), (0.09, 0.08), (0.05, -0.1), (0, -0.27), (-0.05, -0.1)], 0.03, (s * 2.55, F - 0.385, 2.75), GOLD)
        for k in (-1, 1):
            extrude([(0, 0.08), (k * 0.15, 0.14), (k * 0.18, 0.27), (k * 0.05, 0.2)], 0.03, (s * 2.55, F - 0.385, 2.75), GOLD)
        box((0.05, 0.26, 0.05), (s * 1.12, F - 0.12, 2.1), IRON, 0)
        box((0.15, 0.15, 0.24), (s * 1.12, F - 0.25, 1.92), WARM, 0)
        lathe([(0.15, 0), (0.03, 0.12)], (s * 1.12, F - 0.25, 2.04), IRON, 4, rot=(0, 0, math.pi / 4))


def lighthouse():
    red, white = mat("lhred", "#d23a3c", scale=5), mat("lhwhite", "#f4efe4", scale=5)
    rad = lambda z: 0.78 - 0.3 * min(1, (z - 0.3) / 4.4) ** 0.85  # the tower draws in as it climbs
    N = 20
    lathe([(0.98, 0), (0.98, 0.16), (0.9, 0.2), (0.88, 0.42)], (0, 0, 0), STONE, N)
    z = 0.36
    for i in range(5):
        a, b = z + i * 0.88, z + (i + 1) * 0.88
        lathe([(rad(a), a), (rad((a + b) / 2), (a + b) / 2), (rad(b), b)], (0, 0, 0), red if i % 2 else white, N)
    top = z + 4.4
    lathe([(rad(top), top - 0.12), (0.62, top + 0.02), (0.74, top + 0.06), (0.74, top + 0.14)], (0, 0, 0), SLAB, N)  # gallery on a flared collar
    for i in range(10):
        a = i / 10 * 2 * math.pi
        cylinder(0.014, 0.34, (0.7 * math.cos(a), 0.7 * math.sin(a), top + 0.3), IRON, verts=5)
    for h in (0.3, 0.46):
        lathe([(0.685, h), (0.715, h), (0.715, h + 0.025), (0.685, h + 0.025), (0.685, h)], (0, 0, top), IRON, N)
    # lamp room: glazing round the light, a copper dome and finial
    lathe([(0.44, 0), (0.44, 0.16)], (0, 0, top + 0.13), red, 12)
    lathe([(0.32, 0), (0.36, 0.2), (0.32, 0.4)], (0, 0, top + 0.3), glow("lamp", "#ffe27a", 1.5), 12)
    for i in range(8):
        a = (i + 0.5) / 8 * 2 * math.pi
        box((0.035, 0.035, 0.46), (0.41 * math.cos(a), 0.41 * math.sin(a), top + 0.5), IRON, 0, rot=(0, 0, a))
    lathe([(0.52, 0), (0.54, 0.05), (0.42, 0.2), (0.22, 0.34), (0.07, 0.4), (0.05, 0.5)], (0, 0, top + 0.7), red, 14)
    sphere(0.075, (0, 0, top + 1.25), GOLD)
    cylinder(0.012, 0.3, (0, 0, top + 1.4), IRON, verts=5)
    # door with a stone surround, steps, and windows climbing the stair
    door((0, -0.77, 0.2), 0.62, 1.05)
    box((0.9, 0.34, 0.16), (0, -0.9, 0.08), SLAB, 0.025, segments=1)
    for a, h in ((-0.35, 2.1), (0.5, 3.1), (-0.2, 4.0), (2.4, 1.9), (3.6, 3.0)):
        r = rad(h) + 0.005
        window(0.32, 0.46, (r * math.sin(a), -r * math.cos(a), h), panes=(2, 2), turn=a)
    # a lifebuoy on the wall
    lathe([(0.1, -0.03), (0.17, -0.03), (0.17, 0.03), (0.1, 0.03), (0.1, -0.03)], (0.56, -0.5, 1.15), mat("buoyring", "#f0592e"), 12, rot=(math.pi / 2, 0, 0.85))


BUILD = {"tavern": tavern, "smithy": smithy, "barn": barn, "lighthouse": lighthouse, "hall": hall, **{f"stall_{k}": (lambda k=k: stall(k)) for k in LIVERY}}
TILES = {"tavern": (5, 3), "smithy": (6, 4), "barn": (6, 4), "lighthouse": (2, 2), "hall": (9, 6), **{f"stall_{k}": (5, 3) for k in LIVERY}}
SEED = {n: 3 + sum(map(ord, n)) % 50 for n in BUILD}  # each its own, whatever else is on the list


def build(name):
    """Build one, joined into a single mesh the way the final asset would be."""
    PARTS.clear()
    random.seed(SEED[name])
    BUILD[name]()
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(43))
    co = [v.co for v in o.data.vertices]
    lo, hi = [min(c[i] for c in co) for i in range(3)], [max(c[i] for c in co) for i in range(3)]
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    print(f"DRAFT {name}: {tris} tris, x {lo[0]:.2f}..{hi[0]:.2f}, y {lo[1]:.2f}..{hi[1]:.2f}, z {lo[2]:.2f}..{hi[2]:.2f}")
    return o


def paint(o, color_of):
    """Per-corner linear colours (COLOR_0) from color_of(polygon) -> RGB; replaces the materials."""
    rgb = [color_of(p) for p in o.data.polygons]
    a = o.data.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for p, c in zip(o.data.polygons, rgb):
        for li in p.loop_indices:
            a.data[li].color = (*c, 1.0)
    o.data.color_attributes.active_color = a
    o.data.color_attributes.render_color_index = 0


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def lit_paint(o):
    """Glow colours, a little darker underneath and to the sides so unlit shapes still read."""
    base = [hexc(m["glow"])[:3] for m in o.data.materials]
    paint(o, lambda p: [c * (0.82 + 0.18 * p.normal.z) for c in base[p.material_index]])
    o.data.materials.clear()
    m = bpy.data.materials.new("glow")
    m.use_nodes = True  # the exporter only writes colours a material uses
    n = m.node_tree.nodes.new("ShaderNodeVertexColor")
    n.layer_name = "Col"
    m.node_tree.links.new(n.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    o.data.materials.append(m)


def export(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    PARTS.clear()
    random.seed(SEED[name])
    BUILD[name]()
    lit = [o for o in PARTS if o.data.materials[0].get("glow")]
    PARTS[:] = [o for o in PARTS if o not in lit]
    extra = []
    if lit:
        extra.append(join(lit, f"{name}_glow"))
        lit_paint(extra[0])
    bpy.ops.object.select_all(action="DESELECT")  # finish() joins into the first part: its frame must be the origin
    PARTS[0].select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    KIT["OUT_DIR"] = OUT
    KIT["finish"](name, extra)


# ------------------------------------------------------------------ the set and the camera

def plain(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = hexc(color)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    return m


def loose(o, m):
    o.data.materials.append(m)
    return o


def scene_setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    PARTS.clear()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising = 16, True
    s.cycles.device = "CPU"  # asking Cycles to list GPUs crashes Blender 5.2.1 on the dev machine (oneAPI probe)
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("sky")
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = hexc("#a9cdf0"), 0.75
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(48), math.radians(6), math.radians(-38)))
    sun = bpy.context.object.data
    sun.energy, sun.angle, sun.color = 3.2, 0.03, (1.0, 0.93, 0.82)


def ground(w, d, cx=0.0):
    """Grass, a paved lot of w x d tiles with its joints on the tile lines."""
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.03))
    loose(bpy.context.object, plain("grass", "#79ab52"))
    a, b = plain("pave_a", "#bdb4a2"), plain("pave_b", "#b3aa98")
    for i in range(w):
        for j in range(d):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(cx - w / 2 + i + 0.5, -d / 2 + j + 0.5, -0.04))
            o = bpy.context.object
            o.scale = (0.97, 0.97, 0.08)
            loose(o, a if (i + j) % 2 else b)


def figure(x, y):
    m = plain("figure", "#8d93a3")
    for prim, z, sc in ((bpy.ops.mesh.primitive_cone_add, 0.55, None), (bpy.ops.mesh.primitive_uv_sphere_add, 1.3, None)):
        if z < 1:
            prim(radius1=0.27, radius2=0.13, depth=1.1, location=(x, y, z))
        else:
            prim(radius=0.25, location=(x, y, z))
        o = loose(bpy.context.object, m)
        bpy.ops.object.shade_smooth()


def shoot(path, eye, target, size, lens=50, ortho=None):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    cam.location = eye
    d = Vector(target) - Vector(eye)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cam.data.type, cam.data.ortho_scale = "ORTHO", ortho
    else:
        cam.data.lens = lens
    s = bpy.context.scene
    s.camera = cam
    s.render.resolution_x, s.render.resolution_y = size
    s.render.filepath = str(OUT / path)
    bpy.ops.render.render(write_still=True)


def sheet(name):
    scene_setup()
    w, d = TILES[name]
    ground(w + 2, d + 2)
    build(name)
    figure(-w / 2 - 0.45, -d / 2 - 0.4)
    tall = {"tavern": 5.9, "lighthouse": 6.4, "smithy": 4.2, "barn": 4.2}.get(name, 3.3)
    side = 1 if name == "smithy" else -1  # the forge bay is on the right
    k = 0.8 if name.startswith("stall") else 1.0
    shoot(f"{name}.png", (side * 7.2 * k, -11.5 * k, 5.2 * k), (0, -0.2, tall * 0.43), (1400, 1100), lens=48)
    # orthographic views at one scale: 8 tiles across 640 px
    shoot(f"{name}_front.png", (0, -30, 2.7), (0, 0, 2.7), (640, 560), ortho=8)
    shoot(f"{name}_side.png", (side * 30, 0, 2.7), (0, 0, 2.7), (640, 560), ortho=8)
    shoot(f"{name}_top.png", (0, -0.001, 30), (0, 0, 0), (640, 560), ortho=8)


def street():
    scene_setup()
    ground(34, 9)
    x = -15.5
    row = ["stall_fruit", "tavern", "cottage", "smithy", "barn", "stall_yard"]
    for name in row:
        w = 5 if name == "cottage" else TILES[name][0]
        if name == "cottage":
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(HERE.parents[1] / "game/assets3d/cottage.glb"))
            for o in set(bpy.data.objects) - before:
                if o.name.startswith("cottage_lod"):
                    o.hide_render = True
                if o.parent is None:
                    o.location.x += x + w / 2
        else:
            build(name).location.x = x + w / 2
        x += w + 0.6
    figure(-4.6, -2.8)
    shoot("street.png", (0, -30, 9), (0, 0, 1.6), (2200, 640), lens=29)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in ARGS[1:] or [*BUILD, *(["street"] if STILLS else [])]:
        if not STILLS:
            export(n)
        elif n == "street":
            street()
        else:
            sheet(n)
