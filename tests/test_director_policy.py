import copy
import hashlib
import json
from pathlib import Path

import jsonschema

from mecha_tools import director_policy as D, pipeline as P


POLICY = json.loads((Path(__file__).resolve().parents[1] / 'config/director_v1_7.json').read_text(encoding='utf-8'))


def budget_doc(seconds=600):
    return {'total_seconds': seconds, 'runtime_budget': {
        'target_seconds': 600, 'dialogue_floor_seconds': 390,
        'compression_choices': ['对白与行走并行，删除重复建立'], 'content_changes_needed': []}}


def test_old_894_second_plan_cannot_silently_pass_new_budget():
    assert D.validate(POLICY, '03_duration_estimate', budget_doc(894))
    assert not D.validate(POLICY, '03_duration_estimate', budget_doc(600))
    assert not D.validate(POLICY, '03_duration_estimate', budget_doc(894), full_episode=False)
    doc = budget_doc()
    doc['runtime_budget']['content_changes_needed'] = ['删除一句原台词才能容纳']
    assert any('尚未裁决' in e for e in D.validate(POLICY, '03_duration_estimate', doc))
    doc = budget_doc(300)
    assert any('对白下界' in e for e in D.validate(POLICY, '03_duration_estimate', doc))


def test_segmentation_cannot_self_approve_over_budget():
    doc = {'segments': [{'seconds': 15}] * 50, 'user_approved': True}
    assert D.validate(POLICY, '04_segmentation', doc)
    assert not D.validate(POLICY, '04_segmentation', {'segments': [{'seconds': 10}] * 60})


def cut_row(sid, cut, text):
    return {'segment_id': sid, 'cut_id': cut,
            'prompt_sha256': hashlib.sha256(text.encode()).hexdigest(),
            'checkpoints': ['start', 'mid', 'end'], 'verdict': 'PASS',
            'scale_evidence': '20m与0.2m约100:1；远景中迷你者只作轮廓，细节另镜呈现。',
            'layout_evidence': '镜头前后都以海岸入口为北，伙伴在机甲南侧脚后低处。',
            'camera_evidence': '0.4秒急摇从男孩落到伙伴，0.3秒落稳读清反应再切镜。',
            'continuity_evidence': '前镜盾面完整，后镜承接相同位置，伙伴不凭空换侧。',
            'color_evidence': '依据06本段lighting的窗外暖光，当前灯光段保持相同物理光源；反打只改变画面投影，未另加冷色滤镜。'}


def test_every_cut_requires_fresh_evidence_even_when_not_flagged_by_hard_qc():
    text = '光学与景别\nCUT 1：MS。\nCUT 2：CU。\n摄影机\nCUT 1：推进。\nCUT 2：固定。'
    rows = [cut_row(1, 1, text), cut_row(1, 2, text)]
    assert not D.validate(POLICY, '08_director_qc', {'cut_reviews': rows}, texts={1: text})
    assert D.validate(POLICY, '08_director_qc', {'cut_reviews': rows[:1]}, texts={1: text})
    assert D.validate(POLICY, '08_director_qc', {'cut_reviews': rows + rows[:1]}, texts={1: text})
    assert any('快照' in e for e in D.validate(POLICY, '08_director_qc', {'cut_reviews': rows}, texts={1: text + '变化'}))
    bad = copy.deepcopy(rows)
    bad[0]['verdict'] = 'REVISE'
    assert any('尚待修订' in e for e in D.validate(POLICY, '08_director_qc', {'cut_reviews': bad}, texts={1: text}))


def test_policy_schema_requires_real_review_fields_and_does_not_mutate_old_spec():
    original = copy.deepcopy(P.stage_spec('08_director_qc', None))
    new = D.apply_spec(original, '08_director_qc', POLICY)
    assert 'cut_reviews' in new['schema']['required']
    assert 'cut_reviews' not in original['schema']['required']
    row = cut_row(1, 1, 'CUT 1：MS。')
    schema = new['schema']['properties']['cut_reviews']
    jsonschema.validate([row], schema)
    row['checkpoints'] = ['start', 'end']
    assert list(jsonschema.Draft202012Validator(schema).iter_errors([row]))
    row = cut_row(1, 1, 'CUT 1：MS。')
    row['scale_evidence'] = '已确认'
    assert list(jsonschema.Draft202012Validator(schema).iter_errors([row]))


def test_new_task_overrides_old_duration_rule_but_old_runs_and_foreign_profiles_do_not():
    spec = P.run_stage_spec('03_duration_estimate', {'director_policy': POLICY})
    assert '630' in spec['task'] and 'runtime_budget' in spec['schema']['required']
    old = P.run_stage_spec('03_duration_estimate', {})
    assert 'runtime_budget' not in old['schema']['required']
    foreign = P.stage_spec('03_duration_estimate', {'id': 'another-project'})
    assert '600' not in foreign['task'] and '金刚' not in foreign['task']
    assert not D.validate(None, '04_segmentation', {'segments': [{'seconds': 999}]} )


def test_new_run_freezes_policy_and_exports_actual_model_instructions(tmp_path, monkeypatch):
    seed = tmp_path / 'seed'
    seed.mkdir()
    (seed / 'CHARACTER_STATES.json').write_text('{"states":{}}')
    skill = tmp_path / 'SKILL.md'
    skill.write_text('test skill')
    reference = tmp_path / 'references' / 'DIRECTOR_V1_7.md'
    reference.parent.mkdir()
    reference.write_text('frozen blocking and color instructions', encoding='utf-8')
    world = tmp_path / 'world.txt'
    world.write_text('test world')
    script = tmp_path / 'script.txt'
    script.write_text('test story')
    default = tmp_path / 'policy.json'
    default.write_text(json.dumps(POLICY, ensure_ascii=False), encoding='utf-8')
    monkeypatch.setattr(P, 'ROOT', tmp_path)
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'runs')
    monkeypatch.setattr(P, 'SKILL', skill)
    monkeypatch.setattr(P, 'WORLD', world)
    monkeypatch.setattr(P, 'DIRECTOR_POLICY', default)
    monkeypatch.setattr(P, 'base_dir', lambda *a, **kw: seed)
    monkeypatch.setattr(P, 'script_path', lambda *a, **kw: script)
    monkeypatch.setattr(P, 'numbered_script', lambda *a, **kw: 'test numbered story')
    monkeypatch.setattr(P, 'baseline', lambda *a, **kw: {
        'lines': [], 'dialogue': [], 'events': [], 'script_sha256': 'test'})
    cfg = P.init_run('new')
    assert cfg['director_policy']['runtime']['target_seconds'] == 600
    assert cfg['director_policy']['continuity_contract']['require_actor_endpoints'] is True
    assert cfg['director_policy']['color_review']['require_cut_evidence'] is True
    assert cfg['director_policy_reference'] == 'frozen blocking and color instructions'
    changed = copy.deepcopy(POLICY)
    changed['runtime']['target_seconds'] = 999
    changed['color_review']['require_cut_evidence'] = False
    default.write_text(json.dumps(changed), encoding='utf-8')
    reference.write_text('changed later', encoding='utf-8')
    for stage in ('01_script_analysis', '02_emotion_relations'):
        P.wj(P.run_dir('new') / 'imported' / f'{stage}.json', {})
    P.export_packet('new', '03_duration_estimate')
    packet = P.rj(P.run_dir('new') / 'packets/03_duration_estimate.packet.json')
    assert packet['materials']['director_policy']['runtime']['target_seconds'] == 600
    assert 'runtime_budget' in packet['output_schema']['required']
    assert '600' in packet['task'] and '630' in packet['task']
    for stage, doc in [('04_segmentation', {'segments': []}), ('05_asset_states', {}),
                       ('06_continuity', {'segments': []}), ('07_prompts', {'prompts': []})]:
        P.wj(P.run_dir('new') / 'imported' / f'{stage}.json', doc)
    P.export_packet('new', '08_director_qc')
    packet = P.rj(P.run_dir('new') / 'packets/08_director_qc.packet.json')
    assert 'color_evidence' in packet['output_schema']['properties']['cut_reviews']['items']['required']
    assert packet['materials']['director_policy_reference'] == 'frozen blocking and color instructions'


def test_color_evidence_is_required_only_for_opted_in_new_policy():
    text = 'CUT 1：MS。'
    row = cut_row(1, 1, text)
    del row['color_evidence']
    new_spec = D.apply_spec(P.stage_spec('08_director_qc', None), '08_director_qc', POLICY)
    schema = new_spec['schema']['properties']['cut_reviews']
    assert list(jsonschema.Draft202012Validator(schema).iter_errors([row]))
    assert any('色调' in error for error in D.validate(POLICY, '08_director_qc',
                                                      {'cut_reviews': [row]}, texts={1: text}))
    old_policy = copy.deepcopy(POLICY)
    old_policy.pop('color_review', None)
    old_spec = D.apply_spec(P.stage_spec('08_director_qc', None), '08_director_qc', old_policy)
    jsonschema.validate([row], old_spec['schema']['properties']['cut_reviews'])
    assert not D.validate(old_policy, '08_director_qc', {'cut_reviews': [row]}, texts={1: text})


def test_color_review_is_not_a_stale_snapshot_bypass():
    text = 'CUT 1：MS。'
    row = cut_row(1, 1, text)
    assert not D.validate(POLICY, '08_director_qc', {'cut_reviews': [row]}, texts={1: text})
    row['color_evidence'] = ' ' * 30
    assert any('色调' in e for e in D.validate(POLICY, '08_director_qc', {'cut_reviews': [row]}, texts={1: text}))
    row = cut_row(1, 1, text)
    assert any('快照' in e for e in D.validate(POLICY, '08_director_qc', {'cut_reviews': [row]}, texts={1: text + '冷暖改稿'}))


def test_frozen_rule_blocks_match_their_canonical_documents():
    root = Path(__file__).resolve().parents[1]
    reference = (root / 'skill/references/DIRECTOR_V1_7.md').read_text(encoding='utf-8')
    for key, end_marker in [('blocking_policy', '## 正反例与验证边界'),
                            ('color_review', '## 已验证与保留')]:
        rule = POLICY[key]
        canonical = (root / rule['canonical_source']).read_text(encoding='utf-8')
        block = canonical.split('## 执行条款', 1)[1].split(end_marker, 1)[0].strip()
        assert block in reference
        assert hashlib.sha256(block.encode('utf-8')).hexdigest() == rule['operative_text_sha256']
