"""A 4-stud wooden crate. Copy this file to start a new asset.

    blender -b --factory-startup --python-exit-code 1 --python blender/example_crate.py

Writes blender/out/example_crate.fbx and blender/out/example_crate.png.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import roblox_assets  # noqa: E402

roblox_assets.new_scene()

mesh = bpy.data.meshes.new("Crate")
crate = bpy.data.objects.new("Crate", mesh)
bpy.context.scene.collection.objects.link(crate)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=4.0)  # 4 x 4 x 4 studs
bm.to_mesh(mesh)
bm.free()

bevel = crate.modifiers.new("Bevel", "BEVEL")
bevel.width = 0.15
bevel.segments = 2

# Colors the preview only: Studio imports a plain material color as grey. Set the MeshPart's
# Color in Studio, or use an image texture.
wood = bpy.data.materials.new("Wood")
wood.diffuse_color = (0.55, 0.36, 0.2, 1.0)
wood.use_nodes = True
wood.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.36, 0.2, 1.0)
mesh.materials.append(wood)

roblox_assets.export_fbx("example_crate")
roblox_assets.render_preview("example_crate")
