---
name: react-lua-ui
description: Anything a player sees on screen, written in React-Lua (jsdotlua/react + react-roblox) - components, labels and messages, buttons, panels, HUD and menus; how it differs from React JS (no JSX, no DOM, props are Instance properties, React.Event/React.Change keys, useState returns two values, bindings for animation), mounting with ReactRoblox.createRoot from UIController, and showing server state such as coins or inventory from attributes. Use whenever you add or change a component, label, message, button, panel, HUD or menu, edit any file in src/client/UI or src/client/Hooks (even a one-line text, color or layout change), show server state to the player, or port a React web component to Roblox. Not for server-only changes that nothing on screen shows.
---

# React-Lua UI

Sources: React-Lua docs (jsdotlua/react-lua: "Deviations from React JS", API reference for
`React` and `ReactRoblox`).

React-Lua is a port of React 17. Components, hooks, reconciliation and keys work like React
JS. The host is not the DOM: every element is a Roblox Instance (`Frame`, `TextLabel`,
`TextButton`, `ImageLabel`, `UIListLayout`...). Packages: `ReplicatedStorage.Packages.React`
and `ReplicatedStorage.Packages.ReactRoblox`.

## Differences from React JS

| React JS | React-Lua |
|---|---|
| JSX `<div className="x">` | `React.createElement("Frame", { ... }, children)` |
| CSS, `style`, `className` | Instance properties: `Size`, `Position`, `BackgroundColor3`, `Text` |
| `onClick={fn}` | `[React.Event.Activated] = function(rbx) end` |
| `onChange` on input | `[React.Change.Text] = function(rbx) local text = rbx.Text end` |
| `const [v, setV] = useState(0)` | `local v, setV = React.useState(0)` (two values, not an array) |
| `ref.current` is a DOM node | `ref.current` is the Instance |
| flexbox/grid | `UIListLayout`, `UIGridLayout`, `UIPadding`, `UICorner`, `UIStroke` children |
| `px`, `%` | `UDim2.new(scaleX, offsetX, scaleY, offsetY)` or `UDim2.fromScale` / `fromOffset` |
| `key` prop | table keys of the children table, or the `key` prop |
| `ReactDOM.createRoot(el)` | `ReactRoblox.createRoot(screenGui)` |

- Event callbacks receive the Instance first, then the event's arguments.
- No `defaultProps` or `propTypes` on function components; default inside the function.
- Error boundaries are only partly supported. Do not rely on them to catch render errors.
- `React.Tag` applies CollectionService tags: `[React.Tag] = "Shop"`.

## A component

```lua
--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local React = require(ReplicatedStorage.Packages.React)

type Props = { label: string, onBuy: () -> () }

local function BuyButton(props: Props)
	local hovered, setHovered = React.useState(false)
	return React.createElement("TextButton", {
		Size = UDim2.fromOffset(160, 40),
		Text = props.label,
		BackgroundColor3 = if hovered then Color3.fromRGB(80, 160, 80) else Color3.fromRGB(60, 120, 60),
		[React.Event.Activated] = function()
			props.onBuy()
		end,
		[React.Event.MouseEnter] = function()
			setHovered(true)
		end,
		[React.Event.MouseLeave] = function()
			setHovered(false)
		end,
	}, {
		Corner = React.createElement("UICorner", { CornerRadius = UDim.new(0, 8) }),
	})
end

return BuyButton
```

Children are a table keyed by name; the key becomes the Instance `Name`. Use
`Activated` (works for mouse, touch and gamepad), not `MouseButton1Click`.

## Mounting

`UIController` (in `Start`, since it waits for `PlayerGui`) mounts once:

```lua
local screenGui = Instance.new("ScreenGui")
screenGui.Name = "App"
screenGui.ResetOnSpawn = false   -- otherwise Roblox wipes it on every respawn
screenGui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

local root = ReactRoblox.createRoot(screenGui)
root:render(React.createElement(App))
```

New screens are components inside `App` (`src/client/UI/App.luau`), not new roots. Only
`UIController` creates roots. To tear down: `root:unmount()`.

## Server state in the UI

The server writes replicated state as attributes (`player:SetAttribute("Coins", n)`). Read it
with the existing hook `src/client/Hooks/useAttribute.luau`:

```lua
local coins = useAttribute(Players.LocalPlayer, "Coins")
```

It subscribes with `GetAttributeChangedSignal` and disconnects in the effect cleanup. Follow the
same pattern for any new hook that listens to a signal.

Actions go to the server through a remote (via a controller or a small module), never by
changing local state and assuming success. Show the server's answer.

## Bindings for animation

`setState` re-renders. For values that change every frame (progress bars, tweens, drag),
use a binding: it updates the Instance property without re-rendering.

```lua
local progress, setProgress = React.useBinding(0)
-- in an effect: RunService.RenderStepped / a tween loop calls setProgress(alpha)
return React.createElement("Frame", {
	Size = progress:map(function(alpha: number)
		return UDim2.fromScale(alpha, 1)
	end),
})
```

`React.joinBindings({ a, b })` combines bindings. Do not call `binding:getValue()` during render.

## Hooks rules

Same as React JS: call hooks at the top level of a component, never in loops or `if`.
Every `useEffect` that connects a signal returns a function that disconnects it.
If a dependency array changes length, React-Lua always re-renders.

## Checklist

- [ ] `React.createElement` only; Instance class names and properties spelled exactly
- [ ] `React.Event.Activated` for buttons; `React.Change.X` for property changes
- [ ] `useState` destructured as two values
- [ ] Every effect that connects a signal disconnects it in its cleanup
- [ ] Per-frame values use bindings, not state
- [ ] Mounted only by `UIController`; `ScreenGui` has `ResetOnSpawn = false`
- [ ] UI reads server truth (attributes, remote results); it never decides prices or coins
