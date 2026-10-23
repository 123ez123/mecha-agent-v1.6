"""v1.4 回归（SKILL_SUPPLEMENT v1.4 §K，2026-10-20）。

真实错例：output/runs/EP03_A/prompts_v3（独立复审通过但余量小，均分 90.24）只读逐字复制到 tests/fixtures/spatial_ep03_v3/。
复审在 DIRECTOR_QC_DETAIL.md / notes_v3.md / 08_director_qc.json 记录的问题 v1.3 硬 QC 80/80 全过；v1.4 必须拦截。
*_issueN.txt：按 TOOL_ISSUES.md 第 N 条引用的 v3 草稿原句重建（只替换被引用的那一句），用于工具误判回归。
"""
import json, re, sys, copy
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools.hard_qc import assess_prompt, check_meta_wording
from mecha_tools.spatial_qc import check_spatial, camera_moves, Names, name_map, track_across
from mecha_tools import spatial_view as SV
from mecha_tools import pipeline as P

D = ROOT / 'tests' / 'fixtures' / 'spatial_ep03_v3'
C = json.loads((D / 'cases.json').read_text(encoding='utf-8'))
STATES = json.loads((D / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
DIALOGUE = P.baseline('EP03')['dialogue']
NAMES = Names(name_map(STATES))


def ctx(i, rules='v1.4'):
    s = C['segments'][str(i)]
    return {'segment_index': i, 'segment_total': C['segment_total'], 'expected_seconds': s['seconds'], 'characters': s['characters'],
            'dialogue_ids': s['dialogue_ids'], 'states': STATES, 'dialogue_baseline': DIALOGUE, 'bound_assets': C['bound_assets'],
            'aspect_ratio': C['aspect_ratio'], 'spatial_strict': True, 'spatial_rules': rules}


def text(name):
    return (D / (name if name.endswith('.txt') else f'{name}.txt')).read_text(encoding='utf-8-sig')


def run(i, t=None, name=None):
    return assess_prompt(t or text(name or f'S{i:03d}'), ctx(i))


def errs(i, tag, **kw):
    return [e for e in run(i, **kw)['errors'] if f'[{tag}]' in e]


def test_v3_fixtures_are_verbatim():
    src = ROOT / 'output' / 'runs' / 'EP03_A' / 'prompts_v3'
    if not src.exists():
        pytest.skip('EP03_A 不在本工作区')
    fs = sorted(D.glob('S0[0-9][0-9].txt'))
    assert len(fs) == 80
    for f in fs:
        assert f.read_bytes() == (src / f.name).read_bytes(), f.name


# ---------------- §K1 审核说明外泄（S031 + 复审列出的 8 段）
REVIEWER_META = [31, 16, 54, 58, 61, 66, 67, 70, 74]


@pytest.mark.parametrize('i', REVIEWER_META, ids=lambda i: f'S{i:03d}')
def test_k1_reviewer_meta_notes_flagged(i):
    assert errs(i, '审核说明外泄'), i


def test_k1_real_fragments_each_flagged():
    for frag in ['（补充调度：剧本只写阿呜抱着炎狮变身，这里让变身后的小炎狮站上他的左肩，以便下一段从肩头跳下）',
                 '机位绕到碎片正南方贴地拍，狮牙超人与抓娃娃机左右互换，属有意越轴。',
                 '相对CUT 1对大彪和抓娃娃机是有意越轴（这两者在CUT 1中都在画外）。',
                 '为了拍到左额，本镜机位改放在摊位北侧，属有意越轴，画面左右关系与CUT 2互换。',
                 '背景人物的左右关系随之改变，属有意越轴，翼刃仍面朝画面左。']:
        assert check_meta_wording(frag), frag


@pytest.mark.parametrize('frag', [
    '两个孩子互换了手里的卡片，笑成一团。',
    '摊位左右两侧堆满旧玩具，彩旗在头顶飘。',
    '阿呜为了看清价签踮起脚尖，鼻尖几乎贴到纸上。',
    '有意越轴：机位在两人连线北侧，阿呜在画面右、面朝画面左。',
    '本镜为反打，有意越轴到两人身后（视角切换为孩子们的主观视线）。',
    '第二镜为有意越轴的反打：从两人身后看出去。',
    '相对CUT 1不越轴，阿呜仍在画面左。',
    '1.0–3.0秒，妈妈（小声）：「审核什么的我不懂，剧本只写了这些。」',
    '教学楼门口贴着学校剧本社的海报。',
])
def test_k1_normal_description_not_flagged(frag):
    assert not check_meta_wording(frag), check_meta_wording(frag)


@pytest.mark.parametrize('i', [1, 3, 5, 8, 13, 22, 29, 44, 49, 76, 78])
def test_k1_clean_v3_segments_not_flagged(i):
    assert not errs(i, '审核说明外泄')


# ---------------- §K2 巨物最高点 / 全身横向容纳
HEADCUT = {50: ['炎狮'], 52: ['炎狮'], 53: ['炎狮'], 59: ['炎狮'], 60: ['炎狮'], 61: ['炎狮'], 26: ['抓娃娃怪']}


@pytest.mark.parametrize('i', sorted(HEADCUT), ids=lambda i: f'S{i:03d}')
def test_k2_giant_head_out_of_frame_flagged(i):
    es = [e for e in errs(i, '上下视野') if '巨物被切头' in e]
    for who in HEADCUT[i]:
        assert any(who in e for e in es), (i, es)


def test_k2_s052_cut3_raised_sword_and_s026_raised_claw():
    assert any('CUT 3' in e and '举过头顶' in e for e in errs(52, '上下视野'))
    assert any('高高扬起' in e for e in errs(26, '上下视野'))


def test_k2_s060_both_wide_cuts():
    es = [e for e in errs(60, '上下视野') if '炎狮' in e]
    assert any('CUT 1' in e for e in es) and any('CUT 3' in e for e in es)


def test_k2_s033_lion_tail_out_of_frame():
    es = errs(33, '视场入画')
    assert any('全身」不成立' in e and '尾部' in e for e in es), es


@pytest.mark.parametrize('i', [24, 25, 35, 42, 54, 58])
def test_k2_reviewer_verified_windows_not_flagged(i):
    """复审逐段复算过“在竖向窗内”的巨物镜头（S024/S025/S035/S042/S054/S058）不得报切头。"""
    assert not [e for e in errs(i, '上下视野') if '巨物被切头' in e]


def test_k2_explicit_head_cut_exempt():
    t = text('S050').replace('CUT 1：EWS，FOV 84°，机位位于空地东南方的跑道上', 'CUT 1：EWS，FOV 84°，有意切头，两台巨物头部出画，机位位于空地东南方的跑道上')
    assert t != text('S050')
    assert not [e for e in errs(50, '上下视野', t=t) if '巨物被切头' in e]


def test_k2_transformation_segment_uses_small_form():
    """S067 本段炎狮由 12m 神将变回 25cm 迷你形态：写“迷你炎狮在画面…”不按 12m 核头顶。"""
    assert not [e for e in errs(67, '上下视野') if '巨物被切头' in e]


def test_k2_tilt_change_parsed():
    assert SV.tilt_from('仰拍约25°起逐渐加大到约45°')[1] == 45
    assert SV.tilt_from('仰拍约30°；4.0秒起以匀速上仰约10°')[1] == 40
    assert SV.tilt_from('平视；摄影机后拉并逐步下俯')[1] is None


# ---------------- §K3 场景物：别名、中心入画、已移走
def test_k3_s004_box_out_of_frame_by_coordinates():
    es = errs(4, '视场入画')
    assert any('义卖纸箱' in e and 'CUT 1' in e for e in es), es
    # CUT 2 纸箱被妈妈抱走：场景物坐标只代表起点，结束构图不核
    assert not any('CUT 2' in e and '义卖纸箱' in e for e in run(4)['errors'])


def test_k3_s007_removed_box_still_declared():
    assert any('义卖纸箱' in e for e in errs(7, '场景物'))


@pytest.mark.parametrize('i', [1, 3, 5, 6, 8, 9, 79, 80])
def test_k3_props_without_issue_not_flagged(i):
    assert not errs(i, '场景物')
    assert not [e for e in errs(i, '视场入画') if '场景物' in e]


def test_k3_prop_alias():
    t = text('S004')
    r = check_spatial(t, ctx(4))
    assert any('纸箱' in e for e in r['errors'])


# ---------------- §K4 “画面外”与几何
def test_k4_s080_door_in_frame_but_text_says_outside():
    assert any('房门' in e for e in errs(80, '画外矛盾'))


def test_k4_s020_chin_out_of_frame():
    assert any('大彪下巴' in e for e in errs(20, '视场入画'))


def test_k4_no_other_outside_contradictions_in_v3():
    bad = {i: errs(i, '画外矛盾') for i in range(1, 81) if i != 80}
    assert not {i: e for i, e in bad.items() if e}


# ---------------- §K5 TOOL_ISSUES 5–7
@pytest.mark.parametrize('name,i', [('S014_issue5', 14), ('S067_issue5', 67), ('S071_issue7', 71), ('S071', 71)])
def test_k5_no_spurious_unknown_end_camera(name, i):
    r = run(i, name=name)
    assert not [m for m in r['parsed']['spatial']['manual_reasons'] if '无法确定终点机位' in m]


@pytest.mark.parametrize('s,exp', [
    ('起始构图阿呜在画面中央偏右；妈妈绕到阿呜身旁拍肩后朝画面左走出画', False),
    ('CUT 3：8.0–12.0秒固定机位、固定FOV，保持构图；机位绕到摊位北侧拍', False),
    ('焦点先在妈妈，6.5秒转到她伸出的手', False),
    ('0.0–3.0秒摄影机以匀速绕到阿呜身后', True),
    ('镜头环绕两人一周', True),
    ('2.0–4.0秒向画面右横移约1m', True),
])
def test_k5_move_subject(s, exp):
    assert camera_moves(s, NAMES) is exp


def test_k5_issue7_push_end_camera_computed(monkeypatch):
    cams = []
    orig = SV.View.__init__
    def rec(self, cam, z, lens, *a, **k):
        cams.append(cam); orig(self, cam, z, lens, *a, **k)
    monkeypatch.setattr(SV.View, '__init__', rec)
    run(71, name='S071_issue7')
    assert any(abs(c[0] - 0.9) < 1e-6 and abs(c[1] - 0.1) < 1e-6 for c in cams), cams   # 起点东1.2北0.1 朝西推进 0.3m


def test_k5_push_units():
    t = text('S071_issue7').replace('推进约0.3m', '推近约30厘米')
    cams = []
    orig = SV.View.__init__
    SV.View.__init__ = lambda self, cam, *a, **k: (cams.append(cam), orig(self, cam, *a, **k))[1]
    try:
        run(71, t=t)
    finally:
        SV.View.__init__ = orig
    assert any(abs(c[0] - 0.9) < 1e-6 for c in cams)


def test_k5_issue6_facing_attached_to_subject():
    r = check_spatial(text('S019_issue6'), ctx(19))
    src = r['parsed']['facing_sources']
    assert not [w for w in r['warnings'] if '抓娃娃机 的朝向' in w]
    assert not any('当前参考素材' in x for x in src.get('抓娃娃机', []))
    assert any('面朝东北' in x for x in src.get('大彪', [])), src


def test_k5_issue6_object_after_preposition():
    t = text('S019').replace('本段：', '本段：', 1)
    # 合成：同句“炎狮站在狮牙超人右前方约1m的地面上，面朝西”——朝向属于炎狮
    from mecha_tools.spatial_qc import infer_scene
    blocks = {'场地布局': '本段：炎狮站在狮牙超人右前方约1m的地面上，面朝西；大彪说到抓娃娃机时面朝东北。'}
    _, face, _ = infer_scene(blocks, NAMES, None)
    assert face.get('炎狮') == 270 and face.get('大彪') == 45 and '阿呜' not in face and '抓娃娃机' not in face


# ---------------- §K6 台词引号内括注
@pytest.mark.parametrize('i,frag', [(2, '（拿起炎狮）'), (16, '（盯着他额头的创可贴）')])
def test_k6_parenthetical_inside_dialogue(i, frag):
    assert any(frag in e for e in errs(i, '对白时长'))


def test_k6_inner_quote_word_is_not_other_quote_dialogue():
    """TOOL_ISSUES#2：台词「…今天你说“不卖”的时候…」内层引号是台词本身，不得判“用其他引号书写的台词”。"""
    t = text('S076')
    m = re.search(r'今天你说不卖的时候', t)
    assert m
    t2 = t.replace('今天你说不卖的时候', '今天你说“不卖”的时候')
    es = run(76, t=t2)['errors']
    assert not [e for e in es if '其他引号' in e], es


@pytest.mark.parametrize('i', [10, 18, 21, 37, 68, 69, 71, 79])
def test_k6_clean_dialogue_not_flagged(i):
    assert not [e for e in errs(i, '对白时长') if '括注' in e]


# ---------------- §K8 同场转场/闪回（04/06）
def _seg06(i, pos):
    st = {'阿呜::普通儿童形态': {'position': pos, 'facing': '朝东', 'holding': '无', 'condition': '平静'}}
    return {'id': i, 'start_state': st, 'end_state': copy.deepcopy(st), 'screen_direction': '左→右', 'lighting': '日光', 'transitions': []}


@pytest.fixture
def run06(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_run_pipeline as T
    monkeypatch.setattr(P, 'RUNS', tmp_path / 'runs')
    monkeypatch.setattr(P, 'DIRECTOR_POLICY', tmp_path / 'historical_no_director_policy.json')
    return T, tmp_path


def _import(T, tmp, rid, stage, b):
    f, _ = T.write(rid, stage, b, tmp)
    return P.import_stage(rid, stage, str(f), T.G)


def test_k8_location_transition_skips_start_end_equality(run06):
    T, tmp = run06
    T.build_to('k8a', tmp, '05_asset_states')
    segs = [_seg06(1, '客厅'), _seg06(2, '卧室'), _seg06(3, '卧室'), _seg06(4, '卧室')]
    r = _import(T, tmp, 'k8a', '06_continuity', {'segments': copy.deepcopy(segs)})
    assert not r['ok'] and any('片段1→2' in e for e in r['errors'])
    segs[1]['transition_in'] = {'kind': 'location', 'note': '同场转场：从客厅转到傍晚卧室'}
    r = _import(T, tmp, 'k8a', '06_continuity', {'segments': segs})
    assert r['ok'], r


def test_k8_transition_declared_in_04(run06):
    T, tmp = run06
    T.build_to('k8b', tmp, '03_duration_estimate')
    b = T.body('04_segmentation')
    b['segments'][1]['transition_in'] = {'kind': 'time', 'note': '同场时间跳到傍晚'}
    assert _import(T, tmp, 'k8b', '04_segmentation', b)['ok']
    assert _import(T, tmp, 'k8b', '05_asset_states', T.body('05_asset_states'))['ok']
    segs = [_seg06(1, '客厅'), _seg06(2, '卧室'), _seg06(3, '卧室'), _seg06(4, '卧室')]
    r = _import(T, tmp, 'k8b', '06_continuity', {'segments': segs})
    assert r['ok'], r


def test_k8_flashback_end_resumes_from_pre_flashback(run06):
    T, tmp = run06
    T.build_to('k8c', tmp, '05_asset_states')
    segs = [_seg06(1, '客厅'), _seg06(2, '回忆：游乐园'), _seg06(3, '回忆：游乐园'), _seg06(4, '客厅')]
    segs[1]['transition_in'] = {'kind': 'flashback', 'note': '闪回到去年游乐园'}
    segs[3]['transition_in'] = {'kind': 'flashback_end', 'note': '闪回结束回到客厅'}
    assert _import(T, tmp, 'k8c', '06_continuity', {'segments': copy.deepcopy(segs)})['ok']
    segs[3]['start_state']['阿呜::普通儿童形态']['position'] = '厨房'
    r = _import(T, tmp, 'k8c', '06_continuity', {'segments': segs})
    assert not r['ok'] and any('片段1→4' in e for e in r['errors']), r


def test_k8_flashback_end_without_start_rejected(run06):
    T, tmp = run06
    T.build_to('k8d', tmp, '03_duration_estimate')
    b = T.body('04_segmentation')
    b['segments'][2]['transition_in'] = {'kind': 'flashback_end', 'note': 'x'}
    r = _import(T, tmp, 'k8d', '04_segmentation', b)
    assert not r['ok'] and any('flashback_end' in e for e in r['errors'])


def test_k8_mid_transition_time_range_checked(run06):
    T, tmp = run06
    T.build_to('k8e', tmp, '05_asset_states')
    segs = [_seg06(i, '客厅') for i in range(1, 5)]
    segs[0]['mid_transitions'] = [{'at_seconds': 99, 'kind': 'location', 'note': '段内转场'}]
    r = _import(T, tmp, 'k8e', '06_continuity', {'segments': segs})
    assert not r['ok'] and any('mid_transitions' in e for e in r['errors'])


def test_k8_track_across_skips_transition_segment():
    seq = [{'id': 1, 'scene': 4, 'declared': {'阿呜', '炎狮', '妈妈'}, 'pos': {'阿呜': [0, 0], '炎狮': [0.2, 0], '妈妈': [1, 0]}, 'exits': set()},
           {'id': 2, 'scene': 4, 'transition': True, 'declared': {'阿呜', '炎狮'}, 'pos': {'阿呜': [0, 0], '炎狮': [0.5, 0]}, 'exits': set()},
           {'id': 3, 'scene': 4, 'declared': {'阿呜', '炎狮', '妈妈'}, 'pos': {'阿呜': [0, 0], '炎狮': [0.5, 0], '妈妈': [1, 0]}, 'exits': set()}]
    assert 2 not in track_across(seq)
    seq[1]['transition'] = False
    assert 2 in track_across(seq)


# ---------------- 汇总：v3 复审列出的问题全部命中
def test_v3_reviewer_listed_issues_recall():
    listed = {2: '对白时长', 4: '视场入画', 7: '场景物', 16: '审核说明外泄', 20: '视场入画', 26: '上下视野', 31: '审核说明外泄',
              33: '视场入画', 50: '上下视野', 52: '上下视野', 53: '上下视野', 54: '审核说明外泄', 58: '审核说明外泄', 59: '上下视野',
              60: '上下视野', 61: '上下视野', 66: '审核说明外泄', 67: '审核说明外泄', 70: '审核说明外泄', 74: '审核说明外泄', 80: '画外矛盾'}
    miss = {i: t for i, t in listed.items() if not errs(i, t)}
    assert not miss, miss


def test_k4_s060_chest_tag_focus_out_of_frame():
    """复审 08：S060 CUT2“焦点锁定左肩装甲与胸前价签”，左肩居中，胸前价签约 L37° 在画外。"""
    es = errs(60, '视场入画')
    assert any('CUT 2' in e and '胸' in e for e in es), es
    assert not any('CUT 2' in e and '炎狮左肩' in e for e in es), es


def test_k4_transforming_giant_focus_part_not_guessed():
    """S041 本段由机械雄狮变为 12m 人形：省略主语的“胸前价签”无法确定按哪种体型 → 不猜。"""
    assert not [e for e in errs(41, '视场入画') if '焦点部位' in e]
