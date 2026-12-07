--!strict
-- Turns the PurchaseItem remote's raw argument into a catalog item. Pure (no
-- services, no yields), so a spec can feed it anything a client could send.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shop = require(ReplicatedStorage.Shared.Shop)
local t = require(ReplicatedStorage.Packages.t)

local MAX_ITEM_ID_LENGTH = 50

local isItemId = t.string

local PurchaseArgs = {}

-- The catalog item the client asked for, or nil when the argument is not a
-- string, is too long, or names no item. The client never supplies the price.
function PurchaseArgs.toItem(itemId: unknown): Shop.Item?
	if not isItemId(itemId) or #(itemId :: string) > MAX_ITEM_ID_LENGTH then
		return nil
	end
	return Shop.getItem(itemId :: string) -- the server catalog, not client data
end

return PurchaseArgs
