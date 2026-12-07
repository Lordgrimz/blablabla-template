--!strict
-- Handles the PurchaseItem remote. The client only says which item it wants;
-- the server decides the price and whether the purchase is allowed.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(script.Parent.Parent.Config)
local DataService = require(script.Parent.DataService)
local PurchaseArgs = require(script.Parent.Parent.Util.PurchaseArgs)
local RateLimiter = require(script.Parent.Parent.Util.RateLimiter)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Trove = require(ReplicatedStorage.Packages.Trove)
local Types = require(ReplicatedStorage.Shared.Types)

type PurchaseResult = Types.PurchaseResult

local trove = Trove.new()
local limiter = RateLimiter.new(Config.PURCHASE_MAX_CALLS, Config.PURCHASE_WINDOW_SECONDS)

local ShopService = {}

-- The argument types are `unknown` on purpose: a client can send anything,
-- whatever our own client code does. Validate before use.
local function purchaseItem(player: Player, itemId: unknown): PurchaseResult
	if not limiter.allow(player) then
		return { ok = false, reason = "RateLimited" }
	end
	local item = PurchaseArgs.toItem(itemId) -- type, length and catalog checks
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
