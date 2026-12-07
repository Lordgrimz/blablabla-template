#!/usr/bin/env python3
"""Run the Jest-Lua specs on a real Roblox server through Open Cloud.

Builds test.project.json, saves it as a new (unpublished) version of a private test
place, runs tests/JestRunner.luau in a Luau execution task on that version, prints the
task's logs and exits 0 only when every spec passed.

Usage:
    python scripts/test-cloud.py            run the specs (needs the env vars below)
    python scripts/test-cloud.py --dry-run  build the place and print the requests, send nothing

Environment:
    ROBLOX_API_KEY        Open Cloud API key with universe-places:write and
                          universe.place.luau-execution-session:write on the test experience
    ROBLOX_UNIVERSE_ID    the test experience's universe ID
    ROBLOX_TEST_PLACE_ID  the test place's ID (a private place: tests save versions to it)

Exit codes: 0 all specs passed, 1 a spec failed or a step errored, 2 missing env vars.
Python 3 standard library only. Follows Roblox's place-ci-cd-demo
(github.com/Roblox/place-ci-cd-demo, scripts/python/).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://apis.roblox.com"
# Place Publishing API (universes/v1) refuses bodies over 10 MiB.
MAX_PLACE_BYTES = 10 * 1024 * 1024
POLL_SECONDS = 3
# A task runs for at most 5 minutes, but it may wait in a queue first.
POLL_DEADLINE_SECONDS = 15 * 60
RETRY_STATUSES = {429, 500, 502, 503, 504}
ATTEMPTS = 4

# Runs inside the task. Scripts in the place do not start on their own there, so this
# calls the same runner the TestRunner script calls in Studio, and returns its counts.
TASK_SCRIPT = """\
local ServerScriptService = game:GetService("ServerScriptService")
local JestRunner = require(ServerScriptService.TestRunner.JestRunner)
local summary = JestRunner.run()
print(summary.message)
return summary
"""

ENV_HELP = {
    "ROBLOX_API_KEY": (
        "Creator Dashboard > Open Cloud > API Keys > Create API Key. Add the test experience "
        "under 'universe-places' (write) and 'universe.place.luau-execution-session' (read, write). "
        "For CI, set Accepted IP Addresses to 0.0.0.0/0."
    ),
    "ROBLOX_UNIVERSE_ID": (
        "Creator Dashboard > Creations > your test experience > '...' > Copy Universe ID."
    ),
    "ROBLOX_TEST_PLACE_ID": (
        "Creator Dashboard > Creations > your test experience > Places > the place: the number "
        "after /places/ in the URL. Use a private test experience, never your live game."
    ),
}


class StepError(Exception):
    """A step failed; the message says which and why. Never contains the API key."""


class Client:
    def __init__(self, api_key: str) -> None:
        self._key = api_key

    def redact(self, text: str) -> str:
        return text.replace(self._key, "<ROBLOX_API_KEY>") if self._key else text

    def request(self, method: str, url: str, body: bytes | None = None,
                content_type: str | None = None) -> dict:
        headers = {"x-api-key": self._key, "Accept": "application/json"}
        if content_type:
            headers["Content-Type"] = content_type
        for attempt in range(1, ATTEMPTS + 1):
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=120) as response:
                    raw = response.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as error:
                text = self.redact(error.read().decode("utf-8", errors="replace")).strip()
                if error.code in RETRY_STATUSES and attempt < ATTEMPTS:
                    wait = _retry_after(error) or 2**attempt
                    print(f"  {method} {url} -> HTTP {error.code}; retrying in {wait}s")
                    time.sleep(wait)
                    continue
                raise StepError(
                    f"{method} {url}\n  HTTP {error.code} {error.reason}\n"
                    f"  response body: {text[:4000] or '(empty)'}\n  {_hint(error.code)}"
                ) from None
            except urllib.error.URLError as error:
                if attempt < ATTEMPTS:
                    print(f"  {method} {url} -> {error.reason}; retrying in {2**attempt}s")
                    time.sleep(2**attempt)
                    continue
                raise StepError(f"{method} {url}\n  network error: {error.reason}") from None
            try:
                return json.loads(raw) if raw.strip() else {}
            except json.JSONDecodeError:
                raise StepError(f"{method} {url}\n  response is not JSON: {self.redact(raw)[:4000]}") from None
        raise AssertionError("unreachable")


def _retry_after(error: urllib.error.HTTPError) -> int | None:
    value = error.headers.get("Retry-After") if error.headers else None
    return int(value) if value and value.isdigit() else None


def _hint(status: int) -> str:
    return {
        400: "Hint: the place file or request body was rejected.",
        401: "Hint: the key is invalid, expired, lacks a scope, or your IP is not in its Accepted IP Addresses.",
        403: "Hint: the key lacks a scope for this experience (universe-places:write, "
        "universe.place.luau-execution-session:write), or the place cannot be saved to.",
        404: "Hint: check ROBLOX_UNIVERSE_ID and ROBLOX_TEST_PLACE_ID.",
        409: "Hint: ROBLOX_TEST_PLACE_ID is not a place in ROBLOX_UNIVERSE_ID.",
        429: "Hint: rate limited, or ten tasks are already running on this place.",
    }.get(status, "Hint: see the response body above.")


def build_place(out_path: Path) -> None:
    rojo = shutil.which("rojo")
    if rojo is None:
        raise StepError("rojo is not on PATH. Run the setup script (scripts/setup.ps1 or scripts/setup.sh).")
    if not (ROOT / "DevPackages").is_dir():
        raise StepError("DevPackages/ is missing, so the place would have no Jest. Run the setup script.")
    print(f"Building test.project.json -> {out_path}")
    result = subprocess.run([rojo, "build", "test.project.json", "-o", str(out_path)], cwd=ROOT,
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise StepError(f"rojo build failed:\n{result.stdout}{result.stderr}")
    size = out_path.stat().st_size
    print(f"  built {size:,} bytes")
    if size > MAX_PLACE_BYTES:
        raise StepError(f"The place is {size:,} bytes; the Place Publishing API accepts at most {MAX_PLACE_BYTES:,}.")


def task_body() -> bytes:
    return json.dumps({"script": TASK_SCRIPT, "timeout": "300s"}).encode("utf-8")


def print_logs(client: Client, task_path: str) -> None:
    url = f"{API}/cloud/v2/{task_path}/logs?view=STRUCTURED&maxPageSize=10000"
    page_token = ""
    print("----- task logs -----")
    count = 0
    while True:
        page = client.request("GET", url + (f"&pageToken={page_token}" if page_token else ""))
        for chunk in page.get("luauExecutionSessionTaskLogs", []):
            for entry in chunk.get("structuredMessages", []):
                kind = entry.get("messageType", "OUTPUT")
                prefix = "" if kind in ("OUTPUT", "MESSAGE_TYPE_UNSPECIFIED") else f"[{kind}] "
                print(prefix + client.redact(entry.get("message", "")))
                count += 1
        page_token = page.get("nextPageToken", "")
        if not page_token:
            break
    if count == 0:
        print("(the task printed nothing)")
    print("----- end of task logs -----")


def run(client: Client, universe: str, place: str, place_file: Path) -> int:
    upload_url = f"{API}/universes/v1/{universe}/places/{place}/versions?versionType=Saved"
    print(f"Saving the place as a new version of place {place} (not published)")
    uploaded = client.request("POST", upload_url, place_file.read_bytes(), "application/octet-stream")
    version = uploaded.get("versionNumber")
    if version is None:
        raise StepError(f"POST {upload_url}\n  no versionNumber in the response: {client.redact(json.dumps(uploaded))}")
    print(f"  saved version {version}")

    create_url = f"{API}/cloud/v2/universes/{universe}/places/{place}/versions/{version}/luau-execution-session-tasks"
    task = client.request("POST", create_url, task_body(), "application/json")
    task_path = task.get("path")
    if not task_path:
        raise StepError(f"POST {create_url}\n  no path in the response: {client.redact(json.dumps(task))}")
    print(f"Created task {task_path}")

    deadline = time.monotonic() + POLL_DEADLINE_SECONDS
    state = task.get("state", "QUEUED")
    while state in ("QUEUED", "PROCESSING", "STATE_UNSPECIFIED"):
        if time.monotonic() > deadline:
            raise StepError(f"Task {task_path} was still {state} after {POLL_DEADLINE_SECONDS}s.")
        time.sleep(POLL_SECONDS)
        task = client.request("GET", f"{API}/cloud/v2/{task_path}")
        new_state = task.get("state", "STATE_UNSPECIFIED")
        if new_state != state:
            print(f"  task state: {new_state}")
        state = new_state

    print_logs(client, task_path)

    if state != "COMPLETE":
        error = task.get("error") or {}
        print(f"FAILED: the task ended {state}: {error.get('code', '?')}: {client.redact(error.get('message', ''))}")
        if error.get("code") == "DEADLINE_EXCEEDED":
            print("The specs took longer than the 5 minute task limit.")
        return 1

    results = (task.get("output") or {}).get("results") or []
    summary = results[0] if results and isinstance(results[0], dict) else None
    if summary is None:
        print(f"FAILED: the task returned no summary: {json.dumps(results)[:2000]}")
        return 1
    print(
        f"Jest: {summary.get('passed')} passed, {summary.get('failed')} failed, "
        f"{summary.get('failedSuites')} suite(s) failed, {summary.get('total')} total"
    )
    if summary.get("ok") is True:
        print("PASSED")
        return 0
    print(f"FAILED: {summary.get('message')}")
    return 1


def dry_run(universe: str, place: str, place_file: Path) -> int:
    size = place_file.stat().st_size
    task_bytes = len(task_body())
    task_path = f"universes/{universe}/places/{place}/versions/<version>/luau-execution-sessions/<session>/tasks/<task>"
    print("Dry run: these requests would be sent, each with an x-api-key header (not shown):")
    print(f"  1. POST {API}/universes/v1/{universe}/places/{place}/versions?versionType=Saved")
    print(f"       body: {size:,} bytes, application/octet-stream (the built place); returns versionNumber")
    print(f"  2. POST {API}/cloud/v2/universes/{universe}/places/{place}/versions/<version>/luau-execution-session-tasks")
    print(f"       body: {task_bytes:,} bytes, application/json (task script below, timeout 300s); returns the task path")
    print(f"  3. GET  {API}/cloud/v2/{task_path}")
    print(f"       every {POLL_SECONDS}s until state is COMPLETE, FAILED or CANCELLED (gives up after {POLL_DEADLINE_SECONDS}s)")
    print(f"  4. GET  {API}/cloud/v2/{task_path}/logs?view=STRUCTURED&maxPageSize=10000")
    print("       repeated with pageToken until there is no nextPageToken")
    print("Task script:")
    for line in TASK_SCRIPT.splitlines():
        print(f"    {line}")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        # Jest prints symbols such as the bullet; a Windows console code page cannot encode them.
        # Line buffering keeps stdout and stderr in order when CI pipes them.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace", line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true",
                        help="build the place and print the requests without sending any")
    args = parser.parse_args()

    env = {name: os.environ.get(name, "").strip() for name in ENV_HELP}
    missing = [name for name, value in env.items() if not value]
    if missing and not args.dry_run:
        print(f"Missing environment variable(s): {', '.join(missing)}", file=sys.stderr)
        for name in missing:
            print(f"  {name}: {ENV_HELP[name]}", file=sys.stderr)
        print("Then run: python scripts/test-cloud.py  (or --dry-run to see the requests first)", file=sys.stderr)
        return 2

    universe = env["ROBLOX_UNIVERSE_ID"] or "<ROBLOX_UNIVERSE_ID>"
    place = env["ROBLOX_TEST_PLACE_ID"] or "<ROBLOX_TEST_PLACE_ID>"
    for name in ("ROBLOX_UNIVERSE_ID", "ROBLOX_TEST_PLACE_ID"):
        if env[name] and not env[name].isdigit():
            print(f"{name} must be a number, got {env[name]!r}", file=sys.stderr)
            return 2

    client = Client(env["ROBLOX_API_KEY"])
    with tempfile.TemporaryDirectory(prefix="test-cloud-") as tmp:
        place_file = Path(tmp) / "test.rbxl"
        try:
            build_place(place_file)
            if args.dry_run:
                return dry_run(universe, place, place_file)
            return run(client, universe, place, place_file)
        except StepError as error:
            print(f"FAILED: {client.redact(str(error))}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    sys.exit(main())
