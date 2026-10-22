"""Decode saved videos end to end; never generates or modifies media."""
from pathlib import Path
import json
import subprocess
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[2] / 'output/runs/EP11_PRODUCTION_V1'
out = root / 'media_review/DECODE_INTEGRITY.json'
saved = json.loads(out.read_text(encoding='utf8')) if out.exists() else {}
for state_path in sorted((root / 'video_tasks').glob('*/*/task.json')):
    task = json.loads(state_path.read_text(encoding='utf8'))
    if task.get('status') != 'success':
        continue
    for name in task.get('files', []):
        path = Path(name)
        stat = path.stat()
        signature = [stat.st_size, stat.st_mtime_ns]
        if saved.get(name, {}).get('signature') == signature:
            continue
        result = subprocess.run(
            ['ffmpeg', '-hide_banner', '-v', 'error', '-xerror', '-threads', '2',
             '-i', str(path), '-map', '0:v:0', '-map', '0:a:0?', '-f', 'null', '-'],
            capture_output=True, text=True, encoding='utf8', errors='replace', timeout=180)
        saved[name] = {'signature': signature, 'ok': result.returncode == 0,
                       'error': result.stderr[-3000:], 'checked_at': datetime.now(timezone.utc).isoformat()}
        out.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps({'checked': len(saved), 'passed': sum(row['ok'] for row in saved.values()),
                  'failed': [name for name, row in saved.items() if not row['ok']]}))
