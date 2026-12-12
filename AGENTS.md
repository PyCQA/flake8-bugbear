# AGENTS.md

## Commands

- `tox` — run the full test suite
- If `tox` isn't installed, use a throwaway venv at `/tmp/tf` (no need to ask): `python3 -m venv /tmp/tf && /tmp/tf/bin/pip install -e . pytest hypothesis hypothesmith`, then `PATH=/tmp/tf/bin:$PATH python -m pytest -q tests`. `/tmp/tf/bin` must be on `PATH` or `test_selfclean_bugbear` fails because it can't find `flake8`.

## Code Map

- `tests` — automated tests
- `.github` — project configuration

## Conventions

- Keep distributable source in the top-level `bugbear` module.

## Reviewing PRs

- If a README changelog conflict is the only thing blocking an approved PR, merge `main` into the contributor's branch, combine the entries under `UNRELEASED`, push, and merge once CI passes.

## Release

- Move the `UNRELEASED` entries in `README.rst` under a new calver (`YY.M.D`) heading, checking merged PRs for notable changes that were missed.
- Bump `__version__` in `bugbear.py` to the same calver and push that commit.
- Cut a new GitHub release with the changelog as the notes; publishing it triggers the PyPI upload workflow.
