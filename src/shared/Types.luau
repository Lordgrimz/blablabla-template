--!strict
-- Types shared by server and client. This module has no runtime values.

-- What we save per player. Changing a field here also means updating the
-- template in DataService; ProfileStore's Reconcile() fills new fields in
-- for players who already have saved data. Renames and type changes need a
-- migration in DataService (see the player-data skill).
export type PlayerData = {
	version: number,
	coins: number,
	inventory: { [string]: boolean },
}

export type PurchaseFailure = "RateLimited" | "InvalidItem" | "AlreadyOwned" | "NotEnoughCoins" | "DataNotLoaded"

-- What the PurchaseItem remote returns. A failure always carries its reason.
export type PurchaseResult = { ok: true } | { ok: false, reason: PurchaseFailure }

return {}
