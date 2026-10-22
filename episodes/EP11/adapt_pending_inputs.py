"""Deterministic upload formatting for future, unsubmitted EP11 jobs only."""
from pathlib import Path
import hashlib
import json
import subprocess
from PIL import Image

root = Path(__file__).resolve().parents[2] / 'output/runs/EP11_PRODUCTION_V1'
source = root / 'video_manifest.json'
manifest = json.loads(source.read_text(encoding='utf8'))
existing = {p.parent.parent.name for p in (root / 'video_tasks').glob('*/*/task.json')}
out = root / 'adapted_assets_v1'
out.mkdir(exist_ok=True)
changes = {}
for job in manifest['jobs']:
    if job['id'] in existing:
        continue
    for item in job['images']:
        path = Path(item['path'])
        with Image.open(path) as image:
            width, height = image.size
        if .45 <= width / height <= 2.4 and max(width, height) <= 6000:
            continue
        key = str(path)
        if key not in changes:
            target = out / (path.stem + '_fit.png')
            if target.exists():
                raise RuntimeError('Adapted asset already exists; inspect before rebuilding')
            # Keep every view and original proportions. Only scale and pad.
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-n', '-i', str(path),
                '-vf', 'scale=4096:1792:force_original_aspect_ratio=decrease:flags=lanczos,pad=4096:1792:(ow-iw)/2:(oh-ih)/2:color=black',
                '-frames:v', '1', str(target)], check=True, timeout=120)
            with Image.open(target) as image:
                image.verify()
            changes[key] = {'name': item['name'], 'source': str(path), 'source_sha256': item['sha256'],
                'source_size': [width, height], 'path': str(target.resolve()),
                'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'size': [4096, 1792],
                'operation': 'lanczos proportional downscale; centered black padding; no crop or redraw'}
        replacement = changes[key]
        item.update(path=replacement['path'], sha256=replacement['sha256'])

# Existing job payloads must remain byte-for-byte equivalent as JSON objects.
original = json.loads(source.read_text(encoding='utf8'))
by_id = {j['id']: j for j in original['jobs']}
assert all(job == by_id[job['id']] for job in manifest['jobs'] if job['id'] in existing)
lineage = {'policy': 'User authorized reference resizing/cropping; preserve whole views using scale/pad',
    'preserved_existing_jobs': sorted(existing), 'assets': list(changes.values()),
    'changed_future_jobs': [j['id'] for j in manifest['jobs'] if j != by_id[j['id']]],
    'source_manifest': str(source.resolve()), 'source_manifest_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
(out / 'LINEAGE.json').write_text(json.dumps(lineage, ensure_ascii=False, indent=2), encoding='utf8')
target_manifest = root / 'video_manifest_adapted_v1.json'
assert not target_manifest.exists()
manifest['input_adaptation_lineage'] = str((out / 'LINEAGE.json').resolve())
target_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps({'manifest': str(target_manifest.resolve()), 'adapted_assets': len(changes),
    'changed_future_jobs': lineage['changed_future_jobs'], 'existing_jobs_unchanged': len(existing)}, ensure_ascii=False))
