"""Helpers for headless Blender scripts that build Roblox assets.

A build script in this folder imports this module, builds geometry with bpy, then calls
export_fbx() and render_preview(). Run it from the repo root:

    blender -b --factory-startup --python-exit-code 1 --python blender/example_crate.py

Everything it writes goes to blender/out/ (gitignored). The script is the source of truth.
Roblox rules used here come from the Creator Docs: "Blender" (units, export settings) and
"General specifications" (20,000 triangles per mesh).
"""

import math
import os

import bmesh
import bpy
from mathutils import Vector

TRIANGLE_LIMIT = 20_000
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def new_scene():
    """Start from an empty scene where 1 Blender unit is 1 stud."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    scene.unit_settings.system_rotation = "DEGREES"
    scene.unit_settings.scale_length = 1.0
    return scene


def mesh_objects():
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def triangle_counts(objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    counts = {}
    for obj in objects:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        counts[obj.name] = len(mesh.loop_triangles)
        evaluated.to_mesh_clear()
    return counts


def shape_checks(objects):
    """Open-edge count and signed volume per mesh, after modifiers.

    Roblox's modeling specifications ask for watertight meshes with volume. A negative volume
    means the faces point inward, which the Cycles preview cannot show (it draws back faces).
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    checks = {}
    for obj in objects:
        evaluated = obj.evaluated_get(depsgraph)
        bm = bmesh.new()
        bm.from_mesh(evaluated.to_mesh())
        open_edges = sum(1 for edge in bm.edges if not edge.is_manifold)
        checks[obj.name] = (open_edges, bm.calc_volume(signed=True))
        bm.free()
        evaluated.to_mesh_clear()
    return checks


def export_fbx(name, objects=None):
    """Export meshes as blender/out/<name>.fbx with Roblox's documented FBX settings.

    Each mesh object becomes one MeshPart in Studio. Fails if any mesh, after modifiers,
    is over Roblox's per-mesh triangle limit, inside out or flat. Warns on open edges.
    """
    objects = objects or mesh_objects()
    counts = triangle_counts(objects)
    for obj_name, count in counts.items():
        print(f"TRIANGLES {obj_name}: {count}")
    over = {n: c for n, c in counts.items() if c > TRIANGLE_LIMIT}
    if over:
        raise SystemExit(f"Over Roblox's {TRIANGLE_LIMIT}-triangle limit per mesh: {over}")

    bad = {}
    for obj_name, (open_edges, volume) in shape_checks(objects).items():
        if open_edges:
            print(f"WARNING {obj_name}: {open_edges} open edges; Roblox wants watertight meshes")
        if volume <= 1e-6:
            bad[obj_name] = round(volume, 4)
    if bad:
        raise SystemExit(f"Inside out (negative volume) or flat (zero volume): {bad}")

    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj in objects)

    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={"MESH", "ARMATURE", "EMPTY"},
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="Z",
        axis_up="Y",
        use_mesh_modifiers=True,
        path_mode="COPY",
        embed_textures=True,
    )
    print(f"EXPORTED {path}")
    return path


def _bounds(objects):
    corners = [obj.matrix_world @ Vector(c) for obj in objects for c in obj.bound_box]
    low = Vector(tuple(min(c[i] for c in corners) for i in range(3)))
    high = Vector(tuple(max(c[i] for c in corners) for i in range(3)))
    return (low + high) / 2, (high - low).length / 2


def _add_camera_and_light(center, radius, direction=(1.0, -1.2, 0.8)):
    scene = bpy.context.scene
    camera_data = bpy.data.cameras.new("PreviewCamera")
    camera = bpy.data.objects.new("PreviewCamera", camera_data)
    scene.collection.objects.link(camera)
    distance = radius / math.sin(camera_data.angle / 2) * 1.3
    camera.location = center + Vector(direction).normalized() * distance
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.clip_end = distance * 4
    scene.camera = camera

    sun_data = bpy.data.lights.new("PreviewSun", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("PreviewSun", sun_data)
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)
    return camera, sun


def _use_cycles(samples):
    # Cycles renders without a display; EEVEE needs one.
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    if scene.world is None:
        scene.world = bpy.data.worlds.new("PreviewWorld")
    scene.world.color = (0.25, 0.25, 0.27)


def render_preview(name, objects=None, size=768, samples=32):
    """Render blender/out/<name>.png so you can look at the result. Call after export_fbx."""
    objects = objects or mesh_objects()
    scene = bpy.context.scene
    camera, sun = _add_camera_and_light(*_bounds(objects))
    _use_cycles(samples)
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    path = os.path.join(OUT_DIR, f"{name}.png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera)
    bpy.data.objects.remove(sun)
    print(f"PREVIEW {path}")
    return path


def render_flipbook(name, frame_start, frame_end, grid=8, cell=128, objects=None, samples=16):
    """Render an animation into one grid x grid sprite sheet for a ParticleEmitter flipbook.

    Frames run left to right, top to bottom, sampled evenly from frame_start to frame_end.
    The background is transparent. Match the emitter's FlipbookLayout to the grid
    (Grid2x2, Grid4x4 or Grid8x8).
    """
    import numpy as np

    objects = objects or mesh_objects()
    scene = bpy.context.scene
    count = grid * grid
    step = (frame_end - frame_start) / max(count - 1, 1)
    frames = [round(frame_start + i * step) for i in range(count)]

    # Frame the camera on the effect's largest extent across all frames, with a margin,
    # so no frame is cropped and cells keep the spacing Roblox's flipbook guide asks for.
    center, radius = Vector(), 0.0
    for frame in frames:
        scene.frame_set(frame)
        frame_center, frame_radius = _bounds(objects)
        if frame_radius > radius:
            center, radius = frame_center, frame_radius
    camera, sun = _add_camera_and_light(center, radius, direction=(0.0, -1.0, 0.0))
    _use_cycles(samples)
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = cell
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    frames_dir = os.path.join(OUT_DIR, f"{name}_frames")
    sheet = np.zeros((grid * cell, grid * cell, 4), dtype=np.float32)
    for i, frame in enumerate(frames):
        scene.frame_set(frame)
        frame_path = os.path.join(frames_dir, f"{i:03d}.png")
        scene.render.filepath = frame_path
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(frame_path)
        pixels = np.empty(cell * cell * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        row, col = divmod(i, grid)
        top = (grid - 1 - row) * cell  # Blender stores pixel rows bottom to top
        sheet[top : top + cell, col * cell : (col + 1) * cell] = pixels.reshape(cell, cell, 4)

    out = bpy.data.images.new(name, grid * cell, grid * cell, alpha=True)
    out.pixels.foreach_set(sheet.ravel())
    path = os.path.join(OUT_DIR, f"{name}.png")
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.objects.remove(camera)
    bpy.data.objects.remove(sun)
    print(f"FLIPBOOK {path} ({grid}x{grid}, {cell}px cells)")
    return path
