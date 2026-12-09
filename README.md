# Roblox Game Template: Rojo, Luau, Wally, React-Lua and ProfileStore

[![CI](https://github.com/Lordgrimz/roblox-game-template/actions/workflows/ci.yml/badge.svg)](https://github.com/Lordgrimz/roblox-game-template/actions/workflows/ci.yml)
[![License: MIT-0](https://img.shields.io/badge/license-MIT--0-blue.svg)](LICENSE)

A Roblox game starter template for developers who want their code in git, their editor in VS Code and their checks in CI. It uses the community-standard Roblox toolchain:

- **Rojo** syncs files from this repo into Roblox Studio, so the place file holds no code of its own.
- **Luau** in strict mode, type-checked by **luau-lsp**, formatted by **StyLua**, linted by **Selene**.
- **Wally** is the package manager. `wally.toml` is your `package.json`, `wally.lock` is your lockfile, and `Packages/` is your `node_modules`. There is no npm, because the game runs Luau, not Node. Wally is what Roblox game templates and most Luau libraries use.
- **Rokit** pins the tool versions per repo, like `.nvmrc` but for every CLI. The pins are in `rokit.toml`.
- **React-Lua** for UI, **ProfileStore** for saved player data, **Jest-Lua** for tests, and **GitHub Actions** CI.

It ships one working feature end to end: a shop with server-side purchase validation, saved coins (ProfileStore), and React-Lua UI. The server code follows Roblox's security guidance: every remote argument is validated, purchases are rate-limited, and the client never decides prices or balances.

**Ready for AI coding agents.** `AGENTS.md` and nine skills in `.claude/skills/` teach Claude Code, Codex and Cursor this repo's rules: server authority, remote validation, data migrations, React-Lua UI, Robux purchases, proving a change works with specs and Studio playtests, and building 3D assets with headless Blender. Read `AGENTS.md` before adding code.

Coming from web development? [docs/web-dev-mental-model.md](docs/web-dev-mental-model.md) maps Laravel, Nest, React and databases to their Roblox equivalents.

## Use this template

Click **Use this template** at the top of this page, or with the GitHub CLI:

```sh
gh repo create my-game --template Lordgrimz/roblox-game-template --private --clone
```

Then give the game its own name: change `"name"` in `default.project.json`. Rojo identifies a project by that name, so two games that share it look like the same project to Rojo. Then follow [First-time setup](#first-time-setup).

## First-time setup

Pick the setup that fits you. Each one starts on a machine with nothing installed, and each one includes [trusting the tools](#trust-the-tools-once-per-machine) once per machine.

<details>
<summary><b>Windows</b>: VS Code, Studio and live sync</summary>

1. Install [Roblox Studio](https://create.roblox.com), [Git for Windows](https://git-scm.com/download/win) and [VS Code](https://code.visualstudio.com). Git for Windows includes Git Bash, which the check script and the Claude Code hooks run in.
2. Install [Rokit](https://github.com/rojo-rbx/rokit). In PowerShell:

   ```powershell
   Invoke-RestMethod https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.ps1 | Invoke-Expression
   ```

   Then close and reopen PowerShell, so that it finds `rokit`.
3. Run the [trust command](#trust-the-tools-once-per-machine).
4. Get the code and open it in VS Code:

   ```powershell
   git clone <your-repo-url>
   cd <your-repo>
   code .
   ```

5. When VS Code asks whether to allow automatic tasks in this folder, choose **Allow**. Install the recommended extensions it offers: Luau Language Server, StyLua, Selene and Rojo. The **Dev loop** task then runs `scripts/dev.ps1`. The first run installs the tools, the packages and the Rojo Studio plugin, then starts `rojo serve`. You can watch it in the Terminal panel.
6. Start Studio, or restart it if it was open, so that it loads the plugin. Open the **Rojo** panel, open its settings, and turn on **Auto Reconnect**. You do this once per machine.

If PowerShell says that running scripts is disabled on this system when you run a script by hand, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. Or run the script as `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`.

</details>

<details>
<summary><b>macOS</b>: VS Code, Studio and live sync</summary>

1. Install [Roblox Studio](https://create.roblox.com) and [VS Code](https://code.visualstudio.com). If `git --version` does not print a version, install Git with `xcode-select --install`. In VS Code, open the Command Palette and run **Shell Command: Install 'code' command in PATH**.
2. Install [Rokit](https://github.com/rojo-rbx/rokit). In Terminal:

   ```sh
   curl -sSf https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.sh | bash
   ```

   Then open a new Terminal window, so that it finds `rokit`.
3. Run the [trust command](#trust-the-tools-once-per-machine).
4. Get the code and open it in VS Code:

   ```sh
   git clone <your-repo-url>
   cd <your-repo>
   code .
   ```

5. When VS Code asks whether to allow automatic tasks in this folder, choose **Allow**. Install the recommended extensions it offers: Luau Language Server, StyLua, Selene and Rojo. The **Dev loop** task then runs `scripts/dev.sh`. The first run installs the tools, the packages and the Rojo Studio plugin, then starts `rojo serve`. You can watch it in the Terminal panel.
6. Start Studio, or restart it if it was open, so that it loads the plugin. Open the **Rojo** panel, open its settings, and turn on **Auto Reconnect**. You do this once per machine.

</details>

<details>
<summary><b>Simple</b>: try the template on any OS, with no editor setup</summary>

You build a place file and open it in Studio. There is no live sync: after you change a `.luau` file, build again and reopen the place.

1. Install [Roblox Studio](https://create.roblox.com) and Rokit (step 2 of the Windows or macOS setup).
2. Run the [trust command](#trust-the-tools-once-per-machine).
3. Get the code with `git clone <your-repo-url>`, or with **Code > Download ZIP** on the repo page. Open a terminal in the folder.
4. Install the packages and build the place. On Windows, in PowerShell:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
   rojo build default.project.json -o game.rbxl
   ```

   On macOS or Linux:

   ```sh
   bash scripts/setup.sh
   rojo build default.project.json -o game.rbxl
   ```

5. In Studio, choose **File > Open from File**, open `game.rbxl` and press **Play**. The coin count and the shop appear on screen. In Studio, saved data goes to a throwaway in-memory store, so you do not need to publish anything.

Linux: Roblox Studio does not run on Linux. Install Rokit with the macOS command, but first install `unzip` (on Ubuntu: `sudo apt install unzip`), because Rokit's installer needs it. Steps 2 to 4 and the [checks](#checks-same-as-ci) work. To run the specs, use [Roblox servers](#run-the-tests-on-roblox-servers-ci).

</details>

<details>
<summary><b>With an AI agent</b>: Claude Code, Codex or Cursor runs the setup</summary>

The agent runs the commands. You do what it cannot do: install apps, approve the tools and click in Studio. Each step says who does it.

1. **You:** install Roblox Studio, Git and Rokit (steps 1 and 2 of the Windows or macOS setup).
2. **You:** clone the repo and open the folder in your agent. Tell it: *Set up this repo. Follow "With an AI agent" in README.md.*
3. **Agent:** ask the user to approve the [trust command](#trust-the-tools-once-per-machine), then run it. Do not use `rokit install --no-trust-check`, and do not follow the `rokit add` hint in Rokit's error.
4. **Agent:** run `bash scripts/dev.sh --background`. On Windows, use Git Bash: `& "C:\Program Files\Git\bin\bash.exe" scripts/dev.sh --background` from PowerShell, because plain `bash` there can start WSL. The script runs setup, installs the Rojo Studio plugin and starts `rojo serve`. It worked when it prints `Started rojo serve` or `Rojo is already serving`. If it prints `Setup failed`, run `bash scripts/setup.sh` to see the error. In Claude Code, the SessionStart hook already ran this script when the session started. Run it again only if setup failed then.
5. **Agent:** run `bash scripts/check.sh`. It passes on a fresh clone.
6. **You:** start Studio. Open the **Rojo** panel, open its settings, and turn on **Auto Reconnect**. You do this once per machine.

From then on, the agent follows `AGENTS.md`. To let it playtest in Studio, connect the [Roblox Studio MCP server](AGENTS.md#optional-let-the-agent-see-and-drive-studio-roblox-studio-mcp-server).

</details>

### Trust the tools (once per machine)

Rokit installs only the tools that you trust. In a terminal, it asks you about each tool in `rokit.toml`. When no one can answer the prompt, it stops with `The following tool has not been marked as trusted` instead. That happens in the dev loop that VS Code and Claude Code start, in an AI agent's shell and in CI. Trust the tools once, after you install Rokit. The command is the same in PowerShell and in a Unix shell:

```sh
rokit trust rojo-rbx/rojo UpliftGames/wally Kampfkarren/selene JohnnyMorganz/StyLua JohnnyMorganz/luau-lsp JohnnyMorganz/wally-package-types
```

When you add a tool to `rokit.toml`, add it to this command too.

## Daily loop

Nothing to start by hand:

- **Opening the folder in VS Code** runs the dev loop. It runs setup again if `wally.lock` changed or packages are missing, updates the Studio plugin if Rojo's version changed, and starts `rojo serve` if it isn't running.
- **Starting a Claude Code session** runs the same script through the SessionStart hook in `.claude/settings.json`. The server keeps running in the background and logs to `rojo-serve.log`.
- **Opening your published place in Studio** connects to Rojo by itself, after you have connected it once. For a local file or a new Baseplate, Rojo pops up "Project is serving... Connect?" within 30 seconds; click **Connect**.

Then edit `.luau` files in VS Code. Saving formats the file, and Rojo pushes it into Studio right away. Press **Play** in Studio to test, or use the **Server & Clients** test mode to run several players.

The first time a session connects, Rojo asks you to confirm only if Studio differs from your files, for example when someone edited a script in Studio. Accepting makes Studio match the files.

Rojo only syncs the folders listed in `default.project.json`. Anything else in the place is untouched. To run the dev loop yourself: `./scripts/dev.ps1` or `bash scripts/dev.sh`.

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

Specs are `*.spec.luau` files next to the module they test: `src/shared/Shop.spec.luau` for shared code, `src/server/Util/RateLimiter.spec.luau` for server-only code. The runner (`tests/JestRunner.luau`) searches `ReplicatedStorage.Shared` and `ServerScriptService.Server`, so a spec under `src/client/` never runs. The game build leaves specs and `jest.config.luau` files out. `test.project.json` includes them plus Jest and the runner.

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

Open `test.rbxl` in Studio and press **Run** (F8). The Output window shows the results. To re-run the tests while you edit, run `rojo serve test.project.json --port 34873` and connect Rojo in `test.rbxl` to port 34873. The game server already uses 34872.

### Run the tests on Roblox servers (CI)

`scripts/test-cloud.py` (Python 3, no packages) builds `test.project.json`, saves it as an unpublished version of a private test place, runs the specs there with [Open Cloud Luau execution](https://create.roblox.com/docs/cloud/reference/features/luau-execution), prints the logs and exits 0 only when every spec passed. No Studio and no fast flag needed.

1. **Make a private test place.** In Studio, create a new Baseplate and publish it as a new experience, for example "my-game tests". Keep it private. Never use your live game: every run saves a new version to this place. The test place needs `LoadStringEnabled`, and `test.project.json` sets it, so leave it off in your real game.
2. **Create an API key.** [Creator Dashboard](https://create.roblox.com/dashboard/credentials) > Open Cloud > API Keys > Create API Key. Under Access Permissions add the test experience with:
   - `universe-places`: **write** (save a place version),
   - `universe.place.luau-execution-session`: **read** and **write** (run the task, read its logs).

   For GitHub Actions, set Accepted IP Addresses to `0.0.0.0/0`.
3. **Run it locally:**

   ```sh
   export ROBLOX_API_KEY=...         # PowerShell: $env:ROBLOX_API_KEY = "..."
   export ROBLOX_UNIVERSE_ID=...     # Creator Dashboard: experience > ... > Copy Universe ID
   export ROBLOX_TEST_PLACE_ID=...   # the number after /places/ in the place's dashboard URL
   python scripts/test-cloud.py      # --dry-run builds the place and prints the requests only
   ```

4. **Run it in CI.** Add the same three values as repository secrets (Settings > Secrets and variables > Actions): `ROBLOX_API_KEY`, `ROBLOX_UNIVERSE_ID`, `ROBLOX_TEST_PLACE_ID`. The `cloud-tests` job in `.github/workflows/ci.yml` then runs on every push. Without them it skips with a notice.

## Checks (same as CI)

One command runs the format, lint and type checks. `--fix` formats the code first:

```sh
bash scripts/check.sh --fix     # or: ./scripts/check.ps1 -Fix
```

When Claude Code finishes a turn that changed `src/` or `tests/`, the Stop hook in `.claude/settings.json` runs the same script and sends any failure back to the agent to fix.

The script runs these commands, which CI also runs:

```sh
stylua --check src tests
selene src tests
luau-lsp analyze --platform=roblox --sourcemap=sourcemap.json --definitions=@roblox=globalTypes.d.luau --settings=.vscode/settings.json --base-luaurc=.luaurc --ignore="Packages/**" --ignore="ServerPackages/**" --ignore="DevPackages/**" --ignore="**/_Index/**" src tests
rojo build default.project.json -o build.rbxl
```

`globalTypes.d.luau` holds the Roblox API types. The setup script downloads it for the luau-lsp version pinned in `rokit.toml`, at the permission level game scripts run with (`globalTypes.None.d.luau`, the same level the editor uses). It is gitignored; after you bump luau-lsp in `rokit.toml`, run the setup script again. `.github/workflows/ci.yml` runs all of these on every push and pull request. It also runs the specs on Roblox servers (see [Tests](#run-the-tests-on-roblox-servers-ci)) and a `fresh-setup` job that follows [First-time setup](#first-time-setup) on clean Windows, macOS and Linux machines.

`.vscode/settings.json` turns on `luau-lsp.diagnostics.strictDatamodelTypes`, and the editor and CI both read that file. Without it, luau-lsp types `game`, `workspace` and everything from `game:GetService(...)` as `any` when it reports errors, so a typo such as `Players.PlayerAddedd` would pass.

Before you bump luau-lsp past 1.70.1, check its changelog. The next release makes `luau-lsp analyze` use Luau's new type solver by default, and this code does not pass the new solver yet. Pass `--flag:LuauSolverV2=false` to keep the old one.

The sourcemap is generated from `test.project.json` because that tree also contains the specs, the tests and `DevPackages`, so the editor can resolve every file. The game itself is built from `default.project.json`.

## What lives in Studio and what lives in git

- **Code lives in git.** Everything under `src/` and `tests/`. Do not edit synced scripts in Studio, because Rojo overwrites them.
- **Maps, terrain, models, lighting and UI art live in the place file** on Roblox. Save them in Studio as usual.
- To keep a model in git, right-click it in Studio, choose **Save to File** as `.rbxm`, and put it in `assets/`. `.rbxm` files are gitignored except under `assets/`. To sync them into the game, add them to `default.project.json` with `$path`.

## Publishing

In Studio, with Rojo connected so the latest code is synced, use **File > Publish to Roblox**. Publishing uploads the whole place, including the synced code.

## Contributing

Bug reports and improvements are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md), and report security problems privately as described in [SECURITY.md](SECURITY.md).

## License

[MIT-0](LICENSE) (MIT No Attribution). Use the template for any game, commercial or not, without keeping a copyright notice. Packages that Wally installs keep their own licenses.
