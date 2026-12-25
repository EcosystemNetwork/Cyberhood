"""Highcrown's walls and castle, built in Blender for the Three.js world (CITY_KINDS in game/world3d/capital.js).

Same frame, bake and .glb contract as town.py, whose helpers and export are reused here:

    city_wall      8 x 2 tiles    curtain wall; spans its full 8 tiles so segments join. Front (-Y) is the outer side
    wall_tower     4 x 4 tiles    square tower; its side piers reach the footprint edge, where walls butt in
    gatehouse     12 x 4 tiles    twin drums and an open passage: |x| < 3, z < 4.2 is clear for the whole depth
    castle_keep   20 x 14 tiles   the royal keep; the steps meet the ground at the front footprint edge
    castle_tower   5 x 5 tiles    tall round tower
    barracks      10 x 6 tiles    stone and timber hall

    blender -b -P tools/blender/castle.py -- game/assets3d [name ...]          the game assets
    blender -b -P tools/blender/castle.py -- <out_dir> --stills [name ...]     preview renders

Stills: <name>.png and <name>_back.png, built fresh; "ring" sets the exported .glb files of tower + wall +
gatehouse + wall + tower side by side, to check the joins, and "castle" the keep, towers and barracks; "ring_lod" and
"castle_lod" show their far versions.

Nearly everything is a loft between loops of points, open where nothing shows, so triangles go where they are seen.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[1] / "game/assets3d"

# town.py's definitions only: its command line is under `if __name__`
TOWN = {"__name__": "town_kit", "__file__": str(HERE / "town.py")}
exec(compile((HERE / "town.py").read_text(), "town.py", "exec"), TOWN)
box, sphere, extrude, moved, mat = (TOWN[k] for k in ("box", "sphere", "extrude", "moved", "mat"))
PARTS, MATS, KIT, hexc = TOWN["PARTS"], TOWN["MATS"], TOWN["KIT"], TOWN["hexc"]
TIMBER, PLASTER, IRON, STEEL, GOLD, WARM = (TOWN[k] for k in ("TIMBER", "PLASTER", "IRON", "STEEL", "GOLD", "WARM"))
ARGS, STILLS, OUT = TOWN["ARGS"], TOWN["STILLS"], TOWN["OUT"]
PI = math.pi


# ------------------------------------------------------------------ materials

def courses(name, c1, c2, joint, bw, bh, u="wall", centre=(0, 0), R=1.0, z0=0.0, gap=0.022, moss=False):
    """Blocks or roof tiles bw x bh units, laid along the wall (u = x + y), along one axis, or round a centre."""
    def make():
        if name in MATS:
            return MATS[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        new, link = nt.nodes.new, nt.links.new

        def math_(op, a, b):
            n = new("ShaderNodeMath")
            n.operation = op
            for i, v in enumerate((a, b)):
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = v
                else:
                    link(v, n.inputs[i])
            return n.outputs[0]

        def mix(kind, fac, a, b):
            n = new("ShaderNodeMix")
            n.data_type, n.blend_type = "RGBA", kind
            for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
                if hasattr(v, "is_output"):
                    link(v, sock)
                else:
                    sock.default_value = v
            return n.outputs[2]

        tc, xyz, uv = new("ShaderNodeTexCoord"), new("ShaderNodeSeparateXYZ"), new("ShaderNodeCombineXYZ")
        link(tc.outputs["Object"], xyz.inputs[0])
        x, y, z = xyz.outputs
        along = {"x": lambda: x, "y": lambda: y, "wall": lambda: math_("ADD", x, y),
                 "round": lambda: math_("MULTIPLY", math_("ARCTAN2", math_("SUBTRACT", y, centre[1]), math_("SUBTRACT", x, centre[0])), R)}[u]()
        link(math_("ADD", along, 400 * bw), uv.inputs["X"])
        link(math_("SUBTRACT", z, z0 - 40 * bh), uv.inputs["Y"])
        b = new("ShaderNodeTexBrick")
        link(uv.outputs[0], b.inputs["Vector"])
        for k, v in {"Color1": hexc(c1), "Color2": hexc(c2), "Mortar": hexc(joint), "Scale": 1.0, "Mortar Size": gap,
                     "Mortar Smooth": 0.35, "Brick Width": bw, "Row Height": bh}.items():
            b.inputs[k].default_value = v
        noise = new("ShaderNodeTexNoise")  # broad washes of light and dark, as if brushed on
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 0.9, 4.0
        link(tc.outputs["Object"], noise.inputs["Vector"])
        wash = new("ShaderNodeValToRGB")
        for e, p, c in zip(wash.color_ramp.elements, (0.34, 0.66), ("#d9d2cb", "#ffffff")):
            e.position, e.color = p, hexc(c)
        link(noise.outputs["Fac"], wash.inputs["Fac"])
        col = mix("MULTIPLY", 1.0, b.outputs["Color"], wash.outputs["Color"])
        if moss:  # a little green creeping up from the ground
            f = math_("SUBTRACT", math_("MULTIPLY", noise.outputs["Fac"], 1.5), math_("ADD", math_("MULTIPLY", z, 0.75), 0.22))
            col = mix("MIX", math_("MINIMUM", math_("MAXIMUM", f, 0.0), 0.5), col, hexc("#7d8a55"))
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.9
        link(col, bsdf.inputs["Base Color"])
        MATS[name] = m
        return m
    return make


STONES = ("#d2c3a5", "#b8a88b", "#85786a")  # block, block, joint
SLATES = ("#4a6ab6", "#35529a", "#22366a")
REDS = ("#c65038", "#a83c2a", "#6d271b")
ASH = courses("ash", *STONES, 0.8, 0.4, moss=True)  # ten blocks to a wall segment, so the pattern runs on over the joins
TRIM = mat("trimstone", "#e8d9bb", scale=5)
FOOT = mat("footstone", "#9a8d7b", scale=4)
DECK = mat("deckstone", "#ad9f88", scale=3)
DARK = mat("slitdark", "#2c2a30")
ROYAL = mat("royal", "#2f55b0", scale=4)
OAK = mat("oak", "#7a4728", "wood", scale=3)


def ash_round(cx, cy, R):
    n = max(6, round(2 * PI * R / 0.8))
    return courses(f"ash_{cx:.2f}_{cy:.2f}_{R:.2f}", *STONES, 2 * PI * R / n, 0.4, "round", (cx, cy), R, moss=True)


# ------------------------------------------------------------------ geometry

# What the far version (_lod) makes of a face; carried through joining as a face attribute. Unmarked faces stay unless
# they are slivers. A roof course is COURSE + its number of sides.
DROP, CAP, TOOTH, KEEP, COURSE = 1, 2, 3, 4, 100


def mark(o, far):
    a = o.data.attributes.new("far", "INT", "FACE")
    for i, d in enumerate(a.data):
        d.value = far(i) if callable(far) else far
    return o


def raw(verts, faces, m, far=0):
    """Faces as wound (counter-clockwise from outside); open shapes keep their facing."""
    me = bpy.data.meshes.new("raw")
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("raw", me)
    bpy.context.collection.objects.link(o)
    me.materials.append(m())
    PARTS.append(o)
    return mark(o, far)


def rect(x0, x1, y0, y1, z):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def orect(cx, cy, a, w, d, z):
    """A w x d rectangle about (cx, cy), its w side along angle a."""
    c, s = math.cos(a), math.sin(a)
    return [(cx + x * c - y * s, cy + x * s + y * c, z) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def ring(cx, cy, r, z, n):
    return [(cx + r * math.cos(a), cy + r * math.sin(a), z) for a in (2 * PI * (i + 0.5) / n for i in range(n))]


def loft(loops, m, top=True, bottom=False, far=0):
    """Skin through loops of points, each counter-clockwise from above, listed bottom to top (or back down inside)."""
    n = len(loops[0])
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(loops) - 1) for i in range(n)]
    if top:
        fs.append(tuple(range((len(loops) - 1) * n, len(loops) * n)))
    if bottom:
        fs.append(tuple(reversed(range(n))))
    return raw([v for lp in loops for v in lp], fs, m, far)


def block(x0, x1, y0, y1, z0, z1, m, top=True, bottom=False, chamfer=0.0, far=0):
    loops = [rect(x0, x1, y0, y1, z0), rect(x0, x1, y0, y1, z1 - chamfer)]
    if chamfer:
        loops.append(rect(x0 + chamfer, x1 - chamfer, y0 + chamfer, y1 - chamfer, z1))
    return loft(loops, m, top, bottom, far)


def only(*faces):
    """Far version of a block: just these sides (0 front, 1 right, 2 back, 3 left, 4 top)."""
    return lambda i: 0 if i in faces else DROP


def drum(cx, cy, profile, m, n=16, top=True, bottom=False, far=0):
    return loft([ring(cx, cy, r, z, n) for r, z in profile], m, top, bottom, far)


def merlon(cx, cy, a, w, d, z, h=0.55):
    """A tooth of the battlements with a weathered cap; a is the direction of the parapet."""
    loft([orect(cx, cy, a, w, d, z - 0.02), orect(cx, cy, a, w, d, z + h)], ASH, top=False, far=TOOTH)
    c = 0.05
    loft([orect(cx, cy, a, w + 2 * c, d + 2 * c, z + h - 0.01), orect(cx, cy, a, w + 2 * c, d + 2 * c, z + h + 0.07), orect(cx, cy, a, w - 0.12, d - 0.12, z + h + 0.17)], TRIM, bottom=True, far=CAP)


def rampart(x0, x1, y0, y1, z, out=0.2, t=0.32, step=0.95, hp=0.5, hm=0.55, corbels=True, sides="fblr", hidden=lambda x, y: False):
    """Battlements round a rectangular top: corbels, a parapet standing out from the wall, a deck inside it.
    Teeth and corbels are left out where hidden(x, y) says something else stands."""
    X0, X1, Y0, Y1 = x0 - out, x1 + out, y0 - out, y1 + out
    loft([rect(x0, x1, y0, y1, z - 0.18), rect(X0, X1, Y0, Y1, z), rect(X0, X1, Y0, Y1, z + 0.12)], TRIM, top=False)
    loft([rect(X0, X1, Y0, Y1, z + 0.12), rect(X0, X1, Y0, Y1, z + hp), rect(X0 + t, X1 - t, Y0 + t, Y1 - t, z + hp), rect(X0 + t, X1 - t, Y0 + t, Y1 - t, z + 0.05)], ASH, top=False)
    raw(rect(X0 + t, X1 - t, Y0 + t, Y1 - t, z + 0.05), [(0, 1, 2, 3)], DECK)
    w = 0.56
    nx, ny = max(1, round((X1 - X0 - w) / step)), max(1, round((Y1 - Y0 - w) / step))
    for s, side in ((-1, "f"), (1, "b")):
        if side in sides:
            y = Y0 + t / 2 if s < 0 else Y1 - t / 2
            for i in range(nx + 1):
                x = X0 + w / 2 + (X1 - X0 - w) * i / nx
                if not hidden(x, y):
                    merlon(x, y, 0, w, t, z + hp, hm)
            if corbels:
                for i in range(nx + 1):
                    x = x0 + 0.16 + (x1 - x0 - 0.32) * i / nx
                    yy = y0 if s < 0 else y1
                    if hidden(x, yy):
                        continue
                    loft([rect(x - 0.11, x + 0.11, yy - 0.05, yy + 0.05, z - 0.5), rect(x - 0.11, x + 0.11, min(yy, yy + s * out), max(yy, yy + s * out), z - 0.22),
                          rect(x - 0.11, x + 0.11, min(yy, yy + s * out), max(yy, yy + s * out), z + 0.0)], TRIM, top=False, bottom=True, far=DROP)
    for s, side in ((-1, "l"), (1, "r")):
        if side in sides:
            x = X0 + t / 2 if s < 0 else X1 - t / 2
            for i in range(1, ny):
                y = Y0 + w / 2 + (Y1 - Y0 - w) * i / ny
                if not hidden(x, y):
                    merlon(x, y, PI / 2, w, t, z + hp, hm)
            if corbels:
                for i in range(ny + 1):
                    y = y0 + 0.16 + (y1 - y0 - 0.32) * i / ny
                    xx = x0 if s < 0 else x1
                    if hidden(xx, y):
                        continue
                    loft([rect(xx - 0.05, xx + 0.05, y - 0.11, y + 0.11, z - 0.5), rect(min(xx, xx + s * out), max(xx, xx + s * out), y - 0.11, y + 0.11, z - 0.22),
                          rect(min(xx, xx + s * out), max(xx, xx + s * out), y - 0.11, y + 0.11, z + 0.0)], TRIM, top=False, bottom=True, far=DROP)


def quoins(x0, x1, y0, y1, z0, z1, h=0.4, corners=((-1, -1), (1, -1), (-1, 1), (1, 1)), p=0.035):
    """Dressed corner stones, long and short by turns."""
    n = round((z1 - z0) / h)
    h = (z1 - z0) / n
    for sx, sy in corners:
        for i in range(n):
            a, b = (0.52, 0.32) if i % 2 else (0.32, 0.52)
            xs = (x1 - a, x1 + p) if sx > 0 else (x0 - p, x0 + a)
            ys = (y1 - b, y1 + p) if sy > 0 else (y0 - p, y0 + b)
            block(*xs, *ys, z0 + i * h, z0 + (i + 1) * h - 0.03, TRIM, far=only(0 if sy < 0 else 2, 1 if sx > 0 else 3))


def cone(cx, cy, r, z, h, rows=6, n=16, tiles=14):
    """A tall slate roof: tiled courses, each lapping the one below, sweeping out at the eaves."""
    R = lambda t: r * (0.86 * (1 - t) + 0.14 * (1 - t) ** 6)
    slate = courses(f"slate_{cx:.2f}_{cy:.2f}_{z:.2f}", *SLATES, 2 * PI / tiles, h / rows, "round", (cx, cy), 1.0, z0=z, gap=0.02)
    drum(cx, cy, [(r * 0.7, z + 0.1), (r + 0.02, z - 0.03)], TIMBER, n, top=False, far=DROP)  # soffit
    for i in range(rows):
        a, b = i / rows, (i + 1) / rows
        drum(cx, cy, [(R(a) + 0.045, z + h * a - 0.03), (R(a) + 0.045, z + h * a + 0.02), (max(0.02, R(b)), z + h * b + 0.01)], slate, n, top=i == rows - 1, far=COURSE + n)


def finial(cx, cy, z, s=1.0, flag=True, turn=0.0):
    drum(cx, cy, [(0.1 * s, z - 0.12 * s), (0.05 * s, z + 0.06 * s), (0.02 * s, z + (0.95 if flag else 0.5) * s)], GOLD, 5, top=False, far=KEEP)
    mark(sphere(0.12 * s, (cx, cy, z + 0.12 * s), GOLD), DROP)
    if flag:
        with moved((cx, cy, z + 0.6 * s), turn):
            extrude([(0.02, -0.18), (0.3, -0.12), (0.6, -0.1), (1.05, 0.06), (0.6, 0.14), (0.3, 0.2), (0.02, 0.24)] if s == 1 else
                    [(x * s, y * s) for x, y in ((0.02, -0.18), (0.5, -0.1), (1.05, 0.06), (0.5, 0.16), (0.02, 0.24))], 0.03, (0, 0, 0), ROYAL)


def arch(w, h, k=6, z=0.0):
    """Round-headed outline (x, z), counter-clockwise from the front, standing on z; h is to the crown."""
    r = w / 2
    return [(-r, z), (r, z)] + [(r * math.cos(PI * i / k), z + h - r + r * math.sin(PI * i / k)) for i in range(k + 1)]


def surround(outer, inner, depth, m):
    """A flat frame between two outlines standing depth out from the wall (y = 0), open behind."""
    n = len(outer)
    vs = [(x, y, z) for pts, y in ((outer, 0), (outer, -depth), (inner, -depth), (inner, 0.0)) for x, z in pts]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(3) for i in range(n)]
    return raw(vs, fs, m, lambda i: 0 if n <= i < 2 * n else DROP)  # from afar only the front counts


def panel(outline, y, m, far=0):
    return raw([(x, y, z) for x, z in outline], [tuple(range(len(outline)))], m, far)


def light(w, h, loc, turn=0.0, bars=2, k=6, sill=True):
    """A lit round-headed window; loc is the middle of its foot on the wall face."""
    f = min(0.13, w * 0.24)
    with moved(loc, turn):
        surround(arch(w + 2 * f, h + 2 * f, k, -f), arch(w, h, k), 0.11, TRIM)
        panel(arch(w, h, k), -0.025, WARM)
        if bars:
            panel([(-0.025, 0), (0.025, 0), (0.025, h - 0.01), (-0.025, h - 0.01)], -0.045, IRON)
            for i in range(1, bars + 1):
                z = (h - w * 0.35) * i / (bars + 0.6)
                panel([(-w / 2, z - 0.022), (w / 2, z - 0.022), (w / 2, z + 0.022), (-w / 2, z + 0.022)], -0.04, IRON)
        if sill:
            block(-w / 2 - f - 0.06, w / 2 + f + 0.06, -0.2, 0.02, -f - 0.09, -f + 0.02, TRIM, bottom=True, far=only(0, 4))


def slit(h, loc, turn=0.0):
    """An arrow loop: a dark cross in a dressed stone."""
    with moved(loc, turn):
        block(-0.27, 0.27, -0.05, 0.02, -h / 2 - 0.14, h / 2 + 0.14, TRIM, bottom=True, far=only(0))
        for w, a, b in ((0.065, -h / 2, h / 2), (0.19, 0.02, 0.15)):
            panel([(-w, a), (w, a), (w, b), (-w, b)], -0.058 if w < 0.1 else -0.06, DARK)


CROWN = [(-0.5, -0.36), (0.5, -0.36), (0.62, 0.32), (0.27, 0.0), (0, 0.46), (-0.27, 0.0), (-0.62, 0.32)]


def banner(w, h, loc, turn=0.0):
    """Royal blue, edged and crowned in gold, hanging from a gilt rod; loc is the middle of the rod on the wall."""
    tail = lambda e, y: [(-w / 2 + e, -h + e * 1.6), (0, -h + w * 0.42 + e * 1.2), (w / 2 - e, -h + e * 1.6), (w / 2 - e, -0.03), (-w / 2 + e, -0.03)]
    with moved(loc, turn):
        block(-w / 2 - 0.12, w / 2 + 0.12, -0.16, -0.08, -0.04, 0.04, GOLD, bottom=True)
        extrude(tail(0, 0), 0.03, (0, -0.12, 0), GOLD)
        panel(tail(w * 0.09, 0), -0.142, ROYAL)
        s = w * 0.42
        panel([(x * s, -h * 0.4 + z * s) for x, z in CROWN], -0.155, GOLD)
        panel([(x, -h * 0.4 - s * 0.62 + z) for x, z in ((-s * 0.5, -s * 0.07), (s * 0.5, -s * 0.07), (s * 0.5, s * 0.07), (-s * 0.5, s * 0.07))], -0.155, GOLD)


def crest(s, loc, turn=0.0):
    """The king's arms: a blue shield, gold border and crown."""
    o = [(0, -0.55), (0.34, -0.25), (0.46, 0.12), (0.46, 0.5), (-0.46, 0.5), (-0.46, 0.12), (-0.34, -0.25)]
    with moved(loc, turn):
        extrude([(x * s, z * s) for x, z in o], 0.14, (0, -0.05, 0), GOLD)
        panel([(x * s * 0.82, z * s * 0.82) for x, z in o], -0.135, ROYAL)
        panel([(x * s * 0.42, (z * 0.42 + 0.08) * s) for x, z in CROWN], -0.15, GOLD)


def lantern(loc, turn=0.0):
    with moved(loc, turn):
        block(-0.03, 0.03, -0.3, 0, 0.26, 0.32, IRON, bottom=True)
        block(-0.09, 0.09, -0.36, -0.18, -0.08, 0.16, WARM, top=False, bottom=True)
        loft([rect(-0.13, 0.13, -0.4, -0.14, 0.15), rect(-0.03, 0.03, -0.3, -0.24, 0.29)], IRON, bottom=True)
        block(-0.11, 0.11, -0.38, -0.16, -0.13, -0.08, IRON, bottom=True)


def double_door(w, h, loc, f=0.26, turn=0.0):
    """Arched oak double doors in a stepped stone surround; loc is the middle of the threshold."""
    k = 10
    with moved(loc, turn):
        surround(arch(w + 2 * f, h + f, k), arch(w, h, k), 0.3, TRIM)
        surround(arch(w + 4 * f, h + 2 * f, k), arch(w + 2 * f, h + f, k), 0.16, FOOT)
        panel(arch(w, h, k), -0.04, OAK)
        n = 8
        for i in range(1, n):  # the joints between planks, the middle one the parting
            x = -w / 2 + w * i / n
            top = h - w / 2 + math.sqrt(max(0, (w / 2) ** 2 - x * x))
            t = 0.03 if i == n // 2 else 0.014
            panel([(x - t, 0), (x + t, 0), (x + t, top), (x - t, top)], -0.05, DARK)
        for s in (-1, 1):
            for z in (h * 0.16, h * 0.42, h * 0.66):
                x0, x1 = sorted((s * w * 0.06, s * w * 0.49))
                block(x0, x1, -0.085, -0.03, z - 0.05, z + 0.05, IRON, bottom=True)
            sphere(0.075, (s * w * 0.09, -0.1, h * 0.36), GOLD)


def buttress(x, y, turn, w, d, h1, h2):
    """Two-stage buttress against a wall whose face is at (x, y); each stage sheds water off a slope."""
    with moved((x, y, 0), turn):
        block(-w / 2 - 0.08, w / 2 + 0.08, -d - 0.08, 0.05, 0, 0.45, FOOT, chamfer=0.06)
        for dd, z0, z1 in ((d, 0.4, h1), (d * 0.55, h1, h2)):
            loft([rect(-w / 2, w / 2, -dd, 0.05, z0), rect(-w / 2, w / 2, -dd, 0.05, z1)], ASH, top=False)
            back = d * 0.55 if dd == d else 0.0
            loft([rect(-w / 2 - 0.04, w / 2 + 0.04, -dd - 0.05, 0.05, z1 - 0.02), rect(-w / 2 - 0.04, w / 2 + 0.04, -dd - 0.05, 0.05, z1 + 0.06),
                  rect(-w / 2 - 0.04, w / 2 + 0.04, -back - 0.02, 0.05, z1 + 0.06 + (dd - back) * 1.1)], TRIM, bottom=True)


def tiled(a0, a1, ridge, eave, colors, rows, axis="x", segs=5, name="roof"):
    """One slope of a pitched roof in lapped courses. ridge and eave are (across, z); the roof runs a0..a1 along axis."""
    (r, rz), (e, ez) = ridge, eave
    m = courses(f"{name}_{axis}", *colors, 0.42, (rz - ez) / rows, axis, z0=ez, gap=0.02)
    s = 1 if e > r else -1
    pt = (lambda a, c, z: (a, c, z)) if axis == "x" else (lambda a, c, z: (c, a, z))
    flip = (s > 0) == (axis == "x")
    for i in range(rows):
        c0, z0 = e + (r - e) * i / rows, ez + (rz - ez) * i / rows          # lower edge
        c1, z1 = e + (r - e) * (i + 1) / rows, ez + (rz - ez) * (i + 1) / rows
        for k in range(segs):
            u0, u1, up = a0 + (a1 - a0) * k / segs, a0 + (a1 - a0) * (k + 1) / segs, 0.05 + random.uniform(0, 0.025)
            vs = [pt(u0, c0, z0 - 0.03), pt(u1, c0, z0 - 0.03), pt(u1, c0, z0 + up), pt(u0, c0, z0 + up), pt(u1, c1, z1 + 0.01), pt(u0, c1, z1 + 0.01)]
            fs = [(0, 1, 2, 3), (3, 2, 4, 5)] + ([(1, 4, 2)] if k == segs - 1 else []) + ([(0, 3, 5)] if k == 0 else [])
            raw(vs, [tuple(reversed(f)) for f in fs] if flip else fs, m)
    vs = [pt(a0, r, rz - 0.02), pt(a1, r, rz - 0.02), pt(a1, e, ez - 0.05), pt(a0, e, ez - 0.05)]  # boarding seen from below
    raw(vs, [(0, 1, 2, 3)] if flip else [(3, 2, 1, 0)], TIMBER)


# ------------------------------------------------------------------ the walls

WALK = 4.1  # the wall-walk; towers and gatehouse piers stand higher


def city_wall():
    # one section swept along X: battered foot, corbelled parapet outside, a kerb inside
    profile = [(-0.92, 0), (-0.92, 0.45), (-0.7, 0.85), (-0.7, 3.7), (-0.9, 3.95), (-0.9, 4.55), (-0.58, 4.55), (-0.58, WALK), (0.56, WALK), (0.56, 4.3),
               (0.78, 4.3), (0.78, 3.95), (0.68, 3.85), (0.68, 0.7), (0.82, 0.4), (0.82, 0)]
    extrude(profile, 8.0, (0, 0, 0), ASH, rot=(0, 0, PI / 2))
    raw(rect(-4, 4, -0.58, 0.56, WALK + 0.006), [(0, 1, 2, 3)], DECK)
    block(-4, 4, -0.95, -0.85, 3.93, 4.06, TRIM, bottom=True)
    block(-4, 4, 0.73, 0.83, 4.2, 4.33, TRIM, bottom=True)
    block(-4, 4, 0.66, 0.73, 3.62, 3.72, TRIM, bottom=True)
    for i in range(8):
        x = -3.5 + i
        merlon(x, -0.74, 0, 0.58, 0.32, 4.55, 0.45)
        loft([rect(x - 0.12, x + 0.12, -0.75, -0.65, 3.45), rect(x - 0.12, x + 0.12, -0.9, -0.65, 3.72), rect(x - 0.12, x + 0.12, -0.9, -0.65, 3.95)], TRIM, top=False, bottom=True, far=DROP)
    buttress(0, -0.7, 0, 0.9, 0.24, 2.0, 3.2)
    buttress(0, 0.68, PI, 0.8, 0.22, 2.0, 3.2)
    for x in (-2, 2):
        slit(1.0, (x, -0.7, 2.15))
    for s, y in ((-1, -0.7), (1, 0.68)):  # stones standing a little proud
        for x, z, w in ((-3.3, 1.3, 0.6), (-2.75, 2.9, 0.5), (-1.0, 1.7, 0.55), (1.1, 2.7, 0.6), (3.1, 1.5, 0.5), (3.4, 3.05, 0.55), (-3.5, 2.3, 0.4)):
            block(s * x - w / 2, s * x + w / 2, y - 0.04, y + 0.04, z - 0.15, z + 0.15, random.choice((TRIM, FOOT, DECK)), bottom=True, far=only(0 if s < 0 else 2))


def pier(x0, x1, d=1.0, h=5.35):
    """Where a wall butts in: flat to the footprint edge, wider and taller than the wall's section."""
    block(x0, x1, -d, d, 0.49, h, ASH, top=False)
    block(x0, x1, -d - 0.05, d + 0.05, 0, 0.5, FOOT)
    loft([rect(x0, x1, -d - 0.05, d + 0.05, h - 0.02), rect(x0, x1, -d - 0.05, d + 0.05, h + 0.1), rect(x0, x1, -d + 0.35, d - 0.35, h + 0.4)], TRIM, bottom=True)


def wall_tower():
    B, H = 1.76, 6.7
    pier(-2, 2)
    loft([rect(-1.93, 1.93, -1.93, 1.93, 0), rect(-1.93, 1.93, -1.93, 1.93, 0.55), rect(-B, B, -B, B, 1.0)], FOOT, top=False)
    block(-B, B, -B, B, 0.9, H, ASH, top=False)
    quoins(-B, B, -B, B, 1.0, H - 0.5, h=0.52)
    rampart(-B, B, -B, B, H, out=0.19, step=1.1)
    loft([rect(-B - 0.06, B + 0.06, -B - 0.06, B + 0.06, 5.75), rect(-B - 0.06, B + 0.06, -B - 0.06, B + 0.06, 5.87), rect(-B, B, -B, B, 5.95)], TRIM, top=False, bottom=True)
    drum(0, 0, [(1.1, H), (1.1, 7.75)], ash_round(0, 0, 1.1), 12, top=False)
    cone(0, 0, 1.6, 7.7, 2.5, rows=6, n=12, tiles=12)
    finial(0, 0, 10.2, 0.8)
    for t in (0, PI):
        c, s = math.cos(t), math.sin(t)
        light(0.42, 1.0, (B * s, -B * c, 4.3), t, bars=2)
        slit(1.0, (B * s, -B * c, 2.3), t)


def gatehouse():
    IN, TOP = 3.06, 6.5
    for s in (-1, 1):
        cx, cy, r = s * 4.52, -0.58, 1.3
        x0, x1 = sorted((s * IN, s * 5.82))
        pier(*sorted((s * 5.2, s * 6.0)))
        # the drum outside, a square lodge behind it
        block(x0, x1, -0.5, 1.72, 0.49, TOP - 0.4, ASH, top=False)
        block(x0, x1, -0.4, 1.8, 0, 0.5, FOOT)
        quoins(x0, x1, -0.5, 1.72, 0.5, TOP - 0.5, corners=((-1, 1), (1, 1)))
        rampart(x0, x1, -0.4, 1.62, TOP - 0.4, out=0.16, step=0.9, sides="b" + ("r" if s > 0 else "l"))
        drum(cx, cy, [(r + 0.09, 0), (r + 0.09, 0.5), (r, 0.9)], FOOT, 18, top=False)
        drum(cx, cy, [(r, 0.8), (r, 7.0)], ash_round(cx, cy, r), 18, top=False)
        drum(cx, cy, [(r, 3.9), (r + 0.07, 3.95), (r + 0.07, 4.08), (r, 4.15)], TRIM, 18, top=False)
        drum(cx, cy, [(r, 6.55), (r + 0.12, 6.75), (r + 0.12, 7.1)], TRIM, 18, top=True)
        for i in range(12):
            a = 2 * PI * i / 12
            loft([orect(cx + (r + 0.02) * math.cos(a), cy + (r + 0.02) * math.sin(a), a + PI / 2, 0.2, 0.1, 6.3), orect(cx + (r + 0.04) * math.cos(a), cy + (r + 0.04) * math.sin(a), a + PI / 2, 0.2, 0.18, 6.75)], TRIM, top=False, bottom=True, far=DROP)
        cone(cx, cy, 1.45, 7.08, 2.5, rows=6, n=18, tiles=16)
        finial(cx, cy, 9.58, 0.8)
        for a, z in ((-PI / 2, 4.6), (-PI / 2 + s * 1.0, 4.6)):
            light(0.4, 1.15, (cx + (r - 0.02) * math.cos(a), cy + (r - 0.02) * math.sin(a), z), a + PI / 2)
        banner(0.95, 2.3, (cx, cy - r + 0.02, 3.85))
        light(0.5, 1.15, (s * 4.45, 1.72, 4.1), PI)
        light(0.5, 1.0, (s * 4.45, 1.72, 1.5), PI)
        a = -PI / 2 - s * 0.95
        lantern((cx + r * math.cos(a), cy + r * math.sin(a), 2.5), a + PI / 2)
    # the bridge between them, over a segmental arch that springs above head room
    spring, rise, k = 4.3, 0.8, 12
    curve = [(-IN + 2 * IN * i / k, spring + rise * math.sin(math.acos(max(-1, min(1, -1 + 2 * i / k)))) ** 1.0) for i in range(k + 1)]
    F, B, W = -1.15, 1.35, 6.35
    extrude(curve + [(IN, W), (-IN, W)], B - F, (0, (F + B) / 2, 0), ASH)
    for y, s in ((F, -1), (B, 1)):  # the ring of voussoirs, the keystone standing proud
        for i in range(k):
            (xa, za), (xb, zb) = curve[i], curve[i + 1]
            n = lambda x, z, d: (x * (1 + d / 9), z + d)
            d = 0.42 if i % 2 else 0.36
            pts = [(xa, za + 0.0), (xb, zb + 0.0), n(xb, zb, d), n(xa, za, d)]
            extrude(pts, 0.14, (0, y, 0), TRIM if i % 2 else FOOT)
    rampart(-IN + 0.1, IN - 0.1, F, B, W, out=0.14, step=0.86, sides="fb")
    for x in (-1.35, 1.35):
        light(0.42, 0.62, (x, F, 5.42), bars=1)
    for x in (-1.5, 0, 1.5):
        light(0.42, 0.62, (x, B, 5.5), PI, bars=1)
    crest(1.1, (0, F - 0.04, 5.95))
    # the portcullis, raised: its teeth stay above 4.25
    for i in range(11):
        x = -2.5 + 0.5 * i
        loft([orect(x, -0.6, 0, 0.015, 0.015, 4.26), orect(x, -0.6, 0, 0.1, 0.08, 4.42), orect(x, -0.6, 0, 0.1, 0.08, 5.15)], IRON, top=False, far=lambda i: DROP if i % 2 else KEEP)
    for z in (4.55, 4.85):
        block(-2.8, 2.8, -0.65, -0.55, z - 0.04, z + 0.04, IRON, bottom=True)


# ------------------------------------------------------------------ the castle

def castle_tower():
    r = 1.82
    drum(0, 0, [(2.12, 0), (2.12, 0.5), (r, 1.3)], FOOT, 20, top=False)
    drum(0, 0, [(r, 1.2), (r - 0.06, 9.7)], ash_round(0, 0, r), 20, top=False)
    for z in (3.9, 7.0):
        drum(0, 0, [(r - 0.05, z - 0.06), (r + 0.06, z), (r + 0.06, z + 0.12), (r - 0.05, z + 0.2)], TRIM, 20, top=False)
    # the gallery on its corbels
    n = 14
    for i in range(n):
        a = 2 * PI * i / n
        loft([orect(r * math.cos(a), r * math.sin(a), a + PI / 2, 0.24, 0.12, 9.0), orect((r + 0.12) * math.cos(a), (r + 0.12) * math.sin(a), a + PI / 2, 0.24, 0.34, 9.4),
              orect((r + 0.12) * math.cos(a), (r + 0.12) * math.sin(a), a + PI / 2, 0.24, 0.34, 9.7)], TRIM, top=False, bottom=True, far=DROP)
    g = 2.12
    drum(0, 0, [(r - 0.06, 9.55), (g, 9.68), (g, 9.82)], TRIM, 20, top=False)
    drum(0, 0, [(g, 9.82), (g, 10.3), (g - 0.28, 10.3), (g - 0.28, 9.85)], ash_round(0, 0, g), 20, top=False)
    drum(0, 0, [(g - 0.28, 9.86), (1.3, 9.86)], DECK, 20, top=False)
    for i in range(12):
        a = 2 * PI * i / 12 + PI / 12
        merlon((g - 0.15) * math.cos(a), (g - 0.15) * math.sin(a), a + PI / 2, 0.56, 0.28, 10.3, 0.42)
    # the lantern room and its hat
    drum(0, 0, [(1.42, 9.8), (1.42, 11.5)], ash_round(0, 0, 1.42), 16, top=False)
    drum(0, 0, [(1.42, 11.3), (1.55, 11.4), (1.55, 11.6)], TRIM, 16, top=False)
    for i in range(6):
        a = 2 * PI * i / 6 - PI / 2
        light(0.4, 0.75, (1.4 * math.cos(a), 1.4 * math.sin(a), 10.42), a + PI / 2, bars=0, k=4, sill=False)
    cone(0, 0, 1.95, 11.55, 3.5, rows=8, n=20, tiles=18)
    finial(0, 0, 15.05, 1.0)
    for i, (a, z) in enumerate(((-0.75, 2.4), (0.5, 2.9), (0.0, 4.75), (1.25, 4.4), (2.2, 5.2), (3.2, 5.9), (-1.3, 5.4), (0.65, 7.45), (-0.65, 7.45), (2.6, 7.6), (-2.2, 7.5), (-2.2, 3.0), (3.0, 2.2))):
        light(0.32, 0.95, ((r - 0.03) * math.sin(a), -(r - 0.03) * math.cos(a), z), a, bars=0, k=4)
    banner(0.95, 2.1, (0, -r + 0.02, 8.85))
    block(-0.8, 0.8, -2.14, -1.5, 0.1, 2.25, ASH, top=False)
    loft([rect(-0.86, 0.86, -2.2, -1.5, 2.23), rect(-0.86, 0.86, -2.2, -1.5, 2.36), rect(-0.86, 0.86, -1.75, -1.5, 2.8)], TRIM, bottom=True)
    double_door(0.95, 1.7, (0, -2.14, 0.3), f=0.13)
    block(-0.95, 0.95, -2.5, -1.7, 0, 0.15, TRIM, chamfer=0.03)
    block(-0.8, 0.8, -2.46, -1.7, 0.1, 0.3, TRIM, chamfer=0.03)


def turret(cx, cy, r, h, cap, z0=0.0, n=14, rows=7, flag=True, lights=()):
    """A round corner tower of the keep, from the ground (or, corbelled out, from z0) to a conical roof."""
    if z0:
        drum(cx, cy, [(0.12, z0 - r * 1.1), (r * 0.62, z0 - r * 0.45), (r + 0.05, z0), (r + 0.05, z0 + 0.12)], TRIM, n, top=False)
    else:
        drum(cx, cy, [(r + 0.2, 0), (r + 0.2, 0.7), (r, 1.3)], FOOT, n, top=False)
    drum(cx, cy, [(r, z0 or 1.2), (r, h)], ash_round(cx, cy, r), n, top=False)
    drum(cx, cy, [(r, h - 0.55), (r + 0.16, h - 0.3), (r + 0.16, h + 0.05)], TRIM, n, top=False)
    if not z0:
        for z in (4.2, 8.0):
            drum(cx, cy, [(r, z - 0.05), (r + 0.07, z), (r + 0.07, z + 0.12), (r, z + 0.18)], TRIM, n, top=False)
    cone(cx, cy, r * 1.27, h, cap, rows=rows, n=n, tiles=max(10, round(r * 11)))
    finial(cx, cy, h + cap, 1.0 if r > 1 else 0.7, flag)
    for a, z, w, wh in lights:
        light(w, wh, (cx + (r - 0.02) * math.cos(a), cy + (r - 0.02) * math.sin(a), z), a + PI / 2, bars=0, k=4)


def castle_keep():
    # the great block, corner towers, and the high keep standing behind the great hall's roof
    X, Y0, Y1, H = 7.3, -4.5, 5.7, 7.0
    loft([rect(-X - 0.3, X + 0.3, Y0 - 0.3, Y1 + 0.3, 0), rect(-X - 0.3, X + 0.3, Y0 - 0.3, Y1 + 0.3, 0.6), rect(-X, X, Y0, Y1, 1.05)], FOOT, top=False)
    block(-X, X, Y0, Y1, 0.95, H, ASH, top=False)
    loft([rect(-X - 0.07, X + 0.07, Y0 - 0.07, Y1 + 0.07, 4.1), rect(-X - 0.07, X + 0.07, Y0 - 0.07, Y1 + 0.07, 4.24), rect(-X, X, Y0, Y1, 4.32)], TRIM, top=False, bottom=True)
    rampart(-X, X, Y0, Y1, H, out=0.24, t=0.36, step=1.15,
            hidden=lambda x, y: (y < 0 and abs(x) < 3.0) or math.hypot(abs(x) - 7.75, y - (5.0 if y > 0 else -4.75)) < 1.6)

    s2 = PI / 4
    for sx in (-1, 1):
        out = 0 if sx > 0 else PI
        turret(sx * 7.75, -4.75, 1.55, 10.2, 4.3, lights=[(-PI / 2, 2.2, 0.38, 1.1), (-PI / 2, 5.4, 0.38, 1.2), (-PI / 2, 8.45, 0.34, 0.95), (out, 5.4, 0.38, 1.2), (out, 8.45, 0.34, 0.95), (-PI / 2 - sx * 1.2, 8.45, 0.34, 0.95)])
        turret(sx * 7.75, 5.0, 1.55, 9.4, 3.9, flag=False, lights=[(PI / 2, 2.2, 0.38, 1.1), (PI / 2, 5.4, 0.38, 1.2), (out, 5.4, 0.38, 1.2)])

    # the high keep
    KX, KY0, KY1, KH = 3.9, -0.7, 5.0, 11.9
    block(-KX, KX, KY0, KY1, H, KH, ASH, top=False)
    quoins(-KX, KX, KY0, KY1, H + 0.1, KH - 1.7)
    loft([rect(-KX - 0.06, KX + 0.06, KY0 - 0.06, KY1 + 0.06, 10.55), rect(-KX - 0.06, KX + 0.06, KY0 - 0.06, KY1 + 0.06, 10.67), rect(-KX, KX, KY0, KY1, 10.75)], TRIM, top=False, bottom=True)
    rampart(-KX, KX, KY0, KY1, KH, out=0.22, step=1.1, hidden=lambda x, y: math.hypot(abs(x) - 3.95, y - (KY1 if y > 2 else KY0)) < 0.8)
    for sx in (-1, 1):
        for y in (KY0, KY1):
            a = PI / 2 if y > 0 else -PI / 2
            turret(sx * (KX + 0.05), y, 0.72, 13.5, 2.5, z0=10.6, n=12, rows=5, flag=y < 0, lights=[(a, 11.9, 0.26, 0.8), (0 if sx > 0 else PI, 11.9, 0.26, 0.8)])
        for y in (0.9, 3.3):
            light(0.6, 1.7, (sx * KX, y, 8.4), sx * PI / 2)
        light(0.55, 1.1, (sx * 2.6, KY0, 9.1))
        light(0.6, 1.7, (sx * 1.7, KY1, 8.3), PI)
    banner(1.2, 2.4, (0, KY1 + 0.02, 11.0), PI)

    # the great hall: its gable is the front of the castle
    GX, GF, GH = 3.1, -5.55, 7.3
    peak = GH + GX * 1.12
    loft([rect(-GX - 0.22, GX + 0.22, GF - 0.18, Y0, 0), rect(-GX - 0.22, GX + 0.22, GF - 0.18, Y0, 0.6), rect(-GX, GX, GF, Y0, 0.76)], FOOT, top=False)
    block(-GX, GX, GF, KY0, 0.75, GH, ASH, top=False)
    raw([(-GX, GF, GH), (GX, GF, GH), (0, GF, peak)], [(0, 1, 2)], ASH)
    quoins(-GX, GX, GF, Y0, 0.78, GH - 0.1, corners=((-1, -1), (1, -1)))
    pitch = math.atan2(peak - GH, GX)
    for s in (-1, 1):
        run = GX + 0.38
        tiled(GF + 0.12, KY0, (0, peak + 0.08), (s * run, peak + 0.08 - run * math.tan(pitch)), SLATES, 9, axis="y", segs=4, name="hallroof")
        L = math.hypot(run, run * math.tan(pitch))
        box((L + 0.1, 0.34, 0.24), (s * run / 2, GF + 0.02, peak + 0.12 - run * math.tan(pitch) / 2), TRIM, 0.04, rot=(0, s * pitch, 0), segments=1)  # coping
        block(*sorted((s * (run - 0.32), s * (run + 0.14))), GF - 0.2, GF + 0.32, peak - run * math.tan(pitch) - 0.35, peak - run * math.tan(pitch) + 0.3, TRIM, bottom=True)
    block(-0.1, 0.1, GF + 0.1, KY0, peak + 0.02, peak + 0.2, TRIM)
    block(-0.2, 0.2, GF - 0.18, GF + 0.24, peak - 0.1, peak + 0.32, TRIM, bottom=True, chamfer=0.06)
    finial(0, GF + 0.02, peak + 0.35, 0.9, flag=False)
    # rose window over the doors, tall lights either side of it
    n = 20
    circ = lambda r: [(r * math.cos(2 * PI * i / n), r * math.sin(2 * PI * i / n)) for i in range(n)]
    with moved((0, GF, 7.35)):
        surround(circ(1.22), circ(0.98), 0.2, TRIM)
        panel(circ(0.98), -0.03, WARM)
        for i in range(4):
            box((1.96, 0.06, 0.07), (0, -0.07, 0), TRIM, 0, rot=(0, i * PI / 4, 0))
        surround(circ(0.3), circ(0.2), 0.13, GOLD)
        panel(circ(0.2), -0.115, GOLD)
    block(-GX - 0.03, GX + 0.03, GF - 0.08, GF + 0.1, 5.62, 5.76, TRIM, bottom=True)

    # doors and steps: six treads down to the front edge of the footprint
    n, floor = 6, 0.78
    for i in range(n):
        z0, z1 = 0 if i == 0 else floor * i / n - 0.02, floor * (i + 1) / n
        block(-2.05 + i * 0.06, 2.05 - i * 0.06, -7.0 + i * 0.2, GF, z0, z1, TRIM if i % 2 == 0 else DECK)
    double_door(2.3, 3.5, (0, GF, floor), f=0.24)
    crest(0.8, (0, GF - 0.1, 5.1))
    for s in (-1, 1):
        block(*sorted((s * 2.08, s * 2.5)), -6.62, GF, 0, 1.05, ASH, top=False)
        block(*sorted((s * 2.02, s * 2.56)), -6.68, GF, 1.03, 1.17, TRIM, bottom=True, chamfer=0.04)
        # a lamp on each end of the balustrade
        drum(s * 2.29, -6.42, [(0.15, 1.15), (0.09, 1.3), (0.07, 1.62), (0.17, 1.7)], IRON, 8)
        drum(s * 2.29, -6.42, [(0.12, 1.7), (0.17, 1.92), (0.12, 2.1)], WARM, 8)
        drum(s * 2.29, -6.42, [(0.2, 2.08), (0.03, 2.3)], IRON, 8, bottom=True)
        banner(0.95, 3.1, (s * 2.42, GF, 5.4))
        # front walls: tall lights between hall and tower
        light(0.8, 2.1, (s * 4.65, Y0, 1.65))
        light(0.8, 1.75, (s * 4.65, Y0, 4.6))
        # sides and back: buttresses with lights between
        for y in (-1.6, 1.7):
            buttress(s * X, y, s * PI / 2, 0.8, 0.95, 3.4, 5.8)
        for y in (0.05,):
            light(0.95, 2.1, (s * X, y, 1.55), s * PI / 2)
            light(0.8, 1.6, (s * X, y, 4.7), s * PI / 2)
        light(0.7, 1.6, (s * X, -2.6, 4.7), s * PI / 2)
        light(0.7, 1.6, (s * X, 2.75, 4.7), s * PI / 2)
        buttress(s * 3.6, Y1, PI, 0.85, 0.85, 3.4, 5.8)
        light(0.85, 2.0, (s * 5.0, Y1, 1.65), PI)
        light(0.8, 1.6, (s * 5.0, Y1, 4.7), PI)
        light(0.85, 2.0, (s * 1.7, Y1, 1.65), PI)
        light(0.8, 1.6, (s * 1.7, Y1, 4.7), PI)
    buttress(0, Y1, PI, 0.85, 0.85, 3.4, 5.8)


def barracks():
    W, D, G, H = 9.1, 4.8, 2.0, 3.35
    F = -D / 2
    x, d = W / 2, D / 2
    top = H + d
    # stone below, a timber frame above
    block(-x - 0.12, x + 0.12, -d - 0.12, d + 0.12, 0, 0.4, FOOT, chamfer=0.06)
    block(-x, x, -d, d, 0.35, G, ASH, top=False)
    quoins(-x, x, -d, d, 0.4, G - 0.02)
    block(-x + 0.03, x - 0.03, -d + 0.03, d - 0.03, G, H, PLASTER, top=False)
    for s in (-1, 1):
        tri = [(s * (x - 0.03), -d, H), (s * (x - 0.03), d, H), (s * (x - 0.03), 0, top)]
        raw(tri, [(0, 1, 2) if s > 0 else (2, 1, 0)], PLASTER)
        for y0 in (G, H):
            block(-x - 0.06, x + 0.06, *sorted((s * (d - 0.06), s * (d + 0.07))), y0 - 0.09, y0 + 0.09, TIMBER, bottom=True)
            block(*sorted((s * (x - 0.06), s * (x + 0.07))), -d - 0.06, d + 0.06, y0 - 0.09, y0 + 0.09, TIMBER, bottom=True)
        n = 10
        for i in range(n + 1):
            px = -x + 0.05 + (W - 0.1) * i / n
            if s > 0 or abs(px) > 1.3:
                block(px - 0.075, px + 0.075, *sorted((s * (d - 0.05), s * (d + 0.045))), G, H, TIMBER, top=False)
        for y in (-d, -d / 2, 0, d / 2, d):
            block(*sorted((s * (x - 0.05), s * (x + 0.045))), y - 0.075, y + 0.075, G, H + d - abs(y) - 0.1, TIMBER, top=False)
        block(*sorted((s * (x - 0.05), s * (x + 0.06))), -d * 0.55, d * 0.55, H + d * 0.45 - 0.07, H + d * 0.45 + 0.07, TIMBER, bottom=True)
        for t in (-1, 1):  # barge boards
            L = (d + 0.42) * math.sqrt(2)
            box((0.12, L, 0.24), (s * (x + 0.3), t * (d + 0.42) / 2, top + 0.0 - (d + 0.42) / 2), TIMBER, 0.02, rot=(-t * PI / 4, 0, 0), segments=1)
        run, rows = d + 0.45, 10
        if s > 0:
            tiled(-x - 0.36, x + 0.36, (0, top + 0.16), (run, top + 0.16 - run), REDS, rows, segs=7, name="redroof")
        else:  # over the porch the lowest courses stop behind its gable
            for a, b, cut in ((-x - 0.36, -1.5, 0), (-1.5, 1.5, 2), (1.5, x + 0.36, 0)):
                e = run * (rows - cut) / rows
                tiled(a, b, (0, top + 0.16), (-e, top + 0.16 - e), REDS, rows - cut, segs=3, name="redroof")
        light(0.6, 0.85, (s * x, -1.2, 2.3), s * PI / 2)
        light(0.6, 0.85, (s * x, 1.2, 2.3), s * PI / 2)
        light(0.55, 0.8, (s * (x - 0.03), 0, 3.75), s * PI / 2)
        light(0.55, 1.0, (s * x, 0, 0.75), s * PI / 2)
    with moved((0, 0, top + 0.2), 0):
        extrude([(-0.2, -0.16), (0.2, -0.16), (0.12, 0.06), (-0.12, 0.06)], W + 0.78, (0, 0, 0), mat("redcap", "#7c2d20", scale=8), rot=(0, 0, PI / 2))
    for px in (-3.6, -2.3, 2.3, 3.6):
        light(0.6, 1.0, (px, F, 0.72))
    for px in (-3.65, -1.83, 0, 1.83, 3.65):
        light(0.6, 1.0, (px, d, 0.72), PI)
    for px in (-3.17, 3.17):
        light(0.56, 0.72, (px, F - 0.03, 2.4), bars=1, sill=False)
        light(0.56, 0.72, (px, d + 0.03, 2.4), PI, bars=1, sill=False)

    # the porch bay: a stone gable over the doors, hung with shields
    bw, bf, bh = 1.45, F - 0.2, 3.5
    for s in (-1, 1):
        block(*sorted((s * 0.84, s * (bw + 0.08))), bf - 0.08, F, 0, 0.4, FOOT, chamfer=0.05)
    block(-bw, bw, bf, F + 1.0, 0.35, bh, ASH, top=False)
    quoins(-bw, bw, bf, F, 0.4, bh, corners=((-1, -1), (1, -1)))
    raw([(-bw, bf, bh), (bw, bf, bh), (0, bf, bh + bw)], [(0, 1, 2)], ASH)
    for s in (-1, 1):
        run = bw + 0.22
        tiled(bf + 0.05, -0.4, (0, bh + bw + 0.12), (s * run, bh + bw + 0.12 - run), REDS, 5, axis="y", segs=3, name="porchroof")
        box((run * math.sqrt(2) + 0.05, 0.24, 0.17), (s * run / 2, bf - 0.02, bh + bw + 0.12 - run / 2), TRIM, 0.03, rot=(0, s * PI / 4, 0), segments=1)
    block(-0.14, 0.14, bf - 0.16, bf + 0.12, bh + bw - 0.1, bh + bw + 0.24, TRIM, bottom=True, chamfer=0.05)
    finial(0, bf, bh + bw + 0.25, 0.7, flag=False)
    double_door(1.35, 2.05, (0, bf, 0.2), f=0.17)
    block(-1.15, 1.15, -2.95, bf, 0, 0.1, TRIM)
    block(-1.0, 1.0, -2.85, bf, 0.08, 0.2, TRIM)
    crest(0.95, (0, bf, 3.45))
    for s in (-1, 1):
        crest(0.62, (s * 0.92, bf, 3.05))
        lantern((s * 1.2, bf, 1.75))
        banner(0.62, 1.55, (s * 1.8, F - 0.05, 3.2))
        with moved((s * 0.0, bf - 0.03, 4.3)):  # crossed swords in the gable
            box((0.07, 0.03, 0.95), (0, -0.03 - 0.02 * s, 0), STEEL, 0, rot=(0, s * 0.8, 0))
            box((0.24, 0.05, 0.06), (-s * 0.22, -0.04, -0.21), GOLD, 0, rot=(0, s * 0.8, 0))
        buttress(s * (x - 0.3), F, 0, 0.5, 0.22, 1.2, 1.85)
        buttress(s * (x - 0.3), d, PI, 0.5, 0.22, 1.2, 1.85)
    for cx in (-3.0, 3.0):  # chimneys on the back slope
        block(cx - 0.32, cx + 0.32, 0.75, 1.35, 4.2, 6.15, ASH, top=False)
        block(cx - 0.4, cx + 0.4, 0.67, 1.43, 6.13, 6.29, TRIM, bottom=True, chamfer=0.04)
        drum(cx, 1.05, [(0.14, 6.28), (0.11, 6.55)], mat("pot", "#b5613f"), 8)


# ------------------------------------------------------------------ build, export, look

SLIVER = 0.075  # faces narrower than this are left out of the far version


def far_version(o):
    """Turn a full copy of the model into its _lod: the same faces and texture, less what is too thin or small to see.

    The kit's collapse decimation suits rounded cottages. These models are already flat faces with trim standing on
    them, and collapsing pulls the trim off, baring the unlit texture beneath it."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    far = bm.faces.layers.int["far"]
    drop, seen = set(), set()
    for f in bm.faces:
        kind, n = f[far], len(f.verts)
        area, longest = f.calc_area(), max(e.calc_length() for e in f.edges)
        if kind == DROP:
            drop.add(f)
        elif kind == CAP:  # a flat lid over the tooth, as wide as the cap was
            if f.normal.z < 0.99:
                drop.add(f)
        elif kind < KEEP:
            if area * (2 if n == 3 else 1) / longest < SLIVER or (f.normal.z < -0.7 and area < 0.2) or (f.normal.z < -0.99 and f.calc_center_median().z < 0.01):
                drop.add(f)
        elif kind > COURSE and abs(f.normal.z) < 0.05 and n == 4:
            drop.add(f)  # the lip of a roof course
    moves = {}
    for f in bm.faces:
        if f[far] == TOOTH:
            z = max(v.co.z for v in f.verts)
            moves.update({v: (v.co.x, v.co.y, z + 0.17) for v in f.verts if v.co.z > z - 1e-4})
        elif f[far] == CAP and f not in drop:
            for v in f.verts:
                rim = next(e.other_vert(v) for e in v.link_edges if e.other_vert(v).co.z < v.co.z - 0.01)
                moves[v] = (rim.co.x, rim.co.y, v.co.z)
        elif f[far] >= COURSE + 14 and f.verts[0] not in seen:  # wide roofs get by with half their sides
            n, isle, todo = f[far] - COURSE, set(), [f.verts[0]]
            while todo:
                v = todo.pop()
                if v not in isle:
                    isle.add(v)
                    todo += [e.other_vert(v) for e in v.link_edges]
            seen |= isle
            loop = sorted(isle, key=lambda v: v.index)
            moves.update({v: tuple(loop[i - 1].co) for i, v in enumerate(loop) if i % n % 2})
    for v, co in moves.items():
        v.co = co
    bmesh.ops.delete(bm, geom=list(drop), context="FACES")
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bm.to_mesh(o.data)
    bm.free()


# The kit's finish() with that in place of its decimation.
_finish = "def finish(" + (HERE / "cottage.py").read_text().partition("\ndef finish(")[2].partition("\n\n\ndef ")[0]
_apply = "bpy.ops.object.modifier_apply(modifier=mod.name)"
assert _finish.count(_apply) == 1, "cottage.py's finish() no longer decimates as expected; update castle.py"
KIT["far_version"] = far_version
exec(compile(_finish.replace(_apply, "lod.modifiers.remove(mod); far_version(lod)"), "cottage.py (finish)", "exec"), KIT)

BUILD = {f.__name__: f for f in (city_wall, wall_tower, gatehouse, castle_keep, castle_tower, barracks)}
TILES = {"city_wall": (8, 2), "wall_tower": (4, 4), "gatehouse": (12, 4), "castle_keep": (20, 14), "castle_tower": (5, 5), "barracks": (10, 6)}
TALL = {"city_wall": 5, "wall_tower": 10, "gatehouse": 10, "castle_keep": 16, "castle_tower": 16, "barracks": 6.5}
TEXTURE = {"castle_keep": 2048}  # everything else bakes at the kit's 1024
TOWN["BUILD"].update(BUILD)
TOWN["TILES"].update(TILES)
TOWN["SEED"].update({n: 3 + sum(map(ord, n)) % 50 for n in BUILD})


def sheet(name):
    TOWN["scene_setup"]()
    w, d = TILES[name]
    TOWN["ground"](w + 2, d + 2)
    TOWN["build"](name)
    TOWN["figure"](-w / 2 - 0.3, -d / 2 - 0.7)
    t = TALL[name]
    far = max(w * 1.15, t * 1.1, 9)
    TOWN["shoot"](f"{name}.png", (-far * 0.62, -far * 1.25 - d / 2, t * 0.55 + 1.5), (0, 0, t * 0.46), (1000, 860), lens=38)
    TOWN["shoot"](f"{name}_back.png", (far * 0.8, far * 1.1 + d / 2, t * 0.8 + 2), (0, 0, t * 0.44), (800, 680), lens=38)


def set_out(name, x, y=0.0, turn=0.0, lod=False):
    """An exported .glb, its near or its far version showing."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / f"{name}.glb"))
    for o in set(bpy.data.objects) - before:
        if o.type == "MESH":
            o.hide_render = "_glow" not in o.name and ("_lod" in o.name) != lod
        if o.parent is None:
            o.rotation_mode = "XYZ"
            o.matrix_world = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(turn, 4, "Z") @ o.matrix_world


def group(name):
    """The exported files as the game sets them: "ring" is a stretch of wall and its gate, "castle" the ward."""
    kind, _, lod = name.partition("_")
    TOWN["scene_setup"]()
    if kind == "ring":
        TOWN["ground"](38, 8)
        for n, x in (("wall_tower", -16), ("city_wall", -10), ("gatehouse", 0), ("city_wall", 10), ("wall_tower", 16)):
            set_out(n, x, lod=bool(lod))
        TOWN["figure"](-1.2, -2.6)
        TOWN["shoot"](f"{name}.png", (-9, -32, 9), (0, 0, 4), (1500, 620), lens=28)
        if not lod:
            TOWN["shoot"]("ring_join.png", (-11, -10, 6.2), (-10.5, 0, 3.6), (1100, 700), lens=26)
            TOWN["shoot"]("ring_back.png", (12, 24, 10), (0, 0, 4), (1500, 620), lens=26)
    else:
        TOWN["ground"](6, 26)
        for n, x, y, t in (("castle_keep", 0, 4, 0), ("castle_tower", -13.5, 8.5, 0), ("castle_tower", 13.5, 8.5, 0), ("barracks", -14, -7, PI / 2)):
            set_out(n, x, y, t, bool(lod))
        TOWN["figure"](1.5, -5)
        TOWN["shoot"](f"{name}.png", (13, -33, 11), (-1, 0, 6.2), (1200, 800), lens=32)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in ARGS[1:] or [*BUILD, *(["ring", "ring_lod", "castle", "castle_lod"] if STILLS else [])]:
        if not STILLS:
            KIT["TEX"] = TEXTURE.get(n, 1024)
            TOWN["export"](n)
        elif n.partition("_")[0] in ("ring", "castle") and n not in BUILD:
            group(n)
        else:
            sheet(n)
