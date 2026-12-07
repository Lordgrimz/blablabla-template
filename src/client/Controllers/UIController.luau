--!strict
-- Mounts the React app. A ScreenGui in PlayerGui is the on-screen layer that
-- React renders into, much like the <div id="root"> of a web app.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local App = require(script.Parent.Parent.UI.App)
local React = require(ReplicatedStorage.Packages.React)
local ReactRoblox = require(ReplicatedStorage.Packages.ReactRoblox)

local UIController = {}

function UIController:Start()
	local screenGui = Instance.new("ScreenGui")
	screenGui.Name = "App"
	-- By default PlayerGui is wiped on respawn; keep the UI alive across deaths.
	screenGui.ResetOnSpawn = false
	screenGui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	screenGui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

	local root = ReactRoblox.createRoot(screenGui)
	root:render(React.createElement(App))
end

return UIController
