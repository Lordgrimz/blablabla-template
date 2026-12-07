# Security policy

## Reporting a vulnerability

Please report security problems privately through GitHub: open the **Security** tab of this repository and choose **Report a vulnerability** ([direct link](https://github.com/Lordgrimz/roblox-game-template/security/advisories/new)). Do not open a public issue.

Include what an exploiter can do, the steps or code to reproduce it, and the file and line involved if you know them. You can expect a first reply within 7 days.

## What is in scope

This is a template that other games copy, so a flaw here repeats in every game built from it. In scope:

- Server code a client can reach: remote handlers, argument validation, rate limits (`src/server/`).
- Player data handling: saving, session locking, migrations (`DataService`).
- Anything in `src/shared/` or `ReplicatedStorage` that leaks server-only data to clients.
- The CI workflow and the setup scripts.

Out of scope: vulnerabilities in Roblox itself or in third-party Wally packages. Report those to Roblox or to the package's maintainers.

## Supported versions

Only the latest commit on `main` is supported. Games made from the template own their copy; apply fixes from here to your game yourself.
