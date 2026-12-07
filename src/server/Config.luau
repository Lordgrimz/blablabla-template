--!strict
-- Server-only constants. This module lives in ServerScriptService, so clients
-- never see it: limits and thresholds here can't be read by exploiters.
-- Put values the client also needs in a module under src/shared instead.

local Config = {
	-- ProfileStore's DataStore name. Bump the suffix to start everyone fresh.
	DATA_STORE_NAME = "PlayerData_v1",
	STARTING_COINS = 100,

	-- At most PURCHASE_MAX_CALLS purchases per player every PURCHASE_WINDOW_SECONDS.
	PURCHASE_MAX_CALLS = 5,
	PURCHASE_WINDOW_SECONDS = 10,
}

return table.freeze(Config)
