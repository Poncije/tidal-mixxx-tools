#!/usr/bin/env python3
"""Interactive terminal desk for consecutive DJ song requests."""

import argparse
from pathlib import Path

import requests as helper


def prompt(prompt_text):
    try:
        return input(prompt_text).strip()
    except EOFError:
        return None


def sync_playlists(label):
    print(f'\n{label}: syncing Tidal playlists with Mixxx...')
    try:
        helper.command_sync(argparse.Namespace())
        if label == 'Exit sync':
            print('Playlist sync passed.')
    except SystemExit as error:
        print(f'Sync could not complete: {error}')
    except Exception as error:
        print(f'Sync could not complete: {error}')


def handle_request(artist, title):
    helper.command_add(argparse.Namespace(artist=artist, title=title, note=None))
    item = helper.load_queue()[-1]
    request_id = item['id']

    helper.command_search(argparse.Namespace(id=request_id, quiet=True))
    item = helper.get_request(helper.load_queue(), request_id)
    candidates = item.get('tidal_candidates', [])
    if not candidates:
        print('No Tidal result to download. The request remains saved; you can try it again later.')
        return

    print('\nMATCHING RECORDINGS')
    for number, track in enumerate(candidates, 1):
        version = f" — {track['version']}" if track.get('version') else ''
        artists = ', '.join(track.get('artists', []))
        print(f"  {helper.color(f'{number:2}.', 'green', 'bold')} {helper.color(artists or 'Unknown artist', 'cyan', 'bold')} — {helper.color(track['title'], 'white', 'bold')}{helper.color(version, 'yellow')}")
        print(f"      {helper.color(track.get('album') or 'Single', 'dim')}  ·  {helper.color(str(track.get('duration') or '?') + ' sec', 'yellow')}  ·  ID {track['id']}")

    while True:
        choice = prompt("\nSelection (number, Tidal ID, 's' to skip): ").casefold()
        if choice in {'s', 'skip', 'q', 'quit'}:
            print('Request saved and left pending.')
            return
        selected = None
        if choice.isdigit():
            number = int(choice)
            if 1 <= number <= len(candidates):
                selected = candidates[number - 1]
            else:
                selected = next((track for track in candidates if str(track['id']) == choice), None)
        if selected:
            break
        print('Enter a result number or Tidal ID shown above, or "s" to skip.')

    helper.command_download(argparse.Namespace(id=request_id, track_id=str(selected['id'])))
    print('\nRequest complete. The permanent copy, requests playlist, and Mixxx crate are updated.')


def main():
    try:
        sync_playlists('Startup sync')
        print('\nDJ REQUEST DESK')
        print('Enter a requester’s artist and song. Artist is optional; type "q" at the artist prompt to finish.')
        print(f"Request staging archive: {helper.STORAGE}")
        print(f"Mixxx crate: {helper.CRATE} · playlist: {helper.PLAYLIST}\n")
        print('Move a request track into a pncj crate; sync verifies its permanent copy, then removes the request-folder copy.')
        print('Manual sync: python3 dj-request-bridge/requests.py sync\n')

        while True:
            artist = prompt('Artist: ')
            if artist is None or artist.casefold() in {'q', 'quit', 'exit'}:
                return
            title = prompt('Song: ')
            if title is None:
                return
            if not artist and not title:
                print('Enter an artist, a song title, or both. Ready for the next request.\n')
                continue
            print()
            try:
                handle_request(artist, title)
            except KeyboardInterrupt:
                print('\nRequest interrupted. Any completed download and prior requests remain saved.')
            except SystemExit as error:
                print(f'Request stopped: {error}')
            except Exception as error:
                print(f'Request stopped: {error}')
            print('\n' + '-' * 48)
            print('READY FOR NEXT REQUEST\n')
    finally:
        sync_playlists('Exit sync')
        print('\nRequest desk closed. Your queue and imported files are saved.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nRequest desk closed.')
