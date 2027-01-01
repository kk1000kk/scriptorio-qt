# Contributing

## Branches

- `main` is releasable at all times. A repository ruleset blocks a direct push.
- Make a short branch from `main` for each concern. Name it with the type and a
  short subject: `refactor/deep-modules`, `fix/portal-warning`, `build/ci`.
- Open a pull request. The CI workflow runs the tests and must pass.
- Merge, then delete the branch.

## Commits

- Write the message as `type: subject`. The types are `feat`, `fix`,
  `refactor`, `perf`, `build`, `docs`, `test` and `chore`.
- Put one concern into one commit. The tests pass after each commit.

## Tests

- Run `uv run pytest -q` before each push.
- `QT_QPA_PLATFORM=offscreen` lets the Qt tests run without a display.

## Releases

- Set the version in `pyproject.toml` on a branch, and merge it.
- Tag `main` with `v<version>`, for example `v0.6.0`. The Release workflow
  makes the packages and the GitHub release.

## Environment on NixOS

- `direnv allow`, or `nix develop path:.`, gives a shell with `uv`, a Python
  and the libraries that the PySide6 wheel needs.
- The `path:` scheme is necessary: the libgit2 in nix cannot read this
  repository, because it uses the git sha256 object format.
