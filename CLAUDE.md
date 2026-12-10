@AGENTS.md

- Load the matching skill from `.claude/skills/` before writing Luau, remotes, data or UI code.
- After creating, moving or renaming a file, run the sourcemap command before checking types.
- For 3D models, map pieces or VFX textures, load `blender-assets` and build them with headless
  Blender (`blender -b --factory-startup --python-exit-code 1 --python blender/<asset>.py`). Look at the rendered
  preview before calling an asset done.
- The SessionStart hook already started `rojo serve` (see its output at the top of the
  session). Do not start another. If Studio does not show your change, check that the
  server is up (`curl -s 127.0.0.1:34872/api/rojo`) and ask the user to connect Rojo in
  Studio. Change code in files, never in Studio.
