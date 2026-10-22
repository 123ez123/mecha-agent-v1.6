"""v1.5 回归（SKILL_SUPPLEMENT v1.5 §L，2026-10-20）。

真实错例：EP03_C v1、EP03_B、EP03_A v4 的提示词与 ctx/06 连续性，由 evaluate_run 的输入逐字快照到
tests/fixtures/spatial_v15/*.json（源 run 目录只读）。每一项：真实错例必须拦截 + 防误报用例不得报。
EP02 A/B/C：v1.5 报出的每条错误都必须已在 v1.4 报告里（不得新增误报）。
"""
import json, re, sys
from functools import lru_cache
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools.hard_qc import assess_prompt, check_context_terms, check_repeated_phrases, check_meta_wording
from mecha_tools.episode_v15 import check_episode
from mecha_tools.spatial_view import HEAD_CUT, OUT_FRAME
from mecha_tools.spatial_qc import check_spatial

D = ROOT / 'tests' / 'fixtures' / 'spatial_v15'


@lru_cache(None)
def load(tag):
    return json.loads((D / f'{tag}.json').read_text(encoding='utf-8'))


@lru_cache(None)
def seg(tag, i):
    d = load(tag); s = d['segments'][str(i)]
    ctx = dict(s['ctx'], states=d['states'], **d['shared_ctx'])
    return assess_prompt(s['text'], ctx)


@lru_cache(None)
def episode(tag):
    d = load(tag); e = d['episode']
    ids = e['ids']
    segs = {int(k): v for k, v in e['segs'].items()}
    cont = {int(k): v for k, v in e['cont'].items()}
    texts = {int(k): v['text'] for k, v in d['segments'].items()}
    return check_episode(ids, segs, cont, texts, d['states'])


def errs(tag, i):
    return seg(tag, i)['errors'] + episode(tag)[0].get(i, [])


def warns(tag, i):
    return seg(tag, i)['warnings'] + episode(tag)[1].get(i, [])


def has(lst, cat):
    return [e for e in lst if f'[{cat}]' in e]


# ---------------- 真实错例：必须拦截 ----------------
HIT = [
    # L1 机位入体/贴脸（C 审核：机位在人物/巨物体内；按形态体积与占地半径）
    ('EP03C', 4, '机位入体'), ('EP03C', 25, '机位入体'), ('EP03C', 38, '机位入体'), ('EP03C', 54, '机位入体'),
    ('EP03B', 39, '机位入体'), ('EP03B', 53, '机位入体'),
    # L2 机位在主体背后却锁脸/胸口
    ('EP03C', 10, '背面锁脸'), ('EP03C', 12, '背面锁脸'), ('EP03C', 13, '背面锁脸'), ('EP03B', 8, '背面锁脸'),
    # L3 手写左右/入画方向/画面中央与中央偏左
    ('EP03C', 80, '入画方向'), ('EP03B', 66, '入画方向'), ('EP03A_v4', 4, '视场三分'),
    # L4 完整入画/在机位背后/巨物遮挡
    ('EP03C', 31, '上下视野'), ('EP03C', 40, '上下视野'), ('EP03A_v4', 60, '上下视野'),
    ('EP03C', 36, '画外矛盾'), ('EP03B', 50, '画外矛盾'), ('EP03C', 26, '遮挡'), ('EP03B', 70, '遮挡'),
    # L5 对话正反打越轴不能用“有意越轴”豁免；B：自动越轴句无意义；视线
    ('EP03C', 72, '对话越轴'), ('EP03C', 76, '对话越轴'), ('EP03B', 79, '对话越轴'), ('EP03B', 81, '对话越轴'),
    ('EP03A_v4', 16, '对话越轴'), ('EP03B', 1, '越轴说明'), ('EP03B', 2, '越轴说明'), ('EP03C', 12, '越轴说明'),
    # L6 公共句未随状态更新（06 对照）/时段/道具尺寸
    ('EP03C', 8, '道具状态'), ('EP03C', 9, '道具状态'), ('EP03B', 54, '道具状态'), ('EP03B', 58, '道具状态'),
    ('EP03A_v4', 7, '道具状态'), ('EP03B', 78, '时段矛盾'), ('EP03B', 84, '时段矛盾'), ('EP03B', 66, '道具尺寸'),
    # L7 重复占位符/短语；B：本段不入画堆砌
    ('EP03C', 23, '重复短语'), ('EP03C', 24, '重复短语'), ('EP03A_v4', 4, '重复短语'), ('EP03B', 26, '不入画堆砌'),
    # L8 审核说明/评价性措辞
    ('EP03C', 47, '审核说明外泄'), ('EP03C', 59, '审核说明外泄'), ('EP03A_v4', 12, '审核说明外泄'), ('EP03A_v4', 25, '审核说明外泄'),
]


@pytest.mark.parametrize('tag,i,cat', HIT, ids=[f'{t}_S{i:03d}_{c}' for t, i, c in HIT])
def test_real_errors_caught(tag, i, cat):
    assert has(errs(tag, i), cat), errs(tag, i)


# ---------------- 防误报：必须不报 ----------------
NOT = [
    ('EP03A_v4', 37, '机位入体'),   # OTS 前景妈妈 0.28m：过肩前景只要求不进躯干
    ('EP03A_v4', 18, '机位入体'),   # OTS MCU 大彪左后方 0.3m
    ('EP03A_v4', 69, '机位入体'),   # “机位位于妈妈视线位置”= 主观位
    ('EP03A_v4', 49, '机位入体'),   # 机位明写在巨物“顶盖上方”
    ('EP03A_v4', 18, '视场三分'),   # “阿呜双手在画面中央”写的是部位
    ('EP03A_v4', 29, '视场三分'),   # 群众是一片人，不按中心点
    ('EP03B', 55, '视场三分'),      # 审核把“东偏北38°”误读：方位 52°，x≈-0.01，确在中央
    ('EP03B', 45, '机位入体'),      # 变身镜（形态不确定）
    ('EP03A_v4', 41, '机位入体'),
]


@pytest.mark.parametrize('tag,i,cat', NOT, ids=[f'{t}_S{i:03d}_no_{c}' for t, i, c in NOT])
def test_false_positive_guards(tag, i, cat):
    assert not has(errs(tag, i), cat), has(errs(tag, i), cat)


V15_CATS = ('机位入体', '背面锁脸', '入画方向', '对话越轴', '越轴说明', '道具状态', '时段矛盾', '道具尺寸', '重复短语', '不入画堆砌', '审核说明外泄', '画外矛盾')


def test_ep03a_v4_whole_episode_only_expected_segments():
    """A v4 是已过导演 QC 的终稿：v1.5 只允许在逐条复核过的段落报错（见 SCAN_v1_5.md）。"""
    allowed = {4, 7, 8, 12, 16, 25, 35, 46, 52, 59, 60, 63, 64, 66, 72, 74, 75}
    # v1.6：该夹具状态库仍是裁决前的临时 9m，§M2“用户裁决”报错属预期（见 test_user_rulings_v16），这里只看其他类别
    nm = lambda i: [e for e in errs('EP03A_v4', i) if not e.startswith('[用户裁决]')]
    bad = sorted(i for i in range(1, 81) if nm(i) and i not in allowed)
    assert not bad, {i: nm(i)[:2] for i in bad}
    assert not has(sum((errs('EP03A_v4', i) for i in range(1, 81)), []), '背面锁脸')


@pytest.mark.parametrize('tag', ['EP02A', 'EP02B', 'EP02C'])
def test_ep02_no_new_false_positives(tag):
    old = json.loads((D / f'{tag}_v14_errors.json').read_text(encoding='utf-8'))
    d = load(tag)
    new = {k: [e for e in errs(tag, int(k)) if e not in old.get(k, [])] for k in d['segments']}
    new = {k: v for k, v in new.items() if v}
    assert not new, new


# ---------------- L9 全集提醒：密度/单调/越轴频繁 ----------------
def test_episode_warnings_c_and_b():
    for tag in ('EP03C', 'EP03B'):
        ew = episode(tag)[2]
        assert any('[机位单调]' in w for w in ew) and any('[越轴频繁]' in w for w in ew), ew
    assert any(has(warns('EP03B', i), '镜头过密') for i in range(1, 85))


def test_episode_warnings_not_on_a_v4():
    assert episode('EP03A_v4')[2] == []
    assert not any(has(warns('EP03A_v4', i), '镜头过密') for i in range(1, 81))


# ---------------- L10 TOOL_ISSUES 逐条 ----------------
def test_c5_still_sleeping_is_warning_not_error():
    e, w = check_context_terms({'场地布局': '阿呜还在床上呼呼大睡。'})
    assert not e and w
    e, w = check_context_terms({'场地布局': '炎狮还在用那张价签。'})
    assert e


def test_c2_head_cut_phrase():
    assert HEAD_CUT.search('翼刃头顶在画面上方外')
    assert HEAD_CUT.search('头部出画')
    assert not HEAD_CUT.search('头顶的彩旗在画面上方')


def test_c6_out_frame_covers_benjing():
    assert re.search(OUT_FRAME, '妈妈本镜在画外')


def test_b7_fast_dialogue_aggregated_once():
    for tag, i in (('EP03C', 4), ('EP03B', 10), ('EP03A_v4', 4)):
        ws = [w for w in warns(tag, i) if w.startswith('[对白时长]') and '字/秒' in w]
        assert len(ws) <= 1, ws


def test_l7_repeat_guards():
    assert check_repeated_phrases('CUT 3：起始构图阿呜在画面中央偏左侧卧，结束构图翻身；有意越轴：机位在房间内，阿呜在画面中央偏左侧卧。')
    assert not check_repeated_phrases('CUT 1：起始构图大彪在画面左、阿呜在画面右，结束构图大彪在画面左、阿呜在画面右；不越轴。')


def test_l8_meta_guards():
    assert check_meta_wording('妈妈眉毛慢慢扬起（为下一段的惊喜做铺垫）。')
    assert not check_meta_wording('阿呜傲慢地抬起下巴，慢慢转身。')


def test_c3_motion_endpoint_not_height_comparison():
    # “侧身荡到抓娃娃怪胸前”是运动终点，不是身高对照
    assert not has(errs('EP03A_v4', 49), '比例对照')


def test_b1_b2_declared_form_alias_not_warned_as_undeclared():
    """B TOOL_ISSUES 1/2：驾驶空间内的阿呜（…狮牙超人）、恢复形态抓娃娃机里的“粉色旧抓娃娃机”不再报未声明形态。"""
    for i in list(range(40, 59)) + list(range(58, 72)):
        bad = [w for w in warns('EP03B', i) if '未声明形态' in w and ('狮牙超人' in w or '粉色旧抓娃娃机' in w)]
        assert not bad, (i, bad)


def test_b1_still_warns_truly_undeclared_form():
    d = load('EP03B'); s = d['segments']['45']
    ctx = dict(s['ctx'], states=d['states'], **d['shared_ctx'])
    states = d['states']['states'] if 'states' in d['states'] else d['states']
    decl = {states[c]['character'] for c in ctx['characters'] if c in states}
    taken = ''.join(tk for c in ctx['characters'] if c in states for tk in [states[c].get('form', '')] + list(states[c].get('aliases', [])) + list(states[c].get('required_tokens', [])))
    other = [st for sid, st in states.items() if st.get('character') in decl and sid not in ctx['characters']
             and len(st.get('form', '')) >= 3 and st['form'] not in taken]
    if not other:
        pytest.skip('no alternative form')
    t = s['text'].replace('\n当前参考素材\n', f'\n当前参考素材\n{other[0]["form"]}出现。\n', 1)
    assert any('未声明形态' in w for w in assess_prompt(t, ctx)['warnings'])


def test_b6_sentence_level_exit():
    d = load('EP03B')
    r = seg('EP03B', 26)
    ex = set(r.get('parsed', {}).get('spatial', {}).get('parsed', {}).get('exits', []))
    assert {'大彪', '小智'} & ex, ex
