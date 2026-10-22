"""Verify and deliver the completed local assembly. Never invokes generation."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import hashlib
import argparse
import json
import subprocess
import uuid

root = Path(__file__).resolve().parents[2] / 'output/runs/EP11_PRODUCTION_V1'
parser = argparse.ArgumentParser()
parser.add_argument('--out-dir', default='K:/KS4/06_output/ep11')
args = parser.parse_args()
batch = json.loads((root / 'video_tasks/BATCH_REPORT.json').read_text(encoding='utf8'))
assembly = json.loads((root / 'assembled/ASSEMBLY_REPORT.json').read_text(encoding='utf8'))
assert batch['counts'] == {'success': 77, 'skipped': 0, 'deferred': 0}, batch['counts']
assert assembly['status'] == 'ASSEMBLED_DRAFT' and not assembly['missing']
assert [r['id'] for r in assembly['segments']] == [f'S{i:03}' for i in range(1, 78)]
source = Path(assembly['file']).resolve()
assert source.is_relative_to((root / 'assembled').resolve())
media = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_format', '-show_streams',
                                           '-of', 'json', str(source)], encoding='utf8'))
video = next(s for s in media['streams'] if s['codec_type'] == 'video')
audio = next(s for s in media['streams'] if s['codec_type'] == 'audio')
assert (video['width'], video['height'], video['r_frame_rate']) == (1280, 720, '24/1')
assert audio['sample_rate'] == '48000' and audio['channels'] == 2
duration = float(media['format']['duration'])
assert abs(duration - sum(r['actual_seconds'] for r in assembly['segments'])) < 4
print(json.dumps({'phase': 'verifying_final_decode', 'seconds': duration}), flush=True)
checked = subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-xerror', '-threads', '2',
                          '-i', str(source), '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'],
                         capture_output=True, timeout=1800)
assert checked.returncode == 0, checked.stderr[-3000:]

destination = Path(args.out_dir).resolve()
destination.mkdir(parents=True, exist_ok=True)
base = 'EP11_是敌是友_合成版_20261022'
version = ''
index = 1
while (destination / (base + version + '.mp4')).exists():
    index += 1
    version = f'_v{index}'
target = destination / (base + version + '.mp4')
partial = destination / ('.' + target.name + '.' + uuid.uuid4().hex + '.copying')
digest = hashlib.sha256()
with source.open('rb') as src, partial.open('xb') as dst:
    while block := src.read(8 * 1024 * 1024):
        digest.update(block)
        dst.write(block)
with partial.open('rb') as copied:
    copied_hash = hashlib.file_digest(copied, 'sha256').hexdigest()
assert copied_hash == digest.hexdigest(), 'Delivery copy hash mismatch'
partial.rename(target)

review_name = 'EP11_生成复盘_20261022' + version + '.md'
review = destination / review_name
if review.exists():
    review = destination / (review.stem + '_' + uuid.uuid4().hex[:6] + '.md')
summary = (root / 'media_review/EP11_REVIEW_SUMMARY.md').read_text(encoding='utf8')
summary = summary.replace('详细逐段证据见同目录VISUAL_OBSERVATIONS.md及抽帧文件。',
                          '详细逐段记录已附在本文后半部分；抽帧保留在生产目录的media_review内。')
observations = (root / 'media_review/VISUAL_OBSERVATIONS.md').read_text(encoding='utf8')
with review.open('x', encoding='utf8') as stream:
    stream.write(f'交付结果：77段完整合成，1280×720、16:9、24fps；时长{duration:.3f}秒。\n\n')
    stream.write(f'生产目录：`{root}`。下文的资产谱系、接口记录和抽帧路径相对此生产目录。\n\n')
    stream.write(summary + '\n\n---\n\n' + observations)
report = {
    'status': 'DELIVERED', 'episode': 'EP11', 'segments': 77, 'missing': [],
    'file': str(target), 'source_file': str(source), 'sha256': copied_hash,
    'bytes': target.stat().st_size, 'actual_seconds': duration,
    'video': {'width': 1280, 'height': 720, 'fps': 24, 'codec': video['codec_name']},
    'audio': {'codec': audio['codec_name'], 'sample_rate': 48000, 'channels': 2},
    'provider_counts': dict(Counter(row['provider'] for row in assembly['segments'])),
    'final_decode_passed': True, 'copy_hash_matched': True,
    'visual_issue_policy': 'record_only_no_regeneration', 'review_file': str(review),
    'review_scope': 'three sampled frames per segment; not full audiovisual content verification',
    'delivered_at': datetime.now(timezone.utc).isoformat(),
    'preferred_destination': 'K:/KS4/06_output/ep11',
    'preferred_destination_error': ('K output directory and parent rejected write probes with PermissionError; delivered locally'
                                    if destination != Path('K:/KS4/06_output/ep11').resolve() else None),
}
(root / 'DELIVERY_REPORT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
status_file = root / 'PRODUCTION_STATUS.json'
status = json.loads(status_file.read_text(encoding='utf8'))
status.update(phase='delivered', pending=None, counts=batch['counts'], delivery=report)
status_file.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps(report, ensure_ascii=False), flush=True)
