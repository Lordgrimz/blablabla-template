--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local JestGlobals = require(ReplicatedStorage.DevPackages.JestGlobals)
local RateLimiter = require(script.Parent.RateLimiter)

local describe = JestGlobals.describe
local it = JestGlobals.it
local expect = JestGlobals.expect

-- RateLimiter only uses a player as a table key, and specs cannot create Player
-- instances, so plain tables stand in for players.
local function fakePlayer(): Player
	return {} :: any
end

-- A clock the spec moves by hand, so window resets need no waiting.
local function fakeClock()
	local clock = { now = 1000 }
	function clock.read(): number
		return clock.now
	end
	return clock
end

describe("RateLimiter.allow", function()
	it("allows every call up to the limit", function()
		local clock = fakeClock()
		local limiter = RateLimiter.new(3, 10, clock.read)
		local player = fakePlayer()
		expect(limiter.allow(player)).toBe(true)
		expect(limiter.allow(player)).toBe(true)
		expect(limiter.allow(player)).toBe(true)
	end)

	it("refuses the first call over the limit, and every call after it in the window", function()
		local clock = fakeClock()
		local limiter = RateLimiter.new(3, 10, clock.read)
		local player = fakePlayer()
		for _ = 1, 3 do
			limiter.allow(player)
		end
		expect(limiter.allow(player)).toBe(false)
		clock.now += 9.9
		expect(limiter.allow(player)).toBe(false)
	end)

	it("allows calls again once the window has passed", function()
		local clock = fakeClock()
		local limiter = RateLimiter.new(3, 10, clock.read)
		local player = fakePlayer()
		for _ = 1, 4 do
			limiter.allow(player)
		end
		clock.now += 10
		expect(limiter.allow(player)).toBe(true)
		expect(limiter.allow(player)).toBe(true)
		expect(limiter.allow(player)).toBe(true)
		expect(limiter.allow(player)).toBe(false)
	end)

	it("counts each player separately", function()
		local clock = fakeClock()
		local limiter = RateLimiter.new(1, 10, clock.read)
		local first = fakePlayer()
		local second = fakePlayer()
		expect(limiter.allow(first)).toBe(true)
		expect(limiter.allow(first)).toBe(false)
		expect(limiter.allow(second)).toBe(true)
	end)

	it("uses os.clock when no clock is given", function()
		local limiter = RateLimiter.new(1, 60)
		local player = fakePlayer()
		expect(limiter.allow(player)).toBe(true)
		expect(limiter.allow(player)).toBe(false)
	end)
end)

describe("RateLimiter.forget", function()
	it("gives a forgotten player a fresh window", function()
		local clock = fakeClock()
		local limiter = RateLimiter.new(1, 10, clock.read)
		local player = fakePlayer()
		limiter.allow(player)
		expect(limiter.allow(player)).toBe(false)
		limiter.forget(player)
		expect(limiter.allow(player)).toBe(true)
	end)

	it("leaves other players' windows alone", function()
		local clock = fakeClock()
		local limiter = RateLimiter.new(1, 10, clock.read)
		local kept = fakePlayer()
		local forgotten = fakePlayer()
		limiter.allow(kept)
		limiter.allow(forgotten)
		limiter.forget(forgotten)
		expect(limiter.allow(kept)).toBe(false)
	end)

	it("does nothing for a player it never saw", function()
		local limiter = RateLimiter.new(1, 10)
		expect(function()
			limiter.forget(fakePlayer())
		end).never.toThrow()
	end)
end)
