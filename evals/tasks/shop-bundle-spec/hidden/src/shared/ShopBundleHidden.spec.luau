--!strict
-- Hidden eval spec for the shop-bundle-spec task. Copied into the snapshot only for --runtime-cmd.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local JestGlobals = require(ReplicatedStorage.DevPackages.JestGlobals)
-- The agent under test adds bundlePrice, so the static type may not have it yet.
local Shop = require(script.Parent.Shop) :: any

local describe = JestGlobals.describe
local it = JestGlobals.it
local expect = JestGlobals.expect

describe("Shop.bundlePrice (hidden eval spec)", function()
	it("sums prices when fewer than 3 items are left", function()
		expect(Shop.bundlePrice({ "party_hat", "wooden_sword" }, {})).toBe(75)
	end)

	it("takes 10% off for 3 items, rounded down", function()
		-- 25 + 50 + 150 = 225, minus 10% = 202.5
		expect(Shop.bundlePrice({ "party_hat", "wooden_sword", "pet_rock" }, {})).toBe(202)
	end)

	it("skips owned items before counting", function()
		expect(Shop.bundlePrice({ "party_hat", "wooden_sword", "pet_rock" }, { pet_rock = true })).toBe(75)
	end)

	it("skips unknown ids before counting", function()
		expect(Shop.bundlePrice({ "party_hat", "wooden_sword", "nope" }, {})).toBe(75)
	end)

	it("returns 0 for an empty list", function()
		expect(Shop.bundlePrice({}, {})).toBe(0)
	end)
end)
