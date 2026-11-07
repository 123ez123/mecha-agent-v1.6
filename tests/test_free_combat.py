import copy
import hashlib
import json
from pathlib import Path

import jsonschema
import pytest

from mecha_tools import director_policy as D, free_combat as F, pipeline as P
from mecha_tools.hard_qc import assess_prompt, parse_blocks
from mecha_tools.skill_spec import MUSIC_LOCK


ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / 'config/director_v1_7.json').read_text(encoding='utf-8'))
BASE = ROOT / 'output/baseline'
CTX = dict(segment_index=1, segment_total=4, expected_seconds=9,
           characters=['阿呜::普通儿童形态', '妈妈::日常形态', '炎狮::迷你人形机甲'],
           dialogue_ids=['D001'],
           states=json.loads((BASE / 'CHARACTER_STATES.json').read_text(encoding='utf-8')),
           dialogue_baseline=json.loads((BASE / 'DIALOGUE_BASELINE.json').read_text(encoding='utf-8'))['dialogue'],
           spatial_strict=True, allow_free_combat=True)


def free_text():
    # Structural compatibility fixture, not a claim that this is a reviewed fight.
    text = (ROOT / 'tests/fixtures/good_S001.txt').read_text(encoding='utf-8')
    heads, blocks, _ = parse_blocks(text)
    blocks['生成规格'] = '片段1/4；自由镜头；总时长9秒；16:9。\n' + F.MARKER
    blocks['镜头模式'] = '镜头数量、切点与单镜时长随高速攻防自由决定。'
    blocks['光学与景别'] = '由动作选择景别，兼顾交锋关系、接触和反应。'
    blocks['摄影机'] = '高速随攻防追踪与重新构图，强调冲势和受击反馈。'
    blocks['动作'] = '阵营：阿呜与炎狮同队练习，妈妈旁观。\n强弱：炎狮控制力量，不伤害阿呜。\n目标：双方演练闪避与配合。\n剧情结果：双方结束练习，原有持物不丢失。\n两人实时高速交锋，顺势闪避和应对。'
    return '\n\n'.join(h + '\n' + blocks[h].strip() for h in heads) + '\n'


def review(sid, text):
    return {'segment_id': sid, 'prompt_sha256': hashlib.sha256(text.encode()).hexdigest(), 'verdict': 'PASS',
            **{k: '依据本段原剧本与角色设定，核对阵营强弱和原结果，空间及身份保持连续。' for k in F.EVIDENCE}}


def test_free_mode_has_no_synthetic_cut_and_keeps_manual_spatial_review():
    result = assess_prompt(free_text(), CTX)
    assert result['pass'], result['errors']
    assert result['parsed']['shots'] is None
    assert result['parsed']['shot_timecodes'] == []
    assert result['parsed']['spatial']['manual_review'] is True
    assert result['checks']['摄影机要素'].startswith('MANUAL_REVIEW')


def test_old_policy_or_unmarked_text_cannot_use_free_mode():
    result = assess_prompt(free_text(), {**CTX, 'allow_free_combat': False})
    assert not result['pass'] and any('未启用' in e for e in result['errors'])
    result = assess_prompt(free_text().replace(F.MARKER, ''), CTX)
    assert not result['pass']


@pytest.mark.parametrize('label', ['阵营', '强弱', '目标', '剧情结果'])
def test_story_contract_cannot_be_dropped(label):
    text = '\n'.join(line for line in free_text().splitlines() if not line.startswith(label + '：'))
    result = assess_prompt(text, CTX)
    assert not result['pass'] and any(label in e for e in result['errors'])


@pytest.mark.parametrize('label', ['阵营', '强弱', '目标', '剧情结果'])
def test_empty_story_field_cannot_borrow_the_next_lines_value(label):
    text = '\n'.join(label + '：  ' if line.startswith(label + '：') else line for line in free_text().splitlines())
    result = assess_prompt(text, CTX)
    assert not result['pass'] and any(label in e for e in result['errors'])


@pytest.mark.parametrize('change,expected', [
    (lambda t: t.replace(MUSIC_LOCK, ''), '无BGM'),
    (lambda t: t.replace('总时长9秒', '总时长19秒'), '时长'),
    (lambda t: t.replace('妈！酱油买回来了！', '我不说原话。'), '对白'),
    (lambda t: t.replace('实时高速交锋', 'CUT 1：实时高速交锋'), '自由打斗模式'),
])
def test_free_choreography_does_not_disable_remaining_checks(change, expected):
    result = assess_prompt(change(free_text()), CTX)
    assert not result['pass'] and any(expected in e for e in result['errors']), result['errors']


def test_untimed_dialogue_still_has_a_total_duration_budget():
    import re
    text = re.sub(r'\d+(?:\.\d+)?[–—-]\d+(?:\.\d+)?秒[，,]\s*', '', free_text())
    good = assess_prompt(text, CTX)
    assert good['pass'], good['errors']
    heads, blocks, _ = parse_blocks(text)
    blocks['声音'] = '角色声线 阿呜：清亮童声。\n阿呜（坚定）：「' + '快' * 45 + '」\n' + MUSIC_LOCK
    text = '\n\n'.join(h + '\n' + blocks[h] for h in heads)
    result = assess_prompt(text, {**CTX, 'dialogue_ids': [], 'dialogue_baseline': []})
    assert any('对白最少需' in e for e in result['errors']), result['errors']
    assert not any('前没有时间区间' in e for e in result['errors'])


def test_free_review_requires_all_current_segments_and_all_evidence():
    text = free_text()
    rows = [review(1, text)]
    assert not D.validate(POLICY, '08_director_qc', {'cut_reviews': [], 'combat_reviews': rows}, texts={1: text})
    for bad_rows in ([], rows * 2):
        assert D.validate(POLICY, '08_director_qc', {'combat_reviews': bad_rows}, texts={1: text})
    assert any('快照' in e for e in D.validate(POLICY, '08_director_qc', {'combat_reviews': rows}, texts={1: text + '修改'}))
    for key in F.EVIDENCE:
        bad = copy.deepcopy(rows); bad[0][key] = ' ' * 50
        assert D.validate(POLICY, '08_director_qc', {'combat_reviews': bad}, texts={1: text})
    old_policy = copy.deepcopy(POLICY); old_policy.pop('free_combat')
    assert D.validate(old_policy, '08_director_qc', {'combat_reviews': rows}, texts={1: text})


def test_mixed_episode_keeps_timed_cut_coverage_and_free_segment_coverage_separate():
    from test_director_policy import cut_row
    texts = {1: free_text(), 2: 'CUT 1：中景推进，主体在同一场景。'}
    doc = {'combat_reviews': [review(1, texts[1])], 'cut_reviews': [cut_row(2, 1, texts[2])]}
    assert not D.validate(POLICY, '08_director_qc', doc, texts=texts)
    doc['cut_reviews'] = []
    assert D.validate(POLICY, '08_director_qc', doc, texts=texts)


def test_new_packet_schema_and_task_route_free_mode_without_mutating_old_spec():
    original = copy.deepcopy(P.stage_spec('08_director_qc', None))
    spec = D.apply_spec(original, '08_director_qc', POLICY)
    assert 'combat_reviews' not in original['schema']['properties']
    assert F.MARKER in spec['task']
    jsonschema.validate([review(1, free_text())], spec['schema']['properties']['combat_reviews'])
    assert spec['schema']['properties']['cut_reviews']['minItems'] == 0
    old = copy.deepcopy(POLICY); old.pop('free_combat')
    assert D.apply_spec(original, '08_director_qc', old)['schema']['properties']['cut_reviews']['minItems'] == 1


def test_pipeline_passes_only_the_frozen_policy_permission_into_hard_qc(tmp_path, monkeypatch):
    text = free_text().replace('片段1/4', '片段1/1')
    segment = {'id': 1, 'scene': 1, 'seconds': 9, 'characters': CTX['characters'], 'dialogue_ids': ['D001'], 'event_ids': []}
    config = {'scope': 'partial', 'episode': 'EP02', 'bound_assets': {}, 'aspect_ratio': '16:9',
              'spatial_strict': True, 'director_policy': copy.deepcopy(POLICY)}
    monkeypatch.setattr(P, 'run_dir', lambda _: tmp_path)
    monkeypatch.setattr(P, 'cfg_of', lambda _: config)
    monkeypatch.setattr(P, 'project_from_run', lambda _: None)
    monkeypatch.setattr(P, 'baseline', lambda *args: {'dialogue': CTX['dialogue_baseline']})
    monkeypatch.setattr(P, '_segments', lambda _: [segment])
    monkeypatch.setattr(P, 'states_of', lambda _: CTX['states'])
    monkeypatch.setattr(P, 'scoped_baseline', lambda _: {'dialogue': [d for d in CTX['dialogue_baseline'] if d['id'] == 'D001'], 'events': []})
    monkeypatch.setattr(P, 'review_snapshot', lambda *args: {'test_snapshot': True})
    monkeypatch.setattr(P, 'imported', lambda run, stage: {'prompts': [{'segment_id': 1, 'prompt_text': text}]} if stage == '07_prompts' else {'segments': []})
    report = P.evaluate_run('test')
    assert report['all_pass'], report
    assert report['spatial_manual_review']  # HARD_QC success still does not mean director approval.
    assert not list(tmp_path.iterdir())
    config['director_policy'].pop('free_combat')
    assert not P.evaluate_run('test')['all_pass']
