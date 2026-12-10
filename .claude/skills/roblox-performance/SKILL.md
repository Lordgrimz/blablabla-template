---
name: roblox-performance
description: Performance rules for Roblox games - effects with ParticleEmitter, Beam, Trail or a pool instead of new parts, which RunService event fits which per-frame work (PreRender, PreSimulation, PostSimulation, Heartbeat), one loop over tagged objects with every connection in a Trove, client visuals versus server state, replication and remote traffic, StreamingEnabled, and the MicroProfiler. Use whenever you write or fix a per-frame loop or short timer (Heartbeat, RenderStepped), spinning, bobbing or animated parts, particles, sparkles or other effects, code that creates many parts, or frequent remote traffic, and whenever the user reports lag, low FPS, frame drops, stutter, high ping or memory growth.
---

# Roblox performance

Sources: Roblox Creator Docs: `RunService`, `ParticleEmitter`, `Beam`, `Trail`, `CollectionService`,
`WorldRoot:BulkMoveTo`, `UnreliableRemoteEvent` reference; "Task scheduler", "Improve
performance", "Instance streaming", "MicroProfiler" guides.

Measure first. `Ctrl+F6` (`Cmd+F6`) opens the MicroProfiler in Studio or the desktop client and
`Ctrl+P` pauses it at a spike; wrap your code in `debug.profilebegin("Name")` / `debug.profileend()`
to label it. The Developer Console (`F9`) shows memory and network live. Then decide in this order.

## Decision rules

**1. Visuals run on the client; state lives on the server.** The server decides what exists and who
collected it, then sets an attribute or fires a remote. A client controller plays the spin, sparkle,
tween or shake. A server-side effect replicates every change to every player.

**2. Visual effects: take the first option that works.**
1. **A built-in emitter.** `ParticleEmitter` (`Rate` for a steady effect, `:Emit(n)` for a burst,
   which also works with `Enabled = false`), `Beam` between two attachments, `Trail` behind a
   moving attachment. Create it once per owner (or place it in Studio) and keep it. One emitter
   makes at most 400 particles a second (100 on mobile): for a denser look add emitters or use
   bigger, longer-lived particles, not a higher `Rate`.
2. **A pool of reused instances**, when no emitter can draw it. Take with
   `local part: BasePart = table.remove(pool) or trove:Clone(TEMPLATE)`; give back with
   `part.Transparency = 1` and `table.insert(pool, part)`. Never destroy between uses.
3. **Never `Instance.new` or `Clone` per frame or per tick. `Debris:AddItem` and a longer interval
   limit the damage; they are not the fix.** The fix is an emitter or a pool.

Do not change `ParticleEmitter` properties every frame; Roblox warns this "can have a dramatic
impact on performance".

`Highlight`: a client shows at most 255, and a disabled one still takes a slot. Adding or removing
one can rebuild geometry and spike the frame; changing its properties costs nothing. For a
highlight that toggles often, keep one instance per owner and flip `Enabled` or its transparency.

**3. Pick the frame event by what the work touches.**

| Work | Event in new code | Legacy, do not use |
|---|---|---|
| Camera, anything that must follow input before the frame draws | `PreRender`; `BindToRenderStep` when order against the camera matters | `RenderStepped` |
| Set velocity or forces | `PreSimulation` | `Stepped` |
| Adjust animation tracks (speed, priority) | `PreAnimation` | |
| React to physics results (did a part enter a zone) | `PostSimulation` | |
| Cosmetic loops (spin, bob, pulse), periodic game logic | `Heartbeat` (current, not legacy) | |

The frame cannot render until render-step code (`PreRender`, `RenderStepped`, `BindToRenderStep`)
finishes. Roblox says to use it only for work that must run after input and before rendering, like
the camera. A spinning part is not camera work: use `Heartbeat`. `PreRender` is client-only.

**4. One loop over N objects.** Tag them, keep them in a table, walk it from one connection. Never
one connection, `while` loop or thread per object. Follow the set with `CollectionService`
added/removed signals, not a one-time `GetTagged`. If the profiler blames moving hundreds of parts,
use `Workspace:BulkMoveTo(parts, cframes, Enum.BulkMoveMode.FireCFrameChanged)`.

**5. Every connection and instance with a lifetime goes in a Trove**, cleaned when its owner goes
away: per object on the tag's removed signal (untag, `Destroy`, stream-out), per player on
`Players.PlayerRemoving`. A live connection keeps its callback and all it references in memory.

**6. The hot path does not allocate or search.** Per frame: no new tables, closures, strings or
instances, no `FindFirstChild` chains or `GetDescendants`. Cache references, move by `dt`, and run
work that does not need every frame on a timer (accumulate `dt`, or a `task.wait` loop).

## Example: spinning pickups with sparkles

Before. It works, and every pickup on the map costs frames:

```lua
for _, pickup in CollectionService:GetTagged("Pickup") do -- misses pickups that stream in later
	if pickup:IsA("BasePart") then
		local elapsed = 0
		RunService.RenderStepped:Connect(function(dt: number) -- legacy, render step, one per pickup, never disconnected
			pickup.CFrame *= CFrame.Angles(0, dt * 2, 0)
			elapsed += dt
			if elapsed >= 0.1 then
				elapsed = 0
				local spark = Instance.new("Part") -- a new part 10 times a second, per pickup
				spark.Parent = Workspace
				Debris:AddItem(spark, 0.5) -- caps the pile; the churn stays
			end
		end)
	end
end
```

After, `src/client/Controllers/PickupEffectsController.luau`:

```lua
--!strict
-- Cosmetic, so it runs on the client; the server owns which pickups exist.

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Trove = require(ReplicatedStorage.Packages.Trove)

local TAG = "Pickup"
local SPIN_SPEED = math.rad(90) -- radians per second

local PickupEffectsController = {}

local trove = Trove.new() -- the controller's connections; lives as long as the client
local restingCFrames: { [BasePart]: CFrame } = {} -- the one set the loop walks
local pickupTroves: { [Instance]: typeof(Trove.new()) } = {}

local function onAdded(instance: Instance)
	if not instance:IsA("BasePart") or pickupTroves[instance] then
		return
	end
	local pickupTrove = Trove.new()
	pickupTroves[instance] = pickupTrove
	restingCFrames[instance] = instance.CFrame
	pickupTrove:Add(function()
		restingCFrames[instance] = nil -- drops the part from the loop
	end)
	local sparkles = pickupTrove:Add(Instance.new("ParticleEmitter")) -- made once per pickup
	sparkles.Rate = 5
	sparkles.Parent = instance
end

local function onRemoved(instance: Instance) -- untag, Destroy or stream-out
	local pickupTrove = pickupTroves[instance]
	if pickupTrove then
		pickupTroves[instance] = nil
		pickupTrove:Destroy() -- destroys the emitter, runs the cleanup above
	end
end

function PickupEffectsController:Start()
	trove:Connect(CollectionService:GetInstanceAddedSignal(TAG), onAdded)
	trove:Connect(CollectionService:GetInstanceRemovedSignal(TAG), onRemoved)
	for _, instance in CollectionService:GetTagged(TAG) do
		onAdded(instance)
	end

	local angle = 0
	trove:Connect(RunService.Heartbeat, function(dt: number)
		angle += dt * SPIN_SPEED
		local spin = CFrame.Angles(0, angle, 0)
		for part, resting in restingCFrames do -- one connection for every pickup
			part.CFrame = resting * spin
		end
	end)
end

return PickupEffectsController
```

## Replication and remote traffic

- New instances in `Workspace`/`ReplicatedStorage`, their property and attribute changes, and every
  `FireAllClients` payload go to every player. Set a replicated property only when it changes; a
  server loop or server tween that moves a part every frame floods every client.
- Batch: one remote call with a list beats 50 calls with one item. Send ids and small numbers.
- `UnreliableRemoteEvent` for frequent cosmetic updates that may be lost (no delivery or order
  guarantee; payloads over 1,000 bytes are dropped); `RemoteEvent` for anything that must arrive.
- Client-to-server events are limited to about 500 per second per client, shared by all remotes
  of that type. A client firing every frame is a design problem.

## StreamingEnabled

On by default for new places. A client cannot assume a `Workspace` part exists, and a part that
streams back in is re-synced from the server, losing client-side changes. React to `CollectionService`
signals (as above) or `WaitForChild` with a timeout. `ModelStreamingMode = Atomic` for models that
must arrive whole; `Persistent` only in rare cases (Roblox warns overuse hurts performance).

## Parts and physics

Anchor parts that physics does not need to move. Set `CanCollide`, `CanTouch` and `CanQuery` to
`false` on decoration. Instead of `Touched` on hundreds of parts, run spatial queries
(`GetPartBoundsInBox`, raycasts) on a timer.

## Checklist

- [ ] Effects on the client, from an emitter or a pool; no `Instance.new`/`Clone` per frame or tick
- [ ] Cosmetic loops on `Heartbeat`, camera on the render step; no `RenderStepped`/`Stepped`
- [ ] One connection walks all tagged objects; every connection and instance is in a cleaned Trove
- [ ] No allocation or tree search per frame; less urgent work on a timer
- [ ] Claimed speedup shown in the MicroProfiler, not assumed
