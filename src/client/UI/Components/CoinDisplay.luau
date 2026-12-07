--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local React = require(ReplicatedStorage.Packages.React)
local useAttribute = require(script.Parent.Parent.Parent.Hooks.useAttribute)

local e = React.createElement

type Props = {
	layoutOrder: number,
}

local function CoinDisplay(props: Props)
	-- The server sets this attribute on our Player; it is nil until data loads.
	local coins: number? = useAttribute(Players.LocalPlayer, "Coins")

	return e("TextLabel", {
		LayoutOrder = props.layoutOrder,
		Size = UDim2.new(1, 0, 0, 40),
		BackgroundColor3 = Color3.fromRGB(30, 30, 36),
		TextColor3 = Color3.fromRGB(255, 215, 90),
		Font = Enum.Font.GothamBold,
		TextSize = 20,
		Text = if coins then `Coins: {coins}` else "Loading...",
	}, {
		Corner = e("UICorner", { CornerRadius = UDim.new(0, 8) }),
	})
end

return CoinDisplay
