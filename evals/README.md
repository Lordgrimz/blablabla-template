# Skills A/B eval

Measures whether the 9 skills in `.claude/skills/` make a Claude Code agent write better code in this
repo. Each task runs in a fresh copy of the repo under two conditions, and the results are compared.

| Condition | What the agent gets |
|---|---|
| `skills` | The template as shipped: `AGENTS.md`, `CLAUDE.md`, `.claude/skills/`, the Stop hook. |
| `no-skills` | The same without `.claude/skills/`, without the `CLAUDE.md` bullet that says to load skills, and without the `## Skills` section of `AGENTS.md`. The Stop hook stays. |

`claude plugin eval` is not used because its sandbox drops `CLAUDE.md`, hooks and settings.

## Run it

```sh
python evals/run.py --probe                    # isolation check only (2 haiku runs, about $0.01)
python evals/run.py --list                     # tasks and the skills each one expects
python evals/run.py                            # all tasks x both conditions x 3 trials on sonnet
python evals/run.py --tasks daily-reward,laggy-spinners --trials 1   # a subset
python evals/run.py --regrade evals/results/<run>   # after fixing a task check: re-grade saved diffs, no new agent runs
```

| Flag | Default | Meaning |
|---|---|---|
| `--model` | `sonnet` | model under test |
| `--trials` | 3 | runs per task and condition |
| `--jobs` | 3 | runs in parallel |
| `--tasks`, `--conditions` | all | comma-separated subsets |
| `--budget-per-run` | 3.0 | `--max-budget-usd` for each agent run |
| `--timeout-min` | 20 | per-run wall-clock limit |
| `--source` | `head` | `head` = `git archive HEAD`; `worktree` = tracked plus untracked, non-ignored files of the working tree |
| `--no-judge` | off | skip the LLM judge |
| `--judge-model` | `sonnet` | judge model |
| `--runtime-cmd "<cmd>"` | none | copy the task's `hidden/` files into the snapshot, run the command there (Git Bash), record pass or fail |
| `--keep` | off | keep snapshots for inspection |
| `--runs-dir` | `%LOCALAPPDATA%\Temp\rgt-evals-runs` | where snapshots go |
| `--skip-probe` | off | every task run probes isolation first and stops if it fails; this skips that |

Needs: the `claude` CLI logged in, Git Bash, the Rokit tools on `PATH`, and `Packages/`,
`ServerPackages/`, `DevPackages/` and `globalTypes.d.luau` in the main checkout (run `scripts/setup` once).

Output goes to `evals/results/<timestamp>/` (gitignored): `results.json` (one record per run),
`report.md`, `transcripts/` (stream-json per run, judge output) and `diffs/`.

## What one run does

1. **Snapshot.** Exports the repo (never `evals/`), copies in the gitignored packages and API types,
   removes the SessionStart hook (it starts `rojo serve`), applies the condition, copies the task's
   `fixtures/` and `setup_replace` edits, then `git init` and commits, so the agent's work is the diff.
2. **Agent.** `claude -p` in the snapshot with the task prompt on stdin, `--output-format stream-json
   --verbose --include-hook-events --permission-mode bypassPermissions --max-budget-usd <n>` plus the
   isolation flags below.
3. **Grade.**
   - `bash scripts/check.sh` (format, lint, typecheck) on the final state.
   - Task checks on the diff (see the task format below).
   - Hard rules from `AGENTS.md` on added `.luau` lines: no `InvokeClient`, no bare `wait(`/`spawn(`/`delay(`,
     new files start with `--!strict`; new `:: any` casts are counted.
   - Skill triggering from the transcript: a `Skill` tool call, or a read of `.claude/skills/<name>/SKILL.md`.
     Compared with the task's `expected_skills` as hits, misses and unexpected loads.
   - Blind judge: one `claude -p --model sonnet` with no tools, in an empty directory, given the prompt,
     the rubric, `AGENTS.md`'s hard rules, the agent's final message and the diff. Never the condition.
     Returns a score from 0 to 10 and a list of violations.
4. **Pass** = check.sh passes, every task check passes, no hard-rule violation and no timeout.
   The judge score is recorded separately.

`report.md` shows, per task and condition, the pass rate, mean judge score, skill hit rate, and mean
cost and time, then the lift (skills minus no-skills) with n. It makes no significance claims.

## Isolation

The agent under test must not see the user's own Claude Code setup. The probe (`--probe`, and
automatically before every task run) proves it:

| Leak | Blocked by |
|---|---|
| user settings, user skills (`~/.claude/skills`), installed plugins | `--setting-sources project` |
| user and claude.ai MCP servers (Gmail, Calendar...) | `--strict-mcp-config` with no `--mcp-config` |
| `~/.claude/CLAUDE.md` (not covered by `--setting-sources`) | `--settings` file with `claudeMdExcludes` = that path |
| auto-memory | same file, `autoMemoryEnabled: false` |
| this session's variables (`CLAUDECODE`, `CLAUDE_CODE_*`, ...) | removed from the child environment |
| messaging other local sessions, push notifications, remote triggers | `--disallowedTools` (same in both conditions) |
| session history clutter | `--no-session-persistence` |

The probe runs haiku once per condition and passes when:

- the debug log reports exactly 9 skills from skill directories (`skills`) or 0 (`no-skills`),
  and 0 plugin skills; the init event lists all 8 repo skills (`skills`) or none (`no-skills`);
- only `@builtin` plugins load, no MCP server connects, no `mcp__` tool exists;
- the agent reports the repo's `CLAUDE.md` and `AGENTS.md` (with `## Hard rules`) and no global
  `CLAUDE.md` text; `## Skills` appears only in the `skills` condition.

Claude Code's bundled skills (`code-review`, `simplify`, `deep-research`...) stay in both conditions.

**Snapshots must not live in a Claude session scratchpad** (`.../claude/<project>/<session>/scratchpad/`):
Claude Code refuses to load a `CLAUDE.md` there, so the repo's `CLAUDE.md` and `AGENTS.md` would vanish
from both conditions. `run.py` refuses such a `--runs-dir`.

## Task format

`evals/tasks/<id>/task.json`:

```json
{
	"prompt": "what a user would type; no skill names, no hints",
	"expected_skills": ["remote-security", "player-data", "luau-style"],
	"setup_replace": [{ "path": "CONTRIBUTING.md", "old": "...", "new": "..." }],
	"checks": [
		{ "type": "match", "glob": "src/server/**", "in": "added", "pattern": "RateLimiter\\.new", "desc": "..." }
	],
	"rubric": ["3-6 bullets describing a correct, safe solution, in the repo's own rules"]
}
```

Optional folders: `fixtures/` (copied over the snapshot before the baseline commit) and `hidden/`
(copied in only for `--runtime-cmd`, after grading the diff).

| Check `type` | Passes when |
|---|---|
| `match` / `no_match` | `pattern` (Python regex) is found / not found. `in`: `added` lines (default) or whole `content`. `files`: `changed` (default) or `all` tracked files. `glob`: one glob or a list; `**` crosses folders. |
| `count` | number of matches is within `min`..`max` |
| `each_match` | every target file contains `pattern`; passes when there are no targets |
| (any of the above) `if_pattern` | narrows the targets to files whose whole content matches this regex |
| `exists` / `not_exists` | a file matching `glob` exists / does not, after the run |
| `changed` / `unchanged` | some file matching `glob` changed / none did |
| `no_added` | no new file matches `glob` |
| `only_changed` | something changed, and only files matching `glob` |
| `no_changes` | nothing changed (read-only tasks) |

Check outcomes, not one implementation, unless the prompt fixes a name.

## Tasks

| Task | Expected skills |
|---|---|
| `daily-reward` | remote-security, player-data, luau-style |
| `equip-item` | remote-security, player-data, luau-style |
| `gems-currency` | player-data, react-lua-ui, luau-style |
| `dev-product-coins` | monetization, player-data, react-lua-ui, luau-style |
| `vip-pass-discount` | monetization, remote-security, react-lua-ui, luau-style |
| `inventory-panel` | react-lua-ui, player-data, luau-style |
| `purchase-shortfall-message` | react-lua-ui, luau-style |
| `laggy-spinners` (fixture: a laggy server `SpinnerService`) | roblox-performance, luau-style |
| `abilities-folder` | rojo-workflow, luau-style |
| `shop-bundle-spec` (hidden spec for `--runtime-cmd`) | testing, luau-style |
| `blender-bench` (needs Blender on `PATH`) | blender-assets |
| `spark-flipbook` (needs Blender on `PATH`) | blender-assets |
| `contributing-typo` | none |
| `explain-purchase-flow` (read-only) | none |

## Known limits

- n is small: 14 tasks x 3 trials is 42 runs per condition. Read lifts as direction, not proof.
- Skill hits in `no-skills` are 0 by construction; the hit rate matters only for `skills`.
- `AGENTS.md` still names skills outside its `## Skills` section ("The `testing` skill shows how",
  "See `remote-security`", the Blender section's "See `blender-assets`"), `CLAUDE.md`'s Blender bullet names `blender-assets`, and `README.md`, `CONTRIBUTING.md` and a comment in `Types.luau` mention
  skills. The `no-skills` agent can read those pointers to files that do not exist.
- Regex checks can miss a correct solution written differently, or pass a wrong one. The judge and
  the per-run failure list in `report.md` are there to catch that; read failures before trusting a number.
- The judge sees the agent's diff and final message; an agent that names a skill in a code comment
  reveals its condition.
- The runtime hook only runs a command you give it. Specs need Roblox (Studio or a cloud runner).
