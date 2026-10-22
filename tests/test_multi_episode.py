"""多剧集 + 通用说话者解析回归：
- 不在硬编码名单里的“名字：台词”必须记为对白（needs_review），不得静默变成动作行；
- 名单只用于校验/警告；“画面切换：”之类标签不是说话者；
- EP02 基准逐字节不变；任意剧本可生成基准到 output/baseline_<EP>/ 并初始化 run（状态库继承 EP02）。
"""
import json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools import pipeline as P, baseline as BL
from mecha_tools.script_parser import parse_script

FAKE = """第九十九集「测试」
场1
时：下午
景：公园
人：阿呜、炎狮
阿呜和炎狮在公园长椅边。一位老奶奶推着小车走过来。
老奶奶：（笑眯眯）小朋友，要不要买个气球？
阿呜：要！要红色的！
卖气球的大叔（喊）：最后三个啦！
画面切换：气球飞上天。
炎狮：气球……也是一种飞行器吗？
阿呜忽然停下脚步：等等，炎狮你别乱说话。
场2
时：傍晚
景：阿呜家
人：阿呜、妈妈、小黑
妈妈：回来啦？
小黑：喵——
阿呜把气球系在椅背上。
——第九十九集完——
"""


@pytest.fixture
def fake(tmp_path):
    f = tmp_path / 'EP99.txt'; f.write_text(FAKE, encoding='utf-8')
    return f


def by_line(parsed):
    return {l['line_no']: l for l in parsed['lines']}


def test_unknown_speaker_is_dialogue_with_review(fake):
    p = parse_script(fake); L = by_line(p)
    old = L[7]                                           # 老奶奶 不在任何名单
    assert old['kind'] == 'dialogue' and old['speaker'] == '老奶奶' and old['needs_review']
    assert old['source'] == 'program_parse(generic_speaker)' and old['spoken'].startswith('小朋友')
    assert '老奶奶' in p['unknown_speakers']
    # “卖气球的大叔（喊）：…” 名字像叙述（含“的”、超长）：不硬判为对白，但必须进入人工确认清单而不是静默吞掉
    assert L[9]['kind'] == 'dialogue' or 9 in {x['line_no'] for x in p['colon_action_lines']}


def test_cast_line_speaker_is_known(fake):
    p = parse_script(fake); L = by_line(p)
    assert L[18]['kind'] == 'dialogue' and L[18]['speaker'] == '小黑' and not L[18]['needs_review']   # 来自「人：」行
    assert '小黑' not in p['unknown_speakers']


def test_labels_and_narration_are_not_speakers(fake):
    p = parse_script(fake); L = by_line(p)
    assert L[10]['kind'] == 'action'                     # 画面切换：…
    assert L[12]['kind'] == 'dialogue' and L[12]['speaker'] == '阿呜'   # 行首人名+动作描述
    assert L[6]['kind'] == 'action'


def test_no_dialogue_silently_dropped(fake):
    p = parse_script(fake)
    actions_with_colon = {x['line_no'] for x in p['colon_action_lines']}
    for l in p['lines']:
        if l['kind'] == 'action' and '：' in l['raw']:
            assert l['line_no'] in actions_with_colon     # 含冒号的动作行都进人工确认清单
    assert 10 in actions_with_colon


def test_extra_speakers_config_only_validates(fake):
    p = parse_script(fake, extra_speakers={'老奶奶'})
    L = by_line(p)
    assert L[7]['kind'] == 'dialogue' and '老奶奶' not in p['unknown_speakers']


def test_ep02_baseline_unchanged():
    b = BL.build()
    base = ROOT / 'output' / 'baseline'
    assert json.loads((base / 'SCRIPT_BASELINE.json').read_text(encoding='utf-8')) == json.loads(json.dumps(b, ensure_ascii=False))
    assert json.loads((base / 'DIALOGUE_BASELINE.json').read_text(encoding='utf-8'))['dialogue'] == json.loads(json.dumps(b['dialogue'], ensure_ascii=False))


def test_ep03_baseline_exists_and_matches_script():
    d = ROOT / 'output' / 'baseline_EP03'
    sb = json.loads((d / 'SCRIPT_BASELINE.json').read_text(encoding='utf-8'))
    import hashlib
    script = ROOT / sb['script_path']
    assert hashlib.sha256(script.read_bytes()).hexdigest() == sb['script_sha256']
    assert sb['counts']['scenes'] == 4 and sb['counts']['events'] >= 40
    ev = json.loads((d / 'KEY_EVENTS.json').read_text(encoding='utf-8'))['events']
    assert all(e.get('source') == 'manual' or 'manual' in json.dumps(e, ensure_ascii=False) for e in ev)
    S = json.loads((d / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
    assert S['_meta']['inherited_from']['path'] == 'output/baseline/CHARACTER_STATES.json'
    assert '阿呜::普通儿童形态' in S['states']


def test_fake_script_end_to_end(fake, tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'EP_BASE_ROOT', tmp_path / 'out')
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'runs')
    r = P.build_baseline('EP99', str(fake))
    out = Path(r['out'])
    assert out == tmp_path / 'out' / 'baseline_EP99'
    for f in ('SCRIPT_BASELINE.json', 'DIALOGUE_BASELINE.json', 'KEY_EVENTS.json', 'CHARACTER_STATES.json', 'BASELINE_REPORT.md'):
        assert (out / f).exists(), f
    dl = json.loads((out / 'DIALOGUE_BASELINE.json').read_text(encoding='utf-8'))['dialogue']
    assert any(d['speaker'] == '老奶奶' for d in dl)
    assert '老奶奶' in (out / 'BASELINE_REPORT.md').read_text(encoding='utf-8')
    c = P.init_run('x99', 'full', episode='EP99')
    cfg = P.cfg_of('x99')
    assert cfg['episode'] == 'EP99' and cfg['spatial_strict'] is True
    pk = P.export_packet('x99', '01_script_analysis')
    assert pk['packet_sha256']
    txt = Path(pk['packet']).read_text(encoding='utf-8')
    assert '老奶奶' in txt
    S = json.loads((P.run_dir('x99') / 'states' / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
    assert S['_meta']['episode'] == 'EP99'


def test_init_autobuilds_and_rejects_changed_script(fake, tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'EP_BASE_ROOT', tmp_path / 'out')
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'runs')
    P.init_run('y1', 'scene:2', episode='EP98', script=str(fake))      # 无基准 → 自动生成
    assert (tmp_path / 'out' / 'baseline_EP98' / 'SCRIPT_BASELINE.json').exists()
    fake.write_text(FAKE + '阿呜：多一句\n', encoding='utf-8')
    with pytest.raises(P.PipelineError):
        P.init_run('y2', 'full', episode='EP98', script=str(fake))     # 剧本已变而基准未重建 → 拒绝
