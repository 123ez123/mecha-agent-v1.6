"""A different world can use the same stages and prompt layout without KS2 data."""
import json
from pathlib import Path

import pytest

from mecha_tools import pipeline as P, hard_qc, spatial_qc
from mecha_tools.script_parser import parse_script
from mecha_tools.project_profile import load
from mecha_tools.skill_spec import SKILL, block_spec


GENERIC_SKILL = SKILL.parent / 'GENERIC_PROJECT_SKILL.md'
GENERIC_SUPPLEMENT = SKILL.parent / 'GENERIC_PROJECT_SUPPLEMENT.md'


def make_project(root: Path, project_id: str, character: str) -> tuple[Path, Path]:
    d = root / project_id
    d.mkdir()
    (d / 'world.md').write_text(f'# {project_id}\n现代社区烘焙比赛；主角是{character}。\n', encoding='utf-8')
    (d / 'states.json').write_text(json.dumps({'_meta': {'project': project_id}, 'states': {
        f'{character}::日常': {'character': character, 'aliases': [character], 'provisional_size': {'height_m': 1.6}}
    }}, ensure_ascii=False), encoding='utf-8')
    (d / 'profile.json').write_text(json.dumps({
        'project_id': project_id, 'title': f'{project_id}的故事', 'audience': '成人', 'visual_style': '二维手绘水彩',
        'world': 'world.md', 'skill': str(GENERIC_SKILL), 'supplement': str(GENERIC_SUPPLEMENT),
        'states_seed': 'states.json'
    }, ensure_ascii=False), encoding='utf-8')
    script = d / 'script.txt'
    script.write_text(f'场1\n时：上午\n景：社区厨房\n人：{character}\n{character}：蛋糕好了。\n{character}端起盘子。\n', encoding='utf-8')
    return d / 'profile.json', script


def test_two_new_worlds_same_episode_are_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'ROOT', tmp_path)
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'output' / 'runs')
    a, script_a = make_project(tmp_path, 'bakery_a', '小叶')
    b, script_b = make_project(tmp_path, 'bakery_b', '小林')
    P.build_baseline('EP02', str(script_a), project=str(a))
    P.build_baseline('EP02', str(script_b), project=str(b))
    pa, pb = load(a), load(b)
    assert P.base_dir('EP02', pa) != P.base_dir('EP02', pb)
    assert P.base_dir('EP02', pa) != P.base_dir('EP02')
    ca = P.init_run('a_run', episode='EP02', project=str(a))
    cb = P.init_run('b_run', episode='EP02', project=str(b))
    for run, own, other in [('a_run', '小叶', '小林'), ('b_run', '小林', '小叶')]:
        P.export_packet(run, '01_script_analysis')
        packet = P.rj(P.run_dir(run) / 'packets' / '01_script_analysis.packet.json')
        material = json.dumps(packet, ensure_ascii=False)
        assert own in material and other not in material
        assert 'KS2' not in material and '阿呜' not in material and '机甲动画' not in material
        assert '二维手绘水彩' in material
        assert packet['materials']['skill_v2_full_text'] == GENERIC_SKILL.read_text(encoding='utf-8')
        assert packet['output_schema'] == P.stage_spec('01_script_analysis', pa)['schema']
    assert ca['project_id'] == 'bakery_a' and cb['project_id'] == 'bakery_b'
    assert block_spec(str(GENERIC_SKILL))['order'] == block_spec()['order']
    assert '角色与场景比例一致性' in P.stage_spec('08_director_qc', pa)['schema']['properties']['segments']['items']['properties']['scores']['required']
    assert '人物机甲比例一致性' in P.stage_spec('08_director_qc', None)['schema']['properties']['segments']['items']['properties']['scores']['required']
    assert all(not any(old in P.stage_spec(stage, pa)['task'] for old in ('KS2', '阿呜', '机甲', '夹娃娃')) for stage in P.STAGES)


def test_changed_world_requires_new_run_and_foreign_states_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'ROOT', tmp_path)
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'output' / 'runs')
    a, script = make_project(tmp_path, 'baking', '小叶')
    foreign = tmp_path / 'foreign.json'
    foreign.write_text(json.dumps({'_meta': {'project': 'other'}, 'states': {}}), encoding='utf-8')
    with pytest.raises(P.PipelineError, match='不属于项目'):
        P.build_baseline('EP01', str(script), states_from=str(foreign), project=str(a))
    P.build_baseline('EP01', str(script), project=str(a))
    P.init_run('baking_run', episode='EP01', project=str(a))
    (a.parent / 'world.md').write_text('世界规则已改变', encoding='utf-8')
    with pytest.raises(ValueError, match='项目材料已变更'):
        P.export_packet('baking_run', '01')
    with pytest.raises(P.PipelineError, match='项目世界观'):
        P.init_run('baking_run_new', episode='EP01', project=str(a))


def test_world_specific_size_rule_is_opt_in():
    states = {'娃娃店老板::日常': {'character': '娃娃店老板', 'provisional_size': {'height_m': 1.7}}}
    assert hard_qc.check_size_registry('', {}, states, list(states), legacy_world=False) == []
    assert any('20m' in e for e in hard_qc.check_size_registry('', {}, states, list(states), legacy_world=True))
    assert '阿呜' not in spatial_qc.name_map({'states': {}}, legacy_names=False)


def test_new_world_character_name_not_treated_as_legacy_typo(tmp_path):
    script = tmp_path / 'story.txt'
    script.write_text('场1\n景：海边\n人：阿鸣\n阿鸣：今天起航。\n', encoding='utf-8')
    new = parse_script(script, legacy_names=False)
    old = parse_script(script)
    line_new = next(x for x in new['lines'] if x['kind'] == 'dialogue')
    line_old = next(x for x in old['lines'] if x['kind'] == 'dialogue')
    assert not line_new['needs_review']
    assert '笔误' in line_old['review_reason']
