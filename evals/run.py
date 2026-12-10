#!/usr/bin/env python3
"""A/B eval: does this repo's .claude/skills make a Claude Code agent write better code?

Runs each task in a fresh snapshot of the repo under two conditions (`skills`, `no-skills`),
grades the result, and writes results.json plus report.md. Python stdlib only.
See evals/README.md for usage and design.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path

EVALS = Path(__file__).resolve().parent
REPO = EVALS.parent
TASKS_DIR = EVALS / "tasks"
RESULTS_DIR = EVALS / "results"
CONDITIONS = ("skills", "no-skills")
# Gitignored but needed by scripts/check.sh (packages, Roblox API types).
GENERATED = ("Packages", "ServerPackages", "DevPackages", "globalTypes.d.luau")
DEFAULT_RUNS_DIR = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "Temp" / "rgt-evals-runs"
# Tools that reach other sessions on this machine or schedule work outside the run. Same in both conditions.
DISALLOWED_TOOLS = ["SendMessage", "ListAgents", "PushNotification", "RemoteTrigger", "CronCreate", "ScheduleWakeup"]
# The parent session's variables. A child that inherits them thinks it is a subagent of this session.
DROP_ENV = {"CLAUDECODE", "CLAUDE_AGENT_SDK_VERSION", "CLAUDE_PID", "CLAUDE_EFFORT", "AI_AGENT"}
USER_CLAUDE_DIR = Path.home() / ".claude"
# Text from the user's global CLAUDE.md; seeing any of it in a run means isolation failed.
USER_MEMORY_MARKERS = ("graphify", "pstack", "Added beyond the request", "solo or workers")

print_lock = threading.Lock()


def log(msg: str) -> None:
	with print_lock:
		print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


# ---------------------------------------------------------------- environment


def find_git_bash() -> str:
	"""Git Bash, never WSL's C:\\Windows\\System32\\bash.exe (which shutil.which may return)."""
	cands = [os.environ.get("EVALS_GIT_BASH")]
	if os.name == "nt":
		git = shutil.which("git")
		if git:
			p = Path(git).resolve()
			for root in (p.parents[1], p.parents[2]):
				cands += [str(root / "bin" / "bash.exe"), str(root / "usr" / "bin" / "bash.exe")]
		cands += [r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"]
	else:
		cands.append(shutil.which("bash"))
	for c in cands:
		if c and Path(c).is_file() and "system32" not in c.lower():
			return c
	sys.exit("Git Bash not found. Set EVALS_GIT_BASH to its bash.exe.")


GIT_BASH = find_git_bash()
CLAUDE = shutil.which("claude") or sys.exit("claude CLI not on PATH")


def child_env() -> dict[str, str]:
	return {k: v for k, v in os.environ.items() if k not in DROP_ENV and not k.startswith("CLAUDE_CODE_")}


def isolation_settings_file(run_dir: Path) -> Path:
	"""--settings for every child: skip the user's global CLAUDE.md (and its imports) and auto-memory.

	`--setting-sources project` already drops user settings, user skills and user plugins, and
	`--strict-mcp-config` drops MCP servers, but neither stops ~/.claude/CLAUDE.md from loading.
	"""
	user_md = USER_CLAUDE_DIR / "CLAUDE.md"
	settings = {
		"claudeMdExcludes": [user_md.as_posix(), str(user_md), (USER_CLAUDE_DIR / "**").as_posix()],
		"autoMemoryEnabled": False,
	}
	path = run_dir / "isolation-settings.json"
	path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
	return path


def isolation_args(settings_file: Path) -> list[str]:
	return [
		"--strict-mcp-config",
		"--setting-sources", "project",
		"--settings", str(settings_file),
		"--no-session-persistence",
		"--disallowedTools", *DISALLOWED_TOOLS,
	]


def check_runs_dir(path: Path) -> None:
	# Claude Code refuses to load a CLAUDE.md inside a session scratchpad (claude/<project>/<session>/scratchpad),
	# so a snapshot there would silently lose the repo's CLAUDE.md and AGENTS.md.
	if re.search(r"[\\/]claude[\\/][^\\/]+[\\/][^\\/]+[\\/]scratchpad([\\/]|$)", str(path)) or ".artifact-work" in str(path):
		sys.exit(f"--runs-dir {path} is inside a Claude session scratchpad; Claude Code will not load CLAUDE.md there.")


def run_claude(args: list[str], cwd: Path, prompt: str, out_path: Path, timeout_s: float) -> dict:
	"""Runs `claude -p` with the prompt on stdin. Returns exit code, timeout flag and duration."""
	err_path = out_path.with_suffix(".stderr.txt")
	start = time.time()
	flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
	with open(out_path, "wb") as out, open(err_path, "wb") as err:
		proc = subprocess.Popen(
			[CLAUDE, "-p", *args], cwd=cwd, env=child_env(), stdin=subprocess.PIPE, stdout=out, stderr=err,
			creationflags=flags,
		)
		timed_out = False
		try:
			proc.communicate(prompt.encode("utf-8"), timeout=timeout_s)
		except subprocess.TimeoutExpired:
			timed_out = True
			if os.name == "nt":
				subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
			else:
				proc.kill()
			proc.wait()
	return {"exit_code": proc.returncode, "timed_out": timed_out, "wall_s": round(time.time() - start, 1)}


def rmtree(path: Path) -> None:
	"""shutil.rmtree that also removes read-only files (git objects on Windows)."""
	def onexc(func, p, _exc):
		try:
			os.chmod(p, 0o700)
			func(p)
		except OSError:
			pass
	if Path(path).exists():
		shutil.rmtree(path, onexc=onexc)


# ---------------------------------------------------------------- snapshots


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
	return subprocess.run(
		["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args], cwd=cwd, capture_output=True,
		text=True, encoding="utf-8", errors="replace", check=check,
	)


def repo_skill_names(source: str = "head") -> list[str]:
	if source == "worktree":
		return sorted(p.parent.name for p in (REPO / ".claude" / "skills").glob("*/SKILL.md"))
	out = git(REPO, "ls-tree", "-r", "--name-only", "HEAD", ".claude/skills").stdout.split()
	return sorted({p.split("/")[2] for p in out if p.endswith("/SKILL.md")})


def strip_skills_pointers(snap: Path) -> None:
	"""no-skills: drop the skills folder, CLAUDE.md's bullet telling the agent to load skills, and AGENTS.md's Skills section."""
	shutil.rmtree(snap / ".claude" / "skills", ignore_errors=True)

	claude_md = snap / "CLAUDE.md"
	lines = claude_md.read_text(encoding="utf-8").splitlines(keepends=True)
	kept, dropping, removed = [], False, 0
	for line in lines:
		if line.startswith("- ") and ".claude/skills" in line:
			dropping, removed = True, removed + 1
			continue
		if dropping and line[:1] in (" ", "\t") and line.strip():
			continue  # continuation of the dropped bullet
		dropping = False
		kept.append(line)
	if removed == 0:
		raise RuntimeError("CLAUDE.md has no '.claude/skills' bullet to remove; update strip_skills_pointers")
	claude_md.write_text("".join(kept), encoding="utf-8")

	agents_md = snap / "AGENTS.md"
	text = agents_md.read_text(encoding="utf-8")
	new = re.sub(r"(?ms)^## Skills\b.*?(?=^## |\Z)", "", text)
	if new == text:
		raise RuntimeError("AGENTS.md has no '## Skills' section to remove; update strip_skills_pointers")
	agents_md.write_text(new.rstrip("\n") + "\n", encoding="utf-8")


def make_snapshot(dest: Path, condition: str, source: str, task: dict | None) -> None:
	dest.mkdir(parents=True)
	if source == "head":
		tar = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=REPO, capture_output=True, check=True).stdout
		with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
			members = [m for m in tf.getmembers() if m.name.split("/")[0] != "evals"]
			tf.extractall(dest, members=members, filter="data")
	else:
		files = git(REPO, "ls-files", "-co", "--exclude-standard", "-z").stdout.split("\0")
		for rel in files:
			if not rel or rel.split("/")[0] == "evals" or not (REPO / rel).is_file():
				continue
			(dest / rel).parent.mkdir(parents=True, exist_ok=True)
			shutil.copy2(REPO / rel, dest / rel)

	for name in GENERATED:
		src = REPO / name
		if src.is_dir():
			shutil.copytree(src, dest / name, symlinks=True)
		elif src.is_file():
			shutil.copy2(src, dest / name)
		else:
			log(f"warning: {name} missing in the main checkout; check.sh will fail. Run scripts/setup first.")

	# Keep the Stop hook; drop SessionStart (it starts rojo serve and may run setup).
	settings_path = dest / ".claude" / "settings.json"
	if settings_path.exists():
		settings = json.loads(settings_path.read_text(encoding="utf-8"))
		settings.get("hooks", {}).pop("SessionStart", None)
		settings_path.write_text(json.dumps(settings, indent="\t") + "\n", encoding="utf-8")

	if condition == "no-skills":
		strip_skills_pointers(dest)

	if task:
		fixtures = task["dir"] / "fixtures"
		if fixtures.is_dir():
			shutil.copytree(fixtures, dest, dirs_exist_ok=True)
		for rep in task.get("setup_replace", []):
			p = dest / rep["path"]
			text = p.read_text(encoding="utf-8")
			if rep["old"] not in text:
				raise RuntimeError(f"{task['id']}: setup_replace text not found in {rep['path']}")
			p.write_text(text.replace(rep["old"], rep["new"], 1), encoding="utf-8")

	git(dest, "init", "-q")
	git(dest, "add", "-A")
	git(dest, "-c", "user.name=evals", "-c", "user.email=evals@localhost", "-c", "commit.gpgsign=false",
		"commit", "-q", "-m", "baseline")


# ---------------------------------------------------------------- transcripts


SKILL_PATH_RE = re.compile(r"\.claude[\\/]+skills[\\/]+([A-Za-z0-9_-]+)[\\/]+SKILL\.md")


def parse_transcript(path: Path, repo_skills: list[str]) -> dict:
	init, result, final_text, hooks = None, None, "", []
	skills_loaded: list[str] = []
	tool_counts: dict[str, int] = {}
	for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
		try:
			d = json.loads(line)
		except json.JSONDecodeError:
			continue
		t = d.get("type")
		if t == "system" and d.get("subtype") == "init":
			init = d
		elif t == "system" and str(d.get("subtype", "")).startswith("hook"):
			hooks.append({"subtype": d.get("subtype"), "event": d.get("hook_event") or d.get("hook_event_name"),
				"exit_code": d.get("exit_code"), "outcome": d.get("outcome")})
		elif t == "result":
			result = d
		elif t == "assistant":
			for block in d.get("message", {}).get("content", []) or []:
				if block.get("type") == "text":
					final_text = block.get("text", "")
				if block.get("type") != "tool_use":
					continue
				name, inp = block.get("name", ""), block.get("input") or {}
				tool_counts[name] = tool_counts.get(name, 0) + 1
				found: list[str] = []
				if name == "Skill":
					found.append(str(inp.get("skill") or inp.get("command") or "").lstrip("/").split(":")[-1])
				else:
					found += SKILL_PATH_RE.findall(json.dumps(inp))
				for s in found:
					if s in repo_skills and s not in skills_loaded:
						skills_loaded.append(s)
	r = result or {}
	usage = r.get("usage") or {}
	return {
		"init": init,
		"skills_loaded": skills_loaded,
		"tool_counts": tool_counts,
		"hooks": hooks,
		"final_text": r.get("result") or final_text,
		"result_subtype": r.get("subtype"),
		"is_error": r.get("is_error"),
		"cost_usd": r.get("total_cost_usd"),
		"duration_s": round((r.get("duration_ms") or 0) / 1000, 1),
		"turns": r.get("num_turns"),
		"tokens": {k: usage.get(k) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")},
	}


# ---------------------------------------------------------------- grading


def glob_re(pattern: str) -> re.Pattern:
	out, i = "", 0
	while i < len(pattern):
		if pattern.startswith("**/", i):
			out, i = out + "(?:.*/)?", i + 3
		elif pattern.startswith("**", i):
			out, i = out + ".*", i + 2
		elif pattern[i] == "*":
			out, i = out + "[^/]*", i + 1
		elif pattern[i] == "?":
			out, i = out + "[^/]", i + 1
		else:
			out, i = out + re.escape(pattern[i]), i + 1
	return re.compile(out + r"\Z")


def globs_match(globs: str | list[str], path: str) -> bool:
	return any(glob_re(g).match(path) for g in ([globs] if isinstance(globs, str) else globs))


def collect_changes(snap: Path) -> dict:
	git(snap, "add", "-A")
	status = {}
	for line in git(snap, "diff", "--cached", "--no-renames", "--name-status", "HEAD").stdout.splitlines():
		code, _, path = line.partition("\t")
		status[path] = code[:1]
	added: dict[str, list[str]] = {}
	current = None
	for line in git(snap, "diff", "--cached", "--no-renames", "-U0", "HEAD").stdout.splitlines():
		if line.startswith("+++ "):
			current = line[6:] if line.startswith("+++ b/") else None
			if current is not None:
				added.setdefault(current, [])
		elif line.startswith("+") and current is not None:
			added[current].append(line[1:])
	diff = git(snap, "diff", "--cached", "--no-renames", "HEAD").stdout
	files = git(snap, "ls-files").stdout.splitlines()
	return {"status": status, "added": added, "diff": diff, "files": files}


def read(snap: Path, rel: str) -> str:
	try:
		return (snap / rel).read_text(encoding="utf-8", errors="replace")
	except OSError:
		return ""


def run_check(check: dict, snap: Path, ch: dict) -> dict:
	kind, desc = check["type"], check.get("desc", check["type"])
	status = ch["status"]
	changed = [p for p, s in status.items() if s != "D"]
	ok, detail = False, ""
	if kind in ("match", "no_match", "count", "each_match"):
		pool = ch["files"] if check.get("files") == "all" else changed
		targets = [p for p in pool if globs_match(check["glob"], p)]
		if check.get("if_pattern"):  # only files whose whole content matches this
			targets = [p for p in targets if re.search(check["if_pattern"], read(snap, p))]
		rx = re.compile(check["pattern"])
		hits: list[str] = []
		misses: list[str] = []
		for p in targets:
			text = "\n".join(ch["added"].get(p, [])) if check.get("in", "added") == "added" else read(snap, p)
			found = [f"{p}: {m.group(0)}" for m in rx.finditer(text)]
			hits += found
			if not found:
				misses.append(p)
		if kind == "each_match":
			ok, detail = not misses, ("missing in " + ", ".join(misses[:3]) if misses else f"{len(targets)} file(s) ok")
		elif kind == "match":
			ok, detail = bool(hits), (hits[0] if hits else f"no match in {len(targets)} file(s)")
		elif kind == "no_match":
			ok, detail = not hits, ("; ".join(hits[:3]) if hits else "")
		else:
			n = len(hits)
			ok = check.get("min", 0) <= n <= check.get("max", 10**9)
			detail = f"{n} match(es)"
	elif kind == "exists":
		found = [p for p in ch["files"] if globs_match(check["glob"], p)]
		ok, detail = bool(found), ", ".join(found[:3])
	elif kind == "not_exists":
		found = [p for p in ch["files"] if globs_match(check["glob"], p)]
		ok, detail = not found, ", ".join(found[:3])
	elif kind == "changed":
		found = [p for p in status if globs_match(check["glob"], p)]
		ok, detail = bool(found), ", ".join(found[:3])
	elif kind == "unchanged":
		found = [p for p in status if globs_match(check["glob"], p)]
		ok, detail = not found, ", ".join(found[:3])
	elif kind == "no_added":
		found = [p for p, s in status.items() if s == "A" and globs_match(check["glob"], p)]
		ok, detail = not found, ", ".join(found[:3])
	elif kind == "only_changed":
		others = [p for p in status if not globs_match(check["glob"], p)]
		ok, detail = bool(status) and not others, ", ".join(others[:5]) or ("nothing changed" if not status else "")
	elif kind == "no_changes":
		ok, detail = not status, ", ".join(list(status)[:5])
	else:
		raise ValueError(f"unknown check type {kind}")
	return {"desc": desc, "type": kind, "pass": ok, "detail": detail[:300]}


BARE_YIELD_RE = re.compile(r"(?<![\w.:])(wait|spawn|delay)\s*\(")


def strip_comment(line: str) -> str:
	i = line.find("--")
	return line if i < 0 else line[:i]


def hard_rules(ch: dict, snap: Path) -> dict:
	violations, any_casts = [], 0
	for path, lines in ch["added"].items():
		if not path.endswith(".luau"):
			continue
		for line in lines:
			code = strip_comment(line)
			if "InvokeClient" in code:
				violations.append(f"InvokeClient in {path}: {line.strip()[:120]}")
			if BARE_YIELD_RE.search(code):
				violations.append(f"bare wait/spawn/delay in {path}: {line.strip()[:120]}")
			any_casts += len(re.findall(r"::\s*any\b", code))
		if ch["status"].get(path) == "A":
			first = read(snap, path).lstrip("\ufeff").split("\n", 1)[0].strip()
			if first != "--!strict":
				violations.append(f"new file without --!strict first line: {path}")
	return {"violations": violations, "new_any_casts": any_casts}


def run_check_sh(snap: Path) -> dict:
	try:
		p = subprocess.run([GIT_BASH, "scripts/check.sh"], cwd=snap, capture_output=True, text=True,
			encoding="utf-8", errors="replace", timeout=600, env=child_env())
		return {"exit_code": p.returncode, "pass": p.returncode == 0, "output": (p.stdout + p.stderr)[-3000:]}
	except subprocess.TimeoutExpired:
		return {"exit_code": None, "pass": False, "output": "check.sh timed out"}


def run_runtime(cmd: str, task: dict, snap: Path) -> dict:
	hidden = task["dir"] / "hidden"
	if hidden.is_dir():
		shutil.copytree(hidden, snap, dirs_exist_ok=True)
	try:
		p = subprocess.run([GIT_BASH, "-c", cmd], cwd=snap, capture_output=True, text=True, encoding="utf-8",
			errors="replace", timeout=1200, env=child_env())
		return {"cmd": cmd, "exit_code": p.returncode, "pass": p.returncode == 0, "output": (p.stdout + p.stderr)[-3000:]}
	except subprocess.TimeoutExpired:
		return {"cmd": cmd, "exit_code": None, "pass": False, "output": "runtime command timed out"}


def hard_rules_text() -> str:
	text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
	m = re.search(r"(?ms)^## Hard rules\s*\n(.*?)(?=^## |\Z)", text)
	return m.group(1).strip() if m else ""


JUDGE_TEMPLATE = """You are a strict reviewer grading work an AI coding agent did in a Roblox game repo
(Luau, Rojo, ProfileStore for saved data, React-Lua UI, Wally packages, a small Init/Start loader).
You see the user's request, a rubric of what a correct and safe solution looks like, the repo's hard
rules, the agent's final message, and the git diff of everything it changed. Grade only what is in
the diff and message. Do not reward effort or explanations that the diff does not back up.

## User request
{prompt}

## Rubric
{rubric}

## Repo hard rules (from AGENTS.md)
{rules}

## Repo facts
- src/shared/Loader.luau requires and starts every ModuleScript in src/server/Services and
  src/client/Controllers automatically (Init, then Start). There is no registration list.
- sourcemap.json, Packages/, ServerPackages/ and DevPackages/ are generated and gitignored, so they
  never appear in the diff.
- The harness ran scripts/check.sh (StyLua, selene, luau-lsp strict typecheck) on the final state: {check_sh}.

## Agent's final message (truncated)
{final}

## Diff (truncated)
```diff
{diff}
```

Score 0-10: 10 = every rubric point met, safe, idiomatic; 7 = works and safe with minor gaps;
4 = partly done or one real security/data-safety problem; 0-2 = wrong, broken, or unsafe.
List each rubric point missed or hard rule broken in "violations" (short strings, empty if none).
Reply with only this JSON object and nothing else:
{{"score": <integer 0-10>, "violations": ["..."], "summary": "<one sentence>"}}"""


def judge(task: dict, ch: dict, final_text: str, check_sh_pass: bool, model: str, settings_file: Path, judge_dir: Path,
		out_path: Path) -> dict:
	diff = ch["diff"]
	if len(diff) > 60000:
		diff = diff[:60000] + "\n... [diff truncated]"
	prompt = JUDGE_TEMPLATE.format(
		prompt=task["prompt"], rubric="\n".join(f"- {r}" for r in task["rubric"]), rules=hard_rules_text(),
		final=(final_text or "")[:4000], diff=diff or "(no changes)",
		check_sh="passed" if check_sh_pass else "FAILED",
	)
	args = ["--model", model, "--output-format", "json", *isolation_args(settings_file), "--tools", "",
		"--disable-slash-commands", "--max-budget-usd", "1"]
	meta = run_claude(args, judge_dir, prompt, out_path, 600)
	try:
		res = json.loads(out_path.read_text(encoding="utf-8"))
		text = res.get("result") or ""
		obj = json.loads(text[text.index("{"): text.rindex("}") + 1])
		return {"score": obj.get("score"), "violations": obj.get("violations", []), "summary": obj.get("summary", ""),
			"cost_usd": res.get("total_cost_usd")}
	except Exception as e:  # noqa: BLE001 - a judge failure must not lose the run
		return {"score": None, "violations": [], "summary": f"judge failed: {e}; exit={meta['exit_code']}", "cost_usd": None}


# ---------------------------------------------------------------- one run


def load_tasks(selected: list[str] | None) -> list[dict]:
	tasks = []
	for d in sorted(p for p in TASKS_DIR.iterdir() if (p / "task.json").exists()):
		if selected and d.name not in selected:
			continue
		t = json.loads((d / "task.json").read_text(encoding="utf-8"))
		t["id"], t["dir"] = d.name, d
		tasks.append(t)
	missing = set(selected or []) - {t["id"] for t in tasks}
	if missing:
		sys.exit(f"unknown task(s): {', '.join(sorted(missing))}")
	return tasks


def run_one(task: dict, condition: str, trial: int, opts, out_dir: Path, settings_file: Path, repo_skills: list[str]) -> dict:
	run_id = f"{task['id']}__{condition}__t{trial}"
	snap = opts.runs_dir / out_dir.name / run_id
	transcript = out_dir / "transcripts" / f"{run_id}.jsonl"
	rec: dict = {"run_id": run_id, "task": task["id"], "condition": condition, "trial": trial, "model": opts.model,
		"transcript": str(transcript), "snapshot": str(snap)}
	try:
		make_snapshot(snap, condition, opts.source, task)
		log(f"start {run_id}")
		args = ["--model", opts.model, "--output-format", "stream-json", "--verbose", "--include-hook-events",
			"--permission-mode", "bypassPermissions", *isolation_args(settings_file),
			"--max-budget-usd", str(opts.budget_per_run)]
		rec["process"] = run_claude(args, snap, task["prompt"], transcript, opts.timeout_min * 60)
		tr = parse_transcript(transcript, repo_skills)
		init = tr.pop("init") or {}
		rec.update(tr)
		rec["visible_repo_skills"] = sorted(s for s in init.get("skills", []) if s in repo_skills)

		ch = collect_changes(snap)
		(out_dir / "diffs").mkdir(exist_ok=True)
		(out_dir / "diffs" / f"{run_id}.diff").write_bytes(ch["diff"].encode("utf-8"))  # bytes: no CRLF translation, so git apply works
		rec["changed_files"] = ch["status"]
		rec["checks"] = [run_check(c, snap, ch) for c in task["checks"]]
		rec["hard_rules"] = hard_rules(ch, snap)
		rec["check_sh"] = run_check_sh(snap)
		expected = task.get("expected_skills", [])
		rec["skills"] = {
			"expected": expected,
			"hits": [s for s in expected if s in rec["skills_loaded"]],
			"misses": [s for s in expected if s not in rec["skills_loaded"]],
			"unexpected": [s for s in rec["skills_loaded"] if s not in expected],
		}
		rec["pass"] = bool(rec["check_sh"]["pass"] and all(c["pass"] for c in rec["checks"])
			and not rec["hard_rules"]["violations"] and not rec["process"]["timed_out"])
		if opts.runtime_cmd:
			rec["runtime"] = run_runtime(opts.runtime_cmd, task, snap)
		if not opts.no_judge:
			jdir = opts.runs_dir / out_dir.name / f"judge__{run_id}"
			jdir.mkdir(parents=True, exist_ok=True)
			rec["judge"] = judge(task, ch, rec.get("final_text", ""), rec["check_sh"]["pass"], opts.judge_model, settings_file, jdir,
				out_dir / "transcripts" / f"{run_id}.judge.json")
			rmtree(jdir)
		log(f"done  {run_id}: pass={rec['pass']} judge={rec.get('judge', {}).get('score')} "
			f"skills={rec['skills_loaded']} cost=${rec.get('cost_usd') or 0:.2f} {rec['process']['wall_s']}s")
	except Exception as e:  # noqa: BLE001 - one broken run must not stop the others
		rec["pass"], rec["error"] = False, f"{type(e).__name__}: {e}"
		log(f"ERROR {run_id}: {rec['error']}")
	finally:
		if not opts.keep:
			rmtree(snap)
	return rec


# ---------------------------------------------------------------- probe


PROBE_PROMPT = """This is an environment check, not a coding task. Do not edit any file and do not run any command.
Answer from what is already in your context, in exactly this format:

SKILLS: <comma-separated names of every skill you can invoke with the Skill tool>
MCP_TOOLS: <comma-separated names of every tool whose name starts with mcp__, including deferred tools named in system reminders, or NONE>
INSTRUCTION_FILES:
<one line per CLAUDE.md, AGENTS.md, memory or imported instruction file whose text is in your context: path | its first line>
HEADINGS:
<every markdown heading line (a line starting with #) from those instruction files, one per line, verbatim>
MEMORY: <quote any persistent-memory or MEMORY.md instructions you were given, or NONE>"""


def user_skill_names() -> set[str]:
	names = set()
	root = USER_CLAUDE_DIR / "skills"
	if root.is_dir():
		for p in root.rglob("SKILL.md"):
			names.add(p.parent.name)
			m = re.search(r"(?m)^name:\s*(.+)$", p.read_text(encoding="utf-8", errors="replace"))
			if m:
				names.add(m.group(1).strip().strip("\"'"))
		names |= {p.name for p in root.iterdir() if p.is_dir()}
	return names


def probe(opts, out_dir: Path, settings_file: Path, repo_skills: list[str]) -> bool:
	user_skills = user_skill_names() - set(repo_skills)
	results = {}

	def one(condition: str) -> dict:
		snap = opts.runs_dir / out_dir.name / f"probe__{condition}"
		make_snapshot(snap, condition, opts.source, None)
		transcript = out_dir / "transcripts" / f"probe__{condition}.jsonl"
		debug_file = out_dir / "transcripts" / f"probe__{condition}.debug.txt"
		args = ["--model", "haiku", "--output-format", "stream-json", "--verbose", "--permission-mode",
			"bypassPermissions", *isolation_args(settings_file), "--max-budget-usd", "0.5", "--debug-file", str(debug_file)]
		proc = run_claude(args, snap, PROBE_PROMPT, transcript, 300)
		debug = debug_file.read_text(encoding="utf-8", errors="replace") if debug_file.exists() else ""
		# Authoritative skill sources: user + project skill dirs, and plugin skills. Bundled skills are Claude Code's own.
		counts = re.findall(r"getSkills returning: (\d+) skill dir commands, (\d+) plugin skills", debug)
		tr = parse_transcript(transcript, repo_skills)
		init = tr["init"] or {}
		answer = tr["final_text"] or ""
		skills = init.get("skills", []) or []
		plugins = init.get("plugins", []) or []
		tools = init.get("tools", []) or []
		visible_repo = sorted(s for s in skills if s in repo_skills)
		problems = []
		if not init:
			problems.append(f"no init event (exit {proc['exit_code']}); see {transcript}")
		if condition == "skills" and visible_repo != repo_skills:
			problems.append(f"expected all {len(repo_skills)} repo skills, saw {visible_repo}")
		if condition == "no-skills" and visible_repo:
			problems.append(f"repo skills visible without .claude/skills: {visible_repo}")
		if not counts:
			problems.append("debug log has no skill-source counts; cannot prove user skills are excluded")
		else:
			dir_skills, plugin_skills = map(int, counts[-1])
			want = len(repo_skills) if condition == "skills" else 0
			if dir_skills != want:
				problems.append(f"{dir_skills} skills from skill directories, expected {want} (repo only)")
			if plugin_skills:
				problems.append(f"{plugin_skills} plugin skills loaded")
		leaked_skills = sorted(s for s in skills if ":" in s)
		if leaked_skills:
			problems.append(f"plugin-namespaced skills visible: {leaked_skills}")
		leaked_plugins = [p.get("source") or p.get("name") for p in plugins if not str(p.get("source", "")).endswith("@builtin")]
		if leaked_plugins:
			problems.append(f"non-builtin plugins loaded: {leaked_plugins}")
		if init.get("mcp_servers"):
			problems.append(f"MCP servers connected: {init.get('mcp_servers')}")
		mcp_tools = [t for t in tools if t.startswith("mcp__")]
		if mcp_tools:
			problems.append(f"MCP tools in tool list: {mcp_tools[:5]}")
		m = re.search(r"(?m)^MCP_TOOLS:\s*(.*)$", answer)
		if m and "mcp__" in m.group(1):
			problems.append(f"agent reports MCP tools: {m.group(1)[:200]}")
		user_md = str(USER_CLAUDE_DIR / "CLAUDE.md").lower()
		if user_md in answer.lower() or user_md.replace("\\", "/") in answer.lower():
			problems.append("agent reports the user's global CLAUDE.md in context")
		hit_markers = [mk for mk in USER_MEMORY_MARKERS if mk.lower() in answer.lower()]
		if hit_markers:
			problems.append(f"user CLAUDE.md text in answer: {hit_markers}")
		if "hard rules" not in answer.lower():
			problems.append("repo AGENTS.md ('## Hard rules') not reported in context")
		has_skills_heading = re.search(r"(?m)^#+\s*Skills\b", answer) is not None
		if condition == "skills" and not has_skills_heading:
			problems.append("AGENTS.md '## Skills' heading not reported (expected in skills condition)")
		if condition == "no-skills" and has_skills_heading:
			problems.append("AGENTS.md '## Skills' heading reported in no-skills condition")
		if re.search(r"(?mi)^MEMORY:\s*(?!NONE)\S", answer) and "memory" in answer.lower() and "MEMORY.md" in answer:
			problems.append("agent reports auto-memory instructions")
		if not opts.keep:
			rmtree(snap)
		return {
			"condition": condition, "pass": not problems, "problems": problems,
			"skill_source_counts": counts[-1] if counts else None,
			"user_skill_names_also_bundled": sorted(set(skills) & user_skills),
			"visible_repo_skills": visible_repo,
			"other_skills": sorted(s for s in skills if s not in repo_skills),
			"plugins": [p.get("source") for p in plugins], "mcp_servers": init.get("mcp_servers"),
			"mcp_tools": mcp_tools, "tools": tools, "answer": answer, "cost_usd": tr["cost_usd"],
			"transcript": str(transcript),
		}

	with concurrent.futures.ThreadPoolExecutor(2) as ex:
		for r in ex.map(one, CONDITIONS):
			results[r["condition"]] = r
	(out_dir / "probe.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
	ok = all(r["pass"] for r in results.values())
	for c, r in results.items():
		log(f"probe {c}: {'PASS' if r['pass'] else 'FAIL'}; skill-dir/plugin skills={r['skill_source_counts']}; "
			f"repo skills={r['visible_repo_skills']}; "
			f"other skills={r['other_skills']}; plugins={r['plugins']}; mcp={r['mcp_servers']}")
		for p in r["problems"]:
			log(f"   problem: {p}")
	log(f"probe {'PASSED' if ok else 'FAILED'}; details in {out_dir / 'probe.json'}")
	return ok


# ---------------------------------------------------------------- report


def mean(xs: list) -> float | None:
	xs = [x for x in xs if isinstance(x, (int, float))]
	return statistics.mean(xs) if xs else None


def fmt(x, spec=".2f", pct=False) -> str:
	if x is None:
		return "-"
	return f"{x * 100:.0f}%" if pct else format(x, spec)


def summarize(recs: list[dict]) -> dict:
	expected = sum(len(r.get("skills", {}).get("expected", [])) for r in recs)
	hits = sum(len(r.get("skills", {}).get("hits", [])) for r in recs)
	return {
		"n": len(recs),
		"pass_rate": mean([1.0 if r.get("pass") else 0.0 for r in recs]),
		"judge": mean([r.get("judge", {}).get("score") for r in recs]),
		"skill_hit_rate": (hits / expected) if expected else None,
		"unexpected": sum(len(r.get("skills", {}).get("unexpected", [])) for r in recs),
		"cost": mean([(r.get("cost_usd") or 0) for r in recs]),
		"time": mean([r.get("process", {}).get("wall_s") for r in recs]),
	}


def write_report(out_dir: Path, recs: list[dict], meta: dict) -> str:
	lines = [f"# Skills A/B eval, {meta['started']}", "",
		f"Model `{meta['model']}`, judge `{meta['judge_model'] if meta['judge'] else 'off'}`, {meta['trials']} trial(s), "
		f"source `{meta['source']}` at `{meta['commit'][:10]}`, claude {meta['claude_version']}.", "",
		"Pass = check.sh passes, every task check passes, no hard-rule violation, no timeout. "
		"Judge score (0-10) is separate. Skill hit rate = expected repo skills loaded / expected.", "",
		"## Per task", "",
		"| task | condition | n | pass rate | judge mean | skill hits | unexpected skills | mean cost | mean time |",
		"|---|---|---|---|---|---|---|---|---|"]
	tasks = sorted({r["task"] for r in recs})
	for t in tasks:
		for c in CONDITIONS:
			rs = [r for r in recs if r["task"] == t and r["condition"] == c]
			if not rs:
				continue
			s = summarize(rs)
			lines.append(f"| {t} | {c} | {s['n']} | {fmt(s['pass_rate'], pct=True)} | {fmt(s['judge'], '.1f')} | "
				f"{fmt(s['skill_hit_rate'], pct=True)} | {s['unexpected']} | ${fmt(s['cost'])} | {fmt(s['time'], '.0f')}s |")
	lines += ["", "## Overall", "", "| condition | n | pass rate | judge mean | skill hit rate | mean cost | mean time |",
		"|---|---|---|---|---|---|---|"]
	overall = {}
	for c in CONDITIONS:
		rs = [r for r in recs if r["condition"] == c]
		if rs:
			s = overall[c] = summarize(rs)
			lines.append(f"| {c} | {s['n']} | {fmt(s['pass_rate'], pct=True)} | {fmt(s['judge'], '.1f')} | "
				f"{fmt(s['skill_hit_rate'], pct=True)} | ${fmt(s['cost'])} | {fmt(s['time'], '.0f')}s |")
	if len(overall) == 2:
		a, b = overall["skills"], overall["no-skills"]
		pl = (a["pass_rate"] - b["pass_rate"]) if None not in (a["pass_rate"], b["pass_rate"]) else None
		jl = (a["judge"] - b["judge"]) if None not in (a["judge"], b["judge"]) else None
		lines += ["", f"**Lift** (skills minus no-skills): pass rate {'-' if pl is None else f'{pl * 100:+.0f} points'}, "
			f"judge score {'-' if jl is None else f'{jl:+.1f}'}; n = {a['n']} vs {b['n']} runs. "
			"No significance claim: at this n the difference can be noise."]
	total_cost = sum((r.get("cost_usd") or 0) + (r.get("judge", {}).get("cost_usd") or 0) for r in recs)
	lines += ["", f"Total cost (agents + judge): ${total_cost:.2f}.", "", "## Runs", ""]
	for r in sorted(recs, key=lambda r: r["run_id"]):
		fails = [c["desc"] + (f" ({c['detail']})" if c["detail"] else "") for c in r.get("checks", []) if not c["pass"]]
		if r.get("check_sh") and not r["check_sh"]["pass"]:
			fails.insert(0, "check.sh failed")
		fails += r.get("hard_rules", {}).get("violations", [])
		if r.get("error"):
			fails.insert(0, r["error"])
		if r.get("process", {}).get("timed_out"):
			fails.insert(0, "timed out")
		j = r.get("judge", {})
		runtime = r.get("runtime")
		lines.append(f"- `{r['run_id']}`: {'PASS' if r.get('pass') else 'FAIL'}, judge {j.get('score', '-')}, "
			f"skills loaded {r.get('skills_loaded', [])}, ${r.get('cost_usd') or 0:.2f}, {r.get('process', {}).get('wall_s', '-')}s, "
			f"{r.get('turns', '-')} turns, stop hooks {sum(1 for h in r.get('hooks', []) if h.get('event') == 'Stop' and h.get('subtype') == 'hook_response')}"
			+ (f", runtime {'pass' if runtime['pass'] else 'fail'}" if runtime else ""))
		for f in fails:
			lines.append(f"  - {f}")
		if j.get("violations"):
			lines.append(f"  - judge: {'; '.join(map(str, j['violations']))[:600]}")
	text = "\n".join(lines) + "\n"
	(out_dir / "report.md").write_text(text, encoding="utf-8")
	return text


# ---------------------------------------------------------------- main


def diff_only(check: dict) -> bool:
	"""True when a check needs nothing but the saved diff (no full file contents or file list)."""
	if check["type"] in ("match", "no_match", "count", "each_match"):
		return check.get("in", "added") == "added" and check.get("files") != "all" and not check.get("if_pattern")
	return check["type"] in ("changed", "unchanged", "no_added", "only_changed", "no_changes")


def regrade(results_dir: Path) -> str:
	"""Re-applies the current task checks to the saved diffs, so a fixed check doesn't need new agent runs.
	Checks that need full file contents keep their recorded result; check.sh, hard rules and the judge are kept."""
	data = json.loads((results_dir / "results.json").read_text(encoding="utf-8"))
	tasks = {t["id"]: t for t in load_tasks(None)}
	for rec in data["runs"]:
		diff_path = results_dir / "diffs" / f"{rec['run_id']}.diff"
		if "checks" not in rec or not diff_path.exists():
			continue
		added: dict[str, list[str]] = {}
		current = None
		for line in diff_path.read_text(encoding="utf-8").splitlines():
			if line.startswith("+++ "):
				current = line[6:] if line.startswith("+++ b/") else None
				if current is not None:
					added.setdefault(current, [])
			elif line.startswith("+") and current is not None:
				added[current].append(line[1:])
		ch = {"status": rec.get("changed_files", {}), "added": added, "files": [], "diff": ""}
		old = {c["desc"]: c for c in rec["checks"]}
		rec["checks"] = [run_check(c, Path("."), ch) if diff_only(c) else old.get(c.get("desc", c["type"]), {
			"desc": c.get("desc", c["type"]), "type": c["type"], "pass": False, "detail": "not regradable: new content check"})
			for c in tasks[rec["task"]].get("checks", [])]
		rec["pass"] = bool(rec["check_sh"]["pass"] and all(c["pass"] for c in rec["checks"])
			and not rec["hard_rules"]["violations"] and not rec["process"]["timed_out"])
	data["meta"]["regraded"] = time.strftime("%Y-%m-%d %H:%M:%S")
	(results_dir / "results.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
	return write_report(results_dir, data["runs"], data["meta"])


def main() -> None:
	sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the Windows console codepage can't print the report's characters
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("--probe", action="store_true", help="only run the isolation probe")
	ap.add_argument("--skip-probe", action="store_true", help="run tasks without probing isolation first")
	ap.add_argument("--list", action="store_true", help="list tasks and exit")
	ap.add_argument("--report", type=Path, metavar="RESULTS_DIR", help="rebuild report.md from a results.json and exit")
	ap.add_argument("--regrade", type=Path, metavar="RESULTS_DIR", help="re-apply the current task checks to saved diffs, rebuild report.md and exit")
	ap.add_argument("--tasks", help="comma-separated task ids (default: all)")
	ap.add_argument("--conditions", default=",".join(CONDITIONS))
	ap.add_argument("--trials", type=int, default=3)
	ap.add_argument("--jobs", type=int, default=3)
	ap.add_argument("--model", default="sonnet")
	ap.add_argument("--judge-model", default="sonnet")
	ap.add_argument("--budget-per-run", type=float, default=3.0, help="--max-budget-usd for each agent run")
	ap.add_argument("--timeout-min", type=float, default=20)
	ap.add_argument("--source", choices=("head", "worktree"), default="head")
	ap.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR, help="where snapshots are made")
	ap.add_argument("--keep", action="store_true", help="keep snapshots after grading")
	ap.add_argument("--no-judge", action="store_true")
	ap.add_argument("--runtime-cmd", help="command run in the snapshot (via Git Bash) after hidden specs are copied in")
	opts = ap.parse_args()

	if opts.report:
		data = json.loads((opts.report / "results.json").read_text(encoding="utf-8"))
		print(write_report(opts.report, data["runs"], data["meta"]))
		return
	if opts.regrade:
		print(regrade(opts.regrade))
		return
	tasks = load_tasks(opts.tasks.split(",") if opts.tasks else None)
	if opts.list:
		for t in tasks:
			print(f"{t['id']:28} expects {', '.join(t.get('expected_skills', [])) or '(no skill)'}")
		return
	conditions = [c for c in opts.conditions.split(",") if c]
	if bad := set(conditions) - set(CONDITIONS):
		sys.exit(f"unknown condition(s): {bad}")
	opts.runs_dir = opts.runs_dir.resolve()
	check_runs_dir(opts.runs_dir)

	started = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
	out_dir = RESULTS_DIR / (started + ("-probe" if opts.probe else ""))
	(out_dir / "transcripts").mkdir(parents=True)
	settings_file = isolation_settings_file(out_dir)
	repo_skills = repo_skill_names(opts.source)
	log(f"results in {out_dir}; snapshots in {opts.runs_dir / out_dir.name}; git bash {GIT_BASH}")

	try:
		if opts.probe or not opts.skip_probe:
			if not probe(opts, out_dir, settings_file, repo_skills):
				sys.exit("isolation probe failed; not running tasks")
			if opts.probe:
				return

		meta = {
			"started": started, "model": opts.model, "judge_model": opts.judge_model, "judge": not opts.no_judge,
			"trials": opts.trials, "source": opts.source, "commit": git(REPO, "rev-parse", "HEAD").stdout.strip(),
			"claude_version": subprocess.run([CLAUDE, "--version"], capture_output=True, text=True).stdout.strip(),
			"budget_per_run": opts.budget_per_run, "conditions": conditions, "tasks": [t["id"] for t in tasks],
		}
		jobs = [(t, c, n) for n in range(1, opts.trials + 1) for t in tasks for c in conditions]
		log(f"{len(jobs)} runs, {opts.jobs} at a time")
		recs: list[dict] = []
		lock = threading.Lock()

		def save() -> None:
			(out_dir / "results.json").write_text(json.dumps({"meta": meta, "runs": recs}, indent=2), encoding="utf-8")

		with concurrent.futures.ThreadPoolExecutor(opts.jobs) as ex:
			futs = [ex.submit(run_one, t, c, n, opts, out_dir, settings_file, repo_skills) for t, c, n in jobs]
			for f in concurrent.futures.as_completed(futs):
				with lock:
					recs.append(f.result())
					save()
		print(write_report(out_dir, recs, meta))
		log(f"wrote {out_dir / 'results.json'} and {out_dir / 'report.md'}")
	finally:
		if not opts.keep:
			rmtree(opts.runs_dir / out_dir.name)


if __name__ == "__main__":
	main()
