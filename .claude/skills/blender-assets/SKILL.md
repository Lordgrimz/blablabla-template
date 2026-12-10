---
name: blender-assets
description: Building 3D assets for this game with headless Blender (blender -b) driven by Python build scripts in blender/ - meshes, props, modular map and room kits, and sprite-sheet flipbooks for ParticleEmitter VFX - exported as FBX at Roblox's documented scale and limits (20,000 triangles per mesh, 1 Blender unit = 1 stud), previewed by rendering a PNG and looking at it, then imported into Studio. Use whenever the user wants a model, mesh, prop, building, room, map piece, terrain piece, or effect texture made, asks to "use Blender", or reports an imported mesh at the wrong size, rotation or triangle count.
---

# Blender assets

Sources: Roblox Creator Docs "Blender", "General specifications" (modeling), "Importer",
"Particle emitters", "Usage guide for assets" (Open Cloud); Blender manual "Command Line
Arguments"; Blender's Python API docs.

Blender runs with no window (`-b`). You write a Python build script, run it, look at the rendered
preview, and fix the script until it looks right. The script is the source of truth and lives in
git. Its outputs (`blender/out/`) are gitignored and rebuilt on demand.

## Setup check

```
blender --version
```

If that fails, Blender is not on PATH. On Windows the default install is
`C:\Program Files\Blender Foundation\Blender <version>\blender.exe`; ask the user to install it
(`winget install BlenderFoundation.Blender`) or add that folder to PATH. Do not install it yourself
without asking.

## The loop

1. Copy `blender/example_crate.py` to `blender/<asset>.py`. Keep the `sys.path` lines and
   `import roblox_assets`.
2. Build geometry with `bpy.data` and `bmesh`. Prefer them to `bpy.ops`: many operators need a
   UI context and fail or misbehave under `-b`.
3. End with `roblox_assets.export_fbx("<asset>")` then `roblox_assets.render_preview("<asset>")`.
4. Run from the repo root:
   `blender -b --factory-startup --python-exit-code 1 --python blender/<asset>.py`
   Arguments for your script go after `--`; read them from `sys.argv` after the `"--"` entry.
   Keep `--python-exit-code 1`: without it a script that raises still exits 0, and the PNG you
   open next is the stale one from the last good run.
5. Open `blender/out/<asset>.png` and look at it. Fix and rerun. Never report an asset done
   without having looked at its preview.
6. Tell the user how to bring it in (see "Into Studio" below). You cannot import into Studio
   from the command line.

`roblox_assets.py` already does the Roblox parts: an empty scene with Unit System None (1 Blender
unit = 1 stud), the FBX settings from Roblox's Blender guide (Apply Scalings: FBX Unit Scale,
Forward Z, Up Y, selected objects only, modifiers applied, textures embedded), checks that stop
the export when a mesh is over Roblox's triangle limit, inside out or flat (and warn on open
edges), and Cycles on CPU for renders (EEVEE also renders under `-b` but was 4x slower here).

## Roblox limits and rules

- **20,000 triangles per mesh**, counted after modifiers. Split a bigger model into several
  mesh objects; each becomes its own MeshPart.
- Geometry should be **watertight**, **quads where possible**, and **never zero thickness**:
  a wall is a box, not a plane. The export enforces volume; the preview cannot show inside-out
  faces, so a negative scale baked into a bmesh is caught there, not by looking.
- **Front faces Blender -Y.** The export maps Blender (x, y, z) to Roblox (-x, z, y), so -Y
  becomes the MeshPart's Front and Blender +X becomes Roblox -X.
- One mesh object = one MeshPart. Name objects clearly; the names carry into Studio.
- Model at real game scale in studs. A default character is about 5 studs tall; doors are
  about 7-8 studs tall, ceilings 10-12.
- Put each object's origin where it should pivot in Studio (the base center of a prop).
- Collision is set on the MeshPart in Studio (`CollisionFidelity`). For complex meshes, give
  players simple invisible Parts to collide with, or set the mesh to `Box`/`Hull`.

## What to build in Blender, and what not

| Want | Do |
|---|---|
| Props (crates, furniture, rocks, signs) | One script per prop, one mesh each |
| Rooms, buildings | Modular kit: wall, wall-with-door, floor tile, corner, stairs at a shared grid size (say 8 studs). Lay them out in Studio or from Luau, not as one giant mesh |
| A map or level | Kit pieces plus Roblox Terrain and Parts. A whole map as one mesh breaks the triangle limit, collision and streaming |
| VFX | Not meshes. Roblox effects are `ParticleEmitter`, `Beam` and `Trail` (see `roblox-performance`). Blender makes their textures: animate the effect, then `roblox_assets.render_flipbook("<name>", start, end, grid=8)` writes one transparent sprite sheet, frames left to right, top to bottom. Set the emitter's `FlipbookLayout` to the matching `Grid2x2`, `Grid4x4` or `Grid8x8`. `FlipbookMode = OneShot` plays the sheet once over each particle's `Lifetime`; `FlipbookFramerate` caps at 30. Clients low on memory turn flipbooks off, so the effect must still read as a still frame |
| Characters, creatures, organic or highly detailed models | Code-built geometry looks crude here. Prefer a free asset (Poly Haven is CC0; the script can import a downloaded `.glb`/`.fbx` and re-export) or ask the user to provide one |

## Into Studio

- **By hand (default):** Studio, File > Import 3D, pick `blender/out/<asset>.fbx`. Defaults
  match the export (Scale Unit: Stud, World Forward: Front, World Up: Top). "Import Only As
  Model" is on by default; "Merge Meshes" merges every MeshPart into one.
- **Colors:** a plain Blender material color does not come through. A crate exported with a
  brown Principled BSDF imported as grey Plastic (checked in Studio, December 2026). Set the
  MeshPart's `Color` and `Material` in Studio or from Luau, or give the mesh an image texture,
  which the FBX embeds.
- **Open Cloud (optional):** `python scripts/upload-asset.py blender/out/<asset>.fbx --name "<Name>"`
  uploads it as a Model package (20 MB limit) and prints the asset ID; `--asset-id <id>` uploads a
  new version; `--dry-run` sends nothing. Needs `ROBLOX_API_KEY` (Assets API, Read and Write) and
  `ROBLOX_CREATOR_USER_ID` or `ROBLOX_CREATOR_GROUP_ID`. Only run it when the user asks; the
  user inserts it from Toolbox > Inventory > My Packages. Roblox takes about 10-15 seconds to
  process a small FBX; the script waits (create and `--asset-id` update both checked, December 2026).
- **Keeping it in git:** the build script is what you commit. After importing, Studio holds the
  MeshPart. If the game needs it synced, save it from Studio as `.rbxm` into `assets/` (see
  "Studio versus git" in AGENTS.md).

## Checklist

- [ ] Script in `blender/`, outputs only in `blender/out/`
- [ ] Export passed: every mesh under 20,000 triangles, positive volume, no open-edge warnings
- [ ] Sized in studs; origin at the pivot
- [ ] Preview rendered and looked at
- [ ] User told how to import, with the FBX path, and which colors to set in Studio

## Optional: Blender's official MCP server

When the user has Blender open and wants you to work in that window, Blender Lab's MCP server
(see AGENTS.md) gives you its scene, viewport screenshots and a search over Blender's Python API
and manual docs. Use `search_api_docs` when unsure of a bpy call, with plain words or parameter
names (`fbx`, `apply_scale_options`): dotted paths like `export_scene.fbx` match nothing. For a
known dotted name use `get_python_api_docs`. Still keep the asset's build
script in `blender/`: what you do in a live session is not in git.
