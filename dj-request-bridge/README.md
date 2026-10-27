# Mixxx requests

The helper keeps a permanent request queue and audio archive, then updates a Mixxx crate and playlist both named `requests`. For each gig request, it checks the Mixxx library, searches Tidal, lets you choose the exact recording, runs your existing `tdl` downloader, copies the result into the requests archive, and adds it to the Mixxx database and playlist.

## Interactive request desk

Start the continuous request prompt in a terminal:

```sh
python3 /home/poncije/Music/Tidal/dj-request-bridge/request-desk.py
```

Enter an artist, a song, or both, choose the matching Tidal result by number, and the script downloads it, stores its permanent copy, and refreshes the `requests` crate and playlist. Either field may be blank; at least one is required. It then returns to `READY FOR NEXT REQUEST`. Type `q` at the artist prompt to close the desk.

## Gig workflow

Run these commands from this folder:

```sh
python3 requests.py add "Mark Morrison" "Return of the Mack"
python3 requests.py search 1
python3 requests.py download 1 305372
```

`search` displays Tidal track IDs, versions, albums, and durations. Choose the matching recording, then pass its ID to `download`. The helper uses `tdl`, retains the downloaded file in the Tidal folder, and makes a permanent organized copy under `~/Music/Tidal/requests/Artist/Album/`.

Other commands:

```sh
python3 requests.py list
python3 requests.py find 1
python3 requests.py import 1 "/path/to/audio-file.flac"
```

`import` is available for an audio file you already have. Each import backs up the Mixxx database, adds or updates the `requests` crate, and rebuilds `~/Music/Tidal/requests/requests.m3u8`. The durable request history is `~/Music/Tidal/requests/requests.json`. Mixxx may need a restart to show crate changes made while it is open.

Tidal catalog search is performed using the account token already managed by `tdl`. The helper uses `tdl` for the download; if Tidal changes its catalog or authentication behavior, refresh your `tdl` login and retry.
