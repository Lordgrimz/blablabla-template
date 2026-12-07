---
name: rojo-workflow
description: How files on disk become Roblox instances in this repo - Rojo file naming (init.server.luau, init.client.luau, init.luau, .server/.client suffixes), .meta.json and .model.json, project files, regenerating the sourcemap, adding Wally packages (wally.toml, wally install, wally-package-types), and what to do when Studio and the filesystem disagree. Use whenever you add, move or rename files or folders, add a package, edit default.project.json or test.project.json, or when a require does not resolve, sync looks wrong, or Studio shows something git does not.
---

# Rojo workflow

Sources: Rojo docs (rojo.space/docs/v7: sync details, project format), Wally README,
luau-lsp README, wally-package-types README.

Rojo is the bridge from the filesystem to the DataModel. `rojo serve` + the Rojo Studio
plugin live-syncs; `rojo build` writes a place file. The filesystem is the source of truth
for code.

## File name to instance

| On disk | In Roblox |
|---|---|
| `Foo.luau` | ModuleScript `Foo` |
| `Foo.server.luau` | Script `Foo` (server) |
| `Foo.client.luau` | LocalScript `Foo` |
| `Foo/` (folder) | Folder `Foo` |
| `Foo/init.luau` | ModuleScript `Foo`; other files in `Foo/` become its children |
| `Foo/init.server.luau` | Script `Foo` with children |
| `Foo/init.client.luau` | LocalScript `Foo` with children |
| `Foo.json` | ModuleScript returning the decoded table |
| `Foo.txt` | StringValue |
| `Foo.model.json`, `Foo.rbxm`, `Foo.rbxmx` | a model (hand-written JSON, or exported from Studio) |
| `Foo.meta.json` / `init.meta.json` | sets properties on `Foo` / on the folder |

Only one `init.*` per folder. This repo uses `src/server/init.server.luau` and
`src/client/init.client.luau` as entry scripts, so `Services/`, `Controllers/`, `UI/` are
their children (`script.Parent.Parent.UI.App` works because of this).

Do not create new `.server.luau` or `.client.luau` scripts. New behaviour goes in a
ModuleScript under `Services/` or `Controllers/`, started by the loader. Two entry
scripts keep start order predictable.

## .meta.json and .model.json

```json
// Foo.meta.json: properties for Foo.luau
{ "properties": { "Disabled": true } }
```

`init.meta.json` may also set `className` to turn a folder into another class, and
`ignoreUnknownInstances` to keep Studio-made children. Hand-written models:

```json
// Remotes.model.json style; this repo creates remotes in code instead (Remotes.luau)
{ "ClassName": "Folder", "Children": [ { "Name": "Ping", "ClassName": "RemoteEvent" } ] }
```

To place a part from a project or model file, set `CFrame`, never `Position`. Rojo drops
`Position` without a warning, because place files don't store it, so the part ends up at the origin:

```json
"CFrame": { "CFrame": { "position": [0, 4, -12], "orientation": [[1, 0, 0], [0, 1, 0], [0, 0, 1]] } }
```

Rojo cannot live-sync every property (terrain, CSG, `MeshPart.MeshId`). Keep that content in
Studio. Models exported from Studio (`.rbxm`) are gitignored everywhere except `assets/`.

## Project files

- `default.project.json`: the game. `**/*.spec.luau` is in `globIgnorePaths`, so specs never ship.
- `test.project.json`: the same tree plus specs, `DevPackages` and the `tests/` runner.
- A node with `$path` is fully managed: children that exist only in Studio are **deleted** on
  sync. A service node without `$path` (`ReplicatedStorage`, `Workspace`) leaves unknown
  children alone. So Studio-built parts go in `Workspace` or other unmapped places, never in
  `ReplicatedStorage.Shared` or `ServerScriptService.Server`.
- Add a new top-level mapping to both project files when tests need it.

## After adding, moving or renaming a file

1. Name it by the table above; start it with `--!strict`.
2. Regenerate the sourcemap (luau-lsp resolves `script.Parent.X` and `ReplicatedStorage.X`
   through it): `rojo sourcemap test.project.json -o sourcemap.json`. Use the test project,
   not `default.project.json`, so specs, `tests/` and `DevPackages/` resolve too.
   VS Code regenerates it automatically while the luau-lsp extension runs.
3. Run `luau-lsp analyze` (see AGENTS.md). An "unknown require" error almost always means a
   stale sourcemap or a typo in the instance path.

## Adding a package

1. Find it on wally.run. Add `Name = "scope/name@x.y.z"` under `[dependencies]` (shared),
   `[server-dependencies]` (server only) or `[dev-dependencies]` (tests).
2. `wally install` (updates `wally.lock`; commit `wally.toml` and `wally.lock`).
3. Regenerate the sourcemap, then `wally-package-types --sourcemap sourcemap.json Packages/`
   (and `ServerPackages/`, `DevPackages/` if you changed those). Wally's link files hide a
   package's types; this tool re-exports them so `--!strict` code sees real types.
4. Require it: `require(ReplicatedStorage.Packages.Name)` or
   `require(ServerStorage.ServerPackages.Name)`.

Never edit files inside `Packages/`, `ServerPackages/` or `DevPackages/`; they are rebuilt by
`wally install` and are git-ignored.

## When Studio and the filesystem disagree

- **Script edited in Studio**: the next sync overwrites it. Copy the change to the file, then sync.
- **Instance missing in Studio**: check the Rojo plugin is connected to the right port and
  project, and the file name matches the table above. Reconnect the plugin.
- **Extra instance in Studio** inside a `$path` folder: Rojo deletes it on sync. Move
  Studio-made content to an unmapped location and save the place.
- **Rename did not apply**: stop the `rojo` processes, run `bash scripts/dev.sh --background`
  to start the server again, and reconnect in Studio.
- **Very wrong state**: `rojo build default.project.json -o build.rbxl` and open the fresh
  place to compare.

Rojo's two-way sync (writing Studio changes back to disk) is experimental and partial. Keep it
off. Code flows one way: disk to Studio.

## Checklist

- [ ] File named for the instance type it should become; no new entry scripts
- [ ] Nothing Studio-made lives inside a `$path` folder
- [ ] Sourcemap regenerated; `luau-lsp analyze` resolves every require
- [ ] Package added to the right realm; `wally.lock` committed; package types regenerated
- [ ] Generated folders, `sourcemap.json` and `.rbxl` files not committed
