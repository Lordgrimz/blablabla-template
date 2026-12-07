# One-time (and after every pull that changes rokit.toml or wally.toml) project setup.
# Usage: ./scripts/setup.ps1   (from PowerShell)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Step {
    & $args[0] $args[1..($args.Length - 1)]
    if ($LASTEXITCODE -ne 0) { throw "Failed: $($args -join ' ')" }
}

Invoke-Step rokit install # rojo, wally, selene, stylua, luau-lsp, wally-package-types
Invoke-Step wally install                    # Packages/, ServerPackages/, DevPackages/ from wally.lock
Invoke-Step rojo sourcemap test.project.json -o sourcemap.json  # superset tree: src, specs, tests, every package folder

# Re-export package types so luau-lsp sees them through Wally's thunk files.
foreach ($dir in "Packages", "ServerPackages", "DevPackages") {
    if (Test-Path $dir) {
        Invoke-Step wally-package-types --sourcemap sourcemap.json "$dir/"
    }
}

# Roblox API types for luau-lsp analyze, at game-script permissions ("None", the same level
# as robloxSecurityLevel in .vscode/settings.json), from the luau-lsp version in rokit.toml.
$lspVersion = (Select-String -Path rokit.toml -Pattern '^luau-lsp = ".*@(.*)"$').Matches[0].Groups[1].Value
Invoke-WebRequest -UseBasicParsing -OutFile globalTypes.d.luau -Uri "https://raw.githubusercontent.com/JohnnyMorganz/luau-lsp/$lspVersion/scripts/globalTypes.None.d.luau"

Write-Host "Setup done. scripts/dev.ps1 starts rojo serve (VS Code runs it when the folder opens)."
