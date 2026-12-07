@AGENTS.md

- Load the matching skill from `.claude/skills/` before writing Luau, remotes, data or UI code.
- After creating, moving or renaming a file, run the sourcemap command before checking types.
- The SessionStart hook already started `rojo serve` (see its output at the top of the
  session). Do not start another. If Studio does not show your change, check that the
  server is up (`curl -s 127.0.0.1:34872/api/rojo`) and ask the user to connect Rojo in
  Studio. Change code in files, never in Studio.
