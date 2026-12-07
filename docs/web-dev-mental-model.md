# Roblox for web developers

A one-page map from web concepts to their Roblox equivalents in this repo. Read it once.

## The big shift

On the web, the server is far away and the browser is a thin page. In Roblox, every game
server is a short-lived process that Roblox starts per match (one "server" per running copy of
your place, often 10 to 50 players). The client is a full game engine running your code on
the player's device. The client is hostile: exploiters can run any code on it and send any
request. The server process dies when the last player leaves, so all memory is temporary.

## The map

| Web | Roblox | In this repo |
|---|---|---|
| Frontend (React app) | LocalScripts and client ModuleScripts | `src/client/`, UI in `src/client/UI/` (React-Lua) |
| Backend (Laravel/Nest app) | Scripts and server ModuleScripts | `src/server/` |
| Shared types/utils package | ModuleScripts in `ReplicatedStorage` | `src/shared/` (clients can read it all) |
| Service classes / providers | Services with `Init`/`Start` | `src/server/Services/XService.luau` |
| Frontend stores/controllers | Controllers | `src/client/Controllers/XController.luau` |
| App bootstrap (`main.ts`) | The entry Script/LocalScript | `src/server/init.server.luau`, `src/client/init.client.luau` |
| Routes / endpoints | RemoteFunctions (request/response) and RemoteEvents (one-way) | names in `src/shared/Remotes.luau` |
| Request validation (FormRequest, DTO pipes) | `t` checks at the top of each handler | see `ShopService` |
| Rate limiting middleware | a per-player limiter per remote | `src/server/Util/RateLimiter.luau` |
| Auth / `req.user` | the `player` argument Roblox passes to every server handler | never trust a player id sent by the client |
| WebSocket push | `RemoteEvent:FireClient` / `FireAllClients`, or attributes | `player:SetAttribute("Coins", n)` |
| Database | DataStores, through ProfileStore | `DataService` (session-locked, auto-saving) |
| Row locking / transactions | ProfileStore session lock; synchronous code with no yields | charge and grant in one block |
| DB migrations | a `version` field upgraded on load; `Reconcile` for new fields | see the `player-data` skill |
| Redis / in-memory cache | plain Lua tables on the server (lost when the server closes) | per-player tables cleared on leave |
| Cross-server pub/sub | MessagingService | not used yet |
| DOM | the DataModel: a tree of Instances (`Workspace`, `Players`, `ReplicatedStorage`...) | `default.project.json` maps folders into it |
| CSS / layout | Instance properties (`Size`, `Position` as `UDim2`), `UIListLayout`, `UIPadding` | React-Lua props |
| npm + package.json + lockfile | Wally + `wally.toml` + `wally.lock` | `Packages/`, `ServerPackages/`, `DevPackages/` |
| `.nvmrc` / Volta | Rokit + `rokit.toml` | pins rojo, wally, selene, stylua, luau-lsp |
| Bundler / dev server with hot reload | Rojo (`rojo build`, `rojo serve` + Studio plugin) | |
| TypeScript `strict` | `--!strict` + luau-lsp | every file |
| ESLint / Prettier | selene / StyLua | `selene.toml`, `stylua.toml` |
| Jest | Jest-Lua, run inside Roblox | `*.spec.luau`, `test.project.json` |
| Local dev environment | Roblox Studio with Play / Test > Clients and Servers | |
| Staging DB | ProfileStore's Mock store in Studio | automatic in `DataService` |
| Deploy | Studio: File > Publish to Roblox (uploads the whole place, code included) | |
| Environment variables, secrets | Server-only modules in `ServerStorage`; HttpService secrets in Creator Hub | never in `src/shared/` |
| Feature flags / config | constants in `src/server/Config.luau` | server-only; values clients need go in `src/shared` |
| CI | GitHub Actions: format, lint, typecheck | `.github/workflows/ci.yml` |
| Logs / monitoring | `print`/`warn` in the Output window; Developer Console (`F9`) live; Creator Hub analytics | |
| Static assets / CDN | Roblox asset ids (`rbxassetid://123`) uploaded through Studio or Creator Hub | |

## Habits to unlearn

- **"The frontend validated it."** It means nothing. Every check that matters runs on the server.
- **"I'll just store it in memory."** The server process can close at any time. Anything that
  must survive goes through `DataService`.
- **`await`.** There is none. Functions that wait simply yield (`task.wait`, `...Async` calls).
  Any yield is a point where other code runs and state can change, like an `await`.
- **Arrays start at 0.** They start at 1. `!=` is `~=`. `0` and `""` are truthy.
- **One server.** There are many at once, each with its own memory. Two of them must never
  write the same player's data, which is why ProfileStore exists.
- **The DOM is the UI.** In Roblox the tree also holds the 3D world, physics and scripts.
  Your UI is a small part of it, under `PlayerGui`.

## Where to go next

- `AGENTS.md`: commands, rules and how to add things.
- `.claude/skills/`: focused guides (style, remote security, player data, UI, Rojo, performance).
- Roblox Creator Docs: https://create.roblox.com/docs
