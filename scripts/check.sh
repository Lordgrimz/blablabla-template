#!/usr/bin/env bash
# Runs the same checks as CI: format, lint, type check.
# Usage: bash scripts/check.sh               check only, like CI
#        bash scripts/check.sh --fix         format the code first, then check
#        bash scripts/check.sh --fix --hook  Claude Code Stop hook (see .claude/settings.json)
set -uo pipefail
cd "$(dirname "$0")/.."

fix=0
hook=0
for arg in "$@"; do
	case "$arg" in
	--fix) fix=1 ;;
	--hook) hook=1 ;;
	*)
		echo "unknown option: $arg" >&2
		exit 64
		;;
	esac
done

if [ "$hook" = 1 ]; then
	input="$(cat)"
	# The agent already saw the failures once in this stop; let it stop instead of looping.
	case "$input" in *'"stop_hook_active":true'* | *'"stop_hook_active": true'*) exit 0 ;; esac
	# Nothing to check if no Luau code changed.
	[ -z "$(git status --porcelain -- src tests 2>/dev/null)" ] && exit 0
fi

log="$(mktemp)"
out="$(mktemp)"
trap 'rm -f "$log" "$out"' EXIT
failed=()
# Keeps the output of failing checks only, without luau-lsp's log lines or repeated lines.
run() {
	local name="$1"
	shift
	if ! "$@" >"$out" 2>&1; then
		failed+=("$name")
		echo "--- $name" >>"$log"
		awk '!/^\[(INFO|WARN)\]/ && !seen[$0]++' "$out" >>"$log"
	fi
}

[ "$fix" = 1 ] && run "stylua (format)" stylua src tests
run "stylua --check" stylua --check src tests
run "selene" selene src tests
run "rojo sourcemap" rojo sourcemap test.project.json -o sourcemap.json
run "luau-lsp analyze" luau-lsp analyze --platform=roblox --sourcemap=sourcemap.json \
	--definitions=@roblox=globalTypes.d.luau --settings=.vscode/settings.json --base-luaurc=.luaurc \
	--ignore="Packages/**" --ignore="ServerPackages/**" --ignore="DevPackages/**" --ignore="**/_Index/**" src tests

if [ ${#failed[@]} -eq 0 ]; then
	echo "All checks passed (format, lint, type check)."
	exit 0
fi

report() {
	local IFS=,
	echo "These checks failed: ${failed[*]}. CI runs the same checks, so fix them before you finish."
	head -80 "$log"
}
if [ "$hook" = 1 ]; then
	report >&2
	exit 2 # tells Claude Code to keep working and shows it this output
fi
report
exit 1
