# AGENTS.md

Operating manual for any agent (Claude Code, Codex, Cursor) and any human working in this repo.

## Stack

A Roblox game written in Luau and kept in git. Rojo maps the `src/` folders into the Roblox
DataModel (the game's instance tree) and live-syncs them into Studio. Rokit pins the tool
versions (`rokit.toml`). Wally installs packages (`wally.toml`). StyLua formats, selene lints,
luau-lsp type-checks. UI is React-Lua. Player data is ProfileStore. Tests are Jest-Lua and run
inside Roblox. There is no game framework: a small loader starts services and controllers.

## Folder map

| Path | Runs on | Lands in the DataModel as |
|---|---|---|
| `src/server/` | server only | `ServerScriptService.Server` (Script, from `init.server.luau`) |
| `src/server/Services/` | server only | one ModuleScript per `XService` |
| `src/client/` | each player's device | `StarterPlayer.StarterPlayerScripts.Client` (LocalScript, from `init.client.luau`) |
| `src/client/Controllers/` | client | one ModuleScript per `XController` |
| `src/client/UI/` | client | React-Lua components |
| `src/shared/` | both | `ReplicatedStorage.Shared` (clients can read every byte) |
| `Packages/` | both | `ReplicatedStorage.Packages` (Wally, shared realm) |
| `ServerPackages/` | server only | `ServerStorage.ServerPackages` (Wally, server realm) |
| `DevPackages/` | tests only | `ReplicatedStorage.DevPackages` (in `test.project.json` only) |
| `tests/` | tests only | `ServerScriptService.TestRunner` (runs Jest) |

Key shared modules: `Remotes.luau` (the one list of remote names), `Loader.luau` (the
Init/Start loader), `Shop.luau` (pure shop logic, tested by `Shop.spec.luau`). Server-only
constants such as rate limits live in `src/server/Config.luau`, where clients cannot read them.
`*.spec.luau` files are excluded from the game build.

## Commands (run from the repo root)

```
scripts/setup.ps1   (or: bash scripts/setup.sh)  # rokit install, wally install, sourcemap, package types, API types
bash scripts/check.sh --fix                          # format, then sourcemap + lint + typecheck (all of the below)
rojo sourcemap test.project.json -o sourcemap.json   # after adding/moving/renaming files
stylua --check src tests                             # format check (drop --check to fix)
selene src tests                                     # lint
luau-lsp analyze --platform=roblox --sourcemap=sourcemap.json --definitions=@roblox=globalTypes.d.luau --settings=.vscode/settings.json --base-luaurc=.luaurc --ignore="Packages/**" --ignore="ServerPackages/**" --ignore="DevPackages/**" --ignore="**/_Index/**" src tests
rojo build default.project.json -o build.rbxl        # build a place file
python scripts/test-cloud.py                         # run the specs on a Roblox server (needs ROBLOX_* env vars; --dry-run sends nothing)
bash scripts/dev.sh --background                     # setup if needed, Studio plugin, rojo serve (runs on its own, see below)
blender -b --factory-startup --python-exit-code 1 --python blender/example_crate.py  # build a 3D asset headless (optional, see below)
python scripts/upload-asset.py blender/out/<asset>.fbx --name "<Name>"  # upload an FBX as a Model (needs ROBLOX_* env vars; --dry-run sends nothing)
```

- `rojo serve` starts on its own. When the folder opens, VS Code runs `scripts/dev.*`
  (`.vscode/tasks.json`). When a Claude Code session starts, the SessionStart hook runs
  `bash scripts/dev.sh --background`. The script is idempotent: it reruns setup when
  packages are missing or `wally.lock` changed, reinstalls the Rojo Studio plugin when the
  Rojo version changes, and serves on `127.0.0.1:34872` unless this project is already
  served. Do not start a second `rojo serve`. To restart it, stop the `rojo` processes and
  run the script again.

- On a new machine, setup stops with `has not been marked as trusted`: your shell cannot answer
  Rokit's trust prompt. Ask the user to approve the `rokit trust` command in README's
  "Trust the tools", then run it. Never use `--no-trust-check`, and do not follow the
  `rokit add` hint. To set up from scratch, follow "With an AI agent" in README's
  First-time setup.

- The sourcemap is built from `test.project.json`, a superset of the game tree that also
  covers specs, `tests/` and `DevPackages/`. The editor's luau-lsp uses the same tree.
- `globalTypes.d.luau` (Roblox API types, gitignored) is downloaded by the setup script:
  `globalTypes.None.d.luau` (game-script permissions, as in the editor) from the luau-lsp
  version pinned in `rokit.toml`. Re-run setup after bumping luau-lsp.
- `.vscode/settings.json` turns on `luau-lsp.diagnostics.strictDatamodelTypes`, so values from
  `game:GetService(...)`, `game` and `workspace` are type-checked (luau-lsp's default is `any`).
  CI reads the same file through `--settings`.
- luau-lsp is pinned at 1.70.1 on the old type solver. The next release defaults `analyze` to
  the new solver, which this code does not pass yet. Do not bump it as a drive-by change.
- `.github/workflows/ci.yml` runs format, lint, typecheck and build on every push. Its
  `cloud-tests` job runs the specs on Roblox when the repo has the `ROBLOX_API_KEY`,
  `ROBLOX_UNIVERSE_ID` and `ROBLOX_TEST_PLACE_ID` secrets, and skips otherwise. Its
  `fresh-setup` job runs README's first-time setup on clean Windows, macOS and Linux runners.

Tests: `rojo build test.project.json -o test.rbxl`, open `test.rbxl` in Studio, press Run.
The TestRunner script prints Jest results to the Output window. Without Studio,
`python scripts/test-cloud.py` runs the same runner (`tests/JestRunner.luau`) on a Roblox server.
A spec goes next to the module it tests: `src/shared/` for shared modules, `src/server/` for
server-only ones (never move a server module to shared to test it). The runner searches
`ReplicatedStorage.Shared` and `ServerScriptService.Server`; each has a `jest.config.luau`.

Before you call a change done: `bash scripts/check.sh --fix` passes, and the change was
exercised in Studio (or by a spec, for pure logic). The `testing` skill shows how, including
driving a playtest through the Studio MCP server. In Claude Code, a Stop hook
(`.claude/settings.json`) runs that script when you finish a turn that changed `src/` or
`tests/` and hands you any failure to fix.

## Hard rules

1. **The server is the authority.** The client sends intent ("buy item X"), never results
   ("I now have 500 coins"). Prices, damage, cooldowns and rewards come from server code.
2. **Validate every remote argument** on the server with `t`, cap its size, and rate-limit
   per player. Never call `RemoteFunction:InvokeClient`. See `remote-security`.
3. **Every file starts with `--!strict`.** Do not silence errors with `:: any` unless the
   value really is dynamic (a `require` of a runtime instance, for example). Comment why.
4. **Use `task.*`**: `task.wait`, `task.spawn`, `task.defer`, `task.delay`. Never `wait`,
   `spawn` or `delay`.
5. **Clean up with Trove.** Every connection, instance or thread with a lifetime goes into a
   Trove that is cleaned when the owner (player, round, UI) goes away.
6. **`Init` never yields.** No `WaitForChild`, no DataStore calls, no `task.wait` in `Init`.
   Put that in `Start`.
7. **Instance requires only**: `require(ReplicatedStorage.Shared.Shop)`, not string paths.
8. **Never commit** `Packages/`, `ServerPackages/`, `DevPackages/`, `sourcemap.json` or
   built `.rbxl` files. They are generated.
9. **Regenerate the sourcemap** after adding, moving or renaming any file, or luau-lsp
   will not resolve the new require.
10. **Nothing secret in `src/shared/` or `Packages/`.** Clients download all of it.

## How to add things

**A service** (server): create `src/server/Services/FooService.luau` returning a table with
optional `Init(self)` and `Start(self)`. The loader finds it; no registration. Other
services may be called from `Start`, because every `Init` has run by then.

```lua
--!strict
local FooService = {}

function FooService:Init()
	-- build state; do not yield
end

function FooService:Start()
	-- connect events, start loops
end

return FooService
```

**A controller** (client): same shape in `src/client/Controllers/FooController.luau`.

**A remote**: add the name to `src/shared/Remotes.luau` (the type and the list). The server
creates it at startup; the client gets it through the same module. Write the server handler
in the owning service with validation and a rate limit before any logic.

**A package**: add it to the right section of `wally.toml` (`[dependencies]` for shared,
`[server-dependencies]` for server-only, `[dev-dependencies]` for tests), then run
`wally install` and the setup script (it regenerates the sourcemap and package types). Require it
from `ReplicatedStorage.Packages.Name` or `ServerStorage.ServerPackages.Name`.

**UI**: a component in `src/client/UI/`, mounted by `UIController`. See `react-lua-ui`.

## Studio versus git

Git holds code and anything Rojo maps (`src/`, project files, configs). Studio (the published
place on Roblox) holds the world: terrain, parts, meshes, lighting, sounds, imported assets.
Save the place in Studio and publish from Studio. Rojo only touches the paths named in
`default.project.json`; a Studio-only child inside a Rojo-mapped folder (such as
`ReplicatedStorage.Shared`) is deleted on sync. Put Studio-made content outside those folders.
To keep a model in git, save it from Studio as `.rbxm` into `assets/` (the only place `.rbxm`
is not gitignored) and map it with `$path` if the game needs it synced.

Edit scripts on disk, never in Studio. Studio edits to synced scripts are overwritten.

## Optional: let the agent see and drive Studio (Roblox Studio MCP server)

Roblox Studio ships a built-in MCP server (docs: https://create.roblox.com/docs/studio/mcp).
It lets an agent read the open place, run Luau, start a playtest and read the Output. Opt in:

1. In Studio: open Assistant, click `...`, choose Manage MCP Servers, turn on
   "Enable Studio as MCP server".
2. Connect Claude Code, either with Studio's Quick connect (Assistant Settings, MCP Servers)
   or on Windows with:
   `claude mcp add roblox-studio -- cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat`
   (macOS command: `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP`).
3. Restart Studio and Claude Code.

It can modify the open place, so connect only clients you trust. This repo ships no `.mcp.json`.
The older `Roblox/studio-rust-mcp-server` repo was archived in April 2026; do not use it.

When the MCP server is connected, still make code changes on disk. Use Studio tools to inspect
the place, playtest and read logs.

The server also serves Roblox's official skills: 14 in December 2026, including `rbx-unit-test`,
`rbx-debug`, `rbx-perf-profiling`, `rbx-network-simulator`, `rbx-device-simulator-lua`,
`rbx-instrument-analytics`, `rbx-configs-experimentation` and `rbx-open-cloud-usage`. List them
with `list_roblox_skills` and load one with `get_roblox_skill` (Roblox's docs call the tool
`skill`). Where one overlaps a skill below, follow both, and this repo's skill wins on layout and
conventions.

## Optional: build 3D assets with headless Blender

Blender runs with no window (`blender -b`), so an agent can build meshes, modular map and room
pieces, and VFX sprite sheets from Python scripts. Scripts live in `blender/`; their FBX and PNG
outputs go to `blender/out/` (gitignored). `blender/roblox_assets.py` holds Roblox's scale, export
settings and 20,000-triangle check, and renders a preview to look at. Bring an FBX into Studio with
File > Import 3D. Blender must be installed and on PATH; it is not a Rokit tool. See `blender-assets`.

Blender's own MCP server (Blender Lab, https://www.blender.org/lab/mcp-server/) is a further opt-in,
for working in a Blender window the user has open: scene summaries, viewport screenshots, and a
search over Blender's Python API and manual. It has an add-on (Blender 5.1+) and a server process:

1. Clone https://projects.blender.org/lab/blender_mcp. Build and install the add-on:
   `blender -c extension build --source-dir addon/blender_mcp_addon --output-dir .` then
   `blender -c extension install-file -r user_default -e mcp-1.0.0.zip`. Its bridge listens on
   `localhost:9876` and starts with Blender unless Auto Start is turned off in its preferences.
2. Install the server in its own virtual environment: `python -m venv <dir>` then
   `<dir>/Scripts/python -m pip install <clone>/mcp` (`bin/` instead of `Scripts/` on macOS and Linux).
3. Connect it, with `BLENDER_PATH` set to the Blender executable for its background-mode tools:
   `claude mcp add --scope user blender -e BLENDER_PATH=<blender> -- <dir>/Scripts/blender-mcp`
   and for Codex `codex mcp add blender --env BLENDER_PATH=<blender> -- <dir>/Scripts/blender-mcp`.

On Windows its `*_for_cli` tools (background Blender) time out: the Blender child inherits the
server's stdin pipe and blocks on it at startup. Until that is fixed upstream, add
`stdin=subprocess.DEVNULL,` to the `subprocess.run` call in the installed
`blmcp/tools_helpers/blender_cli.py` (checked with blender-mcp 1.0.2 and Blender 5.3).

It runs model-written Python inside Blender with no guards (Blender's docs advise a VM or a machine
without sensitive data). This repo ships no `.mcp.json` for it. Asset build scripts still go in
`blender/`.

## Skills (`.claude/skills/`)

| Skill | Use when |
|---|---|
| `luau-style` | writing or reviewing any `.luau` file; type errors; JS habits that break in Luau |
| `remote-security` | adding or changing a RemoteEvent/RemoteFunction, a purchase, a reward, anything a client can trigger |
| `player-data` | touching `DataService`, ProfileStore, the data template, saving, migrations |
| `react-lua-ui` | anything a player sees on screen: adding or changing a component, label, message, button, panel, HUD or menu; any file in `src/client/UI` or `src/client/Hooks`; showing coins or inventory |
| `rojo-workflow` | adding files, folders, packages; sync problems; project.json, .meta.json, .model.json |
| `roblox-performance` | lag, FPS drops, stutter; visual effects and particles; spinning or animated parts; any per-frame loop (Heartbeat, RenderStepped); many parts; frequent remote traffic |
| `monetization` | anything bought with Robux: developer products, game passes, `ProcessReceipt`, Robux price labels |
| `testing` | writing or running specs; proving a change works with a Studio playtest before calling it done |
| `blender-assets` | making a 3D model, prop, room, map piece or VFX texture with headless Blender; an imported mesh at the wrong size or over the triangle limit |

`docs/web-dev-mental-model.md` maps web concepts to Roblox for readers coming from web work.
