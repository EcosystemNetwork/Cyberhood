"""The game's UI art, modelled and rendered in Blender: one icon per item and HUD symbol, plus
the panel frames and the minimap bezel. Everything shares one light rig and one material set, so
the interface looks like it belongs to the 3D world.

    blender -b -P tools/blender/ui_icons.py -- <raw_dir> [name ...]    # RGBA renders, 256 px
    python3 tools/ui/pack_icons.py <raw_dir>                           # outline, shrink, .webp

An icon is a function decorated with @icon(...): it builds parts around the origin (Z up, seen
from -Y) and the camera frames whatever it built. `tilt` leans the whole thing to the right
(weapons), `az` / `el` turn the camera. With no names, all of them are rendered.
Icons named after an item id are used by game/world3d (iconOf); ui_* are HUD symbols.
"""
import math
import random
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(ARGS[0] if ARGS else ".").resolve()
ONLY = set(ARGS[1:])
PARTS, MATS, ICONS = [], {}, {}


def icon(name=None, tilt=0, az=22, el=20, size=256, pad=1.08):
    def reg(fn):
        ICONS[name or fn.__name__] = (fn, dict(tilt=tilt, az=az, el=el, size=size, pad=pad))
        return fn
    return reg


def hexc(h):
    h = h.lstrip("#")
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [1]


# ------------------------------------------------------------------ studio

def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"  # asking Cycles to list GPUs crashes Blender 5.2.1 on the dev machine (oneAPI probe)
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces = 40, True, 4
    s.render.film_transparent = True
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGBA"
    s.view_settings.view_transform = "Standard"
    # sky: light from above, violet from below, so metals have something to reflect
    w = s.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    nt = w.node_tree
    tc, sep, ramp = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "SeparateXYZ", "ValToRGB"))
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[0].position = hexc("#a58cc0"), 0.0
    ramp.color_ramp.elements[1].color, ramp.color_ramp.elements[1].position = hexc("#ffffff"), 0.8
    nt.nodes["Background"].inputs["Strength"].default_value = 0.85
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    s.collection.objects.link(cam)
    s.camera = cam
    for name, loc, energy, size, col in (("key", (-3, -4, 5), 400, 2.5, "#fff4e0"), ("rim", (3.5, 3, 3), 260, 2, "#ffc8f4"), ("fill", (4, -4, 0), 60, 4, "#c8dcff")):
        d = bpy.data.lights.new(name, "AREA")
        d.energy, d.size, d.color = energy, size, hexc(col)[:3]
        o = bpy.data.objects.new(name, d)
        o.parent = cam  # the light stays put on screen whichever way the camera looks
        o.location = Vector((loc[0], loc[2], -loc[1] - 10))
        o.rotation_euler = (Vector((0, 0, -10)) - o.location).to_track_quat("-Z", "Y").to_euler()
        s.collection.objects.link(o)
    return s, cam


SCENE = studio()  # resets the file, so it runs before any material is made


# ------------------------------------------------------------------ materials

def M(color, rough=0.45, metal=0.0, emit=0.0, tex=None, scale=6.0):
    """A material by colour. tex: wood (grain), chain (mail links), scales, noise."""
    key = (color, rough, metal, emit, tex, scale)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(color)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexc(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = hexc(color)
        b.inputs["Emission Strength"].default_value = emit
    if tex:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        kind = {"wood": "ShaderNodeTexWave", "noise": "ShaderNodeTexNoise"}.get(tex, "ShaderNodeTexVoronoi")
        t = nt.nodes.new(kind)
        t.inputs["Scale"].default_value = scale
        if tex == "wood":
            t.bands_direction = "X"
            t.inputs["Distortion"].default_value = 5
        nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        k = 0.45 if tex in ("chain", "scales") else 0.7
        c = hexc(color)
        dark, light = [x * k for x in c[:3]] + [1], [min(1, x * 1.1) for x in c[:3]] + [1]
        if tex in ("chain", "scales"):
            dark, light = light, dark
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.25, 0.6
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = dark, light
        nt.links.new(t.outputs["Distance" if tex in ("chain", "scales") else "Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    MATS[key] = m
    return m


STEEL = M("#e2eaf6", 0.26, 0.4)
IRON = M("#a3afc4", 0.32, 0.4)
DARK = M("#3a3d4c", 0.4, 0.3)
GOLD = M("#ffc23a", 0.25, 0.5)
BRONZE = M("#c87a34", 0.35, 0.45)
WOOD = M("#9a5e34", 0.6, tex="wood", scale=2.5)
DKWOOD = M("#6b3d22", 0.6, tex="wood", scale=2.5)
LEATHER = M("#8a4f2a", 0.55)
DKLEATHER = M("#5c3219", 0.55)
CREAM = M("#fff1cf", 0.6)
WHITE = M("#ffffff", 0.4)
BLACK = M("#17101f", 0.3)
RED = M("#e63c3c", 0.4)
BLUE = M("#3f7fe8", 0.4)
GREEN = M("#4fae3c", 0.5)
LEAF = M("#5cc244", 0.5)
PURPLE = M("#8a4be0", 0.45)
PINK = M("#ff5fae", 0.4)


# ------------------------------------------------------------------ geometry

def add(me, m, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, bevel=0, seg=3, sub=0):
    o = bpy.data.objects.new("p", me)
    o.location, o.rotation_euler = loc, [radians(a) for a in rot]
    bpy.context.collection.objects.link(o)
    me.materials.append(m)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method, b.harden_normals = bevel, seg, "ANGLE", True
    if sub:
        s = o.modifiers.new("s", "SUBSURF")
        s.levels = s.render_levels = sub
    PARTS.append(o)
    return o


def from_bm(fn):
    me, bm = bpy.data.meshes.new("m"), bmesh.new()
    fn(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


def poly(vs, fs):
    def f(bm):
        v = [bm.verts.new(p) for p in vs]
        for x in fs:
            bm.faces.new([v[i] for i in x])
    return from_bm(f)


def ball(r, loc, m, scale=(1, 1, 1), rot=(0, 0, 0)):
    o = add(from_bm(lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=r)), m, loc, rot)
    o.scale = scale
    return o


def rbox(size, loc, m, bevel=0.05, rot=(0, 0, 0)):
    def f(bm):
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            v.co = Vector(v.co[i] * size[i] for i in range(3))
    return add(from_bm(f), m, loc, rot, True, min(bevel, min(size) * 0.49))


def lathe(prof, m, loc=(0, 0, 0), rot=(0, 0, 0), n=48, scale=(1, 1, 1), smooth=True, bevel=0):
    """Turned shape from (radius, z) points, bottom to top; capped. Round shapes get their profile's corners cut."""
    for _ in range(2 if smooth and n > 12 and len(prof) > 3 else 0):
        cut = [prof[0]]
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            cut += [(r0 * 0.75 + r1 * 0.25, z0 * 0.75 + z1 * 0.25), (r0 * 0.25 + r1 * 0.75, z0 * 0.25 + z1 * 0.75)]
        prof = cut + [prof[-1]]
    vs = [(max(r, 1e-4) * cos(2 * pi * i / n), max(r, 1e-4) * sin(2 * pi * i / n), z) for r, z in prof for i in range(n)]
    fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(prof) - 1) for i in range(n)]
    fs += [tuple(range(n)), tuple(range((len(prof) - 1) * n, len(prof) * n))]
    o = add(poly(vs, fs), m, loc, rot, smooth, bevel)
    o.scale = scale
    if smooth and not bevel:
        e = o.modifiers.new("e", "EDGE_SPLIT")
        e.split_angle = radians(38)
    return o


def cyl(r, h, loc, m, rot=(0, 0, 0), r2=None, bevel=0.03, n=40):
    return lathe([(r, -h / 2), (r if r2 is None else r2, h / 2)], m, loc, rot, n, bevel=min(bevel, h * 0.45))


def cone(r, h, loc, m, rot=(0, 0, 0), n=24):
    return lathe([(r, 0), (r * 0.52, h * 0.5), (0.004, h)], m, loc, rot, n)


def plate(outline, depth, m, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.03, seg=3):
    """A flat (x, z) outline with thickness along Y."""
    n = len(outline)
    vs = [(x, y, z) for y in (-depth / 2, depth / 2) for x, z in outline]
    fs = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return add(poly(vs, fs), m, loc, rot, True, min(bevel, depth * 0.48), seg)


def tube(pts, r, m, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, closed=False):
    """Rounded tube through points; r is one radius or one per point."""
    cu = bpy.data.curves.new("c", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 6, True
    sp = cu.splines.new("NURBS" if smooth else "POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1)
        sp.points[i].radius = r[i] if isinstance(r, (list, tuple)) else r
    sp.use_cyclic_u = closed
    if smooth:
        sp.order_u, sp.use_endpoint_u, sp.resolution_u = min(4, len(pts)), not closed, 10
    o = bpy.data.objects.new("t", cu)
    o.location, o.rotation_euler = loc, [radians(a) for a in rot]
    bpy.context.collection.objects.link(o)
    cu.materials.append(m)
    PARTS.append(o)
    return o


def ring(R, r, loc, m, rot=(90, 0, 0), scale=(1, 1, 1)):
    n, k = 56, 14
    vs = [((R + r * cos(b)) * cos(a), (R + r * cos(b)) * sin(a), r * sin(b)) for a in (2 * pi * i / n for i in range(n)) for b in (2 * pi * j / k for j in range(k))]
    fs = [(i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(n) for j in range(k)]
    o = add(poly(vs, fs), m, loc, rot)
    o.scale = scale
    return o


def gem(r, h, loc, m, n=6, rot=(0, 0, 0), girdle=0.62):
    return lathe([(0.01, 0), (r, h * girdle), (r * 0.6, h)], m, loc, rot, n, smooth=False)


def crystal(r, h, loc, m, rot=(0, 0, 0)):
    return lathe([(r * 0.7, 0), (r, h * 0.6), (0.01, h)], m, loc, rot, 6, smooth=False)


def circle(r, n=40, cx=0, cz=0, a0=0, a1=360):
    full = abs(a1 - a0) >= 360
    return [(cx + r * cos(radians(a0 + (a1 - a0) * i / (n if full else n - 1))), cz + r * sin(radians(a0 + (a1 - a0) * i / (n if full else n - 1)))) for i in range(n)]


def star(r, r2, n=5, cx=0, cz=0):
    return [(cx + (r if i % 2 == 0 else r2) * sin(pi * i / n), cz + (r if i % 2 == 0 else r2) * cos(pi * i / n)) for i in range(2 * n)]


def grouped(fn, loc=(0, 0, 0), rot=(0, 0, 0), s=1.0):
    """Runs fn, then places everything it built."""
    first = len(PARTS)
    fn()
    bpy.context.view_layer.update()
    X = Matrix.Translation(loc) @ Euler([radians(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Scale(s, 4)
    for o in PARTS[first:]:
        o.matrix_world = X @ o.matrix_world


def blade(rows, thick, m):
    """Diamond-section blade: rows of (z, centre x, half width); the last row is the point."""
    vs, fs = [], []
    for z, x, w in rows:
        vs += [(x - w, 0, z), (x, -thick, z), (x + w, 0, z), (x, thick, z)]
    for k in range(len(rows) - 1):
        for i in range(4):
            fs.append((k * 4 + i, k * 4 + (i + 1) % 4, k * 4 + 4 + (i + 1) % 4, k * 4 + 4 + i))
    fs += [(0, 1, 2, 3), tuple(len(vs) - 4 + i for i in range(4))]
    return add(poly(vs, fs), m, smooth=False)


BOLT = [(0.12, 0.62), (-0.34, -0.06), (-0.04, -0.06), (-0.16, -0.62), (0.36, 0.14), (0.06, 0.14), (0.3, 0.62)]


def bolt(s, loc, m, depth=0.16, rot=(0, 0, 0)):
    return plate([(x * s, z * s) for x, z in BOLT], depth * s * 1.6, m, loc, rot, 0.04 * s)


FLAME = [(0, -0.5), (-0.3, -0.42), (-0.44, -0.16), (-0.4, 0.12), (-0.26, 0.34), (-0.24, 0.14), (-0.12, 0.3), (-0.04, 0.72), (0.14, 0.5), (0.24, 0.26), (0.3, 0.38), (0.42, 0.08), (0.43, -0.18), (0.3, -0.42)]
F1, F2, F3 = M("#ff5a1f", 0.5, emit=0.45), M("#ffa51f", 0.5, emit=0.55), M("#ffe98a", 0.5, emit=0.7)


def flame(s, loc, c=(F1, F2, F3)):
    x, y, z = loc
    for k, (m, d) in enumerate(zip(c, (0.3, 0.42, 0.52))):
        q = s * (1 - 0.3 * k)
        plate([(a * q, b * q) for a, b in FLAME], d * s, m, (x, y, z - 0.09 * s * k), bevel=0.09 * s, seg=4)


def eyes(loc, r, gap, m=None, shine=True):
    x, y, z = loc
    for s in (-1, 1):
        ball(r, (x + s * gap, y, z), m or BLACK, (0.85, 0.5, 1.15))
        if shine:
            ball(r * 0.36, (x + s * gap - r * 0.22, y - r * 0.48, z + r * 0.45), M("#ffffff", 0.3, emit=0.6))


def smile(loc, w, m=BLACK, r=0.02):
    x, y, z = loc
    tube([(x - w, y, z), (x - w * 0.5, y - 0.01, z - w * 0.6), (x + w * 0.5, y - 0.01, z - w * 0.6), (x + w, y, z)], r, m)


# ------------------------------------------------------------------ weapons

def hilt(z, guard, grip, pommel, w=0.34, gm=None):
    rbox((w * 2, 0.16, 0.13), (0, 0, z), guard, 0.05)
    for s in (-1, 1):
        ball(0.095, (s * w, 0, z), guard)
    cyl(0.075, 0.42, (0, 0, z - 0.27), grip)
    for i in range(3):
        ring(0.075, 0.018, (0, 0, z - 0.16 - i * 0.1), guard, (0, 0, 0))
    ball(0.115, (0, 0, z - 0.53), pommel)
    if gm:
        gem(0.1, 0.12, (0, -0.06, z), gm, 8, (90, 0, 0))


@icon(tilt=42, az=14, el=12)
def iron_sword():
    blade([(0, 0, 0.17), (1.05, 0, 0.15), (1.38, 0, 0.002)], 0.07, STEEL)
    hilt(-0.03, GOLD, LEATHER, GOLD)


@icon(tilt=42, az=14, el=12)
def ember_blade():
    blade([(0, 0, 0.19), (0.3, 0, 0.14), (0.75, 0, 0.19), (1.1, 0, 0.15), (1.42, 0, 0.002)], 0.075, M("#ff7a1f", 0.3, emit=0.35))
    blade([(0, 0, 0.07), (0.8, 0, 0.07), (1.15, 0, 0.002)], 0.12, M("#ffe27a", 0.3, emit=0.7))
    hilt(-0.03, GOLD, M("#7a1f16"), RED, 0.36, M("#ff3a2a", 0.15, emit=0.3))


@icon(tilt=42, az=14, el=12)
def void_blade():
    blade([(0, 0, 0.18), (0.25, 0.05, 0.16), (0.5, -0.04, 0.17), (0.78, 0.05, 0.15), (1.08, -0.02, 0.12), (1.42, 0.04, 0.002)], 0.08, M("#9a5cff", 0.22, 0.2, 0.25))
    blade([(0, 0, 0.05), (0.25, 0.05, 0.05), (0.5, -0.04, 0.05), (0.78, 0.05, 0.045), (1.1, 0, 0.002)], 0.12, M("#f0c8ff", 0.3, emit=0.9))
    hilt(-0.03, M("#37224f", 0.35, 0.4), M("#1f1430"), PURPLE, 0.36, M("#e07aff", 0.15, emit=0.6))
    for s in (-1, 1):
        cone(0.08, 0.26, (s * 0.38, 0, -0.03), M("#37224f", 0.35, 0.4), (0, s * 40, 0))


@icon(tilt=42, az=14, el=12)
def cutlass():
    blade([(0, 0, 0.13), (0.35, -0.03, 0.16), (0.75, 0.0, 0.19), (1.05, 0.12, 0.17), (1.35, 0.34, 0.002)], 0.06, STEEL)
    hilt(-0.03, GOLD, DKLEATHER, GOLD, 0.24)
    tube([(0.24, 0, -0.03), (0.42, 0, -0.18), (0.38, 0, -0.48), (0.08, 0, -0.56)], 0.045, GOLD)


@icon(tilt=42, az=14, el=12)
def shadow_dagger():
    blade([(0, 0, 0.17), (0.35, 0, 0.19), (0.8, 0, 0.002)], 0.08, M("#5a5f86", 0.25, 0.5))
    blade([(0.02, 0, 0.05), (0.55, 0, 0.002)], 0.115, M("#b58aff", 0.3, emit=0.6))
    hilt(-0.03, DARK, M("#43235e"), PURPLE, 0.26)


@icon(tilt=40, az=14, el=12)
def trident():
    T = M("#2ba6b0", 0.35, 0.3)
    cyl(0.055, 1.7, (0, 0, -0.55), T)
    lathe([(0.06, 0.1), (0.13, 0.17), (0.13, 0.27), (0.06, 0.34)], GOLD)
    for s in (-1, 1):
        tube([(0, 0, 0.3), (s * 0.3, 0, 0.3), (s * 0.34, 0, 0.52), (s * 0.3, 0, 0.8)], 0.055, GOLD)
        blade([(0.76, s * 0.3, 0.07), (0.86, s * 0.3, 0.12), (1.08, s * 0.28, 0.002)], 0.05, GOLD)
    cyl(0.055, 0.6, (0, 0, 0.6), GOLD)
    blade([(0.88, 0, 0.07), (0.98, 0, 0.14), (1.28, 0, 0.002)], 0.06, GOLD)
    ball(0.09, (0, 0, -1.4), GOLD)


@icon(az=14, el=14, tilt=-12)
def boomerang():
    pts = [(-0.02, 0.62), (0.16, 0.6), (0.2, 0.42), (0.14, 0.02), (-0.02, -0.18), (-0.62, -0.32), (-0.76, -0.22), (-0.72, -0.06), (-0.26, 0.06), (-0.12, 0.2)]
    plate(pts, 0.17, WOOD, bevel=0.075, seg=5)
    for loc, a in (((0.09, -0.02, 0.45), 8), ((-0.58, -0.02, -0.18), -76)):
        rbox((0.29, 0.19, 0.08), loc, RED, 0.03, (0, a, 0))
        rbox((0.285, 0.185, 0.04), (loc[0] + 0.08 * sin(radians(a)) * 1.1, loc[1], loc[2] - 0.09 * cos(radians(a))), CREAM, 0.018, (0, a, 0))


def shaft(L, m, r=0.06):
    tube([(0.015, 0, -L), (-0.02, 0, -L * 0.6), (0.02, 0, -L * 0.3), (0, 0, 0)], [r * 0.85, r, r, r * 1.1], m)


@icon(tilt=42, az=14, el=12)
def apprentice_wand():
    shaft(0.95, WOOD, 0.07)
    lathe([(0.07, -0.08), (0.13, 0), (0.1, 0.07)], GOLD)
    ball(0.2, (0, 0, 0.2), M("#4cc6ff", 0.12, emit=0.25))
    ball(0.045, (-0.09, -0.16, 0.3), M("#ffffff", 0.2, emit=1))


@icon(tilt=42, az=14, el=12)
def fire_wand():
    shaft(0.95, DKWOOD, 0.07)
    lathe([(0.07, -0.08), (0.14, 0), (0.1, 0.07)], GOLD)
    flame(0.55, (0, 0, 0.28))


@icon(tilt=42, az=14, el=12)
def ice_wand():
    shaft(0.95, M("#d9ecfa", 0.3), 0.07)
    lathe([(0.07, -0.08), (0.14, 0), (0.1, 0.07)], STEEL)
    I, J = M("#7fdcff", 0.12, emit=0.2), M("#d4f6ff", 0.12, emit=0.3)
    crystal(0.13, 0.62, (0, 0, 0.02), J)
    for s in (-1, 1):
        crystal(0.09, 0.42, (s * 0.05, 0, 0.03), I, (0, s * 42, 0))
        crystal(0.07, 0.3, (s * 0.04, -0.06, 0.03), I, (22, s * 20, 0))


@icon(tilt=38, az=14, el=12)
def oak_staff():
    shaft(1.35, WOOD, 0.08)
    tube([(0, 0, -0.1), (-0.2, 0, 0.1), (-0.26, 0, 0.4), (0.0, 0, 0.6), (0.24, 0, 0.42), (0.16, 0, 0.22)], [0.09, 0.085, 0.075, 0.065, 0.05, 0.025], WOOD)
    ball(0.16, (-0.02, 0, 0.32), M("#4f8cff", 0.12, emit=0.3))
    plate([(0, 0), (0.12, 0.08), (0.24, 0), (0.12, -0.08)], 0.04, LEAF, (0.06, -0.05, -0.35), (0, 30, 0), 0.015)


@icon(tilt=38, az=14, el=12)
def thunder_staff():
    shaft(1.35, M("#4c4f66", 0.4, 0.3), 0.07)
    lathe([(0.07, -0.1), (0.15, 0), (0.1, 0.08)], GOLD)
    for s in (-1, 1):
        tube([(0, 0, 0), (s * 0.26, 0, 0.08), (s * 0.34, 0, 0.35), (s * 0.24, 0, 0.6)], [0.06, 0.055, 0.045, 0.015], GOLD)
    bolt(0.6, (0, -0.02, 0.42), M("#ffe23a", 0.3, emit=0.55))


@icon(tilt=38, az=14, el=12)
def inferno_staff():
    shaft(1.35, M("#5c1f1a", 0.5, tex="wood", scale=2.5), 0.08)
    for z in (-0.25, -0.75):
        ring(0.09, 0.03, (0, 0, z), GOLD, (0, 0, 0))
    lathe([(0.08, -0.1), (0.19, 0.02), (0.13, 0.1)], GOLD)
    for s in (-1, 1):
        tube([(0, 0, 0), (s * 0.3, 0, 0.06), (s * 0.38, 0, 0.32), (s * 0.24, 0, 0.5)], [0.07, 0.065, 0.05, 0.012], GOLD)
    flame(0.78, (0, -0.02, 0.45))


@icon(tilt=38, az=14, el=12)
def moon_staff():
    shaft(1.3, M("#4a4470", 0.4, 0.2), 0.065)
    lathe([(0.07, -0.06), (0.12, 0), (0.08, 0.08)], STEEL)
    tube([(0.36 * sin(radians(a)), 0, 0.42 - 0.36 * cos(radians(a))) for a in range(-215, 36, 25)], [0.012, 0.05, 0.08, 0.1, 0.11, 0.115, 0.11, 0.1, 0.08, 0.05, 0.012], M("#e6eaff", 0.2, 0.35, 0.12))
    ball(0.15, (0.04, 0, 0.42), M("#b8a0ff", 0.12, emit=0.5))
    for x, z in ((0.34, 0.72), (0.42, 0.42)):
        plate(star(0.08, 0.035, 4, x, z), 0.04, WHITE, bevel=0.01)


@icon(tilt=42, az=14, el=12)
def sunblade():
    blade([(0, 0, 0.2), (0.7, 0, 0.18), (1.1, 0, 0.17), (1.45, 0, 0.002)], 0.075, M("#ffc83a", 0.22, 0.3, 0.2))
    blade([(0, 0, 0.07), (0.95, 0, 0.06), (1.2, 0, 0.002)], 0.12, M("#fff3c0", 0.3, emit=0.7))
    hilt(-0.03, GOLD, M("#8a2f1a"), GOLD, 0.32)
    for i in range(8):
        plate([(-0.05, 0.14), (0.05, 0.14), (0, 0.27)], 0.08, M("#ffdf6a", 0.25, 0.3), (0, -0.05, -0.03), (0, 45 * i, 0), 0.012)
    ball(0.15, (0, -0.07, -0.03), M("#ff9a2a", 0.15, emit=0.4), (1, 0.7, 1))


@icon(tilt=38, az=14, el=12)
def copper_axe():
    C = M("#e08848", 0.28, 0.45)
    tube([(0, 0, -1.05), (0.03, 0, -0.4), (0, 0, 0.42)], [0.075, 0.065, 0.075], WOOD)
    plate([(0.04, 0.2), (0.3, 0.26), (0.58, 0.46), (0.68, 0.12), (0.66, -0.2), (0.52, -0.44), (0.28, -0.12), (0.04, -0.08)], 0.14, C, (0, 0, 0.12), bevel=0.05)
    plate([(0.55, 0.42), (0.6, 0.45), (0.7, 0.12), (0.68, -0.2), (0.56, -0.42), (0.52, -0.38), (0.6, 0.0)], 0.06, M("#ffd0a0", 0.25, 0.4), (0.02, 0, 0.12), bevel=0.02)
    rbox((0.24, 0.22, 0.36), (-0.02, 0, 0.18), M("#a85a28", 0.35, 0.4), 0.05)
    ball(0.1, (0, 0, -1.06), C)
    for z in (-0.86, -0.76):
        ring(0.075, 0.025, (0.005, 0, z), LEATHER, (0, 0, 0))


@icon(tilt=36, az=20, el=14)
def war_hammer():
    cyl(0.08, 1.4, (0, 0, -0.45), DKWOOD)
    rbox((0.86, 0.42, 0.42), (0, 0, 0.32), IRON, 0.06)
    for s in (-1, 1):
        rbox((0.16, 0.52, 0.52), (s * 0.42, 0, 0.32), STEEL, 0.06)
    rbox((0.16, 0.46, 0.46), (0, 0, 0.32), GOLD, 0.03)
    gem(0.12, 0.1, (0, -0.22, 0.32), M("#6fd8ff", 0.12, emit=0.4), 6, (90, 0, 0))
    ball(0.13, (0, 0, -1.17), GOLD)
    for z in (-1.0, -0.88, -0.76):
        ring(0.085, 0.028, (0, 0, z), LEATHER, (0, 0, 0))


@icon(tilt=30, az=12, el=12)
def garden_scythe():
    tube([(0.02, 0, -1.15), (-0.03, 0, -0.4), (0.0, 0, 0.62)], [0.06, 0.055, 0.06], WOOD)
    cyl(0.045, 0.26, (0.12, 0, -0.3), WOOD, (0, 90, 0))
    plate([(-0.06, 0.6), (-0.02, 0.76), (0.4, 0.74), (0.8, 0.5), (0.98, 0.16), (0.7, 0.38), (0.38, 0.52), (0.08, 0.56)], 0.07, STEEL, bevel=0.028)
    rbox((0.17, 0.17, 0.24), (0, 0, 0.62), IRON, 0.04)
    for z in (-0.98, -0.88):
        ring(0.06, 0.022, (0.01, 0, z), GREEN, (0, 0, 0))


@icon(tilt=40, az=14, el=12)
def crystal_spear():
    cyl(0.055, 1.7, (0, 0, -0.55), M("#54506a", 0.35, 0.3))
    lathe([(0.06, 0.18), (0.14, 0.26), (0.12, 0.36), (0.06, 0.42)], GOLD)
    I = M("#5fdcff", 0.1, emit=0.3)
    lathe([(0.05, 0.36), (0.19, 0.66), (0.002, 1.35)], I, n=6, smooth=False)
    for s in (-1, 1):
        crystal(0.075, 0.42, (s * 0.09, 0, 0.34), M("#c4f4ff", 0.1, emit=0.35), (0, s * 34, 0))
    ball(0.09, (0, 0, -1.4), GOLD)


def bow(m, tip, wrap, arrow):
    tube([(-0.28, 0, 0.98), (-0.16, 0, 0.9), (0.24, 0, 0.62), (0.4, 0, 0.0), (0.24, 0, -0.62), (-0.16, 0, -0.9), (-0.28, 0, -0.98)], [0.035, 0.05, 0.07, 0.08, 0.07, 0.05, 0.035], m)
    for s in (-1, 1):
        ball(0.06, (-0.27, 0, s * 0.97), tip)
    cyl(0.1, 0.34, (0.29, 0, 0), wrap)
    tube([(-0.27, 0, 0.96), (-0.27, 0, -0.96)], 0.016, WHITE, smooth=False)
    if arrow:
        cyl(0.028, 1.15, (0.1, -0.03, 0), WOOD, (0, 90, 0))
        blade([(0, 0, 0.07), (0.05, 0, 0.11), (0.26, 0, 0.002)], 0.04, STEEL)
        PARTS[-1].location, PARTS[-1].rotation_euler = (0.66, -0.03, 0), (0, pi / 2, 0)
        for s in (-1, 1):
            plate([(0, 0), (0.22, 0), (0.12, s * 0.12), (-0.08, s * 0.12)], 0.03, RED, (-0.46, -0.03, 0), bevel=0.01)


@icon(tilt=30, az=10, el=10)
def hunter_bow():
    bow(WOOD, DKLEATHER, LEATHER, True)


@icon(tilt=30, az=10, el=10)
def composite_bow():
    bow(M("#7a2f22", 0.35), GOLD, DARK, True)
    for z in (0.5, -0.5):
        ring(0.08, 0.03, (0.275, 0, z), GOLD, (0, 25 if z > 0 else -25, 0))


# ------------------------------------------------------------------ off-hand

def disc(R, m, y=0.0, t=0.12, bulge=0.12):
    """A round shield face looking at -Y."""
    return lathe([(R, 0), (R, t * 0.6), (R * 0.75, t * 0.6 + bulge * 0.5), (R * 0.4, t * 0.6 + bulge * 0.9), (0.01, t * 0.6 + bulge)], m, (0, y, 0), (90, 0, 0))


@icon(az=24, el=14)
def wooden_shield():
    cyl(0.72, 0.14, (0, 0, 0), WOOD, (90, 0, 0))
    for x in (-0.36, -0.12, 0.12, 0.36):
        rbox((0.022, 0.02, 2 * math.sqrt(0.7 ** 2 - x * x)), (x, -0.075, 0), DKWOOD, 0.004)
    ring(0.72, 0.085, (0, -0.02, 0), IRON)
    for i in range(8):
        ball(0.04, (0.72 * cos(pi * i / 4 + 0.39), -0.1, 0.72 * sin(pi * i / 4 + 0.39)), STEEL)
    lathe([(0.24, 0), (0.22, 0.06), (0.14, 0.14), (0.01, 0.18)], STEEL, (0, -0.06, 0), (90, 0, 0))


@icon(az=24, el=14)
def iron_buckler():
    disc(0.66, IRON, bulge=0.1)
    ring(0.66, 0.07, (0, -0.04, 0), STEEL)
    ring(0.38, 0.035, (0, -0.14, 0), STEEL)
    lathe([(0.2, 0), (0.18, 0.08), (0.01, 0.2)], GOLD, (0, -0.12, 0), (90, 0, 0))


HEATER = [(-0.6, 0.62), (0, 0.74), (0.6, 0.62), (0.6, 0.05), (0.42, -0.42), (0, -0.82), (-0.42, -0.42), (-0.6, 0.05)]


def scaled(o, s, dz=0):
    return [(x * s, z * s + dz) for x, z in o]


@icon(az=24, el=14)
def aegis():
    plate(HEATER, 0.16, GOLD, bevel=0.06, seg=4)
    plate(scaled(HEATER, 0.8), 0.22, M("#2f6df0", 0.25, 0.2), bevel=0.04)
    ball(0.17, (0, -0.14, 0.08), M("#ffd94a", 0.2, emit=0.35), (1, 0.6, 1))
    for i in range(8):
        plate([(-0.05, 0), (0.05, 0), (0, 0.17)], 0.06, GOLD, (0.22 * sin(pi * i / 4), -0.13, 0.08 + 0.22 * cos(pi * i / 4)), (0, 45 * i, 0), 0.01)


@icon(az=24, el=14)
def bark_shield():
    disc(0.66, M("#9a6a3e", 0.75, tex="wood", scale=3), bulge=0.05)
    ring(0.67, 0.1, (0, -0.02, 0), M("#5e3b20", 0.8, tex="noise", scale=7))
    for a in (0, 120, 240):
        x, z = 0.21 * sin(radians(a)), 0.21 * cos(radians(a))
        ball(0.19, (x, -0.17, z), LEAF, (0.62, 0.3, 1.3), (0, a, 0))
    ball(0.11, (0, -0.22, 0), GOLD, (1, 0.6, 1))
    for x, z in ((-0.62, 0.3), (0.5, -0.5), (0.58, 0.36)):
        ball(0.1, (x, -0.1, z), GREEN, (1.2, 0.6, 0.8))


@icon(az=24, el=14)
def golem_guard():
    R = M("#7a7788", 0.8, tex="noise", scale=4)
    o = [(0.66 * cos(2 * pi * i / 7 + 0.3) * (1 + 0.08 * (i % 2)), 0.8 * sin(2 * pi * i / 7 + 0.3)) for i in range(7)]
    plate(o, 0.24, R, bevel=0.07, seg=2)
    plate(scaled(o, 0.66), 0.38, M("#9a97a8", 0.8, tex="noise", scale=5), bevel=0.05, seg=2)
    C = M("#4fe0ff", 0.12, emit=0.7)
    gem(0.24, 0.2, (0, -0.16, 0), C, 6, (90, 0, 0))
    for a in range(0, 360, 90):
        rbox((0.05, 0.1, 0.22), (0.48 * sin(radians(a + 45)), -0.12, 0.52 * cos(radians(a + 45))), C, 0.02, (0, a + 45, 0))


@icon(az=24, el=14)
def tower_shield():
    o = [(-0.52, 0.8), (0, 0.9), (0.52, 0.8), (0.52, -0.75), (0, -0.9), (-0.52, -0.75)]
    plate(o, 0.16, STEEL, bevel=0.06, seg=4)
    plate(scaled(o, 0.82), 0.22, M("#2c56b0", 0.35, 0.2), bevel=0.04)
    rbox((0.13, 0.1, 1.0), (0, -0.12, 0), GOLD, 0.03)
    rbox((0.56, 0.12, 0.13), (0, -0.125, 0.2), GOLD, 0.03)


@icon(az=24, el=14)
def mirror_shield():
    disc(0.66, M("#a9e4ff", 0.08, 0.35, 0.12), bulge=0.05)
    ring(0.68, 0.1, (0, -0.03, 0), GOLD)
    for x, w in ((-0.14, 0.13), (0.1, 0.05)):
        plate([(x - w, -0.38), (x + 0.0, -0.38), (x + w + 0.3, 0.38), (x + 0.3 - w * 0.2, 0.38)], 0.02, M("#ffffff", 0.2, emit=0.5), (-0.12, -0.125, 0), bevel=0.004)
    for i in range(4):
        gem(0.08, 0.1, (0.68 * cos(pi * i / 2), -0.09, 0.68 * sin(pi * i / 2)), RED, 8, (90, 0, 0))


@icon(az=28, el=20)
def tome_of_sparks():
    P = M("#7a3fd0", 0.45)
    rbox((0.96, 0.24, 1.2), (0.02, 0, 0), CREAM, 0.02)
    for y in (-0.15, 0.15):
        rbox((1.08, 0.07, 1.32), (0, y, 0), P, 0.03)
    rbox((0.1, 0.36, 1.32), (-0.53, 0, 0), M("#5a2ba6", 0.45), 0.045)
    for x in (-1, 1):
        for z in (-1, 1):
            rbox((0.17, 0.1, 0.17), (x * 0.45, -0.155, z * 0.57), GOLD, 0.03)
    bolt(0.68, (0.02, -0.2, 0), M("#ffe23a", 0.3, emit=0.5), 0.1)


@icon(az=24, el=16)
def lantern():
    cyl(0.4, 0.12, (0, 0, -0.52), DARK)
    cyl(0.33, 0.06, (0, 0, -0.43), GOLD)
    cyl(0.29, 0.7, (0, 0, -0.08), M("#ffc94a", 0.2, emit=0.55))
    flame(0.42, (0, -0.26, -0.1), (F2, F3, WHITE))
    for i in range(4):
        a = pi / 4 + i * pi / 2 + 0.2
        cyl(0.035, 0.76, (0.33 * cos(a), 0.33 * sin(a), -0.08), DARK)
    lathe([(0.42, 0.28), (0.4, 0.34), (0.16, 0.52), (0.1, 0.6)], DARK)
    ring(0.17, 0.035, (0, 0, 0.72), GOLD)


@icon(az=18, el=14)
def crystal_orb():
    ball(0.5, (0, 0, 0.18), M("#7d86ff", 0.06, emit=0.14))
    ball(0.34, (0.08, -0.2, 0.1), M("#b9a4ff", 0.3, emit=0.25), (1, 0.98, 1))
    ball(0.1, (-0.2, -0.42, 0.42), M("#ffffff", 0.2, emit=1), (1.3, 0.5, 0.9), (0, -30, 0))
    lathe([(0.46, -0.62), (0.44, -0.52), (0.24, -0.42), (0.3, -0.26), (0.38, -0.2)], GOLD)
    for i in range(6):
        gem(0.05, 0.06, (0.44 * sin(i * pi / 3), -0.44 * cos(i * pi / 3), -0.56), RED, 6, (90, 0, 60 * i))


@icon(az=20, el=24)
def ships_compass():
    cyl(0.68, 0.2, (0, 0, 0), GOLD, (90, 0, 0), bevel=0.07)
    cyl(0.54, 0.05, (0, -0.1, 0), CREAM, (90, 0, 0), bevel=0.01)
    for i in range(12):
        a = pi * i / 6
        rbox((0.03 if i % 3 else 0.05, 0.02, 0.07 if i % 3 else 0.12), (0.45 * sin(a), -0.13, 0.45 * cos(a)), DKLEATHER, 0.005, (0, 30 * i, 0))
    for s, m in ((1, RED), (-1, DARK)):
        plate([(-0.09, 0), (0.09, 0), (0, s * 0.42)], 0.05, m, (0, -0.16, 0), (0, 28, 0), 0.012)
    ball(0.07, (0, -0.19, 0), GOLD)
    ring(0.12, 0.045, (0, 0, 0.8), GOLD)


@icon(az=18, el=14)
def captains_hook():
    lathe([(0.3, -0.72), (0.34, -0.62), (0.28, -0.16), (0.3, -0.1)], LEATHER)
    for z in (-0.62, -0.18):
        ring(0.32 if z < -0.4 else 0.29, 0.05, (0, 0, z), GOLD, (0, 0, 0))
    lathe([(0.26, -0.12), (0.18, 0.02), (0.08, 0.08)], STEEL)
    tube([(0, 0, 0.02), (0, 0, 0.36), (0.04, 0, 0.72), (0.4, 0, 0.86), (0.62, 0, 0.56), (0.46, 0, 0.26), (0.24, 0, 0.36)], [0.085, 0.085, 0.085, 0.08, 0.07, 0.05, 0.012], STEEL)


# ------------------------------------------------------------------ head and eyes

def helm(m, trim):
    lathe([(0.52, -0.5), (0.56, -0.44), (0.58, 0.0), (0.52, 0.28), (0.34, 0.5), (0.01, 0.6)], m, scale=(1, 1.05, 1))
    ring(0.585, 0.05, (0, 0, 0.0), trim, (0, 0, 0), (1, 1.05, 1))
    rbox((0.78, 0.2, 0.15), (0, -0.53, -0.14), BLACK, 0.05)
    rbox((0.13, 0.13, 0.62), (0, -0.63, -0.2), trim, 0.045)
    for x in (-1, 1):
        for z in (-0.3, -0.38):
            ball(0.028, (x * 0.2, -0.545, z), BLACK)


@icon(az=24, el=12)
def iron_helm():
    helm(IRON, STEEL)
    tube([(0, -0.38, 0.52), (0, -0.2, 0.86), (0, 0.25, 0.86), (0, 0.62, 0.4)], [0.05, 0.13, 0.14, 0.05], RED)


@icon(az=20, el=12)
def horned_helm():
    helm(IRON, GOLD)
    for s in (-1, 1):
        cyl(0.17, 0.14, (s * 0.56, 0, 0.16), GOLD, (0, 90, 0))
        tube([(s * 0.56, 0, 0.16), (s * 0.92, 0, 0.16), (s * 1.02, 0, 0.5), (s * 0.84, 0, 0.92)], [0.14, 0.125, 0.085, 0.01], CREAM)


@icon(az=20, el=16)
def wizard_hat():
    P = M("#7a3fd6", 0.55)
    lathe([(0.98, -0.44), (0.99, -0.4), (0.6, -0.32), (0.45, -0.3)], P)
    tube([(0, 0, -0.38), (0, 0, -0.05), (-0.03, 0, 0.32), (0.1, 0, 0.66), (0.38, 0, 0.74), (0.5, 0, 0.62)], [0.52, 0.42, 0.29, 0.18, 0.09, 0.02], P)
    ring(0.485, 0.065, (0, 0, -0.24), GOLD, (0, 0, 0))
    plate(star(0.21, 0.09), 0.08, M("#ffd94a", 0.3, emit=0.3), (0, -0.44, 0.06), (14, 0, 0), 0.02)


def hood(m, inner, tip=0.0):
    ball(0.6, (0, 0.05, 0.1), m, (0.95, 1, 1.08))
    tube([(0, 0.1, 0.55), (0, 0.34, 0.78), (0, 0.62, 0.74)], [0.36, 0.2, 0.02], m)
    ball(0.42, (0, -0.32, 0.03), inner, (0.92, 0.8, 1.12))
    tube([(0.4 * sin(2 * pi * i / 14) * 1.02, -0.5 + 0.06 * cos(4 * pi * i / 14), 0.04 + 0.5 * cos(2 * pi * i / 14)) for i in range(14)], 0.09, m, closed=True)
    lathe([(0.84, -0.78), (0.8, -0.66), (0.54, -0.42), (0.4, -0.3)], m, scale=(1, 0.8, 1))


@icon(az=22, el=10)
def ranger_hood():
    hood(M("#4c9e3a", 0.65), M("#16301a", 0.9))
    gem(0.1, 0.1, (0, -0.52, -0.52), GOLD, 8, (70, 0, 0))


@icon(az=22, el=10)
def rogue_hood():
    hood(M("#5b5870", 0.65), M("#120e1a", 0.9))
    eyes((0, -0.62, 0.08), 0.055, 0.14, M("#c07aff", 0.3, emit=1.2), False)
    rbox((0.62, 0.2, 0.2), (0, -0.56, -0.2), M("#6a3a9a", 0.6), 0.08)


@icon(az=22, el=10)
def chain_coif():
    C = M("#b4bfce", 0.35, 0.4, tex="chain", scale=15)
    hood(C, M("#231d2c", 0.9))


def crown(m, band, jewels, points=8):
    lathe([(0.6, -0.32), (0.62, -0.28), (0.62, 0.0), (0.6, 0.04)], m, scale=(1, 0.95, 1))
    for z in (-0.28, 0.0):
        ring(0.62, 0.05, (0, 0, z), band, (0, 0, 0), (1, 0.95, 1))
    for i in range(points):
        a = 2 * pi * i / points
        plate([(-0.21, 0), (0.21, 0), (0, 0.5)], 0.08, m, (0.6 * sin(a), -0.57 * cos(a), 0.0), (0, 0, 360 * i / points), 0.025)
        ball(0.075, (0.6 * sin(a), -0.57 * cos(a), 0.5), band)
        gem(0.085, 0.09, (0.62 * sin(a), -0.6 * cos(a), -0.14), jewels[i % len(jewels)], 8, (90, 0, 360 * i / points))


@icon(az=20, el=20)
def gold_crown():
    crown(GOLD, M("#ffdf7a", 0.25, 0.4), [M("#ff3a4a", 0.12), M("#3a8aff", 0.12), M("#3ad46a", 0.12)])


@icon(az=20, el=20)
def dragon_crown():
    crown(M("#b3202a", 0.35, 0.3), GOLD, [M("#ffd23a", 0.12, emit=0.3), M("#4aff8a", 0.12, emit=0.3)])
    for s in (-1, 1):
        tube([(s * 0.5, -0.1, 0.0), (s * 0.95, -0.1, 0.1), (s * 1.0, -0.1, 0.5), (s * 0.78, -0.1, 0.84)], [0.13, 0.12, 0.08, 0.01], GOLD)


@icon(az=18, el=20)
def straw_hat():
    S = M("#f0c865", 0.75, tex="wood", scale=5)
    lathe([(0.4, 0.0), (0.7, -0.03), (0.98, -0.1), (1.0, -0.06), (0.72, 0.04), (0.42, 0.08)], S)
    lathe([(0.44, 0.0), (0.45, 0.16), (0.4, 0.36), (0.24, 0.48), (0.02, 0.5)], S)
    lathe([(0.47, 0.05), (0.47, 0.17)], RED)
    ball(0.08, (0.3, -0.38, 0.12), WHITE, (1, 0.6, 1))
    for i in range(6):
        ball(0.055, (0.3 + 0.1 * cos(pi * i / 3), -0.4, 0.12 + 0.1 * sin(pi * i / 3)), WHITE, (1, 0.5, 1))
    ball(0.05, (0.3, -0.45, 0.12), GOLD)


@icon(az=16, el=26)
def laurel_circlet():
    L, K = M("#ffd24a", 0.25, 0.45), M("#a8d048", 0.4)
    ring(0.62, 0.035, (0, 0, 0), L, (0, 0, 0))
    for s in (-1, 1):
        for i in range(8):
            a = radians(-90 + s * (12 + i * 19))
            ball(0.15, (0.63 * cos(a), 0.63 * sin(a), 0.1 + 0.02 * (i % 2)), K if i % 3 == 2 else L, (0.42, 0.42, 1.1), (0, s * 38, degrees_(a) + 90))
    gem(0.12, 0.1, (0, -0.64, 0.06), M("#ff4a4a", 0.12, emit=0.3), 8, (90, 0, 0))


@icon(az=16, el=14)
def pirate_tricorn():
    B = M("#34303f", 0.6)
    ball(0.52, (0, 0.1, 0.06), B, (1, 0.9, 0.9))
    o = [(-1.0, 0.06), (-0.62, 0.32), (0, 0.5), (0.62, 0.32), (1.0, 0.06), (0.6, -0.24), (0, -0.38), (-0.6, -0.24)]
    plate(o, 0.2, B, (0, -0.32, 0), (-10, 0, 0), 0.08, 5)
    tube([(x, -0.4 - 0.18 * z, z) for x, z in [(-1.0, 0.07), (-0.62, 0.34), (0, 0.6), (0.62, 0.34), (1.0, 0.07)]], 0.05, GOLD)
    tube([(x, -0.36 - 0.18 * z, z) for x, z in [(-1.0, 0.07), (-0.62, -0.25), (0, -0.45), (0.62, -0.25), (1.0, 0.07)]], 0.05, GOLD)
    grouped(skull, (0, -0.45, 0.06), (0, 0, 0), 0.24)


def skull():
    ball(0.6, (0, 0, 0.12), CREAM, (1, 0.9, 0.92))
    rbox((0.62, 0.6, 0.42), (0, -0.1, -0.4), CREAM, 0.12)
    for s in (-1, 1):
        ball(0.19, (s * 0.25, -0.46, 0.06), BLACK, (1, 0.6, 1.1))
        rbox((0.035, 0.06, 0.26), (s * 0.11, -0.41, -0.48), BLACK, 0.01)
    plate([(-0.07, 0), (0.07, 0), (0, 0.14)], 0.1, BLACK, (0, -0.52, -0.2), bevel=0.01)


def lens_pair(R, r, rim, lens, y=0.0, gap=0.46):
    for s in (-1, 1):
        cyl(R * 0.97, 0.05, (s * gap, y, 0), lens, (90, 0, 0), bevel=0.02)
        ring(R, r, (s * gap, y, 0), rim)
        rbox((R * 0.22, 0.02, R * 0.8), (s * gap - R * 0.35, y - 0.035, R * 0.12), M("#ffffff", 0.2, emit=0.7), 0.008, (0, 32, 0))


@icon(az=18, el=14)
def round_specs():
    lens_pair(0.36, 0.055, GOLD, M("#a8dcf8", 0.08, emit=0.1))
    tube([(-0.13, 0, 0.08), (0, -0.04, 0.2), (0.13, 0, 0.08)], 0.045, GOLD)
    for s in (-1, 1):
        tube([(s * 0.82, 0, 0.05), (s * 0.92, 0.12, 0.08), (s * 0.92, 0.6, 0.02), (s * 0.9, 0.85, -0.12)], 0.04, GOLD)


@icon(az=18, el=14)
def sun_goggles():
    tube([(-0.85, 0.1, 0), (-0.7, 0.75, 0.02), (0.7, 0.75, 0.02), (0.85, 0.1, 0)], 0.09, LEATHER)
    for s in (-1, 1):
        cyl(0.42, 0.26, (s * 0.46, 0.03, 0), BRONZE, (90, 0, 0), bevel=0.05)
    lens_pair(0.34, 0.06, GOLD, M("#ff9d1f", 0.08, emit=0.3), -0.11)
    rbox((0.16, 0.14, 0.1), (0, 0, 0.02), LEATHER, 0.03)


@icon(az=18, el=12)
def shadow_visor():
    V = M("#2a2140", 0.2, 0.3)
    for r, m, z, t, d in ((0.8, V, 0, 0.42, 0), (0.825, M("#ff4fe0", 0.3, emit=1.0), 0.02, 0.1, 0)):
        n = 26
        vs = [((r + k * 0.07) * sin(a), -(r + k * 0.07) * cos(a) * 0.8, z + h * t / 2 * (1 - 0.35 * abs(sin(a)))) for k in (0, 1) for h in (-1, 1) for a in (radians(-88 + 176 * i / (n - 1)) for i in range(n))]
        fs = []
        for i in range(n - 1):
            fs += [(i, i + 1, n + i + 1, n + i), (2 * n + i, 2 * n + i + 1, 3 * n + i + 1, 3 * n + i), (i, i + 1, 2 * n + i + 1, 2 * n + i), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i)]
        fs += [(0, n, 3 * n, 2 * n), (n - 1, 2 * n - 1, 4 * n - 1, 3 * n - 1)]
        add(poly(vs, fs), m, bevel=0.03)


@icon(az=18, el=12)
def mystic_monocle():
    cyl(0.44, 0.06, (0, 0, 0.2), M("#a56bff", 0.08, emit=0.25), (90, 0, 0))
    ring(0.46, 0.08, (0, 0, 0.2), GOLD)
    rbox((0.1, 0.02, 0.36), (-0.15, -0.045, 0.26), M("#ffffff", 0.2, emit=0.7), 0.01, (0, 32, 0))
    for i in range(8):
        t = i / 7
        ring(0.06, 0.022, (0.4 + 0.22 * sin(t * 4), 0, -0.24 - 0.72 * t), GOLD, (90, 90 * (i % 2), 0))
    gem(0.09, 0.12, (0.0, -0.05, 0.69), M("#ff7af0", 0.12, emit=0.3), 8, (90, 0, 0))


@icon(az=14, el=10)
def dragons_gaze():
    for s in (-1, 1):
        ball(0.36, (s * 0.46, 0, 0), M("#ffb21f", 0.1, emit=0.4), (1.1, 0.6, 0.9))
        ball(0.2, (s * 0.46, -0.13, 0), M("#ff5a1a", 0.15, emit=0.4), (0.9, 0.6, 1.3))
        ball(0.2, (s * 0.46, -0.16, 0), BLACK, (0.32, 0.6, 1.35))
        ball(0.05, (s * 0.46 - 0.13, -0.24, 0.14), M("#ffffff", 0.2, emit=1))
        ring(0.39, 0.075, (s * 0.46, -0.02, 0), M("#a01f26", 0.4, 0.2), scale=(1.08, 0.86, 1))
        cone(0.09, 0.34, (s * 0.86, 0, 0.08), M("#a01f26", 0.4, 0.2), (0, s * 65, 0))
        cone(0.08, 0.28, (s * 0.7, 0, 0.28), M("#a01f26", 0.4, 0.2), (0, s * 35, 0))


@icon(az=18, el=12)
def bloom_shades():
    for s in (-1, 1):
        for i in range(12):
            a = 2 * pi * i / 12
            ball(0.13, (s * 0.46 + 0.35 * cos(a), 0.02, 0.35 * sin(a)), M("#ffc62e", 0.4), (1.15, 0.4, 0.62), (0, -degrees_(a), 0))
        cyl(0.27, 0.12, (s * 0.46, -0.05, 0), M("#5a2f1a", 0.15, emit=0.05), (90, 0, 0))
        ball(0.06, (s * 0.46 - 0.1, -0.13, 0.12), WHITE, (1.3, 0.4, 0.7), (0, -35, 0))
        tube([(s * 0.86, 0, 0.04), (s * 0.94, 0.3, 0.06), (s * 0.92, 0.7, 0.0)], 0.035, GREEN)
    tube([(-0.14, -0.06, 0.04), (0, -0.09, 0.12), (0.14, -0.06, 0.04)], 0.045, GREEN)


@icon(az=14, el=12)
def eyepatch():
    o = [(-0.44, 0.3), (0, 0.38), (0.44, 0.3), (0.4, -0.1), (0.2, -0.38), (-0.2, -0.38), (-0.4, -0.1)]
    tube([(-1.0, 0.25, 0.5), (-0.4, -0.03, 0.27), (0.4, -0.03, 0.27), (1.0, 0.25, 0.02)], 0.05, LEATHER)
    plate(o, 0.2, M("#3a3346", 0.5), bevel=0.09, seg=5)
    plate(scaled(o, 0.7), 0.24, M("#4d455c", 0.5), bevel=0.05)
    for x, z in ((-0.36, 0.23), (0.36, 0.23)):
        ball(0.045, (x, -0.1, z), GOLD)


# ------------------------------------------------------------------ body

def torso(m, sleeve=None, skirt=0.0, w=0.5, arm=0.5, cuff=None):
    lathe([(w * 0.96 + skirt, -0.68 - skirt), (w * 0.99 + skirt * 0.9, -0.6 - skirt), (w * 0.9, -0.2), (w * 1.02, 0.15), (w * 1.0, 0.4), (w * 0.72, 0.56), (w * 0.36, 0.62)], m, scale=(1, 0.62, 1))
    if sleeve:
        for s in (-1, 1):
            a, b = Vector((s * w * 0.8, 0, 0.36)), Vector((s * (w * 0.8 + arm * 0.55), 0, 0.36 - arm * 0.95))
            tube([a, a.lerp(b, 0.5), b], [0.2, 0.18, 0.19], sleeve)
            if cuff:
                tube([a.lerp(b, 0.86), a.lerp(b, 1.03)], 0.21, cuff, smooth=False)


def belt(m, buckle, w=0.5, z=-0.22):
    ring(w * 0.93, 0.055, (0, 0, z), m, (0, 0, 0), (1, 0.66, 1.3))
    rbox((0.17, 0.08, 0.15), (0, -w * 0.62 - 0.05, z), buckle, 0.03)


def collar(m, w=0.5):
    ball(w * 0.4, (0, -0.02, 0.585), M("#2a1a30", 0.9), (1, 0.75, 0.12), (12, 0, 0))
    ring(w * 0.42, 0.06, (0, -0.02, 0.58), m, (12, 0, 0), (1, 0.75, 1))


@icon(az=20, el=12)
def steel_armor():
    torso(STEEL, IRON, w=0.54, arm=0.56)
    plate([(-0.15, 0.42), (0.15, 0.42), (0.1, -0.62), (-0.1, -0.62)], 0.1, RED, (0, -0.35, 0), bevel=0.03)
    for s in (-1, 1):
        ball(0.29, (s * 0.54, 0, 0.4), STEEL, (1, 1, 0.8))
        ring(0.27, 0.04, (s * 0.56, 0, 0.32), GOLD, (0, s * 18, 0))
    belt(LEATHER, GOLD, 0.56)
    collar(GOLD, 0.54)


@icon(az=20, el=12)
def chainmail():
    C = M("#aeb9c9", 0.35, 0.4, tex="chain", scale=16)
    torso(C, C, 0.06, 0.54, 0.46, IRON)
    belt(LEATHER, GOLD, 0.55)
    collar(IRON, 0.54)


@icon(az=20, el=12)
def phoenix_plate():
    O = M("#ff7a1f", 0.3, 0.35)
    torso(O, None, w=0.55)
    flame(0.72, (0, -0.32, 0.02), (GOLD, M("#ffe27a", 0.3, emit=0.4), WHITE))
    for s in (-1, 1):
        ball(0.28, (s * 0.56, 0, 0.38), M("#d8341f", 0.3, 0.3), (1, 1, 0.8))
        for k in range(3):
            plate([(-0.09, 0), (0.09, 0), (0.04, 0.42), (0, 0.5)], 0.06, (GOLD, O, RED)[k], (s * (0.54 + 0.09 * k), 0.02 * k, 0.5 - 0.06 * k), (0, s * (18 + 26 * k), 0), 0.02)
    belt(GOLD, RED, 0.56)
    collar(GOLD, 0.55)


@icon(az=20, el=12)
def golem_plate():
    R, D, C = M("#8a8798", 0.8, tex="noise", scale=4), M("#5d5a6a", 0.8, tex="noise", scale=4), M("#4fe0ff", 0.12, emit=0.7)
    torso(D, None, w=0.55)
    for x, z, k in ((-0.23, 0.2, 0.27), (0.23, 0.2, 0.27), (0, -0.4, 0.24)):
        lathe([(k * 0.7, -k * 0.7), (k * 1.1, 0), (k * 0.7, k * 0.75)], R, (x, -0.22, z), n=7, smooth=False)
    gem(0.18, 0.18, (0, -0.42, 0.02), C, 6, (90, 0, 0))
    for s in (-1, 1):
        lathe([(0.2, -0.22), (0.34, 0), (0.18, 0.26)], R, (s * 0.6, 0, 0.42), (0, s * 14, 0), n=7, smooth=False)
        rbox((0.05, 0.08, 0.2), (s * 0.62, -0.32, 0.42), C, 0.02, (0, s * 20, 0))
    belt(DARK, C, 0.56)
    collar(D, 0.55)


@icon(az=20, el=12)
def silkweave_robe():
    P = M("#ffe2ee", 0.35)
    torso(P, P, 0.24, 0.5, 0.62, M("#b02a48", 0.45))
    plate([(-0.09, 0.45), (0.09, 0.45), (0.13, -0.86), (-0.13, -0.86)], 0.08, M("#b02a48", 0.45), (0, -0.36, 0), (-6, 0, 0), 0.02)
    for i in range(5):  # a web pinned by a gem
        a = radians(-60 + i * 30)
        tube([(0, -0.47, 0.12), (0.3 * sin(a), -0.42, 0.12 + 0.3 * cos(a))], 0.014, WHITE, smooth=False)
    for r in (0.13, 0.23):
        tube([(r * sin(radians(a)), -0.45, 0.12 + r * cos(radians(a))) for a in range(-60, 61, 30)], 0.013, WHITE, smooth=False)
    belt(GOLD, M("#ffb52a", 0.12, emit=0.4), 0.52)
    collar(M("#b02a48", 0.45))


@icon(az=20, el=12)
def farmer_overalls():
    B, R = M("#4a76c4", 0.7), M("#e0523c", 0.7)
    torso(R, R, 0.0, 0.5, 0.36)
    lathe([(0.47, -0.72), (0.5, -0.6), (0.47, -0.16), (0.46, -0.1)], B, scale=(1.05, 0.68, 1))
    plate([(-0.27, -0.2), (0.27, -0.2), (0.24, 0.24), (-0.24, 0.24)], 0.08, B, (0, -0.33, 0), bevel=0.03)
    plate([(-0.13, -0.08), (0.13, -0.08), (0.13, 0.1), (-0.13, 0.1)], 0.06, M("#3a5ea2", 0.7), (0, -0.38, 0), bevel=0.02)
    for s in (-1, 1):
        tube([(s * 0.2, -0.37, 0.2), (s * 0.26, -0.28, 0.42), (s * 0.26, -0.05, 0.56), (s * 0.24, 0.2, 0.42)], 0.05, B)
        ball(0.055, (s * 0.2, -0.41, 0.19), GOLD, (1, 0.6, 1))
    collar(M("#b83a28", 0.7))


@icon(az=20, el=12)
def mage_robe():
    P = M("#7a3fd6", 0.6)
    torso(P, P, 0.24, 0.5, 0.62, GOLD)
    plate([(-0.09, 0.45), (0.09, 0.45), (0.13, -0.86), (-0.13, -0.86)], 0.08, GOLD, (0, -0.36, 0), (-6, 0, 0), 0.02)
    belt(GOLD, M("#4cc6ff", 0.12, emit=0.3), 0.52)
    collar(GOLD)


@icon(az=20, el=12)
def ranger_tunic():
    G = M("#4c9e3a", 0.65)
    torso(G, M("#3a7d30", 0.65), 0.1, 0.5, 0.42, LEATHER)
    tube([(-0.4, -0.2, 0.46), (-0.1, -0.36, 0.2), (0.2, -0.36, -0.02), (0.42, -0.22, -0.2)], 0.045, LEATHER)
    belt(LEATHER, GOLD)
    collar(M("#2f6a26", 0.65))


@icon(az=20, el=12)
def rogue_tunic():
    torso(M("#5b5870", 0.65), M("#46435a", 0.65), 0.1, 0.5, 0.42, M("#6a3a9a", 0.6))
    for s in (-1, 1):
        tube([(s * -0.4, -0.2, 0.46), (s * -0.1, -0.36, 0.2), (s * 0.2, -0.36, -0.02), (s * 0.42, -0.22, -0.2)], 0.04, DKLEATHER)
    belt(M("#6a3a9a", 0.6), STEEL)
    ring(0.27, 0.1, (0, -0.03, 0.56), M("#6a3a9a", 0.6), (10, 0, 0), (1, 0.8, 1))


@icon(az=20, el=12)
def leather_vest():
    torso(LEATHER, None, 0.03, 0.52)
    plate([(-0.17, 0.5), (0.17, 0.5), (0.05, -0.02), (-0.05, -0.02)], 0.06, CREAM, (0, -0.33, 0), (4, 0, 0), 0.02)
    for i in range(4):
        z = 0.32 - i * 0.14
        for s in (-1, 1):
            tube([(-s * 0.13, -0.37, z), (s * 0.13, -0.37, z - 0.12)], 0.022, M("#ffe6b0"), smooth=False)
    for s in (-1, 1):
        ring(0.2, 0.05, (s * 0.44, 0, 0.32), DKLEATHER, (0, 70 * s, 0))
    belt(DKLEATHER, GOLD, 0.53)
    collar(DKLEATHER, 0.52)


@icon(az=20, el=12)
def pirate_coat():
    R = M("#d8303a", 0.55)
    torso(R, R, 0.2, 0.52, 0.55, CREAM)
    plate([(-0.14, 0.5), (0.14, 0.5), (0.1, -0.7), (-0.1, -0.7)], 0.08, CREAM, (0, -0.33, 0), bevel=0.02)
    for s in (-1, 1):
        plate([(s * 0.12, 0.54), (s * 0.34, 0.46), (s * 0.17, -0.1)], 0.07, GOLD, (0, -0.35, 0), bevel=0.02)
        for z in (-0.02, -0.4, -0.56):
            ball(0.045, (s * 0.24, -0.39, z), GOLD)
    belt(BLACK, GOLD, 0.54)
    collar(GOLD, 0.52)


@icon(az=20, el=12)
def medieval_tunic():
    T = M("#d9b27a", 0.7)
    torso(T, T, 0.12, 0.5, 0.45, M("#a8743c", 0.6))
    plate([(-0.08, 0.5), (0.08, 0.5), (0.0, 0.12)], 0.06, M("#7a4f2a"), (0, -0.33, 0), (4, 0, 0), 0.02)
    belt(DKLEATHER, GOLD)
    collar(M("#a8743c", 0.6))


@icon(az=20, el=10)
def leather_pants():
    P = M("#7d4a2a", 0.6)
    lathe([(0.42, 0.22), (0.46, 0.3), (0.42, 0.62), (0.4, 0.66)], P, scale=(1, 0.66, 1))
    for s in (-1, 1):
        tube([(s * 0.17, 0, 0.42), (s * 0.22, 0, 0.05), (s * 0.25, 0, -0.4), (s * 0.26, 0, -0.8)], [0.27, 0.25, 0.19, 0.18], P)
        ball(0.15, (s * 0.24, -0.13, -0.2), M("#96603a", 0.6), (1, 0.6, 1.2))
        tube([(s * 0.255, 0, -0.68), (s * 0.26, 0, -0.82)], 0.21, DKLEATHER, smooth=False)
    ring(0.42, 0.06, (0, 0, 0.56), DKLEATHER, (0, 0, 0), (1, 0.7, 1.3))
    rbox((0.17, 0.08, 0.16), (0, -0.32, 0.56), GOLD, 0.03)


@icon(az=22, el=10)
def green_cloak():
    G = M("#3f8f3a", 0.7)
    grouped(lambda: hood(G, M("#16301a", 0.9)), (0, 0, 0.42), (0, 0, 0), 0.72)
    lathe([(0.78, -1.05), (0.74, -0.95), (0.6, -0.4), (0.5, 0.0), (0.3, 0.14)], G, scale=(1, 0.7, 1))
    plate([(-0.1, 0.0), (0.1, 0.0), (0.2, -1.0), (-0.2, -1.0)], 0.06, M("#235a26", 0.8), (0, -0.44, 0.02), (-10, 0, 0), 0.02)
    gem(0.1, 0.1, (0, -0.48, 0.0), GOLD, 8, (80, 0, 0))


# ------------------------------------------------------------------ feet (toes point left)

def boot(m, sole, cuff=None, h=0.62, extra=None):
    def one():
        tube([(0.12, 0, -0.2), (0.12, 0, 0.1), (0.13, 0, h - 0.12)], [0.2, 0.19, 0.225], m)
        ball(0.24, (-0.24, 0, -0.27), m, (1.35, 0.92, 0.82))
        ball(0.23, (0.12, 0, -0.27), m, (1, 0.92, 0.95))
        plate([(-0.58, -0.09), (-0.5, 0.05), (0.36, 0.05), (0.38, -0.09)], 0.44, sole, (0, 0, -0.43), bevel=0.05)
        rbox((0.16, 0.42, 0.12), (0.25, 0, -0.55), sole, 0.03)
        if cuff:
            ring(0.21, 0.07, (0.13, 0, h - 0.1), cuff, (0, 0, 0), (1, 1, 1.2))
        if extra:
            extra()
    grouped(one, (0.3, 0.42, 0.14))
    grouped(one, (-0.12, -0.12, -0.05))


def wing(m, loc, s=1.0):
    x, y, z = loc
    for k in range(3):
        plate([(0, 0), (0.12, -0.06), (0.52 - 0.1 * k, 0.12), (0.62 - 0.1 * k, 0.26), (0.3, 0.2), (0.06, 0.14)], 0.05, m, (x, y - 0.01 * k, z - 0.12 * k), (0, -24 + 14 * k, 0), 0.02)
        for p in (PARTS[-1],):
            p.scale = (s, 1, s)


@icon(az=-16, el=16)
def leather_boots():
    boot(LEATHER, DKLEATHER, M("#b0713f", 0.55), extra=lambda: [ring(0.2, 0.03, (0.12, 0, z), DKLEATHER, (0, 0, 0)) for z in (0.02, 0.2)])


@icon(az=-16, el=16)
def sea_boots():
    boot(M("#33506e", 0.25), M("#1f2c3e"), M("#ffcf4a", 0.35), 0.72)


@icon(az=-16, el=16)
def iron_greaves():
    def e():
        ball(0.15, (-0.05, 0, 0.42), STEEL, (0.7, 1.1, 1.2))
        for x in (-0.34, -0.18):
            ring(0.2, 0.025, (x, 0, -0.27), IRON, (0, 80, 0), (0.85, 1.02, 1))
    boot(STEEL, DARK, IRON, 0.68, e)


@icon(az=-16, el=16)
def winged_boots():
    boot(M("#e9dcc0", 0.5), LEATHER, GOLD, extra=lambda: wing(WHITE, (0.2, -0.24, 0.18)))


@icon(az=-16, el=16)
def windrunner_boots():
    def e():
        for z, w in ((0.26, 0.3), (0.08, 0.24)):
            tube([(0.3, -0.12, z), (0.5, -0.16, z + 0.02), (0.6 + w * 0.2, -0.16, z + 0.12), (0.52, -0.16, z + 0.18)], [0.05, 0.05, 0.04, 0.012], WHITE)
    boot(M("#2bb8c4", 0.35), M("#14626e"), WHITE, 0.66, e)


@icon(az=-16, el=16)
def shadow_treads():
    def e():
        for z in (0.0, 0.2):
            ring(0.2, 0.03, (0.12, 0, z), M("#d07aff", 0.3, emit=0.8), (0, 0, 0))
        cone(0.09, 0.3, (0.32, 0, -0.1), M("#3d2466"), (0, 70, 0))
    boot(M("#5a2fa0", 0.45), M("#22143a"), M("#3d2466"), 0.68, e)


@icon(az=-16, el=16)
def dragons_stride():
    def e():
        for dy in (-0.13, 0, 0.13):
            cone(0.06, 0.22, (-0.5, dy, -0.34), GOLD, (0, -100, 0))
        for z in (0.32, 0.1, -0.1):
            cone(0.08, 0.26, (0.28, 0, z), GOLD, (0, 70, 0))
    boot(M("#c42a30", 0.4, 0.15, tex="scales", scale=9), M("#5c1418"), GOLD, 0.66, e)


def sandal(strap, sole, feather):
    def one():
        plate([(-0.56, -0.04), (-0.5, 0.05), (0.36, 0.05), (0.36, -0.07)], 0.42, sole, (0, 0, -0.45), bevel=0.04)
        ball(0.2, (-0.2, 0, -0.32), M("#f0bd92", 0.6), (1.5, 0.85, 0.62))
        tube([(0.14, 0, -0.32), (0.14, 0, 0.24)], [0.18, 0.15], M("#f0bd92", 0.6), smooth=False)
        for x in (-0.36, -0.14):
            ring(0.17, 0.045, (x, 0, -0.34), strap, (0, 80, 0), (0.85, 1.08, 1))
        for z in (-0.12, 0.04, 0.2):
            ring(0.17, 0.045, (0.14, 0, z), strap, (0, 0, 0))
        if feather:
            wing(feather, (0.22, -0.18, 0.05), 0.85)
    grouped(one, (0.3, 0.42, 0.14))
    grouped(one, (-0.12, -0.12, -0.05))


@icon(az=-16, el=18)
def garden_clogs():
    G = M("#4fb858", 0.3)

    def one():
        ball(0.28, (-0.26, 0, -0.24), G, (1.3, 0.92, 0.85))
        lathe([(0.23, -0.42), (0.25, -0.2), (0.24, 0.02), (0.18, 0.0)], G, (0.14, 0, 0))
        plate([(-0.62, -0.08), (-0.54, 0.05), (0.38, 0.05), (0.4, -0.08)], 0.46, M("#2f7a3a", 0.4), (0, 0, -0.45), bevel=0.05)
        ring(0.22, 0.045, (0.14, 0, 0.02), M("#ffe27a", 0.4), (0, 0, 0))
        for i in range(5):
            ball(0.05, (-0.38 + 0.08 * cos(2 * pi * i / 5), -0.2, -0.13 + 0.08 * sin(2 * pi * i / 5)), WHITE, (1, 0.7, 1))
        ball(0.045, (-0.38, -0.24, -0.13), GOLD)
    grouped(one, (0.3, 0.42, 0.14))
    grouped(one, (-0.12, -0.12, -0.05))


@icon(az=-16, el=18)
def silk_slippers():
    P = M("#ff9cc4", 0.3)

    def one():
        ball(0.26, (-0.2, 0, -0.28), P, (1.35, 0.86, 0.72))
        tube([(-0.48, 0, -0.3), (-0.68, 0, -0.18), (-0.66, 0, 0.0)], [0.12, 0.07, 0.03], P)
        lathe([(0.2, -0.42), (0.23, -0.2), (0.21, -0.04), (0.16, -0.06)], P, (0.16, 0, 0))
        plate([(-0.5, -0.05), (-0.42, 0.04), (0.36, 0.04), (0.38, -0.05)], 0.36, M("#b02a48", 0.5), (0, 0, -0.45), bevel=0.04)
        ring(0.2, 0.035, (0.16, 0, -0.04), GOLD, (0, 0, 0))
        ball(0.06, (-0.66, 0, 0.04), GOLD)
        for s in (-1, 1):
            ball(0.09, (-0.2 + s * 0.08, -0.2, -0.1), WHITE, (1.1, 0.5, 0.75), (0, s * 25, 0))
    grouped(one, (0.3, 0.42, 0.14))
    grouped(one, (-0.12, -0.12, -0.05))


@icon(az=-16, el=18)
def swift_sandals():
    sandal(LEATHER, DKLEATHER, None)


@icon(az=-16, el=18)
def hermes_sandals():
    sandal(GOLD, BRONZE, WHITE)


# ------------------------------------------------------------------ pets

@icon(az=16, el=14)
def baby_slime():
    G = M("#5fdc4a", 0.12, emit=0.08)
    lathe([(0.6, -0.42), (0.7, -0.34), (0.68, -0.05), (0.52, 0.26), (0.26, 0.44), (0.01, 0.49)], G)
    ball(0.12, (-0.28, -0.46, 0.18), M("#ffffff", 0.2, emit=0.8), (1.3, 0.5, 0.8), (0, -35, 0))
    eyes((0, -0.64, -0.08), 0.1, 0.2)
    smile((0, -0.69, -0.2), 0.07)
    for s in (-1, 1):
        ball(0.06, (s * 0.36, -0.57, -0.2), PINK, (1.2, 0.4, 0.7))


@icon(az=18, el=12)
def forest_fox():
    O = M("#f0802a", 0.6)
    ball(0.52, (0, 0, 0), O, (1.08, 0.92, 0.9))
    ball(0.3, (0, -0.36, -0.16), CREAM, (1.15, 0.8, 0.75))
    ball(0.075, (0, -0.62, -0.08), BLACK, (1.2, 0.8, 0.9))
    for s in (-1, 1):
        ball(0.24, (s * 0.33, -0.27, -0.2), CREAM, (1, 0.8, 0.8))
        plate([(-0.2, 0), (0.2, 0), (0.05, 0.52)], 0.16, O, (s * 0.36, 0, 0.3), (0, s * 14, 0), 0.06)
        plate([(-0.1, 0), (0.1, 0), (0.03, 0.28)], 0.17, M("#5c2a1a", 0.7), (s * 0.37, -0.02, 0.36), (0, s * 14, 0), 0.03)
    eyes((0, -0.47, 0.08), 0.085, 0.22)
    tube([(0.35, 0.4, -0.35), (0.85, 0.35, -0.2), (0.95, 0.3, 0.3), (0.8, 0.3, 0.55)], [0.12, 0.22, 0.2, 0.02], O)
    ball(0.13, (0.83, 0.28, 0.5), CREAM, (0.8, 0.8, 1.2))


@icon(az=12, el=8)
def ember_sprite():
    flame(1.3, (0, 0, 0))
    eyes((0, -0.36, -0.2), 0.09, 0.17)
    smile((0, -0.36, -0.36), 0.07)
    for x, z in ((-0.62, 0.45), (0.66, 0.35), (0.5, 0.75)):
        gem(0.07, 0.12, (x, 0, z), F3, 4)


@icon(az=14, el=12)
def void_familiar():
    V = M("#5a2fb0", 0.35, emit=0.05)
    ball(0.52, (0, 0, 0.05), V)
    tube([(0, 0, -0.2), (0.05, 0, -0.55), (0.25, 0, -0.72), (0.45, 0, -0.66)], [0.36, 0.22, 0.1, 0.01], V)
    for s in (-1, 1):
        tube([(s * 0.3, 0, 0.4), (s * 0.46, 0, 0.62), (s * 0.4, 0, 0.86)], [0.11, 0.08, 0.01], M("#2c1658", 0.4))
        ball(0.12, (s * 0.2, -0.45, 0.1), M("#ffe04a", 0.3, emit=0.9), (1, 0.5, 1.1), (0, s * 14, 0))
    ring(0.76, 0.035, (0, 0, 0.02), M("#c58aff", 0.3, emit=0.7), (74, 18, 0))


@icon(az=28, el=12)
def parrot():
    R = M("#e8392f", 0.5)
    ball(0.38, (0, 0, 0.42), R)
    ball(0.42, (0.05, 0.05, -0.1), R, (0.9, 0.9, 1.25))
    ball(0.17, (0, -0.28, 0.42), CREAM, (1.35, 0.7, 1))
    lathe([(0.14, 0), (0.12, 0.12), (0.01, 0.3)], M("#ffcf4a", 0.3), (0, -0.34, 0.42), (118, 0, 0), scale=(0.8, 1, 1))
    eyes((0, -0.36, 0.52), 0.06, 0.18)
    for s in (-1, 1):
        ball(0.32, (s * 0.38, 0.06, -0.12), BLUE, (0.42, 0.8, 1.35), (0, s * 10, 0))
        ball(0.2, (s * 0.44, 0.1, -0.32), M("#ffcf4a", 0.4), (0.4, 0.8, 1.2), (0, s * 10, 0))
        cyl(0.05, 0.2, (s * 0.14, -0.1, -0.66), GOLD)
    for k, m in enumerate((BLUE, R, BLUE)):
        plate([(-0.09, 0), (0.09, 0), (0.05, -0.6), (-0.05, -0.6)], 0.06, m, ((k - 1) * 0.13, 0.32, -0.4), (25, (1 - k) * 8, 0), 0.02)
    tube([(0, 0, 0.72), (0, 0.06, 0.9), (0, 0.24, 0.98)], [0.09, 0.06, 0.01], M("#ffcf4a", 0.4))


@icon(az=14, el=14)
def baby_kraken():
    P = M("#9a5ae8", 0.3)
    ball(0.52, (0, 0, 0.28), P, (1, 0.95, 1.1))
    for i in range(8):
        a = radians(-80 + i * 360 / 8 + 12)
        c, s = cos(a), sin(a)
        tube([(0.3 * c, 0.3 * s, -0.1), (0.5 * c, 0.5 * s, -0.42), (0.74 * c, 0.74 * s, -0.5), (0.84 * c, 0.84 * s, -0.28)], [0.16, 0.12, 0.09, 0.03], P)
    eyes((0, -0.45, 0.2), 0.13, 0.2)
    smile((0, -0.5, -0.0), 0.07)
    for x, z in ((-0.2, 0.62), (0.12, 0.7), (0.28, 0.52)):
        ball(0.07, (x, -0.3, z), M("#c08aff", 0.4), (1, 0.6, 1))


@icon(az=16, el=12)
def baby_golem():
    R, D, C = M("#8f8ca0", 0.8, tex="noise", scale=4), M("#67647a", 0.8, tex="noise", scale=4), M("#4fe0ff", 0.12, emit=0.8)
    lump = lambda r, loc, m, k=8, a=0: lathe([(r * 0.6, -r * 0.8), (r, -r * 0.1), (r * 0.62, r * 0.75)], m, loc, (0, 0, a), n=k, smooth=False)
    lump(0.46, (0, 0, -0.14), R)
    lump(0.36, (0, -0.04, 0.46), R, 7, 20)
    for s in (-1, 1):
        lump(0.21, (s * 0.56, -0.06, -0.08), D, 6)
        lump(0.19, (s * 0.24, -0.04, -0.62), D, 6)
        ball(0.075, (s * 0.14, -0.36, 0.5), C, (1, 0.6, 1.1))
    gem(0.14, 0.12, (0, -0.42, -0.12), C, 6, (90, 0, 0))
    for a, z in ((-26, 0.72), (8, 0.76)):
        ball(0.09, (0.25 * sin(radians(a)), 0, z), LEAF, (0.6, 0.5, 1.6), (0, a, 0))


@icon(az=18, el=16)
def spiderling():
    P, L = M("#8a3f62", 0.55), M("#4c2036", 0.5)
    ball(0.48, (0, 0.34, 0.14), P, (1, 1, 0.92))
    ball(0.34, (0, -0.24, 0.0), P)
    for x, z, r in ((0, 0.5, 0.13), (-0.16, 0.38, 0.09), (0.16, 0.38, 0.09)):
        ball(r, (x, 0.16, z), PINK, (1, 0.8, 0.6))
    for s in (-1, 1):
        for i in range(4):
            y = -0.3 + i * 0.17
            f = (i - 1.5) * 0.24
            tube([(s * 0.2, y, 0.0), (s * 0.56, y + f * 0.6, 0.36), (s * 0.78, y + f, 0.02), (s * 0.86, y + f * 1.2, -0.42)], [0.075, 0.065, 0.055, 0.02], L)
    eyes((0, -0.55, 0.06), 0.1, 0.13)
    for s in (-1, 1):
        ball(0.045, (s * 0.24, -0.5, 0.17), BLACK, (1, 0.6, 1))
    smile((0, -0.57, -0.08), 0.06, WHITE)


# ------------------------------------------------------------------ potions, food, crops

def bottle(liquid, R=0.46, neck=0.17, h=0.0, label=None):
    G = M("#d8f4ff", 0.08, emit=0.05)
    lathe([(R * 0.6, -0.62), (R * 0.95, -0.5), (R * 1.05, -0.2), (R * 0.9, 0.08), (neck * 1.25, 0.3)], liquid)
    lathe([(neck * 1.2, 0.28), (neck, 0.36), (neck, 0.6 + h), (neck * 1.5, 0.62 + h), (neck * 1.5, 0.7 + h)], G)
    lathe([(neck * 0.95, 0.66 + h), (neck * 1.15, 0.92 + h), (neck * 1.0, 0.96 + h)], M("#c98d52", 0.7))
    ball(0.11, (-R * 0.5, -R * 0.82, -0.02), M("#ffffff", 0.2, emit=0.9), (0.7, 0.4, 1.6), (0, 24, 0))
    for x, z, r in ((0.16, -0.32, 0.05), (0.02, -0.12, 0.035), (0.22, -0.06, 0.03)):
        ball(r, (x, -R * 0.98 + abs(x) * 0.2, z), M("#ffffff", 0.3, emit=0.35))


def heart(s, loc, m):
    pts = [(0.62 * sin(t) ** 3, 0.05 + 0.04 * (13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t))) for t in (2 * pi * i / 40 for i in range(40))]
    return plate([(x * s, z * s) for x, z in pts], 0.3 * s, m, loc, bevel=0.1 * s, seg=4)


@icon(az=16, el=14)
def health_potion():
    bottle(M("#ff3b52", 0.08, emit=0.15))
    ring(0.21, 0.04, (0, 0, 0.32), GOLD, (0, 0, 0))


@icon(az=16, el=14)
def big_potion():
    bottle(M("#ff2f7a", 0.08, emit=0.18), 0.6, 0.2)
    ring(0.25, 0.05, (0, 0, 0.32), GOLD, (0, 0, 0))
    heart(0.36, (0.02, -0.62, -0.24), WHITE)


@icon(az=16, el=14)
def stamina_tonic():
    bottle(M("#43d873", 0.08, emit=0.15), 0.42)
    bolt(0.42, (0.03, -0.45, -0.22), M("#fff07a", 0.3, emit=0.5))


@icon(az=16, el=14)
def grand_tonic():
    bottle(M("#ffb01f", 0.08, emit=0.2), 0.56, 0.2)
    ring(0.25, 0.05, (0, 0, 0.32), GOLD, (0, 0, 0))
    plate(star(0.27, 0.12), 0.1, WHITE, (0.03, -0.6, -0.24), bevel=0.025)


@icon(az=16, el=18)
def apple():
    lathe([(0.12, -0.5), (0.34, -0.5), (0.56, -0.2), (0.6, 0.12), (0.46, 0.38), (0.24, 0.42), (0.04, 0.3)], M("#e8333a", 0.18))
    tube([(0, 0, 0.3), (0.02, 0, 0.5), (0.1, 0, 0.7)], 0.045, DKWOOD)
    plate([(0, 0), (0.16, 0.14), (0.42, 0.12), (0.3, -0.06)], 0.05, LEAF, (0.06, 0, 0.52), (20, -8, 0), 0.02)
    ball(0.12, (-0.28, -0.46, 0.2), M("#ffffff", 0.2, emit=0.7), (0.8, 0.4, 1.4), (0, 30, 0))


@icon(az=16, el=16)
def smoke_bomb():
    ball(0.5, (0, 0, -0.1), M("#3d3a50", 0.25))
    cyl(0.17, 0.16, (0.18, 0, 0.36), IRON, (0, 24, 0))
    tube([(0.2, 0, 0.42), (0.3, 0, 0.62), (0.46, 0, 0.66)], 0.04, CREAM)
    flame(0.3, (0.54, -0.02, 0.76))
    ring(0.505, 0.05, (0, 0, -0.1), PURPLE, (0, 24, 0))
    S = M("#cfc8e8", 0.9)
    for x, z, r in ((-0.55, -0.42, 0.22), (-0.3, -0.55, 0.2), (0.5, -0.46, 0.24), (0.2, -0.58, 0.18), (-0.72, -0.5, 0.13)):
        ball(r, (x, -0.32, z), S)


@icon(tilt=28, az=14, el=14)
def carrot():
    O = M("#ff8a1f", 0.4)
    lathe([(0.01, -0.9), (0.09, -0.62), (0.2, -0.15), (0.27, 0.22), (0.22, 0.36), (0.06, 0.4)], O)
    for z, r in ((0.12, 0.25), (-0.12, 0.205), (-0.36, 0.15)):
        ring(r, 0.016, (0, 0, z), M("#d86a10"), (0, 0, 0))
    for a, h in ((-34, 0.5), (-10, 0.66), (14, 0.6), (38, 0.46)):
        ball(0.1, (0.42 * h * 2 * sin(radians(a)) * 0.7, 0, 0.36 + h * 0.55 * cos(radians(a))), LEAF, (0.85, 0.6, h * 5), (0, a, 0))


@icon(az=14, el=10)
def wheat():
    W, S = M("#ffcb45", 0.4), M("#d8a030", 0.5)
    for a in (-24, 0, 24):
        def ear():
            tube([(0, 0, -0.9), (0, 0, 0.05)], 0.03, S, smooth=False)
            for i in range(5):
                for s in (-1, 1):
                    ball(0.1, (s * 0.09, 0, 0.02 + i * 0.15), W, (0.75, 0.75, 1.25), (0, s * 26, 0))
            ball(0.1, (0, 0, 0.8), W, (0.75, 0.75, 1.5))
        grouped(ear, (0, -0.05 if a == 0 else 0.04, 0), (0, a, 0))
    ring(0.1, 0.06, (0, 0, -0.42), RED, (0, 0, 0), (1.7, 1.3, 1.3))


@icon(az=14, el=20)
def pumpkin():
    O = M("#ff8420", 0.4)
    for i in range(10):
        a = 2 * pi * i / 10
        ball(0.36, (0.3 * cos(a), 0.3 * sin(a), 0), O, (1, 0.62, 1.22), (0, 0, degrees_(a)))
    tube([(0, 0, 0.36), (0.02, 0, 0.55), (0.14, 0, 0.7)], [0.1, 0.075, 0.07], M("#5a8a34", 0.6))
    tube([(0.05, -0.05, 0.44), (0.3, -0.2, 0.56), (0.5, -0.24, 0.42), (0.42, -0.3, 0.3)], 0.025, LEAF)


def degrees_(a):
    return a * 180 / pi


@icon(az=14, el=14)
def strawberry():
    lathe([(0.01, -0.72), (0.2, -0.55), (0.46, -0.1), (0.52, 0.2), (0.38, 0.42), (0.05, 0.46)], M("#f0323e", 0.22))
    for i in range(22):
        z = -0.5 + (i % 5) * 0.19
        r = 0.02 + 0.52 * sin(min(1, (z + 0.72) / 0.9) * pi / 2) * (0.93 if z < 0.2 else 0.98)
        a = radians(i * 137.5)
        ball(0.036, (r * cos(a), r * sin(a), z), M("#ffe27a", 0.4), (0.8, 0.8, 1.3))
    for i in range(7):
        a = 360 * i / 7
        ball(0.2, (0.24 * cos(radians(a)), 0.24 * sin(radians(a)), 0.47), LEAF, (1.25, 0.6, 0.25), (0, 18, a))
    tube([(0, 0, 0.45), (0.03, 0, 0.62), (0.12, 0, 0.74)], 0.045, GREEN)


@icon(az=14, el=18)
def tomato():
    R = M("#ee3a28", 0.15)
    for i in range(6):
        a = 2 * pi * i / 6
        ball(0.42, (0.2 * cos(a), 0.2 * sin(a), 0), R, (1, 0.9, 1.08), (0, 0, degrees_(a)))
    for i in range(6):
        a = 60 * i + 15
        ball(0.2, (0.2 * cos(radians(a)), 0.2 * sin(radians(a)), 0.43), LEAF, (1.4, 0.42, 0.24), (0, 14, a))
    tube([(0, 0, 0.42), (0.02, 0, 0.6), (0.12, 0, 0.7)], 0.05, GREEN)
    ball(0.12, (-0.3, -0.5, 0.2), M("#ffffff", 0.2, emit=0.7), (0.8, 0.4, 1.3), (0, 30, 0))


@icon(tilt=20, az=14, el=12)
def corn():
    lathe([(0.2, -0.6), (0.28, -0.3), (0.27, 0.2), (0.17, 0.6), (0.02, 0.76)], M("#f0b01e", 0.4))
    for k in range(11):
        z = -0.36 + k * 0.1
        r = 0.285 * (1 if z < 0.15 else max(0.25, 1 - ((z - 0.15) / 0.68) ** 2 * 0.95))
        for i in range(12):
            a = 2 * pi * (i + 0.5 * (k % 2)) / 12
            ball(0.068, (r * cos(a), r * sin(a), z), M("#ffd43a", 0.25), (1, 1, 0.8))
    for a, h in ((-160, 1.0), (-20, 1.1), (90, 1.15)):
        x, y = cos(radians(a)), sin(radians(a))
        tube([(0.1 * x, 0.1 * y, -0.72), (0.36 * x, 0.36 * y, -0.3), (0.42 * x, 0.42 * y, 0.05), (0.62 * x, 0.55 * y, h * 0.3)], [0.14, 0.2, 0.13, 0.01], M("#7cc850", 0.55))
    cyl(0.1, 0.24, (0, 0, -0.78), GREEN)


@icon(az=12, el=10)
def sunflower():
    for k, (n, r, m) in enumerate(((14, 0.6, M("#ffab1a", 0.45)), (14, 0.5, M("#ffd038", 0.45)))):
        for i in range(n):
            a = 360 * (i + 0.5 * k) / n
            ball(0.2, (r * sin(radians(a)), -0.05 * k, 0.2 + r * cos(radians(a))), m, (0.55, 0.3, 1.35), (0, a, 0))
    ball(0.36, (0, -0.06, 0.2), M("#6a3a1c", 0.8, tex="noise", scale=14), (1, 0.45, 1))
    ring(0.32, 0.045, (0, -0.14, 0.2), M("#9a5a24", 0.7))
    tube([(0, 0.08, 0), (0.03, 0.08, -0.6), (0.0, 0.08, -0.98)], 0.06, GREEN)
    for s in (-1, 1):
        ball(0.24, (s * 0.26, 0.04, -0.66 + s * 0.06), LEAF, (1.2, 0.3, 0.6), (0, s * -28, 0))


# ---- cooking

CRUST = M("#e0a050", 0.6)


def crusted(filling, R=0.62):
    lathe([(R * 0.72, -0.24), (R * 0.95, 0.08), (R * 0.9, 0.1), (R * 0.2, 0.08)], CRUST, n=40)
    lathe([(R * 0.88, 0.06), (R * 0.84, 0.13), (0.02, 0.15)], filling)
    for i in range(18):
        a = 2 * pi * i / 18
        ball(0.105, (R * 0.94 * cos(a), R * 0.94 * sin(a), 0.11), M("#f0b866", 0.6), (1, 1, 0.85))


def soup_bowl(broth, clay):
    lathe([(0.26, -0.42), (0.3, -0.36), (0.56, -0.12), (0.68, 0.16), (0.62, 0.16), (0.58, 0.08)], clay)
    ring(0.65, 0.045, (0, 0, 0.16), CREAM, (0, 0, 0))
    lathe([(0.6, 0.06), (0.6, 0.12), (0.02, 0.13)], broth)
    for x, a in ((-0.16, 12), (0.14, -10)):
        tube([(x, 0.1, 0.42), (x + 0.08, 0.1, 0.56), (x - 0.06, 0.1, 0.7), (x + 0.03, 0.1, 0.86)], [0.02, 0.045, 0.04, 0.01], M("#f4ecff", 0.9, emit=0.2))


@icon(az=16, el=34)
def berry_tart():
    crusted(M("#c81f3a", 0.15))
    for i in range(7):
        a, r = 2 * pi * i / 6, 0.32 if i < 6 else 0
        lathe([(0.15, 0), (0.13, 0.1), (0.01, 0.24)], M("#f0323e", 0.2), (r * cos(a), r * sin(a), 0.13))
    for a in (30, 150, 270):
        ball(0.1, (0.17 * cos(radians(a)), 0.17 * sin(radians(a)), 0.2), M("#fffdf4", 0.5))
    ball(0.12, (0.05, -0.05, 0.42), LEAF, (1.4, 0.6, 0.3), (0, -20, 30))


@icon(az=16, el=30)
def tomato_soup():
    soup_bowl(M("#ec4a26", 0.2), M("#3f7fc8", 0.35))
    tube([(0.18 * cos(radians(a)) * (a / 360 + 0.4), 0.18 * sin(radians(a)) * (a / 360 + 0.4) - 0.05, 0.145) for a in range(0, 700, 40)], 0.025, CREAM)
    for x, y, a in ((0.32, -0.2, 30), (0.4, -0.1, -40)):
        ball(0.1, (x, y, 0.17), LEAF, (1.3, 0.7, 0.3), (0, 0, a))


@icon(az=16, el=30)
def corn_chowder():
    soup_bowl(M("#ffdf7a", 0.3), M("#c8623a", 0.45))
    for i in range(16):
        a, r = radians(i * 137.5), 0.11 + 0.028 * i
        ball(0.055, (r * cos(a), r * sin(a), 0.15), M("#ffc21e", 0.3))
    for i in range(5):
        a, r = radians(i * 137.5 + 60), 0.16 + 0.07 * i
        cyl(0.07, 0.05, (r * cos(a), r * sin(a), 0.16), M("#ff8a2a", 0.4), (8, 0, 0))
    for x, y in ((0.02, 0.02), (-0.24, -0.26), (0.3, 0.12)):
        ball(0.06, (x, y, 0.18), LEAF, (1.3, 0.6, 0.4), (0, 0, 40 * x * 9))


@icon(az=16, el=34)
def pumpkin_pie():
    crusted(M("#e07a24", 0.3), 0.66)
    lathe([(0.24, 0.12), (0.26, 0.2), (0.17, 0.3), (0.19, 0.34), (0.08, 0.44), (0.01, 0.52)], M("#fffaf0", 0.5))
    for i in range(5):
        a = 72 * i + 20
        ball(0.09, (0.42 * cos(radians(a)), 0.42 * sin(radians(a)), 0.16), M("#c85a18", 0.5), (1.4, 0.6, 0.3), (0, 0, a))


def seeds(crop):
    """A seed packet: a cloth sack with the crop on its front."""
    def f():
        C = M("#e6cf9e", 0.8)
        lathe([(0.42, -0.72), (0.54, -0.62), (0.56, -0.2), (0.44, 0.2), (0.24, 0.36), (0.36, 0.56), (0.3, 0.6)], C, scale=(1, 0.8, 1))
        ring(0.26, 0.05, (0, 0, 0.36), RED, (0, 0, 0), (1, 0.8, 1))
        grouped(crop, (0, -0.52, -0.2), (0, 0, 0), 0.42)
        for x, y in ((-0.6, -0.4), (-0.46, -0.56), (0.62, -0.42)):
            ball(0.075, (x, y, -0.68), M("#c98d3a", 0.5), (1.3, 1, 0.8), (0, 20, 40))
    return f


for _c, _t in (("carrot", 28), ("wheat", 0), ("pumpkin", 0), ("strawberry", 0), ("tomato", 0), ("corn", 20), ("sunflower", 0)):
    def _crop(c=_c, t=_t):
        grouped(ICONS[c][0], rot=(0, t, 0))
    icon(_c + "_seed", az=14, el=14)(seeds(_crop))


# ------------------------------------------------------------------ monster drops

@icon(az=16, el=16)
def slime_gel():
    G = M("#54e86e", 0.08, emit=0.12)
    ball(0.46, (0, 0, -0.08), G, (1.1, 1, 0.9))
    ball(0.24, (0.42, -0.1, -0.32), G)
    ball(0.15, (-0.5, -0.12, -0.38), G)
    tube([(0, 0, 0.2), (0.02, 0, 0.45), (0.06, 0, 0.62)], [0.26, 0.1, 0.02], G)
    ball(0.1, (-0.2, -0.4, 0.12), M("#ffffff", 0.2, emit=0.9), (1.3, 0.5, 0.8), (0, -30, 0))


def shroom(cap, spot, stem):
    tube([(0.04, 0, -0.62), (0, 0, -0.3), (0, 0, 0.1)], [0.24, 0.18, 0.17], stem)
    lathe([(0.2, -0.04), (0.6, -0.02), (0.64, 0.08), (0.5, 0.36), (0.26, 0.54), (0.01, 0.6)], cap)
    for a, z, r in ((-100, 0.22, 0.12), (-55, 0.34, 0.085), (-140, 0.38, 0.08), (-80, 0.48, 0.07), (-30, 0.14, 0.07)):
        k = 0.61 - max(0, z - 0.08) * 0.62
        ball(r, (k * cos(radians(a)), k * sin(radians(a)), z), spot, (1, 0.7, 1), (0, 0, a + 90))


@icon(az=10, el=8)
def spore_cap():
    shroom(M("#ef3a52", 0.3), CREAM, M("#f4e2c4", 0.6))


@icon(az=10, el=8)
def glowcap():
    shroom(M("#35c8f0", 0.2, emit=0.35), M("#e8ffff", 0.3, emit=1.0), M("#bfe8f0", 0.5, emit=0.15))
    for x, z in ((-0.7, 0.55), (0.72, 0.42), (0.55, 0.78)):
        ball(0.05, (x, -0.1, z), M("#8af4ff", 0.3, emit=1.2))


@icon(az=14, el=12)
def bat_fang():
    for x, s, r in ((-0.3, 1, 12), (0.36, 0.8, -10)):
        def f():
            tube([(0, 0, 0.4), (-0.02, 0, 0.0), (0.12, 0, -0.42), (0.34, 0, -0.75)], [0.22, 0.2, 0.12, 0.01], M("#fff8e4", 0.25))
            lathe([(0.2, 0.3), (0.27, 0.38), (0.24, 0.52), (0.1, 0.58)], M("#c23a5a", 0.4))
        grouped(f, (x, 0, 0.1), (0, r, 0), s)


@icon(az=14, el=12)
def goblin_ear():
    G, D = M("#86c83e", 0.5), M("#e08a86", 0.6)
    ball(0.44, (-0.2, 0, -0.05), G, (1, 0.5, 1.15), (0, 20, 0))
    tube([(-0.2, 0, 0.05), (0.2, 0, 0.3), (0.55, 0, 0.42), (1.0, 0, 0.78)], [0.36, 0.3, 0.17, 0.01], G)
    ball(0.21, (-0.3, -0.02, -0.5), G, (1, 0.7, 1))
    ball(0.28, (-0.17, -0.2, -0.02), D, (0.95, 0.35, 1.15), (0, 20, 0))
    tube([(-0.12, -0.2, 0.08), (0.2, -0.24, 0.28), (0.5, -0.13, 0.4), (0.7, -0.06, 0.52)], [0.2, 0.14, 0.08, 0.01], D)
    ball(0.13, (-0.22, -0.29, -0.08), M("#8a3a4a", 0.7), (0.8, 0.3, 1.3), (0, 20, 0))
    ring(0.14, 0.04, (-0.32, -0.12, -0.66), GOLD, (90, 20, 0))


@icon(az=16, el=18)
def royal_jelly():
    J = M("#b45cff", 0.08, emit=0.18)
    lathe([(0.5, -0.55), (0.56, -0.48), (0.56, 0.12), (0.46, 0.26)], J)
    lathe([(0.48, 0.24), (0.5, 0.3), (0.5, 0.34)], M("#d8f4ff", 0.1))
    ball(0.12, (-0.28, -0.5, -0.05), M("#ffffff", 0.2, emit=0.9), (0.6, 0.4, 1.8), (0, 0, 0))
    grouped(ICONS["gold_crown"][0], (0, -0.0, 0.52), (0, 0, 0), 0.62)


@icon(az=0, el=10)
def laurel():
    L = M("#e6c83a", 0.35, 0.3)
    tube([(0.62 * sin(radians(a)), 0, -0.62 * cos(radians(a))) for a in range(-150, 151, 20)], 0.035, L)
    for s in (-1, 1):
        for i in range(7):
            a = radians(14 + i * 21)
            for k in (-1, 1):
                r = 0.62 + k * 0.1
                ball(0.13, (s * r * sin(a), -0.02, -r * cos(a)), L if k > 0 else M("#a8c43a", 0.4), (0.5, 0.35, 1.25), (0, -s * (degrees_(a) + 90 - k * 32), 0))
    tube([(-0.2, -0.08, -0.78), (0, -0.1, -0.6), (0.2, -0.08, -0.78)], 0.05, RED)


@icon(az=18, el=14)
def golem_core():
    R = M("#6d6a78", 0.8, tex="noise", scale=4)
    lathe([(0.01, -0.62), (0.5, -0.34), (0.62, 0.05), (0.44, 0.45), (0.01, 0.6)], R, n=9, smooth=False)
    C = M("#4fe0ff", 0.12, emit=0.7)
    gem(0.34, 0.3, (0.0, -0.34, 0.0), C, 6, (90, 0, 0))
    for x, z, a in ((-0.36, 0.3, 40), (0.36, 0.28, -40), (-0.34, -0.32, -40), (0.34, -0.3, 40)):
        rbox((0.05, 0.12, 0.3), (x, -0.42, z), C, 0.02, (0, a, 0))


@icon(az=18, el=14)
def queen_silk():
    S = M("#ffd9e4", 0.45)
    for z in (-0.55, 0.55):
        cyl(0.48, 0.12, (0, 0, z), M("#a52a3e", 0.4), bevel=0.05)
        cyl(0.16, 0.12, (0, 0, z * 1.17), GOLD)
    lathe([(0.32, -0.5), (0.42, -0.3), (0.45, 0), (0.42, 0.3), (0.32, 0.5)], S)
    for i in range(9):
        ring(0.33 + 0.12 * cos((i - 4) / 4 * 1.3), 0.03, (0, 0, -0.42 + i * 0.105), WHITE if i % 2 else M("#ff9ab4", 0.45), (4, 5, 0))
    tube([(0.42, -0.1, -0.2), (0.7, -0.2, -0.3), (0.66, -0.2, -0.6), (0.9, -0.2, -0.72)], 0.03, WHITE)


# ------------------------------------------------------------------ what expeditions bring home

def ore(vein, rock="#7d7888"):
    random.seed(4)
    R = M(rock, 0.85, tex="noise", scale=3)
    for loc, r, rot in (((0, 0, -0.1), 0.6, 0), ((0.5, -0.2, -0.38), 0.3, 40), ((-0.52, -0.16, -0.42), 0.25, 70)):
        lathe([(r * 0.6, -r * 0.7), (r, -r * 0.2), (r * 0.85, r * 0.45), (r * 0.3, r * 0.9)], R, loc, (0, 8, rot), 7, smooth=False)
    for x, y, z, r in ((-0.22, -0.5, 0.1, 0.17), (0.2, -0.5, -0.12, 0.2), (0.05, -0.36, 0.38, 0.13), (0.5, -0.46, -0.3, 0.1), (-0.5, -0.36, -0.36, 0.09), (-0.3, -0.45, -0.28, 0.1)):
        lathe([(0.01, -r), (r, -r * 0.2), (r * 0.7, r * 0.6), (0.01, r)], vein, (x, y, z), (30, 20, x * 90), 6, smooth=False)


@icon(az=14, el=20)
def copper_ore():
    ore(M("#f0803a", 0.25, 0.4))


@icon(az=14, el=20)
def silver_ore():
    ore(M("#eef4ff", 0.2, 0.4), "#5c6078")


@icon(az=14, el=16)
def sun_gem():
    lathe([(0.01, -0.62), (0.62, 0.1), (0.44, 0.4), (0.38, 0.4)], M("#ffb81f", 0.08, 0.1, 0.3), n=8, smooth=False)
    for x, z in ((-0.72, 0.5), (0.7, 0.55), (0.62, -0.45)):
        plate(star(0.17, 0.045, 4), 0.05, M("#fff6c0", 0.3, emit=1), (x, -0.1, z), bevel=0.01)


def fish(body, fin, belly=CREAM, h=0.62):
    ball(0.6, (0, 0, 0), body, (1.05, 0.42, h))
    ball(0.52, (-0.04, -0.03, -0.1), belly, (1.02, 0.44, h * 0.78))
    plate([(0.5, 0), (0.98, 0.38), (0.88, 0), (0.98, -0.38)], 0.09, fin, bevel=0.035)
    plate([(-0.2, 0.28), (0.08, 0.62), (0.34, 0.52), (0.34, 0.2)], 0.08, fin, bevel=0.03)
    plate([(0, 0.05), (0.28, 0.12), (0.3, -0.12), (0.08, -0.16)], 0.06, fin, (-0.02, -0.27, -0.06), (0, 0, 14), 0.025)
    ball(0.1, (-0.38, -0.2, 0.08), WHITE)
    ball(0.055, (-0.4, -0.28, 0.08), BLACK)


@icon(tilt=-14, az=8, el=10)
def minnow():
    fish(M("#6fb8e8", 0.2, 0.2), M("#3f86c8", 0.4), M("#e6f6ff", 0.3), 0.46)


@icon(tilt=-14, az=8, el=10)
def river_bass():
    fish(M("#5f9a4a", 0.3, 0.1), M("#c8653a", 0.4), M("#f2e6b8", 0.4), 0.66)
    for x in (-0.12, 0.1, 0.3):
        ball(0.06, (x, -0.22, 0.2), M("#38632e", 0.5), (0.8, 0.5, 1.9))


@icon(tilt=-14, az=8, el=10)
def goldfin():
    fish(M("#ffc02a", 0.15, 0.4, 0.05), M("#ff7a2a", 0.3, emit=0.1), M("#fff0b0", 0.25), 0.74)
    plate(star(0.14, 0.04, 4), 0.05, M("#fffbe0", 0.3, emit=1), (-0.62, -0.2, 0.55), bevel=0.01)


@icon(az=12, el=10)
def moonleaf():
    for a, s, m in ((-46, 0.8, "#3f9a78"), (46, 0.8, "#3f9a78"), (0, 1.0, "#5fd0a0")):
        def f():
            plate([(0, -0.1), (0.24, 0.22), (0.26, 0.55), (0, 1.15), (-0.26, 0.55), (-0.24, 0.22)], 0.13, M(m, 0.4), bevel=0.055, seg=4)
            tube([(0, -0.07, -0.05), (0, -0.075, 0.95)], 0.02, M("#d8ffe8", 0.4, emit=0.4), smooth=False)
        grouped(f, (0, -0.1 if a == 0 else 0, -0.3), (0, a, 0), s)
    tube([(0, 0, -0.35), (0.03, 0, -0.6), (0.12, 0, -0.8)], 0.045, M("#2f7a5c", 0.5))
    plate([(0.0 + 0.2 * cos(radians(t)), 0.2 * sin(radians(t))) for t in range(50, 311, 20)] + [(0.05 + 0.13 * cos(radians(t)), 0.13 * sin(radians(t))) for t in range(300, 59, -20)], 0.06, M("#fff4b0", 0.3, emit=0.6), (0, -0.2, 0.22), bevel=0.015)


@icon(az=12, el=12)
def root_dew():
    D = M("#46a8ff", 0.05, emit=0.22)
    lathe([(0.01, -0.56), (0.28, -0.48), (0.46, -0.2), (0.44, 0.06), (0.24, 0.42), (0.07, 0.72), (0.01, 0.82)], D)
    ball(0.13, (-0.2, -0.38, -0.08), M("#ffffff", 0.2, emit=1), (0.7, 0.4, 1.4), (0, 20, 0))
    for s in (-1, 1):
        tube([(s * 0.1, 0.1, -0.7), (s * 0.5, 0, -0.66), (s * 0.66, -0.05, -0.3), (s * 0.5, -0.1, -0.05)], [0.08, 0.075, 0.05, 0.012], WOOD)
        plate([(0, 0), (0.12, 0.1), (0.3, 0.02), (0.13, -0.08)], 0.04, LEAF, (s * 0.52, -0.1, -0.05), (0, -55 if s > 0 else -125, 0), 0.015)


@icon(az=14, el=12)
def pet_egg():
    lathe([(0.12, -0.6), (0.36, -0.52), (0.5, -0.2), (0.47, 0.1), (0.32, 0.44), (0.12, 0.62), (0.01, 0.65)], M("#fff2d8", 0.35))
    for a, z, r, m in ((-105, -0.1, 0.15, PINK), (-55, 0.16, 0.11, M("#5ad0ff", 0.4)), (-130, 0.26, 0.09, M("#8ae04a", 0.4)), (-65, -0.34, 0.11, M("#ffc23a", 0.4)), (-90, 0.42, 0.07, PURPLE), (-20, -0.12, 0.1, PINK)):
        k = 0.49 * math.sqrt(max(0.05, 1 - ((z + 0.08) / 0.73) ** 2))
        ball(r, (k * cos(radians(a)), k * sin(radians(a)), z), m, (1, 0.35, 1), (0, 0, a + 90))
    N = M("#b07a3a", 0.8)
    for i in range(5):
        ring(0.5, 0.055, (0, 0, -0.6 + 0.045 * i), N if i % 2 else M("#8a5a2a", 0.8), (4 * (-1) ** i, 5 * (-1) ** (i // 2), 0))


# ------------------------------------------------------------------ building blocks and plot buildings

@icon(az=38, el=28)
def block_planks():
    for i in range(4):
        rbox((1.0, 1.0, 0.235), (0, 0, -0.375 + i * 0.25), M(("#c8925e", "#b07a48")[i % 2], 0.6, tex="wood", scale=1.6), 0.03)


@icon(az=38, el=28)
def block_stone():
    rbox((0.95, 0.95, 0.98), (0, 0, 0), M("#6c6878", 0.9), 0.02)
    for r in range(4):
        z = -0.375 + r * 0.25
        for c in range(3):
            w = 0.31 if c != 1 else 0.31
            x = -0.34 + c * 0.34
            m = M(("#b4b0bc", "#a09cab", "#c0bcc6")[(r + c) % 3], 0.8)
            rbox((w, 1.02, 0.215), (x + (0.0 if r % 2 else 0.0), 0, z), m, 0.035)
            rbox((1.021, w, 0.214), (0, x, z), m, 0.035)
            if r == 3:
                for k in range(3):
                    rbox((0.31, 0.31, 0.06), (-0.34 + k * 0.34, x, 0.485), M(("#b4b0bc", "#a09cab", "#c0bcc6")[(k + c) % 3], 0.8), 0.025)


@icon(az=38, el=28)
def block_grass():
    rbox((1.0, 1.0, 0.72), (0, 0, -0.14), M("#9a6238", 0.9, tex="noise", scale=5), 0.04)
    rbox((1.05, 1.05, 0.26), (0, 0, 0.36), M("#5cc044", 0.7), 0.08)
    for i in range(5):
        for a, b in (((-0.4 + i * 0.2), -0.5), (0.5, (-0.4 + i * 0.2))):
            ball(0.1, (a, b, 0.24 - 0.05 * (i % 2)), M("#5cc044", 0.7), (1, 1, 1.2))


@icon(az=38, el=28)
def block_glass():
    rbox((0.9, 0.9, 0.9), (0, 0, 0), M("#9fe2ff", 0.05, emit=0.12), 0.02)
    F = M("#f2fbff", 0.35)
    for a in (-1, 1):
        for b in (-1, 1):
            rbox((0.12, 0.12, 1.04), (a * 0.46, b * 0.46, 0), F, 0.03)
            rbox((1.04, 0.12, 0.12), (0, a * 0.46, b * 0.46), F, 0.03)
            rbox((0.12, 1.04, 0.12), (a * 0.46, 0, b * 0.46), F, 0.03)
            for c in (-1, 1):
                rbox((0.15, 0.15, 0.15), (a * 0.46, b * 0.46, c * 0.46), F, 0.03)
    W = M("#ffffff", 0.2, emit=0.8)
    for x, w in ((-0.1, 0.11), (0.1, 0.045)):
        rbox((w, 0.02, 0.6), (x, -0.455, 0), W, 0.008, (0, 38, 0))


@icon(az=-38, el=28)
def block_roof():
    plate([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.42)], 0.98, M("#8a5a34", 0.7), bevel=0.02)
    for r in range(4):
        t = (r + 0.5) / 4
        for c in range(4):
            rbox((0.37, 0.235, 0.07), (-0.5 + t * 1.0 - 0.03, -0.375 + c * 0.25, -0.5 + t * 0.94 + 0.05), M(("#d8553a", "#c4452e", "#e0684a")[(r * 2 + c) % 3], 0.5), 0.03, (0, -40, 0))


@icon("block_door", az=26, el=12)
def block_door():
    rbox((0.96, 0.14, 1.66), (0, 0.03, 0), DKWOOD, 0.04)
    for i in range(3):
        rbox((0.235, 0.14, 1.44), (-0.25 + i * 0.25, -0.04, -0.06), M("#b8743c", 0.6, tex="wood", scale=2), 0.03)
    for z in (0.42, -0.5):
        rbox((0.74, 0.06, 0.1), (0, -0.12, z), DARK, 0.02)
    ring(0.075, 0.03, (0.26, -0.15, -0.05), GOLD)


@icon(az=30, el=20)
def build_altar():
    S = M("#a9a4b8", 0.8)
    for w, z in ((1.2, -0.62), (0.92, -0.46)):
        rbox((w, w, 0.17), (0, 0, z), S, 0.04)
    cyl(0.26, 0.5, (0, 0, -0.16), M("#c4c0d0", 0.8), r2=0.22)
    rbox((0.7, 0.7, 0.14), (0, 0, 0.12), S, 0.04)
    C = M("#6af08a", 0.1, emit=0.5)
    lathe([(0.01, 0), (0.24, 0.3), (0.24, 0.42), (0.01, 0.78)], C, (0, 0, 0.24), n=6, smooth=False)
    for i in range(4):
        a = pi / 4 + i * pi / 2
        crystal(0.07, 0.24, (0.52 * cos(a), 0.52 * sin(a), -0.38), C)


def house(wall, roof, trim, w=0.95):
    rbox((w, 0.8, 0.62), (0, 0, -0.25), wall, 0.02)
    plate([(-w / 2, 0), (w / 2, 0), (0, 0.5)], 0.78, wall, (0, 0, 0.05), bevel=0.01)
    for s in (-1, 1):
        rbox((0.84, 1.04, 0.1), (s * 0.29, 0, 0.32), roof, 0.03, (0, s * 45, 0))
    rbox((0.24, 0.06, 0.42), (0, -0.4, -0.35), trim, 0.03)
    ball(0.028, (0.07, -0.44, -0.35), GOLD)
    for s in (-1, 1):
        rbox((0.19, 0.06, 0.19), (s * 0.31, -0.4, -0.2), M("#ffd66a", 0.3, emit=0.5), 0.02)
    ring(0.09, 0.03, (0, -0.4, 0.22), trim)


@icon(az=30, el=20)
def build_clubhouse():
    rbox((0.17, 0.17, 0.5), (0.27, 0.2, 0.5), M("#a8a296", 0.8), 0.02)
    house(M("#f2e2bc", 0.7), M("#d8553a", 0.5), DKWOOD)
    rbox((1.25, 1.1, 0.1), (0, 0, -0.6), M("#5cc044", 0.7), 0.04)


@icon(az=16, el=12)
def build_scarecrow():
    cyl(0.05, 1.5, (0, 0.05, -0.3), WOOD)
    cyl(0.045, 1.35, (0, 0.05, 0.02), WOOD, (0, 90, 0))
    grouped(lambda: torso(M("#c8503a", 0.7), M("#c8503a", 0.7), 0.05, 0.42, 0.5), (0, 0, -0.18), (0, 0, 0), 0.66)
    for s in (-1, 1):
        for k in (-1, 0, 1):
            cone(0.03, 0.18, (s * 0.62, 0, 0.02), M("#ffcf5a", 0.6), (0, s * (90 + k * 24), 0))
    ball(0.29, (0, -0.03, 0.46), M("#ff8a24", 0.45), (1.12, 1, 0.92))
    for s in (-1, 1):
        plate([(-0.06, 0), (0.06, 0), (0, 0.1)], 0.08, BLACK, (s * 0.11, -0.3, 0.48), bevel=0.01)
    smile((0, -0.32, 0.38), 0.11, BLACK, 0.025)
    lathe([(0.46, 0.64), (0.44, 0.68), (0.26, 0.7), (0.22, 0.95), (0.05, 1.02)], M("#d8a848", 0.7))


@icon(az=20, el=18)
def build_planter():
    rbox((1.3, 0.62, 0.42), (0, 0, -0.32), WOOD, 0.05)
    for z in (-0.46, -0.2):
        rbox((1.36, 0.68, 0.06), (0, 0, z), DKWOOD, 0.02)
    for i in range(9):
        x, y = -0.52 + (i % 5) * 0.26, (-0.16, 0.14)[i // 5]
        ball(0.17, (x, y, -0.02), LEAF)
        m = (PINK, M("#ffd23a", 0.4), WHITE, PURPLE)[i % 4]
        for k in range(5):
            ball(0.075, (x + 0.09 * cos(2 * pi * k / 5), y - 0.1, 0.26 + 0.09 * sin(2 * pi * k / 5) + 0.08 * (i % 2)), m, (1, 0.6, 1))
        ball(0.05, (x, y - 0.15, 0.26 + 0.08 * (i % 2)), GOLD)


@icon(az=10, el=12)
def build_jack_lantern():
    pumpkin()
    G = M("#ffe05a", 0.4, emit=0.9)
    for s in (-1, 1):
        plate([(-0.11, 0), (0.11, 0), (0, 0.17)], 0.1, G, (s * 0.22, -0.6, 0.06), bevel=0.01)
    plate([(-0.34, 0.08), (-0.17, 0), (-0.1, 0.07), (-0.03, -0.01), (0.05, 0.07), (0.14, 0), (0.34, 0.08), (0.2, -0.13), (0.06, -0.18), (0, -0.1), (-0.08, -0.18), (-0.2, -0.13)], 0.1, G, (0, -0.62, -0.16), bevel=0.01)


@icon(az=16, el=20)
def build_campfire():
    for i in range(9):
        a = 2 * pi * i / 9
        ball(0.17, (0.62 * cos(a), 0.62 * sin(a), -0.5), (IRON, M("#8d8896", 0.8))[i % 2], (1, 0.9, 0.75))
    for i in range(3):
        a = 120 * i + 30
        tube([(0.5 * cos(radians(a)), 0.5 * sin(radians(a)), -0.5), (-0.12 * cos(radians(a)), -0.12 * sin(radians(a)), -0.12)], 0.1, (WOOD, DKWOOD, WOOD)[i], smooth=False)
    flame(0.95, (0, -0.1, 0.2))


@icon(az=22, el=12)
def build_lamp():
    lathe([(0.24, -1.1), (0.22, -1.0), (0.1, -0.92), (0.06, -0.8), (0.05, 0.3), (0.12, 0.36)], DARK)
    lathe([(0.17, 0.36), (0.26, 0.8)], M("#ffe07a", 0.3, emit=0.8), n=4, rot=(0, 0, 45), smooth=False)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tube([(sx * 0.125, sy * 0.125, 0.36), (sx * 0.19, sy * 0.19, 0.8)], 0.025, DARK, smooth=False)
    lathe([(0.4, 0.78), (0.36, 0.84), (0.08, 1.08)], DARK, n=4, rot=(0, 0, 45), smooth=False)
    ball(0.07, (0, 0, 1.13), GOLD)


@icon(az=18, el=14)
def build_beehive():
    H, K = M("#f4c65a", 0.6), M("#dca23c", 0.6)
    for i, r in enumerate((0.46, 0.53, 0.52, 0.45, 0.34, 0.2)):
        ring(r, 0.115, (0, 0, -0.42 + i * 0.17), H if i % 2 else K, (0, 0, 0))
    lathe([(0.42, -0.5), (0.52, -0.2), (0.42, 0.2), (0.1, 0.5)], K)
    ball(0.13, (0.03, -0.6, -0.26), BLACK, (1, 0.5, 1))
    rbox((1.3, 1.1, 0.1), (0, 0, -0.58), WOOD, 0.03)
    for x, z in ((-0.62, 0.3), (0.62, 0.02)):
        ball(0.12, (x, -0.5, z), GOLD, (1.3, 0.9, 0.95))
        ring(0.11, 0.028, (x + 0.02, -0.5, z), BLACK, (0, 90, 0))
        for s in (-1, 1):
            ball(0.09, (x + s * 0.05, -0.5, z + 0.15), WHITE, (0.6, 0.4, 1.1), (0, s * 28, 0))


@icon(az=26, el=18)
def build_well():
    for k in range(3):
        for i in range(12):
            a = 360 * (i + 0.5 * (k % 2)) / 12
            rbox((0.18, 0.3, 0.19), (0.56 * cos(radians(a)), 0.56 * sin(radians(a)), -0.62 + k * 0.2), (IRON, M("#8d8896", 0.8), M("#b8b2bc", 0.8))[(i + k) % 3], 0.04, (0, 0, a))
    cyl(0.5, 0.04, (0, 0, -0.2), BLUE)
    for s in (-1, 1):
        rbox((0.12, 0.12, 1.05), (s * 0.58, 0, 0.15), DKWOOD, 0.03)
        rbox((1.6, 0.66, 0.08), (0, s * 0.27, 0.74), M("#d8503a", 0.5), 0.03, (s * -36, 0, 0))
    cyl(0.05, 1.3, (0, 0, 0.36), WOOD, (0, 90, 0))
    tube([(0, 0, 0.36), (0, 0, 0.1)], 0.02, CREAM, smooth=False)
    lathe([(0.12, -0.08), (0.16, 0.12)], WOOD, (0, 0, -0.02))


@icon(az=22, el=12)
def build_windmill():
    lathe([(0.56, -1.0), (0.54, -0.72)], IRON, n=10, smooth=False)
    lathe([(0.5, -0.74), (0.36, 0.42)], CREAM, n=10, smooth=False)
    lathe([(0.5, 0.4), (0.44, 0.48), (0.2, 0.76), (0.02, 0.9)], M("#d8503a", 0.5), n=10, smooth=False)
    rbox((0.28, 0.12, 0.46), (0, -0.48, -0.72), DKWOOD, 0.04)
    rbox((0.18, 0.1, 0.2), (0, -0.44, -0.1), M("#ffe07a", 0.3, emit=0.6), 0.03)
    cyl(0.06, 0.34, (0, -0.48, 0.3), DARK, (90, 0, 0))
    for i in range(4):
        def sail():
            rbox((0.05, 0.05, 0.95), (0, 0, 0.48), DKWOOD, 0.01)
            rbox((0.24, 0.025, 0.72), (0.12, 0.01, 0.56), WHITE, 0.01, (0, 0, 14))
            for k in range(4):
                rbox((0.25, 0.04, 0.025), (0.12, -0.01, 0.24 + k * 0.21), WOOD, 0.008, (0, 0, 14))
        grouped(sail, (0, -0.64, 0.3), (0, 28 + 90 * i, 0))
    ball(0.1, (0, -0.68, 0.3), GOLD)


# ------------------------------------------------------------------ HUD symbols

def coin(loc, rot=(90, 0, 0), r=0.4):
    x, y, z = loc
    def f():
        cyl(r, 0.13, (0, 0, 0), GOLD, bevel=0.04)
        ring(r * 0.8, 0.03, (0, 0, 0.07), M("#ffe07a", 0.2, 0.4), (0, 0, 0))
        plate(star(r * 0.52, r * 0.23), 0.05, M("#ffe07a", 0.2, 0.4), (0, 0, 0.08), (-90, 0, 0), 0.01)
    grouped(f, loc, rot)


@icon(az=16, el=18)
def ui_gold():
    for i, (x, y) in enumerate(((0, 0), (0.04, -0.02), (-0.03, 0.01))):
        coin((-0.25 + x, y, -0.42 + i * 0.14), (0, 0, 0))
    coin((0.42, -0.12, -0.42), (0, 0, 0))
    coin((0.2, -0.3, 0.1), (78, 0, 12), 0.5)


@icon(az=16, el=14)
def ui_trophy():
    lathe([(0.34, -0.72), (0.34, -0.6), (0.3, -0.56)], DKWOOD)
    lathe([(0.24, -0.56), (0.1, -0.44), (0.08, -0.26), (0.24, -0.14), (0.44, 0.16), (0.48, 0.56), (0.5, 0.6), (0.42, 0.6)], GOLD)
    for s in (-1, 1):
        tube([(s * 0.44, 0, 0.42), (s * 0.78, 0, 0.44), (s * 0.7, 0, 0.02), (s * 0.3, 0, -0.06)], 0.055, GOLD)
    plate(star(0.2, 0.09), 0.08, WHITE, (0, -0.47, 0.24), (-8, 0, 0), 0.02)


@icon(az=18, el=10)
def ui_kills():
    skull()


@icon(az=18, el=14)
def ui_bag():
    L = M("#c8743a", 0.55)
    lathe([(0.46, -0.66), (0.56, -0.56), (0.56, -0.1), (0.46, 0.26), (0.28, 0.44), (0.1, 0.48)], L, scale=(1, 0.72, 1))
    ball(0.5, (0, -0.06, 0.16), M("#e08a48", 0.5), (1.02, 0.78, 0.66))
    rbox((0.62, 0.3, 0.4), (0, -0.36, -0.36), M("#e08a48", 0.5), 0.1)
    rbox((0.64, 0.32, 0.12), (0, -0.37, -0.2), M("#a85a28", 0.5), 0.05)
    rbox((0.13, 0.1, 0.2), (0, -0.55, -0.24), GOLD, 0.03)
    for s in (-1, 1):
        rbox((0.1, 0.1, 0.5), (s * 0.3, -0.38, 0.16), M("#7a3e1c", 0.5), 0.03, (-22, 0, 0))
        rbox((0.13, 0.08, 0.1), (s * 0.3, -0.46, 0.08), GOLD, 0.02)
    ring(0.15, 0.05, (0, 0, 0.5), M("#7a3e1c", 0.5))


@icon(az=26, el=16)
def ui_guild():
    S, R = M("#d8d2e4", 0.7), M("#7a4be0", 0.45)
    rbox((0.9, 0.5, 0.62), (0, 0, -0.3), S, 0.03)
    for i in range(4):
        rbox((0.14, 0.5, 0.14), (-0.33 + i * 0.22, 0, 0.06), S, 0.02)
    for s in (-1, 1):
        cyl(0.23, 1.0, (s * 0.52, -0.08, -0.12), S)
        cone(0.32, 0.5, (s * 0.52, -0.08, 0.38), R)
        rbox((0.09, 0.06, 0.2), (s * 0.52, -0.3, 0.06), M("#3a2a4a"), 0.03)
    plate([(-0.17, -0.3), (0.17, -0.3), (0.17, 0.02), (0.1, 0.13), (0, 0.17), (-0.1, 0.13), (-0.17, 0.02)], 0.08, DKWOOD, (0, -0.25, -0.31), bevel=0.02)
    cyl(0.025, 0.5, (0, 0, 0.32), DKWOOD)
    plate([(0, 0), (0.34, -0.1), (0, -0.22)], 0.05, PINK, (0.02, 0, 0.58), bevel=0.02)


@icon(az=14, el=10)
def ui_chat():
    o = [(-0.7, 0.42), (-0.55, 0.55), (0.55, 0.55), (0.7, 0.42), (0.7, -0.2), (0.55, -0.34), (-0.12, -0.34), (-0.46, -0.68), (-0.42, -0.34), (-0.55, -0.34), (-0.7, -0.2)]
    plate(o, 0.3, WHITE, bevel=0.1, seg=5)
    for x, m in ((-0.34, PINK), (0, M("#ffb03a", 0.4)), (0.34, M("#4aa8f0", 0.4))):
        ball(0.115, (x, -0.17, 0.11), m, (1, 0.6, 1))


def speaker():
    S = M("#e6e0f4", 0.35)
    rbox((0.3, 0.34, 0.4), (-0.42, 0, 0), S, 0.05)
    lathe([(0.17, -0.3), (0.46, 0.12), (0.48, 0.18)], S, (-0.18, 0, 0), (0, 90, 0))
    lathe([(0.4, 0), (0.12, 0.03)], M("#4a3a6a", 0.5), (0.005, 0, 0), (0, 90, 0))
    ball(0.13, (-0.02, 0, 0), PINK)


@icon(az=-34, el=14)
def ui_sound():
    speaker()
    for r in (0.34, 0.6):
        tube([(0.12 + r * cos(radians(a)), 0, r * sin(radians(a))) for a in range(-44, 45, 11)], 0.055, M("#c8ff2e", 0.35, emit=0.25))


@icon(az=-34, el=14)
def ui_mute():
    speaker()
    for a in (45, -45):
        rbox((0.13, 0.13, 0.62), (0.56, 0, 0), RED, 0.05, (0, a, 0))


@icon(az=30, el=16)
def ui_camera():
    B = M("#5a4a86", 0.35)
    rbox((0.62, 0.95, 0.56), (0, 0.1, -0.1), B, 0.1)
    cyl(0.26, 0.24, (0, -0.42, -0.1), M("#e6e0f4", 0.3), (90, 0, 0))
    cyl(0.18, 0.06, (0, -0.55, -0.1), M("#4cc6ff", 0.08, emit=0.3), (90, 0, 0))
    for y in (-0.14, 0.38):
        cyl(0.25, 0.2, (0, y, 0.38), PINK, (0, 90, 0))
        cyl(0.09, 0.24, (0, y, 0.38), WHITE, (0, 90, 0))
    ball(0.05, (0.22, -0.4, 0.13), M("#ff4a4a", 0.3, emit=0.8))


@icon(az=0, el=6)
def ui_eye():
    ball(0.5, (0, 0, 0), WHITE, (1.3, 0.6, 0.86))
    ball(0.28, (0, -0.16, 0), M("#38b0f0", 0.15, emit=0.1), (1, 0.6, 1))
    ball(0.15, (0, -0.26, 0), BLACK, (1, 0.6, 1))
    ball(0.055, (-0.1, -0.36, 0.11), M("#ffffff", 0.2, emit=1))
    tube([(-0.72, -0.06, 0.0), (-0.42, -0.2, 0.36), (0, -0.24, 0.46), (0.42, -0.2, 0.36), (0.72, -0.06, 0.0)], [0.03, 0.08, 0.09, 0.08, 0.03], M("#8a4be0", 0.4))


@icon(az=22, el=14)
def ui_target():
    for r, m, y in ((0.68, RED, 0), (0.5, WHITE, -0.03), (0.32, RED, -0.06), (0.15, M("#ffd23a", 0.3), -0.09)):
        cyl(r, 0.14, (0, y, 0), m, (90, 0, 0))
    cyl(0.035, 0.7, (0.16, -0.36, 0.14), WOOD, (66, 0, 40))
    for a in (0, 90):
        rbox((0.22, 0.24, 0.02), (0.36, -0.6, 0.27), M("#4aa8f0", 0.4), 0.008, (66 - 90, a, 40))


@icon(az=16, el=10)
def ui_bolt():
    bolt(1.1, (0, 0, 0), M("#ffd91f", 0.25, emit=0.3), 0.2)


@icon(az=0, el=6)
def ui_swords():
    for s in (-1, 1):
        def f():
            blade([(0, 0, 0.17), (1.0, 0, 0.15), (1.3, 0, 0.002)], 0.07, STEEL)
            hilt(-0.03, GOLD, M("#7a2a4a"), GOLD, 0.3)
        grouped(f, (-s * 0.42, -0.1 * s, -0.42), (0, s * 45, 0))


@icon(az=-16, el=14)
def ui_jump():
    grouped(ICONS["winged_boots"][0], (0, 0, 0.1))
    for x, h in ((-0.42, 0.3), (0.05, 0.4), (0.5, 0.3)):
        rbox((0.08, 0.08, h), (x, -0.1, -0.78 - h * 0.3), M("#ffffff", 0.3, emit=0.4), 0.035)


@icon(az=0, el=6)
def ui_roll():
    C = M("#8fdcff", 0.25, emit=0.15)
    tube([(0.52 * cos(radians(a)), 0, 0.52 * sin(radians(a))) for a in range(130, -151, -20)], 0.11, C)
    plate([(-0.3, 0), (0.3, 0), (0, 0.46)], 0.22, C, (-0.42, 0, -0.32), (0, -65, 0), 0.05)
    ball(0.19, (0, 0, 0), WHITE)


@icon(tilt=38, az=16, el=14)
def ui_hammer():
    cyl(0.075, 1.2, (0, 0, -0.35), WOOD)
    rbox((0.78, 0.34, 0.36), (0, 0, 0.32), IRON, 0.06)
    for s in (-1, 1):
        rbox((0.12, 0.4, 0.42), (s * 0.4, 0, 0.32), STEEL, 0.05)
    cyl(0.1, 0.2, (0, 0, -0.9), LEATHER)


@icon(tilt=38, az=14, el=12)
def ui_pickaxe():
    cyl(0.07, 1.35, (0, 0, -0.3), WOOD)
    tube([(-0.78, 0, 0.08), (-0.4, 0, 0.36), (0, 0, 0.42), (0.4, 0, 0.36), (0.78, 0, 0.08)], [0.015, 0.09, 0.13, 0.09, 0.015], STEEL)
    rbox((0.22, 0.24, 0.26), (0, 0, 0.4), IRON, 0.04)


@icon(az=16, el=10)
def ui_craft():
    lathe([(0.01, -0.02), (0.0, 0.0)], IRON)
    rbox((0.62, 0.42, 0.16), (0.05, 0, -0.62), IRON, 0.04)
    rbox((0.34, 0.3, 0.26), (0.05, 0, -0.44), IRON, 0.04)
    rbox((0.92, 0.42, 0.26), (0.1, 0, -0.22), STEEL, 0.05)
    cone(0.16, 0.44, (-0.32, 0, -0.2), STEEL, (0, -90, 0))
    grouped(ICONS["ui_hammer"][0], (0.18, -0.05, 0.38), (0, -52, 0), 0.62)


@icon(az=24, el=12)
def ui_sail():
    H = M("#a8623a", 0.55, tex="wood", scale=2)
    plate([(-0.75, 0.12), (0.8, 0.16), (0.55, -0.24), (-0.5, -0.24)], 0.44, H, (0, 0, -0.42), bevel=0.1, seg=4)
    cyl(0.04, 1.25, (0, 0, 0.2), DKWOOD)
    plate([(0.06, 0.72), (0.12, -0.2), (0.7, -0.2), (0.5, 0.25)], 0.09, CREAM, bevel=0.035)
    plate([(-0.06, 0.58), (-0.1, -0.2), (-0.56, -0.2)], 0.09, RED, bevel=0.035)
    plate([(0, 0), (0.28, -0.08), (0, -0.17)], 0.04, PINK, (0.03, 0, 0.84), bevel=0.01)
    W = M("#48b8f0", 0.2, emit=0.1)
    for x in (-0.66, -0.33, 0, 0.33, 0.66):
        ball(0.2, (x, -0.2, -0.72), W, (1.15, 0.8, 0.5))


@icon(az=24, el=12)
def ui_leave():
    rbox((0.94, 0.16, 1.4), (0, 0.06, 0), M("#e8c89a", 0.6), 0.05)
    rbox((0.7, 0.16, 1.2), (0, 0.02, -0.06), M("#2a1a3a", 0.8), 0.02)
    rbox((0.68, 0.09, 1.18), (-0.13, -0.26, -0.06), M("#b8743c", 0.6, tex="wood", scale=2), 0.03, (0, 0, -52))
    G = M("#c8ff2e", 0.3, emit=0.3)
    rbox((0.42, 0.14, 0.15), (0.36, -0.4, -0.1), G, 0.04)
    plate([(0, 0.24), (0, -0.24), (0.32, 0)], 0.14, G, (0.55, -0.4, -0.1), bevel=0.04)


@icon(az=20, el=12)
def ui_shop():
    W = M("#d0915a", 0.6, tex="wood", scale=2)
    rbox((1.1, 0.5, 0.42), (0, 0, -0.5), W, 0.04)
    for s in (-1, 1):
        cyl(0.05, 1.1, (s * 0.5, -0.12, 0.02), DKWOOD)
    for i in range(5):
        m = RED if i % 2 == 0 else CREAM
        rbox((0.26, 0.72, 0.1), (-0.5 + i * 0.25, -0.08, 0.5), m, 0.03, (24, 0, 0))
        ball(0.125, (-0.5 + i * 0.25, -0.41, 0.35), m, (1, 0.5, 1))
    for x, m in ((-0.32, RED), (-0.08, M("#ffb03a", 0.4)), (0.16, LEAF), (0.36, PURPLE)):
        ball(0.13, (x, -0.12, -0.24), m)


@icon(az=0, el=8)
def ui_anchor():
    ring(0.15, 0.06, (0, 0, 0.66), GOLD)
    cyl(0.075, 1.15, (0, 0, 0), STEEL)
    cyl(0.06, 0.62, (0, 0, 0.36), STEEL, (0, 90, 0))
    tube([(-0.62, 0, -0.18), (-0.5, 0, -0.58), (0, 0, -0.72), (0.5, 0, -0.58), (0.62, 0, -0.18)], 0.085, STEEL)
    for s in (-1, 1):
        plate([(-0.17, 0), (0.17, 0), (0, 0.27)], 0.14, STEEL, (s * 0.62, 0, -0.22), (0, s * 8, 0), 0.03)


@icon(az=18, el=20)
def ui_island():
    ball(0.8, (0, 0, -0.6), M("#48b8f0", 0.15, emit=0.1), (1, 0.8, 0.2))
    ball(0.6, (0, 0, -0.52), M("#ffdf9a", 0.8), (1, 0.8, 0.34))
    tube([(-0.05, 0, -0.4), (0.0, 0, 0.0), (0.16, 0, 0.36)], [0.09, 0.075, 0.06], WOOD)
    for a in range(0, 360, 60):
        def f():
            tube([(0, 0, 0), (0.28, 0, 0.14), (0.52, 0, -0.02), (0.62, 0, -0.26)], [0.06, 0.1, 0.075, 0.01], GREEN)
        grouped(f, (0.16, 0, 0.38), (0, 0, a + 20))
    for s in (-1, 1):
        ball(0.08, (0.16 + s * 0.07, -0.1, 0.3), DKWOOD)


@icon(az=0, el=10)
def ui_paw():
    P = M("#ff9a5a", 0.45)
    ball(0.38, (0, 0, -0.2), P, (1.12, 0.5, 0.9))
    for x, z, a in ((-0.5, 0.12, -24), (-0.19, 0.42, -8), (0.19, 0.42, 8), (0.5, 0.12, 24)):
        ball(0.17, (x, 0, z), P, (0.9, 0.7, 1.25), (0, a, 0))


@icon(az=0, el=6)
def ui_turn():
    C = M("#ffffff", 0.35)
    tube([(0.5 * cos(radians(a)), 0, 0.5 * sin(radians(a))) for a in range(60, 361, 20)], 0.1, C)
    plate([(-0.28, 0), (0.28, 0), (0, 0.42)], 0.2, C, (0.5, 0, -0.06), (0, 4, 0), 0.05)


@icon(az=18, el=14)
def ui_gear():
    S = M("#c9bff0", 0.3, 0.3)
    cyl(0.5, 0.24, (0, 0, 0), S, (90, 0, 0), bevel=0.05)
    for i in range(8):
        rbox((0.24, 0.22, 0.3), (0.56 * sin(pi * i / 4), 0, 0.56 * cos(pi * i / 4)), S, 0.05, (0, 45 * i, 0))
    ring(0.27, 0.07, (0, -0.12, 0), PURPLE)
    cyl(0.23, 0.28, (0, 0, 0), M("#2a1a3a", 0.7), (90, 0, 0), bevel=0.02)


@icon(az=18, el=12)
def ui_quest():
    rbox((0.86, 0.08, 1.05), (0, 0, 0), CREAM, 0.03)
    for z in (-0.55, 0.55):
        cyl(0.12, 1.08, (0, -0.02, z), M("#e8c88a", 0.6), (0, 90, 0))
        for s in (-1, 1):
            ball(0.1, (s * 0.58, -0.02, z), RED)
    for i, w in enumerate((0.56, 0.42, 0.5)):
        rbox((w, 0.03, 0.06), (-0.28 + w / 2, -0.05, 0.28 - i * 0.18), M("#9a6a3a"), 0.01)
    cyl(0.13, 0.05, (0.2, -0.07, -0.3), RED, (90, 0, 0))


# ------------------------------------------------------------------ panel frames and the minimap bezel
# Looked at straight on (az = el = 0) and framed exactly, so a browser can slice them.

def rrect(w, h, r, n=8):
    pts = []
    for cx, cz, a0 in ((w - r, h - r, 0), (-w + r, h - r, 90), (-w + r, -h + r, 180), (w - r, -h + r, 270)):
        pts += [(cx + r * cos(radians(a0 + 90 * i / n)), cz + r * sin(radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return pts


def frame_bar(s, r, thick, m, y=0.0, squash=1.0):
    o = tube([(x, y, z) for x, z in rrect(s, s, r, 10)], thick, m, smooth=False, closed=True)
    o.scale = (1, squash, 1)
    return o


@icon(az=0, el=0, size=384, pad=1.0)
def frame_wood():
    """Shops, crafting, trading: a carved timber frame with gold corners."""
    frame_bar(0.86, 0.12, 0.115, M("#8a5230", 0.55, tex="wood", scale=1.3))
    frame_bar(0.76, 0.05, 0.03, GOLD, -0.06)
    frame_bar(0.955, 0.17, 0.032, M("#5a3018", 0.6), -0.04)
    for x in (-1, 1):
        for z in (-1, 1):
            grouped(lambda: (plate([(-0.17, 0.17), (0.2, 0.17), (0.13, 0.03), (0.0, 0.0), (-0.03, -0.13), (-0.17, -0.2)], 0.1, GOLD, (0, 0, 0), bevel=0.04, seg=4),
                             ball(0.05, (-0.06, -0.07, 0.06), M("#ff3f7a", 0.12, emit=0.15))), (x * 0.815, -0.14, z * 0.815), (0, 0 if (x, z) == (-1, 1) else 90 if (x, z) == (1, 1) else 180 if (x, z) == (1, -1) else 270, 0))


@icon(az=0, el=0, size=384, pad=1.0)
def frame_dark():
    """HUD panels: a slim violet enamel rail, gold-lined, with a stud in each corner."""
    frame_bar(0.91, 0.24, 0.075, M("#6a2f96", 0.3, 0.25))
    frame_bar(0.845, 0.19, 0.02, GOLD, -0.05)
    for x in (-1, 1):
        for z in (-1, 1):
            ball(0.068, (x * 0.845, -0.07, z * 0.845), GOLD, (1, 0.6, 1))


@icon(az=0, el=0, size=512, pad=1.0)
def ring_map():
    """The minimap's bezel: transparent in the middle."""
    ring(0.9, 0.085, (0, 0, 0), M("#5f2a8a", 0.3, 0.3))
    ring(0.965, 0.03, (0, -0.02, 0), GOLD)
    ring(0.825, 0.022, (0, -0.05, 0), GOLD)
    for i in range(12):
        a = radians(30 * i)
        if i % 3 == 0:
            gem(0.07, 0.07, (0.9 * sin(a), -0.06, 0.9 * cos(a)), M("#c8ff2e", 0.12, emit=0.35), 8, (90, 0, 0))
            ring(0.075, 0.018, (0.9 * sin(a), -0.08, 0.9 * cos(a)), GOLD)
        else:
            ball(0.026, (0.9 * sin(a), -0.085, 0.9 * cos(a)), GOLD)


@icon(az=0, el=0, size=256, pad=1.0)
def ring_avatar():
    ring(0.86, 0.12, (0, 0, 0), GOLD)
    ring(0.745, 0.03, (0, -0.06, 0), M("#6a2f96", 0.3, 0.25))
    for i in range(4):
        a = radians(45 + 90 * i)
        ball(0.07, (0.86 * sin(a), -0.09, 0.86 * cos(a)), PURPLE)


def shoot(s, cam, name, fn, o):
    PARTS.clear()
    fn()
    bpy.context.view_layer.update()
    T = Matrix.Rotation(radians(o["tilt"]), 4, "Y")
    for p in PARTS:
        p.matrix_world = T @ p.matrix_world
    bpy.context.view_layer.update()
    az, el = radians(o["az"]), radians(o["el"])
    d = Vector((sin(az) * cos(el), -cos(az) * cos(el), sin(el)))
    R = (-d).to_track_quat("-Z", "Y").to_matrix()
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((9, 9)), Vector((-9, -9))
    for p in PARTS:
        e = p.evaluated_get(dg)
        me = e.to_mesh()
        X = R.transposed() @ e.matrix_world.to_3x3()
        t = R.transposed() @ e.matrix_world.translation
        for v in me.vertices:
            q = X @ v.co + t
            lo.x, lo.y, hi.x, hi.y = min(lo.x, q.x), min(lo.y, q.y), max(hi.x, q.x), max(hi.y, q.y)
        e.to_mesh_clear()
    c = (lo + hi) / 2
    cam.rotation_euler = R.to_euler()
    cam.location = R @ Vector((c.x, c.y, 10))
    cam.data.ortho_scale = max(hi - lo) * o["pad"]
    s.render.resolution_x = s.render.resolution_y = o["size"]
    s.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    for p in PARTS:
        bpy.data.objects.remove(p, do_unlink=True)


def main():
    s, cam = SCENE
    OUT.mkdir(parents=True, exist_ok=True)
    unknown = ONLY - set(ICONS)
    if unknown:
        sys.exit(f"no such icon: {', '.join(sorted(unknown))}")
    todo = [n for n in ICONS if not ONLY or n in ONLY]
    for i, n in enumerate(todo):
        shoot(s, cam, n, *ICONS[n])
        print(f"[{i + 1}/{len(todo)}] {n}", flush=True)


main()
