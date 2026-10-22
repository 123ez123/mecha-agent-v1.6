"""v1.6 §M 用户裁决回归测试：不会飞 / 夹娃娃机怪兽 20m / 尺寸与注册表一致。"""
import copy, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mecha_tools.hard_qc import check_no_fly, check_size_registry, RULE_M2_CLAW_MONSTER_HEIGHT_M

STATES = {
    '炎狮::人形战斗机甲': {'character': '炎狮', 'form': '人形战斗机甲', 'aliases': ['炎狮神将'], 'can_fly': False,
                      'no_fly_names': ['炎狮', '雄狮', '炎狮神将'], 'provisional_size': {'height_m': 12, 'provisional': True}},
    '抓娃娃怪::晶兽形态': {'character': '抓娃娃怪', 'form': '晶兽形态', 'aliases': ['抓娃娃怪', '晶兽'],
                      'provisional_size': {'standing_height_m': 20, 'provisional': False, 'approved': True}},
    '翼刃::机甲形态': {'character': '翼刃', 'form': '机甲形态', 'aliases': ['翼刃'], 'provisional_size': {'height_m': 9}},
}
CH = list(STATES)


def test_rule_constant():
    assert RULE_M2_CLAW_MONSTER_HEIGHT_M == 20


# ---------- §M3 不会飞 ----------
def test_nofly_violation_caught():
    for bad in ['炎狮神将背后推进翼喷射，腾空而起。', '炎狮神将双脚蹬地，飞起约5m扑向抓娃娃怪。',
                '雄狮悬浮在半空中。', '炎狮神将推进器喷射升空。', '炎狮神将起飞追向东北。']:
        assert check_no_fly({'动作': bad}, STATES, CH), bad


def test_nofly_negation_and_exclusion_ok():
    assert not check_no_fly({'硬性排除': '无字幕；炎狮神将不飞行；无流血。'}, STATES, CH)
    assert not check_no_fly({'正向锁定': '炎狮神将不会飞，双脚始终踩地。'}, STATES, CH)
    assert not check_no_fly({'声音': '炎狮（懊恼）：「又让他抢走了！我要是会飞……」'}, STATES, CH)


def test_nofly_other_character_may_fly():
    txt = '翼刃振翅冲上云霄，飞走远去；炎狮神将懊恼地握紧拳头。'
    assert not check_no_fly({'动作': txt}, STATES, CH)
    assert not check_no_fly({'镜头模式': '飞走远去→炎狮神将握拳。'}, STATES, CH)


def test_nofly_not_checked_when_char_absent():
    assert not check_no_fly({'动作': '炎狮神将腾空而起。'}, STATES, ['翼刃::机甲形态'])


def test_nofly_subject_carry_over():
    assert check_no_fly({'动作': '炎狮神将后撤一步，背后推进翼展开，随即腾空。'}, STATES, CH)


# ---------- §M2 / §M4 尺寸 ----------
def test_size_matches_registry_ok():
    t = '抓娃娃怪（晶兽形态）：被晶石碎片污染的抓娃娃机晶兽，站高约20m；粉色机身。\n抓娃娃怪约20m在东北方。'
    assert not check_size_registry(t, {}, STATES, CH)


def test_size_mismatch_caught():
    for bad in ['抓娃娃怪（晶兽形态）：被晶石碎片污染的抓娃娃机晶兽，临时站高约9m；粉色机身。',
                '正向锁定：抓娃娃怪约9m在东北方。', '结束构图约9m高的抓娃娃怪全身入画。',
                '炎狮神将（人形战斗机甲）：身高约15m。']:
        assert check_size_registry(bad, {}, STATES, CH), bad


def test_size_distance_not_confused():
    ok = '剑身南距翼刃约1m，机位悬停到6m高的翼刃头冠旁；抓娃娃怪：原点东9m北3m；机位在抓娃娃怪西南方约7.6m的地面。'
    assert not check_size_registry(ok, {}, STATES, CH)


def test_claw_monster_registry_must_be_20m():
    st = copy.deepcopy(STATES); st['抓娃娃怪::晶兽形态']['provisional_size']['standing_height_m'] = 9
    errs = check_size_registry('抓娃娃怪站高约9m。', {}, st, CH)
    assert any('§M2' in e for e in errs)


def test_ep03_registry_is_20m_and_lion_no_fly():
    S = json.loads((ROOT / 'output' / 'baseline_EP03' / 'CHARACTER_STATES.json').read_text(encoding='utf-8'))['states']
    assert S['抓娃娃怪::晶兽形态']['provisional_size']['standing_height_m'] == 20
    assert S['抓娃娃怪::晶兽形态']['provisional_size']['provisional'] is False
    for k in ('炎狮::迷你人形机甲', '炎狮::巨大机械兽形', '炎狮::人形战斗机甲'):
        assert S[k]['can_fly'] is False
