"""Far-distance versions of the Taproot trees (tools/blender/trees.py).

Reads game/assets3d/tree_*.glb as built, collapses each to about a fifth of its
triangles (Decimate), keeps the baked vertex colours, and writes tree_*_lod.glb
beside it. game/world3d swaps a chunk of trees to these once it is far from the
camera. Re-run after rebuilding the trees:

    blender -b -P tools/blender/tree_lod.py -- game/assets3d [ratio]
"""
import sys
from pathlib import Path

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DIR = Path(ARGS[0] if ARGS else ".").resolve()
RATIO = float(ARGS[1]) if len(ARGS) > 1 else 0.2

for name in ("tree_round", "tree_oak", "tree_pine"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(DIR / f"{name}.glb"))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    before = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    mod = obj.modifiers.new("lod", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = RATIO
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    after = len(obj.data.polygons)
    out = DIR / f"{name}_lod.glb"
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=True, export_vertex_color="ACTIVE", export_normals=True)
    print(f"wrote {out} ({out.stat().st_size // 1024} KB, {before} -> {after} tris)")
