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

- Only accept a PR that makes an existing check catch more real problems, removes false positives, or adds a new check in the spirit of the plugin's goals outlined in `README.rst`. Reject it otherwise, and ask the maintainer if unsure.
- Review new PRs and those updated since the last review. For updates, check that every requested change was made.
- Run the full test suite on the PR in a separate worktree, and check that its new tests fail with `main`'s `bugbear.py`.
- Run `main` and the PR on edge cases beyond the PR's own tests, and look for new false positives and newly missed problems. If a report depends on runtime behaviour, run the code to confirm it.
- For control flow changes (e.g. B031, B909), also compare both versions on randomly generated code, using a script that follows every path to work out the right answer.
- When requesting changes, include a minimal example, the cause, a tested fix if there is one, and ask for a regression test. Say which notes don't block the merge.
- If merge conflicts are the only thing blocking an approved PR, merge `main` into the contributor's branch, fix them, push, and merge once CI passes. Combine changelog entries under `UNRELEASED`.
- Conflicts in code can be fixed too, as long as the fix doesn't change the functionality the PR or commit aims to achieve and the tests prove that it works. The exception is a bug found along the way, which can be fixed as well.

## Release

- Move the `UNRELEASED` entries in `README.rst` under a new calver (`YY.M.D`) heading, checking merged PRs for notable changes that were missed.
- Bump `__version__` in `bugbear.py` to the same calver and push that commit.
- Cut a new GitHub release with the changelog as the notes; publishing it triggers the PyPI upload workflow.
