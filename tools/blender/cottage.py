"""Taproot town cottages, built in Blender for the Three.js world.

One script, several houses. Each variant has the footprint of a code-built
cottage in game/world3d (TOWN_BUILD.cottage: walls are the tile footprint less
0.7, 1 unit = 1 tile, front facing the street), with bevelled parts, a roof of
shingle rows or thatch, a timber frame, stone foundation, framed windows with
flower boxes, and painted detail plus ambient occlusion baked into one texture.

    blender -b -P tools/blender/cottage.py -- game/assets3d [variant ...]

writes game/assets3d/<variant>.glb for each variant (all of VARIANTS when none
are named). Each .glb holds two meshes sharing one JPEG texture: <variant>, the
full model, and <variant>_lod, about a quarter of the triangles for far away.

Pipeline: build parts with node materials -> apply bevels -> join -> smart UV
unwrap -> bake the diffuse colour and AO into images -> multiply them into one
texture -> one material -> decimated copy for the LOD -> glTF export (Y up,
front = +Z in Three.js).
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_DIR = Path(ARGS[0] if ARGS else ".").resolve()
TEX = 1024
LOD_RATIO = 0.25

TILE_RED = ("#c4553a", "#b84a32", "#cc6040")
TILE_SLATE = ("#5d6b7c", "#52606f", "#68788b")

# W x D walls, H eave height. Window x positions are fractions of W from the centre.
VARIANTS = {
    # the original: 5 x 4 tiles, red tiles, cream plaster, flower boxes all round
    "cottage": dict(W=4.3, D=3.3, H=2.3, seed=7, plaster="#efe2c2", timber="#6a4426", stone=("#a8a296", "#8e887c"),
                    roof="tiles", tiles=TILE_RED, chimney=(0.25, 1 / 6), door=0.0, front=(-1 / 3, 1 / 3), back=(-0.25,),
                    sides=True, braces=True, porch=False),
    # 5 x 4 tiles, blue slate, pale walls, dark beams, door to one side under a porch
    "cottage_slate": dict(W=4.3, D=3.3, H=2.3, seed=11, plaster="#e9e5da", timber="#3f2d21", stone=("#9a978f", "#7f7c75"),
                          roof="tiles", tiles=TILE_SLATE, chimney=(-0.3, 1 / 6), door=0.18, front=(-0.27,), back=(-0.2, 0.2),
                          sides=True, braces=False, porch=True),
    # 4 x 3 tiles, thatched, warm plaster, chimney at the gable end
    "cottage_small": dict(W=3.3, D=2.3, H=2.0, seed=23, plaster="#f1d8bc", timber="#5e3c22", stone=("#aaa08e", "#90867a"),
                          roof="thatch", thatch="#c8a458", chimney=(0.5, 0.0), door=-0.16, front=(0.25,), back=(0.0,),
                          sides=False, braces=False, porch=False),
}

W = D = H = FRONT = 0.0  # set per variant by build()


def hexc(h, a=1.0):
    """#rrggbb (sRGB, as on screen) -> linear RGBA, which is what Blender's colour inputs expect."""
    h = h.lstrip("#")
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [a]


# ------------------------------------------------------------------ materials

MATS = {}


def material(name, color, kind="flat", color2=None, scale=4.0):
    """Node material: flat colour with soft noise, or brick / wood / plank / straw patterns."""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "brick":
        b = nt.nodes.new("ShaderNodeTexBrick")
        b.inputs["Color1"].default_value = hexc(color)
        b.inputs["Color2"].default_value = hexc(color2 or color)
        b.inputs["Mortar"].default_value = hexc("#5e5a58")
        b.inputs["Scale"].default_value = scale
        b.inputs["Mortar Size"].default_value = 0.025
        b.inputs["Mortar Smooth"].default_value = 0.3
        b.inputs["Brick Width"].default_value = 0.5
        b.inputs["Row Height"].default_value = 0.25
        # bricks lie on the walls: u runs along both wall directions, v up
        xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        u = nt.nodes.new("ShaderNodeMath")
        uv = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(tc.outputs["Object"], xyz.inputs[0])
        nt.links.new(xyz.outputs["X"], u.inputs[0])
        nt.links.new(xyz.outputs["Y"], u.inputs[1])
        nt.links.new(u.outputs[0], uv.inputs["X"])
        nt.links.new(xyz.outputs["Z"], uv.inputs["Y"])
        nt.links.new(uv.outputs[0], b.inputs["Vector"])
        nt.links.new(b.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        streaky = kind in ("wood", "plank", "straw")
        ramp_src = nt.nodes.new("ShaderNodeTexWave" if streaky else "ShaderNodeTexNoise")
        if streaky:
            ramp_src.wave_type = "BANDS"
            ramp_src.bands_direction = "Z" if kind == "plank" else "X"
            ramp_src.inputs["Scale"].default_value = scale
            ramp_src.inputs["Distortion"].default_value = {"wood": 6.0, "plank": 1.5, "straw": 3.0}[kind]
        else:
            ramp_src.inputs["Scale"].default_value = scale
            ramp_src.inputs["Detail"].default_value = 3.0
        nt.links.new(tc.outputs["Object"], ramp_src.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        lo, hi = hexc(color), hexc(color)
        k = {"wood": 0.82, "plank": 0.82, "straw": 0.72}.get(kind, 0.9)
        ramp.color_ramp.elements[0].color = [c * k for c in lo[:3]] + [1]
        ramp.color_ramp.elements[1].color = [min(1, c * 1.06) for c in hi[:3]] + [1]
        nt.links.new(ramp_src.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    MATS[name] = m
    return m


def palette(v):
    """The variant's materials, as zero-argument callables (box() etc. take these)."""
    P = {
        "plaster": lambda: material("plaster", v["plaster"], scale=9),
        "timber": lambda: material("timber", v["timber"], "wood", scale=3),
        "stone": lambda: material("stone", v["stone"][0], "brick", v["stone"][1], scale=3.2),
        "door": lambda: material("door", "#8a5230", "plank", scale=7),
        "glass": lambda: material("glass", "#7aaee0", scale=3),
        "gold": lambda: material("gold", "#e0b048"),
        "box": lambda: material("flowerbox", "#7a4a28", "plank", scale=9),
        "leaf": lambda: material("leaf", "#4f9a3a", scale=20),
        "flowers": [lambda i=i, c=c: material(f"flower{i}", c) for i, c in enumerate(("#ff7aa8", "#ffe066", "#ffffff", "#c08aff"))],
        "cap": lambda: material("cap", "#5a5652", scale=8),
    }
    if v["roof"] == "tiles":
        P["tiles"] = [lambda i=i, c=c: material(f"tile{i}", c, scale=12) for i, c in enumerate(v["tiles"])]
        dark = "#" + "".join(f"{int(int(v['tiles'][1][i:i + 2], 16) * 0.72):02x}" for i in (1, 3, 5))
        P["ridge"] = lambda: material("ridge", dark, scale=10)
    else:
        P["thatch"] = lambda: material("thatch", v["thatch"], "straw", scale=26)
        P["ridge"] = lambda: material("thatch_ridge", "#a8853f", "straw", scale=20)
    return P


# ------------------------------------------------------------------ geometry helpers

PARTS = []


def box(size, loc, mat, bevel=0.025, rot=(0, 0, 0), segments=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        mod.limit_method = "ANGLE"
    o.data.materials.append(mat())
    PARTS.append(o)
    return o


def sphere(r, loc, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=loc)
    o = bpy.context.object
    o.scale = scale
    o.data.materials.append(mat())
    PARTS.append(o)
    return o


def cylinder(r, depth, loc, mat, rot=(0, 0, 0), verts=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width = min(r, depth) * 0.25
    mod.segments = 2
    mod.limit_method = "ANGLE"
    o.data.materials.append(mat())
    PARTS.append(o)
    return o


def prism(x0, x1, half, base, top, mat):
    """Attic: a triangular prism along X (ridge on top), the plaster behind the gables."""
    me = bpy.data.meshes.new("attic")
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in [(x0, -half, base), (x0, half, base), (x0, 0, top), (x1, -half, base), (x1, half, base), (x1, 0, top)]]
    for f in ([0, 1, 2], [5, 4, 3], [0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]):
        bm.faces.new([vs[i] for i in f])
    bm.normal_update()
    bm.to_mesh(me)
    o = bpy.data.objects.new("attic", me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat())
    PARTS.append(o)
    return o


# ------------------------------------------------------------------ the cottage

def build(v):
    global W, D, H, FRONT
    W, D, H = v["W"], v["D"], v["H"]
    FRONT = -D / 2  # Blender -Y becomes +Z (the street side) in glTF
    random.seed(v["seed"])
    P = palette(v)
    PLASTER, TIMBER, STONE = P["plaster"], P["timber"], P["stone"]

    # stone foundation and plaster walls
    box((W + 0.18, D + 0.18, 0.5), (0, 0, 0.25), STONE, 0.04)
    box((W, D, H - 0.5), (0, 0, 0.5 + (H - 0.5) / 2), PLASTER, 0.015)
    prism(-W / 2, W / 2, D / 2, H - 0.01, H + D / 2, PLASTER)

    # timber frame: corner posts, sill and eave beams, braces, gable beams
    for sx in (-1, 1):
        for sy in (-1, 1):
            box((0.16, 0.16, H - 0.45), (sx * W / 2, sy * D / 2, 0.5 + (H - 0.5) / 2), TIMBER, 0.02)
    for sy in (-1, 1):
        for z in (0.56, H):
            box((W + 0.06, 0.12, 0.13), (0, sy * (D / 2 + 0.01), z), TIMBER, 0.02)
    for sx in (-1, 1):
        if v["braces"]:
            box((0.11, 0.06, (H - 0.6) * 0.9), (sx * W * 0.31, FRONT - 0.02, 0.5 + (H - 0.5) / 2), TIMBER, 0.015, rot=(0, sx * 0.55, 0))
        for z in (0.56, H):
            box((0.12, D + 0.06, 0.13), (sx * (W / 2 + 0.01), 0, z), TIMBER, 0.02)
        for sy in (-1, 1):  # gable edge beams following the roof pitch
            box((0.1, 0.1, D / 2 * math.sqrt(2) + 0.1), (sx * (W / 2 + 0.03), sy * D / 4, H + D / 4), TIMBER, 0.015, rot=(sy * math.pi / 4, 0, 0))
        box((0.1, 0.1, D / 2), (sx * (W / 2 + 0.03), 0, H + D / 4 - 0.05), TIMBER, 0.015)

    run = D / 2 + 0.4
    L = run * math.sqrt(2)  # slope length, ridge to eave
    top = H + D / 2
    if v["roof"] == "tiles":
        # overlapping shingle rows on both slopes, eaves overhanging, a rounded ridge
        rows = 12
        for sy in (-1, 1):
            for i in range(rows):
                dist = (i + 0.5) / rows * L  # down the slope from the ridge
                y = sy * dist / math.sqrt(2)
                z = top + 0.13 - dist / math.sqrt(2)  # clear of the eave beams
                row_len = W + 0.6
                segs = 7
                for k in range(segs):  # each row in a few tiles so edges stagger
                    seg = row_len / segs
                    x = -row_len / 2 + seg * (k + 0.5) + (0.12 if i % 2 else -0.12)
                    if abs(x) + seg / 2 > row_len / 2 + 0.15:
                        continue
                    tilt = -sy * (math.pi / 4 - 0.035)  # each row a touch shallower than the roof, so its lower edge lifts off the row below
                    box((seg * 0.97, L / rows + 0.08, 0.045), (x, y, z), random.choice(P["tiles"]), 0.012, segments=1,
                        rot=(tilt + random.uniform(-0.01, 0.01), random.uniform(-0.01, 0.01), random.uniform(-0.012, 0.012)))
        cylinder(0.11, W + 0.66, (0, 0, top + 0.16), P["ridge"], rot=(0, math.pi / 2, 0), verts=10)
    else:
        # thatch: a few thick, rounded courses per side, the eaves deep and soft, a bound ridge roll
        rows = 4
        L += 0.15
        for sy in (-1, 1):
            for i in range(rows):
                dist = (i + 0.5) / rows * L
                y = sy * dist / math.sqrt(2)
                z = top + 0.12 - dist / math.sqrt(2)
                box((W + 0.8 + random.uniform(-0.04, 0.04), L / rows + 0.16, 0.2), (random.uniform(-0.03, 0.03), y, z), P["thatch"], 0.07,
                    rot=(-sy * (math.pi / 4 - 0.04), 0, random.uniform(-0.01, 0.01)), segments=2)
        cylinder(0.2, W + 0.86, (0, 0, top + 0.16), P["ridge"], rot=(0, math.pi / 2, 0), verts=12)
        for x in (-W / 3, 0, W / 3):  # binding bands round the ridge roll
            cylinder(0.215, 0.06, (x, 0, top + 0.16), P["timber"], rot=(0, math.pi / 2, 0), verts=12)

    # chimney: (x, y) as fractions of W, D; x = 0.5 sits it on the gable wall
    if v["chimney"]:
        cx, cy = v["chimney"][0] * W, v["chimney"][1] * D
        if abs(v["chimney"][0]) >= 0.5:
            cx = math.copysign(W / 2 + 0.2, cx)
            box((0.5, 0.75, top + 0.6), (cx, cy, (top + 0.6) / 2), STONE, 0.03)
            box((0.62, 0.62, 0.12), (cx, cy, top + 0.66), P["cap"], 0.02)
        else:
            box((0.48, 0.48, 1.5), (cx, cy, top - 0.1), STONE, 0.03)
            box((0.6, 0.6, 0.12), (cx, cy, top + 0.68), P["cap"], 0.02)

    # door: frame, planked door, iron knob, stone step
    dx = v["door"] * W
    dh = min(1.6, H - 0.6)
    box((1.0, 0.1, dh), (dx, FRONT - 0.02, 0.15 + dh / 2), TIMBER, 0.02)
    box((0.78, 0.07, dh - 0.18), (dx, FRONT - 0.06, 0.13 + dh / 2), P["door"], 0.015)
    sphere(0.045, (dx + 0.25, FRONT - 0.12, 0.9), P["gold"])
    box((1.25, 0.5, 0.14), (dx, FRONT - 0.3, 0.07), STONE, 0.03)

    if v["porch"]:  # two posts and a small sloped canopy over the door
        canopy = P["tiles"][0] if v["roof"] == "tiles" else P["thatch"]
        for sx in (-1, 1):
            box((0.12, 0.12, H - 0.5), (dx + sx * 0.72, FRONT - 0.85, (H - 0.5) / 2), TIMBER, 0.02)
        box((1.6, 0.12, 0.13), (dx, FRONT - 0.85, H - 0.5), TIMBER, 0.02)
        box((1.75, 1.1, 0.06), (dx, FRONT - 0.5, H - 0.36), canopy, 0.015, rot=(-0.3, 0, 0))
        box((1.75, 0.08, 0.1), (dx, FRONT - 1.02, H - 0.5), P["ridge"], 0.015)

    # windows: frame, glass, cross, sill and a flower box spilling over
    def window(cx, cz, face_y, side=False):
        n = -1 if face_y < 0 else 1
        if side:  # windows on the gable walls face +-X
            box((0.08, 0.78, 0.78), (cx, 0, cz), TIMBER, 0.015)
            box((0.06, 0.58, 0.58), (cx + n * 0.03, 0, cz), P["glass"], 0.0)
            box((0.05, 0.05, 0.6), (cx + n * 0.06, 0, cz), TIMBER, 0.01, segments=1)
            box((0.05, 0.6, 0.05), (cx + n * 0.06, 0, cz), TIMBER, 0.01, segments=1)
            return
        box((0.8, 0.08, 0.8), (cx, face_y, cz), TIMBER, 0.015)
        box((0.6, 0.06, 0.6), (cx, face_y + n * 0.03, cz), P["glass"], 0.0)
        box((0.05, 0.05, 0.6), (cx, face_y + n * 0.06, cz), TIMBER, 0.01, segments=1)
        box((0.6, 0.05, 0.05), (cx, face_y + n * 0.06, cz), TIMBER, 0.01, segments=1)
        box((0.86, 0.16, 0.06), (cx, face_y + n * 0.08, cz - 0.42), TIMBER, 0.015)
        box((0.78, 0.22, 0.18), (cx, face_y + n * 0.16, cz - 0.55), P["box"], 0.02)
        for j in range(7):
            fx = cx - 0.32 + j * 0.107
            sphere(0.08, (fx, face_y + n * 0.17, cz - 0.42 + random.uniform(-0.02, 0.03)), P["leaf"], (1, 1, 0.8))
            if j % 2 == 0:
                sphere(0.05, (fx + random.uniform(-0.02, 0.02), face_y + n * (0.22 + random.uniform(0, 0.05)), cz - 0.36 + random.uniform(0, 0.05)),
                       random.choice(P["flowers"]))

    wz = min(1.6, H - 0.65)
    for fx in v["front"]:
        window(fx * W, wz, FRONT - 0.01)
    for fx in v["back"]:
        window(fx * W, wz, -FRONT + 0.01)
    if v["sides"]:
        for sx in (-1, 1):
            window(sx * (W / 2 + 0.01), wz, 0, side=True)


# ------------------------------------------------------------------ bake + export

def finish(name, extra=()):
    """Bake and export PARTS as <name>.glb; extra objects (e.g. unlit glow) go in the file as they are."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.convert(target="MESH")  # applies the bevels
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40))

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.render.bake.margin = 6

    def target(img_name):
        img = bpy.data.images.new(img_name, TEX, TEX, alpha=False)
        for m in obj.data.materials:
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = img
            m.node_tree.nodes.active = n
        return img

    color = target("color")
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
    ao = target("ao")
    bpy.ops.object.bake(type="AO")

    c = np.array(color.pixels[:]).reshape(-1, 4)
    a = np.array(ao.pixels[:]).reshape(-1, 4)[:, :1]
    out = c.copy()
    out[:, :3] = c[:, :3] * (0.42 + 0.58 * a)  # soft contact shadows, never fully black
    final = bpy.data.images.new(f"{name}_tex", TEX, TEX, alpha=False)
    final.pixels = out.ravel().tolist()

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = final
    m.node_tree.links.new(n.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    obj.data.materials.clear()
    obj.data.materials.append(m)

    # the far version: same UVs and texture, a quarter of the triangles
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = f"{name}_lod"
    scene.collection.objects.link(lod)
    mod = lod.modifiers.new("lod", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = LOD_RATIO
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = lod
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    lod.select_set(True)
    for o in extra:
        o.select_set(True)
    out_path = OUT_DIR / f"{name}.glb"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out_path), export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                              export_image_format="JPEG", export_jpeg_quality=86)
    quantize_glb(out_path)
    tris = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    print(f"wrote {out_path} ({out_path.stat().st_size // 1024} KB, {tris(obj)} tris, lod {tris(lod)})")


def quantize_glb(path):
    """Rewrite a .glb's vertex data at half size (KHR_mesh_quantization, read natively by Three.js).

    POSITION -> int16 (the node's translation and uniform scale undo it), NORMAL -> int8,
    TEXCOORD_0 -> uint16, all normalized. Blender's exporter can't do this itself.
    """
    import json
    import struct

    raw = path.read_bytes()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gj = json.loads(raw[20:20 + jlen])
    binary = raw[20 + jlen + 8:]
    views = [binary[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in gj["bufferViews"]]
    comps = {"VEC2": 2, "VEC3": 3}

    def read(ai):
        acc = gj["accessors"][ai]
        assert acc["componentType"] == 5126 and "byteStride" not in gj["bufferViews"][acc["bufferView"]]
        return np.frombuffer(views[acc["bufferView"]], np.float32, acc["count"] * comps[acc["type"]]).reshape(-1, comps[acc["type"]])

    def write(ai, ints, ctype, stride=None):
        acc = gj["accessors"][ai]
        bv = gj["bufferViews"][acc["bufferView"]]
        n = ints.shape[1]
        if stride:  # vertex attributes must be 4-byte aligned: pad each element
            padded = np.zeros((ints.shape[0], stride // ints.dtype.itemsize), ints.dtype)
            padded[:, :n] = ints
            ints = padded
            bv["byteStride"] = stride
        views[acc["bufferView"]] = ints.tobytes()
        acc.update(componentType=ctype, normalized=True)
        if "min" in acc:
            acc["min"], acc["max"] = ints[:, :n].min(0).tolist(), ints[:, :n].max(0).tolist()

    for mi, mesh in enumerate(gj["meshes"]):
        lo = np.full(3, np.inf)
        hi = -lo
        for prim in mesh["primitives"]:
            p = read(prim["attributes"]["POSITION"])
            lo, hi = np.minimum(lo, p.min(0)), np.maximum(hi, p.max(0))
        centre, half = (lo + hi) / 2, float((hi - lo).max() / 2) or 1.0
        for prim in mesh["primitives"]:
            at = prim["attributes"]
            write(at["POSITION"], np.round((read(at["POSITION"]) - centre) / half * 32767).astype(np.int16), 5122, 8)
            if "NORMAL" in at:
                write(at["NORMAL"], np.round(np.clip(read(at["NORMAL"]), -1, 1) * 127).astype(np.int8), 5120, 4)
            if "TEXCOORD_0" in at:
                write(at["TEXCOORD_0"], np.round(np.clip(read(at["TEXCOORD_0"]), 0, 1) * 65535).astype(np.uint16), 5123)
        for node in gj["nodes"]:
            if node.get("mesh") == mi:
                assert not any(k in node for k in ("rotation", "scale", "matrix", "translation")), "mesh nodes must be untransformed"
                node["translation"], node["scale"] = centre.tolist(), [half] * 3

    blob = b""
    for i, v in enumerate(views):
        blob += b"\0" * (-len(blob) % 4)
        gj["bufferViews"][i]["byteOffset"] = len(blob)
        gj["bufferViews"][i]["byteLength"] = len(v)
        blob += v
    blob += b"\0" * (-len(blob) % 4)
    gj["buffers"][0]["byteLength"] = len(blob)
    for key in ("extensionsUsed", "extensionsRequired"):
        gj[key] = sorted(set(gj.get(key, [])) | {"KHR_mesh_quantization"})
    js = json.dumps(gj, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


for variant in (ARGS[1:] or list(VARIANTS)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    PARTS.clear()
    build(VARIANTS[variant])
    finish(variant)
