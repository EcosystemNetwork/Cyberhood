"""Highcrown's cathedral, shops, bank and inn, built in Blender for the Three.js world (game/world3d CITY_KINDS).

Same style, pipeline and frame as the town buildings (town.py): 1 unit = 1 tile, origin at the middle of the
footprint on the ground, front facing -Y here, which is +Z in Three.js.

    cathedral         12 x 20 tiles   twin west towers, rose window, flying buttresses, apse
    shop_bakery       6 x 5   terracotta gable, brick oven and chimney, bread, pretzel sign
    shop_tailor       6 x 5   plum front gable in a diamond frame, bolts of cloth, dress form, scissors sign
    shop_butcher      6 x 5   slate hipped roof, sausages and hams on a rail, pig sign
    shop_apothecary   6 x 5   green gable with a corner turret, bottles, herbs, mortar sign
    shop_jeweller     6 x 5   blue mansard, dressed stone, barred windows, gold ring sign
    shop_books        6 x 5   mustard twin gables, close-set studs, stacks of books, candles
    bank              8 x 6   stone, columns and pediment, coin over a heavy door
    inn               9 x 6   the Crowned Stag: three storeys, balcony, stag's head and crown

    blender -b -P tools/blender/civic.py -- game/assets3d [name ...]          the game assets
    blender -b -P tools/blender/civic.py -- <out_dir> --stills [name ...]     preview renders; "shops" is all six in a row

Each .glb holds <name>, <name>_lod and <name>_glow, as town.py's do. City buildings are seen many at a time, so
these are built from lean parts (no hidden faces, chamfers instead of bevels) at a third of the town's triangles.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
_defs, _main, _ = (HERE / "town.py").read_text().partition('\nif __name__ == "__main__":')
assert _main, "town.py no longer ends in its __main__ block; update civic.py"
TOWN = {"__name__": "town_kit", "__file__": str(HERE / "town.py")}
exec(compile(_defs, "town.py", "exec"), TOWN)


def pieces(bm):
    """The connected parts of a mesh, as lists of faces."""
    seen = set()
    for f in bm.faces:
        if f in seen:
            continue
        seen.add(f)
        part, todo = [], [f]
        while todo:
            g = todo.pop()
            part.append(g)
            for h in (h for e in g.edges for h in e.link_faces if h not in seen):
                seen.add(h)
                todo.append(h)
        yield part


def cut(o, choose):
    """Deletes from o the faces choose(bm) returns."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=choose(bm), context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def thin(o, keep=0.3):
    """The far model. Collapsing edges tears flat, already lean parts apart, so only round parts are collapsed;
    then the least visible faces go whole, down to `keep`: flat parts face by face, round ones all or nothing."""
    size = lambda fs: sum(len(f.verts) - 2 for f in fs)
    is_round = lambda part: len(part) > 10
    target = keep * sum(len(p.vertices) - 2 for p in o.data.polygons)
    turned = o.copy()
    turned.data = o.data.copy()
    bpy.context.scene.collection.objects.link(turned)
    cut(o, lambda bm: [f for part in pieces(bm) if is_round(part) for f in part])
    cut(turned, lambda bm: [f for part in pieces(bm) if not is_round(part) or sum(f.calc_area() for f in part) < 0.12 for f in part])
    mod = turned.modifiers.new("lod", "DECIMATE")
    mod.ratio, mod.use_collapse_triangulate = 0.45, True
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = turned
    bpy.ops.object.modifier_apply(modifier=mod.name)
    turned.select_set(True)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()

    def least(bm):
        ranked = []
        for part in pieces(bm):
            if is_round(part):
                ranked.append((sum(f.calc_area() for f in part) / 24, part))
            else:
                ranked += [(f.calc_area() / size([f]), [f]) for f in part]
        left, gone = target, []
        for _, fs in sorted(ranked, key=lambda r: -r[0]):
            left -= size(fs)
            if left < 0:
                gone += fs
        return gone
    cut(o, least)


KIT = TOWN["KIT"]
# cottage.py's finish() bakes and exports; only its far-model step is swapped for thin()
_fin = "def finish(" + (HERE / "cottage.py").read_text().partition("\ndef finish(")[2].partition("\ndef quantize_glb(")[0]
_a, _b = _fin.find('    mod = lod.modifiers.new("lod", "DECIMATE")'), _fin.find("    bpy.ops.object.modifier_apply(modifier=mod.name)")
assert 0 < _a < _b, "cottage.py's finish() has changed; update civic.py"
KIT["thin"] = thin
exec(compile(_fin[:_a] + "    thin(lod)\n" + _fin[_b:].partition("\n")[2], "cottage.py finish", "exec"), KIT)
KIT, PARTS, ARGS, OUT, STILLS = (TOWN[k] for k in ("KIT", "PARTS", "ARGS", "OUT", "STILLS"))
mat, glow, shades, moved, lathe, extrude, sphere, box = (TOWN[k] for k in ("mat", "glow", "shades", "moved", "lathe", "extrude", "sphere", "box"))
PLANK, DARKPLANK, STAVE, IRON, STEEL, GOLD, WARM, LEAF, SLAB = (TOWN[k] for k in ("PLANK", "DARKPLANK", "STAVE", "IRON", "STEEL", "GOLD", "WARM", "LEAF", "SLAB"))
PI = math.pi

OAK = mat("oak", "#5a3a22", "wood", scale=3)
CREAM = mat("canvas", "#f2ead8", scale=5)
WHITE = mat("linen", "#fbf6ea", scale=8)


def masonry(name, c1, c2, scale, mortar="#7d776c", bend=None, joint=0.045):
    """Coursed stone in blocks big enough to read from the street, with soft joints.
    bend = (x, y, radius) lays the courses round that centre instead of along the walls."""
    def make():
        new = name not in KIT["MATS"]
        m = KIT["material"](name, c1, "brick", c2, scale)
        if new:
            nt = m.node_tree
            brick = next(n for n in nt.nodes if n.type == "TEX_BRICK")
            brick.inputs["Mortar"].default_value = KIT["hexc"](mortar)
            brick.inputs["Mortar Size"].default_value = joint * scale / 2  # joint in tiles: under a texel wide it would bake away
            if bend:
                xyz, u = next(n for n in nt.nodes if n.type == "SEPXYZ"), next(n for n in nt.nodes if n.type == "COMBXYZ")
                turn, arc = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMath")
                shift = [nt.nodes.new("ShaderNodeMath") for _ in range(2)]
                for n, axis, c in zip(shift, "XY", bend):
                    n.operation = "SUBTRACT"
                    n.inputs[1].default_value = c
                    nt.links.new(xyz.outputs[axis], n.inputs[0])
                turn.operation, arc.operation = "ARCTAN2", "MULTIPLY"
                nt.links.new(shift[1].outputs[0], turn.inputs[0])
                nt.links.new(shift[0].outputs[0], turn.inputs[1])
                nt.links.new(turn.outputs[0], arc.inputs[0])
                arc.inputs[1].default_value = bend[2]
                nt.links.new(arc.outputs[0], u.inputs["X"])
        return m
    return make


BRICK = masonry("brick", "#b5563c", "#a04a33", 2.6, "#8d6a58")
ASHLAR = masonry("ashlar", "#c2bbab", "#a69e8d", 1.3)
RUBBLE = masonry("rubble", "#b0a99c", "#8e877b", 1.6, "#6f695f")
FLAME = glow("flame", "#ffd98a", 1.2)


# ------------------------------------------------------------------ lean geometry

class Soup:
    """Loose faces gathered into one object, each with its own material and turned to face `want`."""

    def __init__(self):
        self.v, self.f, self.mi, self.mats = [], [], [], []

    def face(self, pts, m, want=None):
        pts = [Vector(p) for p in pts]
        if want is not None:
            n = Vector((0, 0, 0))
            for a, b in zip(pts, pts[1:] + pts[:1]):
                n += a.cross(b)
            if n.dot(Vector(want)) < 0:
                pts.reverse()
        k = len(self.v)
        self.v += pts
        self.f.append(tuple(range(k, k + len(pts))))
        if m not in self.mats:
            self.mats.append(m)
        self.mi.append(self.mats.index(m))

    def done(self, weld=False):
        me = bpy.data.meshes.new("soup")
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m())
        me.polygons.foreach_set("material_index", self.mi)
        o = bpy.data.objects.new("soup", me)
        bpy.context.collection.objects.link(o)
        PARTS.append(o)
        return o


def solid(verts, faces, m, loc=(0, 0, 0), rot=(0, 0, 0)):
    me = bpy.data.meshes.new("solid")
    me.from_pydata(verts, [], faces)
    me.materials.append(m())
    o = bpy.data.objects.new("solid", me)
    o.location, o.rotation_euler = loc, rot
    bpy.context.collection.objects.link(o)
    PARTS.append(o)
    return o


def bx(size, loc, m, rot=(0, 0, 0), cham=0.0, skip=""):
    """Plain box. cham draws the front (-Y) face in, for a worn edge at no cost; skip drops unseen faces (x X y Y z Z)."""
    a, b, c = (s / 2 for s in size)
    k = cham
    v = [(-a + k, -b, -c + k), (a - k, -b, -c + k), (a - k, -b, c - k), (-a + k, -b, c - k), (-a, b, -c), (a, b, -c), (a, b, c), (-a, b, c)]
    f = {"y": (0, 1, 2, 3), "Y": (5, 4, 7, 6), "z": (0, 4, 5, 1), "Z": (3, 2, 6, 7), "x": (0, 3, 7, 4), "X": (1, 5, 6, 2)}
    return solid(v, [q for n, q in f.items() if n not in skip], m, loc, rot)


def beam(x0, z0, x1, z1, w, m, d=0.055, y=0.0):
    """A timber lying on the wall plane y, from (x0, z0) to (x1, z1), its edges chamfered."""
    dx, dz = x1 - x0, z1 - z0
    L = math.hypot(dx, dz)
    d += len(PARTS) % 5 * 0.004  # crossing timbers must not share a face: it bakes black
    return bx((L, d + 0.03, w), ((x0 + x1) / 2, y - d / 2 + 0.015, (z0 + z1) / 2), m, rot=(0, -math.atan2(dz, dx), 0), cham=0.018, skip="Y")


def tube(pts, r, m, n=5, closed=False):
    """A round bar along pts; r is one radius or one per point."""
    pts = [Vector(p) for p in pts]
    N = len(pts)
    rs = [r] * N if isinstance(r, (int, float)) else r
    vs, up = [], None
    for i, p in enumerate(pts):
        t = ((pts[(i + 1) % N] - pts[i - 1]) if closed else (pts[min(i + 1, N - 1)] - pts[max(i - 1, 0)])).normalized()
        if up is None:
            up = t.orthogonal().normalized()
        up = (up - t * up.dot(t)).normalized()
        q = t.cross(up)
        vs += [tuple(p + (up * math.cos(a) + q * math.sin(a)) * rs[i]) for a in (2 * PI * j / n for j in range(n))]
    fs = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % N) * n + (j + 1) % n, ((i + 1) % N) * n + j) for i in range(N if closed else N - 1) for j in range(n)]
    if not closed:
        fs += [tuple(reversed(range(n))), tuple(range((N - 1) * n, N * n))]
    return solid(vs, fs, m)


def ring(r, t, loc, m, n=14, k=5, axis="y"):
    P = Vector(loc)
    flat = {"y": lambda c, s: (c, 0, s), "z": lambda c, s: (c, s, 0), "x": lambda c, s: (0, c, s)}[axis]
    return tube([P + Vector(flat(r * math.cos(a), r * math.sin(a))) for a in (2 * PI * i / n for i in range(n))], t, m, k, closed=True)


def disc(r, d, loc, m, n=14):
    """Flat round plate facing -Y; its back is on the wall."""
    x, y, z = loc
    c = [(math.cos(2 * PI * i / n), math.sin(2 * PI * i / n)) for i in range(n)]
    vs = [(x + r * a, y, z + r * b) for a, b in c] + [(x + (r - 0.015) * a, y - d, z + (r - 0.015) * b) for a, b in c]
    return solid(vs, [tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m)


def slab(outline, d, loc, m):
    """An (x, z) outline standing out from the wall by d, with no back."""
    X, Y, Z = loc
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) < 0:
        outline = outline[::-1]
    n = len(outline)
    vs = [(X + x, Y, Z + z) for x, z in outline] + [(X + x, Y - d, Z + z) for x, z in outline]
    return solid(vs, [tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m)


# ------------------------------------------------------------------ roofs

def shingles(a, b, c, d, tiles, rows=8, seg=0.6, lift=0.06, trim=OAK, under=True):
    """Tile courses over the slope a-b (top edge) to c-d (eave), any four-sided or, with a == b, three-sided slope."""
    a, b, c, d = map(Vector, (a, b, c, d))
    N = (d - c).cross(a - c).normalized()
    if N.z < 0:
        N = -N
    s = Soup()
    down = ((c - a) + (d - b)).normalized()
    at = lambda t, u, h: (a.lerp(c, t)).lerp(b.lerp(d, t), u) + N * h
    for i in range(rows):
        t0, t1 = max(0, (i - 0.05) / rows), (i + 1) / rows
        width = (at(t1, 1, 0) - at(t1, 0, 0)).length
        n = max(1, round(width / seg))
        cuts = [0] + [(k + (0.25 if i % 2 else -0.25)) / n for k in range(1, n)] + [1]
        for u0, u1 in zip(cuts, cuts[1:]):
            m, h, e = random.choice(tiles), lift + random.uniform(-0.012, 0.014), t1 + random.uniform(0.02, 0.14) / rows
            gap = 0.012 / max(width, 0.2)
            l0, l1 = at(e, u0 + gap, h), at(e, u1 - gap, h)
            s.face([at(t0, u0 + gap, 0.012), at(t0, u1 - gap, 0.012), l1, l0], m, N)
            s.face([l0, l1, at(e, u1 - gap, -0.01), at(e, u0 + gap, -0.01)], m, down)
    if under:  # the deck: tile-coloured on top so gaps (and the far model) never show timber
        q = [a, b, d, c] if (a - b).length > 1e-4 else [a, d, c]
        lo = [p - N * 0.09 for p in q]
        s.face(q, tiles[1], N)
        s.face(lo, trim, -N)
        mid = sum(q, Vector()) / len(q)
        for i in range(len(q)):
            j = (i + 1) % len(q)
            s.face([q[i], q[j], lo[j], lo[i]], trim, (q[i] + q[j]) / 2 - mid)
    return s.done()


def gable(L, span, H, rise, tiles, ridge, over=0.35, ends=(0.3, 0.3), rows=8, seg=0.6, wall=None, trim=OAK, roll=0.075, barge=True, notch=None, loc=(0, 0, 0), turn=0.0):
    """Ridged roof along X on a box L x span with eaves at H; wall fills the two gable triangles.
    over is the eaves' reach, or (front, back). notch = (x0, x1, y) ends the front slope at y between x0 and x1."""
    with moved(loc, turn):
        half = span / 2
        k = rise / half
        x0, x1, top = -L / 2 - ends[0], L / 2 + ends[1], H + rise + 0.08
        reach = [half + o for o in (over if isinstance(over, tuple) else (over, over))]
        for s, r in zip((-1, 1), reach):
            runs = [(x0, x1, r)]
            if notch and s < 0:
                a, b = max(x0, notch[0]), min(x1, notch[1])
                runs = [q for q in ((x0, a, r), (a, b, -notch[2]), (b, x1, r)) if q[1] - q[0] > 0.01 and q[2] > 0.05]
            for a, b, q in runs:
                shingles((a, 0, top), (b, 0, top), (a, s * q, top - k * q), (b, s * q, top - k * q), tiles, max(1, round(rows * q / r)), seg, trim=trim)
        tube([(x0 - 0.03, 0, top + 0.04), (x1 + 0.03, 0, top + 0.04)], roll, ridge, 6)
        if wall:
            q = Soup()
            for s in (-1, 1):
                q.face([(s * L / 2, -half, H), (s * L / 2, half, H), (s * L / 2, 0, H + rise)], wall, (s, 0, 0))
            q.done()
        if barge:  # boards along the roof's open edges
            for x, s in ((x0, -1), (x1, 1)):
                with moved((x, 0, 0), s * PI / 2):
                    for t in (-1, 1):
                        front = t == -s  # which way along the wall is -Y
                        r = reach[0 if front else 1]
                        if notch and front and notch[0] <= x <= notch[1]:
                            r = -notch[2]
                        beam(0, top - 0.12, t * r, top - 0.12 - k * r, 0.17, trim, 0.05)
    return H + rise


def hips(r0, z0, r1, z1, tiles, ridge, rows=8, seg=0.6, trim=OAK):
    """Four slopes from the eave rectangle r0 = (x0, y0, x1, y1) up to r1, which may be a ridge line."""
    P = lambda r, z: [(r[0], r[1], z), (r[2], r[1], z), (r[2], r[3], z), (r[0], r[3], z)]
    e, t = P(r0, z0), P(r1, z1)
    for i in range(4):
        j = (i + 1) % 4
        shingles(t[i], t[j], e[i], e[j], tiles, rows, seg, trim=trim)
        tube([Vector(t[i]) + Vector((0, 0, 0.05)), Vector(e[i]) + Vector((0, 0, 0.06))], 0.06, ridge, 5)
    if abs(r1[1] - r1[3]) < 1e-3:
        tube([Vector(t[0]) + Vector((-0.05, 0, 0.06)), Vector(t[1]) + Vector((0.05, 0, 0.06))], 0.08, ridge, 6)


def cone(r, h, loc, tiles, n=8, courses=4, top=0.03, turn=0.0):
    """A steep little spire in tiled courses, each lapping the one below."""
    x, y, z = loc
    for i in range(courses):
        a, b = 1 - i / courses, 1 - (i + 1) / courses
        lathe([((top + (r - top) * a) * 1.06, 0), (top + (r - top) * b, h / courses + 0.02)], (x, y, z + h * i / courses), tiles[i % len(tiles)], n, rot=(0, 0, turn))


# ------------------------------------------------------------------ fittings

def win(x, z, w=0.62, h=0.78, panes=(2, 3), frame=OAK, shutter=None, flowers=False, y=0.0, glass=WARM, sill=True):
    """A lit window on the wall plane y, facing -Y."""
    bx((w, 0.07, h), (x, y - 0.03, z), frame, cham=0.012, skip="Y")
    gw, gh = w - 0.14, h - 0.14
    s = Soup()
    s.face([(x - gw / 2, y - 0.07, z - gh / 2), (x + gw / 2, y - 0.07, z - gh / 2), (x + gw / 2, y - 0.07, z + gh / 2), (x - gw / 2, y - 0.07, z + gh / 2)], glass, (0, -1, 0))
    s.done()
    for i in range(1, panes[0]):
        bx((0.035, 0.03, gh), (x - gw / 2 + gw * i / panes[0], y - 0.08, z), frame, skip="YzZ")
    for i in range(1, panes[1]):
        bx((gw, 0.03, 0.035), (x, y - 0.08, z - gh / 2 + gh * i / panes[1]), frame, skip="YxX")
    if sill:
        bx((w + 0.12, 0.15, 0.06), (x, y - 0.075, z - h / 2 - 0.02), frame, cham=0.01, skip="Y")
    if shutter:
        for t in (-1, 1):
            sx = x + t * (w / 2 + 0.15)
            bx((0.26, 0.05, h), (sx, y - 0.04, z), shutter, cham=0.012, skip="Y")
            for dz in (-0.27, 0.27):
                bx((0.22, 0.03, 0.05), (sx, y - 0.075, z + dz * h), frame, skip="Y")
    if flowers:
        planter(x, y - 0.16, z - h / 2 - 0.1, w + 0.08)


def planter(x, y, z, w):
    bx((w, 0.18, 0.15), (x, y, z), DARKPLANK, cham=0.012, skip="Y")
    blooms = shades("flower", "#ff7aa8", "#ffe066", "#ffffff", "#c08aff")
    n = max(3, round(w / 0.17))
    for j in range(n):
        fx = x - w / 2 + w * (j + 0.5) / n
        sphere(0.105, (fx, y, z + 0.11), LEAF, (1, 0.9, 0.75))
        sphere(0.052, (fx + random.uniform(-0.04, 0.04), y - 0.07, z + 0.18), random.choice(blooms))


def lantern(x, y, z, m=IRON):
    """Hangs from (x, y, z) on a short arm out of a wall at y + 0.24."""
    bx((0.04, 0.28, 0.04), (x, y + 0.12, z), m)
    bx((0.02, 0.02, 0.1), (x, y, z - 0.06), m, skip="zZ")
    lathe([(0.13, 0), (0.02, 0.1)], (x, y, z - 0.2), m, 4, rot=(0, 0, PI / 4))
    lathe([(0.075, 0), (0.1, 0.2)], (x, y, z - 0.4), FLAME, 4, rot=(0, 0, PI / 4))
    lathe([(0.1, 0), (0.1, 0.03)], (x, y, z - 0.43), m, 4, rot=(0, 0, PI / 4))


def shopdoor(x, y, col, frame=OAK, w=0.92, h=1.68, light=True):
    wood = mat(f"door{col}", col, "wood", scale=3)
    for t in (-1, 1):
        bx((0.12, 0.14, h), (x + t * w / 2, y - 0.06, h / 2), frame, cham=0.015, skip="Yz")
    bx((w + 0.26, 0.17, 0.14), (x, y - 0.07, h + 0.06), frame, cham=0.015, skip="Y")
    for i in range(3):
        k = (w - 0.12) / 3
        bx((k - 0.012, 0.06, h - 0.02), (x + (i - 1) * k, y - 0.03, h / 2), wood, cham=0.01, skip="Yz")
    for z in (0.28, h - 0.62 if light else h - 0.3):
        bx((w - 0.16, 0.03, 0.06), (x, y - 0.07, z), IRON, skip="Y")
    if light:
        win(x, h - 0.33, 0.42, 0.4, (2, 2), frame, y=y - 0.03, sill=False)
    sphere(0.045, (x + w / 2 - 0.17, y - 0.1, h * 0.47), GOLD)
    bx((w + 0.3, 0.4, 0.07), (x, y - 0.2, 0.035), SLAB, cham=0.01, skip="Yz")


def awning(x, y, z, w, out, drop, color, n=9):
    """Striped cloth from the wall line (y, z) down to its scalloped front."""
    stripe, s, sw = mat(f"canvas{color}", color, scale=5), Soup(), w / n
    y1, z1 = y - out, z - drop
    for i in range(n):
        m, a, b = (CREAM if i % 2 else stripe), x - w / 2 + sw * i, x - w / 2 + sw * (i + 1)
        ym, zm = y - out * 0.5, z - drop * 0.5 - 0.035  # a little sag
        s.face([(a, y, z), (b, y, z), (b, ym, zm), (a, ym, zm)], m, (0, -1, 1))
        s.face([(a, ym, zm), (b, ym, zm), (b, y1, z1), (a, y1, z1)], m, (0, -1, 1))
        s.face([(a, y1, z1), (b, y1, z1), (b, y1, z1 - 0.12), (b - sw * 0.2, y1, z1 - 0.2), (a + sw * 0.2, y1, z1 - 0.2), (a, y1, z1 - 0.12)], m, (0, -1, 0))
    for t in (-1, 1):
        s.face([(x + t * w / 2, y, z), (x + t * w / 2, y1, z1), (x + t * w / 2, y, z1)], stripe, (t, 0, 0))
    s.done()
    tube([(x - w / 2 - 0.05, y1 + 0.02, z1 - 0.02), (x + w / 2 + 0.05, y1 + 0.02, z1 - 0.02)], 0.022, OAK, 4)


def trade_sign(x, z, symbol, y=-2.36, wall=-2.0, board="#6e4828", r=0.44, rim=GOLD):
    """A round board on two chains under an iron bracket; symbol() carves on the plane y = 0 round the origin."""
    zt = z + r + 0.14
    for t in (-1, 1):
        bx((0.045, wall - y + 0.04, 0.045), (x + t * 0.3, (wall + y) / 2, zt), IRON)
        tube([(x + t * 0.3, wall, zt - 0.3), (x + t * 0.3, y + 0.08, zt)], 0.018, IRON, 4)
        bx((0.025, 0.025, 0.24), (x + t * 0.3, y, zt - 0.12), IRON, skip="zZ")
    bx((0.86, 0.05, 0.05), (x, y, zt), IRON)
    if board:
        bx((0.02, 0.02, 0.02), (x, y, z), IRON)
        disc(r, 0.07, (x, y + 0.035, z), rim, 16)
        disc(r - 0.05, 0.03, (x, y - 0.035, z), mat(f"board{board}", board, "wood", scale=3), 16)
        with moved((x, y, z), PI):
            disc(r, 0.02, (0, -0.035, 0), rim, 16)
    with moved((x, y - 0.065 if board else y, z)):
        symbol()


def keg(loc, r=0.25, h=0.62, m=STAVE):
    prof = [(r * 0.8, 0), (r, h * 0.35), (r, h * 0.65), (r * 0.8, h)]
    lathe(prof, loc, m, 9)
    for a in (0.16, 0.76):
        lathe([(r * 0.94, a * h), (r * 0.94, (a + 0.09) * h)], loc, IRON, 9)


def chimney(x, y, z0, z1, w=0.55, d=0.55, m=RUBBLE, pots=1):
    bx((w, d, z1 - z0), (x, y, (z0 + z1) / 2), m, skip="z")
    bx((w + 0.14, d + 0.14, 0.12), (x, y, z1 - 0.05), SLAB)
    for i in range(pots):
        lathe([(0.12, 0), (0.09, 0.22), (0.12, 0.27)], (x, y + (i - (pots - 1) / 2) * 0.3, z1), mat("pot", "#b5613f"), 8)


def dormer(x, y, z, w, h, depth, tiles, ridge, wall, trim=OAK, shutter=None):
    """A little gabled window standing out of the front slope; (y, z) is the foot of its face."""
    bx((w, depth, h), (x, y + depth / 2, z + h / 2), wall, skip="zZY")
    gable(depth, w, z + h, w * 0.55, tiles, ridge, over=0.14, ends=(0.14, 0.05), rows=3, seg=0.5, wall=wall, trim=trim, roll=0.05, loc=(x, y + depth / 2, 0), turn=PI / 2)
    for t in (-1, 1):
        beam(x + t * (w / 2 - 0.03), z, x + t * (w / 2 - 0.03), z + h, 0.08, trim, 0.035, y)
    win(x, z + h * 0.55, w * 0.58, h * 0.72, (2, 2), trim, y=y, shutter=shutter)


# ------------------------------------------------------------------ the shops: one frame, six trades

W, F, U, B, G = 5.3, -1.52, -2.0, 2.15, 2.3  # wall width; ground floor front, upper floor front, back; first floor height


def ground_floor(side, wall, trim, door_col, canvas, counter=PLANK, back="#7a5636", footing=SLAB):
    """Hatch with a counter in the middle, the door on one side (side = -1 left), a display bay on the other."""
    hw, deep = 1.3, 0.8
    s = Soup()
    x0, x1, yb = -W / 2, W / 2, F + deep
    # outer walls, and the hatch cut into the front
    s.face([(x0, B, 0), (x1, B, 0), (x1, B, G), (x0, B, G)], wall, (0, 1, 0))
    for x, t in ((x0, -1), (x1, 1)):
        s.face([(x, F, 0), (x, B, 0), (x, B, G), (x, F, G)], wall, (t, 0, 0))
        s.face([(x, F, 0), (t * hw, F, 0), (t * hw, F, G), (x, F, G)], wall, (0, -1, 0))
        s.face([(t * hw, F, 0.9), (t * hw, yb, 0.9), (t * hw, yb, G), (t * hw, F, G)], mat(f"inside{back}", back, "wood", scale=3), (-t, 0, 0))
    inner = mat(f"inside{back}", back, "wood", scale=3)
    s.face([(-hw, yb, 0.9), (hw, yb, 0.9), (hw, yb, G), (-hw, yb, G)], inner, (0, -1, 0))
    s.face([(-hw, F, 0.92), (hw, F, 0.92), (hw, yb, 0.92), (-hw, yb, 0.92)], inner, (0, 0, 1))
    s.done()
    bx((W + 0.14, B - F + 0.14, 0.26), (0, (F + B) / 2, 0.13), footing, cham=0.02, skip="z")
    n = 7
    for i in range(n):
        k = 2 * hw / n
        bx((k - 0.015, 0.08, 0.9), (-hw + k * (i + 0.5), F - 0.1, 0.45), DARKPLANK if i % 2 else STAVE, cham=0.012, skip="Yz")
    box((2 * hw + 0.24, 0.72, 0.09), (0, F - 0.27, 0.93), counter, 0.02, segments=1)
    for t in (-1, 1):
        bx((0.15, 0.2, G - 0.1), (t * (hw + 0.05), F - 0.06, (G - 0.1) / 2), trim, cham=0.02, skip="Yz")
        tube([(t * (hw + 0.05), F - 0.1, G - 0.55), (t * (hw + 0.05), U + 0.08, G - 0.12)], 0.06, trim, 4)
    bx((2 * hw - 0.05, 0.25, 0.05), (0, yb - 0.13, 1.5), PLANK, skip="Y")
    # the overhang: joist ends and the bressummer that carries the upper floor
    bx((W, F - U, 0.06), (0, (F + U) / 2, G + 0.01), trim, skip="Z")
    for i in range(8):
        bx((0.14, F - U + 0.08, 0.15), (-W / 2 + 0.16 + (W - 0.32) * i / 7, (F + U) / 2 - 0.05, G - 0.08), trim, cham=0.015, skip="YZ")
    shopdoor(side * 1.98, F, door_col, trim)
    awning(0, U - 0.03, 2.72, 2.9, 0.44, 0.42, canvas)
    lantern(side * 1.36, U - 0.27, 2.95)


def upper_floor(plaster, trim, H, front=(), sides=(), studs=(-W / 2 + 0.07, -0.9, 0.9, W / 2 - 0.07), y=U, w=W, back_windows=(-1.3, 1.3), side_window=True):
    """Plaster box in a timber frame. front and sides are extra beams (x0, z0, x1, z1) on those walls."""
    s = Soup()
    a, b = -w / 2, w / 2
    s.face([(a, y, G), (b, y, G), (b, y, H), (a, y, H)], plaster, (0, -1, 0))
    s.face([(a, B, G), (b, B, G), (b, B, H), (a, B, H)], plaster, (0, 1, 0))
    for x in (a, b):
        s.face([(x, y, G), (x, B, G), (x, B, H), (x, y, H)], plaster, (x, 0, 0))
    s.done()
    def frame(L, posts, extra):
        for z, k in ((G + 0.07, 0.17), (H - 0.07, 0.15)):
            beam(-L / 2 - 0.05, z, L / 2 + 0.05, z, k, trim, 0.08)
        for x in posts:
            beam(x, G + 0.1, x, H - 0.1, 0.14, trim, 0.06)
        for q in extra:
            beam(*q[:4], q[4] if len(q) > 4 else 0.1, trim, 0.045)
    with moved((0, y, 0)):
        frame(w, studs, front)
    D = B - y
    for t in (-1, 1):
        with moved((t * w / 2, (y + B) / 2, 0), t * PI / 2):
            frame(D, (-D / 2 + 0.07, -0.62, 0.62, D / 2 - 0.07), sides)
            if side_window:
                win(0, (G + H) / 2 + 0.05, 0.62, 0.74, (2, 2), trim)
    with moved((0, B, 0), PI):
        frame(w, (-w / 2 + 0.07, 0, w / 2 - 0.07), ())
        for x in back_windows:
            win(x, (G + H) / 2 + 0.05, 0.62, 0.74, (2, 2), trim)


def cross(x, z, w, h):
    return [(x - w / 2, z - h / 2, x + w / 2, z + h / 2), (x - w / 2, z + h / 2, x + w / 2, z - h / 2)]


def loaf(x, y, z, L=0.34, r=0.09, turn=0.0, col="#c98a42", n=6):
    crust = mat(f"crust{col}", col, scale=14)
    with moved((x, y, z), turn):
        tube([(-L / 2, 0, r * 0.7), (-L / 3, 0, r * 0.9), (0, 0, r), (L / 3, 0, r * 0.9), (L / 2, 0, r * 0.7)], [r * 0.35, r * 0.85, r, r * 0.85, r * 0.35], crust, n)
        for k in (-0.2, 0.05, 0.3):
            bx((0.03, r * 1.1, 0.02), (L * k, 0, r * 1.93), mat("score", "#f0d09a"), rot=(0, 0, 0.5), skip="z")


def basket(x, y, z, r=0.24, h=0.24):
    lathe([(r * 0.75, 0), (r, h), (r * 1.08, h), (r * 1.08, h + 0.04), (r * 0.9, h + 0.04), (r * 0.85, h - 0.06)], (x, y, z), mat("wicker", "#b98a4a", "plank", scale=22), 9)


def pretzel(s=1.0, r=0.055, col="#c47a30"):
    half = [(0.05, 0.02), (0.06, 0.19), (0.19, 0.31), (0.33, 0.22), (0.34, 0.0), (0.2, -0.22), (0, -0.31)]
    left = [(-0.19, -0.27), (-0.06, -0.09)]
    pts = left + half + [(-x, z) for x, z in half[-2::-1]] + [(-x, z) for x, z in left[::-1]]
    q = [pts[0]]
    for a, b in zip(pts, pts[1:]):  # round the corners off
        q += [(a[0] * k + b[0] * (1 - k), a[1] * k + b[1] * (1 - k)) for k in (0.75, 0.25)]
    pts = q + [pts[-1]]
    N = len(pts)
    tube([(x * s, (-0.04 if i < 6 else 0.02 if i > N - 7 else 0) * s, z * s) for i, (x, z) in enumerate(pts)], [r * s * (0.7 if i in (0, N - 1) else 1) for i in range(N)], mat("pretzel", col, scale=9), 5)
    for x, z in ((0.27, -0.13), (-0.27, -0.13), (0.1, -0.29), (-0.12, -0.28), (0.35, 0.1), (-0.35, 0.12), (0.2, 0.31), (-0.2, 0.31)):
        bx((0.035 * s,) * 3, (x * s, -r * s, z * s), WHITE, rot=(0.5, 0.5, 0), skip="Y")


def bakery():
    red, ridge = shades("terra", "#c8593a", "#b94d31", "#d46a45"), mat("terraridge", "#8f3a26", scale=10)
    plaster, H = mat("plasterwarm", "#f3dfb4", scale=9), 3.95
    ground_floor(-1, RUBBLE, OAK, "#a8552a", "#d9822b")
    upper_floor(plaster, OAK, H, studs=(-2.58, -1.35, -0.45, 0.45, 1.35, 2.58), front=[b for x in (-0.9, 0.9) for b in cross(x, 2.63, 0.78, 0.36)] + cross(0, 3.2, 0.78, 1.25),
                sides=cross(-1.33, 3.12, 1.2, 1.3) + cross(1.33, 3.12, 1.2, 1.3))
    with moved((0, U, 0)):
        for x in (-0.9, 0.9):
            win(x, 3.28, 0.66, 0.74, (2, 2), flowers=x > 0)
        win(-1.97, 3.28, 0.6, 0.74, (2, 2))
    gable(W, B - U, H, 1.85, red, ridge, over=0.32, ends=(0.26, 0.26), rows=8, wall=plaster, loc=(0, (U + B) / 2, 0))
    for t in (-1, 1):  # gable studs
        with moved((t * W / 2, (U + B) / 2, 0), t * PI / 2):
            beam(0, H, 0, H + 1.6, 0.13, OAK)
            beam(-1.05, H + 0.75, 1.05, H + 0.75, 0.12, OAK)
    dormer(-0.2, -1.62, 4.25, 1.0, 0.72, 1.3, red, ridge, plaster)

    # the bread oven: a brick breast with a glowing arched mouth, its chimney up through the front slope
    ox = 1.98
    bx((1.24, 0.5, G - 0.14), (ox, F - 0.22, (G - 0.14) / 2), BRICK, skip="YzZ")
    arch = lambda w, h: [(-w, 0), (w, 0)] + [(w * math.cos(a), h + w * math.sin(a)) for a in (PI * i / 8 for i in range(9))]
    slab(arch(0.44, 0.34), 0.07, (ox, F - 0.47, 0.72), SLAB)
    slab(arch(0.33, 0.34), 0.012, (ox, F - 0.54, 0.76), mat("soot", "#2b2020"))
    slab([(-0.3, 0), (0.3, 0), (0.24, 0.18), (0.13, 0.12), (0.05, 0.36), (-0.06, 0.16), (-0.15, 0.27), (-0.22, 0.1)], 0.012, (ox, F - 0.555, 0.77), glow("oven", "#ff9a3c", 1.4))
    bx((1.1, 0.32, 0.08), (ox, F - 0.6, 0.7), SLAB, cham=0.015, skip="Y")
    loaf(ox - 0.2, F - 0.64, 0.74, 0.36, 0.1, 0.2)
    loaf(ox + 0.22, F - 0.62, 0.74, 0.3, 0.09, -0.3, "#dba052")
    chimney(ox + 0.05, -1.0, 3.9, 6.15, 0.86, 0.8, BRICK, 2)
    tube([(1.45, -2.38, 0), (1.32, -2.05, 1.7)], 0.022, PLANK, 4)  # the peel, leaning
    slab([(-0.13, -0.16), (0.13, -0.16), (0.15, 0.12), (0, 0.24), (-0.15, 0.12)], 0.03, (1.32, -2.02, 1.72), PLANK)

    # bread on everything
    for x, c in ((-1.0, "#c98a42"), (-0.62, "#dba052"), (-0.24, "#b87432")):
        loaf(x, F - 0.35, 0.97, 0.42, 0.12, PI / 2 + 0.15, c)
    basket(0.25, F - 0.33, 0.97, 0.22, 0.2)
    for i in range(6):
        sphere(0.095, (0.25 + 0.12 * math.cos(i * 1.05), F - 0.33 + 0.12 * math.sin(i * 1.05), 1.2 + (0.05 if i % 2 else 0)), mat("bun", "#d99a4c", scale=14), (1, 1, 0.7))
    basket(0.82, F - 0.33, 0.97, 0.2, 0.3)
    for i in range(5):
        a = i * 1.26
        tube([(0.82 + 0.07 * math.cos(a), F - 0.33 + 0.07 * math.sin(a), 1.05), (0.82 + 0.17 * math.cos(a), F - 0.33 + 0.17 * math.sin(a), 1.72)], [0.055, 0.045], mat("baguette", "#cf9248", scale=14), 5)
    for i in range(4):
        loaf(-0.9 + i * 0.6, -0.85, 1.54, 0.4, 0.11, 0.1 * (i % 3 - 1), ("#c98a42", "#dba052", "#b87432")[i % 3], 5)
    basket(-1.18, -2.22, 0, 0.27, 0.34)
    for i in range(5):
        a = i * 1.26 + 0.3
        sphere(0.13, (-1.18 + 0.14 * math.cos(a), -2.22 + 0.12 * math.sin(a), 0.4), mat("round", "#b87432", scale=14), (1, 1, 0.75))
    trade_sign(-1.98, 2.36, lambda: pretzel(1.0), board="#4a2d1c")


def tailor():
    plum, ridge = shades("plum", "#7a5078", "#6d466c", "#8a5e86"), mat("plumridge", "#4d304e", scale=10)
    dark, plaster = mat("tdark", "#43302a", "wood", scale=3), mat("plasterrose", "#f4e3d6", scale=9)
    H, rise = 3.85, 2.05
    ground_floor(-1, masonry("tailorstone", "#b9957f", "#a7836f", 1.6, "#8b7466"), dark, "#7c3f74", "#4a78b8")
    lattice = []
    for i in range(6):  # a net of diamonds under the windows and up the gable
        x = -2.5 + i * 0.833
        lattice += [(x, 2.42, x + 0.833, 2.82, 0.075), (x, 2.82, x + 0.833, 2.42, 0.075)]
    upper_floor(plaster, dark, H, studs=(-2.58, -0.9, 0.9, 2.58), front=lattice + [(-2.6, 2.85, 2.6, 2.85)], sides=[(-1.95, 2.45, -0.7, 3.7), (1.95, 2.45, 0.7, 3.7)])
    with moved((0, U, 0)):
        for x in (-1.72, 0, 1.72):
            win(x, 3.3, 0.86 if x == 0 else 0.66, 0.7, (3 if x == 0 else 2, 2), dark)
        s = rise / (W / 2)
        beam(-1.75, H + 0.62, 1.75, H + 0.62, 0.12, dark)
        for i in range(-3, 4):  # gable lattice, each strut stopping at the roof
            for t in (-1, 1):
                x, z = i * 0.6, H + 0.05
                L = min((rise - 0.1 - s * abs(x)) / (1 + s * (1 if x * t > 0 or x == 0 else -1)) if (x * t >= 0) else 1.25, 1.25)
                if L > 0.2:
                    beam(x, z, x + t * L, z + L, 0.075, dark, 0.04)
        win(0, H + 1.0, 0.56, 0.62, (2, 2), dark)
    gable(B - U, W, H, rise, plum, ridge, over=0.26, ends=(0.42, 0.26), rows=8, wall=plaster, trim=dark, loc=(0, (U + B) / 2, 0), turn=PI / 2)
    chimney(1.5, 1.1, 4.0, 6.0, 0.5, 0.5)

    cloths = [mat(f"cloth{c}", c, scale=9) for c in ("#c8405a", "#3f7ac0", "#e0b040", "#4f9a6a", "#8a58b0", "#e88a4a", "#f0e4d0", "#3aa0a0")]
    def bolt(a, b, m, r=0.1):  # cloth on its roller
        a, b = Vector(a), Vector(b)
        tube([a, b], r, m, 8)
        d = (b - a).normalized() * 0.05
        tube([a - d, b + d], r * 0.32, PLANK, 5)
    for i in range(6):  # bolts laid on the counter in a heap, more stacked behind
        x, y, z = [(-0.85, 0, 0), (-0.85, 0.22, 0), (-0.85, 0.11, 0.18), (-0.1, 0, 0), (-0.1, 0.22, 0), (-0.1, 0.11, 0.18)][i]
        bolt((x - 0.3, F - 0.45 + y, 1.08 + z), (x + 0.3, F - 0.45 + y, 1.08 + z), cloths[i])
    for i in range(9):
        bolt((-1.05 + i * 0.26, -0.9, 1.53), (-1.05 + i * 0.26, -0.86, 2.1), cloths[(i * 3 + 1) % 8], 0.11)
    s = Soup()  # a length of cloth spilling over the counter
    for a, b in (((F - 0.05, 0.99), (F - 0.65, 0.99)), ((F - 0.65, 0.99), (F - 0.69, 0.4))):
        s.face([(0.4, a[0], a[1]), (0.95, a[0], a[1]), (0.95, b[0], b[1]), (0.4, b[0], b[1])], cloths[0], (0, -1, 1))
        s.face([(0.62, a[0] - 0.006, a[1] + 0.006), (0.72, a[0] - 0.006, a[1] + 0.006), (0.72, b[0] - 0.006, b[1]), (0.62, b[0] - 0.006, b[1])], GOLD, (0, -1, 1))
    s.done()
    # display bay: rack of tall bolts, and the dress form
    bx((1.05, 0.06, 1.5), (2.0, F - 0.03, 1.1), dark, skip="Y")
    for i in range(5):
        x = 1.6 + i * 0.2
        bolt((x, F - 0.22, 0.2), (x, F - 0.12, 1.65 - 0.12 * (i % 2)), cloths[(i * 3) % 8], 0.095)
    bx((1.1, 0.36, 0.16), (2.0, F - 0.2, 0.1), DARKPLANK, cham=0.015, skip="Yz")
    gown, fx, fy = mat("gown", "#d04a78", scale=9), 1.95, -2.2
    lathe([(0.24, 0), (0.03, 0.05), (0.025, 0.4)], (fx, fy, 0), dark, 7)
    lathe([(0.34, 0.22), (0.3, 0.45), (0.19, 0.75), (0.115, 0.9)], (fx, fy, 0), gown, 10)
    lathe([(0.12, 0.88), (0.125, 0.94)], (fx, fy, 0), GOLD, 10)
    lathe([(0.115, 0.93), (0.17, 1.12), (0.18, 1.22), (0.13, 1.32), (0.05, 1.36), (0.045, 1.44), (0.02, 1.47)], (fx, fy, 0), WHITE, 10)
    lathe([(0.35, 0.21), (0.345, 0.27)], (fx, fy, 0), GOLD, 10)
    for t in (-1, 1):
        sphere(0.09, (fx + t * 0.18, fy, 1.22), gown)

    def scissors():
        for t in (-1, 1):
            slab([(-0.05 * t, -0.1), (0.03 * t, -0.1), (0.17 * t, 0.33), (0.03 * t, 0.14)], 0.035 + 0.012 * t, (0, 0, 0), STEEL)
            tube([(0.0, -0.02, -0.02), (-t * 0.09, -0.02, -0.12)], 0.028, STEEL, 5)
            ring(0.095, 0.03, (-t * 0.14, -0.02, -0.2), GOLD, 9, 5)
        sphere(0.04, (0, -0.05, -0.03), GOLD)
    trade_sign(-1.98, 2.36, scissors, board="#5c2f58")


def ham(x, y, z, s=1.0, m=None, turn=0.0):
    """A cured ham hanging from (x, y, z), tied with string."""
    m = m or mat("ham", "#c8674e", scale=9)
    with moved((x, y, z), turn):
        lathe([(0.02 * s, -0.62 * s), (0.13 * s, -0.56 * s), (0.17 * s, -0.42 * s), (0.13 * s, -0.24 * s), (0.055 * s, -0.12 * s), (0.04 * s, -0.08 * s)], (0, 0, 0), m, 8)
        lathe([(0.03 * s, -0.09 * s), (0.045 * s, -0.02 * s), (0.02 * s, 0)], (0, 0, 0), WHITE, 6)
        lathe([(0.172 * s, -0.44 * s), (0.172 * s, -0.42 * s)], (0, 0, 0), CREAM, 8)


def links(x0, x1, y, z, sag, n, m, r=0.052):
    """A swag of sausages between two hooks."""
    P = lambda t: Vector((x0 + (x1 - x0) * t, y, z - sag * 4 * t * (1 - t)))
    for i in range(n):
        a, b = P(i / n), P((i + 1) / n)
        d = (b - a) * 0.12
        tube([a + d * 0.3, a + d * 1.8, b - d * 1.8, b - d * 0.3], [r * 0.35, r, r, r * 0.35], m, 5)


def butcher():
    slate, ridge = shades("bslate", "#5f6f80", "#54636f", "#6b7b8c"), mat("bslateridge", "#3d4853", scale=10)
    trim, plaster, H = mat("btrim", "#7a3326", "wood", scale=3), mat("plasterwhite", "#f3ecdc", scale=9), 4.05
    ground_floor(1, RUBBLE, trim, "#8a3a2c", "#c23a34")
    fr = []
    for t in (-1, 1):  # chevrons pointing at the middle
        for x in (0.95, 1.75):
            fr += [(t * x, 2.42, t * (x + 0.72), 3.18, 0.1), (t * x, 3.95, t * (x + 0.72), 3.18, 0.1)]
    upper_floor(plaster, trim, H, studs=(-2.58, -0.85, 0.85, 2.58), front=fr, sides=[(-1.95, 2.45, -0.7, 3.9), (1.95, 2.45, 0.7, 3.9)])
    with moved((0, U, 0)):
        win(0, 3.32, 1.3, 0.8, (4, 2), trim, flowers=False, shutter=None)
    cy = (U + B) / 2
    hips((-W / 2 - 0.27, U - 0.42, W / 2 + 0.27, B + 0.27), H - 0.24, (-1.25, cy, 1.25, cy), 5.85, slate, ridge, rows=8, trim=trim)
    for x in (-1.25, 1.25):
        sphere(0.12, (x, cy, 6.02), GOLD)
    dormer(0, -1.72, 4.22, 0.95, 0.62, 1.0, slate, ridge, plaster, trim)
    chimney(-1.75, 0.9, 4.1, 5.95, 0.55, 0.55, BRICK)

    pork, saus, sala = mat("ham", "#c8674e", scale=9), mat("sausage", "#b4503c", scale=12), mat("salami", "#8f3f38", scale=12)
    # display bay: a rail on a boarded wall, everything hung where the street can see it
    x0 = -1.98
    for i in range(5):
        bx((0.215, 0.05, 1.75), (x0 - 0.44 + i * 0.22, F - 0.025, 1.13), WHITE, cham=0.01, skip="Y")
    for t in (-1, 1):
        bx((0.07, 0.62, 0.07), (x0 + t * 0.52, F - 0.3, 2.0), trim)
    tube([(x0 - 0.6, -2.08, 2.0), (x0 + 0.6, -2.08, 2.0)], 0.03, IRON, 5)
    ham(x0 - 0.42, -2.08, 1.98, 1.15)
    ham(x0 + 0.42, -2.08, 1.98, 1.05, mat("smoked", "#a9543c", scale=9))
    links(x0 - 0.3, x0 + 0.3, -2.12, 1.97, 0.42, 6, saus, 0.058)
    links(x0 - 0.18, x0 + 0.18, -2.05, 1.97, 0.8, 7, mat("sausage2", "#cf7a56", scale=12), 0.05)
    tube([(x0 - 0.5, F - 0.12, 1.75), (x0 + 0.5, F - 0.12, 1.75)], 0.025, IRON, 5)
    for i in range(5):
        x = x0 - 0.4 + i * 0.2
        tube([(x, F - 0.13, 1.72), (x, F - 0.13, 1.66), (x, F - 0.13, 1.18), (x, F - 0.13, 1.12)], [0.02, 0.06, 0.06, 0.02], sala, 6)
    # chopping block and cleaver under it
    lathe([(0.27, 0), (0.25, 0.1), (0.27, 0.5)], (x0 - 0.05, -2.18, 0), PLANK, 10)
    bx((0.03, 0.26, 0.15), (x0 + 0.02, -2.2, 0.6), STEEL, rot=(0.25, 0, 0.6))
    tube([(x0 - 0.05, -2.09, 0.68), (x0 - 0.17, -1.92, 0.76)], 0.022, DARKPLANK, 5)
    # on the counter: a big ham on a board, a string of sausages, pies
    bx((0.7, 0.42, 0.05), (-0.75, F - 0.3, 1.0), DARKPLANK, skip="z")
    tube([(-1.02, F - 0.3, 1.17), (-0.92, F - 0.3, 1.2), (-0.72, F - 0.3, 1.21), (-0.55, F - 0.3, 1.15), (-0.45, F - 0.3, 1.12)], [0.1, 0.17, 0.18, 0.09, 0.04], pork, 8)
    disc(0.13, 0.02, (-1.02, F - 0.3, 1.17), mat("hamcut", "#f0b0a0"), 8).rotation_euler = (0, 0, 0)
    tube([(-0.45, F - 0.3, 1.12), (-0.33, F - 0.3, 1.1)], 0.03, WHITE, 5)
    links(-0.15, 0.45, F - 0.42, 1.06, -0.02, 5, saus)
    links(-0.1, 0.5, F - 0.26, 1.06, -0.03, 5, mat("sausage2", "#cf7a56", scale=12))
    for x in (0.72, 1.08):
        lathe([(0.13, 0), (0.16, 0.1), (0.12, 0.15), (0.02, 0.17)], (x, F - 0.32, 0.975), mat("pie", "#d9a050", scale=12), 9)
    for i in range(4):
        ham(-0.9 + i * 0.6, -0.9, 2.2, 0.85, turn=i)

    def pig():
        pink = mat("pig", "#f0a090", scale=8)
        slab([(0.33 * math.cos(a) * (1 if math.cos(a) > 0 else 0.92), 0.2 * math.sin(a) + 0.02) for a in (2 * PI * i / 14 for i in range(14))], 0.045, (0.02, 0, 0), pink)
        disc(0.15, 0.075, (-0.23, 0, 0.05), pink, 10)
        disc(0.065, 0.11, (-0.3, 0, 0.0), mat("snout", "#e0847a"), 8)
        for x in (-0.32, -0.16):
            slab([(x - 0.05, 0.15), (x + 0.05, 0.15), (x - 0.01, 0.27)], 0.09, (0, 0, 0), mat("snout", "#e0847a"))
        for x in (-0.16, -0.04, 0.13, 0.24):
            slab([(x - 0.035, -0.12), (x + 0.035, -0.12), (x + 0.03, -0.29), (x - 0.03, -0.29)], 0.04, (0, 0, 0), pink)
        sphere(0.02, (-0.22, -0.085, 0.1), IRON)
        tube([(0.33, -0.02, 0.08), (0.39, -0.02, 0.13), (0.35, -0.02, 0.18), (0.32, -0.02, 0.13)], 0.014, pink, 4)
    trade_sign(1.98, 2.36, pig, board="#4f6a3e")


def flask(x, y, z, color, s=1.0, kind=0):
    m = mat(f"brew{color[1:]}", color)
    prof = [[(0.05, 0), (0.11, 0.05), (0.11, 0.12), (0.03, 0.21), (0.03, 0.29)], [(0.07, 0), (0.075, 0.2), (0.03, 0.26), (0.03, 0.33)], [(0.12, 0), (0.05, 0.16), (0.03, 0.2), (0.03, 0.3)]][kind]
    lathe([(r * s, h * s) for r, h in prof], (x, y, z), m, 6)
    lathe([(0.036 * s, 0), (0.036 * s, 0.06 * s)], (x, y, z + prof[-1][1] * s), PLANK, 4)


def herbs(x, y, z, m, s=1.0):
    """A bunch hung upside down to dry."""
    lathe([(0.03 * s, -0.5 * s), (0.13 * s, -0.4 * s), (0.11 * s, -0.22 * s), (0.025 * s, -0.08 * s), (0.035 * s, 0)], (x, y, z), m, 5)
    lathe([(0.035 * s, -0.1 * s), (0.035 * s, -0.06 * s)], (x, y, z), CREAM, 5)


def mortar(x, y, z, s, m=None, pestle=True):
    m = m or mat("mortar", "#d8d2c4", scale=9)
    lathe([(0.2 * s, 0), (0.21 * s, 0.05 * s), (0.13 * s, 0.1 * s), (0.25 * s, 0.24 * s), (0.29 * s, 0.44 * s), (0.31 * s, 0.46 * s), (0.31 * s, 0.5 * s), (0.25 * s, 0.5 * s), (0.2 * s, 0.38 * s)], (x, y, z), m, 11)
    lathe([(0.23 * s, 0.42 * s), (0.05 * s, 0.46 * s)], (x, y, z), LEAF, 8)
    if pestle:
        tube([(x + 0.02 * s, y, z + 0.4 * s), (x + 0.22 * s, y - 0.03 * s, z + 0.72 * s), (x + 0.28 * s, y - 0.04 * s, z + 0.84 * s)], [0.07 * s, 0.045 * s, 0.065 * s], m, 7)


def apothecary():
    green, ridge = shades("moss", "#5c8a4e", "#507c44", "#6a985a"), mat("mossridge", "#375a30", scale=10)
    trim, plaster, H = mat("atrim", "#4a4230", "wood", scale=3), mat("plastersage", "#e6e6c8", scale=9), 3.95
    ground_floor(1, RUBBLE, trim, "#3f7a5a", "#5a9a5e")
    fr = []
    for x, t in ((-0.85, 1), (0.85, -1), (0.9, 1), (2.5, -1)):  # curved braces springing from the posts
        pts = [(x, 2.55), (x + t * 0.08, 2.9), (x + t * 0.28, 3.25), (x + t * 0.62, 3.5)]
        fr += [(*p, *q, 0.1) for p, q in zip(pts, pts[1:])]
    upper_floor(plaster, trim, H, studs=(-2.58, -0.9, 0.9, 2.58), front=[], sides=[(-1.95, 3.75, -0.7, 2.45), (1.95, 3.75, 0.7, 2.45)])
    with moved((0, U, 0)):
        win(0.0, 3.25, 1.0, 0.76, (3, 2), trim, flowers=False)
        for t in (-1, 1):
            for p, q in zip([(t * 0.86, 2.45), (t * 0.8, 2.72), (t * 0.62, 2.83)], [(t * 0.8, 2.72), (t * 0.62, 2.83), (0, 2.84)]):
                beam(*p, *q, 0.09, trim, 0.045)
        win(1.74, 3.28, 0.58, 0.7, (2, 2), trim, shutter=mat("ashut", "#3f7a5a", "wood", scale=3))
    gable(W, B - U, H, 1.95, green, ridge, over=0.32, ends=(0.26, 0.26), rows=7, wall=plaster, trim=trim, notch=(-9, -1.45, -1.3 - (U + B) / 2), loc=(0, (U + B) / 2, 0))
    for t in (-1, 1):
        with moved((t * W / 2, (U + B) / 2, 0), t * PI / 2):
            beam(-1.0, H + 0.8, 1.0, H + 0.8, 0.12, trim)
            beam(0, H, 0, H + 1.7, 0.12, trim)
    chimney(1.6, 0.9, 4.2, 6.05, 0.5, 0.5)

    # the corner turret, corbelled out over the display bay
    tx, ty, r = -2.03, -1.72, 0.7
    bx((1.3, 0.8, 0.05), (-2.0, -1.62, H + 0.01), trim, skip="z")
    a0 = PI / 8
    lathe([(0.2, -0.42), (0.5, -0.22), (r + 0.06, 0), (r + 0.06, 0.12)], (tx, ty, G + 0.02), trim, 8, rot=(0, 0, a0))
    lathe([(r, 0), (r, 2.15)], (tx, ty, G + 0.1), plaster, 8, rot=(0, 0, a0))
    for z, k in ((G + 0.95, 0.03), (G + 2.17, 0.06)):
        lathe([(r + k, 0), (r + k, 0.11)], (tx, ty, z - 0.02), trim, 8, rot=(0, 0, a0))
    ap = r * math.cos(PI / 8)
    for i in range(-3, 4):
        with moved((tx, ty, 0), i * PI / 4):
            if -2 <= i <= 1:
                win(0, G + 1.62, 0.38, 0.86, (1, 3), trim, y=-ap, sill=False)
            beam(ap * 0.41, G + 0.1, ap * 0.41, G + 2.15, 0.07, trim, 0.03, -ap)
    cone(r + 0.17, 1.75, (tx, ty, G + 2.24), green, 8, 5, turn=a0)
    tube([(tx, ty, G + 3.9), (tx, ty, G + 4.25)], [0.05, 0.015], GOLD, 5)
    sphere(0.09, (tx, ty, G + 4.05), GOLD)

    brews = ("#a05ad0", "#4a94d8", "#e0506a", "#58b868", "#f0c040", "#3ab0a8")
    for i in range(7):
        flask(-1.05 + i * 0.2 + (0.03 if i % 2 else 0), F - (0.22 if i % 2 else 0.45), 0.975, brews[i % 6], 1.25, i % 3)
    mortar(0.75, F - 0.33, 0.975, 0.8)
    for i in range(7):
        flask(-1.05 + i * 0.35, -0.85, 1.525, brews[(i * 5 + 1) % 6], 1.2, (i + 1) % 3)
    # display bay: shelves of great coloured jars, bunches of herbs hung over them
    bx((1.1, 0.06, 1.75), (tx, F - 0.03, 1.1), trim, skip="Y")
    for z in (0.62, 1.2):
        bx((1.1, 0.4, 0.05), (tx, F - 0.2, z), PLANK, cham=0.01)
    for i in range(4):
        flask(tx - 0.39 + i * 0.26, F - 0.24, 0.645, brews[i], 1.5, (i * 2) % 3)
        flask(tx - 0.39 + i * 0.26, F - 0.24, 1.225, brews[(i + 3) % 6], 1.4, (i * 2 + 1) % 3)
    greens = [mat(f"herb{c}", c, scale=20) for c in ("#6a9a4a", "#9a86c8", "#c8b05a", "#4f8a5a")]
    tube([(tx - 0.62, -2.1, 2.1), (tx + 0.62, -2.1, 2.1)], 0.02, PLANK, 4)
    for i in range(5):
        herbs(tx - 0.5 + i * 0.25, -2.1, 2.1, greens[i % 4], 0.8)
    for i in range(3):
        herbs(-0.8 + i * 0.8, -1.0, 2.25, greens[(i + 1) % 4], 1.0)
    mortar(-1.95, -2.18, 0, 1.05)  # the big one by the door of the bay
    for x, c in ((-1.38, "#9a6ad0"), (1.32, "#f0c040")):  # pots of physic herbs
        lathe([(0.12, 0), (0.17, 0.24), (0.19, 0.24), (0.19, 0.3), (0.13, 0.28)], (x, -2.24, 0), mat("pot", "#b5613f"), 8)
        for j in range(4):
            sphere(0.12, (x + 0.09 * math.cos(j * 1.6), -2.24 + 0.09 * math.sin(j * 1.6), 0.4 + 0.05 * (j % 2)), LEAF)
            sphere(0.045, (x + 0.11 * math.cos(j * 1.6 + 0.6), -2.24 + 0.11 * math.sin(j * 1.6 + 0.6) - 0.04, 0.52), mat(f"bloom{c}", c))

    def sym():
        g = GOLD
        slab([(-0.13, -0.3), (0.13, -0.3), (0.13, -0.25), (0.06, -0.21), (0.17, -0.1), (0.21, 0.08), (0.24, 0.08), (0.24, 0.13), (-0.24, 0.13), (-0.24, 0.08), (-0.21, 0.08), (-0.17, -0.1), (-0.06, -0.21), (-0.13, -0.25)], 0.05, (0, 0, 0), g)
        tube([(0.02, -0.02, 0.12), (0.17, -0.02, 0.33)], [0.03, 0.045], g, 6)
        for t in (-1, 1):
            slab([(0, 0), (t * 0.07, 0.1), (t * 0.05 - 0.08, 0.2), (-0.09, 0.08)], 0.03, (-0.08, 0, 0.12), LEAF)
    trade_sign(1.98, 2.36, sym, board="#2f5540")


def bars(x, y, z, w, h, n=4):
    """An iron grille standing just off a window."""
    for i in range(n):
        bx((0.035, 0.035, h), (x - w / 2 + w * (i + 0.5) / n, y, z), IRON, skip="zZ")
    for k in (-0.28, 0.28):
        bx((w + 0.06, 0.03, 0.045), (x, y - 0.012, z + k * h), IRON)


def jeweller():
    blue, ridge = shades("royal", "#41609f", "#38558f", "#4d6eb0"), mat("royalridge", "#273c68", scale=10)
    trim, plaster, H = mat("jtrim", "#33405c", "wood", scale=3), mat("plasterivory", "#f6efdc", scale=9), 3.95
    ground_floor(-1, ASHLAR, SLAB, "#2f4a86", "#6a3f9a", counter=mat("marble", "#e6e0d6", scale=5))
    for t in (-1, 1):  # dressed corner stones
        for i in range(5):
            k = 0.38 if i % 2 else 0.26
            bx((k, 0.1, 0.32), (t * (W / 2 + 0.03 - k / 2), F - 0.02, 0.45 + i * 0.37), SLAB, cham=0.02, skip="Y")
    fr = [(-2.55, 2.78, 2.55, 2.78, 0.1)]
    upper_floor(plaster, trim, H, studs=(-2.58, -1.29, 1.29, 2.58), front=fr, sides=[(-2, 2.8, 2, 2.8), (-1.3, 2.4, -1.3, 3.85), (1.3, 2.4, 1.3, 3.85)])
    with moved((0, U, 0)):
        for x in (-1.93, -0.55, 0.55, 1.93):
            win(x, 3.32, 0.62, 0.74, (2, 3), trim)
            slab([(0, 0.16), (0.1, 0), (0, -0.16), (-0.1, 0)], 0.05, (x, 0, 2.6), GOLD)
        bx((0.16, 0.1, 1.55), (0, -0.03, 3.13), GOLD, cham=0.03, skip="Y")
    # mansard: steep lower slopes, a flatter cap, dormers between
    e = (-W / 2 - 0.27, U - 0.42, W / 2 + 0.27, B + 0.27)
    k = (-W / 2 + 0.42, U + 0.32, W / 2 - 0.42, B - 0.42)
    cy = (U + B) / 2
    hips(e, H - 0.1, k, 5.2, blue, ridge, rows=5, trim=trim)
    hips((k[0] - 0.1, k[1] - 0.1, k[2] + 0.1, k[3] + 0.1), 5.2, (-1.1, cy, 1.1, cy), 5.95, blue, ridge, rows=4, trim=trim)
    for x in (-1.15, 1.15):
        dormer(x, -2.3, 4.16, 0.85, 0.72, 1.1, blue, ridge, plaster, trim)
    for x in (-1.1, 1.1):
        tube([(x, cy, 5.98), (x, cy, 6.3)], [0.05, 0.02], GOLD, 5)
        sphere(0.09, (x, cy, 6.12), GOLD)
    chimney(1.75, 1.35, 4.5, 6.0, 0.5, 0.5, ASHLAR)

    # display bay: a deep stone window with a grille, the crown jewels lit behind it
    x0 = 1.98
    bx((1.1, 0.34, 1.35), (x0, F - 0.16, 1.32), SLAB, cham=0.03, skip="Y")
    s = Soup()
    s.face([(x0 - 0.42, F - 0.335, 0.82), (x0 + 0.42, F - 0.335, 0.82), (x0 + 0.42, F - 0.335, 1.82), (x0 - 0.42, F - 0.335, 1.82)], WARM, (0, -1, 0))
    s.done()
    velvet = mat("velvet", "#6a2f7a", scale=12)
    bx((0.84, 0.16, 0.1), (x0, F - 0.4, 0.86), velvet, cham=0.02, skip="Y")
    ring(0.21, 0.04, (x0, F - 0.44, 0.98), GOLD, 10, 4, "z")
    for i in range(5):
        a = PI + PI * i / 4
        tube([(x0 + 0.21 * math.cos(a), F - 0.42 + 0.05 * math.sin(a), 0.98), (x0 + 0.27 * math.cos(a), F - 0.42 + 0.06 * math.sin(a), 1.4)], [0.07, 0.015], GOLD, 4)
        sphere(0.045, (x0 + 0.27 * math.cos(a), F - 0.42 + 0.06 * math.sin(a), 1.43), mat("ruby", "#d8304a"))
    bars(x0, F - 0.55, 1.32, 0.94, 1.1, 5)
    bx((1.2, 0.5, 0.09), (x0, F - 0.25, 0.68), SLAB, cham=0.02, skip="Y")
    bx((1.0, 0.3, 0.5), (x0, F - 0.14, 0.4), ASHLAR, skip="YzZ")
    # small barred lights beside the door and round the walls
    for t in (-1, 1):
        with moved((t * W / 2, 0.3, 0), t * PI / 2):
            for x in (-0.9, 0.9):
                win(x, 1.4, 0.5, 0.6, (1, 1), SLAB)
                bars(x, -0.13, 1.4, 0.4, 0.55, 3)

    # the counter: velvet cushions, rings, a necklace on its stand, cups and gems
    gems = [mat(f"gem{c}", c) for c in ("#d8304a", "#3a7ae0", "#38b070", "#e8c040")]
    for i, x in enumerate((-0.95, -0.45, 0.4)):
        bx((0.4, 0.34, 0.09), (x, F - 0.36, 1.02), velvet, cham=0.03, skip="z")
        ring(0.1, 0.028, (x, F - 0.36, 1.17), GOLD, 10, 4)
        sphere(0.055, (x, F - 0.36, 1.3), gems[i], (1, 1, 0.8))
    lathe([(0.14, 0), (0.05, 0.05), (0.06, 0.2), (0.15, 0.34), (0.13, 0.46), (0.05, 0.52), (0.05, 0.62)], (0.95, F - 0.32, 0.975), velvet, 8)
    ring(0.12, 0.022, (0.95, F - 0.42, 1.36), GOLD, 9, 4)
    sphere(0.05, (0.95, F - 0.47, 1.23), gems[1])
    lathe([(0.09, 0), (0.025, 0.06), (0.025, 0.14), (0.1, 0.22), (0.11, 0.34)], (-0.02, F - 0.4, 0.975), GOLD, 8)
    for i in range(6):
        x = -1.0 + i * 0.4
        lathe([(0.09, 0), (0.03, 0.06), (0.03, 0.14), (0.1, 0.24), (0.11, 0.36)], (x, -0.85, 1.525), GOLD if i % 2 else STEEL, 7)
    for i in range(8):
        sphere(0.045, (-1.1 + i * 0.3, F - 0.56, 1.01), gems[i % 4], (1, 1, 0.8))

    def jewel():  # no board: the ring itself hangs there
        ring(0.33, 0.065, (0, 0, -0.05), GOLD, 18, 7)
        lathe([(0.1, 0), (0.14, 0.09)], (0, 0, 0.25), GOLD, 6)
        lathe([(0.04, 0), (0.17, 0.12), (0.17, 0.16), (0.1, 0.24)], (0, 0, 0.31), mat("bigem", "#4aa8f0"), 6)
    trade_sign(-1.98, 2.3, jewel, board=None, r=0.52)


BOOKS = ("#a83a34", "#2f5a8a", "#3f7a4a", "#8a5a2a", "#6a3f7a", "#c8963a", "#2f6a70", "#b86a3a")


def book(x, y, z, w, d, h, turn, i):
    """Lying flat, spine to the street; returns the height it adds."""
    c = mat(f"book{i % 8}", BOOKS[i % 8], scale=9)
    with moved((x, y, z), turn):
        bx((w, d, h), (0, 0, h / 2), c, cham=0.012, skip="z")
        bx((0.03, d * 0.94, h * 0.7), (w / 2 + 0.001, 0.02, h / 2), CREAM, skip="xYzZ")
        for k in (-0.3, 0.3):
            bx((0.025, 0.02, h * 0.9), (w * k, -d / 2, h / 2), GOLD, skip="YzZ")
    return h


def stack(x, y, z, n, s=1.0):
    for i in range(n):
        z += book(x + random.uniform(-0.03, 0.03) * s, y + random.uniform(-0.02, 0.02) * s, z, random.uniform(0.36, 0.46) * s, random.uniform(0.27, 0.32) * s, random.uniform(0.07, 0.11) * s, random.uniform(-0.3, 0.3), random.randrange(8))
    return z


def spines(x0, x1, y, z, h):
    """A shelf of upright books."""
    x = x0
    while x < x1 - 0.05:
        w = random.uniform(0.05, 0.09)
        k = h * random.uniform(0.75, 1)
        c = random.randrange(8)
        bx((w - 0.006, 0.2, k), (x + w / 2, y, z + k / 2), mat(f"book{c}", BOOKS[c], scale=9), skip="Yz")
        x += w


def candle(x, y, z, h=0.24, r=0.045):
    lathe([(r * 2.2, 0), (r * 2.4, 0.03)], (x, y, z), GOLD, 7)
    lathe([(r, 0), (r * 0.92, h)], (x, y, z + 0.03), WHITE, 7)
    lathe([(0.012, 0), (r * 0.8, r * 1.3), (0.008, r * 3.6)], (x, y, z + h + 0.04), FLAME, 6)


def books():
    ochre, ridge = shades("ochre", "#c89a44", "#b98b3a", "#d6aa54"), mat("ochreridge", "#80602a", scale=10)
    trim, plaster, H = mat("ktrim", "#3e2c20", "wood", scale=3), mat("plasterparch", "#ecdcb4", scale=9), 3.8
    ground_floor(1, RUBBLE, trim, "#2f6a70", "#2f6a70")
    studs = [-2.58 + 5.16 * i / 14 for i in range(15)]
    upper_floor(plaster, trim, H, studs=[x for x in studs if not any(abs(x - c) < 0.5 for c in (-1.1, 1.65))], front=[(-2.6, 2.86, 2.6, 2.86, 0.1)], sides=[(x, 2.4, x, 3.7, 0.1) for x in (-1.7, -1.3, -0.95, 0.95, 1.3, 1.7)])
    cy, D = (U + B) / 2, B - U
    # twin gables, the left one broader and taller
    for cx, sp, rise, t, over in ((-0.99, 3.32, 2.15, 1, (0.02, 0.26)), (1.66, 1.98, 1.5, 0, (0.26, 0.02))):
        gable(D, sp, H, rise, ochre, ridge, over=over, ends=(0.42, 0.26), rows=8 if t else 6, wall=plaster, trim=trim, loc=(cx, cy, 0), turn=PI / 2)
        with moved((cx, U, 0)):
            n = 4 if t else 2
            for i in range(-n, n + 1):
                x = i * 0.36
                top = rise * (1 - abs(x) / (sp / 2)) - 0.1
                if top > 0.25 and not (t and abs(i) < 1.5):
                    beam(x, H, x, H + top, 0.09, trim, 0.05)
            if t:
                beam(-0.75, H + 1.12, 0.75, H + 1.12, 0.1, trim)
                win(0, H + 0.58, 0.66, 0.8, (2, 3), trim)
    with moved((0, U, 0)):
        win(-1.1, 3.28, 1.1, 0.74, (4, 2), trim)
        win(1.65, 3.28, 0.8, 0.74, (3, 2), trim)
    chimney(0.55, 1.2, 3.9, 5.95, 0.52, 0.52)

    # display bay: shelves of spines, a candle burning on top, stacks on the pavement
    x0 = -1.98
    bx((1.14, 0.06, 1.8), (x0, F - 0.03, 1.12), trim, skip="Y")
    for z in (0.26, 0.86, 1.42):
        bx((1.14, 0.34, 0.05), (x0, F - 0.18, z), PLANK, cham=0.01)
        spines(x0 - 0.52, x0 + (0.52 if z < 1 else 0.2), F - 0.2, z + 0.025, 0.46 if z < 1.4 else 0.4)
    for t in (-1, 1):
        bx((0.06, 0.36, 1.8), (x0 + t * 0.57, F - 0.19, 1.12), trim, skip="Y")
    candle(x0 + 0.36, F - 0.2, 1.445, 0.2, 0.05)
    z = stack(-2.2, -2.2, 0, 7, 1.15)
    stack(-1.7, -2.22, 0, 5, 1.1)
    stack(-1.25, -2.26, 0, 3, 1.0)
    candle(-2.2, -2.2, z, 0.2, 0.055)
    # counter
    stack(-0.95, F - 0.35, 0.975, 5)
    stack(0.35, F - 0.36, 0.975, 3)
    candle(-0.4, F - 0.4, 0.975, 0.34, 0.06)
    lathe([(0.07, 0), (0.08, 0.06), (0.04, 0.1)], (0.72, F - 0.42, 0.975), mat("ink", "#2f3a5a"), 7)
    tube([(0.72, F - 0.42, 1.05), (0.78, F - 0.4, 1.25), (0.9, F - 0.38, 1.45)], [0.012, 0.045, 0.008], WHITE, 4)
    spines(-1.2, 1.2, -0.86, 1.525, 0.42)
    spines(-1.2, 1.2, -0.86, 1.0, 0.42)

    def openbook():
        slab([(-0.36, -0.22), (0, -0.27), (0.36, -0.22), (0.36, 0.17), (0, 0.12), (-0.36, 0.17)], 0.03, (0, 0, -0.03), mat("book0", BOOKS[0], scale=9))
        for t in (-1, 1):
            slab([(0, -0.23), (t * 0.17, -0.17), (t * 0.32, -0.19), (t * 0.32, 0.17), (t * 0.17, 0.19), (0, 0.13)], 0.06, (0, 0, -0.03), WHITE)
            for i in range(4):
                bx((0.21, 0.012, 0.022), (t * 0.17, -0.064, 0.08 - i * 0.075), mat("ink", "#2f3a5a"), skip="Y")
        candle(0, -0.06, 0.12, 0.09, 0.03)
    trade_sign(1.98, 2.36, openbook, board="#274a50")


# ------------------------------------------------------------------ bank

def bank():
    # walls 7.3 x 5.3; the front steps back behind a four-column portico
    w, y0, b, H = 7.3, -1.75, 2.65, 4.3
    pale, dress = masonry("bankstone", "#cfc6b2", "#bcb29d", 1.1, "#928977", joint=0.055), mat("dressed", "#ded6c4", scale=6)
    lead, ridge = shades("lead", "#54707a", "#4a656f", "#5f7c86"), mat("leadridge", "#35494f", scale=10)
    cy, D = (y0 + b) / 2, b - y0
    bx((w + 0.12, D + 0.12, 0.45), (0, cy, 0.225), SLAB, cham=0.03, skip="z")
    bx((w, D, H), (0, cy, H / 2), pale, skip="zZ")
    bx((w + 0.14, D + 0.14, 0.14), (0, cy, 2.55), dress, cham=0.03)
    bx((w + 0.34, D + 0.34, 0.2), (0, cy, H - 0.02), dress, cham=0.05)
    bx((w + 0.2, D + 0.2, 0.12), (0, cy, H - 0.2), dress)
    for sx in (-1, 1):  # corner stones on all four corners
        for sy, y in ((-1, y0), (1, b)):
            for i in range(9):
                k = i % 2
                bx((0.5 if k else 0.34, 0.34 if k else 0.5, 0.36), (sx * (w / 2 + 0.03 - (0.25 if k else 0.17)), y + sy * 0.03 - sy * (0.17 if k else 0.25), 0.66 + i * 0.4), dress, skip="zZ")
    hips((-w / 2 - 0.26, y0 - 0.3, w / 2 + 0.26, b + 0.26), H + 0.08, (-2.1, cy, 2.1, cy), 6.1, lead, ridge, rows=7, seg=0.8, trim=dress)
    chimney(-2.9, 1.4, 4.6, 6.0, 0.6, 0.6, pale, 1)
    chimney(2.9, 1.4, 4.6, 6.0, 0.6, 0.6, pale, 1)

    # portico: a low floor flush with the street, columns, entablature and pediment
    pw, py = 4.7, -2.55
    bx((pw + 0.3, y0 - py + 0.18, 0.06), (0, (y0 + py) / 2 - 0.02, 0.03), dress, cham=0.0, skip="z")
    for x in (-2.0, -1.02, 1.02, 2.0):
        lathe([(0.27, 0.0), (0.27, 0.12), (0.22, 0.2), (0.2, 0.26), (0.205, 1.2), (0.17, 3.0), (0.2, 3.06), (0.26, 3.2)], (x, py + 0.24, 0.06), dress, 12)
        bx((0.58, 0.58, 0.1), (x, py + 0.24, 3.3), dress)
        bx((0.36, 0.12, 3.2), (x, y0 - 0.05, 1.66), dress, cham=0.02, skip="Y")
    depth = y0 - py + 0.25
    bx((pw, depth, 0.42), (0, y0 - depth / 2 + 0.08, 3.56), dress, skip="Y")
    bx((pw + 0.24, depth + 0.08, 0.12), (0, y0 - depth / 2 + 0.1, 3.82), dress, cham=0.03)
    slab([(-pw / 2, 0), (pw / 2, 0), (0, 1.2)], depth - 0.1, (0, y0 + 0.05, 3.88), pale)
    gable(depth + 1.35, pw, 3.86, 1.25, lead, ridge, over=0.18, ends=(0.1, 0), rows=5, seg=0.8, trim=dress, loc=(0, y0 - depth / 2 + 0.68, 0), turn=PI / 2)
    front = y0 - depth + 0.14
    # the coin
    with moved((0, front, 4.36)):
        disc(0.44, 0.09, (0, 0, 0), GOLD, 20)
        ring(0.38, 0.03, (0, -0.09, 0), GOLD, 20, 5)
        slab([(-0.2, -0.13), (0.2, -0.13), (0.27, 0.13), (0.11, 0.0), (0, 0.19), (-0.11, 0.0), (-0.27, 0.13)], 0.05, (0, -0.085, 0), mat("goldlight", "#f6d47a"))
    for t in (-1, 1):  # smaller coins along the beam
        for x in (0.75, 1.5):
            disc(0.13, 0.05, (t * x, front - 0.02, 3.56), GOLD, 10)

    # the door: iron-bound, studded, in a stone case, with a great lock wheel
    dw, dh = 1.36, 2.2
    for t in (-1, 1):
        bx((0.24, 0.24, dh), (t * (dw / 2 + 0.1), y0 - 0.1, dh / 2), dress, cham=0.03, skip="Yz")
        lantern(t * 1.02, y0 - 0.32, 2.75)
    bx((dw + 0.66, 0.32, 0.28), (0, y0 - 0.13, dh + 0.12), dress, cham=0.03, skip="Y")
    slab([(-0.14, -0.2), (0.14, -0.2), (0.19, 0.2), (-0.19, 0.2)], 0.36, (0, y0, dh + 0.14), GOLD)
    dark = mat("vaultwood", "#5a3524", "wood", scale=3)
    for t in (-1, 1):
        bx((dw / 2 - 0.015, 0.1, dh), (t * dw / 4, y0 - 0.05, dh / 2), dark, cham=0.02, skip="Yz")
        for z in (0.2, 0.75, 1.45, 2.02):
            bx((dw / 2 - 0.06, 0.035, 0.12), (t * dw / 4, y0 - 0.112, z), IRON, cham=0.01, skip="Y")
            for k in (0.12, 0.34, 0.56):
                bx((0.05, 0.03, 0.05), (t * k, y0 - 0.14, z), STEEL, cham=0.015, skip="Y")
        ring(0.09, 0.02, (t * 0.2, y0 - 0.14, 1.12), GOLD, 9, 4)
    # tall barred windows
    def grille(x, z, w1, h1, y=0.0):
        bx((w1 + 0.3, 0.12, h1 + 0.3), (x, y - 0.05, z), dress, cham=0.03, skip="Y")
        win(x, z, w1, h1, (1, 1), IRON, y=y - 0.1, sill=False)
        bars(x, y - 0.24, z, w1, h1, 4)
        bx((w1 + 0.42, 0.26, 0.1), (x, y - 0.12, z - h1 / 2 - 0.18), dress, cham=0.02, skip="Y")
    for t in (-1, 1):
        with moved((0, y0, 0)):
            grille(t * 2.95, 1.55, 0.66, 1.25)
            grille(t * 2.95, 3.35, 0.66, 0.75)
            
        with moved((t * w / 2, cy, 0), t * PI / 2):
            for x in (-1.2, 1.2):
                grille(x, 1.55, 0.7, 1.25)
                grille(x, 3.35, 0.7, 0.75)
    with moved((0, y0, 0)):
        grille(0, 3.0, 0.9, 0.5)
    with moved((0, b, 0), PI):
        for x in (-2.3, 0, 2.3):
            grille(x, 1.55, 0.7, 1.25)
    # a strongbox and sacks of coin, safely in view of the guards
    sack = mat("sack", "#c9ab78", scale=16)
    bx((0.62, 0.4, 0.34), (-1.5, y0 - 0.32, 0.23), dark, skip="z")
    extrude([(-0.2, 0), (0.2, 0), (0.16, 0.12), (0.06, 0.18), (-0.06, 0.18), (-0.16, 0.12)], 0.62, (-1.5, y0 - 0.32, 0.4), dark, rot=(0, 0, PI / 2))
    for x in (-0.2, 0.2):
        bx((0.07, 0.43, 0.36), (-1.5 + x, y0 - 0.32, 0.24), IRON, skip="z")
    bx((0.12, 0.05, 0.14), (-1.5, y0 - 0.53, 0.38), GOLD, skip="Y")
    for x, y, s in ((1.4, y0 - 0.25, 1.0), (1.68, y0 - 0.34, 0.8)):
        lathe([(0.15 * s, 0), (0.21 * s, 0.1 * s), (0.18 * s, 0.28 * s), (0.06 * s, 0.38 * s), (0.1 * s, 0.46 * s)], (x, y, 0.06), sack, 8)
        disc(0.07 * s, 0.03, (x, y - 0.19 * s, 0.06 + 0.18 * s), GOLD, 7)


# ------------------------------------------------------------------ inn

def stag(s=1.0):
    """Stag's head, face on, with a crown between the antlers; carved on the plane y = 0."""
    hide, dark, horn = mat("stag", "#a8683a", scale=9), mat("stagdark", "#6e4024", scale=9), mat("antler", "#f0dfb6", scale=9)
    p = lambda pts: [(x * s, z * s) for x, z in pts]
    slab(p([(-0.13, -0.42), (0.13, -0.42), (0.2, -0.14), (0.12, 0.02), (-0.12, 0.02), (-0.2, -0.14)]), 0.07 * s, (0, 0, 0), dark)  # neck
    slab(p([(-0.05, -0.33), (0.05, -0.33), (0.085, -0.24), (0.14, 0.04), (0.1, 0.17), (-0.1, 0.17), (-0.14, 0.04), (-0.085, -0.24)]), 0.15 * s, (0, 0, 0), hide)
    slab(p([(-0.045, -0.32), (0.045, -0.32), (0.05, -0.25), (-0.05, -0.25)]), 0.175 * s, (0, 0, 0), dark)
    for t in (-1, 1):
        slab(p([(t * 0.1, 0.12), (t * 0.27, 0.15), (t * 0.3, 0.08), (t * 0.13, 0.03)]), 0.07 * s, (0, 0, 0), hide)
        sphere(0.024 * s, (t * 0.08 * s, -0.15 * s, 0.0), IRON)
        q = lambda pts, r: tube([(t * x * s, -0.06 * s, z * s) for x, z in pts], [k * s for k in r], horn, 5)
        q([(0.07, 0.15), (0.2, 0.27), (0.34, 0.36), (0.4, 0.52), (0.35, 0.68)], (0.034, 0.032, 0.03, 0.024, 0.008))
        q([(0.2, 0.27), (0.22, 0.42), (0.19, 0.52)], (0.026, 0.02, 0.006))
        q([(0.33, 0.35), (0.46, 0.37), (0.53, 0.46)], (0.025, 0.02, 0.006))
        q([(0.39, 0.5), (0.49, 0.56), (0.52, 0.65)], (0.022, 0.016, 0.006))
    slab(p([(-0.13, 0.17), (0.13, 0.17), (0.17, 0.36), (0.08, 0.27), (0, 0.41), (-0.08, 0.27), (-0.17, 0.36)]), 0.12 * s, (0, 0, 0), GOLD)
    slab(p([(-0.135, 0.17), (0.135, 0.17), (0.14, 0.215), (-0.14, 0.215)]), 0.14 * s, (0, 0, 0), GOLD)
    for x, z in ((-0.17, 0.37), (0, 0.42), (0.17, 0.37)):
        sphere(0.028 * s, (x * s, -0.06 * s, z * s), mat("ruby", "#d8304a"))


def inn():
    w, b = 8.3, 2.65
    Z1, Z2, H = 2.25, 3.95, 5.5          # first floor, second floor, eaves
    f0, f1, f2 = -1.75, -2.1, -2.32      # each storey steps out over the one below
    wine, ridge = shades("wine", "#8a3b3f", "#7c3337", "#9a474a"), mat("wineridge", "#552326", scale=10)
    trim, plaster = mat("itrim", "#4a2f1e", "wood", scale=3), mat("plasterinn", "#f2e2bd", scale=9)
    shut = mat("ishut", "#35614a", "wood", scale=3)

    bx((w + 0.14, b - f0 + 0.14, 0.3), (0, (f0 + b) / 2, 0.15), SLAB, cham=0.02, skip="z")
    bx((w, b - f0, Z1), (0, (f0 + b) / 2, Z1 / 2), RUBBLE, skip="zZ")
    for sx in (-1, 1):
        for i in range(5):
            k = 0.42 if i % 2 else 0.28
            bx((k, 0.1, 0.34), (sx * (w / 2 + 0.03 - k / 2), f0 - 0.02, 0.48 + i * 0.36), SLAB, cham=0.02, skip="Y")

    def storey(y, z0, z1, posts, side_posts):
        D, yc = b - y, (y + b) / 2
        bx((w, D, z1 - z0), (0, yc, (z0 + z1) / 2), plaster, skip="Z")
        for a, L, xs in ((0, w, posts), (PI, w, (-2.8, 0, 2.8)), (PI / 2, D, side_posts), (-PI / 2, D, side_posts)):
            r = D / 2 if a in (0, PI) else w / 2
            with moved((r * math.sin(a), yc - r * math.cos(a), 0), a):
                for z, k in ((z0 + 0.06, 0.18), (z1 - 0.06, 0.14)):
                    beam(-L / 2 - 0.05, z, L / 2 + 0.05, z, k, trim, 0.08)
                for x in (-L / 2 + 0.07, *xs, L / 2 - 0.07):
                    beam(x, z0 + 0.1, x, z1 - 0.1, 0.14, trim, 0.06)
    storey(f1, Z1, Z2, (-2.75, -1.35, 1.35, 2.75), (-1.1, 0, 1.1))
    storey(f2, Z2, H, (-2.75, -1.35, 1.35, 2.75), (-1.1, 0, 1.1))
    for i in range(12):  # joist ends under both overhangs
        x = -w / 2 + 0.17 + (w - 0.34) * i / 11
        bx((0.14, f0 - f1 + 0.1, 0.15), (x, (f0 + f1) / 2 - 0.05, Z1 - 0.08), trim, cham=0.015, skip="YZ")
        bx((0.13, f1 - f2 + 0.1, 0.12), (x, (f1 + f2) / 2 - 0.05, Z2 - 0.06), trim, cham=0.015, skip="YZ")
    with moved((0, f1, 0)):
        for t in (-1, 1):
            win(t * 3.4, 3.15, 0.66, 0.82, (2, 3), trim, flowers=True)
            win(t * 2.05, 3.15, 0.7, 0.82, (2, 3), trim, flowers=True)
    with moved((0, f2, 0)):
        for t in (-1, 1):
            win(t * 2.05, 4.82, 0.7, 0.72, (2, 2), trim)
            win(t * 3.4, 4.82, 0.66, 0.72, (2, 2), trim)
            for x in (2.05, 3.42):  # crossed panels under the top windows
                beam(t * (x - 0.55), 4.12, t * (x + 0.55), 4.4, 0.08, trim, 0.04)
                beam(t * (x - 0.55), 4.4, t * (x + 0.55), 4.12, 0.08, trim, 0.04)
    for t in (-1, 1):
        with moved((t * w / 2, 0.2, 0), t * PI / 2):
            for x in (-1.25, 0.55 if t > 0 else -0.05, ):
                win(x if t < 0 else -x, 1.35, 0.66, 0.8, (2, 2), trim)
            for x in (-1.3, 0.8) if t < 0 else (-0.8, 1.3):
                win(x - 0.0, 3.15, 0.6, 0.76, (2, 2), trim)
                win(x - 0.0, 4.78, 0.6, 0.7, (2, 2), trim)
    with moved((0, b, 0), PI):
        for x in (-1.4, 1.4):
            for z in (1.35, 3.15, 4.78):
                win(x, z, 0.66, 0.74, (2, 2), trim)

    # main roof along the street
    yc, D = (f2 + b) / 2, b - f2
    rise = 2.0
    gable(w, D, H, rise, wine, ridge, over=(0.4, 0.28), ends=(0.24, 0.24), rows=8, seg=0.8, wall=plaster, trim=trim, notch=(-1.4, 1.4, -2.25), loc=(0, yc, 0))
    for t in (-1, 1):
        with moved((t * w / 2, yc, 0), t * PI / 2):
            beam(-1.2, H + 0.95, 1.2, H + 0.95, 0.13, trim)
            beam(0, H, 0, H + 1.8, 0.13, trim)
            for k in (-1, 1):
                beam(k * 1.9, H + 0.1, k * 0.85, H + 0.9, 0.1, trim)
        dormer(t * 2.75, -1.85, 5.85, 0.95, 0.66, 1.3, wine, ridge, plaster, trim)
        chimney(t * 3.3, 1.1, 6.0, 7.75, 0.62, 0.62, RUBBLE, 2)

    # the middle: door, balcony over it, the stag in its own gable above
    gw = 2.7
    bx((gw, 0.5, H - Z2 + 0.35), (0, f2 + 0.2, (Z2 + H + 0.35) / 2), plaster, skip="Yz")
    gy, gz = f2 - 0.05, H + 0.35
    gable(2.6, gw, gz, 1.62, wine, ridge, over=0.24, ends=(0.2, 0), rows=6, seg=0.62, wall=plaster, trim=trim, loc=(0, gy + 1.3, 0), turn=PI / 2)
    with moved((0, gy, 0)):
        for t in (-1, 1):
            beam(t * (gw / 2 - 0.07), Z2, t * (gw / 2 - 0.07), gz, 0.15, trim, 0.06)
            beam(t * 1.2, gz + 0.02, t * 0.62, gz + 0.72, 0.1, trim, 0.05)
        beam(-gw / 2, gz, gw / 2, gz, 0.15, trim, 0.08)
        disc(0.62, 0.05, (0, 0.0, gz - 0.62), GOLD, 20)
        disc(0.57, 0.03, (0, -0.05, gz - 0.62), mat("stagboard", "#24483a", scale=6), 20)
        with moved((0, -0.075, gz - 0.7)):
            stag(0.92)
        win(0, gz + 0.55, 0.6, 0.62, (2, 2), trim)
    # balcony and its glazed doors
    zb = 2.42
    bx((3.0, 0.62, 0.1), (0, f1 - 0.2, zb), PLANK, cham=0.015)
    bx((3.06, 0.08, 0.16), (0, f1 - 0.5, zb - 0.01), trim, cham=0.015)
    for i in range(11):
        x = -1.42 + 0.284 * i
        bx((0.05, 0.05, 0.56), (x, f1 - 0.48, zb + 0.32), trim, skip="zZ")
    for z in (0.62,):
        bx((3.0, 0.09, 0.07), (0, f1 - 0.48, zb + z), trim, cham=0.01)
        for t in (-1, 1):
            bx((0.07, 0.5, 0.07), (t * 1.46, f1 - 0.24, zb + z), trim)
    for t in (-1, 1):
        bx((0.11, 0.11, 0.76), (t * 1.45, f1 - 0.47, zb + 0.36), trim, skip="z")
        sphere(0.085, (t * 1.45, f1 - 0.47, zb + 0.8), GOLD)
        planter(t * 0.8, f1 - 0.44, zb + 0.72, 0.85)
        win(t * 0.36, 3.12, 0.64, 1.26, (2, 4), trim, y=f1, sill=False)
    # hall door, flush with the street, posts and lanterns either side
    shopdoor(0, f0, "#7a2f2c", trim, 1.2, 1.78)
    for t in (-1, 1):
        bx((0.18, 0.18, zb), (t * 1.42, f1 - 0.36, zb / 2), trim, cham=0.02, skip="zZ")
        tube([(t * 1.42, f1 - 0.36, 1.75), (t * 0.95, f1 - 0.36, zb - 0.06)], 0.055, trim, 4)
        lantern(t * 0.92, f0 - 0.3, 1.95)
        lantern(t * 2.72, f1 - 0.28, 3.72)
        for x in (2.1, 3.3):  # taproom windows
            win(t * x, 1.32, 0.95, 0.95, (3, 3), trim, y=f0, shutter=None)
    # barrels, a bench
    for x, y, z in ((2.55, -2.28, 0), (3.05, -2.3, 0), (3.55, -2.28, 0)):
        keg((x, y, z), 0.25, 0.62)
    with moved((2.8, -2.28, 0.86)):
        first = len(PARTS)
        keg((0, 0, -0.29), 0.23, 0.58)
        bpy.context.view_layer.update()
        for o in PARTS[first:]:
            o.matrix_world = Matrix.Rotation(PI / 2, 4, "X") @ o.matrix_world
    bx((1.5, 0.3, 0.07), (-2.75, -2.28, 0.44), PLANK, cham=0.012)
    for x in (-3.35, -2.15):
        bx((0.08, 0.26, 0.41), (x, -2.28, 0.2), trim, skip="zZ")
    for x in (-3.0, -2.6):
        lathe([(0.06, 0), (0.065, 0.15)], (x, -2.28, 0.475), PLANK, 7)
        lathe([(0.06, 0), (0.07, 0.03), (0.03, 0.06)], (x, -2.28, 0.62), WHITE, 7)


# ------------------------------------------------------------------ cathedral

def ogive(w, h, n=4):
    """Pointed arch outline, foot at z = 0, from the right foot over the point to the left foot."""
    rise = w * math.sqrt(3) / 2
    right = [(w / 2, 0)] + [(w * math.cos(a) - w / 2, h - rise + w * math.sin(a)) for a in (PI / 3 * i / n for i in range(n + 1))]
    return right + [(-x, z) for x, z in right[-2::-1]]


def moulding(w, h, t, d, m, y=0.0, n=4):
    """A pointed frame of thickness t standing d out of the wall round an opening w x h."""
    a, b = ogive(w, h, n), ogive(w + 2 * t, h + t * 1.6, n)
    s = Soup()
    for (p, q), (P, Q) in zip(zip(a, a[1:]), zip(b, b[1:])):
        mid = Vector(((P[0] + Q[0]) / 2, 0, (P[1] + Q[1]) / 2 - h * 0.45))
        s.face([(p[0], y - d, p[1]), (q[0], y - d, q[1]), (Q[0], y - d, Q[1]), (P[0], y - d, P[1])], m, (0, -1, 0))
        s.face([(P[0], y - d, P[1]), (Q[0], y - d, Q[1]), (Q[0], y, Q[1]), (P[0], y, P[1])], m, mid)
        s.face([(p[0], y - d, p[1]), (q[0], y - d, q[1]), (q[0], y, q[1]), (p[0], y, p[1])], m, -mid)
    return s.done()


JEWELS = ("#3d6fc4", "#c4414c", "#e8b04a", "#4b9a6b", "#7d58b0", "#5aa7cf")


def stained(w, h, m, rows=5, cols=2, y=0.0, t=0.1, d=0.14, sill=True):
    """A lit lancet: coloured lights in a grid, stone frame and mullion. Foot at z = 0 on the plane y."""
    glass = [glow(f"jewel{i}", c, 0.5) for i, c in enumerate(JEWELS)]
    rise = w * math.sqrt(3) / 2
    half = lambda z: w / 2 if z <= h - rise else max(0.0, math.sqrt(max(0, w * w - (z - h + rise) ** 2)) - w / 2)
    s, back = Soup(), Soup()
    back.face([(x * 1.02, y - 0.02, z) for x, z in ogive(w, h, 4)], IRON, (0, -1, 0))
    back.done()
    zs = [0.03 + (h - 0.06) * i / rows for i in range(rows + 1)]
    for i, (z0, z1) in enumerate(zip(zs, zs[1:])):
        for c in range(cols):
            u0, u1 = -1 + 2 * c / cols, -1 + 2 * (c + 1) / cols
            k = [(half(z) * u * 0.95, y - 0.035, z) for z, u in ((z0 + 0.02, u0), (z0 + 0.02, u1), (z1 - 0.02, u1), (z1 - 0.02, u0))]
            k = [(x + (0.02 if j in (0, 3) else -0.02), a, z) for j, (x, a, z) in enumerate(k)]
            if abs(k[3][0] - k[2][0]) < 0.05:
                k = [k[0], k[1], (0, k[2][1], z1)]
            s.face(k, glass[(0, 1, 2, 5, 4, 0, 1, 3)[(i * 2 + c * 3) % 8]], (0, -1, 0))
    s.done()
    moulding(w, h, t, d, m, y)
    if sill:
        bx((w + 2 * t + 0.12, d + 0.1, 0.1), (0, y - (d + 0.1) / 2, -0.04), m, cham=0.02, skip="Y")


def pinnacle(x, y, z, s, m, h=1.0):
    bx((0.34 * s, 0.34 * s, 0.4 * s), (x, y, z + 0.2 * s), m, skip="z")
    lathe([(0.3 * s, 0), (0.3 * s, 0.06 * s), (0.02 * s, h * s)], (x, y, z + 0.4 * s), m, 4, rot=(0, 0, PI / 4))


def goldcross(x, y, z, s):
    bx((0.09 * s, 0.09 * s, 1.0 * s), (x, y, z + 0.5 * s), GOLD, skip="z")
    bx((0.56 * s, 0.12 * s, 0.09 * s), (x, y, z + 0.66 * s), GOLD)
    ring(0.16 * s, 0.03 * s, (x, y, z + 0.66 * s), GOLD, 10, 4)


def cathedral():
    stone = masonry("cstone", "#dcd4c3", "#c6bca6", 0.95, "#9a917f", joint=0.075)
    dress = mat("cdress", "#e8e1d1", scale=5)
    slate, ridge = shades("cslate", "#55647a", "#4b5a6e", "#617188"), mat("cslateridge", "#36414f", scale=10)
    curved = masonry("cstonebend", "#dcd4c3", "#c6bca6", 0.95, "#9a917f", bend=(0, 6.55, 3.0), joint=0.075)
    front, NW, H, rise = -9.2, 3.0, 6.4, 4.0       # nave: half width, eave height, roof rise
    AW, AH = 4.7, 3.1                               # aisle wall and eave
    ty, tr0, tr1 = 4.0, 2.3, 5.7                    # transept centre and its walls
    apse = 6.55

    # nave
    bx((2 * NW, apse - front, H), (0, (front + apse) / 2, H / 2), stone, skip="zZY")
    for t in (-1, 1):
        bx((0.14, apse - front - 3, 0.16), (t * (NW + 0.05), (front + apse) / 2 + 1.5, H - 0.12), dress)
    shin = dict(rows=12, seg=1.15, trim=dress)
    k = rise / NW
    top = H + rise + 0.08
    for t in (-1, 1):
        e = t * (NW + 0.28)
        shingles((0, front + 0.05, top), (0, apse, top), (e, front + 0.05, top - k * (NW + 0.28)), (e, apse, top - k * (NW + 0.28)), slate, **shin)
    tube([(0, front + 0.05, top + 0.05), (0, apse, top + 0.05)], 0.1, ridge, 6)
    for i in range(16):  # ridge cresting
        y = front + 1.0 + i * 0.93
        slab([(-0.09, 0), (0.09, 0), (0, 0.3)], 0.05, (0, y, top + 0.1), GOLD) if abs(y - ty) > 0.8 else None
    # aisles
    for t in (-1, 1):
        y0, y1 = -6.6, tr0
        bx((AW - NW, y1 - y0, AH), (t * (AW + NW) / 2, (y0 + y1) / 2, AH / 2), stone, skip="zZ")
        bx((AW - NW + 0.1, y1 - y0, 0.4), (t * (AW + NW + 0.1) / 2, (y0 + y1) / 2, 0.2), dress, skip="zy")
        shingles((t * NW, y0, 4.35), (t * NW, y1, 4.35), (t * (AW + 0.22), y0, AH - 0.1), (t * (AW + 0.22), y1, AH - 0.1), slate, rows=4, seg=0.95, trim=dress)
        n = 4
        pitch = (y1 - y0 - 0.3) / n
        for i in range(n):
            yc = y0 + 0.3 + pitch * (i + 0.5)
            with moved((t * AW, yc, 0.85), t * PI / 2):
                stained(0.86, 1.95, dress, 6)
            with moved((t * NW, yc, 4.62), t * PI / 2):
                stained(0.86, 1.5, dress, 4, sill=False)
        # flying buttresses: a stepped pier outside the aisle, an arch over its roof to the nave wall
        for i in range(n):
            yb = y0 + 0.3 + pitch * i if i else y0 + 0.42
            bx((0.86, 0.5, 2.2), (t * (5.65 - 0.43), yb, 1.1), stone, skip="zZ")
            bx((0.94, 0.58, 0.12), (t * (5.65 - 0.43), yb, 2.2), dress)
            bx((0.62, 0.44, 2.4), (t * (5.65 - 0.4), yb, 3.4), stone, skip="zZ")
            bx((0.72, 0.54, 0.12), (t * (5.65 - 0.4), yb, 4.6), dress)
            pinnacle(t * 5.25, yb, 4.64, 1.15, dress, 0.9)
            arc = [(5.0, 3.55), (4.7, 4.15), (4.2, 4.65), (3.6, 4.98), (NW - 0.05, 5.1)]
            extrude([(t * x, z) for x, z in arc + [(NW - 0.05, 5.85), (5.0, 4.5)]], 0.3, (0, yb, 0), stone)
            beam_len = math.hypot(2.05, 1.35)
            bx((beam_len, 0.42, 0.1), (t * 3.98, yb, 5.2), dress, rot=(0, t * math.atan2(1.35, 2.05), 0))

    # transept
    TX, TH, trise = 5.35, 6.0, 3.0
    bx((2 * TX, tr1 - tr0, TH), (0, ty, TH / 2), stone, skip="zZ")
    bx((2 * TX + 0.14, tr1 - tr0 + 0.14, 0.45), (0, ty, 0.225), dress, skip="z")
    gable(2 * TX, tr1 - tr0, TH, trise, slate, ridge, over=0.22, ends=(0.14, 0.14), rows=9, seg=0.95, wall=stone, trim=dress, loc=(0, ty, 0))
    for t in (-1, 1):
        with moved((t * TX, ty, 0), t * PI / 2):
            with moved((0, 0, 1.9)):
                stained(1.7, 4.3, dress, 9, 4, t=0.14, d=0.18)
                bx((0.09, 0.1, 2.75), (0, -0.07, 1.4), dress, skip="Y")
            disc(0.36, 0.1, (0, 0, 7.15), dress, 12)
            disc(0.26, 0.012, (0, -0.105, 7.15), glow("jewel2", JEWELS[2], 0.5), 10)
            for x in (-1.5, 1.5):
                bx((0.46, 0.3, 4.6), (x, -0.1, 2.3), stone, skip="zZY")
                bx((0.54, 0.4, 0.14), (x, -0.1, 4.6), dress)
                pinnacle(x, 0.05, 6.0, 1.1, dress)
            bx((3.4, 0.14, 0.14), (0, -0.05, 6.55), dress, skip="Y")
        goldcross(t * (TX + 0.1), ty, 9.15, 0.8)
    # crossing spirelet
    lathe([(0.62, 0), (0.62, 1.15)], (0, ty, 9.7), dress, 8, rot=(0, 0, PI / 8))
    for i in range(8):
        with moved((0, ty, 10.25), i * PI / 4):
            slab(ogive(0.24, 0.5, 2), 0.01, (0, -0.578, -0.02), WARM)
    cone(0.76, 1.75, (0, ty, 10.85), slate, 8, 5, turn=PI / 8)
    goldcross(0, ty, 12.55, 0.7)

    # apse: five-sided, with its own half cone of slate
    P = [(NW * math.cos(a), apse + NW * math.sin(a)) for a in (PI * i / 5 for i in range(6))]
    s = Soup()
    for p, q in zip(P, P[1:]):
        n = (p[0] + q[0], p[1] + q[1] - 2 * apse, 0)
        s.face([(*p, 0), (*q, 0), (*q, H), (*p, H)], curved, n)
        nn = Vector(n).normalized()
        a, c = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), math.atan2(nn.x, -nn.y)
        E = [(x * 1.1, apse + (y - apse) * 1.1, H - 0.3) for x, y in (p, q)]
        shingles((0, apse, top), (0, apse, top), E[0], E[1], slate, rows=11, seg=0.8, trim=dress)
        with moved((*a, 1.5), c):
            stained(0.92, 3.7, dress, 8)
        with moved((*a, 0), c):
            L = math.hypot(p[0] - q[0], p[1] - q[1])
            bx((L + 0.1, 0.16, 0.45), (0, -0.02, 0.225), dress, skip="Yz")
            bx((L + 0.08, 0.14, 0.16), (0, -0.02, H - 0.12), dress, skip="Y")
    s.done()
    for x, y in P[1:-1]:
        with moved((x, y, 0), math.atan2(x, -(y - apse))):
            bx((0.4, 0.42, 4.3), (0, -0.0, 2.15), dress, skip="zZY")
            bx((0.48, 0.5, 0.12), (0, 0.0, 4.3), dress)
            bx((0.3, 0.26, 1.6), (0, 0.03, 5.1), dress, skip="zZY")
            pinnacle(0, 0.02, 5.85, 0.9, dress, 0.8)

    # west front between the towers
    with moved((0, front, 0)):
        slab([(-NW, H), (NW, H), (0, H + rise + 0.1)], 0.1, (0, 0.1, 0), stone)
        for t in (-1, 1):  # coping up the gable
            beam(t * 2.75, H + 0.45, 0, H + rise + 0.32, 0.26, dress, 0.5, 0.25)
        for z in (5.0, 8.45):
            bx((4.9 if z < 6 else 2.6, 0.2, 0.16), (0, -0.05, z), dress, cham=0.03, skip="Y")
        # rose window: rings of coloured lights in stone tracery
        glass = [glow(f"jewel{i}", c, 0.5) for i, c in enumerate(JEWELS)]
        R, zc = 1.36, 6.72
        disc(R + 0.2, 0.16, (0, 0, zc), dress, 28)
        disc(R, 0.02, (0, -0.15, zc), IRON, 28)
        s = Soup()
        at = lambda r, a: (r * math.sin(a), -0.185, zc + r * math.cos(a))
        for i in range(12):
            a0, a1, am = 2 * PI * (i + 0.07) / 12, 2 * PI * (i + 0.93) / 12, 2 * PI * (i + 0.5) / 12
            s.face([at(0.4, a0 + 0.03), at(0.92, a0), at(0.99, am), at(0.92, a1), at(0.4, a1 - 0.03)], glass[(0, 1, 4)[i % 3]], (0, -1, 0))
            s.face([at(1.02, am), at(1.3, a0 + 0.12), at(1.32, am), at(1.3, a1 - 0.12)], glass[2], (0, -1, 0))
            s.face([at(1.0, a0 + 0.02), at(1.3, a0 - 0.06), at(1.3, a0 + 0.1)], glass[3 if i % 2 else 5], (0, -1, 0))
        s.face([at(0.3, 2 * PI * i / 12) for i in range(12)], glass[2], (0, -1, 0))
        s.done()
        ring(0.35, 0.045, (0, -0.18, zc), dress, 14, 4)
        ring(R + 0.02, 0.09, (0, -0.17, zc), dress, 24, 5)
        for i in range(12):
            a = 2 * PI * i / 12
            tube([(0.35 * math.sin(a), -0.19, zc + 0.35 * math.cos(a)), (1.34 * math.sin(a), -0.19, zc + 1.34 * math.cos(a))], 0.032, dress, 4)
        with moved((0, 0, 8.72)):
            stained(0.42, 0.95, dress, 3, 1, t=0.08, sill=False)
        # the portal: arches stepping in to a pair of iron-bound doors, level with the street
        for i in range(4):
            moulding(2.0 + 0.3 * i, 3.1 + 0.26 * i, 0.16, 0.12 + 0.105 * i, dress if i % 2 == 0 else stone, 0.0, 6)
        s = Soup()
        wood = mat("cdoor", "#7a4728", "wood", scale=3)
        s.face([(x, -0.03, z) for x, z in ogive(2.0, 3.1, 6)], wood, (0, -1, 0))
        s.done()
        for t in (-1, 1):
            for j in range(4):
                bx((0.012, 0.02, 2.2), (t * (0.2 + 0.24 * j), -0.035, 1.1), mat("cdoordark", "#4a2a18"), skip="YzZ")
            for z in (0.45, 1.1, 1.75):
                bx((0.84, 0.04, 0.1), (t * 0.5, -0.05, z), IRON, cham=0.01, skip="Y")
                slab([(0, 0.1), (0.1, 0), (0, -0.1), (-0.1, 0)], 0.05, (t * 0.12, -0.05, z), IRON)
            ring(0.1, 0.022, (t * 0.2, -0.1, 1.38), GOLD, 10, 4)
        bx((0.07, 0.06, 3.0), (0, -0.05, 1.5), mat("cdoordark", "#4a2a18"), skip="Yz")
        # steep gablet over it, with a gold sun, and a statue niche each side
        slab([(-1.72, 3.05), (-1.42, 3.05), (0, 4.98), (1.42, 3.05), (1.72, 3.05), (0, 5.45)], 0.42, (0, 0, 0), dress)
        disc(0.2, 0.44, (0, 0, 4.42), GOLD, 12)
        goldcross(0, 0.0, 10.75, 0.95)
        for t in (-1, 1):
            pinnacle(t * 1.85, -0.2, 2.95, 1.0, dress, 1.0)
            bx((0.38, 0.42, 2.95), (t * 1.85, -0.2, 1.48), dress, cham=0.04, skip="Yz")

    # the two towers
    TW, tf = 3.1, -9.5
    for t in (-1, 1):
        cx, cy = t * 4.0, tf + TW / 2
        Z = 9.0
        bx((TW, TW, Z), (cx, cy, Z / 2), stone, skip="zZ")
        bx((TW + 0.28, TW + 0.28, 0.6), (cx, cy, 0.3), dress, cham=0.0, skip="z")
        for z in (3.5, 6.3):
            bx((TW + 0.32, TW + 0.32, 0.18), (cx, cy, z), dress)
        for sx in (-1, 1):  # clasping buttresses, stepping in as they climb
            for sy in (-1, 1):
                for z0, z1, q in ((0, 3.7, 0.56), (3.7, 6.5, 0.46), (6.5, 9.0, 0.36)):
                    e = TW / 2 + 0.1 - q / 2
                    bx((q, q, z1 - z0), (cx + sx * e, cy + sy * e, (z0 + z1) / 2), dress if q < 0.4 else stone, skip="z")
        bx((TW + 0.34, TW + 0.34, 0.24), (cx, cy, Z + 0.02), dress)
        for a in range(4):
            with moved((cx, cy, 0), a * PI / 2):
                y = -TW / 2
                hidden = (a == 1 and t < 0) or (a == 3 and t > 0) or a == 2  # faces turned to the nave
                if not hidden:
                    with moved((0, y, 0.95)):
                        stained(0.86, 2.1, dress, 6)
                    with moved((0, y, 4.0)):
                        stained(0.7, 1.9, dress, 5)
                for x in (-0.5, 0.5):  # belfry openings with louvres
                    with moved((x, y, 6.75)):
                        slab(ogive(0.62, 1.85, 3), 0.012, (0, 0, 0), mat("belfry", "#3a3430"))
                        for j in range(5):
                            bx((0.58, 0.1, 0.04), (0, -0.05, 0.18 + j * 0.26), DARKPLANK, rot=(-0.5, 0, 0), skip="Y")
                        moulding(0.62, 1.85, 0.09, 0.13, dress, 0.0, 3)
                for i in range(4):  # battlement
                    bx((0.42, 0.16, 0.36), (-1.2 + i * 0.8, y - 0.06, Z + 0.3), dress, skip="z")
        for sx in (-1, 1):
            for sy in (-1, 1):
                pinnacle(cx + sx * 1.42, cy + sy * 1.42, Z + 0.1, 1.15, dress, 1.25)
        # spire: eight tiled faces and little gabled lights
        r, zs, zt = 1.45, Z + 0.12, 13.75
        ring8 = [(cx + r * math.cos(PI / 8 + i * PI / 4), cy + r * math.sin(PI / 8 + i * PI / 4), zs) for i in range(8)]
        for i in range(8):
            shingles((cx, cy, zt), (cx, cy, zt), ring8[i], ring8[(i + 1) % 8], slate, rows=9, seg=0.7, trim=dress, under=True)
            tube([(cx, cy, zt), ring8[i]], [0.03, 0.055], dress, 4)
        for a in range(4):
            with moved((cx, cy, 0), a * PI / 2):
                slab([(-0.24, 0), (0.24, 0), (0.24, 0.5), (0, 0.92), (-0.24, 0.5)], 0.75, (0, -0.5, Z + 0.5), dress)
                slab(ogive(0.26, 0.56, 2), 0.01, (0, -1.255, Z + 0.56), WARM)
        sphere(0.13, (cx, cy, zt + 0.02), GOLD)
        goldcross(cx, cy, zt, 0.62)


# ------------------------------------------------------------------ export and stills

SHOPS = {"shop_bakery": bakery, "shop_tailor": tailor, "shop_butcher": butcher, "shop_apothecary": apothecary, "shop_jeweller": jeweller, "shop_books": books}
CIVIC = {"cathedral": cathedral, **SHOPS, "bank": bank, "inn": inn}
TILES = {"cathedral": (12, 20), **{n: (6, 5) for n in SHOPS}, "bank": (8, 6), "inn": (9, 6)}
TOWN["BUILD"].update(CIVIC)
TOWN["TILES"].update(TILES)
TOWN["SEED"].update({n: 3 + sum(map(ord, n)) % 50 for n in CIVIC})


def still(name):
    TOWN["scene_setup"]()
    w, d = TILES[name]
    TOWN["ground"](w + 2, d + 2)
    TOWN["build"](name)
    TOWN["figure"](-w / 2 + 0.3, -d / 2 - 0.9)
    k = {"cathedral": 2.75, "inn": 1.4, "bank": 1.25}.get(name, 1.0)
    z = {"cathedral": 6.2, "inn": 3.6, "bank": 2.9}.get(name, 2.8)
    TOWN["shoot"](f"{name}.png", (-5.6 * k, -12.5 * k, z + 2.4 * k), (0, -0.6 * k, z), (1000, 900), lens=46)
    TOWN["shoot"](f"{name}_back.png", (9 * k, 10.5 * k, z + 4 * k), (0, 0, z - 0.3), (640, 560), lens=46)


def row():
    TOWN["scene_setup"]()
    TOWN["ground"](38, 8)
    for i, n in enumerate(SHOPS):
        TOWN["build"](n).location.x = -15.5 + i * 6.2
    TOWN["figure"](-12.4, -3.1)
    TOWN["shoot"]("shops.png", (0, -30, 6.5), (0, 0, 2.6), (2000, 480), lens=28)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ARGS[1:] or [*CIVIC, *(["shops"] if STILLS else [])]:
        if not STILLS:
            KIT["TEX"] = 1536 if name == "cathedral" else 1024  # six times a shop's wall to cover
            TOWN["export"](name)
        elif name == "shops":
            row()
        else:
            still(name)
