# Project Status

Updated: 2026-12-03

## Goal

Package the Tidal–Mixxx project as a portable, machine-readable Codex project while preserving its privacy and local-library safeguards.

## Changes in This Handoff

- Added `codex-project.json` as a machine-readable project manifest covering identity, layout, setup, configuration, commands, and data boundaries.
- Added `project_config.py` with `PNCJ_TIDAL_ROOT` and `MIXXX_DB_PATH` configuration and home-directory defaults; updated request, legacy import, and playlist research scripts to use shared paths and a locally authenticated `tdl` client.
- Deprecated `mixxx-crates/create-crates.py` for routine use and updated project/agent instructions, setup guides, and command examples.

## Checks and Results

- JSON parsing, Python compilation sanity checks, and `git diff --check` passed during implementation review.
- Repository identity, `main` → `origin/main`, private visibility, and GitHub CLI authentication were checked for this sync.
- Staged scope is limited to project scripts, agent configuration, manifest, and documentation; media, M3U/M3U8 playlists, Mixxx databases/backups, Tidal credentials, request history, and generated outputs remain excluded.
- No full test suite was requested or run.

## Remaining Issues

- Each target computer needs its own `tdl login`; account tokens are not part of the project.
- Set `PNCJ_TIDAL_ROOT` and `MIXXX_DB_PATH` on installations that do not use the documented defaults; audio and private playlists transfer separately from Git.

## Next Step

Install the project through Codex on a target computer, configure local paths and `tdl` authentication, then verify the documented playlist workflow there.
