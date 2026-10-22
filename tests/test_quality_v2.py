from pathlib import Path
import re
from prompt_qc import assess

EXAMPLE=Path(__file__).resolve().parents[1]/'examples'/'合格样例_10秒.txt'

def test_director_grade_complete_example_passes():
    result=assess(EXAMPLE.read_text(encoding='utf-8'))
    assert result['pass'],result['errors']
    assert result['shot_count']==2 and result['duration_seconds']==10

def test_independent_prompt_context_shortcut_is_blocked():
    text=EXAMPLE.read_text(encoding='utf-8').replace('男孩在画面左侧沿人行道向右走','男孩依然在画面左侧沿人行道向右走')
    result=assess(text)
    assert not result['pass']
    assert any('上文依赖' in error or '跨段' in error for error in result['errors'])

def test_missing_camera_details_are_blocked():
    text=EXAMPLE.read_text(encoding='utf-8')
    text=re.sub(r'(?s)光学与景别\n.*?\n\n摄影机', '光学与景别\n中景和特写。\n\n摄影机', text)
    text=re.sub(r'(?s)摄影机\n.*?\n\n动作', '摄影机\n缓缓推近。\n\n动作', text)
    result=assess(text)
    assert not result['pass']
    assert any('摄影机' in e or '光学与景别' in e for e in result['errors'])

def test_timeline_gap_is_blocked():
    text=EXAMPLE.read_text(encoding='utf-8').replace('4.0s–10.0s — CUT 2','4.5s–10.0s — CUT 2')
    result=assess(text)
    assert not result['pass']
    assert any('缺口/重叠' in e for e in result['errors'])

def test_over15_is_blocked():
    text=EXAMPLE.read_text(encoding='utf-8').replace('总时长 10 秒', '总时长 16 秒')
    result=assess(text)
    assert not result['pass']
    assert any('越界' in e for e in result['errors'])

def test_no_asset_without_description_is_blocked():
    text=EXAMPLE.read_text(encoding='utf-8')
    text=re.sub(r'(?s)当前参考素材\n.*?\n\n场地布局', '当前参考素材\n无。男孩依然在病床上。\n\n场地布局', text)
    result=assess(text)
    assert not result['pass']
    assert any('独立任务' in e or '临时外形' in e for e in result['errors'])
