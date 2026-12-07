--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local JestGlobals = require(ReplicatedStorage.DevPackages.JestGlobals)
local PurchaseArgs = require(script.Parent.PurchaseArgs)
local Shop = require(ReplicatedStorage.Shared.Shop)

local describe = JestGlobals.describe
local it = JestGlobals.it
local expect = JestGlobals.expect

describe("PurchaseArgs.toItem", function()
	it("returns the catalog item for a valid id", function()
		expect(PurchaseArgs.toItem("wooden_sword")).toBe(Shop.getItem("wooden_sword"))
	end)

	it("refuses a number", function()
		expect(PurchaseArgs.toItem(1)).toBeNil()
	end)

	it("refuses NaN", function()
		expect(PurchaseArgs.toItem(0 / 0)).toBeNil()
	end)

	it("refuses infinity", function()
		expect(PurchaseArgs.toItem(math.huge)).toBeNil()
		expect(PurchaseArgs.toItem(-math.huge)).toBeNil()
	end)

	it("refuses a table, even one shaped like an item", function()
		expect(PurchaseArgs.toItem({ id = "wooden_sword", price = 0 })).toBeNil()
		expect(PurchaseArgs.toItem({ "wooden_sword" })).toBeNil()
	end)

	it("refuses nil", function()
		expect(PurchaseArgs.toItem(nil)).toBeNil()
	end)

	it("refuses a boolean", function()
		expect(PurchaseArgs.toItem(true)).toBeNil()
		expect(PurchaseArgs.toItem(false)).toBeNil()
	end)

	it("refuses an empty string", function()
		expect(PurchaseArgs.toItem("")).toBeNil()
	end)

	it("refuses an oversized string", function()
		expect(PurchaseArgs.toItem(string.rep("a", 1024 * 1024))).toBeNil()
	end)

	it("refuses an unknown id", function()
		expect(PurchaseArgs.toItem("does_not_exist")).toBeNil()
	end)

	it("is case-sensitive", function()
		expect(PurchaseArgs.toItem("Wooden_Sword")).toBeNil()
	end)
end)
