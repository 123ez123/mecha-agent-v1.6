"""硬规则 QC 回归测试：故意错误样本必须被拦截；合格样本必须通过。"""
import json, re, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools.hard_qc import assess_prompt
from mecha_tools.skill_spec import MUSIC_LOCK

FIX = ROOT / 'tests' / 'fixtures'
STATES = json.loads((ROOT / 'output' / 'baseline' / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))
DIALOGUE = json.loads((ROOT / 'output' / 'baseline' / 'DIALOGUE_BASELINE.json').read_text(encoding='utf-8'))['dialogue']
CHARS = ['阿呜::普通儿童形态', '妈妈::日常形态', '炎狮::迷你人形机甲']
CTX1 = dict(segment_index=1, segment_total=4, expected_seconds=9, characters=CHARS, dialogue_ids=['D001'], states=STATES, dialogue_baseline=DIALOGUE)
CTX3 = dict(segment_index=3, segment_total=4, expected_seconds=14, characters=CHARS, dialogue_ids=['D004', 'D005'], states=STATES, dialogue_baseline=DIALOGUE)
G1 = (FIX / 'good_S001.txt').read_text(encoding='utf-8')
G3 = (FIX / 'good_S003.txt').read_text(encoding='utf-8')


def errs(text, ctx):
    r = assess_prompt(text, ctx)
    return r, '\n'.join(r['errors'])


def block(text, name):
    m = re.search(rf'(?ms)^{name}\n(.*?)(?=^\S+\n|\Z)', text)
    return m


# ---------- 合格样本 ----------
@pytest.mark.parametrize('text,ctx', [(G1, CTX1), (G3, CTX3)])
def test_good_samples_pass(text, ctx):
    r = assess_prompt(text, ctx)
    assert r['pass'], r['errors']
    assert all(not v.startswith('SKIPPED') for v in r['checks'].values()), r['checks']


# ---------- 用户指定的 9 类故意错误 ----------
def test_missing_character_state():
    bad = re.sub(r'炎狮（迷你人形机甲）：.*?\n', '炎狮：见资产编号 CHAR_03。\n', G1, count=1)
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '炎狮::迷你人形机甲' in e and '资产编号' in e


def test_context_dependent_phrase():
    bad = G1.replace('第一帧：画面左侧，妈妈背对镜头', '第一帧：和上一镜一样，妈妈依然背对镜头')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '上一镜' in e and '依然' in e


def test_wrong_timecode_gap():
    bad = G1.replace('4.0s–6.5s — CUT 2', '4.5s–6.5s — CUT 2')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '缺口' in e


def test_wrong_timecode_overlap():
    bad = G1.replace('4.0s–6.5s — CUT 2', '3.5s–6.5s — CUT 2')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '重叠' in e


def test_duration_sum_mismatch():
    bad = G1.replace('6.5s–9.0s — CUT 3', '6.5s–8.5s — CUT 3')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '≠ 片段总时长' in e


def test_duplicate_dialogue():
    bad = G1.replace('本片段全程无 BGM', '3.0–4.0秒，阿呜（再喊一遍）：「妈！酱油买回来了！」\n本片段全程无 BGM')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '重复' in e


def test_missing_music_lock():
    bad = G1.replace(MUSIC_LOCK, '本片段没有音乐。')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '无BGM硬锁' in e


def test_block_order_wrong():
    lens = re.search(r'(?s)光学与景别\n.*?(?=\n摄影机\n)', G1).group(0)
    cam = re.search(r'(?s)摄影机\n.*?(?=\n动作\n)', G1).group(0)
    bad = G1.replace(lens, '@@L@@').replace(cam, lens).replace('@@L@@', cam)
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '区块顺序' in e and '摄影机' in e


def test_over_15_seconds():
    bad = G1.replace('总时长 9 秒', '总时长 16 秒').replace('6.5s–9.0s — CUT 3', '6.5s–16.0s — CUT 3').replace('16:9，9秒', '16:9，16秒')
    r, e = errs(bad, dict(CTX1, expected_seconds=None))
    assert not r['pass'] and '超过 Skill 上限 15 秒' in e


def test_dialogue_too_dense():
    bad = G3.replace('1.0–6.8秒，妈妈（', '1.0–3.0秒，妈妈（')
    r, e = errs(bad, CTX3)
    assert not r['pass'] and '对白过密' in e


# ---------- 其他硬规则 ----------
def test_rewritten_and_missing_dialogue():
    bad = G3.replace('「妈妈的脾气是不是变好了呢？」', '「妈妈今天脾气好像变好了？」')
    r, e = errs(bad, CTX3)
    assert not r['pass'] and '改写' in e
    bad2 = re.sub(r'7\.5–11\.5秒，阿呜.*?\n', '', G3)
    r, e = errs(bad2, CTX3)
    assert not r['pass'] and '遗漏' in e


def test_wrong_speaker():
    bad = G3.replace('7.5–11.5秒，阿呜（挠头、低声自语）', '7.5–11.5秒，妈妈（低声自语）')
    r, e = errs(bad, CTX3)
    assert not r['pass'] and '说话者应为' in e


def test_dialogue_from_other_segment():
    bad = G1.replace('本片段全程无 BGM', '4.0–6.5秒，炎狮（礼貌）：「您好，初次见面，请多指……」\n本片段全程无 BGM')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '不在本段对白计划' in e


def test_vague_camera_and_missing_elements():
    bad = re.sub(r'(?s)(摄影机\n)CUT 1：.*?(\nCUT 2：)', r'\1CUT 1：摄影机在合适的位置，以适中的速度运动，构图良好。\2', G1)
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '笼统' in e


def test_music_elsewhere_and_positive_music():
    bad = G1.replace('无字幕、无水印', '无BGM、无字幕、无水印')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '只能写在「声音」区块' in e
    bad2 = G1.replace('厨房抽油烟机低频环境声。', '厨房抽油烟机低频环境声，轻快配乐渐起。')
    r, e = errs(bad2, CTX1)
    assert not r['pass'] and '音乐相关正向描述' in e


def test_unbound_asset_tag_and_too_many_exclusions():
    bad = G1.replace('无实传参考图；', '无实传参考图；@image1 为阿呜参考；')
    r, e = errs(bad, CTX1)
    assert not r['pass'] and '@image1' in e
    bad2 = G1.replace('无字幕、无水印、无额外人物、炎狮不得完整露出。', '无字幕、无水印、无额外人物、炎狮不得完整露出、无闪烁、无畸变。')
    r, e = errs(bad2, CTX1)
    assert not r['pass'] and '超过 Skill 上限 5 项' in e


def test_spec_mismatch_and_non_integer():
    bad = G1.replace('片段 01/04', '片段 02/04')
    r, e = errs(bad, CTX1); assert not r['pass'] and '片段编号' in e
    bad2 = G1.replace('总时长 9 秒', '总时长 9.5 秒').replace('6.5s–9.0s — CUT 3', '6.5s–9.5s — CUT 3')
    r, e = errs(bad2, dict(CTX1, expected_seconds=None)); assert not r['pass'] and '整数秒' in e


def test_missing_cut_marker_and_provisional_label():
    bad = G1.replace('4.0s HARD CUT\n', '')
    r, e = errs(bad, CTX1); assert not r['pass'] and '未写切法行' in e
    bad2 = G1.replace('临时', '暂定')
    r, e = errs(bad2, CTX1); assert not r['pass'] and '临时' in e


def test_slow_delivery_contradiction():
    bad = G3.replace('1.0–6.8秒，妈妈（', '1.0–5.5秒，妈妈（')
    r, e = errs(bad, CTX3)
    assert not r['pass'] and '表演与时长矛盾' in e


# ---------- 误伤处理 ----------
def test_false_positive_exemptions():
    # 剧本原文台词中的“刚才”在「」内，不应误伤；否定式“不依赖上一段”豁免；“阿呜一侧”不是笼统词
    ok = G1.replace('炎狮全程不动', '本段不依赖上一段，炎狮全程不动')
    r = assess_prompt(ok, CTX1)
    assert r['pass'], r['errors']
    r = assess_prompt(G3, CTX3)
    assert r['pass'] and '（阿呜一侧）' in G3


def test_soft_term_only_warns_outside_establishing_blocks():
    t = G1.replace('阿呜边走边喊，脚步轻快', '阿呜边走边喊，继续向前，脚步轻快')
    r = assess_prompt(t, CTX1)
    assert r['pass'] and any('继续' in w for w in r['warnings'])


def test_skips_are_reported_not_passed():
    r = assess_prompt(G1, {})
    assert r['checks']['对白覆盖'].startswith('SKIPPED') and r['checks']['角色状态'].startswith('SKIPPED')
