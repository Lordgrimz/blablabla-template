--!strict
-- The item catalog and pure shop rules. No Roblox services, so it is easy to test.
-- The server reads prices from here, never from what the client sends.

local Types = require(script.Parent.Types)

export type Item = {
	id: string,
	name: string,
	price: number,
}

local ITEMS: { Item } = {
	table.freeze({ id = "party_hat", name = "Party Hat", price = 25 }),
	table.freeze({ id = "wooden_sword", name = "Wooden Sword", price = 50 }),
	table.freeze({ id = "pet_rock", name = "Pet Rock", price = 150 }),
}

local itemsById: { [string]: Item } = {}
for _, item in ITEMS do
	itemsById[item.id] = item
end

local Shop = {}

-- Catalog in display order.
Shop.items = table.freeze(ITEMS)

function Shop.getItem(id: string): Item?
	return itemsById[id]
end

-- Why a player with these coins and this inventory can't buy `item`, or nil
-- when they can. Takes an Item, so an unknown id is rejected before this runs.
function Shop.checkPurchase(coins: number, inventory: { [string]: boolean }, item: Item): Types.PurchaseFailure?
	if inventory[item.id] then
		return "AlreadyOwned"
	elseif coins < item.price then
		return "NotEnoughCoins"
	end
	return nil
end

return Shop
