import concurrent.futures
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

base = Path(__file__).resolve().parent
project_root = base.parent
if str(project_root) not in sys.path:
  sys.path.insert(0, str(project_root))
from project_config import tdl_token_file

songs = [
  ('Tajči', 'Hajde da ludujemo'),
  ('E.T.', 'Tek je 12 sati'),
  ('E.T.', 'Da ti nisam bila dovoljna'),
  ('Colonia', 'Za tvoje snene oči'),
  ('Colonia', 'Sve oko mene je grijeh'),
  ('Colonia', 'Oduzimaš mi dah'),
  ('Magazin', 'Kokolo'),
  ('Magazin', 'Minus i plus'),
  ('Magazin', 'Gutljaj vina'),
  ('Jelena Rozga', 'Bižuterija'),
  ('Jelena Rozga', 'Nirvana'),
  ('Severina', 'Djevojka sa sela'),
  ('Severina', 'Brad Pitt'),
  ('Severina', 'Italiana'),
  ('Doris Dragović', 'Malo mi za sriću triba'),
  ('Doris Dragović', 'Marija Magdalena'),
  ('Nina Badrić', 'Takvi kao ti'),
  ('Nina Badrić', 'Čarobno jutro'),
  ('Vanna', 'Kao da me nema'),
  ('Josipa Lisac', 'Danas sam luda'),
  ('Danijela', 'Neka mi ne svane'),
  ('Divas', 'Da ili ne'),
]
token = json.loads(tdl_token_file().read_text())

def find(song):
  artist, title = song
  url = 'https://api.tidal.com/v1/search/tracks?' + urllib.parse.urlencode({
    'query': artist + ' ' + title, 'countryCode': token.get('country_code', 'HR'), 'limit': 5,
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
  print(json.dumps(result, ensure_ascii=False))
