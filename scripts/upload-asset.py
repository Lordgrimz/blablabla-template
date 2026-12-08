#!/usr/bin/env python3
"""Upload an FBX built in blender/out/ to Roblox as a Model asset through Open Cloud.

Creates a new Model asset (a package holding one MeshPart per mesh), or with --asset-id
uploads a new version of one you made before. Waits for Roblox to finish processing and
prints the asset ID. Insert it in Studio from Toolbox > Inventory > My Packages.

Usage:
    python scripts/upload-asset.py blender/out/crate.fbx --name "Wooden Crate"
    python scripts/upload-asset.py blender/out/crate.fbx --asset-id 1234567890   new version
    python scripts/upload-asset.py blender/out/crate.fbx --name Crate --dry-run  send nothing

Environment:
    ROBLOX_API_KEY            Open Cloud API key with the Assets API system, Read and Write
    ROBLOX_CREATOR_USER_ID    your user ID, to own the asset yourself, or
    ROBLOX_CREATOR_GROUP_ID   a group ID, for a group-owned asset (give exactly one)

Exit codes: 0 uploaded, 1 a step failed, 2 bad arguments or missing env vars.
Python 3 standard library only. Follows Roblox's Open Cloud "Usage guide for assets".
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = "https://apis.roblox.com/assets/v1"
MAX_BYTES = 20 * 1024 * 1024  # "file size up to 20 MB" per create or update call
MAX_DESCRIPTION = 1000
POLL_SECONDS = 2
POLL_DEADLINE_SECONDS = 5 * 60
RETRY_STATUSES = {429, 500, 502, 503, 504}
ATTEMPTS = 4

ENV_HELP = {
    "ROBLOX_API_KEY": (
        "Creator Dashboard > Open Cloud > API Keys > Create API Key. Under Access Permissions add "
        "the Assets API system with Read and Write."
    ),
    "ROBLOX_CREATOR_USER_ID": "the number in your profile URL (roblox.com/users/<id>/profile).",
    "ROBLOX_CREATOR_GROUP_ID": "the number in the group's URL (roblox.com/communities/<id>/...).",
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
                    print(f"  {method} {url} -> HTTP {error.code}; retrying in {2**attempt}s")
                    time.sleep(2**attempt)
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


def _hint(status: int) -> str:
    return {
        400: "Hint: Roblox rejected the file or the request fields (see the body above).",
        401: "Hint: the key is invalid or expired, or your IP is not in its Accepted IP Addresses.",
        403: "Hint: the key lacks the Assets API (Read and Write), or cannot act for that creator.",
        404: "Hint: check --asset-id.",
        429: "Hint: rate limited; try again later.",
    }.get(status, "Hint: see the response body above.")


def multipart(request_json: dict, file_path: Path) -> tuple[bytes, str]:
    """The two form fields the Assets API takes: `request` (JSON text) and `fileContent`."""
    boundary = uuid.uuid4().hex
    parts = [
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="request"\r\n\r\n'
        f"{json.dumps(request_json)}\r\n".encode("utf-8"),
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="fileContent"; filename="{file_path.name}"\r\n'
        "Content-Type: model/fbx\r\n\r\n".encode("utf-8"),
        file_path.read_bytes(),
        f"\r\n--{boundary}--\r\n".encode("utf-8"),
    ]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def creator_from_env() -> dict:
    user = os.environ.get("ROBLOX_CREATOR_USER_ID", "").strip()
    group = os.environ.get("ROBLOX_CREATOR_GROUP_ID", "").strip()
    if bool(user) == bool(group):
        raise ValueError("Set exactly one of ROBLOX_CREATOR_USER_ID or ROBLOX_CREATOR_GROUP_ID.")
    value = user or group
    if not value.isdigit():
        raise ValueError(f"The creator ID must be a number, got {value!r}.")
    return {"userId": int(value)} if user else {"groupId": int(value)}


def build_request(args: argparse.Namespace, creator: dict) -> tuple[str, str, dict]:
    if args.asset_id:
        body = {"assetId": int(args.asset_id), "assetType": "Model",
                "creationContext": {"creator": creator}}
        return "PATCH", f"{API}/assets/{args.asset_id}", body
    body = {"assetType": "Model", "displayName": args.name, "description": args.description,
            "creationContext": {"creator": creator}}
    return "POST", f"{API}/assets", body


def wait_for_operation(client: Client, operation: dict) -> dict:
    path = operation.get("path", "")
    if operation.get("done"):
        return operation
    if not path.startswith("operations/"):
        raise StepError(f"Unexpected response, no operation path: {json.dumps(operation)[:2000]}")
    deadline = time.monotonic() + POLL_DEADLINE_SECONDS
    while time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
        operation = client.request("GET", f"{API}/{path}")
        if operation.get("done"):
            return operation
        print("  processing...")
    raise StepError(f"Roblox did not finish processing within {POLL_DEADLINE_SECONDS}s ({path}).")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("file", type=Path, help="the .fbx to upload, usually in blender/out/")
    parser.add_argument("--name", help="display name for a new asset")
    parser.add_argument("--description", default="", help=f"up to {MAX_DESCRIPTION} characters")
    parser.add_argument("--asset-id", help="upload a new version of this existing Model asset")
    parser.add_argument("--dry-run", action="store_true", help="print the request, send nothing")
    args = parser.parse_args()

    problems = []
    if args.file.suffix.lower() != ".fbx":
        problems.append("Only .fbx files can be uploaded and later updated; export with roblox_assets.export_fbx.")
    if not args.file.is_file():
        problems.append(f"{args.file} does not exist. Run the Blender build script first.")
    elif args.file.stat().st_size > MAX_BYTES:
        problems.append(f"{args.file} is {args.file.stat().st_size:,} bytes; the limit is {MAX_BYTES:,}.")
    if args.asset_id and not args.asset_id.isdigit():
        problems.append("--asset-id must be a number.")
    if not args.asset_id and not args.name:
        problems.append("Give --name for a new asset, or --asset-id to update one.")
    if len(args.description) > MAX_DESCRIPTION:
        problems.append(f"--description is over {MAX_DESCRIPTION} characters.")
    api_key = os.environ.get("ROBLOX_API_KEY", "").strip()
    try:
        creator = creator_from_env()
    except ValueError as error:
        if not args.dry_run:
            problems.append(str(error))
        creator = {"userId": "<ROBLOX_CREATOR_USER_ID>"}
    if not api_key and not args.dry_run:
        problems.append("ROBLOX_API_KEY is not set.")
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        print("\nWhere to find the values:", file=sys.stderr)
        for name, help_text in ENV_HELP.items():
            print(f"  {name}: {help_text}", file=sys.stderr)
        return 2

    method, url, request_json = build_request(args, creator)
    if args.dry_run:
        print(f"{method} {url}")
        print("  x-api-key: <ROBLOX_API_KEY>")
        print(f"  request: {json.dumps(request_json)}")
        print(f"  fileContent: {args.file} ({args.file.stat().st_size:,} bytes, model/fbx)")
        return 0

    client = Client(api_key)
    try:
        print(f"Uploading {args.file} ({args.file.stat().st_size:,} bytes)")
        body, content_type = multipart(request_json, args.file)
        operation = wait_for_operation(client, client.request(method, url, body, content_type))
        if operation.get("error"):
            raise StepError(f"Roblox rejected the asset: {json.dumps(operation['error'])}")
        asset_id = (operation.get("response") or {}).get("assetId") or args.asset_id
        print(f"Done. Model asset ID: {asset_id}")
        print("Insert it in Studio from Toolbox > Inventory > My Packages.")
        return 0
    except StepError as error:
        print(f"error: {client.redact(str(error))}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
