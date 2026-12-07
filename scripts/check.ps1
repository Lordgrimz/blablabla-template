# Runs the same checks as CI: format, lint, type check.
# Usage: ./scripts/check.ps1          check only, like CI
#        ./scripts/check.ps1 -Fix     format the code first, then check
param([switch]$Fix)
Set-Location (Join-Path $PSScriptRoot "..")

$failed = @()
function Invoke-Check {
    param([string]$Name, [scriptblock]$Command)
    & $Command
    if ($LASTEXITCODE -ne 0) { $script:failed += $Name }
}

if ($Fix) { Invoke-Check "stylua (format)" { stylua src tests } }
Invoke-Check "stylua --check" { stylua --check src tests }
Invoke-Check "selene" { selene src tests }
Invoke-Check "rojo sourcemap" { rojo sourcemap test.project.json -o sourcemap.json }
Invoke-Check "luau-lsp analyze" {
    luau-lsp analyze --platform=roblox --sourcemap=sourcemap.json `
        --definitions=@roblox=globalTypes.d.luau --settings=.vscode/settings.json --base-luaurc=.luaurc `
        --ignore="Packages/**" --ignore="ServerPackages/**" --ignore="DevPackages/**" --ignore="**/_Index/**" src tests
}

if ($failed.Count -eq 0) {
    Write-Host "All checks passed (format, lint, type check)."
    exit 0
}
Write-Host "These checks failed: $($failed -join ', '). CI runs the same checks, so fix them before you push."
exit 1
