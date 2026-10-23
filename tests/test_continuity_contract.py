"""Continuity input must describe all planned people, including offscreen people."""
import jsonschema
import pytest

from mecha_tools import pipeline as P


NEW_POLICY = {'director_policy': {
    'continuity_contract': {'require_actor_endpoints': True},
    'color_review': {'require_cut_evidence': True}}}


def state(condition='visible'):
    return {'position': 'beside the green door', 'facing': 'toward A',
            'holding': 'none', 'condition': condition}


@pytest.fixture
def continuity(monkeypatch):
    planned = [{'id': 1, 'scene': 1, 'seconds': 5,
                'characters': ['A::child', 'B::child']}]
    monkeypatch.setattr(P, 'cfg_of', lambda _: {
        'content_lines': [], 'scope': 'full',
        'director_policy': {'continuity_contract': {'require_actor_endpoints': True}}})
    monkeypatch.setattr(P, 'project_from_run', lambda _: None)
    monkeypatch.setattr(P, 'baseline', lambda *args: {'lines': [], 'dialogue': [], 'events': []})
    monkeypatch.setattr(P, 'scoped_baseline', lambda _: {})
    monkeypatch.setattr(P, 'states_of', lambda _: {'states': {}})
    monkeypatch.setattr(P, '_segments', lambda _: planned)
    row = {'id': 1, 'start_state': {'A::child': state(), 'B::child': state()},
           'end_state': {'A::child': state(), 'B::child': state()},
           'screen_direction': 'A left, B right', 'lighting': 'daylight through window',
           'transitions': []}
    return planned, row


@pytest.mark.parametrize('sides', [('start_state',), ('end_state',), ('start_state', 'end_state')])
def test_missing_person_cannot_hide_behind_another_person(continuity, sides):
    _, row = continuity
    for side in sides:
        del row[side]['B::child']
    errors, _ = P.validate_semantic('test', '06_continuity', {'segments': [row]})
    assert any('B' in error and '缺少' in error for error in errors), errors


def test_offscreen_person_is_valid_when_whereabouts_are_explicit(continuity):
    _, row = continuity
    row['start_state']['B::child'] = state('offscreen behind camera')
    row['end_state']['B::child'] = state('occluded by door, stays at same anchor')
    assert not P.validate_semantic('test', '06_continuity', {'segments': [row]})[0]


def test_historical_policy_keeps_its_original_coverage_gate(continuity, monkeypatch):
    _, row = continuity
    del row['start_state']['B::child']
    del row['end_state']['B::child']
    monkeypatch.setattr(P, 'cfg_of', lambda _: {'content_lines': [], 'scope': 'full'})
    assert not P.validate_semantic('test', '06_continuity', {'segments': [row]})[0]


def test_form_change_does_not_require_both_forms_at_both_endpoints(continuity):
    planned, row = continuity
    planned[0]['characters'] = ['A::child', 'A::hero', 'B::child']
    row['end_state']['A::hero'] = row['end_state'].pop('A::child')
    row['transitions'] = [{'from': 'A::child', 'to': 'A::hero', 'event_id': 'E1'}]
    assert not P.validate_semantic('test', '06_continuity', {'segments': [row]})[0]


def test_explicit_transformation_can_change_character_name(continuity):
    planned, row = continuity
    planned[0]['characters'] = ['A::child', 'Hero::adult', 'B::child']
    row['end_state']['Hero::adult'] = row['end_state'].pop('A::child')
    row['transitions'] = [{'from': 'A::child', 'to': 'Hero::adult', 'event_id': 'E1'}]
    assert not P.validate_semantic('test', '06_continuity', {'segments': [row]})[0]


@pytest.mark.parametrize('transitions', [[], [{'from': 'A::hero', 'to': 'A::child', 'event_id': 'E1'}]])
def test_endpoint_form_change_requires_a_forward_transition(continuity, transitions):
    planned, row = continuity
    planned[0]['characters'] = ['A::child', 'A::hero', 'B::child']
    row['end_state']['A::hero'] = row['end_state'].pop('A::child')
    row['transitions'] = transitions
    errors, _ = P.validate_semantic('test', '06_continuity', {'segments': [row]})
    assert any('有向' in error for error in errors), errors


def test_multi_step_forward_transformation_is_valid(continuity):
    planned, row = continuity
    planned[0]['characters'] = ['A::child', 'A::beast', 'B::child']
    row['end_state']['A::beast'] = row['end_state'].pop('A::child')
    row['transitions'] = [{'from': 'A::child', 'to': 'A::hero', 'event_id': 'E1'},
                          {'from': 'A::hero', 'to': 'A::beast', 'event_id': 'E2'}]
    assert not P.validate_semantic('test', '06_continuity', {'segments': [row]})[0]


def test_reverse_transition_cannot_authorize_cross_name_change(continuity):
    planned, row = continuity
    planned[0]['characters'] = ['A::child', 'Hero::adult', 'B::child']
    row['end_state']['Hero::adult'] = row['end_state'].pop('A::child')
    row['transitions'] = [{'from': 'Hero::adult', 'to': 'A::child', 'event_id': 'E1'}]
    errors, _ = P.validate_semantic('test', '06_continuity', {'segments': [row]})
    assert any('有向' in error for error in errors), errors


@pytest.mark.parametrize('field', ['position', 'facing', 'holding', 'condition'])
@pytest.mark.parametrize('bad', [None, 0, [], {}, '', ' \n\t'])
def test_state_fields_must_be_meaningful_text(continuity, field, bad):
    _, row = continuity
    row['start_state']['B::child'][field] = bad
    schema = P.run_stage_spec('06_continuity', NEW_POLICY)['schema']['properties']['segments']
    assert list(jsonschema.Draft202012Validator(schema).iter_errors([row]))


def test_lighting_whitespace_is_not_a_color_baseline(continuity):
    _, row = continuity
    row['lighting'] = ' \n\t'
    schema = P.run_stage_spec('06_continuity', NEW_POLICY)['schema']['properties']['segments']
    assert list(jsonschema.Draft202012Validator(schema).iter_errors([row]))
