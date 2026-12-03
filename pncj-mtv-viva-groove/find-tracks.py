import concurrent.futures
import sys
import json
import urllib.parse
import urllib.request
from pathlib import Path

import csv
base = Path(__file__).resolve().parent
project_root = base.parent
if str(project_root) not in sys.path:
  sys.path.insert(0, str(project_root))
from project_config import tdl_token_file

songs = [(r['Artist'].split(' feat.')[0], r['Title']) for r in csv.DictReader((base / 'mtv-viva-groove-shortlist.csv').open())]
token = json.loads(tdl_token_file().read_text())

def find(song):
  artist, title = song
  url = 'https://api.tidal.com/v1/search/tracks?' + urllib.parse.urlencode({
    'query': artist + ' ' + title, 'countryCode': token.get('country_code', 'HR'), 'limit': 12,
  })
  request = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token['access_token']})
  try:
    data = json.load(urllib.request.urlopen(request, timeout=25))
    return {'artist': artist, 'title': title, 'matches': [{
      'id': track['id'], 'title': track['title'], 'artists': [a['name'] for a in track['artists']],
      'album': track['album']['title'], 'version': track.get('version'),
      'explicit': track.get('explicit'), 'duration': track['duration'],
      'url': 'https://tidal.com/browse/track/' + str(track['id']),
    } for track in data.get('items', [])]}
  except Exception as error:
    return {'artist': artist, 'title': title, 'error': str(error)}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  results = list(pool.map(find, songs))
(base / 'search-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
for result in results:
  print(result['artist'], '-', result['title'], ':', len(result.get('matches', [])), result.get('error', ''))
