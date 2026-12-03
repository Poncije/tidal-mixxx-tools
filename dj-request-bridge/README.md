# Mixxx requests

The helper keeps a request queue and staging archive, searches Tidal for each gig request, and updates the Mixxx crate and playlist named `requests`. It does not recommend existing Mixxx library matches; select the Tidal recording you want to import.

## Interactive request desk

Start the continuous request prompt in a terminal:

```sh
python3 dj-request-bridge/request-desk.py
```

Enter an artist, a song, or both, choose the matching Tidal result by number, and the script imports the selected recording into the request archive and `requests` crate. Either field may be blank; at least one is required. It then returns to `READY FOR NEXT REQUEST`. Type `q` at the artist prompt to close the desk.

## Gig workflow

Run these commands from the repository root:

```sh
python3 dj-request-bridge/requests.py add "Mark Morrison" "Return of the Mack"
python3 dj-request-bridge/requests.py search 1
python3 dj-request-bridge/requests.py download 1 305372
```

`search` displays Tidal track IDs, versions, albums, and durations. Choose the matching recording, then pass its ID to `download`. The helper uses `tdl` and imports the selected file into `~/Music/Tidal/requests/Artist/Album/`.

Other commands:

```sh
python3 dj-request-bridge/requests.py list
python3 dj-request-bridge/requests.py import 1 "/path/to/audio-file.flac"
python3 dj-request-bridge/requests.py new-playlist "pncj-signature-essentials"
python3 dj-request-bridge/requests.py sync
```

`import` is available for an audio file you already have. Each import backs up the Mixxx database, adds or updates the `requests` crate, and rebuilds `~/Music/Tidal/requests/requests.m3u8`. The durable request history is `~/Music/Tidal/requests/requests.json`. Mixxx may need a restart to show crate changes made while it is open.

`new-playlist` creates a `pncj-<slug>/` folder and a matching `<crate-name>.m3u8` file containing `#EXTM3U`. Sync discovers these `pncj-*` folders and merges their playlist entries with the matching Mixxx crate, creating the crate if needed. Add tracks to either the M3U8 or crate and sync again. Sync merges additions; removing a track from only one side does not remove it from the other.

Tidal catalog search is performed using the account token already managed by `tdl`. The helper uses `tdl` for the download; if Tidal changes its catalog or authentication behavior, refresh your `tdl` login and retry.
