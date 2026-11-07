"""Exact script labels must survive prefix-overlapping state character names."""
import pytest
from mecha_tools.hard_qc import assess_prompt


@pytest.mark.parametrize('label,short', [('天狮子', '天狮'), ('地狮子', '地狮')])
def test_exact_script_label_is_not_shortened_by_state_name(label, short):
    ctx = {'legacy_world': False,
           'states': {'states': {short + '::晶兽': {'character': short}}},
           'dialogue_ids': ['D001'],
           'dialogue_baseline': [{'id': 'D001', 'speaker': label,
                                  'spoken': '天雷地火！', 'norm': '天雷地火'}]}
    def coverage_errors(who):
        result = assess_prompt('声音\n0.0–2.0秒，' + who + '（威严）：「天雷地火！」\n', ctx)
        return [e for e in result['errors'] if e.startswith('[对白覆盖]')]
    assert coverage_errors(label) == []
    assert any('说话者应为 ' + label in e for e in coverage_errors(short))
