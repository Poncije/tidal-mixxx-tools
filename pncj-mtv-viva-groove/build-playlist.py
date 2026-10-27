import json
import unicodedata
from pathlib import Path
from mutagen import File

base = Path(__file__).parent
selected = json.loads((base / 'selected-tracks.json').read_text())

def normalize(value):
  return unicodedata.normalize('NFKC', value).casefold().strip()

library = []
for path in base.parent.rglob('*.flac'):
  audio = File(path)
  if audio is not None:
    library.append((path, audio))

lines = ['#EXTM3U']
report = []
missing = []
for track in selected:
  matches = [(path, audio) for path, audio in library
    if normalize(track['title']) in [normalize(s) for s in audio.get('title', [])]
    and normalize(track['artists'][0]) in [normalize(s) for s in audio.get('artist', [])]
    and abs(audio.info.length - track['duration']) < 2]
  if not matches:
    missing.append(track['title'])
    continue
  path, audio = matches[0]
  lines.extend([
    '#EXTINF:' + str(round(audio.info.length)) + ',' + ', '.join(track['artists']) + ' - ' + track['title'],
    str(path),
  ])
  report.append({**track, 'path': str(path), 'sample_rate': audio.info.sample_rate,
    'bits_per_sample': audio.info.bits_per_sample, 'seconds': audio.info.length,
    'bytes': path.stat().st_size})
(base / 'download-report.json').write_text(json.dumps({'tracks': report, 'missing': missing}, indent=2, ensure_ascii=False) + '\n')
if missing:
  print('Downloaded:', len(report), '/', len(selected), '| Pending:', ', '.join(missing))
else:
  (base / 'pncj-mtv-viva-groove.m3u8').write_text('\n'.join(lines) + '\n')
  print('Verified', len(report), 'FLAC files; playlist created.')
  print('Total minutes:', round(sum(t['seconds'] for t in report) / 60, 1))
