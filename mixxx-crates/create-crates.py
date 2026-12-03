"""DEPRECATED legacy bulk importer; use dj-request-bridge/requests.py sync instead.

This script writes directly to the Mixxx database and is retained for historical
recovery only. Do not use it for routine playlist or crate updates.
"""

import csv
import datetime
import json
import re
import sqlite3
import unicodedata
from pathlib import Path
import sys

from mutagen import File

print('DEPRECATED: use dj-request-bridge/requests.py sync for playlist and crate updates.')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from project_config import mixxx_database, tidal_root

ROOT = tidal_root()
OUT = Path(__file__).parent
DB = mixxx_database()


def normalize(value):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', value or '').encode('ascii', 'ignore').decode().lower())


connection = sqlite3.connect(DB, timeout=15)
connection.row_factory = sqlite3.Row
backup = DB.with_name('mixxxdb.before-tidal-crates-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.sqlite')
with sqlite3.connect(backup) as destination:
    connection.backup(destination)

report = {'backup': str(backup), 'crates': [], 'imported_tracks': 0}
try:
    connection.execute('BEGIN IMMEDIATE')
    before = connection.execute('SELECT COUNT(*) FROM crate_tracks').fetchone()[0]

    def import_track(path):
        path = path.resolve(strict=True)
        existing = connection.execute('SELECT l.id FROM library l JOIN track_locations t ON l.location=t.id WHERE t.location=? AND coalesce(l.mixxx_deleted,0)=0', (str(path),)).fetchone()
        if existing:
            return existing[0]
        audio = File(path)
        if audio is None:
            raise ValueError('Unreadable audio: ' + str(path))
        def tag(key):
            return '; '.join(str(v) for v in audio.get(key, []))
        connection.execute('INSERT OR IGNORE INTO track_locations(location,filename,directory,filesize,fs_deleted,needs_verification) VALUES(?,?,?,?,0,0)', (str(path), path.name, str(path.parent), path.stat().st_size))
        location = connection.execute('SELECT id FROM track_locations WHERE location=?', (str(path),)).fetchone()[0]
        connection.execute('UPDATE track_locations SET fs_deleted=0,needs_verification=0 WHERE id=?', (location,))
        hidden = connection.execute('SELECT id FROM library WHERE location=?', (location,)).fetchone()
        if hidden:
            connection.execute('UPDATE library SET mixxx_deleted=0 WHERE id=?', (hidden[0],))
            return hidden[0]
        cursor = connection.execute('''INSERT INTO library
            (artist,title,album,year,genre,tracknumber,location,duration,bitrate,samplerate,channels,mixxx_deleted,played,header_parsed,filetype,album_artist,composer,comment)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,0,0,1,?,?,?,?)''',
            (tag('artist'),tag('title') or path.stem,tag('album'),tag('date'),tag('genre'),tag('tracknumber'),location,audio.info.length,round(audio.info.bitrate/1000),audio.info.sample_rate,audio.info.channels,path.suffix[1:],tag('albumartist'),tag('composer'),tag('comment')))
        report['imported_tracks'] += 1
        return cursor.lastrowid

    def crate(name, ids, expected, missing):
        connection.execute('INSERT OR IGNORE INTO crates(name) VALUES(?)', (name,))
        crate_id = connection.execute('SELECT id FROM crates WHERE name=?', (name,)).fetchone()[0]
        connection.executemany('INSERT OR IGNORE INTO crate_tracks(crate_id,track_id) VALUES(?,?)', [(crate_id, track_id) for track_id in ids])
        count = connection.execute('SELECT COUNT(*) FROM crate_tracks WHERE crate_id=?', (crate_id,)).fetchone()[0]
        connection.execute('UPDATE crates SET count=?,show=1 WHERE id=?', (count,crate_id))
        assert all(connection.execute('SELECT 1 FROM crate_tracks WHERE crate_id=? AND track_id=?', (crate_id, track_id)).fetchone() for track_id in ids)
        report['crates'].append({'name':name,'tracks':count,'expected':expected,'missing':missing})

    for folder in sorted(ROOT.glob('pncj-*')):
        playlists = list(folder.glob('*.m3u8'))
        if not playlists:
            continue
        paths = [p for p in playlists[0].read_text().splitlines() if p and not p.startswith('#')]
        ids = [import_track(folder / p) for p in paths]
        if folder.name == 'pncj-mtv-viva-groove':
            existing_crate = connection.execute('SELECT id FROM crates WHERE name=?', (folder.name,)).fetchone()
            if existing_crate:
                connection.execute('DELETE FROM crate_tracks WHERE crate_id=?', (existing_crate[0],))
        crate(folder.name, ids, len(paths), [])

    if not (ROOT/'pncj-mtv-viva-groove/pncj-mtv-viva-groove.m3u8').exists():
        library = list(connection.execute('SELECT l.id,l.artist,l.title,t.location FROM library l JOIN track_locations t ON l.location=t.id WHERE coalesce(l.mixxx_deleted,0)=0 AND coalesce(t.fs_deleted,0)=0'))
        songs = list(csv.DictReader((ROOT/'pncj-mtv-viva-groove/mtv-viva-groove-shortlist.csv').open()))
        matched, missing, chosen = [], [], []
        for song in songs:
            artist = normalize(song['Artist'].split(' feat.')[0])
            title = normalize(song['Title'])
            candidates = [r for r in library if artist in normalize((r['artist'] or '')+' '+Path(r['location']).name) and title in normalize((r['title'] or '')+' '+Path(r['location']).stem) and Path(r['location']).is_file()]
            if not candidates:
                missing.append({'artist':song['Artist'],'title':song['Title']})
                continue
            candidates.sort(key=lambda r:(not r['location'].startswith(str(ROOT)+'/'), normalize(r['title'])!=title, Path(r['location']).suffix.lower()!='.flac', r['id']))
            best = candidates[0]
            matched.append(best['id'])
            chosen.append({'artist':song['Artist'],'title':song['Title'],'mixxx_id':best['id'],'path':best['location'],'library_title':best['title']})
        crate('pncj-mtv-viva-groove', matched, len(songs), missing)
        report['mtv_viva_matches'] = chosen
    assert connection.execute('SELECT COUNT(*) FROM crate_tracks').fetchone()[0] >= before
    assert connection.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
    connection.commit()
except BaseException:
    connection.rollback()
    raise
finally:
    connection.close()

(OUT/'crate-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='mtv_viva_matches'},ensure_ascii=False,indent=2))
