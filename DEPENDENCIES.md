# Project dependencies and fresh setup

This project combines Python scripts, the Tidal downloader, Mixxx, and local music files. The repository contains tools and documentation only; it does not include audio, a Mixxx database, Tidal credentials, or personal request history.

## Required

- **Python 3.9 or newer.** The scripts use the Python standard library for SQLite, HTTP, playlist files, JSON, and command-line handling. The only third-party Python package currently used is **Mutagen**, for reading audio metadata.
- **Mixxx.** The crate and request scripts update Mixxx's local SQLite database, normally `~/.mixxx/mixxxdb.sqlite`. Mixxx should be installed and launched at least once so this database exists.
- **A local Tidal music library.** The default is `~/Music/Tidal`; set `PNCJ_TIDAL_ROOT` to use another directory. Keep the playlist folders and their audio together when moving the library.
- **A Mixxx database.** The Linux default is `~/.mixxx/mixxxdb.sqlite`; set `MIXXX_DB_PATH` to the actual database path on another OS or custom installation. Launch Mixxx once before syncing so it creates the database.

Install the Python package in an isolated environment from the project root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` lists only Mutagen. The scripts use Python's built-in `sqlite3` and `urllib` modules; they do not require the third-party Python package named `requests`. `request-desk.py` imports the local `dj-request-bridge/requests.py` script.

## Required for Tidal search and downloads

- **`tdl` command-line client** installed and available on `PATH` (the scripts also check `~/.local/bin/tdl`).
- **A Tidal account and an authenticated `tdl` login.** Run `tdl login` on the computer where the scripts will run. Tidal catalog scripts read the token managed by `tdl` from `~/.tdl/token.json`; never copy that file into the repository, a backup shared publicly, or another user's setup.
- **Internet access** for Tidal catalog search and downloads.

If search returns HTTP 401, refresh the Tidal login with `tdl login`, then retry the request. The request remains in the local queue when search fails.

## Required only for audio validation

- **FFmpeg**, with the `ffmpeg` executable available on `PATH`. The `pncj-*/validate-audio.py` scripts and some playlist builders use it to decode and check audio files. The request desk and playlist sync do not need FFmpeg.

## Optional tools

- **`yt-dlp`** can inspect YouTube or YouTube Music playlist metadata when building a set from an external playlist. It is not called by the committed project scripts and is not needed for Tidal downloads or Mixxx sync.

## Fresh-computer checklist

1. Install Python 3.9+, Mixxx, and (if validating audio) FFmpeg.
2. Create the Python environment above and install `requirements.txt`.
3. Install `tdl` if using Tidal search/download, then sign in with `tdl login`.
4. Transfer or mount your own audio library and playlist folders separately. Git intentionally excludes the audio, M3U/M3U8 playlists, Mixxx database, request archive, and generated reports. Keep the library folder structure intact so playlist paths continue to resolve.
5. Set `PNCJ_TIDAL_ROOT` and `MIXXX_DB_PATH` if the defaults do not match that computer. Run `tdl login` locally; do not copy the token file between computers or users.
6. Read `AGENTS.md`, `PLAYLIST-WORKFLOW.md`, and `dj-request-bridge/README.md` before running any workflow that downloads audio or changes playlists or the Mixxx database.

The sync and import commands make timestamped backups of the Mixxx database before changing it. Sync updates every `pncj-*` playlist/crate and can promote a staged request track into the permanent library. `mixxx-crates/create-crates.py` is deprecated; use `python3 dj-request-bridge/requests.py sync`.
