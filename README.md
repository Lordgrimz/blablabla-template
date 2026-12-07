# blablabla-template

A Roblox game starter that keeps all code in git and edits it in VS Code. It uses the common community stack:

- **Rojo** syncs files from this repo into Roblox Studio, so the place file holds no code of its own.
- **Luau** in strict mode, type-checked by **luau-lsp**, formatted by **StyLua**, linted by **Selene**.
- **Wally** is the package manager, like npm, with `wally.toml` and `wally.lock`.
- **Rokit** pins the tool versions per repo, like `.nvmrc` but for every CLI. The pins are in `rokit.toml`.

It ships one working feature end to end: a shop with server-side purchase validation, saved coins (ProfileStore), and React-Lua UI.

Conventions for humans and AI agents live in `AGENTS.md`, and the agent skills live in `.claude/skills/`. Read `AGENTS.md` before adding code.

## Prerequisites

| Tool | Get it |
|---|---|
| Roblox Studio | <https://create.roblox.com> |
| Rokit | <https://github.com/rojo-rbx/rokit> (installs rojo, wally, stylua, selene, luau-lsp for you) |
| VS Code | <https://code.visualstudio.com> |
| Rojo Studio plugin | After setup, run `rojo plugin install` once (Studio must be closed). |

## First-time setup

```powershell
git clone <your-repo-url>
cd blablabla-template
./scripts/setup.ps1      # PowerShell
# or: bash scripts/setup.sh  (Git Bash, macOS, Linux)
rojo plugin install      # once per machine
code .
```

The setup script runs `rokit install`, `wally install`, generates `sourcemap.json`, and runs `wally-package-types` so the editor can see package types. Rokit asks you to trust each tool the first time; answer yes.

When VS Code opens, accept the prompt to install the recommended extensions: Luau Language Server, StyLua, Selene, and Rojo.

Run the setup script again whenever `rokit.toml` or `wally.toml` changes after a pull.

## Daily loop

1. In a terminal at the repo root, run `rojo serve`. This works like a dev server.
2. Open your place in Studio (or a new Baseplate). In the **Plugins** tab, open **Rojo** and click **Connect**.
3. Edit `.luau` files in VS Code. Saving formats the file and Rojo pushes it into Studio right away.
4. Press **Play** in Studio to test. Use **Test > Clients and Servers** to run several players.

Rojo only syncs the folders listed in `default.project.json`. Anything else in the place is untouched.

## Folder map

| Folder | Ends up in | Runs on | Web analogy |
|---|---|---|---|
| `src/server/` | `ServerScriptService.Server` | Server only; clients never receive it | Your backend (Nest/Laravel) |
| `src/server/Services/` | | Server | Backend services/controllers |
| `src/client/` | `StarterPlayer.StarterPlayerScripts.Client` | Each player's device | Your frontend bundle |
| `src/client/Controllers/` | | Client | Frontend stores/services |
| `src/client/UI/` | | Client | React components |
| `src/shared/` | `ReplicatedStorage.Shared` | Both | Shared types and pure logic |
| `Packages/` | `ReplicatedStorage.Packages` | Both | `node_modules` |
| `ServerPackages/` | `ServerStorage.ServerPackages` | Server only | Backend-only dependencies |
| `DevPackages/` | `ReplicatedStorage.DevPackages` (test place only) | Tests | `devDependencies` |
| `tests/` | `ServerScriptService.TestRunner` (test place only) | Tests | The test runner entry point |

The server is authoritative. Treat everything the client sends like an untrusted HTTP request body.

`Packages/`, `ServerPackages/` and `DevPackages/` are not committed. `wally install` restores them from `wally.lock`, which is committed.

## Common tasks

### Add a package

1. Find it with `wally search <name>` or on <https://wally.run>.
2. Add it to `wally.toml`:
   - `[dependencies]` for code both sides use. It lands in `Packages/`.
   - `[server-dependencies]` for server-only code. It lands in `ServerPackages/`.
   - `[dev-dependencies]` for test-only code. It lands in `DevPackages/`.
3. Run the setup script again. It installs the package and refreshes the types.
4. Require it: `require(ReplicatedStorage.Packages.Name)`.

### Add a service (server)

Create `src/server/Services/FooService.luau` that returns a table with optional `:Init()` and `:Start()` methods (`function FooService:Start()`). The loader in `src/server/init.server.luau` picks up every module in that folder. It calls every `Init()` first, then every `Start()`. `Init` must not yield. Look at `ShopService.luau` for a full example.

### Add a controller (client)

The same pattern as a service: create `src/client/Controllers/FooController.luau` with optional `:Init()` and `:Start()` methods. The client loader picks it up.

### Add a remote (client-server call)

1. Add the name to `src/shared/Remotes.luau`. This file is the single list of remotes. The server creates them at startup.
2. On the server, handle it in a service. Validate every argument with `t`, rate-limit per player, and read prices and rules from server config, never from the arguments.
3. On the client, get the remote from `Remotes` and call it.

`AGENTS.md` has the full checklist.

## Tests (Jest-Lua)

Specs are `*.spec.luau` files next to the code they test, for example `src/shared/Shop.spec.luau`. The game build leaves them out. `test.project.json` includes them plus Jest and a runner script.

**One-time Studio flag.** Jest-Lua needs `debug.loadmodule`, which Studio only enables with a fast flag ([Jest-Lua getting started](https://jsdotlua.github.io/jest-lua/)). Create `ClientSettings/ClientAppSettings.json` next to the Studio executable:

- Windows: `%LOCALAPPDATA%\Roblox\Versions\<version-folder>\ClientSettings\ClientAppSettings.json`. Use the version folder that contains `RobloxStudioBeta.exe`.
- macOS: `/Applications/RobloxStudio.app/Contents/MacOS/ClientSettings/ClientAppSettings.json`

```json
{
	"FFlagEnableLoadModule": true
}
```

Studio updates replace the version folder, so add the file again after an update.

**Run the tests:**

```sh
rojo build test.project.json -o test.rbxl
```

Open `test.rbxl` in Studio and press **Run** (F8). The Output window shows the results. You can also `rojo serve test.project.json` and connect, to re-run tests while you edit.

## Checks (same as CI)

```sh
stylua --check src tests
selene src tests
luau-lsp analyze --platform=roblox --sourcemap=sourcemap.json --definitions=@roblox=globalTypes.d.luau --settings=.vscode/settings.json --base-luaurc=.luaurc --ignore="Packages/**" --ignore="ServerPackages/**" --ignore="DevPackages/**" --ignore="**/_Index/**" src tests
rojo build default.project.json -o build.rbxl
```

`globalTypes.d.luau` holds the Roblox API types. The setup script downloads it for the luau-lsp version pinned in `rokit.toml`, at the permission level game scripts run with (`globalTypes.None.d.luau`, the same level the editor uses). It is gitignored; after you bump luau-lsp in `rokit.toml`, run the setup script again. `.github/workflows/ci.yml` runs all of these on every push and pull request.

`.vscode/settings.json` turns on `luau-lsp.diagnostics.strictDatamodelTypes`, and the editor and CI both read that file. Without it, luau-lsp types `game`, `workspace` and everything from `game:GetService(...)` as `any` when it reports errors, so a typo such as `Players.PlayerAddedd` would pass.

Before you bump luau-lsp past 1.70.1, check its changelog. The next release makes `luau-lsp analyze` use Luau's new type solver by default, and this code does not pass the new solver yet. Pass `--flag:LuauSolverV2=false` to keep the old one.

The sourcemap is generated from `test.project.json` because that tree also contains the specs, the tests and `DevPackages`, so the editor can resolve every file. The game itself is built from `default.project.json`.

## What lives in Studio and what lives in git

- **Code lives in git.** Everything under `src/` and `tests/`. Do not edit synced scripts in Studio, because Rojo overwrites them.
- **Maps, terrain, models, lighting and UI art live in the place file** on Roblox. Save them in Studio as usual.
- To keep a model in git, right-click it in Studio, choose **Save to File** as `.rbxm`, and put it in `assets/`. `.rbxm` files are gitignored except under `assets/`. To sync them into the game, add them to `default.project.json` with `$path`.

## Publishing

In Studio, with Rojo connected so the latest code is synced, use **File > Publish to Roblox**. Publishing uploads the whole place, including the synced code.
