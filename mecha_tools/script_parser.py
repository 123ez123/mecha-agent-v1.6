"""剧本程序解析：场次 / 对白行 / 动作行。

纯规则解析，不调用任何模型。解析不了或有歧义的行会被标记 needs_review=True，
由人工（或导演模型）在 baseline 的 manual_review 中复核，复核结果单独标注来源。

v1.2（2026-10-20）泛化修复：说话者不再依赖硬编码名单。
  - 通用规则：行首「名字（可选括注）（可选语气）：台词」即对白行；名字为 1–5 个汉字/字母，
    不含叙述性虚词（的/了/着/地/得/在/把/被/从/向/和/与/正/又/就/都/还/也/才/却/便/他/她/它/这/那）。
  - 名单（KNOWN_SPEAKERS ∪ 剧本各场「人：」行 ∪ 调用方 extra_speakers）只用于校验：
    不在名单中的说话者仍记为对白，但 needs_review=True 并写明原因，绝不静默当成动作行。
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

SCENE_RE = re.compile(r'^场\s*(\d+)\s*$')
META_RE = re.compile(r'^(时|景|人)：(.*)$')
# 角色名：允许 “大彪/小智”、“阿呜”、“翼刃（机甲）”
SPEAKER_RE = re.compile(r'^(?P<spk>[\u4e00-\u9fffA-Za-z]{1,6}(?:（[\u4e00-\u9fff]{1,4}）)?(?:/[\u4e00-\u9fffA-Za-z]{1,6}(?:（[\u4e00-\u9fff]{1,4}）)?)*)\s*(?P<paren>（[^）]*）)?\s*[：:]\s*(?P<text>.+)$')
PAREN_RE = re.compile(r'（[^）]*）')
KNOWN_SPEAKERS = {'阿呜','阿鸣','妈妈','炎狮','大彪','小智','狮牙超人','洒水怪','炎狮神将','翼刃（机甲）','翼刃','阿呜/炎狮','大彪/小智'}
OFFSCREEN_TAGS = ('画外', '画外音', '门外', '心想')
GENERIC_SPEAKER_RE = re.compile(r'^(?P<spk>[\u4e00-\u9fffA-Za-z]{1,5}(?:（[\u4e00-\u9fff]{1,4}）)?(?:/[\u4e00-\u9fffA-Za-z]{1,5}(?:（[\u4e00-\u9fff]{1,4}）)?)*)\s*(?P<paren>（[^）]*）)?\s*[：:]\s*(?P<text>.+)$')
NARRATIVE_CHARS = set('的了着地得在把被从向和与正又就都还也才却便他她它这那')
META_KEYS = {'时', '景', '人'}
# 制作/叙述标签不是说话者（如 EP02 L48「画面切换：…」）；可扩展
NON_SPEAKER_LABEL_RE = re.compile(r'画面|镜头|切换|闪回|插入|特写|转场|字幕|背景|内容|注释|备注|提示|音效|场景|时间|地点|全景|空镜')


def cast_from_meta(text: str) -> set[str]:
    """从各场「人：」行收集角色名（含括注里的本名，如 狮牙超人（阿呜） → 狮牙超人、阿呜）。"""
    names = set()
    for line in text.splitlines():
        m = re.match(r'^\s*人\s*[：:](.*)$', line)
        if not m:
            continue
        for part in re.split(r'[、，,；;\s]+', m.group(1)):
            part = part.strip()
            if not part:
                continue
            names.add(part)
            base = re.sub(r'（[^）]*）', '', part).strip()
            if base:
                names.add(base)
            names.update(x for x in re.findall(r'（([^）]*)）', part) if x)
    return names


def _base_names(spk: str) -> list[str]:
    return [re.sub(r'（[^）]*）', '', x).strip() for x in spk.split('/')]


def cjk_len(s: str) -> int:
    return len(re.findall(r'[\u4e00-\u9fffA-Za-z0-9]', s))


def norm(s: str) -> str:
    """用于对白比对的规范化：去括号说明、去标点空白、统一省略号。"""
    s = PAREN_RE.sub('', s)
    return re.sub(r'[\s，。！？、；：,.!?;:…—\-“”"「」『』‘’\'·~～]+', '', s)


@dataclass
class Line:
    line_no: int
    scene: int
    kind: str  # dialogue / action / meta / title / scene_header / transition / end
    raw: str
    speaker: str | None = None
    delivery: str | None = None
    text: str | None = None
    spoken: str | None = None
    offscreen: bool = False
    needs_review: bool = False
    review_reason: str | None = None
    source: str = 'program_parse'


def parse_script(path: Path, extra_speakers: set[str] | None = None, legacy_names: bool = True) -> dict:
    text = path.read_text(encoding='utf-8-sig')
    lines = text.splitlines()
    roster = (set(KNOWN_SPEAKERS) if legacy_names else set()) | cast_from_meta(text) | set(extra_speakers or ())
    unknown_speakers: dict[str, list[int]] = {}
    colon_action: list[dict] = []
    scenes: list[dict] = []
    out: list[Line] = []
    scene = 0
    for no, raw in enumerate(lines, 1):
        t = raw.strip()
        if not t:
            continue
        m = SCENE_RE.match(t)
        if m:
            scene = int(m.group(1))
            scenes.append({'scene': scene, 'line_no': no, 'meta': {}})
            out.append(Line(no, scene, 'scene_header', t))
            continue
        if scene == 0:
            out.append(Line(no, 0, 'title', t));continue
        mm = META_RE.match(t)
        if mm and scenes:
            scenes[-1]['meta'][{'时':'time','景':'location','人':'characters'}[mm.group(1)]] = mm.group(2)
            out.append(Line(no, scene, 'meta', t));continue
        if t in ('转场',):
            out.append(Line(no, scene, 'transition', t));continue
        if t.startswith('——') and '完' in t:
            out.append(Line(no, scene, 'end', t));continue
        sm = SPEAKER_RE.match(t)
        gm = None
        known = bool(sm and (sm.group('spk') in roster or all(b in roster for b in _base_names(sm.group('spk')))))
        if not known and not (sm and any(sm.group('spk').startswith(n) and len(sm.group('spk')) > len(n) for n in roster if len(n) >= 2)):
            # 通用规则：不在名单里的“名字：台词”也是对白（后面标 needs_review），名字不得像叙述
            gm = GENERIC_SPEAKER_RE.match(t)
            if gm and (set(re.sub(r'（[^）]*）', '', gm.group('spk'))) & NARRATIVE_CHARS or gm.group('spk') in META_KEYS
                       or NON_SPEAKER_LABEL_RE.search(gm.group('spk'))):
                gm = None
        if known or gm:
            sm = sm if known else gm
            spk = sm.group('spk'); paren = sm.group('paren'); text = sm.group('text').strip()
            lead = re.match(r'^（([^）]*)）', text)
            if lead and not paren:
                paren = '（' + lead.group(1) + '）'
            # 台词正文中可能还有（动作说明）——保留原文 text，spoken 去掉括号说明
            spoken = PAREN_RE.sub('', text).strip()
            off = bool(paren and any(k in paren for k in OFFSCREEN_TAGS))
            ln = Line(no, scene, 'dialogue', t, spk, paren.strip('（）') if paren else None, text, spoken, off)
            if '/' in spk:
                ln.needs_review = True; ln.review_reason = '多人同声或分句台词（含 “/”），需人工确认分配'
            if legacy_names and spk == '阿鸣':
                ln.needs_review = True; ln.review_reason = '原文写作“阿鸣”，疑为“阿呜”笔误（不改原文，待确认）'
            if not known:
                ln.needs_review = True
                ln.review_reason = ((ln.review_reason + '；') if ln.review_reason else '') + f'说话者「{spk}」不在已知名单（KNOWN_SPEAKERS/各场“人：”行/状态库）中：按通用“名字：台词”规则记为对白，请人工确认是否新角色或笔误'
                ln.source = 'program_parse(generic_speaker)'
                unknown_speakers.setdefault(spk, []).append(no)
            out.append(ln);continue
        # 行内含 “描述：台词” 形式（如 “阿呜缩着脖子……：我、我……”）
        if '：' in t:
            head, _, tail = t.partition('：')
            starters = sorted((n for n in roster if len(n) >= 2 and '/' not in n and '（' not in n), key=len, reverse=True)
            if any(head.startswith(n) for n in starters) and len(tail) < 40:
                spk = next(n for n in starters if head.startswith(n))
                out.append(Line(no, scene, 'dialogue', t, spk, head, tail.strip(), PAREN_RE.sub('', tail).strip(), False,
                                True, '动作描述与台词同一行，说话者由行首人名推断', 'program_parse'))
                continue
        if re.search(r'[：:]\s*\S', t):   # 含冒号却未识别为对白：不静默吞掉，列入人工确认
            colon_action.append({'line_no': no, 'text': t[:60]})
        out.append(Line(no, scene, 'action', t))
    return {'file': path.name, 'scenes': scenes, 'lines': [asdict(x) for x in out],
            'roster': sorted(roster), 'unknown_speakers': unknown_speakers, 'colon_action_lines': colon_action}
