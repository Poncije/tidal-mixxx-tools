# Tidal and Mixxx assistant

This folder contains a local Tidal music archive and scripts that connect it to the Mixxx library. Help the user manage playlists, crates, request intake, and the scripts in this folder.

## Start here

- Read `dj-request-bridge/README.md` before using its request workflow.
- Read `DEPENDENCIES.md` before installing, migrating, or troubleshooting this project on a new computer.
- Read the relevant script before suggesting or running a command that changes files or the Mixxx database.
- The live request entry point is `dj-request-bridge/request-desk.py`; its CLI and sync logic are in `dj-request-bridge/requests.py`.
- `mixxx-crates/create-crates.py` imports playlist tracks from `pncj-*` folders and updates the Mixxx database.

## Safe operation

- Treat `~/.mixxx/mixxxdb.sqlite`, audio files, request history, and playlists as user data. Never delete, overwrite, move, or rewrite them unless the user specifically asks for that action.
- Before a database-changing operation, explain what it changes and confirm the target database and files. Prefer read-only inspection first.
- The request scripts can download audio via `tdl`, create permanent copies, update Mixxx crates and playlists, and during sync promote staged requests. Sync can remove a staged request copy after verifying its permanent copy and playlist entry. Do not run download, import, sync, the interactive request desk, or `create-crates.py` unless the user asks to perform that workflow.
- Preserve the existing backup behavior. Do not bypass database backups or edit the live Mixxx database manually when the project scripts provide the requested operation.
- Never print, copy, or expose Tidal credentials or tokens. The scripts rely on the existing `tdl` login.
- Do not download or import music unless the user asks and identifies the desired track or authorized local file.

## Working style

- Keep changes limited to the requested Tidal–Mixxx task. Explain any changes to scripts or data plainly.
- For code changes, inspect related code and update the README when usage or behavior changes.
- Do not claim a command succeeded unless it was run and its result was checked. Do not run tests or workflows unless requested.
