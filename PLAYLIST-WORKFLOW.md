# Adding playlists and syncing with Mixxx

This guide explains how to create a `pncj-*` playlist, make its crate appear in Mixxx, and keep both sides in sync.

## What the sync connects

Each synced playlist has a folder in the Tidal library, an M3U playlist file in that folder, and a Mixxx crate with the same name. For example:

```text
Music/Tidal/
└── pncj-signature-essentials/
    └── pncj-signature-essentials.m3u8
```

The matching Mixxx crate is named `pncj-signature-essentials`. The playlist file contains paths to audio files; it does not contain the audio itself.

## Create a playlist

Open a terminal in the project directory:

```sh
cd <project-root>
python3 dj-request-bridge/requests.py new-playlist "Signature Essentials"
```

The command creates the `pncj-signature-essentials` folder and an empty `pncj-signature-essentials.m3u8` file. You can also pass the complete name, such as `pncj-signature-essentials`. The name is converted to lowercase words separated by hyphens.

The command refuses to overwrite an existing folder. Each playlist folder should contain one playlist file, named exactly like the folder. The sync script scans folders beginning with `pncj-` and uses the playlist file inside each one.

## Create the Mixxx crate

Run:

```sh
python3 dj-request-bridge/requests.py sync
```

Sync creates the matching crate in Mixxx if it does not exist yet. It also checks the other `pncj-*` playlists, updates their crates, rebuilds request archive playlists, and handles any request tracks assigned to permanent crates. Before changing the Mixxx database, it creates a timestamped database backup beside it.

If Mixxx is open, it may need to be restarted to show the new crate or refreshed count.

## Add tracks

You can add tracks from either side:

- **In Mixxx:** add tracks to the matching `pncj-*` crate, then run `python3 dj-request-bridge/requests.py sync`. Sync writes crate-only tracks into the M3U file.
- **In the M3U file:** add one audio-file path per line, then run `python3 dj-request-bridge/requests.py sync`. Relative paths are resolved from the playlist folder. Sync adds available tracks to the matching Mixxx crate.

Sync combines additions from the M3U file and the Mixxx crate. It does not treat either one as a complete replacement for the other.

If a track is in the temporary `requests` archive and you add it to a `pncj-*` crate, sync promotes it: it verifies a permanent copy in the main Tidal library, updates the Mixxx crate and playlist, and then removes the staged request copy. If promotion cannot be completed, the request copy is kept for a later retry.

## Remove tracks

To remove a track from a permanent playlist, remove it from both the Mixxx crate and the M3U file before syncing. If it remains in either place, sync will add it back to the other. Removing a track from a crate or M3U does not delete its audio file from the library.

For the temporary `requests` crate, deleting an audio file from the `requests` folder and running sync removes its entry from that crate. Other library records and audio files are left alone.

## Check the result

After sync, check its output for the crate name and track count. The M3U files remain in their playlist folders and use relative paths so the library can be moved to another computer, provided the Tidal folder structure stays together.

Run the commands from the repository root (or adjust the script path). The library defaults to `~/Music/Tidal`; set `PNCJ_TIDAL_ROOT` and `MIXXX_DB_PATH` for other locations. See [DEPENDENCIES.md](DEPENDENCIES.md) before migrating.
