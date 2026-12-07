--!strict
-- Client entry point (a LocalScript in StarterPlayerScripts). Loads every
-- controller in ./Controllers.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Loader = require(ReplicatedStorage.Shared.Loader)

Loader.run(script.Controllers)
