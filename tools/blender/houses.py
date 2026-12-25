"""City buildings of Highcrown, the capital (CITY_KINDS in game/world3d/capital.js).

town.py's materials, shapes and export pipeline, with a cheaper roof and window: about a hundred town
houses are drawn at once.

    townhouse_a   4 x 4 tiles   cream plaster, dark beams, red tiles, gable to the street
    townhouse_b   4 x 4 tiles   stone below, ochre plaster above, slate roof side-on with two dormers
    townhouse_c   4 x 4 tiles   brick, green shutters, a crow-stepped gable
    townhouse_d   4 x 4 tiles   pale blue plaster, three jettied floors, an oriel, brown shingle, clipped gable
    stable        8 x 5 tiles   open-fronted timber stalls under thatch
    windmill      4 x 4 tiles   tapered tower, boarded cap, four sails
    monument      4 x 4 tiles   the first king in stone on a stepped plinth

    blender -b -P tools/blender/houses.py -- game/assets3d [name ...]          the game assets
    blender -b -P tools/blender/houses.py -- <out_dir> --stills [name ...]     preview renders
    blender -b -P tools/blender/houses.py -- <out_dir> --stills row            six exported houses side by side,
                                                                               the full models and their far versions

Each .glb holds <name>, <name>_lod and, if lit, <name>_glow, as town.py's do. The town houses stand
shoulder to shoulder, so their side walls are plain, 3.9 apart, and nothing passes x = +-2.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import town  # noqa: E402  (builds nothing on import)
from town import (ARGS, DARKPLANK, GOLD, IRON, KIT, MATS, OUT, PARTS, PLANK, SLAB, STAVE, STEEL, STILLS, STONE, TIMBER, WARM,  # noqa: E402
                  LEAF, box, cylinder, extrude, hexc, lathe, mat, mesh, moved, shades, sphere)

PI = math.pi
HW = 1.95  # half the width of a town house


# ------------------------------------------------------------------ materials and light shapes

def shingle(name, c1, c2, axis, width, pitch, z0, gap="#2c2624"):
    """Roof tiles painted on: joints run up the slope, one course per `pitch` of height above z0."""
    def make():
        if name in MATS:
            return MATS[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        new, link = nt.nodes.new, nt.links.new
        tc, xyz, sub, uv, brick, noise, ramp, mul = (new(f"ShaderNode{k}") for k in ("TexCoord", "SeparateXYZ", "Math", "CombineXYZ", "TexBrick", "TexNoise", "ValToRGB", "Mix"))
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = z0 - 50 * pitch
        link(tc.outputs["Object"], xyz.inputs[0])
        link(xyz.outputs[axis], uv.inputs["X"])
        link(xyz.outputs["Z"], sub.inputs[0])
        link(sub.outputs[0], uv.inputs["Y"])
        link(uv.outputs[0], brick.inputs["Vector"])
        for k, v in (("Color1", hexc(c1)), ("Color2", hexc(c2)), ("Mortar", hexc(gap)), ("Scale", 1.0), ("Mortar Size", 0.012), ("Mortar Smooth", 0.2), ("Brick Width", width), ("Row Height", pitch)):
            brick.inputs[k].default_value = v
        noise.inputs["Scale"].default_value = 2.2
        link(tc.outputs["Object"], noise.inputs["Vector"])
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.7
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (0.72, 0.72, 0.74, 1), (1.08, 1.05, 1.0, 1)
        link(noise.outputs["Fac"], ramp.inputs["Fac"])
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        link(brick.outputs["Color"], mul.inputs["A"])
        link(ramp.outputs["Color"], mul.inputs["B"])
        link(mul.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        MATS[name] = m
        return m
    return make


def raw(polys, m, out=None):
    """Loose faces; with `out`, each is turned to face that way."""
    vs, fs = [], []
    for p in polys:
        p = [Vector(v) for v in p]
        if out is not None and (p[1] - p[0]).cross(p[2] - p[0]).dot(Vector(out)) < 0:
            p.reverse()
        fs.append(tuple(range(len(vs), len(vs) + len(p))))
        vs += [tuple(v) for v in p]
    me = bpy.data.meshes.new("raw")
    me.from_pydata(vs, [], fs)
    o = bpy.data.objects.new("raw", me)
    bpy.context.collection.objects.link(o)
    me.materials.append(m())
    PARTS.append(o)
    return o


def bar(size, loc, m, rot=(0, 0, 0)):
    return box(size, loc, m, 0, rot)


def stud(size, loc, m, ends=True):
    """A bar on a wall facing -Y, without the faces nobody sees: its back and, if not `ends`, top and bottom."""
    (w, d, h), (x, y, z) = size, loc
    a = [(x + sx * w / 2, y - d / 2, z + sz * h / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    c = [(vx, y + d / 2, vz) for vx, _, vz in a]
    keep = range(4) if ends else ((1, 3) if h > w else (0, 2))
    return raw([a] + [[c[k], c[(k + 1) % 4], a[(k + 1) % 4], a[k]] for k in keep], m)


def strut(x0, z0, x1, z1, y, m=TIMBER, w=0.12, d=0.07):
    """A beam lying on a front wall at y, from (x0, z0) to (x1, z1)."""
    dx, dz = x1 - x0, z1 - z0
    return bar((w, d, math.hypot(dx, dz)), ((x0 + x1) / 2, y, (z0 + z1) / 2), m, (0, math.atan2(dx, dz), 0))


def courses(ridge, eave, span, rows, tiles, chunks=3, lift=0.055):
    """One roof slope of lapped courses, 6 triangles a piece. ridge and eave are (y, z); span(t) gives
    its (x0, x1) at t of the way down, so hips and clipped gables can narrow it."""
    (ry, rz), (ey, ez) = ridge, eave
    side = 1 if ey > ry else -1
    L = math.hypot(ey - ry, ez - rz)
    n = Vector((0, side * (rz - ez) / L, abs(ey - ry) / L))
    at = lambda x, t, up=0.0: Vector((x, ry + (ey - ry) * t, rz + (ez - rz) * t)) + n * up
    tops, lips, ends = [], [], []
    for i in range(rows):
        t0, t1 = i / rows, (i + 1) / rows
        (a0, b0), (a1, b1) = span(t0), span(t1)
        cuts = [0] + [(k + (0.25 if i % 2 else -0.05) + random.uniform(-0.12, 0.12)) / chunks for k in range(1, chunks)] + [1]
        for u, v in zip(cuts, cuts[1:]):
            up, t2 = lift + random.uniform(-0.012, 0.012), t1 + random.uniform(-0.05, 0.05) / rows * (i < rows - 1)
            q = [at(a0 + (b0 - a0) * u, t0), at(a0 + (b0 - a0) * v, t0), at(a1 + (b1 - a1) * v, t2, up), at(a1 + (b1 - a1) * u, t2, up)]
            foot = [at(a1 + (b1 - a1) * v, t2, -0.01), at(a1 + (b1 - a1) * u, t2, -0.01)]
            tops.append(q)
            lips.append([q[3], q[2], foot[0], foot[1]])
            ends += [[q[0], q[3], foot[1]], [q[1], foot[0], q[2]]]
    raw(tops, tiles, n)
    raw(lips, tiles, (0, side, -0.2))
    raw(ends[0::2], tiles, (-1, 0, 0)), raw(ends[1::2], tiles, (1, 0, 0))
    a, c = span(0), span(1)
    under = [at(a[0], 0, -0.03), at(a[1], 0, -0.03), at(c[1], 1, -0.03), at(c[0], 1, -0.03)]
    raw([under], TIMBER, -n)  # the boarding under it, and its hidden top, which closes the gaps in the far version
    raw([under], tiles, n).data.attributes.new("closes", "INT", "FACE").data[0].value = 1


def pane(w, h, loc, turn=0.0, mull=(1, 1), sill=True, frame=TIMBER, shut=None):
    """A lit casement on a wall facing -Y (turned about Z): a moulded frame, glazing bars, a sill, shutters."""
    with moved(loc, turn):
        a, c, t = (w / 2, h / 2), (w / 2 - 0.07, h / 2 - 0.07), 0.07
        ring = lambda s: [(-s[0], -s[1]), (s[0], -s[1]), (s[0], s[1]), (-s[0], s[1])]
        A, B = ring(a), ring(c)
        fs, inner, outer = [], [], []
        for k in range(4):
            (ax, az), (bx, bz), (cx, cz), (dx, dz) = A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]
            fs.append([(ax, -t, az), (bx, -t, bz), (cx, -t, cz), (dx, -t, dz)])
            inner.append([(dx, -t, dz), (cx, -t, cz), (cx, 0, cz), (dx, 0, dz)])
            outer.append([(ax, 0, az), (bx, 0, bz), (bx, -t, bz), (ax, -t, az)])
        raw(fs + inner + outer, frame)
        raw([[(-c[0], -0.014, -c[1]), (c[0], -0.014, -c[1]), (c[0], -0.014, c[1]), (-c[0], -0.014, c[1])]], WARM, (0, -1, 0))
        for i in range(mull[0]):
            x = -c[0] + 2 * c[0] * (i + 1) / (mull[0] + 1)
            stud((0.035, 0.03, 2 * c[1]), (x, -0.03, 0), frame, False)
        for i in range(mull[1]):
            stud((2 * c[0], 0.03, 0.035), (0, -0.034, -c[1] + 2 * c[1] * (i + 1) / (mull[1] + 1)), frame, False)
        if sill:
            stud((w + 0.12, 0.17, 0.06), (0, -0.06, -h / 2 - 0.02), frame)
        if shut:
            for s in (-1, 1):
                x = s * (w / 2 + w * 0.23)
                stud((w * 0.44, 0.05, h + 0.02), (x, -0.04, 0), shut[0])
                raw([[(x + a * w * 0.15, -0.069, (z + c * 0.19) * h) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in (-0.23, 0.23)], shut[1])


def bloom_box(w, loc, cols, wood=DARKPLANK):
    x, y, z = loc
    bar((w, 0.17, 0.15), loc, wood)
    n = max(3, round(w / 0.2))
    m = shades("bloom", *cols)
    for j in range(n):
        fx = x - w / 2 + w * (j + 0.5) / n
        sphere(0.12, (fx, y - 0.01, z + 0.1), LEAF, (1, 0.8, 0.75))
        if j % 2 == 0 or n < 4:
            sphere(0.062, (fx + 0.03, y - 0.08, z + 0.17), m[j // 2 % len(m)])


def entry(loc, col, w=0.86, h=1.55, frame=TIMBER, arch=False, step=0.95):
    """A planked door in its frame, foot at loc on the wall face."""
    leaf = mat("housedoor", col, "wood", scale=3)
    with moved(loc):
        if arch:
            shape = lambda k, top: [(-k, 0), (k, 0)] + [(k * math.cos(a), top + k * math.sin(a)) for a in (PI * i / 6 for i in range(7))]
            extrude(shape(w / 2 + 0.13, h - w / 2), 0.14, (0, 0, 0), frame)
            extrude(shape(w / 2, h - w / 2), 0.05, (0, -0.07, 0), leaf)
        else:
            for s in (-1, 1):
                bar((0.13, 0.13, h), (s * (w / 2 + 0.05), -0.03, h / 2), frame)
            bar((w + 0.34, 0.17, 0.15), (0, -0.04, h + 0.05), frame)
            bar((w, 0.05, h), (0, -0.02, h / 2), leaf)
        y = -0.1 if arch else -0.05
        for k in (-0.17, 0.17):
            bar((0.02, 0.012, h * 0.72), (k * w, y, h * 0.4), IRON)
        for z in (0.28, h * 0.62):
            bar((w * 0.86, 0.02, 0.06), (0, y - 0.004, z), IRON)
        sphere(0.045, (w * 0.34, y - 0.03, h * 0.45), GOLD)
        if step:
            bar((w + 0.4, 0.4, 0.14), (0, -0.17, -0.06), SLAB)


def chimney(x, y, z0, z1, m, pots=2, w=0.5, d=0.62):
    bar((w, d, z1 - z0), (x, y, (z0 + z1) / 2), m)
    bar((w + 0.12, d + 0.12, 0.11), (x, y, z1), SLAB)
    for i in range(pots):
        lathe([(0.1, 0), (0.075, 0.24)], (x, y + (i - (pots - 1) / 2) * 0.28, z1 + 0.05), mat("pot", "#b5613f"), 6)


def lamp(loc):
    """A wall lantern on a bracket."""
    x, y, z = loc
    bar((0.035, 0.24, 0.035), (x, y - 0.12, z + 0.2), IRON)
    lathe([(0.055, 0), (0.08, 0.17)], (x, y - 0.2, z - 0.02), WARM, 4, rot=(0, 0, PI / 4))
    lathe([(0.11, 0), (0.02, 0.09)], (x, y - 0.2, z + 0.15), IRON, 4, rot=(0, 0, PI / 4))


def attic(y0, y1, z, rise, m, hw=HW, clip=None):
    """The triangular (or, clipped, five-sided) top of a house whose gable faces the street."""
    if clip:
        k = hw * (1 - (clip - z) / rise)
        pts = [(-hw, z), (hw, z), (k, clip), (0, clip + 0.0), (-k, clip)]
        extrude(pts, y1 - y0, (0, (y0 + y1) / 2, 0), m)
        return k
    extrude([(-hw, z), (hw, z), (0, z + rise)], y1 - y0, (0, (y0 + y1) / 2, 0), m)


def joists(y, z, n, reach):
    for i in range(n):
        bar((0.13, reach + 0.14, 0.14), (-HW + 0.1 + (2 * HW - 0.2) * i / (n - 1), y - reach / 2 + 0.04, z), TIMBER)


def cross_roof(y0, y1, z, rise, rows, c1, c2, ridge, over=0.02, name="roofY", chunks=3):
    """A roof whose ridge runs from the street back (along Y), eaves flush with the sides."""
    e = 1.94
    top, drop = z + rise + 0.09, (rise / HW) * e
    tiles = shingle(name, c1, c2, "Y", 0.3, drop / rows, top - drop)
    with moved((0, 0, 0), -PI / 2):  # local +x -> -y, so the span runs from the back (-y1) to the street (-y0)
        for s in (-1, 1):
            courses((0, top), (s * e, top - drop), lambda t: (-y1, -y0), rows, tiles, chunks)
    lathe([(0.1, 0), (0.1, y1 - y0 + 0.02)], (0, y1 + 0.01, top + 0.04), ridge, 6, rot=(PI / 2, 0, 0))
    return top


# ------------------------------------------------------------------ the town houses

def townhouse_a():
    cream = mat("cream", "#f0e2bf", scale=6)
    G, H, RISE, F0, F1, B = 1.95, 4.05, 2.02, -1.33, -1.65, 1.65
    hw2 = 2 * HW
    bar((hw2, B - F0, G), (0, (F0 + B) / 2, G / 2), cream)
    bar((hw2 + 0.04, B - F0 + 0.1, 0.42), (0, (F0 + B) / 2, 0.21), STONE)
    bar((hw2, B - F1, H - G), (0, 0, (G + H) / 2), cream)
    attic(F1, B, H, RISE, cream)
    # ground floor: door to the left, a wide shop window
    for x in (-1.87, -0.42, 1.87):
        bar((0.16, 0.12, G - 0.42), (x, F0 - 0.02, (G + 0.42) / 2), TIMBER)
    entry((-1.14, F0 - 0.03, 0.14), "#7d3f28")
    pane(1.62, 0.92, (0.72, F0 - 0.01, 1.24), mull=(3, 1))
    bloom_box(1.5, (0.72, F0 - 0.14, 0.68), ("#ff7aa8", "#ffffff", "#ffe066"))
    lamp((-0.42, F0 - 0.05, 1.5))
    joists(F0, G - 0.06, 7, F0 - F1)
    # the timber frame above
    y = F1 - 0.02
    for z in (G + 0.09, 2.62, H):
        bar((hw2 - 0.01, 0.1, 0.17 if z != 2.62 else 0.11), (0, y, z), TIMBER)
    for x in (-1.87, -0.68, 0.68, 1.87):
        bar((0.15, 0.09, H - G), (x, y + 0.004, (G + H) / 2), TIMBER)
    for s in (-1, 1):
        strut(s * 0.74, 2.1, s * 1.82, 2.6, y, w=0.1)
        strut(s * 1.82, 2.1, s * 0.74, 2.6, y + 0.006, w=0.1)
        pane(0.78, 1.0, (s * 1.27, y + 0.01, 3.26))
        strut(s * 0.02, 2.12, s * 0.62, 2.6, y, w=0.1)
    pane(1.14, 1.08, (0, y - 0.02, 3.3), mull=(2, 1))
    # the gable: collar, king post, curved struts and a loft window
    for s in (-1, 1):
        strut(s * 1.9, H + 0.02, 0, H + RISE - 0.02, F1 - 0.05, w=0.17, d=0.12)
        strut(s * 0.62, H + 0.05, s * 1.12, H + 0.8, y, w=0.11)
    bar((1.9, 0.09, 0.13), (0, y, H + 1.06), TIMBER)
    bar((0.12, 0.08, 0.7), (0, y + 0.004, H + 1.36), TIMBER)
    pane(0.66, 0.72, (0, y, H + 0.56))
    top = cross_roof(F1 - 0.3, B + 0.28, H, RISE, 7, "#c4553a", "#a9412c", mat("ridgeA", "#8a3423"))
    chimney(0.95, 0.75, 4.6, top - 0.02, STONE)
    # the back
    for x in (-1.87, 0, 1.87):
        bar((0.15, 0.08, H - 0.42), (x, B + 0.01, (H + 0.42) / 2), TIMBER)
    for z in (G, H):
        bar((hw2 - 0.01, 0.09, 0.15), (0, B + 0.01, z), TIMBER)
    for x, z in ((-0.95, 1.25), (0.95, 3.05)):
        pane(0.72, 0.8, (x, B + 0.01, z), PI, sill=False)


def townhouse_b():
    ochre = mat("ochre", "#d9a24a", scale=6)
    ash = mat("ashB", "#aca596", "brick", "#928b7d", 2.6)
    beam = mat("beamB", "#7a5233", "wood", scale=3)
    G, H, RISE, F0, F1, B = 2.05, 4.15, 1.86, -1.4, -1.65, 1.65
    hw2 = 2 * HW
    bar((hw2, B - F0, G), (0, (F0 + B) / 2, G / 2), ash)
    bar((hw2 + 0.04, B - F0 + 0.1, 0.3), (0, (F0 + B) / 2, 0.15), SLAB)
    bar((hw2, B - F1, H - G), (0, 0, (G + H) / 2), ochre)
    extrude([(F1, H), (B, H), (0, H + RISE - 0.1)], hw2, (0, 0, 0), ochre, rot=(0, 0, PI / 2))
    # stone ground floor: an arched door to the right, two arched lights
    entry((1.05, F0 - 0.02, 0.14), "#365a6a", w=0.9, h=1.66, frame=SLAB, arch=True)
    for x in (-1.22, -0.2):
        pane(0.68, 0.98, (x, F0 - 0.02, 1.16), frame=mat("leadB", "#5c564e"))
        extrude([(-0.46, 0), (0.46, 0), (0.4, 0.14), (0, 0.24), (-0.4, 0.14)], 0.12, (x, F0 - 0.02, 1.68), SLAB)
    for s in (-1, 1):
        for i in range(5):
            w = 0.36 if i % 2 else 0.24
            stud((w, 0.1, 0.3), (s * (HW - w / 2 + 0.012), F0 - 0.015, 0.46 + i * 0.335), SLAB)
    lamp((0.38, F0, 1.45))
    # stone corbels under the jetty, a moulded beam, plain framing
    for x in (-1.75, -0.7, 0.45, 1.75):
        extrude([(0, -0.32), (0.06, -0.32), (0.26, -0.06), (0.26, 0), (0, 0)], 0.2, (x, F0, G), SLAB, rot=(0, 0, -PI / 2))
    y = F1 - 0.02
    bar((hw2 + 0.02, 0.14, 0.2), (0, y, G + 0.1), beam)
    bar((hw2 + 0.02, 0.1, 0.15), (0, y, H - 0.02), beam)
    for x in (-1.88, 0, 1.88):
        bar((0.13, 0.07, H - G), (x, y, (G + H) / 2), beam)
    red = (mat("shutB", "#8c3b34", "wood", scale=3), mat("shutB2", "#a34a40", "wood", scale=3))
    for s in (-1, 1):
        pane(0.86, 1.12, (s * 0.96, y + 0.01, 3.2), mull=(1, 2), frame=beam, shut=red)
        bloom_box(0.9, (s * 0.96, y - 0.15, 2.5), ("#ff6a5a", "#ffffff"))
    # slate roof, side-on, with two gabled dormers
    E, rows = 1.98, 7
    k = RISE / 1.65
    top = H + RISE + 0.1
    slate = shingle("roofX", "#667688", "#4d5a6b", "X", 0.32, k * E / rows, top - k * E)
    for s in (-1, 1):
        courses((0, top), (s * E, top - k * E), lambda t: (-1.985, 1.985), rows, slate)
        for t in (-1, 1):  # barge boards, kept inside the plot
            a = math.atan2(k, 1)
            bar((0.05, math.hypot(1.7, 1.7 * k), 0.16), (t * 1.955, s * 0.86, top - 0.13 - 0.86 * k), beam, (-s * a, 0, 0))
    ridge = mat("ridgeB", "#3d4856")
    lathe([(0.1, -1.99), (0.1, 1.99)], (0, 0, top + 0.03), ridge, 6, rot=(0, PI / 2, 0))
    for x in (-0.96, 0.96):
        z, w = 4.62, 0.44  # eave of the dormer, half its width
        with moved((x, 0, 0)):
            extrude([(-w, 4.1), (w, 4.1), (w, z), (0, z + 0.46), (-w, z)], 1.1, (0, -0.96, 0), ochre)
            pane(0.6, 0.62, (0, -1.52, z - 0.06), frame=beam)
            tile = shingle("roofD", "#667688", "#4d5a6b", "Y", 0.3, 0.2, 0)
            with moved((0, 0, 0), -PI / 2):
                for s in (-1, 1):
                    courses((0, z + 0.57), (s * (w + 0.14), z - 0.05), lambda t: (0.2 + 0.52 * t, 1.66), 3, tile, 2, 0.04)
            for s in (-1, 1):
                strut(s * (w + 0.1), z - 0.06, 0, z + 0.5, -1.6, beam, 0.1, 0.07)
            lathe([(0.06, 0), (0.06, 1.5)], (0, -0.17, z + 0.59), ridge, 5, rot=(PI / 2, 0, 0))
    chimney(1.55, 0.55, 4.8, top + 0.3, ash)
    for x, z in ((-0.9, 1.2), (0.9, 3.15)):
        pane(0.7, 0.8, (x, B, z), PI, sill=False, frame=beam)


def townhouse_c():
    brick = mat("brickC", "#b3563f", "brick", "#94412f", 5.5)
    trim = mat("trimC", "#d8cbb0", scale=7)
    G, S2, H, RISE, F, B = 1.95, 3.55, 4.3, 1.75, -1.6, 1.65
    hw2 = 2 * HW
    bar((hw2, B - F, H), (0, (F + B) / 2, H / 2), brick)
    bar((hw2 + 0.04, B - F + 0.1, 0.34), (0, (F + B) / 2, 0.17), SLAB)
    attic(F + 0.1, B, H, RISE, brick)
    # the crow-stepped gable, standing proud of the roof
    n = 5
    sx, sz, z0 = (HW - 0.42) / n, 0.4, H - 0.1
    right = []
    for i in range(n):
        x = HW + 0.012 - i * sx  # proud of the side wall, and down to the stone band, so no seam shows
        right += [(x, z0 + i * sz if i else S2 + 0.1), (x, z0 + (i + 1) * sz)]
    right += [(0.42, z0 + n * sz), (0.42, z0 + n * sz + 0.24)]
    extrude(right + [(-x, z) for x, z in reversed(right)], 0.26, (0, F + 0.1, 0), brick)
    for s in (-1, 1):
        for i in range(n):
            x1 = HW - i * sx
            bar((sx + 0.06, 0.36, 0.08), (s * (x1 - sx / 2 + 0.005 - 0.03 * (i == 0)), F + 0.1, z0 + (i + 1) * sz + 0.03), trim)
    bar((0.96, 0.38, 0.09), (0, F + 0.1, z0 + n * sz + 0.27), trim)
    lathe([(0.07, 0), (0.12, 0.1), (0.01, 0.2)], (0, F + 0.1, z0 + n * sz + 0.31), trim, 6)
    # stone bands, quoins
    y = F - 0.02
    for z in (G + 0.04, S2 + 0.12):
        bar((hw2 + 0.02, 0.1, 0.13), (0, y, z), trim)
    for s in (-1, 1):
        for i in range(8):
            w = 0.34 if i % 2 else 0.2
            if i != 4:
                stud((w, 0.07, 0.27), (s * (HW - w / 2 + 0.01), y + 0.005, 0.5 + i * 0.39), trim)
    # green door with a hood, shuttered windows
    green = (mat("shutC", "#2f6b47", "wood", scale=3), mat("shutC2", "#3f8359", "wood", scale=3))
    entry((-1.0, F - 0.02, 0.14), "#2f6b47", w=0.88, h=1.42, frame=trim)
    for s in (-1, 1):
        extrude([(0, -0.24), (0.07, -0.24), (0.34, 0), (0, 0)], 0.09, (-1.0 + s * 0.56, F, 1.72), trim, rot=(0, 0, -PI / 2))
    bar((1.36, 0.36, 0.08), (-1.0, F - 0.17, 1.76), trim)
    white = mat("sashC", "#f1ead9", scale=7)
    lint = lambda x, z, w, out=0.01: extrude([(-w / 2, 0), (w / 2, 0), (w / 2 + 0.08, 0.2), (-w / 2 - 0.08, 0.2)], 0.06, (x, F - out, z), trim)
    pane(0.94, 0.94, (0.82, F, 1.14), mull=(2, 1), frame=white, shut=green)
    lint(0.82, 1.64, 0.98)
    for s in (-1, 1):
        pane(0.78, 0.98, (s * 0.93, F, 2.76), mull=(1, 2), frame=white, shut=green)
        lint(s * 0.93, 3.28, 0.82)
        pane(0.5, 0.62, (s * 0.72, F - 0.034, 4.2), frame=white)
        lint(s * 0.72, 4.54, 0.54, 0.04)
    bloom_box(0.94, (0.82, F - 0.16, 0.56), ("#ffffff", "#ffd84f"), green[0])
    lathe([(0.3, 0), (0.3, 0.08)], (0, F, 5.15), trim, 12, rot=(PI / 2, 0, 0))  # a round loft light
    lathe([(0.21, 0), (0.21, 0.1)], (0, F, 5.15), WARM, 12, rot=(PI / 2, 0, 0))
    for a in (0, PI / 2):
        bar((0.42, 0.03, 0.035), (0, F - 0.11, 5.15), trim, (0, a, 0))
    top = cross_roof(F + 0.2, B + 0.28, H, RISE, 7, "#5f6f63", "#47564c", mat("ridgeC", "#38453d"))
    chimney(-0.95, 0.9, 4.7, top + 0.25, brick)
    for x, z in ((-0.95, 1.2), (0.95, 2.76)):
        pane(0.7, 0.8, (x, B, z), PI, sill=False, frame=white)


def townhouse_d():
    blue = mat("blueD", "#a9c6d6", scale=6)
    beam = mat("beamD", "#e9dfc8", scale=7)  # painted timber
    dark = mat("darkD", "#5d4634", "wood", scale=3)
    Z1, Z2, H, RISE, F0, F1, F2, B = 1.8, 3.3, 4.55, 1.8, -1.2, -1.42, -1.65, 1.65
    hw2 = 2 * HW
    for f, z0, z1 in ((F0, 0, Z1), (F1, Z1, Z2), (F2, Z2, H)):
        bar((hw2, B - f, z1 - z0), (0, (f + B) / 2, (z0 + z1) / 2), blue)
    bar((hw2 + 0.04, B - F0 + 0.1, 0.36), (0, (F0 + B) / 2, 0.18), STONE)
    clip = H + RISE * 0.56
    k = attic(F2, B, H, RISE, blue, clip=clip)
    for f, g, z in ((F0, F1, Z1), (F1, F2, Z2)):
        joists(f, z - 0.05, 5, f - g)
        bar((hw2, 0.1, 0.16), (0, g - 0.02, z + 0.08), beam)
    # ground floor: a central door between two windows
    entry((0, F0 - 0.02, 0.14), "#c08a2e", w=0.9, h=1.42, frame=dark)
    for s in (-1, 1):
        pane(0.76, 0.84, (s * 1.18, F0 - 0.01, 1.12), frame=beam)
        bar((0.14, 0.09, Z1 - 0.36), (s * 1.88, F0 - 0.02, (Z1 + 0.36) / 2), beam)
        for f, z0, z1 in ((F1, Z1, Z2), (F2, Z2, H)):
            bar((0.14, 0.09, z1 - z0), (s * 1.88, f - 0.02, (z0 + z1) / 2), beam)
        lamp((s * 0.68, F0, 1.42))
    # the oriel on the middle floor, carried on brackets
    y0, w = -1.9, 0.62
    with moved((0, 0, 0)):
        plan = [(-0.9, F1), (-w, y0 + 0.04), (w, y0 + 0.04), (0.9, F1)]
        z0, z1 = Z1 + 0.14, Z2 - 0.02
        vs = [(x, y, z) for z in (z0, z1) for x, y in plan]
        mesh("oriel", vs, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)], blue)
        mesh("cul", [(x * q, F0 + (y - F0) * q2, z) for z, q, q2 in ((z0 - 0.4, 0.35, 0.1), (z0 + 0.02, 1.0, 1.0)) for x, y in plan],
             [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)], dark)
        pane(1.12, 0.96, (0, y0 + 0.04, 2.66), mull=(2, 1), frame=beam)
        for s in (-1, 1):
            a = math.atan2(F1 - y0 - 0.04, 0.9 - w)
            pane(0.5, 0.96, (s * 0.765, (F1 + y0 + 0.04) / 2, 2.66), s * a, mull=(0, 1), frame=beam, sill=False)
            pane(0.52, 0.86, (s * 1.36, F1 - 0.01, 2.62), frame=beam)
    # top floor: three lights and painted framing
    y = F2 - 0.02
    bar((hw2 - 0.01, 0.1, 0.15), (0, y, H), beam)
    for x in (-0.64, 0.64):
        bar((0.12, 0.08, H - Z2), (x, y, (Z2 + H) / 2), beam)
    for x in (-1.26, 0, 1.26):
        pane(0.68, 0.82, (x, y + 0.01, 3.98), frame=beam)
    bloom_box(1.0, (0, y - 0.13, 3.44), ("#c08aff", "#ffffff", "#ff7aa8"), dark)
    for s in (-1, 1):
        strut(s * 1.84, H + 0.02, s * (k - 0.05), clip - 0.03, F2 - 0.05, beam, 0.13, 0.1)
        strut(s * 0.55, H + 0.06, s * 0.95, H + 0.82, y, beam, 0.1)
    bar((2 * k - 0.04, 0.1, 0.12), (0, y, clip - 0.07), beam)
    pane(0.62, 0.62, (0, y, H + 0.5), frame=beam)
    # brown shingle, the gable clipped by a small hip front and back
    e, y0, y1 = 1.94, F2 - 0.26, B + 0.24
    top = H + RISE + 0.09
    drop, rows = RISE / HW * e, 8
    tiles = shingle("roofY", "#8a6242", "#684629", "Y", 0.26, drop / rows, top - drop)
    th = 0.44  # how far down the slope the hips reach
    run = 0.78  # and how far back they lean at the ridge
    inset = lambda t: run * max(0.0, 1 - t / th)
    with moved((0, 0, 0), -PI / 2):
        for s in (-1, 1):
            courses((0, top), (s * e, top - drop), lambda t: (-y1 + inset(t), -y0 - inset(t)), rows, tiles)
    zc = top - drop * th
    front = shingle("roofH", "#8a6242", "#684629", "X", 0.26, (top - zc) / 4, zc)
    ridge = mat("ridgeD", "#4d3421")
    for s, ye in ((-1, y0), (1, y1)):
        yr = ye - s * run
        courses((yr, top), (ye, zc), lambda t: (-e * th * t, e * th * t), 4, front, 2)
        for q in (-1, 1):
            p, v = Vector((0, yr, top + 0.03)), Vector((q * e * th, ye, zc + 0.05))
            o = lathe([(0.065, 0), (0.065, (v - p).length)], (0, 0, 0), ridge, 5)
            o.matrix_world = Matrix.Translation(p) @ (v - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
    lathe([(0.09, 0), (0.09, y1 - y0 - 2 * run)], (0, y1 - run, top + 0.04), ridge, 6, rot=(PI / 2, 0, 0))
    chimney(-0.9, 0.5, 5.0, top + 0.0, STONE, 1, 0.46, 0.46)
    for x, z in ((0.95, 1.2), (-0.95, 3.9)):
        pane(0.68, 0.78, (x, B, z), PI, sill=False, frame=beam)


# ------------------------------------------------------------------ stable, windmill, monument

def stable():
    W, D, H = 7.3, 4.3, 2.3
    F, B = -D / 2, D / 2
    straw = mat("straw", "#dcb650", "straw", scale=16)
    thatch, roll = shingle("thatch", "#d6b262", "#b38c42", "X", 0.085, 0.31, 0.13, gap="#94733a"), mat("thatchroll", "#a8853f", "straw", scale=20)
    earth = mat("earth", "#8c6f4e", scale=5)
    boards = shades("sboard", "#8f623c", "#81552f", "#9a6d45")
    bar((W, D, 0.12), (0, 0, 0.06), earth)
    for x, y, w, d in ((-2.7, 0.7, 1.6, 1.9), (-0.9, 0.6, 1.5, 2.1), (0.95, 0.75, 1.6, 1.8), (2.75, 0.6, 1.5, 2.0)):
        box((w, d, 0.09), (x, y, 0.14), straw, 0.03, segments=1, rot=(0, 0, 0.05 * x))
    # stone footing and boarded back and side walls
    bar((W + 0.06, 0.24, 0.5), (0, B - 0.1, 0.25), STONE)
    for s in (-1, 1):
        bar((0.24, D + 0.04, 0.5), (s * (W / 2 - 0.1), 0, 0.25), STONE)
    for i in range(12):
        x = -W / 2 + W * (i + 0.5) / 12
        bar((W / 12 - 0.02, 0.08, H - 0.45), (x, B - 0.08, (H + 0.45) / 2), boards[i * 7 % 3])
    bar((W - 0.1, 0.03, H), (0, B - 0.13, H / 2), DARKPLANK)  # no daylight between the boards
    rise = 1.62
    up = lambda y: H + rise * (1 - abs(y) / (D / 2))
    for s in (-1, 1):
        for i in range(8):
            y = F + D * (i + 0.5) / 8
            h = up(abs(y) + 0.12)
            bar((0.08, D / 8 - 0.02, h - 0.45), (s * (W / 2 - 0.08), y, (h + 0.45) / 2), boards[(i * 5 + (s > 0)) % 3])
    # the frame: posts with knee braces along the open front, tie beams, rafters
    posts = [-W / 2 + 0.1 + (W - 0.2) * i / 4 for i in range(5)]
    for x in posts:
        bar((0.2, 0.2, H), (x, F + 0.1, H / 2), TIMBER)
        bar((0.34, 0.34, 0.24), (x, F + 0.1, 0.12), SLAB)
        bar((0.16, 0.16, H), (x, B - 0.14, H / 2), TIMBER)
        bar((0.15, D - 0.1, 0.17), (x, 0, H - 0.02), TIMBER)
        bar((0.12, 0.12, rise - 0.15), (x, 0, H + rise / 2 - 0.06), TIMBER)
        for s in (-1, 1):
            if abs(x + s * 0.4) < W / 2:
                strut(x + s * 0.03, H - 0.62, x + s * 0.5, H - 0.1, F + 0.1, w=0.1, d=0.1)
            bar((0.12, math.hypot(D / 2, rise), 0.13), (x, s * D / 4, H + rise / 2), TIMBER, (-s * math.atan2(rise, D / 2), 0, 0))
    box((W + 0.1, 0.2, 0.2), (0, F + 0.1, H + 0.02), TIMBER, 0.025, segments=1)
    bar((W, 0.16, 0.18), (0, B - 0.12, H + 0.02), TIMBER)
    # stall partitions, mangers with hay, half doors on the end stalls
    for x in posts[1:4]:
        for z in (0.45, 0.78, 1.11):
            bar((0.07, 3.0, 0.26), (x, 0.42, z), (PLANK, DARKPLANK)[z == 0.78])
        bar((0.14, 0.14, 1.45), (x, -1.05, 0.72), TIMBER)
        lathe([(0.09, 0), (0.1, 0.05), (0.02, 0.13)], (x, -1.05, 1.44), GOLD, 6)
    for i in range(4):
        x = (posts[i] + posts[i + 1]) / 2
        extrude([(-0.62, 0.42), (0.62, 0.42), (0.7, 0), (-0.7, 0)], 0.42, (x, B - 0.42, 0.66), PLANK, rot=(0, 0, 0))
        for k in range(3):
            sphere(0.27, (x - 0.38 + k * 0.38, B - 0.42 + random.uniform(-0.05, 0.05), 1.1), straw, (1, 0.9, 0.62))
        bar((0.05, 0.03, 0.3), (x, B - 0.17, 1.8), IRON)
    for i in (0, 3):
        x0, x1 = posts[i] + 0.12, posts[i + 1] - 0.12
        for z in (0.38, 0.62, 0.86, 1.1):
            bar((x1 - x0, 0.07, 0.2), ((x0 + x1) / 2, F + 0.12, z), PLANK)
        strut(x0 + 0.08, 0.32, x1 - 0.08, 1.14, F + 0.06, m=DARKPLANK, w=0.12, d=0.05)
        for x in (x0 + 0.06, x1 - 0.06):
            bar((0.12, 0.05, 0.98), (x, F + 0.06, 0.74), DARKPLANK)
        bar((0.05, 0.05, 0.16), (x1 - 0.12, F + 0.02, 0.98), IRON)
    # thatch: thick rounded courses, a bound ridge roll
    pitch, run = math.atan2(rise, D / 2), D / 2 + 0.33
    L, top = run / math.cos(pitch), H + rise + 0.2
    rows = 5
    for s in (-1, 1):
        for i in range(rows):
            d = (i + 0.5) / rows * L
            half, cut = W / 2 + 0.31, random.uniform(-1.6, 1.6)  # two bundles a course, ragged at the lower edge
            for x0, x1 in ((-half, cut + 0.04), (cut - 0.04, half)):
                t = d + random.uniform(-0.03, 0.05)
                box((x1 - x0, L / rows + 0.17, 0.21), ((x0 + x1) / 2, s * t * math.cos(pitch), top - t * math.sin(pitch)), thatch, 0.075,
                    rot=(-s * (pitch - 0.07 + random.uniform(-0.012, 0.012)), 0, random.uniform(-0.01, 0.01)), segments=1)
    lathe([(0.12, -W / 2 - 0.34), (0.19, -W / 2 - 0.3), (0.19, W / 2 + 0.3), (0.12, W / 2 + 0.34)], (0, 0, top + 0.05), roll, 10, rot=(0, PI / 2, 0))
    for i in range(6):
        x = -W / 2 + 0.2 + (W - 0.4) * i / 5
        lathe([(0.21, -0.03), (0.21, 0.03)], (x, 0, top + 0.05), DARKPLANK, 8, rot=(0, PI / 2, 0))
        for s in (-1, 1):
            strut_l = 0.55
            bar((0.05, strut_l, 0.05), (x, s * 0.36, top - 0.12), DARKPLANK, (-s * pitch, 0, 0))
    # a gilt horseshoe on the middle post, lanterns, and the yard's clutter
    with moved((0, F - 0.02, 1.72)):
        lathe([(0.27, 0), (0.27, 0.06)], (0, 0.03, 0), DARKPLANK, 12, rot=(PI / 2, 0, 0))
        shoe = [(0.17 * math.cos(a), 0.19 * math.sin(a)) for a in (PI * (-0.3 + 1.6 * i / 7) for i in range(8))]
        extrude(shoe + [(x * 0.6, z * 0.6) for x, z in reversed(shoe)], 0.05, (0, -0.05, 0), GOLD)
    for x in (posts[1], posts[3]):
        bar((0.04, 0.3, 0.04), (x, F - 0.12, 1.98), IRON)
        lathe([(0.07, 0), (0.1, 0.22)], (x, F - 0.22, 1.68), WARM, 6)
        lathe([(0.14, 0), (0.13, 0.03), (0.02, 0.13)], (x, F - 0.22, 1.9), IRON, 6)
    for x, y, z, t in ((-0.55, -1.3, 0.36, 0.1), (0.35, -1.22, 0.36, -0.12), (-0.1, -1.25, 0.84, 0.3)):
        box((0.8, 0.5, 0.46), (x, y, z), straw, 0.05, rot=(0, 0, t), segments=1)
        for q in (-0.2, 0.2):
            with moved((x, y, z), t):
                bar((0.035, 0.52, 0.475), (q, 0, 0), DARKPLANK)
    lathe([(0.22, 0), (0.27, 0.33), (0.22, 0.66)], (1.45, F + 0.4, 0.12), STAVE, 10)
    for z in (0.14, 0.44):
        lathe([(0.262, z), (0.262, z + 0.06)], (1.45, F + 0.4, 0.12), IRON, 10)
    lathe([(0.13, 0), (0.18, 0.3), (0.15, 0.3), (0.12, 0.08)], (1.0, F + 0.1, 0.12), STAVE, 8)
    with moved((-1.52, F - 0.04, 0)):  # a pitchfork against the post
        cylinder(0.02, 1.35, (0, 0, 0.7), PLANK, rot=(-0.1, 0, 0), verts=6)
        bar((0.2, 0.03, 0.03), (0, 0.07, 1.38), STEEL)
        for x in (-0.09, 0, 0.09):
            bar((0.018, 0.018, 0.28), (x, 0.09, 1.52), STEEL, (-0.1, 0, 0))


def windmill():
    white = mat("millwall", "#f0e6cf", scale=5)
    N, turn = 8, PI / 8
    fit = 1 / math.cos(turn)  # radii below are to the flats
    R = lambda z: 1.62 - 0.62 * ((z - 0.9) / 4.9)
    face = lambda z: -R(z)
    spin = (0, 0, turn)
    lathe([(1.76 * fit, 0), (1.76 * fit, 0.16), (1.7 * fit, 0.2), (1.66 * fit, 1.0), (1.74 * fit, 1.04), (1.72 * fit, 1.14), (1.5 * fit, 1.16)], (0, 0, 0), STONE, N, rot=spin)
    lathe([(R(z) * fit, z) for z in (1.1, 3.4, 5.8)], (0, 0, 0), white, N, rot=spin)
    for z, k in ((1.2, 0.06), (3.42, 0.05), (5.68, 0.07)):  # timber hoops and corner posts
        lathe([((R(z) + k) * fit, z - 0.09), ((R(z) + k) * fit, z + 0.09)], (0, 0, 0), TIMBER, N, rot=spin)
    for i in range(N):
        a = turn + i * PI / 4
        p, q = (Vector((R(z) * fit * math.cos(a), R(z) * fit * math.sin(a), z)) for z in (1.1, 5.75))
        o = bar((0.16, 0.16, (q - p).length), (0, 0, 0), TIMBER)
        o.matrix_world = Matrix.Translation((p + q) / 2) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
    # gallery under the cap
    lathe([(1.0 * fit, 5.7), (1.3 * fit, 5.86), (1.3 * fit, 5.94), (0.9 * fit, 5.95)], (0, 0, 0), PLANK, N, rot=spin)
    # boarded cap: a rounded, tiled onion with a finial
    tiles = shades("captile", "#a8472f", "#983d27", "#b85239")
    prof = [(1.2, 5.93), (1.24, 6.1), (1.14, 6.45), (0.92, 6.85), (0.6, 7.2), (0.27, 7.46), (0.06, 7.58)]
    for i, ((r0, z0), (r1, z1)) in enumerate(zip(prof, prof[1:])):
        lathe([(r0 * 1.02 + 0.02, z0 - 0.05), (r0 * 1.02 + 0.03, z0), (r1, z1 + 0.02)], (0, 0, 0), tiles[i % 3], 16)
    lathe([(0.07, 7.52), (0.05, 7.7), (0.11, 7.8), (0.012, 8.02)], (0, 0, 0), GOLD, 8)
    # the axle and the four sails, stopped on the cross
    hz, hy = 6.15, -1.62
    box((0.62, 0.7, 0.62), (0, -1.0, hz), DARKPLANK, 0.03, segments=1)
    cylinder(0.13, 0.75, (0, -1.4, hz), TIMBER, rot=(PI / 2, 0, 0), verts=8)
    canvas = mat("sail", "#f3ead4", scale=4)
    for k in range(4):
        a = PI / 4 + k * PI / 2
        first = len(PARTS)
        L = 2.15
        bar((0.12, 0.12, L), (0, 0, L / 2), TIMBER)
        x0, x1 = 0.04, 0.6  # the cloth lies to one side of the stock
        bar((0.05, 0.05, L - 0.55), (x1, 0.02, 0.52 + (L - 0.55) / 2), PLANK)
        for i in range(7):
            bar((x1 - x0 + 0.2, 0.04, 0.045), ((x0 + x1) / 2 - 0.08, 0.03, 0.55 + (L - 0.62) * i / 6), PLANK)
        for t in (-1, 1):
            quad = [(x0 + 0.03, -0.02 * t - 0.03, 0.56), (x1 - 0.02, 0.03 - 0.02 * t - 0.03, 0.56), (x1 - 0.02, 0.03 - 0.02 * t - 0.03, L - 0.12), (x0 + 0.03, -0.02 * t - 0.03, L - 0.12)]
            raw([quad], canvas, (0, -t, 0))
        bpy.context.view_layer.update()
        M = Matrix.Translation((0, hy, hz)) @ Matrix.Rotation(a, 4, "Y")
        for o in PARTS[first:]:
            o.matrix_world = M @ o.matrix_world
    lathe([(0.2, -0.09), (0.2, 0.09), (0.08, 0.17)], (0, hy, hz), IRON, 10, rot=(PI / 2, 0, 0))
    sphere(0.08, (0, hy - 0.17, hz), GOLD)
    # door, windows, a hoist, sacks of flour and a millstone
    town.door((0, -1.7, 0.2), 0.9, 1.55)
    box((1.3, 0.34, 0.2), (0, -1.8, 0.1), SLAB, 0.03, segments=1)
    bar((1.3, 0.42, 0.08), (0, -1.72, 1.98), DARKPLANK, (0.3, 0, 0))
    lean = math.atan2(0.62, 4.9)
    for z, a in ((2.75, 0), (4.35, 0), (2.4, PI / 2), (4.2, PI / 2), (2.4, -PI / 2), (4.2, -PI / 2), (3.3, PI)):
        pane(0.62, 0.78, (R(z) * math.sin(a), -R(z) * math.cos(a), z), a, frame=TIMBER)
    lathe([(0.42, -0.07), (0.42, 0.07)], (-1.12, -1.72, 0.41), SLAB, 14, rot=(PI / 2 - 0.12, 0, 0))
    lathe([(0.1, -0.08), (0.1, 0.08)], (-1.12, -1.725, 0.41), IRON, 6, rot=(PI / 2 - 0.12, 0, 0))
    sack = mat("flour", "#e6d8b4", scale=5)
    for x, y, s in ((1.0, -1.72, 1.0), (1.42, -1.6, 0.9), (1.22, -1.8, 0.7)):
        lathe([(0.17 * s, 0), (0.23 * s, 0.12 * s), (0.2 * s, 0.38 * s), (0.07 * s, 0.48 * s), (0.12 * s, 0.56 * s)], (x, y, 0), sack, 8)


def monument():
    pale = mat("kingstone", "#c9c2b2", scale=7)
    shade = mat("kingstone2", "#aea796", scale=7)
    base = mat("plinth", "#a39c8d", "brick", "#968f80", 1.6)
    gold = mat("gilt", "#e3b145", scale=5)
    for i, (w, z) in enumerate(((3.3, 0), (2.7, 0.24), (2.14, 0.48))):
        box((w, w, 0.24), (0, 0, z + 0.12), (SLAB, base, SLAB)[i], 0.035, segments=1)
    box((1.62, 1.62, 0.22), (0, 0, 0.82), pale, 0.05, segments=1)
    box((1.34, 1.34, 1.3), (0, 0, 1.55), base, 0.02, segments=1)
    box((1.5, 1.5, 0.12), (0, 0, 2.22), pale, 0.03, segments=1)
    box((1.66, 1.66, 0.14), (0, 0, 2.35), pale, 0.04, segments=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box((0.2, 0.2, 1.24), (sx * 0.64, sy * 0.64, 1.54), pale, 0.03, segments=1)
            lathe([(0.17, 0), (0.19, 0.06), (0.1, 0.1), (0.16, 0.24), (0.02, 0.42)], (sx * 1.12, sy * 1.12, 0.48), shade, 8)
    for t in range(4):  # a gilt crown on a panel each side; the front one has its inscription
        with moved((0, 0, 0), t * PI / 2):
            box((0.92, 0.06, 0.92), (0, -0.68, 1.56), pale, 0.02, segments=1)
            pts = [(-0.4, 0), (0.4, 0), (0.5, 0.52), (0.23, 0.26), (0, 0.66), (-0.23, 0.26), (-0.5, 0.52)]
            extrude([(x * 0.5, z * 0.5) for x, z in pts], 0.05, (0, -0.72, 1.58), gold)
            for i in range(3 if t == 0 else 1):
                bar((0.6 - 0.12 * i, 0.02, 0.035), (0, -0.715, 1.44 - 0.09 * i), shade if t == 0 else gold)
    # the king, 3.4 tall, hands on the pommel of a sword set point down
    first = len(PARTS)
    def ball(r, loc, m, scale=(1, 1, 1), n=10):
        o = lathe([(r * math.sin(PI * j / 6) + 0.0005, -r * math.cos(PI * j / 6)) for j in range(7)], (0, 0, 0), m, n)
        o.location, o.scale = loc, scale
        return o
    def limb(p, q, r0, r1, m, n=9):
        p, q = Vector(p), Vector(q)
        o = lathe([(r0, 0), (r1, (q - p).length)], (0, 0, 0), m, n)
        o.matrix_world = Matrix.Translation(p) @ (q - p).to_track_quat("Z", "Y").to_matrix().to_4x4()
        return o
    n = 20  # the robe, its hem in folds
    rings = [(0.0, 0.5, 0.42, 0.14), (0.1, 0.49, 0.41, 0.14), (0.7, 0.41, 0.34, 0.1), (1.25, 0.34, 0.27, 0.04), (1.42, 0.33, 0.25, 0.0)]
    vs = [((rx * (1 + f * math.cos(5 * a))) * math.cos(a), (ry * (1 + f * math.cos(5 * a))) * math.sin(a), z) for z, rx, ry, f in rings for a in (2 * PI * i / n + 0.1 for i in range(n))]
    mesh("robe", vs, [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(4) for i in range(n)] + [tuple(range(n)), tuple(range(4 * n, 5 * n))], pale)
    lathe([(0.34, 1.36), (0.36, 1.4), (0.36, 1.48), (0.34, 1.52)], (0, 0, 0), gold, 14).scale = (1, 0.78, 1)
    o = lathe([(0.33, 1.46), (0.38, 1.75), (0.45, 2.05), (0.42, 2.24), (0.22, 2.38), (0.13, 2.44)], (0, 0, 0), pale, 14)
    o.scale = (1, 0.68, 1)
    for s in (-1, 1):
        extrude([(s * 0.05, 1.5), (s * 0.12, 1.5), (s * 0.3, 2.28), (s * 0.18, 2.3)], 0.05, (0, -0.295, 0), shade)  # the stole
        ball(0.2, (s * 0.44, 0, 2.2), shade, (1.05, 1, 0.85))
        limb((s * 0.46, 0.0, 2.18), (s * 0.5, -0.12, 1.72), 0.15, 0.12, pale)
        ball(0.125, (s * 0.5, -0.12, 1.72), pale)
        limb((s * 0.5, -0.12, 1.72), (s * 0.1, -0.52, 1.72), 0.15, 0.09, pale)
        ball(0.1, (s * 0.065, -0.55, 1.74 + 0.05 * s), pale, (1.1, 0.9, 0.9), 8)
    # cloak falling from the shoulders to the plinth
    m, spans = 12, [(2.3, 0.36, 0.2), (2.05, 0.54, 0.3), (1.3, 0.6, 0.42), (0.5, 0.7, 0.56), (0.0, 0.76, 0.62)]
    arc = lambda j: PI * (0.02 + 0.96 * j / m)
    cl = lambda k, j, d: ((spans[k][1] - d) * math.cos(arc(j)) * (1 + 0.05 * k / 4 * math.cos(j * PI)), (spans[k][2] - d) * math.sin(arc(j)) * (1 + 0.1 * k / 4 * math.cos(j * PI)), spans[k][0])
    vs = [cl(k, j, d) for d in (0, 0.07) for k in range(5) for j in range(m + 1)]
    q, w = 5 * (m + 1), m + 1
    fs = [(d + k * w + j, d + k * w + j + 1, d + (k + 1) * w + j + 1, d + (k + 1) * w + j) for d in (0, q) for k in range(4) for j in range(m)]
    fs += [(k * w + j, (k + 1) * w + j, q + (k + 1) * w + j, q + k * w + j) for k in range(4) for j in (0, m)] + [(k * w + j, k * w + j + 1, q + k * w + j + 1, q + k * w + j) for k in (0, 4) for j in range(m)]
    mesh("cloak", vs, fs, shade)
    lathe([(0.3, 2.24), (0.34, 2.3), (0.3, 2.4), (0.17, 2.44)], (0, 0.02, 0), shade, 12).scale = (1.1, 0.8, 1)  # ermine collar
    # head, beard, hair and crown
    limb((0, 0, 2.38), (0, -0.01, 2.6), 0.12, 0.11, pale)
    ball(0.2, (0, -0.02, 2.74), pale, (0.92, 1, 1.12))
    ball(0.215, (0, 0.045, 2.72), shade, (1, 0.95, 1.15))
    mesh("beard", [(-0.15, -0.13, 2.72), (0.15, -0.13, 2.72), (0.12, -0.24, 2.6), (-0.12, -0.24, 2.6), (0, -0.25, 2.36), (0, -0.1, 2.44), (0, -0.25, 2.66)],
         [(0, 3, 6), (6, 2, 1), (3, 4, 6), (6, 4, 2), (0, 5, 4, 3), (1, 2, 4, 5), (0, 6, 1), (0, 1, 5)], shade)
    mesh("nose", [(-0.03, -0.2, 2.68), (0.03, -0.2, 2.68), (0, -0.26, 2.69), (0, -0.2, 2.8)], [(0, 1, 2), (0, 2, 3), (1, 3, 2), (0, 3, 1)], pale)
    for s in (-1, 1):
        bar((0.085, 0.03, 0.028), (s * 0.075, -0.205, 2.805), shade, (0, s * 0.18, 0))
        bar((0.05, 0.02, 0.022), (s * 0.075, -0.206, 2.765), mat("eye", "#6f695d"))
    lathe([(0.215, 2.85), (0.235, 2.86), (0.24, 2.95), (0.215, 2.95)], (0, 0.01, 0), gold, 14)
    for i in range(7):
        a = 2 * PI * i / 7 - PI / 2
        o = extrude([(-0.075, 0), (0.075, 0), (0.045, 0.1), (0, 0.23), (-0.045, 0.1)], 0.03, (0, 0, 0), gold)
        o.matrix_world = Matrix.Translation((0.228 * math.cos(a), 0.01 + 0.228 * math.sin(a), 2.93)) @ Matrix.Rotation(a + PI / 2, 4, "Z") @ Matrix.Rotation(0.12, 4, "X")
        sphere(0.032, (0.255 * math.cos(a), 0.01 + 0.255 * math.sin(a), 3.17), gold)
    # the sword
    extrude([(-0.06, 1.48), (-0.05, 0.12), (0, 0.0), (0.05, 0.12), (0.06, 1.48)], 0.035, (0, -0.56, 0), gold)
    box((0.54, 0.08, 0.075), (0, -0.56, 1.51), gold, 0.015, segments=1)
    lathe([(0.035, 1.54), (0.035, 1.84)], (0, -0.56, 0), shade, 7)
    ball(0.065, (0, -0.56, 1.88), gold, n=8)
    bpy.context.view_layer.update()
    M = Matrix.Translation((0, 0.08, 2.42)) @ Matrix.Scale(1.12, 4)
    for o in PARTS[first:]:
        o.matrix_world = M @ o.matrix_world


CITY = {"townhouse_a": townhouse_a, "townhouse_b": townhouse_b, "townhouse_c": townhouse_c, "townhouse_d": townhouse_d, "stable": stable, "windmill": windmill, "monument": monument}
town.BUILD.update(CITY)
town.TILES.update({**{n: (4, 4) for n in CITY}, "stable": (8, 5)})
town.SEED.update({n: 3 + sum(map(ord, n)) % 50 for n in CITY})


# ------------------------------------------------------------------ the far version

FAR = {"townhouse_a": 400, "townhouse_b": 400, "townhouse_c": 400, "townhouse_d": 400, "stable": 950, "windmill": 700}


def visible_lod(name, budget):
    """Collapsing a house of separate boxes eats its window bars and gable steps. Keep instead the faces
    that show most from the street and the air, exactly as they are, and drop the rest."""
    obj, lod = bpy.data.objects[name], bpy.data.objects[f"{name}_lod"]
    me = obj.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    views = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) for e in (0.12, 0.6) for a in (2 * PI * (i + 0.5) / 12 for i in range(12))]
    score = []
    for p in me.polygons:
        pts = [p.center] + [p.center.lerp(me.vertices[v].co, 0.8) for v in p.vertices]
        seen = sum(p.normal.dot(d) for d in views if p.normal.dot(d) > 0.05 for q in pts if tree.ray_cast(q + p.normal * 1e-3, d)[0] is None)
        score.append((p.area * seen / len(pts) / (len(p.vertices) - 2), p.index))
    closes = me.attributes.get("closes")
    keep = {i for i, a in enumerate(closes.data) if a.value} if closes else set()
    n = sum(len(me.polygons[i].vertices) - 2 for i in keep)
    for s, i in sorted(score, reverse=True):
        k = len(me.polygons[i].vertices) - 2
        if s > 0 and i not in keep and n + k <= budget:
            keep.add(i)
            n += k
    far = me.copy()
    bm = bmesh.new()
    bm.from_mesh(far)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bm.to_mesh(far)
    bm.free()
    lod.data = far


def export(name):
    """town.export(), with the far version swapped before the file is packed."""
    pack = KIT["quantize_glb"]

    def repack(path):
        visible_lod(name, FAR[name])
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                                  export_image_format="JPEG", export_jpeg_quality=86)
        pack(path)
    try:
        if name in FAR:
            KIT["quantize_glb"] = repack
        town.export(name)
    finally:
        KIT["quantize_glb"] = pack


# ------------------------------------------------------------------ previews

def sheet(name):
    town.scene_setup()
    w, d = town.TILES[name]
    town.ground(w + 2, d + 2)
    town.build(name)
    town.figure(-w / 2 - 0.45, -d / 2 - 0.4)
    k = {"stable": 1.15, "windmill": 1.35, "monument": 1.05}.get(name, 1.1)
    z = {"stable": 1.9, "windmill": 3.9}.get(name, 3.0)
    town.shoot(f"{name}.png", (-6.2 * k, -11.5 * k, 5.6 * k), (0, 0, z), (900, 900), lens=46)


def row():
    """Six exported houses shoulder to shoulder; behind them the same six in their far versions."""
    town.scene_setup()
    town.ground(26, 6)
    for i, name in enumerate(("townhouse_a", "townhouse_c", "townhouse_b", "townhouse_d", "townhouse_a", "townhouse_b")):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(HERE.parents[1] / f"game/assets3d/{name}.glb"))
        for o in set(bpy.data.objects) - before:
            if o.parent is None:
                o.location.x += -10 + i * 4
            if o.name.split(".")[0].endswith("_glow"):
                far = o.copy()
                bpy.context.collection.objects.link(far)
                far.location.y += 60
            elif o.name.split(".")[0].endswith("_lod"):
                o.location.y += 60
    for x in (-8, 0, 8):
        town.figure(x, -2.9)
    town.shoot("row.png", (-5, -23, 6.5), (0, 0, 2.8), (1700, 640), lens=33)
    town.shoot("row_lod.png", (-5, 37, 6.5), (0, 60, 2.8), (1700, 640), lens=33)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in ARGS[1:] or [*CITY, *(["row"] if STILLS else [])]:
        if n == "row":
            row()
        elif STILLS:
            sheet(n)
        else:
            export(n)
