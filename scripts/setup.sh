#!/usr/bin/env bash
# One-time (and after every pull that changes rokit.toml or wally.toml) project setup.
# Usage: ./scripts/setup.sh   (from Git Bash, macOS, Linux or CI)
set -euo pipefail
cd "$(dirname "$0")/.."

rokit install # rojo, wally, selene, stylua, luau-lsp, wally-package-types
wally install                    # Packages/, ServerPackages/, DevPackages/ from wally.lock
rojo sourcemap test.project.json -o sourcemap.json  # superset tree: src, specs, tests, every package folder

# Re-export package types so luau-lsp sees them through Wally's thunk files.
for dir in Packages ServerPackages DevPackages; do
  if [ -d "$dir" ]; then
    wally-package-types --sourcemap sourcemap.json "$dir/"
  fi
done

# Roblox API types for luau-lsp analyze, at game-script permissions ("None", the same level
# as robloxSecurityLevel in .vscode/settings.json), from the luau-lsp version in rokit.toml.
lsp_version="$(sed -n 's/^luau-lsp = ".*@\(.*\)"$/\1/p' rokit.toml)"
curl -fsSL -o globalTypes.d.luau "https://raw.githubusercontent.com/JohnnyMorganz/luau-lsp/$lsp_version/scripts/globalTypes.None.d.luau"

echo "Setup done. scripts/dev.sh starts rojo serve (VS Code runs it when the folder opens)."
