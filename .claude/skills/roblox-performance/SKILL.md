---
name: roblox-performance
description: Concrete performance rules for Roblox games - what replicates and what it costs, StreamingEnabled, keeping per-frame code allocation-free, doing visual effects on the client and state on the server, and finding hot spots with the MicroProfiler. Use when you write code that runs every frame (Heartbeat, RenderStepped, loops), spawns many parts or effects, sends frequent remote traffic, or when the user reports lag, low FPS, high ping or memory growth.
---

# Roblox performance

Sources: Roblox Creator Docs ("MicroProfiler", "Remote events and callbacks", `RemoteEvent`
reference, "Instance streaming").

Measure first. Do not optimize code that is not in a profile.

## Replication: what crosses the network

The server replicates to every client: new instances under replicated containers
(`Workspace`, `ReplicatedStorage`), property changes on them, attribute changes, and every
`FireClient`/`FireAllClients` payload. Each one costs bandwidth for every player.

- Change a replicated property only when the value really changes. Setting the same
  `Position` every frame on the server floods every client.
- Batch: one remote call with a list beats 50 calls with one item.
- Send ids and small numbers, not whole tables of derived data.
- `UnreliableRemoteEvent` for frequent cosmetic updates that can be dropped (keep payloads
  under about 1,000 bytes). Use `RemoteEvent` for anything that must arrive.
- Roblox throttles client-to-server events at roughly 500 per second per client, shared
  across all remotes of that type. A client firing every frame is a design problem.
- Server-only data goes in `ServerStorage`/`ServerScriptService`; it never replicates.

## Server state, client visuals

The server owns state: health, coins, positions of gameplay objects, timers.
The client owns presentation: particles, tweens, camera effects, UI animation, sounds that only
one player hears, cosmetic debris.

```lua
-- Server: replicate a fact, cheaply
door:SetAttribute("Open", true)

-- Client: animate it locally
door:GetAttributeChangedSignal("Open"):Connect(function()
	TweenService:Create(door, TweenInfo.new(0.3), { CFrame = openCFrame }):Play()
end)
```

Tweening on the server replicates every step to every player. Tween on the client.

## StreamingEnabled

`Workspace.StreamingEnabled` sends only the nearby part of the world to each client. It is on
by default for new places. With it on, a client cannot assume a part in `Workspace` exists:

- Use `WaitForChild` (with a timeout where it might never stream in), or react to
  `CollectionService:GetInstanceAddedSignal(tag)` / `GetInstanceRemovedSignal(tag)`.
- Keep things the client must always have (UI assets, shared modules) in `ReplicatedStorage`.
- Set `Model.ModelStreamingMode` to `Atomic` for models that must arrive whole, `Persistent` only when needed.

## Per-frame code

Code on `RunService.Heartbeat` (every frame, both sides), `RenderStepped` / `PreRender`
(client, before render) runs 60+ times a second.

- No allocations in the hot path: no new tables, closures or strings per frame. Reuse.
- No `FindFirstChild` chains or `GetDescendants` per frame. Cache references once.
- No `Instance.new` per frame. Pool objects (create once, toggle `Parent` or `Transparency`).
- Use the `dt` argument for movement, not a fixed step.
- If it does not need every frame, use a timer: `task.wait(0.2)` in a loop or accumulate `dt`.
- Connect the loop in a Trove so it stops when its owner goes away.

```lua
local accumulated = 0
trove:Connect(RunService.Heartbeat, function(dt: number)
	accumulated += dt
	if accumulated < 0.25 then
		return
	end
	accumulated = 0
	updateNearbyTargets()   -- 4 times a second, not 60
end)
```

## Parts and physics

- Anchor static parts (`Anchored = true`). Unanchored parts cost physics simulation.
- Set `CanCollide`, `CanTouch`, `CanQuery` to `false` on decoration that needs none of them.
- Fewer, larger parts beat many small ones. Avoid `Touched` on hundreds of parts; use spatial
  queries (`workspace:GetPartBoundsInBox`, raycasts) on a timer instead.

## Memory leaks

Most leaks are connections that outlive their owner, and tables keyed by `Player` that are
never cleared. Clean Troves and remove per-player entries on `Players.PlayerRemoving`.
Destroyed instances still referenced from a Lua table stay in memory.

## MicroProfiler basics

1. In Studio or the client, press `Ctrl+F6` (`Cmd+F6` on macOS) to open the MicroProfiler.
2. When you see a spike, press `Ctrl+P` (or Pause) to freeze the capture and inspect that frame.
3. Label your own code to find it on the timeline:

```lua
debug.profilebegin("ShopService.purchase")
-- work
debug.profileend()
```

Also useful: the Developer Console (`F9`) for server and client memory, network and script
errors in a live server.

## Checklist

- [ ] Server changes replicated state only when it changes; tweens and effects run on the client
- [ ] Frequent remote traffic batched, rate-limited, or moved to attributes
- [ ] No allocation, `Instance.new` or tree search inside per-frame callbacks
- [ ] Work that can run less often runs on a timer
- [ ] Code handles streamed-out instances when StreamingEnabled is on
- [ ] Static parts anchored; per-player tables cleared on leave
- [ ] Claimed speedup shown in the MicroProfiler, not assumed
