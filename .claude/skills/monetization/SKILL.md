---
name: monetization
description: Selling things for Robux safely - developer products granted by one MarketplaceService.ProcessReceipt callback that records each PurchaseId in the ProfileStore profile and acknowledges only after the save, game passes checked with UserOwnsGamePassAsync and PromptGamePassPurchaseFinished (free trials included), prices from GetProductInfoAsync, Studio test purchases, and the paid random items policy. Use whenever you add or change anything bought with Robux - a developer product, game pass, ProcessReceipt or BindReceiptHandler, MarketplaceService purchase prompts, a Robux shop or price label, VIP or other perks bought with Robux, a loot box or spin sold for Robux - or when a purchase goes missing or grants twice.
---

# Monetization (Robux)

Sources: Roblox Creator Docs "Developer products", "Passes" (free trials), "Paid random items policy
guidelines", "Use Open Cloud with the Studio MCP server", the `MarketplaceService` and `PolicyService`
reference; ProfileStore docs "Developer products" and its 1.0.3 source in `ServerPackages/_Index`;
DevForum "Mock purchases in Studio" (Roblox announcement).

A **developer product** can be bought many times; Roblox sends the server a receipt. A **pass** is
bought once; Roblox tracks ownership. The client only opens the prompt. The server grants.

## Where things live

- `src/shared/RobuxIds.luau`: `table.freeze({ COINS_500 = <id>, VIP_PASS = <id> })` from Creator Hub.
  Ids are public, and the UI needs them to prompt and to show prices.
- `src/server/Config.luau`: `export type ProductGrant = { coins: number }`, then
  `PRODUCT_GRANTS` (a frozen `{ [number]: ProductGrant }` keyed by product id, such as
  `[RobuxIds.COINS_500] = { coins = 500 }`) and `PURCHASE_ID_HISTORY = 100`, as in ProfileStore's example.
- `purchaseIds: { string }` in `Types.PlayerData` and `purchaseIds = {}` in `TEMPLATE`.

## Developer products: ProcessReceipt

- Assign `MarketplaceService.ProcessReceipt` once, in `ReceiptService`. Another assignment replaces
  it. With no callback, Roblox auto-acknowledges receipts and the grant is lost.
- Roblox calls it when a purchase completes and, for each unresolved receipt, when the buyer joins
  (also for purchases made outside the game). After `NotProcessedYet`, count on the next call
  only when the player rejoins. So wait for the profile; don't bail early.
- The same receipt can reach two servers, or one server twice. Write the grant and its `PurchaseId`
  in one block with no yield; skip the grant when the id is already there.
- Return `PurchaseGranted` only when `profile.LastSavedData` (ProfileStore's last saved copy) holds
  the id. The callback may yield as long as the server runs. Otherwise return `NotProcessedYet`.
- `BindReceiptHandler` is the newer API: bound handlers win, unmatched receipts fall through to
  `ProcessReceipt`. Use one of the two; the rules are the same.

Add to `DataService`, next to `purchase`. `false` means: return `NotProcessedYet`.

```lua
function DataService.grantProductAsync(player: Player, purchaseId: string, grant: Config.ProductGrant): boolean
	local profile = profiles[player]
	while profile == nil and player.Parent == Players do -- receipts arrive before the profile loads
		task.wait()
		profile = profiles[player]
	end
	if profile == nil then
		return false -- left, or the load failed and they were kicked
	end
	local data = profile.Data
	if table.find(data.purchaseIds, purchaseId) == nil then -- no yield until the insert
		data.coins += grant.coins
		table.insert(data.purchaseIds, purchaseId)
		while #data.purchaseIds > Config.PURCHASE_ID_HISTORY do
			table.remove(data.purchaseIds, 1)
		end
		syncAttributes(player, data)
	end
	-- Old saves lack purchaseIds in LastSavedData until their first save after Reconcile.
	while not table.find(profile.LastSavedData.purchaseIds or {}, purchaseId) do
		if not profile:IsActive() then
			return false -- grant and id save together: the retry finds the id or regrants
		end
		local lastSaved = profile.LastSavedData
		-- Save() spawns the save and returns nothing. OnAfterSave's type has no :Wait(), so poll.
		profile:Save()
		while profile.LastSavedData == lastSaved and profile:IsActive() do
			task.wait(0.5)
		end
	end
	return true
end
```

`src/server/Services/ReceiptService.luau` (header, services and requires as in `ShopService`):

```lua
local ReceiptService = {}

function ReceiptService.processReceipt(receiptInfo: { [string]: any }): Enum.ProductPurchaseDecision
	local productId: number = receiptInfo.ProductId -- the engine types the receipt loosely
	local purchaseId: string = receiptInfo.PurchaseId
	local grant = Config.PRODUCT_GRANTS[productId]
	if grant == nil then
		warn(`No grant configured for developer product {productId}`)
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	local player = Players:GetPlayerByUserId(receiptInfo.PlayerId)
	if player and DataService.grantProductAsync(player, purchaseId, grant) then
		return Enum.ProductPurchaseDecision.PurchaseGranted
	end
	return Enum.ProductPurchaseDecision.NotProcessedYet -- not here or not saved; Roblox asks again
end

function ReceiptService:Start()
	MarketplaceService.ProcessReceipt = ReceiptService.processReceipt
end

return ReceiptService
```

## Game passes

- `UserOwnsGamePassAsync` is cached per server and refreshed when `PromptGamePassPurchaseFinished`
  fires. It returns `true` on the first join after a purchase made outside the game.
- Free trials (since December 2, 2026) make it `true` for one session, and no event fires when the
  trial ends. Refunds end ownership too. So call `ownsPass` where a perk applies (join, spawn,
  reward: `if GamePassService.ownsPass(player, RobuxIds.VIP_PASS) then ...`), keep no cache of your
  own, and never save what a pass gives. Sell what players keep or trade as developer products.
- Handle `PromptGamePassPurchaseFinished` on the server. There `wasPurchased` is the real outcome; on
  the client it is not. It is also `true` when a trial starts: apply the same runtime perks.
- `GetPassOwnershipAsync(player, passId).Owned` separates buyers from trials. The pinned API types
  (luau-lsp 1.70.1) do not declare it yet.

```lua
function GamePassService.ownsPass(player: Player, passId: number): boolean
	local ok, owns = pcall(function()
		return MarketplaceService:UserOwnsGamePassAsync(player.UserId, passId)
	end)
	return ok and owns -- an error denies the perk until the next check
end

local function applyVip(player: Player)
	player:SetAttribute("VIP", GamePassService.ownsPass(player, RobuxIds.VIP_PASS)) -- display only
end

function GamePassService:Start()
	trove:Connect(Players.PlayerAdded, applyVip)
	-- Signal:Connect, not trove:Connect, so the signal's types reach the parameters.
	trove:Add(MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player, passId, wasPurchased)
		if wasPurchased and passId == RobuxIds.VIP_PASS then
			applyVip(player)
		end
	end))
	for _, player in Players:GetPlayers() do
		task.spawn(applyVip, player)
	end
end
```

## Never trust the client

- The client prompts (`PromptProductPurchase(Players.LocalPlayer, id)`, `PromptGamePassPurchase`)
  and shows prices. No remote says "I bought X". Grants come only from receipts and server checks.
- `PromptProductPurchaseFinished` fires on Cancel too, with a `UserId`. It does not prove payment.
- Price labels read `GetProductInfoAsync(id, Enum.InfoType.Product).PriceInRobux` (or `.GamePass`)
  in a `pcall` on the client, so each player sees their regional or optimized price.
  `GetProductInfo` is deprecated. Never hard-code a Robux number.
- Prompt only this experience's ids. Cross-experience product sales are disabled from May 30, 2026.

## Create and test

- Products and passes need a published experience (Creator Hub > Monetization). With the Studio MCP
  server connected, Roblox's official `rbx-open-cloud-usage` skill (load it with the server's skill
  tool, see `testing`) can create them through Open Cloud once you allow Money & monetization.
- Studio Play and local servers make test purchases: no Robux are charged and `ProcessReceipt` runs.
  Team Test has a known bug where it never runs. Studio free trials last one hour. Studio does not
  check that an id belongs to this experience; the live game does.
- Test purchases do not need **Enable Studio Access to API Services** (a DataStore setting).
  `DataService` uses the mock store in Studio anyway, so test grants vanish at Stop.
- Replay a receipt without buying. During Play, in the command bar's server view, require
  `ServerScriptService.Server.Services.ReceiptService` and call `processReceipt` twice with
  `{ PurchaseId = "test-1", PlayerId = <a player's UserId>, ProductId = <COINS_500 id> }`. Coins
  rise once, and both calls return `PurchaseGranted`.

## Paid random items

A random outcome bought with Robux, or with Robux-bought currency (this repo's coins, once sold), is
a paid random item. Show every outcome with odds summing to 100% before purchase. Call
`PolicyService:GetPolicyInfoForPlayerAsync(player)` in a `pcall`; when `ArePaidRandomItemsRestricted`
is true or the call fails, hide or block the offer, or sell the outcome directly.

## Checklist

- [ ] Ids in `RobuxIds`; grants in `Config.PRODUCT_GRANTS`; nothing granted on the client's word
- [ ] One `ProcessReceipt` assignment, in `ReceiptService`
- [ ] Grant and `PurchaseId` written in one no-yield block in `DataService`; history capped
- [ ] `PurchaseGranted` only after `LastSavedData` has the id; `NotProcessedYet` otherwise
- [ ] Pass perks checked where they apply, applied at runtime, never saved; trials get the same perks
- [ ] `PromptGamePassPurchaseFinished` handled on the server; prices from `GetProductInfoAsync`
- [ ] Paid random items show odds and respect `ArePaidRandomItemsRestricted`
- [ ] Tested in Studio Play: a test purchase, and a replayed receipt that grants once
