--!strict
-- Jest-Lua looks for a ModuleScript named "jest.config" in each root it runs.
-- Specs for server-only modules live here, next to the module they test.
return {
	testMatch = { "**/*.spec" },
}
