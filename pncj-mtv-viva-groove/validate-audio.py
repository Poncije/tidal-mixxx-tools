import concurrent.futures
import json
import subprocess
from pathlib import Path

base = Path(__file__).parent
report = json.loads((base / 'download-report.json').read_text())
if report['missing']:
    raise SystemExit('Cannot validate an incomplete download.')


def validate(track):
    result = subprocess.run(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', track['path'], '-map', '0:a:0', '-f', 'null', '-'],
        capture_output=True, text=True, timeout=180,
    )
    return {'title': track['title'], 'ok': result.returncode == 0, 'error': result.stderr.strip()}


with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(validate, report['tracks']))
(base / 'audio-validation.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
print('Audio checks passed:', sum(t['ok'] for t in results), '/', len(results))
if not all(t['ok'] for t in results):
    raise SystemExit(1)
