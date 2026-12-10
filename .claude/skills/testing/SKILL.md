---
name: testing
description: Proving a change works in this repo - Jest-Lua specs for pure logic (where *.spec.luau files go, requiring the module and JestGlobals, moving logic out of a service so it can be specced), running specs by hand or through the Roblox Studio MCP server, playtesting behaviour through MCP (start_stop_play, execute_luau on Server and Client, polling state, character, keyboard and mouse input, screen capture, console), several-player tests (Server & Clients by hand, StudioTestService through MCP, acting as each client, EndTest to close every window), and what Studio cannot test (DataStores, Robux purchases). Use whenever you write, run or fix tests or specs, are asked to "prove it works", verify a feature before calling it done, playtest, or a test fails.
---

# Testing and playtesting

Sources: Jest-Lua docs (jsdotlua.github.io/jest-lua), Roblox Creator Docs "Studio MCP server"
(create.roblox.com/docs/studio/mcp) and the tool schemas the server lists, Roblox Creator Docs
on testing developer product purchases, "Testing modes" (create.roblox.com/docs/studio/testing-modes)
and the StudioTestService reference. Every MCP call below was run against this template.

A change is done when it was exercised. `scripts/check.sh` proves format, lint and types, never
behaviour: a door placed with `Position` in `default.project.json` passed it and still sat at the
origin, because Rojo drops `Position`. Only a playtest caught it. Pick the proof by what changed:

| Change | Proof |
|---|---|
| Pure logic: rules, math, validation, table transforms | a Jest-Lua spec |
| Players, remotes, parts, physics, UI, saved data | a playtest that reads real state |
| Project files, `.meta.json`, `.model.json` | a playtest that reads the instance's properties |

## Specs

- Name a spec `Foo.spec.luau` and put it next to `Foo.luau`: `src/shared/Shop.spec.luau`,
  or `src/server/Util/RateLimiter.spec.luau` for a server-only module.
- The runner (`tests/JestRunner.luau`) searches `ReplicatedStorage.Shared` and
  `ServerScriptService.Server`; each has a `jest.config.luau` matching `**/*.spec`. A spec in
  `src/client/` never runs and reports nothing. The game build leaves specs and
  `jest.config.luau` out.

```lua
--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local JestGlobals = require(ReplicatedStorage.DevPackages.JestGlobals)
local Shop = require(script.Parent.Shop) -- the module under test, by instance path

local describe = JestGlobals.describe
local it = JestGlobals.it
local expect = JestGlobals.expect
```

- Negate with `.never`, not `.not`: `expect(item).never.toBeNil()`. Mock with `JestGlobals.jest.fn()`.
- Test the contract: arguments in, result out. One behaviour per `it`. Cover the boundary
  (coins equal to the price, one short) and every refusal.
- **Can spec:** modules that take values and return values, with no service calls and no
  yields. Specs run in a real Roblox VM, so `Vector3` and `CFrame` math works.
- **Cannot spec:** services, controllers, UI, remotes, physics, replication, ProfileStore, Rojo
  mapping. Prove those with a playtest.

**Move logic out of a service to spec it.** `DataService.purchase` is the pattern: the rule is
`Shop.checkPurchase(coins, inventory, item)` in `src/shared/Shop.luau`; the service finds the
profile, calls the rule and writes.

1. Move the decision into a function that takes plain values and returns a result: in
   `src/shared/` if the client may read it, else in `src/server/Util/` (like
   `PurchaseArgs.toItem`, the PurchaseItem argument check).
2. Keep service reads, yields and writes in the service, which calls the function. Pass
   server-only values (`src/server/Config.luau`) in as arguments; never move them to shared.
3. Spec the function next to it. Inject what a spec cannot control, such as the clock
   (`RateLimiter.new(max, window, clock)`).

## Running specs

**On a Roblox server, no Studio.** `python scripts/test-cloud.py` builds `test.project.json`,
saves it as an unpublished version of a private test place, runs `JestRunner` in an Open Cloud
Luau execution task and prints the task logs. Exit 0 means every spec passed. It needs
`ROBLOX_API_KEY` (scopes `universe-places:write`, `universe.place.luau-execution-session:read`
and `:write`), `ROBLOX_UNIVERSE_ID` and `ROBLOX_TEST_PLACE_ID`; without them it exits 2 and says
how to get each (README, "Run the tests on Roblox servers"). `--dry-run` builds and prints the
requests only. CI's `cloud-tests` job runs it when the repo has those secrets. In a task, scripts
in the place do not start, physics does not run, and the run stops after 5 minutes. There is no
`debug.loadmodule`, so Jest loads modules with `loadstring`; `test.project.json` turns on
`LoadStringEnabled` for that. Never turn it on in `default.project.json`.

**By hand.** `rojo build test.project.json -o test.rbxl`, open `test.rbxl` in Studio, press Run
(F8). Jest-Lua needs `debug.loadmodule`, so Studio needs `FFlagEnableLoadModule` set to `true`
(README, "Tests (Jest-Lua)"). Studio updates remove the flag file; add it again.

**Through the Studio MCP server.** The game place that `rojo serve` syncs has no specs.

1. Build `test.rbxl` as above after every edit, or keep it synced with
   `rojo serve test.project.json --port 34873`.
2. Open it in Studio. Call `list_roblox_studios`, take the `id` of the entry whose `file` is
   `test.rbxl`, and pass it as `studio_id` to every call. Never act on another place.
3. Fast path, no playtest: `execute_luau` with `"datamodel_type": "Edit"` and this code. It
   reloads spec and module sources on every call, so synced edits count without a restart.

```lua
local RS = game:GetService("ReplicatedStorage")
local Jest = require(RS.DevPackages.Jest)
local roots = { RS.Shared, game:GetService("ServerScriptService").Server }
local status, result = Jest.runCLI(RS.Shared, { ci = true }, roots):awaitStatus()
if status ~= "Resolved" then return `JEST ERROR: {result}` end
local r = result.results
return `suites failed={r.numFailedTestSuites} passed={r.numPassedTests} failed={r.numFailedTests}`
```

4. Pass is `suites failed=0 passed=N failed=0`. Anything else fails. Call `get_console_output`
   for details: `● describe › it`, `Expected:` and `Received:`, and `Shared.Foo.spec:<line>`.

Playtest path, like pressing Run: `start_stop_play` `{"is_start": true}` (Play, not Run; same
result). TestRunner runs by itself. `get_console_output`: pass is `[Tests] All N test(s) passed`,
fail is `[Tests] N test(s) failed` plus a TestRunner stack. Then `{"is_start": false}`. Do not
also call `runCLI` during that Play, or the suite runs twice.

- Jest output carries ANSI colour codes (`[32m PASS`). Match `[Tests]`, `Tests:` or the counts.
- The console clears when Play starts. In Edit mode it keeps old runs; read the last summary.
- `[profilestore]: Roblox API services unavailable` and `ContentId ... failed` are normal noise.

## Playtesting behaviour through MCP

- **Live:** `rojo serve` (started by `scripts/dev.sh`) with the Rojo plugin connected. Check a
  line you just wrote, with `execute_luau` `Edit`: `return <script path>.Source:find("newThing")`.
  `nil` means Studio is stale. Do not playtest stale code.
- **Fresh:** `rojo build default.project.json -o play.rbxl` and open it. It holds only what the
  project maps, no Studio-made world.

1. If `get_studio_state` says `Play`, stop first.
2. `start_stop_play` `{"is_start": true}`. DataModels are now `Client, Server`; `Edit` is gone until you stop.
3. Read state with `execute_luau`. `Server` holds the truth; `Client` is what the player sees
   (`Players.LocalPlayer`, `PlayerGui`). Return values; do not print and grep. Read attributes,
   `CFrame`, `Parent`, label text. A print says code ran. A value says the result is right.
4. Wait for a state, never for a fixed time. Loop in one call with a deadline. `execute_luau`
   returns when the loop does. Always `task.wait` inside the loop.

```lua
local Players = game:GetService("Players")
local deadline = os.clock() + 15
while os.clock() < deadline do
	local player = Players:GetPlayers()[1]
	local coins = player and player:GetAttribute("Coins")
	if coins ~= nil then return `coins={coins}` end
	task.wait(0.2)
end
return "TIMEOUT: Coins never set"
```

5. Act as the player, with `"datamodel_type": "Client"`:
   - `character_navigation` with `x`, `y`, `z` or an `instance_path`. It returns on arrival.
   - `user_keyboard_input` steps: `keyDown` `W`, `wait` 1000 ms, `keyUp` `W`; `keyPress` `E`.
   - `user_mouse_input` `mouseButtonClick`, `"mouse_button": "left"`, with an `instance_path`
     such as `LocalPlayer.PlayerGui.App.Frame.Shop.party_hat`. Find it with
     `FindFirstChild(name, true)` on the Client; start the path with `LocalPlayer`.
6. After each action, poll the Server for the state it should change.
7. `screen_capture` `{"capture_id": "ScreenCapture_1"}` for layout, colour and placement you
   cannot read as a value. Look at the image. To catch a short particle burst, set the emitter's
   `TimeScale = 0` on the Client after it fires (particles freeze in place), capture, then restore it.
8. `get_console_output`. An error from `src/` fails the test, even if the state looked right.
9. `start_stop_play` `{"is_start": false}`, also after a failure. Check `get_studio_state` says `Edit`.

Example run on this template: Server `Coins` is 100; click `party_hat`; Server `Coins` polls to
75; the Client `Message` label reads `Bought Party Hat!`. Change code on disk only; do not edit
scripts or save the place through MCP tools.

## Several players (Server & Clients)

Use it for combat, trading, teams and anything one player sees of another.

**By hand.** In the Test tab, set the testing-mode dropdown to **Server & Clients**, pick the
client count (1–2 is usually enough, up to 8) and press Play (F7). **End Session** in any of the
windows closes them all.

**Through MCP.** `start_stop_play` starts a solo test only, and the MCP server has no multi-client
tool. Use `StudioTestService:ExecuteMultiplayerTestAsync(numPlayers)`, which needs plugin
security; `execute_luau` on `Edit` has it. Do not use Studio's command-line flags (`-task
StartServer`, `-task StartClient`): Roblox does not document them, and they did not load the place.

1. In the place's studio, `get_studio_state` must say `Edit` with no test running. Then
   `execute_luau` `Edit` with the code below. `ExecuteMultiplayerTestAsync` yields until the test
   ends, so it runs in its own thread and `execute_luau` returns at once. The second argument
   (`args`) is required: with only one argument the call fails with `Argument 2 missing or nil`.
   `started` means the test is starting; `FAILED: ...` means no window opened, so there is
   nothing to close. Never call it again while a test may be running: the second call fails with
   `a previous one is still in progress`, and the first test keeps going.

```lua
local failure: string? = nil
local run = os.time()
task.spawn(function()
	local ok, result = pcall(function()
		return game:GetService("StudioTestService"):ExecuteMultiplayerTestAsync(2, "multitest")
	end)
	if not ok then
		failure = tostring(result)
	end
	print(`[MultiTest {run}] ended ok={ok} result={result}`)
end)
task.wait(1)
return if failure then `FAILED: {failure}` else `started run {run}`
```

2. The server window opens first, then one window per client. The clients can take 60 to 90
   seconds. Each window is a new `list_roblox_studios` entry with `"name": null` and its own
   `studio_id`; a window can open before it is listed. Use `get_studio_state` on each entry: the
   server window's focused DataModel is `Server`, and each client window's is `Client`. The
   place's own studio stays in `Edit`. The Edit console keeps lines from earlier runs, so trust
   only a `[MultiTest <run>]` line whose number matches the `started run` you got back.
3. As soon as the server window is listed, poll `Players:GetPlayers()` on its `Server` DataModel
   in one `execute_luau` loop with a 120-second deadline, until it holds the expected count and
   each player has a `Character`. Players are `Player1`, `Player2` and so on. Client windows can be
   listed after the server already has every player, so list again until there is one `Client`
   entry per player.
4. To act as one player, pass that client window's `studio_id` with `"datamodel_type": "Client"`.
   `Players.LocalPlayer.Name` says which player it is. Read results on the server window's `Server`.
5. To close, run `game:GetService("StudioTestService"):EndTest("done")` with `execute_luau` on the
   server window's `Server` DataModel, even after a failure. It closes the server and every client
   window, and the Edit thread prints `[MultiTest <run>] ended ok=true result=done`. Then check that
   `list_roblox_studios` has no `"name": null` entries left, and close any place window you
   opened only for the test.

- On the server, `StudioTestService:AddPlayers(n)` adds clients to a running test. On a client,
  `LeaveTest()` disconnects that client; check `CanLeaveTest()` first.
- A Studio window can run only one multiplayer test at a time. A second
  `ExecuteMultiplayerTestAsync` errors.
- `GetTestArgs()` has a known issue in client LocalScripts. Read test arguments on the server.

## What Studio cannot test well

- **DataStores.** `DataService` uses ProfileStore's mock store whenever `RunService:IsStudio()`,
  even with **Game Settings > Security > Enable Studio Access to API Services** on. The mock
  resets every Play, so Studio never proves data survives a rejoin or shutdown. Test that in a
  separate published test experience, or see `player-data` (real store, live data).
- **Robux purchases.** Prompts in Studio are test purchases: no Robux are charged and
  `ProcessReceipt` still runs. The prompt is Roblox UI; if your input cannot reach it, ask the
  user to click it. Then read the granted result on the Server.
- **Several real accounts.** Server & Clients players are local test players, not real accounts,
  so friend checks and saved data per real account need a published test experience.

## Roblox's official skills

Studio's MCP server serves Roblox's own skills. Roblox's docs call the tool `skill`; Studio builds
from December 2026 expose `list_roblox_skills` and `get_roblox_skill` `{"skill_name": "..."}`.

- `rbx-unit-test`: contract-first test design; it detects Jest-Lua here and conforms to it.
- `rbx-debug`: set breakpoints and inspect threads when state is wrong and you cannot see why.
- `rbx-network-simulator`: add latency, jitter and packet loss to a playtest and measure delay.
- `rbx-device-simulator-lua`: switch the Device Simulator to phone and tablet sizes to check UI.

## Checklist

- [ ] Proof picked: spec for pure logic, playtest for behaviour, both when a feature has both
- [ ] Spec is `Foo.spec.luau` next to `Foo.luau` (shared or server); covers boundaries and refusals
- [ ] Specs returned `failed=0`, or the console showed `[Tests] All N test(s) passed`
- [ ] Studio ran the latest code (Rojo connected and checked, or a fresh `rojo build`)
- [ ] Playtest read real state (attributes, CFrames, text), polled for it, and acted as a player
- [ ] Console has no errors from `src/`
- [ ] Play stopped; Studio is back in `Edit`. For several players, `EndTest` closed every test window
- [ ] Report names what was exercised, how, and what Studio could not test
