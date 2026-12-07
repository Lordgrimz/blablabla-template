--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local CoinDisplay = require(script.Parent.Components.CoinDisplay)
local React = require(ReplicatedStorage.Packages.React)
local ShopPanel = require(script.Parent.Components.ShopPanel)

local e = React.createElement

local function App()
	return e("Frame", {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 16, 0.5, 0),
		Size = UDim2.fromOffset(240, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundTransparency = 1,
	}, {
		Layout = e("UIListLayout", {
			Padding = UDim.new(0, 8),
			SortOrder = Enum.SortOrder.LayoutOrder,
		}),
		Coins = e(CoinDisplay, { layoutOrder = 1 }),
		Shop = e(ShopPanel, { layoutOrder = 2 }),
	})
end

return App
