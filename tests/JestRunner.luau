--!strict
-- The one Jest-Lua runner (test.project.json only). The TestRunner script calls it
-- when you press Run in Studio; scripts/test-cloud.py calls it from an Open Cloud
-- Luau execution task, where scripts in the place do not start on their own.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local Jest = require(ReplicatedStorage.DevPackages.Jest)

-- Each root has a jest.config module. Server-only modules keep their specs in
-- src/server, because clients download everything in ReplicatedStorage.Shared.
local ROOTS: { Instance } = {
	ReplicatedStorage.Shared,
	ServerScriptService.Server,
}

export type Summary = {
	ok: boolean,
	passed: number,
	failed: number,
	failedSuites: number,
	total: number,
	message: string,
}

local JestRunner = {}

-- Runs every *.spec module under ROOTS and returns the counts, with a "[Tests]"
-- summary line for the caller to print. ok is true only when at least one test
-- ran and none failed.
function JestRunner.run(): Summary
	local status, result = Jest.runCLI(ROOTS[1], {
		verbose = false,
		ci = false,
	}, ROOTS):awaitStatus()

	local summary: Summary
	if status ~= "Resolved" then
		summary = {
			ok = false,
			passed = 0,
			failed = 0,
			failedSuites = 0,
			total = 0,
			message = `[Tests] Jest failed to run:\n{result}`,
		}
	else
		local results = result.results
		local failed = results.numFailedTests
		local failedSuites = results.numFailedTestSuites
		local total = results.numTotalTests
		local ok = failed == 0 and failedSuites == 0 and total > 0
		summary = {
			ok = ok,
			passed = results.numPassedTests,
			failed = failed,
			failedSuites = failedSuites,
			total = total,
			message = if ok
				then `[Tests] All {results.numPassedTests} test(s) passed`
				elseif total == 0 then "[Tests] No tests ran: check the roots and jest.config files"
				else `[Tests] {failed} test(s) failed in {failedSuites} suite(s)`,
		}
	end

	return summary
end

return JestRunner
