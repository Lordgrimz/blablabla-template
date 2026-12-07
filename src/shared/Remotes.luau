--!strict
-- The single list of remotes. A RemoteFunction is request/response, like an
-- HTTP call from client to server; a RemoteEvent is a one-way message.
-- To add one: extend FunctionName and FUNCTION_NAMES.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

export type FunctionName = "PurchaseItem"

local FUNCTION_NAMES: { FunctionName } = { "PurchaseItem" }
local FOLDER_NAME = "Remotes"

local Remotes = {}

-- Server only. Runs once at startup, before any service.
function Remotes.createAll()
	assert(RunService:IsServer(), "Remotes.createAll() must run on the server")

	local folder = Instance.new("Folder")
	folder.Name = FOLDER_NAME
	for _, name in FUNCTION_NAMES do
		local remote = Instance.new("RemoteFunction")
		remote.Name = name
		remote.Parent = folder
	end
	-- Parent last, so a client never sees a half-filled folder.
	folder.Parent = ReplicatedStorage
end

-- Works on both sides. On the client it yields until the server has created the remote.
function Remotes.getFunction(name: FunctionName): RemoteFunction
	local folder = ReplicatedStorage:WaitForChild(FOLDER_NAME)
	return folder:WaitForChild(name) :: RemoteFunction
end

return Remotes
