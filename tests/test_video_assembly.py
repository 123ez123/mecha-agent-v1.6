import shutil
import subprocess
from pathlib import Path

import pytest

from mecha_tools import video_assembly as A, video_channels as V


@pytest.fixture
def clips(tmp_path):
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        pytest.skip('ffmpeg tools missing')
    # Exercise an audio-bearing 24fps clip and a silent 60fps clip.
    for i, fps in [(1, 24), (2, 60)]:
        path = tmp_path / f'input{i}.mp4'
        cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
               f'color=c={"red" if i == 1 else "blue"}:s=320x180:r={fps}:d=0.5']
        if i == 1:
            cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono']
        cmd += ['-t', '0.5', '-c:v', 'libx264', '-pix_fmt', 'yuv420p']
        if i == 1: cmd += ['-c:a', 'aac']
        subprocess.run(cmd + [str(path)], capture_output=True, check=True)
        V.write(tmp_path / 'state' / f'S{i:03d}' / ('jimeng' if i == 1 else 'runninghub') / 'task.json',
                {'status': 'success', 'task_id': f'test{i}', 'files': [str(path)]})
    jobs = [{'id': 'S002', 'prompt': '总时长5秒。测试。'}, {'id': 'S001', 'prompt': '总时长5秒。测试。'}]
    V.write(tmp_path / 'manifest.json', {'jobs': jobs})
    return tmp_path / 'manifest.json', tmp_path / 'state', tmp_path / 'output'


def test_mixed_provider_audio_and_frame_rates_assemble(clips):
    manifest, root, out = clips
    result = A.assemble(manifest, root, out, execute=True)
    assert result['status'] == 'ASSEMBLED_DRAFT'
    assert [r['id'] for r in result['segments']] == ['S001', 'S002']
    media = A.probe(result['file'])
    video = next(s for s in media['streams'] if s['codec_type'] == 'video')
    audio = next(s for s in media['streams'] if s['codec_type'] == 'audio')
    assert (video['width'], video['height'], video['r_frame_rate']) == (1280, 720, '24/1')
    assert audio['sample_rate'] == '48000' and audio['channels'] == 2
    # Do not stretch 0.5-second real source clips to the prompt's requested 5s.
    assert .8 <= result['actual_seconds'] <= 1.3


def test_missing_clip_generates_labelled_preview_with_gap(clips):
    manifest, root, out = clips
    data = V.read(manifest)
    data['jobs'].append({'id': 'S003', 'prompt': '总时长1秒。缺段。'})
    V.write(manifest, data)
    result = A.assemble(manifest, root, out, execute=True)
    assert result['status'] == 'INCOMPLETE_PREVIEW'
    assert result['missing'] == ['S003']
    assert 'INCOMPLETE_PREVIEW' in result['file']
    assert 1.8 <= result['actual_seconds'] <= 2.4


def test_no_available_video_emits_report_without_fake_movie(tmp_path):
    manifest = tmp_path / 'manifest.json'
    V.write(manifest, {'jobs': [{'id': 'S001', 'prompt': '总时长5秒。'}]})
    result = A.assemble(manifest, tmp_path / 'state', tmp_path / 'out', execute=True)
    assert result['status'] == 'NO_VIDEO'
    assert not list((tmp_path / 'out').glob('*.mp4'))
    assert (tmp_path / 'out/ASSEMBLY_REPORT.json').exists()


def test_ambiguous_two_successful_providers_require_selection(clips):
    manifest, root, out = clips
    V.write(root / 'S001/runninghub/task.json', V.read(root / 'S002/runninghub/task.json'))
    rows = A.collect(manifest, root)
    assert rows[0]['status'] == 'missing'
    data = V.read(manifest)
    next(j for j in data['jobs'] if j['id'] == 'S001')['selected_provider'] = 'jimeng'
    V.write(manifest, data)
    assert A.collect(manifest, root)[0]['provider'] == 'jimeng'


def test_stitch_preview_is_unpaid_and_does_not_write_output(clips):
    manifest, root, out = clips
    result = A.assemble(manifest, root, out)
    assert result['dry_run']
    assert not out.exists()
