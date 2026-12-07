--!strict
-- The tiny module loader used by both entry scripts (no framework).
-- Requires every ModuleScript in a folder, calls :Init() on each in turn, then
-- :Start() on each in its own thread. Init is for setup that must not yield;
-- Start is where connections and long-running work begin. When Start runs,
-- every module has finished Init, so modules can call each other.

type Module = {
	Init: ((self: Module) -> ...any)?,
	Start: ((self: Module) -> ...any)?,
}

type Entry = {
	name: string,
	module: Module,
}

local Loader = {}

function Loader.run(folder: Instance)
	local entries: { Entry } = {}
	for _, child in folder:GetChildren() do
		if child:IsA("ModuleScript") then
			-- A dynamic require can't be typed statically, hence the cast.
			local ok, result = xpcall(require :: any, debug.traceback, child)
			if not ok then
				error(`[Loader] require({child:GetFullName()}) failed:\n{result}`, 0)
			end
			table.insert(entries, { name = child.Name, module = result })
		end
	end
	table.sort(entries, function(a, b)
		return a.name < b.name
	end)

	for _, entry in entries do
		local init = entry.module.Init
		if init then
			local ok, err = xpcall(init, debug.traceback, entry.module)
			if not ok then
				error(`[Loader] {entry.name}:Init() failed:\n{err}`, 0)
			end
		end
	end

	for _, entry in entries do
		local start = entry.module.Start
		if start then
			task.spawn(function()
				local ok, err = xpcall(start, debug.traceback, entry.module)
				if not ok then
					error(`[Loader] {entry.name}:Start() failed:\n{err}`, 0)
				end
			end)
		end
	end
end

return Loader
