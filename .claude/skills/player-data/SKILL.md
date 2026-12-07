---
name: player-data
description: Saving player data safely with ProfileStore in DataService - session locking, Reconcile, template and schema changes, migrations, DataStore limits and request budgets, testing in Studio without touching live data, and what never to store. Use whenever you change DataService, the PlayerData type or template, anything that reads or writes saved player data, currencies or inventories, or when data loss, duplication or "data not saving" comes up.
---

# Player data (ProfileStore)

Sources: ProfileStore docs (madstudioroblox.github.io/ProfileStore, API page), Roblox
Creator Docs "Data stores" and "Error codes and limits", `DataModel:BindToClose` reference.

`src/server/Services/DataService.luau` is the only module that touches ProfileStore
(`ServerStorage.ServerPackages.ProfileStore`). Other services call its functions, such as
`DataService.purchase`. Add new reads and mutators there. Do not reach into profiles from
elsewhere, and never return `profile.Data` itself: a caller could change it without updating
the Coins attribute. The data shape is `Types.PlayerData` in `src/shared/Types.luau`.

## Why ProfileStore, not raw DataStoreService

A player can leave one server and join another before the first has saved. With raw
`SetAsync`, both servers write and one overwrites the other: items duplicate or vanish.
ProfileStore holds a **session lock**: one server owns a profile at a time, it auto-saves,
and it saves a final time when the session ends. Think of it as a row lock plus a write-back
cache.

## Lifecycle (what DataService does)

```lua
local store = ProfileStore.New(Config.DATA_STORE_NAME, TEMPLATE)

local profile = source:StartSessionAsync(`Player_{player.UserId}`, {
	Cancel = function()
		return player.Parent ~= Players  -- stop waiting if they left
	end,
})
if profile == nil then
	player:Kick("Could not load your data. Please rejoin.")
	return
end
profile:AddUserId(player.UserId)  -- GDPR erasure support
migrate(profile.Data)             -- run MIGRATIONS first (see "Template and schema changes")
profile:Reconcile()               -- then fill keys added to TEMPLATE since the last save
profile.OnSessionEnd:Connect(function()
	profiles[player] = nil
	player:Kick("Your data session ended. Please rejoin.")
end)
if player.Parent ~= Players then
	profile:EndSession()          -- left while loading
	return
end
profiles[player] = profile
```

- Load for `Players.PlayerAdded` and for players already in `Players:GetPlayers()`.
- `Players.PlayerRemoving` calls `profile:EndSession()` (final save, releases the lock).
- ProfileStore saves on server shutdown itself; do not add a `BindToClose` save loop.

## Rules

- **Mutate only `profile.Data`, on the server, through `DataService`.** Then update the
  replicated attribute (`player:SetAttribute("Coins", data.coins)`). Attributes are display only.
- **Re-check after a yield.** `profile:IsActive()` guarantees a save only until the next
  yield. After any `task.wait` or `...Async` call, look the profile up again.
- **Charge and grant with no yield between.** Checks, deduction and grant run in one
  synchronous block so no second request can slip in and no crash leaves half a purchase.
  `DataService.purchase` is the pattern: the pure `Shop.checkPurchase`, then the writes.
- **Do not change data in `OnSessionEnd`.** It also fires when another server takes the
  session. Use `profile.OnLastSave` for last-moment changes.
- **Never pass `Steal = true`.** It bypasses the session lock; debugging only.
- **One session per player, in the server they are in.** For offline players (gifts, admin
  grants) use `store:MessageAsync`, not a second `StartSessionAsync`.

## Template and schema changes

- Add a field: add it to `Types.PlayerData` and to `TEMPLATE` with a default. `Reconcile`
  fills it in for old saves.
- `Reconcile` never removes or renames keys and never changes a value's type. For those,
  append a function to `MIGRATIONS` in `DataService`. `MIGRATIONS[n]` upgrades a save from
  version `n` to `n + 1`. `TEMPLATE.version` is `#MIGRATIONS + 1`, so new players start at
  the latest version, and saves from before versioning count as version 1.

```lua
local MIGRATIONS: { (data: any) -> () } = {
	function(data) -- 1 -> 2: rename premium to gems
		data.gems = data.premium or 0
		data.premium = nil
	end,
}
```

- **Migrations run before `Reconcile`.** `Reconcile` fills every missing key from the
  template, `version` included. Reconcile first and an old save gets the newest version
  number, so its migrations never run and the renamed value is lost without an error.
  `loadProfileAsync` calls `migrate` first; keep that order.
- Keep migrations forward-only. Never edit or remove one that has shipped. Never wipe data
  because a key is unknown.
- Changing `Config.DATA_STORE_NAME` starts every player from zero. Only do it before launch.

## Data shape

- Store plain data: numbers, strings, booleans, arrays and string-keyed tables.
- Not storable: Instances, functions, `Vector3`/`Color3`/`CFrame` (store their numbers),
  tables mixing array and string keys, `nil` holes in arrays, NaN.
- Store ids and counts (`inventory = { Sword = true }`), not prices, display names or values
  you can recompute from `Shop.luau`.
- Never store secrets or anything you would not return in a GDPR data request.

## Limits (Roblox defaults, per server)

| Limit | Value |
|---|---|
| Value size per key | 4,194,304 characters serialized |
| Key, store and scope name | 50 characters |
| Reads per minute | 60 + 40 x players |
| Writes per minute | 60 + 40 x players |
| Storage per experience | 500 MB + 1 MB x lifetime users |

One profile per player with ProfileStore's auto-save fits these budgets. Do not add
`GetAsync`/`SetAsync` calls in loops. `DataStoreService:GetRequestBudgetForRequestType`
reports what is left. Leaderboards use a separate OrderedDataStore.

## Testing in Studio

- `DataService` picks `store.Mock` when `RunService:IsStudio()` is true. The mock store
  lives in memory and resets every play session, so Studio never touches live data.
- To test against the real store (rarely needed): the place must be published and
  **Game Settings > Security > Enable Studio Access to API Services** must be on. That reads
  and writes **live** player data. Remove any temporary bypass of the mock before committing.
- `BindToClose` callbacks do not finish in Studio play tests. Studio does not prove shutdown saves.
- `ProfileStore.DataStoreState` is `"NotReady" | "NoInternet" | "NoAccess" | "Access"`.
  Log `ProfileStore.OnError` (`message, store_name, profile_key`) in production.

## Checklist

- [ ] Only `DataService` touches ProfileStore; new mutators added there
- [ ] Session started with `Cancel`; `AddUserId`, then `migrate`, then `Reconcile`; `OnSessionEnd` kicks
- [ ] `EndSession` on `PlayerRemoving`; existing players loaded at start
- [ ] Charge and grant happen in one block with no yield
- [ ] New fields in `Types.PlayerData` and `TEMPLATE`; renames and type changes appended to `MIGRATIONS`
- [ ] Only plain data stored; no prices, instances or secrets
- [ ] Studio uses the mock store
