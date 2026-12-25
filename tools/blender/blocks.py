"""Player building blocks (game/world3d/blocks.js), built in Blender for the Three.js world.

    blender -b -P tools/blender/blocks.py -- game/assets3d/blocks.glb

One .glb with a mesh per block type, named block_<id> (planks, stone, grass,
glass, roof, door), all sharing one baked texture (painted detail x ambient
occlusion). Each is drawn hundreds of times (one InstancedMesh per type), so
the detail is real geometry kept cheap: bevelled boards and bricks, a few
hundred triangles a block.

Same frame as the code-built blocks (blockGeo in game/world3d), in Three.js
terms: a 1 x 1 x 1 cell centred on the origin; the roof slope rises toward +z;
the door is 0.86 wide, 0.12 thick, from y = -0.5 up to 1.46, hinged at x = -0.43.
Blender is Z up with -Y the glTF +z, so below "front" (+z in game) is -Y.
Faces whose material is named blocks_glass are the see-through pane.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

OUT = Path(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "blocks.glb").resolve()
TEX = 1024
SPACING = 3.0  # blocks sit apart while baking so their AO doesn't touch
random.seed(5)


def hexc(h, a=1.0):
    """#rrggbb (sRGB) -> linear RGBA for Blender colour inputs."""
    h = h.lstrip("#")
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [a]


MATS = {}


def material(name, color, kind="flat", scale=4.0, direction="X", spread=0.85):
    """Node material: soft noise, or wave bands (wood grain) varying along `direction`."""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "wood":
        src = nt.nodes.new("ShaderNodeTexWave")
        src.wave_type = "BANDS"
        src.bands_direction = direction
        src.inputs["Scale"].default_value = scale
        src.inputs["Distortion"].default_value = 4.0
        src.inputs["Detail"].default_value = 2.0
    else:
        src = nt.nodes.new("ShaderNodeTexNoise")
        src.inputs["Scale"].default_value = scale
        src.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], src.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    c = hexc(color)
    ramp.color_ramp.elements[0].color = [v * spread for v in c[:3]] + [1]
    ramp.color_ramp.elements[1].color = [min(1, v * 1.08) for v in c[:3]] + [1]
    nt.links.new(src.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    MATS[name] = m
    return m


# ------------------------------------------------------------------ geometry helpers

PARTS = []


def box(size, loc, mat, bevel=0.02, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        mod.limit_method = "ANGLE"
    o.data.materials.append(mat)
    PARTS.append(o)
    return o


def cone(r, h, loc, mat, rot=(0, 0, 0), verts=4):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=0, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    o.data.materials.append(mat)
    PARTS.append(o)
    return o


def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bm.normal_update()
    bm.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    PARTS.append(o)
    return o


def join(name):
    """Join everything built since the last join into one object called name."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.convert(target="MESH")  # applies the bevels
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")  # the cell centre, (0, 0, 0)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    PARTS.clear()
    return o


# ------------------------------------------------------------------ the blocks

def planks():
    """Boards all round: four horizontal boards on each side, four across the top and bottom."""
    shades = [material(f"plank{i}", c, "wood", 9, "Z") for i, c in enumerate(("#c8925e", "#bb8654", "#d09a64", "#c08a58"))]
    tops = [material(f"plank_top{i}", c, "wood", 9, "Y") for i, c in enumerate(("#c8925e", "#bb8654", "#d09a64"))]
    box((0.94, 0.94, 0.94), (0, 0, 0), material("plank_core", "#6a4224"), 0)
    t, n = 0.04, 4
    h = 1 / n
    for r in range(n):
        z = -0.5 + h * (r + 0.5)
        for sy in (-1, 1):  # full-width boards on the -Y / +Y faces
            box((1.0, t, h - 0.012), (0, sy * (0.5 - t / 2), z), random.choice(shades), 0.012)
        for sx in (-1, 1):  # boards between them on the X faces
            box((t, 1.0 - 2 * t, h - 0.012), (sx * (0.5 - t / 2), 0, z), random.choice(shades), 0.012)
    for sz in (-1, 1):
        for r in range(n):
            y = -0.5 + t + (1 - 2 * t) / n * (r + 0.5)
            box((1.0 - 2 * t, (1 - 2 * t) / n - 0.012, t), (0, y, sz * (0.5 - t / 2)), random.choice(tops), 0.012)
    return join("block_planks")


def stone():
    """Four courses of dressed stone, each course two blocks laid the other way to the one below."""
    shades = [material(f"stone{i}", c, "flat", 7) for i, c in enumerate(("#b4b0a8", "#a8a49c", "#bcb8b0", "#9f9b93"))]
    box((0.97, 0.97, 0.97), (0, 0, 0), material("mortar", "#6e6a64", "flat", 20), 0)
    n, g = 4, 0.022
    h = 1 / n
    for r in range(n):
        z = -0.5 + h * (r + 0.5)
        split = 0.42 if r % 2 else 0.58  # joints don't line up course to course
        a, b = split, 1 - split
        for length, centre in ((a, -0.5 + a / 2), (b, 0.5 - b / 2)):
            ins = random.uniform(0, 0.008)  # each stone a hair proud or shy of the face
            size = (length - g, 1 - ins * 2, h - g)
            loc = (centre, 0, z)
            if r % 2:  # odd courses run along Y
                size, loc = (size[1], size[0], size[2]), (0, centre, z)
            box(size, loc, random.choice(shades), 0.03)
    return join("block_stone")


def grass():
    """A dirt block with a soft grass cap that rolls over the edges, and a few tufts on top."""
    dirt = material("dirt", "#a87e52", "flat", 9, spread=0.75)
    turf = material("turf", "#7cbf4a", "flat", 14)
    deep = material("turf_deep", "#5c9a36", "flat", 10)
    box((1.0, 1.0, 0.8), (0, 0, -0.1), dirt, 0.03)
    box((1.0, 1.0, 0.22), (0, 0, 0.39), turf, 0.07)
    box((1.004, 1.004, 0.07), (0, 0, 0.27), deep, 0.025)  # the darker lip where the turf meets the dirt
    for _ in range(6):
        cone(0.035, random.uniform(0.09, 0.15), (random.uniform(-0.38, 0.38), random.uniform(-0.38, 0.38), 0.54), deep,
             rot=(random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), 0))
    return join("block_grass")


def glass():
    """A timber frame on every edge, a pane inside (the pane alone is see-through in the game)."""
    wood = material("glass_frame", "#8a5a34", "wood", 6, "Z")
    pane = material("glass", "#cfeeff", "flat", 3, spread=0.95)
    box((0.9, 0.9, 0.9), (0, 0, 0), pane, 0)
    f = 0.08
    for a in (-1, 1):
        for b in (-1, 1):
            box((f, f, 1.0), (a * (0.5 - f / 2), b * (0.5 - f / 2), 0), wood, 0.012)  # posts
            box((1.0 - 2 * f, f, f), (0, a * (0.5 - f / 2), b * (0.5 - f / 2)), wood, 0.012)  # rails along X
            box((f, 1.0 - 2 * f, f), (a * (0.5 - f / 2), 0, b * (0.5 - f / 2)), wood, 0.012)  # rails along Y
    return join("block_glass")


def roof():
    """A wedge rising toward the front (-Y here, +z in game), shingled in staggered rows."""
    under = material("roof_under", "#7a4a2a", "wood", 8, "X")
    tiles = [material(f"roof{i}", c, "flat", 12) for i, c in enumerate(("#c4553a", "#b84a32", "#cc6044"))]
    # the wedge body, its sloped face a hair below the tiles
    d = 0.02
    mesh("wedge", [(-0.5, -0.5, -0.5), (0.5, -0.5, -0.5), (0.5, 0.5, -0.5), (-0.5, 0.5, -0.5), (-0.5, -0.5, 0.5 - d), (0.5, -0.5, 0.5 - d), (-0.5, 0.5 - d, -0.5), (0.5, 0.5 - d, -0.5)],
         [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 7, 5), (3, 0, 4, 6), (4, 5, 7, 6), (2, 3, 6, 7)], under)
    L = math.sqrt(2)
    rows = 4
    down = (0, 1 / L, -1 / L)  # down the slope
    up_n = (0, 1 / L, 1 / L)   # out of the slope
    for i in range(rows):
        s = (i + 0.5) / rows * L
        cy, cz = -0.5 + s * down[1] + 0.025 * up_n[1], 0.5 + s * down[2] + 0.025 * up_n[2]
        cuts = [0.5, 0.5] if i % 2 == 0 else [0.25, 0.5, 0.25]
        x = -0.5
        for w in cuts:
            box((w - 0.015, L / rows + 0.05, 0.04), (x + w / 2, cy, cz), random.choice(tiles), 0.01,
                rot=(-math.pi / 4 + 0.04, 0, random.uniform(-0.02, 0.02)))
            x += w
    return join("block_roof")


def door():
    """Four upright planks with ledges and a brace behind, iron straps and a ring pull in front."""
    planks_m = [material(f"door{i}", c, "wood", 7, "X") for i, c in enumerate(("#8a5230", "#7e4a2a", "#935a36"))]
    iron = material("iron", "#3a3634", "flat", 20)
    W, T, Z0, Z1 = 0.86, 0.12, -0.5, 1.46
    H, zc = Z1 - Z0, (Z0 + Z1) / 2
    for c in range(4):
        box((W / 4 - 0.01, T * 0.7, H), (-W / 2 + W / 8 + c * W / 4, 0, zc), random.choice(planks_m), 0.012)
    for z in (Z0 + 0.25, Z1 - 0.25):  # ledges on the back, straps on the front
        box((W - 0.06, T * 0.3, 0.14), (0, T * 0.45, z), planks_m[1], 0.015)
        box((W * 0.8, 0.02, 0.06), (-W * 0.1, -T * 0.37, z), iron, 0.006)
    brace = math.atan2(W - 0.12, (Z1 - 0.25) - (Z0 + 0.25))
    box((0.12, T * 0.3, math.hypot(W - 0.12, H - 0.5)), (0, T * 0.45, zc), planks_m[2], 0.015, rot=(0, brace, 0))
    for z in (Z0 + 0.25, Z1 - 0.25):  # hinge pins at the left edge
        box((0.05, 0.05, 0.12), (-W / 2 + 0.02, -T * 0.37, z), iron, 0.01)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.05, minor_radius=0.012, major_segments=10, minor_segments=4,
                                     location=(W / 2 - 0.13, -T * 0.43, 0.42), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object
    o.data.materials.append(iron)
    PARTS.append(o)
    box((0.05, 0.03, 0.05), (W / 2 - 0.13, -T * 0.4, 0.47), iron, 0.008)
    return join("block_door")


# ------------------------------------------------------------------ bake + export

def finish(objs):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("bake")
    scene.world = world
    world.light_settings.distance = 0.25  # AO only from close-by parts: grooves, joints, under the turf
    for i, o in enumerate(objs):
        o.location.x = i * SPACING

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")  # all blocks unwrapped together into one atlas
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 64
    scene.render.bake.margin = 4
    mats = {m for o in objs for m in o.data.materials}

    def target(name):
        img = bpy.data.images.new(name, TEX, TEX, alpha=False)
        for m in mats:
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
    out[:, :3] = c[:, :3] * (0.45 + 0.55 * a)
    final = bpy.data.images.new("blocks_tex", TEX, TEX, alpha=False)
    final.pixels = out.ravel().tolist()

    def baked(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = final
        m.node_tree.links.new(n.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
        return m

    solid, pane = baked("blocks"), baked("blocks_glass")
    for o in objs:
        old = list(o.data.materials)
        is_pane = [m.name == "glass" for m in old]
        o.data.materials.clear()
        o.data.materials.append(solid)
        if any(is_pane):
            o.data.materials.append(pane)
        for p in o.data.polygons:
            p.material_index = 1 if is_pane[p.material_index] else 0
        o.location.x = 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                              export_image_format="JPEG", export_jpeg_quality=88)
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs}
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB) tris {tris}")


bpy.ops.wm.read_factory_settings(use_empty=True)
finish([planks(), stone(), grass(), glass(), roof(), door()])
