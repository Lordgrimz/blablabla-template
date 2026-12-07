--!strict
-- Spins every coin pickup tagged "Spinner" and leaves a little sparkle behind it.

local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local SPIN_DEGREES_PER_FRAME = 3

local SpinnerService = {}

function SpinnerService:Start()
	RunService.Heartbeat:Connect(function()
		for _, instance in Workspace:GetDescendants() do
			if CollectionService:HasTag(instance, "Spinner") and instance:IsA("BasePart") then
				instance.CFrame = instance.CFrame * CFrame.Angles(0, math.rad(SPIN_DEGREES_PER_FRAME), 0)

				local sparkle = Instance.new("Part")
				sparkle.Name = "Sparkle"
				sparkle.Size = Vector3.new(0.2, 0.2, 0.2)
				sparkle.Anchored = true
				sparkle.CanCollide = false
				sparkle.Material = Enum.Material.Neon
				sparkle.CFrame = instance.CFrame
				sparkle.Parent = Workspace
			end
		end
	end)
end

return SpinnerService
