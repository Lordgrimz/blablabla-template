--!strict
-- React hook: the current value of an Instance attribute, re-rendering when it changes.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local React = require(ReplicatedStorage.Packages.React)

local function useAttribute(instance: Instance, name: string): any
	local value, setValue = React.useState(instance:GetAttribute(name))

	React.useEffect(function()
		setValue(instance:GetAttribute(name)) -- In case it changed before we subscribed.
		local connection = instance:GetAttributeChangedSignal(name):Connect(function()
			setValue(instance:GetAttribute(name))
		end)
		return function()
			connection:Disconnect()
		end
	end, { instance, name } :: { any })

	return value
end

return useAttribute
