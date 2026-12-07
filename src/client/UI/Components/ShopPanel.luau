--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local React = require(ReplicatedStorage.Packages.React)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Shop = require(ReplicatedStorage.Shared.Shop)
local Types = require(ReplicatedStorage.Shared.Types)

local e = React.createElement

local FAILURE_TEXT: { [Types.PurchaseFailure]: string } = {
	RateLimited = "Slow down a little.",
	InvalidItem = "That item doesn't exist.",
	AlreadyOwned = "You already own that.",
	NotEnoughCoins = "Not enough coins.",
	DataNotLoaded = "Your data is still loading.",
}

type Props = {
	layoutOrder: number,
}

local function ShopPanel(props: Props)
	local message, setMessage = React.useState("")
	local pending, setPending = React.useState(false)

	local function buy(item: Shop.Item)
		if pending then
			return
		end
		setPending(true)
		-- InvokeServer yields until the server answers. Run it in its own thread
		-- so rendering and input never wait on the network.
		task.spawn(function()
			local ok, result = pcall(function(): Types.PurchaseResult
				return Remotes.getFunction("PurchaseItem"):InvokeServer(item.id)
			end)
			if not ok then
				setMessage("Purchase failed. Try again.")
			elseif result.ok then
				setMessage(`Bought {item.name}!`)
			else
				setMessage(FAILURE_TEXT[result.reason] or "Purchase failed.")
			end
			setPending(false)
		end)
	end

	local children: { [string]: any } = {
		Corner = e("UICorner", { CornerRadius = UDim.new(0, 8) }),
		Padding = e("UIPadding", {
			PaddingTop = UDim.new(0, 8),
			PaddingBottom = UDim.new(0, 8),
			PaddingLeft = UDim.new(0, 8),
			PaddingRight = UDim.new(0, 8),
		}),
		Layout = e("UIListLayout", {
			Padding = UDim.new(0, 6),
			SortOrder = Enum.SortOrder.LayoutOrder,
		}),
		Message = e("TextLabel", {
			LayoutOrder = #Shop.items + 1,
			Size = UDim2.new(1, 0, 0, 24),
			BackgroundTransparency = 1,
			TextColor3 = Color3.fromRGB(220, 220, 220),
			Font = Enum.Font.Gotham,
			TextSize = 14,
			Text = message,
		}),
	}

	for index, item in Shop.items do
		children[item.id] = e("TextButton", {
			LayoutOrder = index,
			Size = UDim2.new(1, 0, 0, 36),
			BackgroundColor3 = Color3.fromRGB(60, 110, 220),
			AutoButtonColor = not pending,
			TextColor3 = Color3.new(1, 1, 1),
			Font = Enum.Font.GothamMedium,
			TextSize = 16,
			Text = `{item.name}  ({item.price} coins)`,
			[React.Event.Activated] = function()
				buy(item)
			end,
		}, {
			Corner = e("UICorner", { CornerRadius = UDim.new(0, 6) }),
		})
	end

	return e("Frame", {
		LayoutOrder = props.layoutOrder,
		Size = UDim2.fromScale(1, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundColor3 = Color3.fromRGB(30, 30, 36),
	}, children)
end

return ShopPanel
