# Starts the daily dev loop. Safe to run any number of times:
#   1. runs setup.ps1 if tools or packages are missing, or wally.lock changed,
#   2. keeps the Rojo Studio plugin at the Rojo version rokit.toml pins,
#   3. runs `rojo serve` unless this project is already being served.
# On Windows, VS Code runs it when the folder opens (.vscode/tasks.json).
# Usage: ./scripts/dev.ps1
Set-Location (Join-Path $PSScriptRoot "..")
$port = 34872
$project = (Get-Content default.project.json -Raw | ConvertFrom-Json).name

if (-not (Get-Command rokit -ErrorAction SilentlyContinue)) {
    Write-Host "Rokit is not installed, so the dev loop can't start. Install it from https://github.com/rojo-rbx/rokit, then reopen the folder."
    exit 0
}

$needSetup = -not (Test-Path Packages) -or -not (Test-Path globalTypes.d.luau) -or
    ((Get-Item wally.lock).LastWriteTime -gt (Get-Item Packages).LastWriteTime)
if (-not $needSetup) {
    rojo --version *> $null
    $needSetup = $LASTEXITCODE -ne 0
}
if ($needSetup) {
    Write-Host "Installing tools and packages (scripts/setup.ps1)..."
    & (Join-Path $PSScriptRoot "setup.ps1")
}

# Studio loads plugins from this folder. The stamp records which Rojo version installed the plugin,
# so the plugin is rewritten only when that version changes (rewriting it reloads it in Studio).
$roblox = Join-Path $env:LOCALAPPDATA "Roblox"
if (Test-Path $roblox) {
    $stamp = Join-Path $roblox "rojo-plugin-version.txt"
    $want = (rojo --version | Out-String).Trim()
    $have = if (Test-Path $stamp) { (Get-Content $stamp -Raw).Trim() } else { "" }
    if (-not (Test-Path (Join-Path $roblox "Plugins\RojoManagedPlugin.rbxm")) -or $have -ne $want) {
        rojo plugin install *> $null
        if ($LASTEXITCODE -eq 0) {
            Set-Content -Path $stamp -Value $want
            Write-Host "Installed the $want Studio plugin. Studio loads it the next time it starts."
        }
    }
}

function Get-RojoInfo {
    try {
        # 127.0.0.1, not localhost: Rojo listens on IPv4 only, and Windows PowerShell tries IPv6 first.
        $response = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri "http://127.0.0.1:$port/api/rojo"
        return [Text.Encoding]::GetEncoding(28591).GetString($response.RawContentStream.ToArray())
    } catch {
        return $null
    }
}
$info = Get-RojoInfo
if ($info -and $info.Contains($project)) {
    Write-Host "Rojo is already serving '$project' on localhost:$port."
    exit 0
}
if ($info) {
    Write-Host "Another Rojo project is serving on port $port, so '$project' was not started. Stop that server, then run: ./scripts/dev.ps1"
    exit 0
}

rojo serve default.project.json --port $port
