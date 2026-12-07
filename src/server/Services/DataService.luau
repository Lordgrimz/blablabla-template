--!strict
-- Loads and saves player data with ProfileStore. ProfileStore holds a session
-- lock on each player's data, so two servers can never write the same player
-- at once (the classic item-duplication bug). The server owns all data and
-- only this module changes it; the client only sees the Coins attribute.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(script.Parent.Parent.Config)
local ProfileStore = require(ServerStorage.ServerPackages.ProfileStore)
local Shop = require(ReplicatedStorage.Shared.Shop)
local Trove = require(ReplicatedStorage.Packages.Trove)
local Types = require(ReplicatedStorage.Shared.Types)

type PlayerData = Types.PlayerData

-- MIGRATIONS[n] upgrades saved data from version n to version n + 1. Append
-- one when you rename a field or change its type; never edit or remove one
-- that has shipped. Each receives the raw saved table, which may predate
-- today's PlayerData type, so it is untyped on purpose. Example:
--   function(data) data.gems = data.premium or 0; data.premium = nil end
local MIGRATIONS: { (data: any) -> () } = {}

local TEMPLATE: PlayerData = {
	version = #MIGRATIONS + 1,
	coins = Config.STARTING_COINS,
	inventory = {},
}

local trove = Trove.new()
local store = ProfileStore.New(Config.DATA_STORE_NAME, TEMPLATE)
-- ProfileStore's own pattern for naming its profile type. Spelling it as
-- ProfileStore.Profile<PlayerData> trips a Luau type-solver limitation.
type Profile = typeof(assert(store:StartSessionAsync("", {})))
-- Only profiles with a live session are in this table.
local profiles: { [Player]: Profile } = {}

local DataService = {}

-- Must run before Reconcile: Reconcile copies the template's current version
-- into saves that have none, and then no migration would ever run on them.
local function migrate(data: any)
	local version = data.version or 1 -- saves from before versioning count as version 1
	while MIGRATIONS[version] do
		MIGRATIONS[version](data)
		version += 1
		data.version = version
	end
end

local function syncAttributes(player: Player, data: PlayerData)
	-- Attributes replicate to every client automatically; the client UI reads this.
	player:SetAttribute("Coins", data.coins)
end

local function loadProfileAsync(player: Player)
	-- In Studio, use ProfileStore's Mock store: a throwaway in-memory store,
	-- so play-testing never touches live player data. It resets every session.
	local source = if RunService:IsStudio() then store.Mock else store

	local profile = source:StartSessionAsync(`Player_{player.UserId}`, {
		-- Give up waiting if the player leaves while the session is starting.
		Cancel = function()
			return player.Parent ~= Players
		end,
	})
	if profile == nil then
		-- Another server holds the lock, or DataStores are down.
		player:Kick("Could not load your data. Please rejoin.")
		return
	end

	profile:AddUserId(player.UserId) -- Lets ProfileStore find the data for GDPR erasure requests.
	migrate(profile.Data)
	profile:Reconcile() -- Adds template fields that older saves are missing.

	profile.OnSessionEnd:Connect(function()
		-- Fires on EndSession, on shutdown, or when another server takes the session.
		profiles[player] = nil
		player:Kick("Your data session ended. Please rejoin.")
	end)

	if player.Parent ~= Players then
		profile:EndSession() -- Left while we were loading.
		return
	end

	profiles[player] = profile
	syncAttributes(player, profile.Data)
end

function DataService:Start()
	trove:Connect(Players.PlayerAdded, loadProfileAsync)
	trove:Connect(Players.PlayerRemoving, function(player: Player)
		local profile = profiles[player]
		if profile then
			profile:EndSession() -- Final save, then releases the session lock.
		end
	end)
	-- Players who joined before this connection was made.
	for _, player in Players:GetPlayers() do
		task.spawn(loadProfileAsync, player)
	end
end

-- Checks, charges and grants in one block with no yield, so a second request
-- can't slip in between the check and the write, and nothing can leave a
-- purchase half done.
function DataService.purchase(player: Player, item: Shop.Item): Types.PurchaseResult
	local profile = profiles[player]
	if profile == nil then
		return { ok = false, reason = "DataNotLoaded" }
	end
	local data = profile.Data
	-- The annotation stops Luau's type solver widening `failure` to string inside the `if`.
	local failure: Types.PurchaseFailure? = Shop.checkPurchase(data.coins, data.inventory, item)
	if failure then
		return { ok = false, reason = failure }
	end
	data.coins -= item.price
	data.inventory[item.id] = true
	syncAttributes(player, data)
	return { ok = true }
end

return DataService
