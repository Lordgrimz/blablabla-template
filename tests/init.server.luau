--!strict
-- Test runner (test.project.json only). Runs every *.spec module under
-- ReplicatedStorage.Shared with Jest-Lua and prints the results.
-- Studio note: Jest-Lua needs debug.loadmodule, which Studio only allows with
-- the FFlagEnableLoadModule fast flag set to true (see the jest-lua docs).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Jest = require(ReplicatedStorage.DevPackages.Jest)

local root = ReplicatedStorage.Shared

local status, result = Jest.runCLI(root, {
	verbose = false,
	ci = false,
}, { root }):awaitStatus()

if status == "Rejected" then
	error(`[Tests] Jest failed to run:\n{result}`, 0)
end

local failed = result.results.numFailedTestSuites + result.results.numFailedTests
if failed > 0 then
	error(`[Tests] {result.results.numFailedTests} test(s) failed`, 0)
end
print(`[Tests] All {result.results.numPassedTests} test(s) passed`)
