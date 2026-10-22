import hashlib
import json

import pytest

from scripts.revise_voice_prompts import build, canonical_speakers, revise_prompt, revise_style
from video_generate import audit_manifest


def test_group_speakers_keep_individual_voice_identities():
    assert canonical_speakers('裂空/雷犀/金刚（迷你）') == ['裂空', '雷犀', '金刚']
    assert canonical_speakers('阿呜/炎狮（机甲）') == ['阿呜', '炎狮']


def test_voice_note_adds_no_dialogue_and_preserves_original_text():
    original = '生成规格\n总时长5秒\n\n声音\n1.0–3.0秒，阿呜（惊讶）：「你好！」\n\n风格\n机甲动画\n'
    revised, names = revise_prompt(original, ['阿呜'], {'阿呜': '明亮童声。'})
    assert names == ['阿呜']
    assert '阿呜：明亮童声。' in revised
    assert revised.count('「你好！」') == 1
    assert revised.replace('固定角色声线（文字设定，无声音素材）：\n阿呜：明亮童声。\n'
                           '同一角色跨片段保持以上声线；本句情绪、音量与口型仍按下方剧本台词时间窗。\n', '') == original


def test_visual_style_replacement_is_limited_to_style_block():
    original = '灯光\n夕阳侧光。\n\n风格\n原有3D动画。\n\n输出设置\n720P，16:9，5秒。\n'
    revised = revise_style(original, '原有3D动画。', '喷漆与金属材质清楚。')
    assert revised.replace('喷漆与金属材质清楚。', '原有3D动画。') == original
    with pytest.raises(ValueError, match='differs'):
        revise_style(original, '不匹配', '新风格')
    with pytest.raises(ValueError, match='resolution'):
        revise_style(original, '原有3D动画。', '4K画质')


def test_missing_profile_stops_before_writing(tmp_path):
    original = '声音\n0.0–2.0秒，阿呜：「你好！」\n风格\n动画\n'
    final = tmp_path / 'final.json'
    final.write_text(json.dumps({'status': 'FINAL', 'items': [{'segment_id': 1, 'lines': [1, 1],
        'prompt_text': original, 'prompt_sha256': hashlib.sha256(original.encode()).hexdigest()}]}), encoding='utf-8')
    baseline = tmp_path / 'baseline.json'
    baseline.write_text(json.dumps({'dialogue': [{'line_no': 1, 'speaker': '阿呜'}]}), encoding='utf-8')
    profiles = tmp_path / 'profiles.json'
    profiles.write_text(json.dumps({'profiles': {}}), encoding='utf-8')
    out = tmp_path / 'new_version'
    with pytest.raises(ValueError, match='Missing voice profile'):
        build(final, baseline, profiles, out)
    assert not out.exists()


def test_manifest_audit_reports_image_order_without_submission(tmp_path):
    (tmp_path / 'red.png').write_bytes(b'red')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'jobs': [{'id': 'S001', 'prompt': '总时长5秒。{{asset:红}}挥手',
        'images': [{'name': '红', 'path': 'red.png'}]}]}), encoding='utf-8')
    report = audit_manifest(manifest)
    assert report['ok'] and report['errors'] == 0
    assert report['rows'][0]['bindings'][0]['name'] == '红'
    assert report['rows'][0]['bindings'][0]['named']
