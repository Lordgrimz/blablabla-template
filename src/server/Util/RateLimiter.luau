--!strict
-- Fixed-window rate limiter keyed by player. Exploiters can fire remotes as
-- fast as they like, so every remote handler should check one of these.

export type RateLimiter = {
	-- Records a call and returns false if the player is over the limit.
	allow: (player: Player) -> boolean,
	-- Drops a player's state. Call on PlayerRemoving so the table doesn't grow.
	forget: (player: Player) -> (),
}

type Window = {
	startedAt: number,
	count: number,
}

local RateLimiter = {}

function RateLimiter.new(maxCalls: number, windowSeconds: number): RateLimiter
	local windows: { [Player]: Window } = {}

	local function allow(player: Player): boolean
		local now = os.clock()
		local window = windows[player]
		if window == nil or now - window.startedAt >= windowSeconds then
			windows[player] = { startedAt = now, count = 1 }
			return true
		end
		if window.count >= maxCalls then
			return false
		end
		window.count += 1
		return true
	end

	local function forget(player: Player)
		windows[player] = nil
	end

	return { allow = allow, forget = forget }
end

return RateLimiter
