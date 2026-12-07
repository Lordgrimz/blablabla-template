# Contributing

Thanks for helping improve this template. Bug reports, fixes, clearer docs and better agent skills are all welcome.

## Before you start

- For a bug, open an issue with the **Bug report** form.
- For a new feature or a change to the stack, open an issue with the **Feature request** form first. This is a template, so every addition ships to everyone who uses it; we keep it small on purpose.
- For a security problem, do not open an issue. Follow [SECURITY.md](SECURITY.md).

## Set up

Follow [First-time setup](README.md#first-time-setup) in the README. In short:

```sh
./scripts/setup.ps1        # or: bash scripts/setup.sh
```

## Make a change

1. Read [AGENTS.md](AGENTS.md). Its hard rules apply to people and AI agents alike: the server is the authority, every remote argument is validated, every file is `--!strict`.
2. Keep the change focused. One fix or feature per pull request.
3. If you change code that a doc or skill quotes (`README.md`, `AGENTS.md`, `.claude/skills/`), update the doc in the same pull request.
4. Pure logic gets a `*.spec.luau` next to it (see `src/shared/Shop.spec.luau`).

## Checks

Run this before you open a pull request. It runs the same format, lint and type checks as CI:

```sh
bash scripts/check.sh --fix     # or: ./scripts/check.ps1 -Fix
```

`--fix` formats the code first. Without it, the script only checks, like CI.

For anything that runs in Roblox (remotes, data, UI), also play-test it in Studio and say in the pull request what you tested.

## Pull requests

- Describe what changed and why, and how you tested it.
- CI must pass.
- By contributing, you agree that your contribution is licensed under the repository's [MIT-0 license](LICENSE).

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
