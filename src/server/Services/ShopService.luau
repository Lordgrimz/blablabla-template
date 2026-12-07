--!strict
-- Handles the PurchaseItem remote. The client only says which item it wants;
-- the server decides the price and whether the purchase is allowed.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(script.Parent.Parent.Config)
local DataService = require(script.Parent.DataService)
local RateLimiter = require(script.Parent.Parent.Util.RateLimiter)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Shop = require(ReplicatedStorage.Shared.Shop)
local Trove = require(ReplicatedStorage.Packages.Trove)
local Types = require(ReplicatedStorage.Shared.Types)
local t = require(ReplicatedStorage.Packages.t)

type PurchaseResult = Types.PurchaseResult

local MAX_ITEM_ID_LENGTH = 50

local trove = Trove.new()
local limiter = RateLimiter.new(Config.PURCHASE_MAX_CALLS, Config.PURCHASE_WINDOW_SECONDS)
local isItemId = t.string

local ShopService = {}

-- The argument types are `unknown` on purpose: a client can send anything,
-- whatever our own client code does. Validate before use.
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
	return DataService.purchase(player, item)
end

function ShopService:Start()
	Remotes.getFunction("PurchaseItem").OnServerInvoke = purchaseItem
	trove:Connect(Players.PlayerRemoving, limiter.forget)
end

return ShopService
