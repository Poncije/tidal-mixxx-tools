# Tidal and Mixxx tools

Local Python tools for organizing Tidal-derived audio in a personal music library and keeping selected playlists and crates available in Mixxx.

This repository is for **tooling and documentation**. It is not a backup or distribution copy of the music library. Audio, personal request history, generated reports, and local Mixxx database files are intentionally excluded from Git.

## Components

- `dj-request-bridge/` — interactive DJ request desk and CLI for recording requests, searching the Tidal catalog through the existing `tdl` login, downloading a selected track, and importing authorized local audio into Mixxx. See its [README](dj-request-bridge/README.md).
- `mixxx-crates/create-crates.py` — **deprecated legacy bulk importer**, retained for historical recovery only. Do not use for routine updates; use `python3 dj-request-bridge/requests.py sync` instead.
- `pncj-*/` — playlist-building, track-finding, and validation scripts for selected local sets. Personal playlist data and generated outputs are not tracked.
- `AGENTS.md` — instructions and safety boundaries for Codex working in this folder.
- `PLAYLIST-WORKFLOW.md` — plain-language steps for creating playlists and syncing them with Mixxx crates.
- `DEPENDENCIES.md` — Python packages, external tools, account setup, and fresh-install notes.
- `POPULAR-MUSIC-HISTORY.md` — decade-by-decade popular music overview for historical context and playlist research.
- `CROATIAN-MUSIC-MARKET.md` — evidence framework and research notes for Croatian and former-Yugoslav repertoire.
- `.codex/agents/` — project specialists for Tidal/Mixxx, music history, Croatian music research, and Git publishing.
- `codex-project.json` — machine-readable project summary and setup contract for Codex.
- `project_config.py` — shared machine-local paths, configurable with environment variables.

## Requirements

- Python 3.9 or newer
- Mixxx with its local database (Linux default: `~/.mixxx/mixxxdb.sqlite`)
- `mutagen` Python package for audio metadata handling
- `tdl` configured and signed in for Tidal catalog search and downloads

By default, the scripts use `~/Music/Tidal` for the library and `~/.mixxx/mixxxdb.sqlite` for Mixxx on Linux. Set `PNCJ_TIDAL_ROOT` and `MIXXX_DB_PATH` to use different locations. See [fresh setup](DEPENDENCIES.md).

## Request workflow

From the project directory:

```sh
python3 dj-request-bridge/request-desk.py
```

The command is interactive and can download audio and update request files, playlists, and the Mixxx database. Read [the request bridge guide](dj-request-bridge/README.md) and `AGENTS.md` before using it. Mixxx may need to be restarted to show database changes made while it is open.

## Safety and privacy

- Do not add music files, local database backups, account tokens, or private request history to Git.
- The scripts may change playlists, the request archive, and the Mixxx database; some workflows make backups and sync may remove a staged copy after verifying its permanent copy.
- Inspect the changes and `git status` before committing or pushing.
- Do not commit or publish generated playlist/search/download reports unless they have been reviewed and specifically intended for sharing.

## License

No license is provided yet. Ask the project owner before reusing or redistributing this code.
