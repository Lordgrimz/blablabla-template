---
name: remote-security
description: Server authority and anti-exploit rules for RemoteEvents and RemoteFunctions - validate every argument with t, reject NaN/inf and oversized input, rate-limit per player, never use InvokeClient, never trust client prices, positions or results. Use whenever you add or change a remote, a server handler, a purchase, reward, damage, teleport, or anything a client can trigger, and when reviewing such code.
---

# Remote security

Sources: Roblox Creator Docs "Security tactics and cheat mitigation", "Remote events and
callbacks", the `RemoteEvent` and `RemoteFunction` class reference.

Roblox's rule: assume every value a client sends was forged, and that the client can fire any
remote with any arguments at any rate. Exploiters run their own code on their device. Any
LocalScript check can be skipped. The client renders and sends input. The server decides.

## What the client may send

| Send | Never send |
|---|---|
| an item id: `"Sword"` | the price: `150` |
| "I clicked attack" | "I dealt 40 damage" |
| a target id or instance | "I am at this position, teleport me" |
| a requested amount, checked by the server | the new coin total |

The server reads prices and rules from server-trusted data (`Shop.luau` catalog, `Config`),
checks the player's real state (profile data, character position, cooldowns), then acts.

## Handler shape

Every handler: rate-limit, validate types, validate meaning, act, reply. `ShopService`'s
`PurchaseItem` handler is the reference implementation; copy its shape.

```lua
--!strict
local t = require(ReplicatedStorage.Packages.t)
local RateLimiter = require(script.Parent.Parent.Util.RateLimiter)

local MAX_ITEM_ID_LENGTH = 50

local limiter = RateLimiter.new(Config.PURCHASE_MAX_CALLS, Config.PURCHASE_WINDOW_SECONDS)
local isItemId = t.string

local function purchaseItem(player: Player, itemId: unknown): PurchaseResult
	if not limiter.allow(player) then
		return { ok = false, reason = "RateLimited" }
	end
	if not isItemId(itemId) or #(itemId :: string) > MAX_ITEM_ID_LENGTH then
		return { ok = false, reason = "InvalidItem" }
	end
	local item = Shop.getItem(itemId :: string) -- the server catalog, not client data
	if item == nil then
		return { ok = false, reason = "InvalidItem" }
	end
	return DataService.purchase(player, item) -- checks coins, charges and grants with no yield
end

Remotes.getFunction("PurchaseItem").OnServerInvoke = purchaseItem
```

- Declare handler parameters `unknown` so the type checker forces a check. A `t` check
  does not narrow the type, so cast once, right after the check, to the type it proved.
- Return a small result table. Do not `error()` back to the client to report a rule failure.
- `RemoteEvent.OnServerEvent:Connect(function(player, ...) end)`: the first argument is
  always the real sender, set by Roblox. Never accept a player argument from the client.

## Validating with t

Useful checks: `t.string`, `t.number`, `t.integer`, `t.boolean`, `t.numberConstrained(min, max)`,
`t.literal("A", "B")`, `t.keyOf(Catalog)`, `t.optional(x)`, `t.array(x)`, `t.strictInterface({...})`,
`t.instanceIsA("BasePart")`, `t.tuple(...)`.

Add these on top, because types alone are not enough:

- **NaN and infinity.** `0/0` passes a naive number check and breaks comparisons
  (`NaN > 10` and `NaN <= 10` are both false). Reject with `x == x and math.abs(x) ~= math.huge`,
  or use `t.numberConstrained` / `t.integer` with bounds.
- **Size.** Cap string length (`#s <= 50`) and array length. A 1 MB string costs your server.
- **Strings are not enums.** Check ids against a server table (`t.keyOf(Catalog)`).
- **Instances.** A client can pass any instance it can see, or `nil` if the server cannot see
  it. Check type with `IsA`, then check ownership or distance:
  `target:IsDescendantOf(workspace)`, and the distance from the player's character.
- **Tables** arrive as copies: no metatables, functions become `nil`, non-string keys become
  strings. Use `t.strictInterface` so extra keys are rejected.

## Rate limiting

Roblox throttles all RemoteEvents to roughly 500 requests per second per client. That is
far too high for game actions. Give each remote its own limiter from
`src/server/Util/RateLimiter.luau` (`RateLimiter.new(maxCalls, windowSeconds)`, then
`limiter.allow(player)`), with limits in `src/server/Config.luau` (server-only, so
exploiters cannot read the thresholds). Connect `limiter.forget` to
`Players.PlayerRemoving` so the table does not grow.

## Remote type rules

- **RemoteFunction client to server** (`InvokeServer` / `OnServerInvoke`): request/response.
  Only one `OnServerInvoke` callback per remote; assigning again replaces it.
- **Never `RemoteFunction:InvokeClient`.** If the client errors, the server errors. If the
  client never returns, the server thread yields forever. Use `RemoteEvent:FireClient`.
- **RemoteEvent** for one-way messages: `FireServer`, `FireClient(player, ...)`, `FireAllClients(...)`.
- **UnreliableRemoteEvent** only for cosmetic, high-frequency data you can lose (no delivery
  or order guarantee; keep payloads under about 1,000 bytes).
- Prefer attributes or replicated values for state the client only displays
  (`player:SetAttribute("Coins", n)`), over sending events.

## Where code and data live

- Server logic and secrets: `ServerScriptService` / `ServerStorage` (`src/server`, `ServerPackages`).
- `ReplicatedStorage` and `Workspace` are readable by every client. Put no admin lists,
  keys or anti-cheat thresholds there.

## Threat-model questions (from Roblox's guidance)

For every new remote ask: what if the args are anything? What if it fires 1,000 times a second?
What is the worst case cost on the server? What internal state does it expose?

## Checklist

- [ ] Name added to `src/shared/Remotes.luau`; server creates it, client waits for it
- [ ] Handler parameters typed `unknown`; validated with `t` before use
- [ ] NaN, infinity, string length and array length rejected
- [ ] Ids checked against server tables; instances checked with `IsA` plus ownership/distance
- [ ] Per-player rate limit, cleared on `PlayerRemoving`
- [ ] Price, damage, reward, position computed on the server; client value ignored
- [ ] No `InvokeClient`; no player argument trusted from the payload
- [ ] Fail returns a result table; no `error()` used for rule violations
