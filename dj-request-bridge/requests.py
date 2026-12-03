#!/usr/bin/env python3
"""Capture gig requests, search Tidal, and import selected recordings into Mixxx."""

import argparse
import datetime as dt
import filecmp
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from mutagen import File

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from project_config import mixxx_database, tdl_executable, tdl_token_file, tidal_root

TIDAL_ROOT = tidal_root()
STORAGE = TIDAL_ROOT / 'requests'
QUEUE = STORAGE / 'requests.json'
PROMOTIONS = ROOT / 'pending-promotions.json'
MIXxx_DB = mixxx_database()
CRATE = 'requests'
PLAYLIST = STORAGE / 'requests.m3u8'
SUPPORTED = {'.flac', '.mp3', '.m4a', '.ogg', '.opus', '.wav', '.aiff', '.aif'}
ANSI = {'bold': '\033[1m', 'cyan': '\033[96m', 'white': '\033[97m',
        'yellow': '\033[93m', 'green': '\033[92m', 'dim': '\033[2m', 'reset': '\033[0m'}


def color(text, *styles):
    """Add readable terminal colors, while keeping redirected output plain."""
    if not sys.stdout.isatty() or 'NO_COLOR' in os.environ:
        return str(text)
    return ''.join(ANSI[style] for style in styles) + str(text) + ANSI['reset']


def load_queue():
    if not QUEUE.exists():
        return []
    return json.loads(QUEUE.read_text(encoding='utf-8'))


def save_queue(items):
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    temp = QUEUE.with_suffix('.json.tmp')
    temp.write_text(json.dumps(items, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(QUEUE)


def get_request(items, request_id):
    for item in items:
        if item['id'] == request_id:
            return item
    raise SystemExit(f'No request #{request_id}. Run "list" to see the queue.')


def db_connect():
    if not MIXxx_DB.is_file():
        raise SystemExit(f'Mixxx database not found: {MIXxx_DB}')
    return sqlite3.connect(MIXxx_DB, timeout=20)


def update_m3u(connection):
    paths = sorted(
        (path for path in STORAGE.rglob('*') if path.is_file() and path.suffix.casefold() in SUPPORTED),
        key=lambda path: str(path).casefold(),
    )
    PLAYLIST.write_text('#EXTM3U\n' + ''.join(
        os.path.relpath(path, PLAYLIST.parent) + '\n' for path in paths
    ), encoding='utf-8')
    return paths


def update_folder_playlists():
    """Write a local playlist in each archive folder containing audio files."""
    folders = {}
    for path in STORAGE.rglob('*'):
        if path.is_file() and path.suffix.casefold() in SUPPORTED:
            folders.setdefault(path.parent, []).append(path)
    for folder, tracks in folders.items():
        playlist = folder / 'requests.m3u8'
        playlist.write_text('#EXTM3U\n' + ''.join(
            track.name + '\n' for track in sorted(tracks, key=lambda p: p.name.casefold())
        ), encoding='utf-8')
    return len(folders)


def playlist_entries(playlist):
    entries = []
    for line in playlist.read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        path = Path(line).expanduser()
        if not path.is_absolute():
            path = playlist.parent / path
        entries.append(path.resolve())
    return entries


def make_playlist_portable(playlist, entries, crate_only_tracks=(), replacements=None, omit_paths=()):
    """Keep playlist paths portable and include permanent copies from Mixxx crates."""
    replacements = replacements or {}
    source_lines = playlist.read_text(encoding='utf-8-sig').splitlines()
    rewritten = ['#EXTM3U']
    index = 0
    for line in source_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            if stripped and stripped != '#EXTM3U':
                rewritten.append(line)
            continue
        path = entries[index]
        index += 1
        path = replacements.get(str(path.resolve()), path)
        if str(entries[index - 1].resolve()) in omit_paths:
            if rewritten and rewritten[-1].startswith('#EXTINF:'):
                rewritten.pop()
            continue
        rewritten.append(os.path.relpath(path, playlist.parent))
    for path, artist, title, duration in crate_only_tracks:
        rewritten.append(f'#EXTINF:{round(duration or 0)},{artist or "Unknown artist"} - {title or path.stem}')
        rewritten.append(os.path.relpath(path, playlist.parent))
    temporary = playlist.with_suffix(playlist.suffix + '.tmp')
    temporary.write_text('\n'.join(rewritten) + '\n', encoding='utf-8')
    temporary.replace(playlist)


def ensure_library_track(connection, path):
    audio = File(path)
    if audio is None or not getattr(audio, 'info', None):
        raise ValueError(f'Could not read audio metadata from {path}')
    connection.execute('''INSERT OR IGNORE INTO track_locations
        (location,filename,directory,filesize,fs_deleted,needs_verification) VALUES(?,?,?,?,0,0)''',
        (str(path), path.name, str(path.parent), path.stat().st_size))
    location_id = connection.execute('SELECT id FROM track_locations WHERE location=?', (str(path),)).fetchone()[0]
    connection.execute('UPDATE track_locations SET fs_deleted=0,needs_verification=0 WHERE id=?', (location_id,))
    track = connection.execute('SELECT id FROM library WHERE location=?', (location_id,)).fetchone()
    if track:
        connection.execute('UPDATE library SET mixxx_deleted=0 WHERE id=?', (track[0],))
        return track[0]

    def tag(key):
        return '; '.join(str(value) for value in audio.get(key, []))

    return connection.execute('''INSERT INTO library
        (artist,title,album,year,genre,tracknumber,location,duration,bitrate,samplerate,channels,mixxx_deleted,played,header_parsed,filetype,album_artist,composer,comment)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,0,0,1,?,?,?,?)''',
        (tag('artist') or (path.parent.parent.name if path.parent.parent != TIDAL_ROOT else ''),
         tag('title') or path.stem, tag('album'), tag('date'), tag('genre'), tag('tracknumber'), location_id,
         audio.info.length, round(getattr(audio.info, 'bitrate', 0) / 1000), audio.info.sample_rate,
         audio.info.channels, path.suffix[1:], tag('albumartist'), tag('composer'), tag('comment'))).lastrowid


def permanent_copy(source):
    """Copy a request-stage track into the artist/album library, never moving it."""
    source = source.resolve(strict=True)
    if not source.is_relative_to(STORAGE.resolve()):
        raise ValueError(f'Expected a file inside the request archive: {source}')
    audio = File(source)
    if audio is None or not getattr(audio, 'info', None):
        raise ValueError(f'Could not read audio metadata from {source}')

    def tag(key):
        return '; '.join(str(value) for value in audio.get(key, []))

    artist = tag('artist') or source.parent.parent.name or 'Unknown Artist'
    album = tag('album') or source.parent.name or 'Singles'
    safe = lambda value: re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', value).strip(' .')
    destination_dir = TIDAL_ROOT / (safe(artist) or 'Unknown Artist') / (safe(album) or 'Singles')
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / source.name
    if destination.exists():
        if filecmp.cmp(destination, source, shallow=False):
            return destination
        counter = 2
        while True:
            candidate = destination_dir / f'{source.stem} (request {counter}){source.suffix}'
            if not candidate.exists():
                destination = candidate
                break
            if filecmp.cmp(candidate, source, shallow=False):
                return candidate
            counter += 1
    temporary = destination.with_name(destination.name + f'.{os.getpid()}.part')
    shutil.copy2(source, temporary)
    if not filecmp.cmp(temporary, source, shallow=False):
        temporary.unlink(missing_ok=True)
        raise OSError(f'Copied file did not verify: {destination}')
    os.replace(temporary, destination)
    return destination


def load_pending_promotions():
    if not PROMOTIONS.is_file():
        return []
    return json.loads(PROMOTIONS.read_text(encoding='utf-8'))


def save_pending_promotions(items):
    if not items:
        PROMOTIONS.unlink(missing_ok=True)
        return
    temporary = PROMOTIONS.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(items, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(PROMOTIONS)


def record_pending_promotion(items, source, destination, crate):
    source, destination = str(source.resolve()), str(destination.resolve())
    existing = next((item for item in items if item['source'] == source), None)
    record = {'source': source, 'destination': destination, 'crate': crate}
    if existing:
        existing.update(record)
        result = existing
    else:
        items.append(record)
        result = record
    save_pending_promotions(items)
    return result


def apply_promotion_to_database(connection, item):
    source = Path(item['source'])
    destination = Path(item['destination'])
    if not destination.is_file():
        raise FileNotFoundError(f'Permanent copy is missing: {destination}')
    permanent_id = ensure_library_track(connection, destination)
    connection.execute('INSERT OR IGNORE INTO crates(name) VALUES(?)', (item['crate'],))
    target_crate_id = connection.execute('SELECT id FROM crates WHERE name=?', (item['crate'],)).fetchone()[0]
    connection.execute('INSERT OR IGNORE INTO crate_tracks(crate_id,track_id) VALUES(?,?)', (target_crate_id, permanent_id))
    location = connection.execute('SELECT id FROM track_locations WHERE location=?', (str(source),)).fetchone()
    if not location:
        return permanent_id
    old_ids = [row[0] for row in connection.execute('SELECT id FROM library WHERE location=?', (location[0],))]
    request_crate = connection.execute('SELECT id FROM crates WHERE name=?', (CRATE,)).fetchone()
    request_crate_id = request_crate[0] if request_crate else None
    for old_id in old_ids:
        memberships = [row[0] for row in connection.execute('SELECT crate_id FROM crate_tracks WHERE track_id=?', (old_id,))]
        for crate_id in memberships:
            if crate_id == request_crate_id:
                connection.execute('DELETE FROM crate_tracks WHERE crate_id=? AND track_id=?', (crate_id, old_id))
            else:
                connection.execute('INSERT OR IGNORE INTO crate_tracks(crate_id,track_id) VALUES(?,?)', (crate_id, permanent_id))
                connection.execute('DELETE FROM crate_tracks WHERE crate_id=? AND track_id=?', (crate_id, old_id))
        connection.execute('UPDATE library SET mixxx_deleted=1 WHERE id=?', (old_id,))
        connection.execute('UPDATE track_locations SET fs_deleted=1,needs_verification=0 WHERE id=?', (location[0],))
    for (crate_id,) in connection.execute('SELECT id FROM crates'):
        count = connection.execute('SELECT COUNT(*) FROM crate_tracks WHERE crate_id=?', (crate_id,)).fetchone()[0]
        connection.execute('UPDATE crates SET count=? WHERE id=?', (count, crate_id))
    return permanent_id


def finish_pending_promotions(items):
    remaining = []
    for item in items:
        source, destination = Path(item['source']), Path(item['destination'])
        if not destination.is_file():
            print(f'Pending promotion retained; permanent copy missing: {destination}')
            remaining.append(item)
            continue
        playlist_dir = TIDAL_ROOT / item['crate']
        playlists = sorted([*playlist_dir.glob('*.m3u8'), *playlist_dir.glob('*.m3u')]) if playlist_dir.is_dir() else []
        if not any(destination.resolve() in playlist_entries(playlist) for playlist in playlists):
            print(f'Pending promotion retained; permanent path is not yet in the {item["crate"]} playlist.')
            remaining.append(item)
            continue
        if source.exists():
            if not filecmp.cmp(source, destination, shallow=False):
                print(f'Pending promotion retained; source and copy differ: {source}')
                remaining.append(item)
                continue
            try:
                source.unlink()
            except OSError as error:
                print(f'Pending promotion retained; could not remove request copy {source}: {error}')
                remaining.append(item)
                continue
        print(f'Moved to permanent library: {destination}')
    return remaining


def prune_missing_request_crate_tracks(connection):
    """Remove request-crate entries whose staged audio files were deleted."""
    crate = connection.execute('SELECT id FROM crates WHERE name=?', (CRATE,)).fetchone()
    if not crate:
        return 0, 0
    crate_id = crate[0]
    archive = STORAGE.resolve()
    rows = connection.execute('''SELECT ct.track_id,t.location
        FROM crate_tracks ct JOIN library l ON l.id=ct.track_id
        JOIN track_locations t ON t.id=l.location
        WHERE ct.crate_id=?''', (crate_id,)).fetchall()
    removed = 0
    for track_id, location in rows:
        path = Path(location).resolve()
        if path.is_relative_to(archive) and not path.is_file():
            connection.execute('DELETE FROM crate_tracks WHERE crate_id=? AND track_id=?', (crate_id, track_id))
            removed += 1
    count = connection.execute('SELECT COUNT(*) FROM crate_tracks WHERE crate_id=?', (crate_id,)).fetchone()[0]
    connection.execute('UPDATE crates SET count=?,show=1 WHERE id=?', (count, crate_id))
    return removed, count


def command_sync(_args):
    """Keep request files intact and promote assigned requests into the library."""
    if not STORAGE.is_dir():
        raise SystemExit(f'Request archive not found: {STORAGE}')
    audio_files = sorted(
        (path for path in STORAGE.rglob('*') if path.is_file() and path.suffix.casefold() in SUPPORTED),
        key=lambda path: str(path).casefold(),
    )
    connection = db_connect()
    backup = MIXxx_DB.with_name('mixxxdb.before-requests-sync-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S') + '.sqlite')
    pending = load_pending_promotions()
    replacements = {item['source']: Path(item['destination']) for item in pending}
    promoted = 0
    removed_request_entries = 0
    request_crate_count = None
    playlist_results = []
    portable_playlists = []
    try:
        with sqlite3.connect(backup) as destination:
            connection.backup(destination)
        connection.execute('BEGIN IMMEDIATE')
        for item in pending:
            apply_promotion_to_database(connection, item)
        removed_request_entries, request_crate_count = prune_missing_request_crate_tracks(connection)
        # A playlist file and its Mixxx crate can both contribute additions. The
        # request archive itself is never used to repopulate the requests crate.
        for folder in sorted(TIDAL_ROOT.glob('pncj-*')):
            playlists = sorted([*folder.glob('*.m3u8'), *folder.glob('*.m3u')])
            if not folder.is_dir() or not playlists:
                continue
            playlist = playlists[0]
            original_entries = playlist_entries(playlist)
            entries = [replacements.get(str(path.resolve()), path) for path in original_entries]
            missing = [path for path in entries if not path.is_file()]
            if missing:
                print(f'Warning: {folder.name} has {len(missing)} missing playlist path(s); keeping those entries while syncing available tracks.')
            entry_track_ids = []
            for path in entries:
                if not path.is_file():
                    continue
                if path.suffix.casefold() not in SUPPORTED:
                    raise ValueError(f'Unsupported audio type in {playlist}: {path}')
                entry_track_ids.append(ensure_library_track(connection, path))
            connection.execute('INSERT OR IGNORE INTO crates(name) VALUES(?)', (folder.name,))
            playlist_crate_id = connection.execute('SELECT id FROM crates WHERE name=?', (folder.name,)).fetchone()[0]
            connection.executemany('INSERT OR IGNORE INTO crate_tracks(crate_id,track_id) VALUES(?,?)',
                                   [(playlist_crate_id, track_id) for track_id in entry_track_ids])

            # Membership in a pncj crate is the user's promotion signal. Copy a
            # request-stage track into the permanent artist/album tree, then swap
            # only that crate's reference to the permanent library row.
            crate_rows = connection.execute('''SELECT ct.track_id,t.location,l.artist,l.title,l.duration
                FROM crate_tracks ct JOIN library l ON l.id=ct.track_id
                JOIN track_locations t ON t.id=l.location
                WHERE ct.crate_id=? AND coalesce(l.mixxx_deleted,0)=0 AND coalesce(t.fs_deleted,0)=0''',
                (playlist_crate_id,)).fetchall()
            for track_id, location, artist, title, duration in crate_rows:
                track_path = Path(location).resolve()
                if track_path.is_relative_to(STORAGE.resolve()) and track_path.is_file():
                    permanent_path = permanent_copy(track_path)
                    replacements[str(track_path)] = permanent_path
                    is_new_promotion = not any(item['source'] == str(track_path) for item in pending)
                    promotion = record_pending_promotion(pending, track_path, permanent_path, folder.name)
                    apply_promotion_to_database(connection, promotion)
                    if is_new_promotion:
                        promoted += 1

            final_playlist_paths = {
                str(replacements.get(str(path.resolve()), path.resolve())) for path in entries
            }
            # If both request and permanent copies were listed, retain only one
            # entry after replacing the request path with its permanent copy.
            seen_final_paths = set()
            omitted_paths = set()
            for path in original_entries:
                final_path = replacements.get(str(path.resolve()), path.resolve())
                if str(final_path) in seen_final_paths:
                    omitted_paths.add(str(path.resolve()))
                seen_final_paths.add(str(final_path))

            refreshed_rows = connection.execute('''SELECT t.location,l.artist,l.title,l.duration
                FROM crate_tracks ct JOIN library l ON l.id=ct.track_id
                JOIN track_locations t ON t.id=l.location
                WHERE ct.crate_id=? AND coalesce(l.mixxx_deleted,0)=0 AND coalesce(t.fs_deleted,0)=0''',
                (playlist_crate_id,)).fetchall()
            crate_only_tracks = []
            for location, artist, title, duration in refreshed_rows:
                track_path = Path(location).resolve()
                if track_path.is_file() and str(track_path) not in final_playlist_paths:
                    crate_only_tracks.append((track_path, artist or '', title or '', duration or 0))
            portable_playlists.append((playlist, original_entries, crate_only_tracks, replacements, omitted_paths))
            count = connection.execute('SELECT COUNT(*) FROM crate_tracks WHERE crate_id=?', (playlist_crate_id,)).fetchone()[0]
            connection.execute('UPDATE crates SET count=?,show=1 WHERE id=?', (count, playlist_crate_id))
            playlist_results.append((folder.name, 'synced', count, len(entries)))
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
    for playlist, entries, crate_only_tracks, replacements, omitted_paths in portable_playlists:
        make_playlist_portable(playlist, entries, crate_only_tracks, replacements, omitted_paths)
    pending = finish_pending_promotions(pending)
    save_pending_promotions(pending)
    request_playlist_paths = update_m3u(None)
    folder_count = update_folder_playlists()
    print(f'Request archive now contains {len(request_playlist_paths)} audio files; its playlist was rebuilt from disk.')
    print(f'Promoted {promoted} request track(s) assigned to pncj crates into the permanent library.')
    if request_crate_count is not None:
        print(f'Mixxx crate "{CRATE}" now has {request_crate_count} tracks; removed {removed_request_entries} entry/entries whose request files were deleted.')
    print(f'Updated playlist: {PLAYLIST} ({len(request_playlist_paths)} tracks)')
    print(f'Updated local playlists in {folder_count} audio folders.')
    for name, status, count, total in playlist_results:
        if status == 'synced':
            print(f'Mixxx crate "{name}" merged with its playlist ({count} tracks).')
    print(f'Mixxx database backup: {backup}')
    print('If Mixxx is open, its crate count may need a restart to refresh.')
    if pending:
        raise SystemExit(f'{len(pending)} promotion(s) need another sync attempt; their request files were preserved.')


def command_add(args):
    items = load_queue()
    request_id = max((item['id'] for item in items), default=0) + 1
    item = {
        'id': request_id,
        'artist': args.artist.strip(),
        'title': args.title.strip(),
        'requested_at': dt.datetime.now().astimezone().isoformat(timespec='minutes'),
        'note': args.note or '',
        'status': 'pending',
        'file': None,
    }
    item['tidal_search'] = 'https://listen.tidal.com/search?q=' + urllib.parse.quote(f"{item['artist']} {item['title']}")
    items.append(item)
    save_queue(items)
    print(f"Queued #{request_id}: {item['artist']} — {item['title']}")
    print('Tidal search:', item['tidal_search'])
    print('Searching Tidal for the best available recording.')


def command_new_playlist(args):
    """Create an empty pncj playlist in the layout used by command_sync."""
    raw_name = unicodedata.normalize('NFKD', args.name.strip()).encode('ascii', 'ignore').decode('ascii').casefold()
    slug = re.sub(r'[^a-z0-9]+', '-', raw_name).strip('-')
    if not slug:
        raise SystemExit('Enter a playlist name containing letters or numbers.')
    crate_name = slug if slug.startswith('pncj-') else f'pncj-{slug}'
    if not re.fullmatch(r'pncj-[a-z0-9]+(?:-[a-z0-9]+)*', crate_name):
        raise SystemExit('Playlist names must use letters, numbers, and hyphens.')
    folder = TIDAL_ROOT / crate_name
    playlist = folder / f'{crate_name}.m3u8'
    if folder.exists():
        raise SystemExit(f'Playlist folder already exists; leaving it unchanged: {folder}')
    folder.mkdir()
    try:
        with playlist.open('x', encoding='utf-8') as output:
            output.write('#EXTM3U\n')
    except BaseException:
        folder.rmdir()
        raise
    print(f'Created playlist folder: {folder}')
    print(f'Created playlist file: {playlist}')
    print(f'Run `python3 dj-request-bridge/requests.py sync` to create/update the Mixxx crate "{crate_name}".')


def command_list(_args):
    items = load_queue()
    if not items:
        print('Request queue is empty.')
        return
    for item in items:
        print(f"#{item['id']:03}  {item['status']:8}  {item['artist']} — {item['title']}")
        if item.get('file'):
            print('      ' + item['file'])


def command_search(args):
    items = load_queue()
    item = get_request(items, args.id)
    token_path = tdl_token_file()
    if not token_path.is_file():
        raise SystemExit('Tidal login for tdl was not found. Sign in with tdl, then retry.')
    token = json.loads(token_path.read_text(encoding='utf-8'))
    query = urllib.parse.urlencode({
        'query': item['artist'] + ' ' + item['title'],
        'countryCode': token.get('country_code', 'HR'),
        'limit': 10,
    })
    request = urllib.request.Request(
        'https://api.tidal.com/v1/search/tracks?' + query,
        headers={'Authorization': 'Bearer ' + token['access_token']},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise SystemExit(
                f'Tidal rejected the saved login (HTTP 401). The request is still queued. '
                f'Refresh it with `tdl login`, then retry with: python3 dj-request-bridge/requests.py search {item["id"]}'
            )
        raise SystemExit(f'Tidal catalog search failed (HTTP {error.code}): {error.reason}. Retry the search.')
    except Exception as error:
        raise SystemExit(f'Tidal catalog search failed: {error}. Refresh your tdl login and retry.')
    candidates = [{
        'id': track['id'],
        'title': track['title'],
        'artists': [artist['name'] for artist in track.get('artists', [])],
        'album': track.get('album', {}).get('title', ''),
        'version': track.get('version'),
        'duration': track.get('duration'),
        'url': f"https://tidal.com/browse/track/{track['id']}",
    } for track in data.get('items', [])]
    item['tidal_candidates'] = candidates
    save_queue(items)
    if not candidates:
        if not getattr(args, 'quiet', False):
            print('No Tidal matches. Open this search:', item['tidal_search'])
        return
    if getattr(args, 'quiet', False):
        return
    print(f"Tidal matches for #{item['id']}: {color(item['artist'] or 'Any artist', 'cyan', 'bold')} — {color(item['title'] or 'Any title', 'white', 'bold')}")
    for number, track in enumerate(candidates, 1):
        artists = ', '.join(track['artists'])
        version = f" · {track['version']}" if track['version'] else ''
        duration = f"{track['duration'] or '?'} sec"
        print(f"  {color(f'{number:2}.', 'green', 'bold')} {color(artists or 'Unknown artist', 'cyan', 'bold')} — {color(track['title'], 'white', 'bold')}{color(version, 'yellow')}")
        print(f"      {color(track['album'] or 'Single', 'dim')}  ·  {color(duration, 'yellow')}  ·  ID {track['id']}")
    print(f"Choose the exact recording, then: python3 dj-request-bridge/requests.py download {item['id']} TRACK_ID")


def command_download(args):
    items = load_queue()
    item = get_request(items, args.id)
    candidates = item.get('tidal_candidates', [])
    selected = next((track for track in candidates if str(track['id']) == str(args.track_id)), None)
    if selected is None:
        raise SystemExit(f'Track ID {args.track_id} is not in this request’s search results. Run search {args.id} first.')
    executable = tdl_executable()
    if not Path(executable).is_file():
        raise SystemExit('tdl was not found. Install or log in to tdl, then retry.')
    result = subprocess.run(
        [executable, 'dl', selected['url']],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600,
    )
    print(result.stdout, end='' if result.stdout.endswith('\n') else '\n')
    if result.returncode:
        raise SystemExit(f'tdl exited with status {result.returncode}; request remains in the queue.')
    reported_paths = re.findall(
        r'^\s*(?:Destination|Skipping \(already exists\)):\s*(.+?)\s*$',
        result.stdout,
        re.MULTILINE,
    )
    if not reported_paths:
        raise SystemExit('tdl completed but did not report its file path; request remains queued.')
    source = Path(reported_paths[-1]).expanduser()
    if not source.is_file():
        raise SystemExit(f'tdl reported a destination that is not present: {source}')
    command_import(argparse.Namespace(id=args.id, audio=str(source)))


def command_import(args):
    source = Path(args.audio).expanduser().resolve(strict=True)
    if source.suffix.casefold() not in SUPPORTED:
        raise SystemExit('Unsupported audio type. Use a local audio file such as FLAC, MP3, WAV, AIFF, M4A or OGG.')
    audio = File(source)
    if audio is None or not getattr(audio, 'info', None):
        raise SystemExit('Could not read audio metadata from that file.')
    items = load_queue()
    item = get_request(items, args.id)
    source_artist = '; '.join(str(v) for v in audio.get('artist', [])) or item['artist']
    source_album = '; '.join(str(v) for v in audio.get('album', [])) or 'Singles'
    artist_dir = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', source_artist).strip(' .') or 'Unknown Artist'
    album_dir = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', source_album).strip(' .') or 'Singles'
    destination_dir = STORAGE / artist_dir / album_dir
    destination_dir.mkdir(parents=True, exist_ok=True)
    path = destination_dir / source.name
    if path.exists() and path.resolve() != source:
        if not filecmp.cmp(path, source, shallow=False):
            path = destination_dir / f'{source.stem} (request {args.id}){source.suffix}'
    if path.resolve() != source:
        shutil.copy2(source, path)
    audio = File(path)
    connection = db_connect()
    backup = MIXxx_DB.with_name('mixxxdb.before-live-request-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S') + '.sqlite')
    try:
        with sqlite3.connect(backup) as destination:
            connection.backup(destination)
        connection.execute('BEGIN IMMEDIATE')
        connection.execute('INSERT OR IGNORE INTO track_locations(location,filename,directory,filesize,fs_deleted,needs_verification) VALUES(?,?,?,?,0,0)',
                           (str(path), path.name, str(path.parent), path.stat().st_size))
        location_id = connection.execute('SELECT id FROM track_locations WHERE location=?', (str(path),)).fetchone()[0]
        track = connection.execute('SELECT id FROM library WHERE location=?', (location_id,)).fetchone()
        if track:
            track_id = track[0]
            connection.execute('UPDATE library SET mixxx_deleted=0 WHERE id=?', (track_id,))
        else:
            def tag(key):
                return '; '.join(str(value) for value in audio.get(key, []))
            track_id = connection.execute('''INSERT INTO library
                (artist,title,album,year,genre,tracknumber,location,duration,bitrate,samplerate,channels,mixxx_deleted,played,header_parsed,filetype,album_artist,composer,comment)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,0,0,1,?,?,?,?)''',
                (tag('artist') or item['artist'], tag('title') or item['title'], tag('album'), tag('date'), tag('genre'), tag('tracknumber'), location_id,
                 audio.info.length, round(getattr(audio.info, 'bitrate', 0) / 1000), audio.info.sample_rate, audio.info.channels, path.suffix[1:], tag('albumartist'), tag('composer'), tag('comment'))).lastrowid
        old_crate = connection.execute("SELECT id FROM crates WHERE name='pncj-live-requests'").fetchone()
        new_crate = connection.execute('SELECT id FROM crates WHERE name=?', (CRATE,)).fetchone()
        if old_crate and not new_crate:
            connection.execute("UPDATE crates SET name='requests' WHERE id=?", (old_crate[0],))
        else:
            connection.execute('INSERT OR IGNORE INTO crates(name) VALUES(?)', (CRATE,))
        crate_id = connection.execute('SELECT id FROM crates WHERE name=?', (CRATE,)).fetchone()[0]
        connection.execute('INSERT OR IGNORE INTO crate_tracks(crate_id,track_id) VALUES(?,?)', (crate_id, track_id))
        count = connection.execute('SELECT COUNT(*) FROM crate_tracks WHERE crate_id=?', (crate_id,)).fetchone()[0]
        connection.execute('UPDATE crates SET count=?,show=1 WHERE id=?', (count, crate_id))
        update_m3u(connection)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
    item['status'] = 'imported'
    item['file'] = str(path)
    item['mixxx_track_id'] = track_id
    save_queue(items)
    folder_count = update_folder_playlists()
    print(f"Imported #{item['id']} to Mixxx crate {CRATE}: {path}")
    print(f'Permanent copy: {path}')
    print(f'Crate now has {count} tracks. Mixxx database backup: {backup}')
    print(f'Playlist updated: {PLAYLIST}')
    print(f'Folder playlists updated in {folder_count} audio folders.')
    print('If Mixxx is already open and the crate does not refresh, restart Mixxx to reload its database.')


def main():
    parser = argparse.ArgumentParser(description='Capture gig requests, search Tidal, and import selected recordings into Mixxx.')
    subparsers = parser.add_subparsers(dest='command', required=True)
    add = subparsers.add_parser('add', help='Record a live request for Tidal search')
    add.add_argument('artist')
    add.add_argument('title')
    add.add_argument('--note', help='Optional note from the requester')
    add.set_defaults(func=command_add)
    listing = subparsers.add_parser('list', help='Show the request queue')
    listing.set_defaults(func=command_list)
    search = subparsers.add_parser('search', help='Search Tidal for a request and list exact track choices')
    search.add_argument('id', type=int)
    search.set_defaults(func=command_search)
    download = subparsers.add_parser('download', help='Download a selected Tidal search result with tdl, then store and import it')
    download.add_argument('id', type=int)
    download.add_argument('track_id', help='Track ID shown by the search command')
    download.set_defaults(func=command_download)
    imp = subparsers.add_parser('import', help='Add an authorized local audio file to the Mixxx request crate')
    imp.add_argument('id', type=int)
    imp.add_argument('audio', help='Path to a file you are authorized to use in Mixxx')
    imp.set_defaults(func=command_import)
    new_playlist = subparsers.add_parser('new-playlist', help='Create an empty pncj playlist folder and M3U8 file')
    new_playlist.add_argument('name', help='Playlist name, with or without the pncj- prefix')
    new_playlist.set_defaults(func=command_new_playlist)
    sync = subparsers.add_parser('sync', help='Sync Tidal playlists into Mixxx crates and make playlist paths portable')
    sync.set_defaults(func=command_sync)
    args = parser.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
