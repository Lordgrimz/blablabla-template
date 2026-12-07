#!/usr/bin/env bash
# Starts the daily dev loop. Safe to run any number of times:
#   1. runs setup.sh if tools or packages are missing, or wally.lock changed,
#   2. keeps the Rojo Studio plugin at the Rojo version rokit.toml pins,
#   3. runs `rojo serve` unless this project is already being served.
# VS Code runs it when the folder opens (.vscode/tasks.json); Claude Code runs it when a
# session starts (SessionStart hook in .claude/settings.json).
# Usage: bash scripts/dev.sh               serve in the foreground
#        bash scripts/dev.sh --background  serve detached, logging to rojo-serve.log
set -uo pipefail
cd "$(dirname "$0")/.."

background=0
[ "${1:-}" = "--background" ] && background=1
port=34872
project="$(sed -n 's/^[[:space:]]*"name":[[:space:]]*"\([^"]*\)".*/\1/p' default.project.json | head -1)"

if ! command -v rokit >/dev/null 2>&1; then
	echo "Rokit is not installed, so the dev loop can't start. Install it from https://github.com/rojo-rbx/rokit, then reopen the folder."
	exit 0
fi

if [ ! -d Packages ] || [ ! -f globalTypes.d.luau ] || [ wally.lock -nt Packages ] || ! rojo --version >/dev/null 2>&1; then
	echo "Installing tools and packages (scripts/setup.sh)..."
	if ! bash scripts/setup.sh </dev/null; then
		echo "Setup failed. Run 'bash scripts/setup.sh' once in a terminal: Rokit may need you to trust the tools."
		exit 0
	fi
fi

# Studio loads plugins from this folder. The stamp records which Rojo version installed the plugin,
# so the plugin is rewritten only when that version changes (rewriting it reloads it in Studio).
case "$(uname -s)" in
MINGW* | MSYS* | CYGWIN*) plugins="${LOCALAPPDATA:-}/Roblox/Plugins" ;;
Darwin) plugins="$HOME/Documents/Roblox/Plugins" ;;
*) plugins="" ;;
esac
if [ -n "$plugins" ] && [ -d "$(dirname "$plugins")" ]; then
	stamp="$(dirname "$plugins")/rojo-plugin-version.txt"
	want="$(rojo --version)"
	if [ ! -f "$plugins/RojoManagedPlugin.rbxm" ] || [ "$(cat "$stamp" 2>/dev/null)" != "$want" ]; then
		rojo plugin install >/dev/null 2>&1 && echo "$want" >"$stamp" &&
			echo "Installed the $want Studio plugin. Studio loads it the next time it starts."
	fi
fi

# 127.0.0.1, not localhost: Rojo listens on IPv4 only. Rojo answers in MessagePack (binary):
# LC_ALL=C makes tr and grep read it as bytes. Under a UTF-8 locale, macOS's tr and grep
# stop with "Illegal byte sequence", so a running server looked like no server at all.
rojo_info() { curl -s --max-time 2 "http://127.0.0.1:$port/api/rojo" 2>/dev/null | LC_ALL=C tr -d '\0'; }
serves_project() { LC_ALL=C grep -a -q -- "$project"; }
info="$(rojo_info)"
if printf '%s' "$info" | serves_project; then
	echo "Rojo is already serving '$project' on localhost:$port."
	exit 0
fi
if [ -n "$info" ]; then
	echo "Another Rojo project is serving on port $port, so '$project' was not started. Stop that server, then run: bash scripts/dev.sh"
	exit 0
fi

if [ "$background" = 0 ]; then
	exec rojo serve default.project.json --port "$port"
fi
nohup rojo serve default.project.json --port "$port" >rojo-serve.log 2>&1 </dev/null &
for _ in $(seq 20); do
	rojo_info | serves_project && break
	sleep 0.5
done
if rojo_info | serves_project; then
	echo "Started rojo serve for '$project' on localhost:$port (log: rojo-serve.log)."
else
	echo "rojo serve did not start. See rojo-serve.log."
fi
