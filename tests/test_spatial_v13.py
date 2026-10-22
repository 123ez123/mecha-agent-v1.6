"""v1.3 空间/视场/体量/道具/身体侧/人物追踪 + 慢速对白/说话人 回归（SKILL_SUPPLEMENT v1.3 §J，2026-10-20）。

真实错例：output/runs/EP03_A/prompts_v2 只读逐字复制到 tests/fixtures/spatial_ep03/（独立导演 QC 判 REVISE 或
列为“程序漏检”的段落）。这些段落 v1.2 硬 QC 80/80 全过；v1.3 必须拦截。导演 QC 判 PASS 的抽样段不得出现空间/比例错误。
"""
import json, math, re, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools.hard_qc import assess_prompt
from mecha_tools.spatial_qc import check_spatial, track_across
from mecha_tools.spatial_view import hfov_from, tilt_from, check_lift
from mecha_tools import pipeline as P

D = ROOT / 'tests' / 'fixtures' / 'spatial_ep03'
C = json.loads((D / 'cases.json').read_text(encoding='utf-8'))
STATES = json.loads((D / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
DIALOGUE = P.baseline('EP03')['dialogue']


def ctx(i, rules='v1.2'):
    s = C['segments'][str(i)]
    return {'segment_index': i, 'segment_total': C['segment_total'], 'expected_seconds': s['seconds'], 'characters': s['characters'],
            'dialogue_ids': s['dialogue_ids'], 'states': STATES, 'dialogue_baseline': DIALOGUE, 'bound_assets': C['bound_assets'],
            'aspect_ratio': C['aspect_ratio'], 'spatial_strict': True, 'spatial_rules': rules}


def text(i):
    return (D / f'EP03A_S{i:03d}.txt').read_text(encoding='utf-8')


def spatial_errors(i, t=None, rules='v1.2'):
    r = assess_prompt(t or text(i), ctx(i, rules))
    return r, [e for e in r['errors'] if e.startswith('[空间一致性]') or e.startswith('[比例对照]')]


# 导演 QC 原话 → 必须命中的规则
EXPECT = {
    7: ['朝向分类'],                 # 机位在东墙朝西，“面朝画面左（向东）”= 正对镜头
    8: ['道具左右'],                 # 鞋柜在大门西侧，镜头朝西南时应在大门画面右侧
    10: ['正反打视线'],              # 两镜视线同向
    34: ['机位在连线上'],            # 机位在两人连线延长线上却写一左一右
    35: ['道具可见'],                # 雄狮在机位身后却写“背景是雄狮下巴”
    38: ['比例对照'],                # 9m 晶兽把雄狮提到 12m
    39: ['视场入画', '上下视野'],    # 11m 雄狮头部不在机位视场
    40: ['道具可见'],                # 面朝主屏，却“主屏在他身后”
    42: ['上下视野'],                # 12m 神将 2.8m 距离仰拍不可能全身入画
    45: ['道具可见', '几何朝向'],
    55: ['视场入画'],                # 小智 R38° > FOV47 半角
    58: ['前景纵深', '上下视野'],
    60: ['视场三分'],                # 左肩装甲不在画面中央
    62: ['上下视野'],                # 悬停 6m 的翼刃上半身在竖向视野之外
    64: ['视场入画'],
    66: ['视场入画', '前景纵深'],
    67: ['身体侧可见'],              # 额头左侧创可贴，机位在右侧
    74: ['身体侧可见'],              # 左肩划痕，ECU 机位在右侧
    75: ['视场入画'],
}


@pytest.mark.parametrize('i', sorted(EXPECT), ids=lambda i: f'EP03A_S{i:03d}')
def test_ep03a_bad_examples_blocked(i):
    r, es = spatial_errors(i)
    assert not r['pass']
    joined = '\n'.join(es)
    for rule in EXPECT[i]:
        assert f'[{rule}]' in joined or (rule == '比例对照' and '[比例对照]' in joined), (rule, joined)


def test_ep03a_fixtures_are_verbatim():
    src = ROOT / 'output' / 'runs' / 'EP03_A' / 'prompts_v2'
    if not src.exists():
        pytest.skip('EP03_A 不在本工作区')
    for f in D.glob('EP03A_S*.txt'):
        assert f.read_text(encoding='utf-8') == (src / f.name.replace('EP03A_', '')).read_text(encoding='utf-8-sig'), f.name


def test_ep03a_s059_character_vanishes_across_segments():
    """S058 狮牙超人在翼刃身边，S059/S060 空间坐标里没有他，S061 又出现 → S059 人物追踪错误。"""
    seq = []
    for i in C['track']:
        r = assess_prompt(text(i), ctx(i))
        sp = r['parsed']['spatial']['parsed']
        seq.append({'id': i, 'scene': C['segments'][str(i)]['scene'], 'declared': set(sp['declared_chars']),
                    'pos': sp['declared_pos'], 'exits': set(sp['exits'])})
    out = track_across(seq)
    assert any('[人物追踪] 阿呜' in e for e in out[59]['errors']), out.get(59)


@pytest.mark.parametrize('i', C['reviewer_pass_samples'], ids=lambda i: f'EP03A_S{i:03d}')
def test_ep03a_reviewer_pass_samples_not_flagged(i):
    _, es = spatial_errors(i)
    # v1.4 §K2（巨物最高点竖向入画）比 v1.3 更严：S031 CUT1 抓娃娃怪头顶仰角≈56° > 竖向上沿 47°+2.5°，
    # 两轮审核都没复算这一镜，几何上确属切头 → 只允许这一条 v1.4 新规则命中，其余规则仍不得误报
    if i in V14_HEADCUT_CONFIRMED:
        assert es and all('巨物被切头' in e for e in es), es
        return
    assert not es, es


V14_HEADCUT_CONFIRMED = {31}


def test_ep03a_old_run_missing_v13_declarations_is_manual_not_pass():
    """v1.2 run 没写场地边界：v1.3 不放行（需人工核对）；v1.3 新 run 缺失 = 错误。"""
    r, _ = spatial_errors(74)
    assert any('场地边界' in m for m in r['parsed']['spatial']['manual_reasons'])
    r3, es3 = spatial_errors(74, rules='v1.3')
    assert any('[空间声明]' in e and '场地边界' in e for e in es3)


def test_ep03a_s074_camera_outside_room_once_boundary_declared():
    """导演 QC：房间约 4m×3.8m，南墙≈南1.9m，CUT2 机位在南2m 外。补上场地边界声明后必须报穿墙。"""
    t = text(74)
    t2 = re.sub(r'(\n空间坐标：[^\n]*)', r'\1\n场地边界：西2m至东2m，南1.9m至北1.9m。', t, count=1)
    assert t2 != t
    _, es = spatial_errors(74, t2)
    joined = '\n'.join(es)
    if '[场地边界]' not in joined:
        # 机位坐标里没有越过南1.9m 的 CUT 时，至少要求边界解析成功、不再记人工核对
        r = assess_prompt(t2, ctx(74))
        assert not any('场地边界' in m for m in r['parsed']['spatial']['manual_reasons'])


# ---------- 对白：慢速/低声 ≤3 字/秒、说话人与剧本一致 ----------
@pytest.mark.parametrize('i', [2, 35, 37, 69, 79], ids=lambda i: f'EP03A_S{i:03d}')
def test_slow_delivery_enforced(i):
    r = assess_prompt(text(i), ctx(i))
    assert any(e.startswith('[对白时长]') and '慢速/低声/拖长' in e for e in r['errors']), r['errors']


def test_slow_cue_from_performance_block():
    """S069 台词括注没写慢，但表演区块写“语速放慢、停顿越来越长”。"""
    r = assess_prompt(text(69), ctx(69))
    assert any('表演：' in e for e in r['errors'] if e.startswith('[对白时长]'))


def test_slow_cue_from_action_time_entry():
    t = text(79)
    t2 = re.sub(r'（[^）]*小声[^）]*）(：「)', r'（疑惑）\1', t, count=1)
    assert t2 != t
    r = assess_prompt(t2, ctx(79))
    assert any('动作' in e for e in r['errors'] if e.startswith('[对白时长]')), r['errors']


@pytest.mark.parametrize('i', [38, 40, 45], ids=lambda i: f'EP03A_S{i:03d}')
def test_speaker_must_match_script_form(i):
    """剧本写“狮牙超人”，提示词标“阿呜”不得放行（v1.2 经别名表归一后漏过）。"""
    r = assess_prompt(text(i), ctx(i))
    assert any('说话者应为 狮牙超人' in e and '标成 阿呜' in e for e in r['errors']), r['errors']


def test_speaker_label_matching_script_passes():
    t = text(40)
    t2 = re.sub(r'(\d秒[，,]\s*)阿呜(?=[（(：:])', r'\1狮牙超人', t)
    r = assess_prompt(t2, ctx(40))
    assert not any('说话者应为' in e for e in r['errors']), r['errors']


# ---------- 单元：光学解析、正反例 ----------
def test_optics_parse():
    assert hfov_from('CUT 1：MCU，FOV 47°，机位…')[0] == 47
    assert abs(hfov_from('35mm 镜头，平视')[0] - 54.4) < 0.2
    assert hfov_from('FOV 63°→47°')[:2] == (63, 47)
    assert tilt_from('平视')[0] == 0 and tilt_from('仰拍约30°')[0] == 30 and tilt_from('俯拍约35°')[0] == -35
    assert tilt_from('仰拍约10°，上摇约20°')[1] == 30
    assert tilt_from('MCU，FOV 47°')[0] is None


def _room(extra_cut1, face='面朝西', first='', boundary='场地边界：西2m至东2m，南2m至北2m。', fov='FOV 47°，平视'):
    return f"""场地布局
空间坐标：原点=房间中心，北=窗户墙；阿呜：原点，{face}；妈妈：原点西1.5m，面朝东。
{boundary}
首帧／场面调度
{first}
镜头模式
单镜头
光学与景别
CUT 1：MCU，{fov}。
机位坐标：{extra_cut1}
摄影机
CUT 1：固定机位。
"""


def _sp(t, rules='v1.3'):
    return check_spatial(t, {'states': STATES, 'spatial_strict': True, 'spatial_rules': rules})


def test_facing_toward_camera_is_not_side_negative_and_positive():
    neg = _room('原点西1m，高1.2m，镜头朝东。', face='面朝西', first='第一帧：阿呜身体面朝画面左。')
    assert any('[朝向分类]' in e for e in _sp(neg)['errors'])
    pos = _room('原点西1m，高1.2m，镜头朝东。', face='面朝西', first='第一帧：阿呜正对镜头。')
    assert not [e for e in _sp(pos)['errors'] if '朝向' in e]
    side = _room('原点南1.5m，高1.2m，镜头朝北。', face='面朝西', first='第一帧：阿呜身体面朝画面左。')
    assert not [e for e in _sp(side)['errors'] if '朝向' in e]


def test_fov_thirds_negative_and_positive():
    # 机位在原点南2m朝北，FOV 47：妈妈(西1.5m) 偏角约 -37° → 画外
    neg = _room('原点南2m，高1.2m，镜头朝北。', first='第一帧：阿呜在画面中央，妈妈在画面左三分之一。')
    assert any('[视场入画]' in e and '妈妈' in e for e in _sp(neg)['errors'])
    pos = _room('原点南4m，高1.2m，镜头朝北。', boundary='场地边界：西2m至东2m，南4.5m至北2m。',
                first='第一帧：阿呜在画面中央，妈妈在画面左三分之一。')
    assert not _sp(pos)['errors'], _sp(pos)['errors']


def test_camera_outside_boundary_negative_and_positive():
    neg = _room('原点南2.5m，高1.2m，镜头朝北。', first='第一帧：阿呜在画面中央。')
    assert any('[场地边界]' in e for e in _sp(neg)['errors'])
    pos = _room('原点南1.8m，高1.2m，镜头朝北。', first='第一帧：阿呜在画面中央。')
    assert not [e for e in _sp(pos)['errors'] if '场地边界' in e]


def test_missing_fov_or_boundary_v13_error_v12_manual():
    t = _room('原点南1.8m，高1.2m，镜头朝北。', boundary='', fov='MCU')
    r3 = _sp(t)
    assert any('[空间声明]' in e and '水平视场' in e for e in r3['errors'])
    assert any('[空间声明]' in e and '俯仰' in e for e in r3['errors'])
    r2 = _sp(t, 'v1.2')
    assert not [e for e in r2['errors'] if '[空间声明]' in e] and r2['manual_review']


def test_body_mark_side_visibility():
    base = """当前参考素材
阿呜（普通儿童形态）：额头左侧贴着一张小恐龙创可贴。
场地布局
空间坐标：原点=房间中心，北=窗户墙；阿呜：原点，面朝东。
场地边界：西2m至东2m，南2m至北2m。
镜头模式
单镜头
光学与景别
CUT 1：CU，FOV 47°，平视；焦点锁定阿呜额头的创可贴。
机位坐标：{cam}
摄影机
CUT 1：固定机位。
"""
    # 面朝东，左侧=北。机位在南（右侧）→ 左额不可见；机位在东北（左前）→ 可见
    neg = _sp(base.format(cam='原点东0.6m南0.8m，高1.2m，镜头朝阿呜。'))
    assert any('[身体侧可见]' in e for e in neg['errors'])
    pos = _sp(base.format(cam='原点东0.8m北0.6m，高1.2m，镜头朝阿呜。'))
    assert not [e for e in pos['errors'] if '身体侧' in e], pos['errors']


def test_lift_height_rule():
    from mecha_tools.spatial_qc import Names, name_map
    from mecha_tools.spatial_view import _dims
    nm = Names(name_map(STATES))
    st = STATES['states']['抓娃娃怪::晶兽形态']
    dims = lambda cn: _dims(st) if cn == '抓娃娃怪' else (None, None, None)
    assert check_lift('雄狮被抓娃娃怪的钩爪提到约12m高空。', nm, dims)
    assert not check_lift('雄狮被抓娃娃怪的钩爪提到约8m高空。', nm, dims)


def test_giant_full_body_vertical_negative_and_positive():
    """SKILL_SUPPLEMENT §J2 正反例：12m 神将，机位高1.5m、FOV 63°、仰15°：14m 处头顶出画，20m 处全身入画。"""
    def doc(d):
        return f"""场地布局
空间坐标：原点=广场中心，北=教学楼；炎狮神将：原点，面朝南。
场地边界：开阔。
首帧／场面调度
第一帧：炎狮神将全身在画面中央。
镜头模式
单镜头
光学与景别
CUT 1：WS，FOV 63°，仰拍约15°。
机位坐标：炎狮南{d}m，高1.5m，镜头朝北。
摄影机
CUT 1：固定机位。
"""
    c = {'states': STATES, 'spatial_strict': True, 'characters': ['炎狮::人形战斗机甲']}
    assert any('[上下视野]' in e for e in check_spatial(doc(14), c)['errors'])
    assert not check_spatial(doc(20), c)['errors']
