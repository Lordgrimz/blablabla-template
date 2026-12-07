--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local JestGlobals = require(ReplicatedStorage.DevPackages.JestGlobals)
local Shop = require(script.Parent.Shop)

local describe = JestGlobals.describe
local it = JestGlobals.it
local expect = JestGlobals.expect

local sword = assert(Shop.getItem("wooden_sword"), "wooden_sword is missing from the catalog")

describe("Shop.getItem", function()
	it("returns the item for a known id", function()
		local item = Shop.getItem("wooden_sword")
		expect(item).never.toBeNil()
		expect((item :: Shop.Item).price).toBe(50)
	end)

	it("returns nil for an unknown id", function()
		expect(Shop.getItem("does_not_exist")).toBeNil()
	end)
end)

describe("Shop.checkPurchase", function()
	it("allows a purchase when coins equal the price", function()
		expect(Shop.checkPurchase(50, {}, sword)).toBeNil()
	end)

	it("refuses when coins are one short", function()
		expect(Shop.checkPurchase(49, {}, sword)).toBe("NotEnoughCoins")
	end)

	it("refuses an item the player already owns, whatever the coins", function()
		expect(Shop.checkPurchase(math.huge, { wooden_sword = true }, sword)).toBe("AlreadyOwned")
	end)

	it("ignores other owned items", function()
		expect(Shop.checkPurchase(50, { party_hat = true }, sword)).toBeNil()
	end)
end)

describe("Shop.items", function()
	it("has unique ids and positive whole-number prices", function()
		local seen = {}
		for _, item in Shop.items do
			expect(seen[item.id]).toBeNil()
			seen[item.id] = true
			expect(item.price > 0 and item.price % 1 == 0).toBe(true)
		end
	end)
end)
