import concurrent.futures
import csv
import json
import subprocess
import unicodedata
from pathlib import Path
from mutagen import File

base = Path(__file__).parent
with (base / 'croatian-shortlist.csv').open() as stream:
  selected = list(csv.DictReader(stream))

def normalize(value):
  return unicodedata.normalize('NFKC', value).casefold().strip()

library = []
for path in base.parent.rglob('*.flac'):
  audio = File(path)
  if audio is not None:
    library.append((path, audio))

report = []
missing = []
lines = ['#EXTM3U']
for track in selected:
  matches = [(path, audio) for path, audio in library
    if normalize(track['Title']) in [normalize(s) for s in audio.get('title', [])]
    and normalize(track['Artist']) in [normalize(s) for s in audio.get('artist', [])]
    and normalize(track['Album']) in [normalize(s) for s in audio.get('album', [])]]
  if not matches:
    missing.append(track['Artist'] + ' - ' + track['Title'])
    continue
  path, audio = matches[0]
  report.append({**track, 'path': str(path), 'sample_rate': audio.info.sample_rate,
    'bits_per_sample': audio.info.bits_per_sample, 'seconds': audio.info.length,
    'bytes': path.stat().st_size})
  lines.extend(['#EXTINF:' + str(round(audio.info.length)) + ',' + track['Artist'] + ' - ' + track['Title'], str(path)])

(base / 'download-report.json').write_text(json.dumps({'tracks': report, 'missing': missing}, indent=2, ensure_ascii=False) + '\n')
if missing:
  print('Missing:', ', '.join(missing))
  raise SystemExit(1)

def check(track):
  result = subprocess.run(['ffmpeg', '-v', 'error', '-i', track['path'], '-f', 'null', '-'], capture_output=True, text=True)
  return {'title': track['Title'], 'ok': result.returncode == 0 and not result.stderr.strip(), 'error': result.stderr.strip()}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  checks = list(pool.map(check, report))
(base / 'audio-validation.json').write_text(json.dumps(checks, indent=2, ensure_ascii=False) + '\n')
if not all(check['ok'] for check in checks):
  print('Audio validation failed:', [check for check in checks if not check['ok']])
  raise SystemExit(1)
(base / 'pncj-wedding-croatian.m3u8').write_text('\n'.join(lines) + '\n')
print('Verified', len(report), 'FLAC files; all audio decode checks passed.')
print('Total minutes:', round(sum(track['seconds'] for track in report) / 60, 1))
print('Playlist:', base / 'pncj-wedding-croatian.m3u8')
