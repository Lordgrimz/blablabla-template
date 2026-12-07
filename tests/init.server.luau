--!strict
-- Test runner script (test.project.json only). Runs when you press Run in Studio.
-- The runner itself is JestRunner, which scripts/test-cloud.py also calls.
-- Studio note: Jest-Lua needs debug.loadmodule, which Studio only allows with
-- the FFlagEnableLoadModule fast flag set to true (see the jest-lua docs).

local JestRunner = require(script.JestRunner)

local summary = JestRunner.run()
if not summary.ok then
	error(summary.message, 0)
end
print(summary.message)
