--!strict
-- Server entry point (a Script in ServerScriptService). Creates the remotes,
-- then loads every service in ./Services.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Loader = require(ReplicatedStorage.Shared.Loader)
local Remotes = require(ReplicatedStorage.Shared.Remotes)

Remotes.createAll()
Loader.run(script.Services)
