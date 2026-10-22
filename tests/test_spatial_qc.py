"""空间坐标与机位一致性 / 比例对照 回归测试（SKILL_SUPPLEMENT v1.2 §H §I）。

真实错例来自 output/runs/A/prompts_v1（只读复制到 tests/fixtures/spatial/），
必须被拦截；对应修正版必须在严格空间模式下通过完整硬 QC，且不需要人工核对。
"""
import json, re, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools.hard_qc import assess_prompt
from mecha_tools.spatial_qc import check_spatial, check_scale, parse_facing, parse_pos, Names

SP = ROOT / 'tests' / 'fixtures' / 'spatial'
CASES = json.loads((SP / 'cases.json').read_text(encoding='utf-8'))['cases']
STATES = json.loads((ROOT / 'output' / 'baseline' / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
DIALOGUE = json.loads((ROOT / 'output' / 'baseline' / 'DIALOGUE_BASELINE.json').read_text(encoding='utf-8'))['dialogue']
FIX = ROOT / 'tests' / 'fixtures'
G1 = (FIX / 'good_S001.txt').read_text(encoding='utf-8')
G3 = (FIX / 'good_S003.txt').read_text(encoding='utf-8')
CHARS = ['阿呜::普通儿童形态', '妈妈::日常形态', '炎狮::迷你人形机甲']
EXPECT = {4: ['罗盘矛盾', '前侧朝向', '身体左右'], 6: ['过肩左右', '越轴左右'], 8: ['几何左右', '几何朝向'],
          10: ['过肩左右'], 12: ['比例对照'], 17: ['过肩左右']}


def ctx_of(c, strict):
    return dict(segment_index=c['segment_id'], segment_total=c['segment_total'], expected_seconds=c['expected_seconds'],
                characters=c['characters'], dialogue_ids=c['dialogue_ids'], states=STATES, dialogue_baseline=DIALOGUE,
                aspect_ratio='16:9', spatial_strict=strict)


def g_ctx(idx, strict=True):
    if idx == 1:
        return dict(segment_index=1, segment_total=4, expected_seconds=9, characters=CHARS, dialogue_ids=['D001'],
                    states=STATES, dialogue_baseline=DIALOGUE, spatial_strict=strict)
    return dict(segment_index=3, segment_total=4, expected_seconds=14, characters=CHARS, dialogue_ids=['D004', 'D005'],
                states=STATES, dialogue_baseline=DIALOGUE, spatial_strict=strict)


# ---------- 真实错例必须拦截 / 修正版必须通过 ----------
@pytest.mark.parametrize('c', CASES, ids=lambda c: f"A_S{c['segment_id']:03d}")
def test_real_bad_examples_blocked(c):
    text = (SP / c['bad']).read_text(encoding='utf-8')
    r = assess_prompt(text, ctx_of(c, c['bad_mode'] == 'strict'))
    assert not r['pass']
    joined = '\n'.join(r['errors'])
    for sub in EXPECT[c['segment_id']]:
        assert f'[{sub}]' in joined or (sub == '比例对照' and '[比例对照]' in joined), (sub, joined)


@pytest.mark.parametrize('c', CASES, ids=lambda c: f"A_S{c['segment_id']:03d}")
def test_real_bad_examples_verbatim(c):
    """bad 样本除 S008（补了忠实声明）外与 run A 原文逐字一致。"""
    src = (ROOT / c['source'])
    if not src.exists():
        pytest.skip('run A 不在本工作区')
    bad = (SP / c['bad']).read_text(encoding='utf-8')
    orig = src.read_text(encoding='utf-8-sig')
    if c['bad_mode'] == 'legacy':
        assert bad == orig
    else:
        assert all(line in bad.splitlines() for line in orig.splitlines())


@pytest.mark.parametrize('c', CASES, ids=lambda c: f"A_S{c['segment_id']:03d}")
def test_corrected_versions_pass_strict(c):
    text = (SP / c['fixed']).read_text(encoding='utf-8')
    r = assess_prompt(text, ctx_of(c, True))
    assert r['pass'], r['errors']
    assert r['checks']['空间一致性'] == 'PASS', r['checks']
    assert r['checks']['比例对照'] == 'PASS', r['checks']
    assert not r['parsed']['spatial']['manual_review']
    assert r['parsed']['spatial']['declared']


def test_legacy_bad_without_relations_is_not_silently_passed():
    """S008 原文没有可解析的相对方位：旧版模式不能静默通过，必须要求人工核对。"""
    c = next(c for c in CASES if c['segment_id'] == 8)
    orig = (SP / c['bad']).read_text(encoding='utf-8')
    orig = re.sub(r'\n(?:空间坐标|机位坐标|本镜人物)：[^\n]*', '', orig)
    orig = re.sub(r'(顶部吸顶灯冷白补光。)空间坐标：[^\n]*', r'\1', orig)
    r = assess_prompt(orig, ctx_of(c, False))
    assert r['checks']['空间一致性'].startswith('MANUAL_REVIEW')
    assert r['parsed']['spatial']['manual_review']


# ---------- 合格样本 ----------
@pytest.mark.parametrize('text,idx', [(G1, 1), (G3, 3)], ids=['good_S001', 'good_S003'])
@pytest.mark.parametrize('strict', [True, False])
def test_good_samples_have_no_spatial_issue(text, idx, strict):
    r = assess_prompt(text, g_ctx(idx, strict))
    assert r['pass'], r['errors']
    assert r['checks']['空间一致性'] == 'PASS'
    assert not r['parsed']['spatial']['manual_review']


# ---------- 严格模式：声明缺失 / 无法解析 ----------
def strip_decl(t):
    return re.sub(r'\n(?:空间坐标|机位坐标|本镜人物)：[^\n]*', '', t)


def test_strict_requires_declaration():
    r = assess_prompt(strip_decl(G1), g_ctx(1, True))
    assert not r['pass'] and any('[空间声明]' in e for e in r['errors'])


def test_legacy_missing_declaration_is_manual_review_not_pass():
    r = assess_prompt(strip_decl(G1), g_ctx(1, False))
    assert r['pass']
    assert r['checks']['空间一致性'].startswith('MANUAL_REVIEW')
    assert r['parsed']['spatial']['manual_review']


def test_strict_requires_camera_line_per_cut():
    bad = G1.replace('机位坐标：原点南3.0m，高1.1m，镜头朝北。\n', '', 1)
    r = assess_prompt(bad, g_ctx(1, True))
    assert any('[空间声明] CUT 1' in e for e in r['errors'])


def test_unparseable_entry_requires_manual_review():
    bad = G1.replace('阿呜：原点东1.5m北1.0m，面朝西', '阿呜：大概在门口那边，面朝西')
    sp = check_spatial(bad, g_ctx(1, True))
    assert sp['manual_review'] and any('阿呜' in m for m in sp['manual_reasons'])


def test_ambiguous_direction_is_not_misread():
    n = Names({'阿呜': '阿呜', '妈妈': '妈妈'})
    assert parse_pos('原点东南偏南1.2m', {}, n) is None
    assert parse_facing('东南偏南', n) is None
    assert parse_facing('北偏西20°', n) == ('bearing', 340.0)
    assert parse_pos('原点东1.0m北1.0m', {}, n) == pytest.approx((1.0, 1.0))


# ---------- 严格几何：左右 / 朝向 / 方位词 / 越轴 / 反打 ----------
def test_geometry_frame_side_flip():
    bad = G1.replace('妈妈在画面左三分之一', '妈妈在画面右三分之一')
    r = assess_prompt(bad, g_ctx(1, True))
    assert any('[几何左右] CUT 1' in e and '妈妈' in e for e in r['errors'])


def test_geometry_facing_flip():
    bad = G1.replace('视线朝画面右（阿呜方向）', '视线朝画面左（阿呜方向）')
    r = assess_prompt(bad, g_ctx(1, True))
    assert any('妈妈' in e and ('[几何朝向]' in e or '[前侧朝向]' in e) for e in r['errors'])


def test_relative_word_must_match_coordinates():
    bad = G3.replace('阿呜前左约30°（妈妈一侧）', '阿呜前右约30°（妈妈一侧）')
    r = assess_prompt(bad, g_ctx(3, True))
    assert any('[几何方位] CUT 2' in e for e in r['errors'])


def test_camera_crossing_axis_while_claiming_same_side():
    bad = G3.replace('机位坐标：原点西0.96m北0.1m', '机位坐标：原点西0.96m北2.0m')
    r = assess_prompt(bad, g_ctx(3, True))
    assert any('[越轴] CUT 2' in e and '妈妈–阿呜' in e for e in r['errors'])


def test_declared_intentional_axis_cross_is_allowed():
    t = G3.replace('机位坐标：原点西0.96m北0.1m，高1.1m，镜头朝东北。反打保持在两人连线南侧（同侧，不越轴）。',
                   '机位坐标：原点西0.96m北2.0m，高1.1m，镜头朝东南。本镜有意越轴到连线北侧，两人画面左右互换。')
    t = t.replace('阿呜在画面右三分之一，左侧前景虚化的妈妈背影', '阿呜在画面左三分之一，右侧前景虚化的妈妈背影')
    t = t.replace('起始阿呜在画面右三分之一', '起始阿呜在画面左三分之一').replace('结束构图阿呜MCU，不越轴', '结束构图阿呜MCU')
    sp = check_spatial(t, g_ctx(3, True))
    assert not [e for e in sp['errors'] if 'CUT 2' in e and '[越轴]' in e], sp['errors']


def test_reverse_cut_must_state_axis_side():
    bad = G3.replace('反打保持在两人连线南侧（同侧，不越轴）。', '').replace('结束构图阿呜MCU，不越轴', '结束构图阿呜MCU')
    r = assess_prompt(bad, g_ctx(3, True))
    assert any('[反打轴线] CUT 2' in e for e in r['errors'])


def test_moving_character_end_position_needs_coordinates():
    c = next(c for c in CASES if c['segment_id'] == 8)
    t = (SP / c['fixed']).read_text(encoding='utf-8')
    t = re.sub(r'\n终点人物：[^\n]*', '', t)
    sp = check_spatial(t, ctx_of(c, True))
    assert sp['manual_review'] and any('镜内移动' in m for m in sp['manual_reasons'])


# ---------- 旧版启发式规则（无声明） ----------
def legacy(t):
    return check_spatial(t, {'characters': CHARS, 'states': STATES, 'spatial_strict': False})


LAYOUT = '场地布局\n摄影轴线为东西方向，摄影机默认在南侧。阿呜在画面右，面朝画面左（西）；妈妈在画面左，面朝画面右。\n\n'


def mk(cut1):
    return LAYOUT + '镜头模式\n0.0s–4.0s — CUT 1：测试\n\n光学与景别\nCUT 1：' + cut1 + '\n\n摄影机\nCUT 1：固定机位。\n'


def test_rule_ots_side():
    assert any('[过肩左右]' in e for e in legacy(mk('MS过肩，机位位于阿呜左后方约0.8m，阿呜后背在画面左前景。'))['errors'])
    assert not legacy(mk('MS过肩，机位位于阿呜左后方约0.8m，阿呜后背在画面右前景。'))['errors']


def test_rule_front_facing():
    assert any('[前侧朝向]' in e for e in legacy(mk('MCU，机位位于阿呜前左约30°，阿呜面朝画面右。'))['errors'])
    assert not [e for e in legacy(mk('MCU，机位位于阿呜前左约30°，阿呜面朝画面左。'))['errors'] if '前侧朝向' in e]


def test_rule_compass_contradiction():
    # 阿呜面朝西：右后方 = 东北，不可能在“轴线南侧”
    assert any('[罗盘矛盾]' in e for e in legacy(mk('MS，机位位于阿呜右后方约45°、轴线南侧。'))['errors'])
    assert not [e for e in legacy(mk('MS，机位位于阿呜左后方约45°、轴线南侧。'))['errors'] if '罗盘矛盾' in e]


def test_gaze_turn_is_not_body_facing():
    sp = legacy(mk('MCU，机位位于阿呜前左约30°，阿呜回头视线朝画面右。'))
    assert not [e for e in sp['errors'] if '前侧朝向' in e]


# ---------- 比例对照 ----------
def scale(t, chars=CHARS):
    return check_scale(t, {'characters': chars, 'states': STATES})


def test_scale_canonical_statement_passes():
    r = scale('炎狮：临时身高约25cm（约到阿呜膝盖下方，可整只装进书包）。')
    assert not r['errors'] and r['comparisons']


def test_scale_gross_error_blocked():
    r = scale('炎狮站着时头顶约到妈妈胸口。')
    assert r['errors'] and '比值' in r['errors'][0]


def test_scale_seated_conversion():
    bad = scale('中景：阿呜盘腿坐在地毯上；炎狮坐着时头顶约到阿呜胸口高度。')
    assert bad['errors']
    good = scale('中景：阿呜盘腿坐在地毯上；炎狮盘腿坐着时头顶约到盘腿坐着的阿呜肚脐高度。')
    assert not good['errors'], good


def test_scale_support_needs_manual_review():
    r = scale('炎狮被放在窗台中央，高度约与阿呜胸口齐平。')
    assert not r['errors'] and any('需人工核对' in w for w in r['warnings'])
