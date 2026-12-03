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
  ('Michael Jackson', 'Rock with You'),
  ('Prince', 'Kiss'),
  ('Mark Ronson', 'Uptown Funk'),
  ('Dua Lipa', "Don't Start Now"),
  ('Stevie Wonder', "Signed, Sealed, Delivered (I'm Yours)"),
  ('Whitney Houston', 'I Wanna Dance with Somebody'),
  ('Justin Timberlake', 'Rock Your Body'),
  ('Pharrell Williams', 'Happy'),
  ('Nelly', 'Hot In Herre'),
  ('OutKast', 'Hey Ya!'),
  ('Beyoncé', 'Crazy In Love'),
  ('Blackstreet', 'No Diggity'),
  ('Norah Jones', 'Come Away With Me'),
  ('Sade', 'Smooth Operator'),
  ('Jamiroquai', 'Virtual Insanity'),
  ('George Benson', 'Give Me the Night'),
  ('Bruno Mars', 'Treasure'),
  ('Daft Punk', 'Get Lucky'),
  ('Dua Lipa', 'Levitating'),
]
token = json.loads(tdl_token_file().read_text())
results = []
for artist, title in songs:
  url = 'https://api.tidal.com/v1/search/tracks?' + urllib.parse.urlencode({
    'query': artist + ' ' + title,
    'countryCode': token.get('country_code', 'HR'),
    'limit': 8,
  })
  req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token['access_token']})
  data = json.load(urllib.request.urlopen(req, timeout=30))
  candidates = [{
    'id': t['id'], 'title': t['title'], 'version': t.get('version'),
    'artists': [a['name'] for a in t['artists']], 'album': t['album']['title'],
    'duration': t['duration'], 'explicit': t.get('explicit', False),
    'url': 'https://tidal.com/browse/track/' + str(t['id']),
  } for t in data.get('items', [])]
  results.append({'artist': artist, 'title': title, 'candidates': candidates})
  print(json.dumps(results[-1], ensure_ascii=False), flush=True)
(base / 'search-results.json').write_text(json.dumps(results, indent=2, ensure_ascii=False) + '\n')
