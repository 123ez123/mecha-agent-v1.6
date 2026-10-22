"""Assemble selected provider outputs; missing segments yield labelled previews."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import video_channels as V


def probe(path):
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)],
                            capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
    data = json.loads(result.stdout)
    if not any(s.get('codec_type') == 'video' for s in data['streams']):
        raise V.VideoError('No valid video stream')
    return data


def natural(value):
    return [int(part) if part.isdigit() else part for part in re.split(r'(\d+)', value)]


def collect(manifest_path, state_root):
    manifest = V.read(manifest_path)
    jobs = manifest['jobs']
    ids = [job['id'] for job in jobs]
    if len(ids) != len(set(ids)):
        raise V.VideoError('Duplicate segment IDs in assembly manifest')
    batch = V.read(Path(state_root) / 'BATCH_REPORT.json') if (Path(state_root) / 'BATCH_REPORT.json').exists() else {}
    chosen = {row['id']: row.get('provider') for row in batch.get('jobs', []) if row['status'] == 'success'}
    rows = []
    for job in sorted(jobs, key=lambda j: natural(j['id'])):
        row = {'id': job['id'], 'wanted_seconds': None, 'status': 'missing'}
        try:
            row['wanted_seconds'] = V.prompt_seconds(job['prompt'])
            candidates = []
            for provider in V.PROVIDERS:
                task = V.task_dir(state_root, job['id'], provider) / 'task.json'
                if not task.exists():
                    continue
                state = V.read(task)
                if state['status'] == 'success' and len(state.get('files', [])) == 1:
                    candidates.append((provider, Path(state['files'][0])))
            requested = job.get('selected_provider') or chosen.get(job['id'])
            if requested:
                candidates = [candidate for candidate in candidates if candidate[0] == requested]
            if len(candidates) != 1:
                raise V.VideoError('No unique successful video selected; missing or ambiguous provider outputs')
            provider, path = candidates[0]
            data = probe(path)
            duration = float(data['format']['duration'])
            if duration <= 0:
                raise V.VideoError('Video duration must be positive')
            row.update(status='available', provider=provider, path=str(path.resolve()),
                       actual_seconds=duration, has_audio=any(s['codec_type'] == 'audio' for s in data['streams']))
        except Exception as exc:
            row['reason'] = str(exc)
        rows.append(row)
    return rows


def card(path, text, size=(1280, 720), banner=False):
    im = Image.new('RGBA' if banner else 'RGB', size, (170, 25, 30, 235) if banner else '#202735')
    draw = ImageDraw.Draw(im)
    font_path = Path('C:/Windows/Fonts/arial.ttf')
    font = ImageFont.truetype(str(font_path), 30 if banner else 42) if font_path.exists() else ImageFont.load_default(size=30)
    draw.text((24, 12 if banner else 300), text, font=font, fill='white')
    im.save(path)


def assemble(manifest_path, state_root, out_dir, execute=False):
    rows = collect(manifest_path, state_root)
    missing = [row['id'] for row in rows if row['status'] != 'available']
    result = {'status': 'INCOMPLETE_PREVIEW' if missing else 'ASSEMBLED_DRAFT', 'missing': missing, 'segments': rows,
              'settings': {'width': 1280, 'height': 720, 'fps': 24, 'audio': 'AAC stereo 48kHz'},
              'note': 'Technical assembly only; individual video content and audio require editorial review.'}
    if not execute:
        return {'dry_run': True, **result}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not any(row['status'] == 'available' for row in rows):
        result['status'] = 'NO_VIDEO'
        V.write(out / 'ASSEMBLY_REPORT.json', result)
        return result
    stem = 'episode_INCOMPLETE_PREVIEW' if missing else 'episode_assembled_draft'
    target = out / (stem + '.mp4')
    version = 2
    while target.exists():
        target = out / f'{stem}_v{version}.mp4'
        version += 1
    with tempfile.TemporaryDirectory(prefix='assembly_', dir=out) as temp_dir:
        temp = Path(temp_dir)
        banner = temp / 'banner.png'
        if missing:
            card(banner, 'INCOMPLETE PREVIEW - MISSING SEGMENTS', (1280, 60), banner=True)
        clips = []
        for index, row in enumerate(rows):
            is_gap = row['status'] != 'available'
            seconds = row.get('actual_seconds') if not is_gap else row['wanted_seconds']
            if is_gap and not seconds:
                row['assembly_note'] = 'Cannot infer missing duration; omitted and retained in missing list'
                continue
            source = Path(row['path']) if not is_gap else temp / f'gap_{index}.png'
            if is_gap:
                card(source, f'MISSING SEGMENT {row["id"]} - {seconds}s')
            clip = temp / f'clip_{index:05d}.mp4'
            cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y']
            if is_gap:
                cmd += ['-loop', '1']
            cmd += ['-i', str(source)]
            if missing:
                cmd += ['-loop', '1', '-i', str(banner)]
            audio = not is_gap and row['has_audio']
            if not audio:
                audio_index = 2 if missing else 1
                cmd += ['-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000']
            filters = ('[0:v]fps=24,scale=1280:720:force_original_aspect_ratio=decrease,'
                       'pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration=2[base];')
            filters += '[base][1:v]overlay=0:0:shortest=1[v]' if missing else '[base]null[v]'
            cmd += ['-filter_complex', filters, '-map', '[v]', '-map', '0:a:0' if audio else f'{audio_index}:a:0',
                    '-af', 'aresample=48000,apad', '-t', str(seconds), '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ar', '48000', '-ac', '2', str(clip)]
            subprocess.run(cmd, capture_output=True, check=True, timeout=600)
            clips.append(clip)
        concat = temp / 'concat.txt'
        concat.write_text(''.join("file '" + str(path).replace('\\', '/').replace("'", "'\\''") + "'\n" for path in clips), encoding='utf-8')
        partial = temp / 'assembled.mp4'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0',
                        '-i', str(concat), '-c', 'copy', '-movflags', '+faststart', str(partial)],
                       capture_output=True, check=True, timeout=600)
        media = probe(partial)
        partial.replace(target)
    result.update(file=str(target), actual_seconds=float(media['format']['duration']))
    V.write(out / 'ASSEMBLY_REPORT.json', result)
    return result
