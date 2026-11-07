"""空间坐标与机位一致性 QC + 比例对照 QC（SKILL_SUPPLEMENT v1.2 §H/§I，2026-10-20）。

两层检查：
  A. 严格几何（提示词写了机器可读空间声明时）：
     场地布局里一行 `空间坐标：原点=…，北=…；阿呜：原点东1.2m，面朝西；妈妈：原点西1.3m，面朝西。`
     光学与景别/摄影机区块每个 CUT 一行 `机位坐标：阿呜东北0.8m，高1.3m，镜头朝西南。`（镜头朝向可写角色名或 `北偏西20°`）
     可选 `本镜人物：…` 覆盖人物坐标（自该 CUT 起生效）；`终点人物：…` 镜内走位落点（核结束构图，并带入下一 CUT）。
     解析严格：“东南偏南1.2m”这类无法完整解释的写法不猜，记需人工核对。
     → 用二维向量计算：每个角色在画面左/右（镜头右向量点积）、面朝画面左/右、机位相对角色方位（前左/右后…）、
       机位罗盘标注（轴线南侧/东北侧…）、“画面左（西）”式罗盘注记、相邻 CUT 机位是否越过任意两名角色的连线
       （写“不越轴/同侧”却越过 → 错；越过而未写“有意越轴” → 错）、反打是否写明轴线同侧/越轴。
     严格模式（ctx['spatial_strict']，新 run 默认）下缺声明/缺某 CUT 机位坐标 = 错误；旧版模式 = 需人工核对。
  B. 文本启发式（任何提示词都跑，旧版无声明时是唯一手段）：
     R1 过肩：机位在 X 左后/左肩后 → X 必在画面右（右后 → 画面左）
     R2 前侧：机位在 X 前左 → X 面朝画面左（前右 → 面朝画面右）
     R3 罗盘：X 的朝向（场地布局推断）+ 相对方位词 → 机位罗盘方向，与同一子句的“南侧/东北侧/南端”比对
     R4 越轴：默认机位在南侧时，若某 CUT 写明在北侧拍摄，却保持两人与默认相同的左右关系 → 必然矛盾
     R5 罗盘注记：“画面左（西）”与机位/镜头朝向不符
     R7 身体左右：机位在 X 正面/前侧时，X 的右肩/右手在画面左（镜像）
  解析不出 → warnings + manual_review=True（要求导演 QC 人工核对，不静默放行）。
  C. 比例对照：“X（坐着时）头顶约到 Y（坐着的）胸口”等表述，按状态库尺寸 + 常见人体比例估算，偏差过大报错。

坐标约定：x=东、y=北；方位角 bearing 从北顺时针（北0 东90 南180 西270）。
"""
from __future__ import annotations
import json, math, re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DIR8 = {'北': 0, '东北': 45, '东': 90, '东南': 135, '南': 180, '西南': 225, '西': 270, '西北': 315,
        '北偏东': 30, '北偏西': 330, '南偏东': 150, '南偏西': 210, '东偏北': 60, '东偏南': 120, '西偏北': 300, '西偏南': 240}
DIRW = '北偏东|北偏西|南偏东|南偏西|东偏北|东偏南|西偏北|西偏南|东北|东南|西南|西北|东|西|南|北'
NUM = r'(\d+(?:\.\d+)?)'
EXTRA_NAMES = {'妈妈': '妈妈', '阿呜妈妈': '妈妈', '阿呜': '阿呜', '炎狮': '炎狮', '迷你炎狮': '炎狮', '机械雄狮': '炎狮',
               '炎狮神将': '炎狮', '雄狮': '炎狮', '狮牙超人': '阿呜', '大彪': '大彪', '小智': '小智', '洒水怪': '洒水怪', '翼刃': '翼刃'}
# 相对方位词 → (相对角色朝向的顺时针偏角, 类别)。类别决定角度语义：rear: ±(180-a)；front: ±a
REL_TABLE = [
    ('左肩后方', -150, 'rear'), ('右肩后方', 150, 'rear'), ('左肩后', -150, 'rear'), ('右肩后', 150, 'rear'),
    ('左后方', -135, 'rear'), ('右后方', 135, 'rear'), ('左后侧', -135, 'rear'), ('右后侧', 135, 'rear'),
    ('左后', -135, 'rear'), ('右后', 135, 'rear'), ('后左', -135, 'rear'), ('后右', 135, 'rear'),
    ('正前方偏左', -20, 'front'), ('正前方偏右', 20, 'front'), ('正面偏左', -20, 'front'), ('正面偏右', 20, 'front'),
    ('前方偏左', -20, 'front'), ('前方偏右', 20, 'front'),
    ('左前方', -45, 'front'), ('右前方', 45, 'front'), ('左前', -45, 'front'), ('右前', 45, 'front'),
    ('前左', -45, 'front'), ('前右', 45, 'front'),
    ('正前方', 0, 'front0'), ('正面', 0, 'front0'), ('正前', 0, 'front0'), ('前方', 0, 'front0'),
    ('正后方', 180, 'rear0'), ('身后', 180, 'rear0'), ('背后', 180, 'rear0'), ('正后', 180, 'rear0'), ('后方', 180, 'rear0'),
    ('左侧', -90, 'side'), ('右侧', 90, 'side'), ('正左', -90, 'side'), ('正右', 90, 'side'),
]
REL_MAP = {k: (v, c) for k, v, c in REL_TABLE}
REL_ALT = '|'.join(sorted(REL_MAP, key=len, reverse=True))
CAM_CTX = re.compile(r'机位|摄影机|相机|镜头(?:位于|在|置于|移到|放在|架在)|拍摄位置|从[^，。；]{0,8}(?:拍|看)')
MOVE_WORDS = re.compile(r'环绕|ARC|ORBIT|绕到|绕行|甩镜|WHIP|横移|摇到|转到|移到[^，。；]{0,6}(?:另一|对面)', re.I)
CAM_WORD = re.compile(r'机位|摄影机|相机|镜头|运镜|升降臂|斯坦尼康|手持')
NONCAM_SUBJ = re.compile(r'焦点|对焦|焦距|视线|目光|注意力|光斑|光线|阳光|影子|话题|台词|声音|画面主体')
TIMED = re.compile(r'\d+(?:\.\d+)?\s*(?:s|秒)|匀速|缓缓|慢慢|逐渐|逐步|随后|同时|跟随|跟拍|一边|边拍|镜内')


def camera_moves(ct: str, names: 'Names') -> bool:
    """v1.4（TOOL_ISSUES#5）：MOVE_WORDS 按主语区分——人物“绕到/转到…”是走位、焦点“转到…”是焦点转移，都不是运镜；
    “本镜机位改放在/机位绕到X侧”且本 CUT 写明固定机位、该子句无时间/运镜副词 → 只是交代机位放在哪，镜内不动。"""
    fixed = bool(re.search(r'固定机位|机位固定|锁定机位', ct))
    for m in MOVE_WORDS.finditer(ct):
        a = max(ct.rfind(c, 0, m.start()) for c in '。；;\n') + 1
        pre = ct[a:m.start()]
        cands = [(x.start(), 'non') for x in NONCAM_SUBJ.finditer(pre)] + [(x.start(), 'cam') for x in CAM_WORD.finditer(pre)]
        cands += [(n[0], 'who') for n in (names.find(pre) if names.alt else [])]
        kind = max(cands)[1] if cands else None
        if kind == 'who' and re.search(r'(?:机位|摄影机|镜头|相机)(?:跟着|跟随|随着?)[^，。；]{0,8}$', pre):
            kind = 'cam'
        if kind in ('non', 'who'):
            continue        # 焦点/视线转移，或人物走位
        if kind == 'cam' and fixed:
            e = min([x for x in (ct.find(c, m.end()) for c in '，,。；;\n') if x >= 0] or [len(ct)])
            cl = ct[max(ct.rfind(c, 0, m.start()) for c in '，,。；;\n：:') + 1:e]
            if not TIMED.search(cl):
                continue    # “机位绕到摊位北侧拍”：机位摆放说明
        return True
    return False


def _object_pos(s: str, start: int) -> bool:
    """v1.4（TOOL_ISSUES#6）：名字前同一子句里有及物动词/介词（指向/说到/看向/把/对着/在…），该名字是宾语，不是朝向词的主语。"""
    a = max(s.rfind(c, 0, start) for c in '，,。；;\n：:') + 1
    pre = s[a:start]
    return bool(re.search(r'(?:指向|指着|指|看向|望向|看着|盯着|对着|朝着|冲着|走向|跑向|奔向|冲向|飞向|扑向|说到|提到|讲到|想到|看到|抓|拿|抱|握|攥|捏|拎|举|递|推|拉|扶|追|把|将|给|被|让|和|与|跟|同|离|从|往|朝|向|对|在|到|绕过|越过)(?:[^，。；]{0,6}的)?\s*$', pre))


def _subj_before(ns, i, s, owner=None):
    """同一句中最近的、处于主语位置的前置名字；都在宾语位置时退回本行条目主语（“大彪（…）：…”）。"""
    b = [n for n in ns if n[1] <= i]
    for n in reversed(b):
        if not _object_pos(s, n[0]):
            return n[2]
    return owner


SIDE_BLOCK_PRE = re.compile(r'(?:朝|向|往|看|望|对|入|出|从|自)\s*$')
END_PRE = re.compile(r'(?:到|至|移)\s*$')
MOVE_FACE_RE = re.compile(r'(?:走向|跑向|奔向|冲向|移向)画面([左右])|向画面([左右])\s*(?:[（(][^）)]{1,4}[）)])?\s*(?:走|跑|前进|行进|移动|奔|冲)')
FACE_RE = re.compile(r'(?:面朝|面向|朝向|身体朝|脸朝|视线朝向|视线朝|视线看向|视线向|目光朝|目光看向|看向|望向|朝)\s*画面(?:中)?偏?([左右])')
POS_SIDE_RE = re.compile(r'画面(?:中)?偏?([左右])')


def unit(b: float) -> tuple[float, float]:
    r = math.radians(b); return (math.sin(r), math.cos(r))


def bearing(v) -> float:
    return math.degrees(math.atan2(v[0], v[1])) % 360


def adiff(a: float, b: float) -> float:
    d = abs((a - b) % 360); return min(d, 360 - d)


def dname(b: float) -> str:
    base = {'北': 0, '东北': 45, '东': 90, '东南': 135, '南': 180, '西南': 225, '西': 270, '西北': 315}
    return min(base, key=lambda k: adiff(base[k], b))


def sub(a, b): return (a[0] - b[0], a[1] - b[1])
def add(a, b): return (a[0] + b[0], a[1] + b[1])
def mul(a, k): return (a[0] * k, a[1] * k)
def dot(a, b): return a[0] * b[0] + a[1] * b[1]
def norm2(a): return math.hypot(a[0], a[1])


def _default_states() -> dict:
    p = ROOT / 'output' / 'baseline' / 'CHARACTER_STATES.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {'states': {}}


def name_map(states: dict | None, legacy_names: bool = True) -> dict[str, str]:
    """名称/别名 → 规范角色名（用于方位；形态差异不影响位置）。"""
    m = dict(EXTRA_NAMES) if legacy_names else {}
    for st in (states or {}).get('states', {}).values():
        ch = st.get('character')
        if not ch:
            continue
        m.setdefault(ch, ch)
        for a in st.get('aliases', []):
            if '(' not in a and '（' not in a and len(a) >= 2:
                m.setdefault(a, ch)
    return m


def strip_quotes(s: str) -> str:
    return re.sub(r'「[^」]*」', '「」', s)


def split_blocks(text: str):
    from .hard_qc import parse_blocks
    return parse_blocks(text)


def split_cuts(block: str) -> dict[int, str]:
    marks = [(m.start(), int(m.group(1))) for m in re.finditer(r'CUT\s*(\d+)\s*[：:]', block)]
    if not marks:
        return {1: block}
    out = {}
    for i, (pos, k) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(block)
        out[k] = out.get(k, '') + block[pos:end]
    return out


# ---------------------------------------------------------------- 文本解析工具
class Names:
    def __init__(self, nmap: dict[str, str]):
        self.map = nmap
        self.alt = '|'.join(sorted((re.escape(k) for k in nmap), key=len, reverse=True))
        self.rx = re.compile(self.alt) if self.alt else re.compile(r'(?!x)x')

    def find(self, s: str):
        return [(m.start(), m.end(), self.map[m.group(0)]) for m in self.rx.finditer(s)]


def clauses(s: str):
    """按 ，。；、换行 切子句，返回 (句序号, 子句文本, 子句在原文的起点)。"""
    out, sent, pos = [], 0, 0
    for m in re.finditer(r'[^，,。；;、\n]+|[，,。；;、\n]', s):
        t = m.group(0)
        if t in '。；;\n':
            sent += 1; continue
        if t in '，,、':
            continue
        out.append((sent, t, m.start()))
    return out


def extract_claims(text: str, names: Names) -> list[dict]:
    """抽取“X 在画面左/右”（pos）与“X 面朝画面左/右”（face）声明。"""
    res = []
    last_subj, last_sent = None, -1
    for sent, cl, off in clauses(text):
        if sent != last_sent:
            last_subj = None; last_sent = sent
        ns = names.find(cl)
        # 括号内容单独看：去掉（…）里的注记，避免“右肩（画面右）”被当成人物位置
        cl_np = re.sub(r'（[^）]*）|\([^)]*\)', lambda m: '　' * len(m.group(0)), cl)
        for fm in FACE_RE.finditer(cl_np):
            before = [n for n in ns if n[1] <= fm.start() and not _object_pos(cl, n[0])]
            subj = before[-1][2] if before else last_subj
            if subj:
                verb = fm.group(0)
                body = bool(re.match(r'(?:面朝|面向|朝向|身体朝|脸朝)', verb)) or (verb.startswith('视线朝') and not re.match(r'[后上下]', cl_np[fm.end():fm.end() + 1]))
                turned = bool(re.search(r'回头|转头|扭头|回望|侧头|偏头|抬头|低头|头朝', cl))
                res.append({'kind': 'face', 'who': subj, 'side': fm.group(1), 'text': cl.strip(), 'end': bool(re.search(r'结束|最终|落幅|停在', cl)),
                            'body': body and not turned and not re.match(r'[后]', cl_np[fm.end():fm.end() + 1])})
        face_spans = [(fm.start(), fm.end()) for fm in FACE_RE.finditer(cl_np)]
        for pm in POS_SIDE_RE.finditer(cl_np):
            if any(a <= pm.start() < b for a, b in face_spans):
                continue
            if SIDE_BLOCK_PRE.search(cl_np[max(0, pm.start() - 2):pm.start()]):
                continue
            tail = cl_np[pm.end():pm.end() + 4]
            if re.match(r'[^，。]{0,2}(?:入画|出画)', tail):
                continue
            before = [n for n in ns if n[1] <= pm.start()]
            after = [n for n in ns if n[0] >= pm.end() and n[0] - pm.end() <= 12]
            # “面朝画面左的阿呜”：名字是宾语，不算位置
            subj = sorted({n[2] for n in before}) if before else ([after[0][2]] if after else [])
            # 一个子句里多个名字且以“与/和”连接 → 都算；否则取最近的那个
            if before and len({n[2] for n in before}) > 1:
                seg = cl_np[before[0][0]:pm.start()]
                if not re.search(r'与|和|及|跟', seg):
                    subj = [before[-1][2]]
            is_end = bool(re.search(r'结束|最终|落幅|停在', cl)) or bool(END_PRE.search(cl_np[max(0, pm.start() - 2):pm.start()]))
            for s_ in subj:
                res.append({'kind': 'pos', 'who': s_, 'side': pm.group(1), 'text': cl.strip(), 'end': is_end})
        if ns:
            last_subj = ns[-1][2]
    return res


def find_anchors(text: str, names: Names) -> list[dict]:
    """机位相对角色方位：机位位于X右后方约45°、越过X右肩、从X身后拍…"""
    out = []
    rx = re.compile(rf'(越过|(?<![擦穿划掠飞跳走经绕滑跨扫通])过|从)?\s*({names.alt})(?:的)?\s*({REL_ALT}|左肩|右肩)(?:\s*(?:约|大约)?\s*{NUM}\s*°)?')
    for m in rx.finditer(text):
        pre_sent = text[max(text.rfind('。', 0, m.start()), text.rfind('；', 0, m.start()), text.rfind('\n', 0, m.start()), text.rfind('：', 0, m.start()) if '机位' not in text[max(0, m.start() - 30):m.start()] else -1) + 1:m.start()]
        rel = m.group(3); via = m.group(1)
        after = text[m.end():m.end() + 6]
        if rel in ('左肩', '右肩'):
            if via not in ('越过', '过'):
                continue
            off, kind = (-150 if rel == '左肩' else 150), 'rear'
        else:
            if not (CAM_CTX.search(pre_sent) or via in ('越过', '过')):
                continue
            if re.match(r'\s*(?:探出|伸出|露出|钻出|冒出)', after):
                continue
            off, kind = REL_MAP[rel]
            a = float(m.group(4)) if m.group(4) else None
            if a is not None and kind in ('rear', 'front'):
                sgn = -1 if off < 0 else 1
                off = sgn * (180 - a) if kind == 'rear' else sgn * a
        cl_start = max(text.rfind(c, 0, m.start()) for c in '，,。；;\n（(') + 1
        ends = [text.find(c, m.end()) for c in '，,。；;\n']
        ends = [e for e in ends if e >= 0]
        cl_end = min(ends) if ends else len(text)
        key = (names.map[m.group(2)], kind, off < 0)
        if any((o['who'], o['kind'], o['off'] < 0) == key for o in out):
            continue   # 同一机位的“X右后方…越过X右肩”只计一次
        out.append({'who': names.map[m.group(2)], 'rel': rel if rel not in ('左肩', '右肩') else rel + '（越过）', 'off': off, 'kind': kind,
                    'clause': text[cl_start:cl_end], 'span': (m.start(), m.end()), 'text': m.group(0)})
    return out


FACE_SRC_LAST: dict = {}
TAG_RE = re.compile(rf'(?<![朝向])((?:轴线|连线)?)({DIRW})(?:侧|端|面|角|边)(?!墙)')


def compass_tags(clause: str, exclude_span: tuple[int, int] | None = None) -> list[tuple[str, float]]:
    out = []
    for m in TAG_RE.finditer(clause):
        pre = clause[max(0, m.start() - 2):m.start()]
        if '画面' in pre:
            continue
        out.append((m.group(0), DIR8[m.group(2)]))
    return out


def parse_pos(s: str, known: dict, names: Names):
    s = re.sub(r'（[^）]*）|\([^)]*\)', '', s).strip()
    s = re.sub(r'^(?:位于|在|位置[：:]?)', '', s)
    if s.startswith('原点') or re.match(rf'^(?:以)?(?:{DIRW})\s*约?\s*{NUM}', s):
        base = (0.0, 0.0); rest = s[2:] if s.startswith('原点') else s
    else:
        m = names.rx.match(s)
        if not m:
            return None
        who = names.map[m.group(0)]
        if who not in known:
            return None
        base = known[who]; rest = s[m.end():]
    if re.match(r'^\s*(?:的)?(?:同位置|位置|原位|后背|背上|肩上|怀里|手里|身上|身边|旁|$)', rest) and not re.search(rf'(?:{DIRW})\s*约?\s*{NUM}', rest):
        return base
    tot = base; got = False
    rx = rf'(?:以|偏)?({DIRW})(?:方|侧|边)?\s*约?\s*{NUM}\s*(?:m|米)'
    for mm in re.finditer(rx, rest):
        tot = add(tot, mul(unit(DIR8[mm.group(1)]), float(mm.group(2)))); got = True
    # 不允许残留无法解释的文字（如“东南偏南1.2m”），宁可要求人工核对也不静默误读
    if re.sub(r'[\s、，,和及与再]', '', re.sub(rx, '', rest)):
        return None
    if not got and rest.strip():
        return None
    return tot


def parse_facing(s: str, names: Names):
    s = re.sub(r'（[^）]*）|\([^)]*\)', '', s).strip()
    m = re.match(r'^([东南西北])偏([东南西北])\s*约?\s*(\d+(?:\.\d+)?)\s*[°度]', s)   # 北偏西20°
    if m and m.group(1) + m.group(2) not in ('东西', '西东', '南北', '北南') and m.group(1) != m.group(2):
        b0, b1 = DIR8[m.group(1)], DIR8[m.group(2)]
        sgn = 1 if ((b1 - b0) % 360) == 90 else -1
        return ('bearing', (b0 + sgn * float(m.group(3))) % 360)
    m = re.match(rf'^({DIRW})(?:方向|方|侧)?(?![东南西北偏])', s)
    if m:
        return ('bearing', DIR8[m.group(1)])
    m = re.match(r'^背对\s*', s)
    if m:
        n = names.rx.match(s[m.end():])
        return ('away', names.map[n.group(0)]) if n else None
    n = names.rx.match(s)
    if n:
        return ('toward', names.map[n.group(0)])
    return None


def parse_entries(body: str, names: Names, known_pos: dict, known_face: dict, warns: list, where: str):
    pend = []
    for ent in re.split(r'[；;。]', body):
        ent = ent.strip().rstrip('。')
        if not ent or re.search(r'原点\s*(?:=|为|是|：|:)|^北\s*(?:=|为|是)|以[^，]{1,20}为原点', ent):
            continue
        m = re.match(rf'^({names.alt})\s*[：:]?\s*(?:在|位于)?\s*(.+?)\s*[，,]\s*(?:面朝|面向|朝向|背朝|背对|朝)\s*(.+)$', ent) if names.alt else None
        if not m:
            warns.append(f'{where}：无法解析空间声明条目「{ent[:30]}」（格式：角色：原点东1.2m，面朝西）')
            continue
        who = names.map[m.group(1)]
        p = parse_pos(m.group(2), known_pos, names)
        if p is None:
            warns.append(f'{where}：无法解析 {who} 的位置「{m.group(2)[:20]}」'); continue
        known_pos[who] = p
        f = parse_facing(('背对' if re.search(r'背朝|背对', ent[len(m.group(1)) + 1:ent.rfind(m.group(3))]) else '') + m.group(3), names)
        if f is None:
            warns.append(f'{where}：无法解析 {who} 的朝向「{m.group(3)[:20]}」'); continue
        pend.append((who, f))
    for who, f in pend:
        if f[0] == 'bearing':
            known_face[who] = f[1]
        else:
            tgt = known_pos.get(f[1])
            if tgt is None or norm2(sub(tgt, known_pos[who])) < 1e-6:
                warns.append(f'{where}：{who} 面朝/背对 {f[1]}，但 {f[1]} 无坐标或与其重合，朝向无法计算'); continue
            b = bearing(sub(tgt, known_pos[who]))
            known_face[who] = b if f[0] == 'toward' else (b + 180) % 360


def parse_camera(line: str, names: Names, pos: dict, warns: list, where: str):
    parts = re.split(r'[，,；;]', line)
    cam = parse_pos(parts[0], pos, names)
    lens = None
    for p in parts[1:]:
        mm = re.search(r'镜头(?:朝向|朝|指向|看向|对准)\s*(.+)', p)
        if mm:
            f = parse_facing(mm.group(1), names)
            if f and f[0] == 'bearing':
                lens = f[1]
            elif f and f[0] == 'toward' and f[1] in pos and cam is not None:
                lens = bearing(sub(pos[f[1]], cam))
    if cam is None:
        warns.append(f'{where}：无法解析机位坐标「{parts[0][:24]}」')
    if lens is None:
        warns.append(f'{where}：机位坐标未写可解析的“镜头朝X”（罗盘方向或角色名）')
    return cam, lens


# ---------------------------------------------------------------- 旧版文本推断
def infer_default_lens(layout: str) -> tuple[float | None, list[tuple[str, float]]]:
    c = []
    for m in re.finditer(rf'摄影机(?:默认|一般|主要|始终|通常)?(?:位于|在|放在|架在|置于)[^，。；]{{0,12}}?({DIRW})(?:侧|面|边|端)', layout):
        c.append((m.group(0), (DIR8[m.group(1)] + 180) % 360))
    for m in re.finditer(rf'正对摄影机的({DIRW})墙', layout):
        c.append((m.group(0), DIR8[m.group(1)]))
    for m in re.finditer(rf'画面(?:正)?(?:后方|中后方|后墙|远处|深处|正面后墙)[（(]({DIRW})', layout):
        c.append((m.group(0), DIR8[m.group(1)]))
    for m in re.finditer(rf'画面(左|右)(?:侧|边)?[（(]({DIRW})', layout):
        c.append((m.group(0), (DIR8[m.group(2)] + (90 if m.group(1) == '左' else -90)) % 360))
    return (c[0][1] if c else None), c


def infer_scene(blocks: dict, names: Names, lens0: float | None):
    """从场地布局（默认机位视角）推断角色东西/南北相对位置与朝向（仅视角无关表述 + 布局区块的画面左右）。"""
    layout = strip_quotes(blocks.get('场地布局', ''))
    pos, face_c = {}, {}
    if lens0 is not None:
        for c in extract_claims(layout, names):
            if c['kind'] == 'pos' and c['who'] not in pos:
                pos[c['who']] = unit(lens0 + (90 if c['side'] == '右' else -90))
    for m in re.finditer(rf'({names.alt})[^，。；]{{0,12}}?(?:在|站在|坐在|位于|蹲在|躺在|趴在)[^，。；]{{0,10}}?({DIRW})(?:半边|半|侧|边|端|面)', layout) if names.alt else []:
        pos.setdefault(names.map[m.group(1)], unit(DIR8[m.group(2)]))
    if lens0 is not None and names.alt:   # 弱规则：默认机位下“阿呜站在餐桌右边缘”→ 画面右
        for m in re.finditer(rf'({names.alt})[^，。；]{{0,4}}(?:站在|坐在|在|位于|蹲在|靠在|回到)([^，。；画]{{1,8}}?)(左|右)(?:边缘|边|侧|端|半)', layout):
            pos.setdefault(names.map[m.group(1)], unit(lens0 + (90 if m.group(3) == '右' else -90)))
    view_free = '\n'.join(strip_quotes(blocks.get(k, '')) for k in ('场景背景', '当前参考素材', '场地布局', '首帧／场面调度'))
    def add_face(who, b, src):
        face_c.setdefault(who, []).append((b, src))
    for sent, cl, _ in clauses(view_free):
        pass
    # 主语：同一句中最近的前置名字
    for blk_name in ('场景背景', '当前参考素材', '场地布局', '首帧／场面调度'):
        txt = strip_quotes(blocks.get(blk_name, ''))
        sents = []
        for line in txt.split('\n'):
            om = re.match(rf'^\s*({names.alt})\s*(?:（[^）]*）|\([^)]*\))?\s*[：:]', line) if names.alt else None
            for st_ in re.split(r'[。；]', line):
                sents.append((st_, names.map[om.group(1)] if om else None))
        for sent_txt, owner in sents:
            ns = names.find(sent_txt)
            if not ns:
                continue
            def subj_at(i, ns=ns, sent_txt=sent_txt, owner=owner):
                return _subj_before(ns, i, sent_txt, owner)
            for m in re.finditer(rf'(?:面朝|面向|朝向|脸朝|身体朝)\s*({DIRW})(?![^，。]{{0,1}}墙)', sent_txt):
                s_ = subj_at(m.start()); s_ and add_face(s_, DIR8[m.group(1)], f'{blk_name}:{m.group(0)}')
            for m in re.finditer(rf'向\s*({DIRW})\s*(?:走|跑|行|前进|移动|奔|冲|飞)', sent_txt):
                s_ = subj_at(m.start()); s_ and add_face(s_, DIR8[m.group(1)], f'{blk_name}:{m.group(0)}')
            if blk_name == '场地布局' and lens0 is not None:
                for m in MOVE_FACE_RE.finditer(sent_txt):
                    s_ = subj_at(m.start())
                    s_ and add_face(s_, (lens0 + (90 if (m.group(1) or m.group(2)) == '右' else -90)) % 360, f'{blk_name}:{m.group(0)}')
                for m in FACE_RE.finditer(sent_txt):
                    if not re.match(r'(?:面朝|面向|朝向|身体朝|脸朝)', m.group(0)):
                        continue
                    s_ = subj_at(m.start())
                    s_ and add_face(s_, (lens0 + (90 if m.group(1) == '右' else -90)) % 360, f'{blk_name}:{m.group(0)}')
            for m in re.finditer(rf'(?:正面朝|正面向着|面朝|面向|朝向|看向|盯着|面对)\s*({names.alt})', sent_txt):
                s_ = subj_at(m.start()); t_ = names.map[m.group(1)]
                if s_ and s_ != t_ and s_ in pos and t_ in pos and norm2(sub(pos[t_], pos[s_])) > 1e-6:
                    add_face(s_, bearing(sub(pos[t_], pos[s_])), f'{blk_name}:{m.group(0)}')
            for m in re.finditer(rf'背对\s*({names.alt}|镜头|摄影机)', sent_txt):
                s_ = subj_at(m.start())
                if not s_:
                    continue
                if m.group(1) in ('镜头', '摄影机'):
                    if blk_name == '场地布局' and lens0 is not None:
                        add_face(s_, lens0, f'{blk_name}:{m.group(0)}')
                    continue
                t_ = names.map[m.group(1)]
                if s_ != t_ and s_ in pos and t_ in pos and norm2(sub(pos[t_], pos[s_])) > 1e-6:
                    add_face(s_, (bearing(sub(pos[t_], pos[s_])) + 180) % 360, f'{blk_name}:{m.group(0)}')
    FACE_SRC_LAST.clear(); FACE_SRC_LAST.update({w: [x for _, x in cs] for w, cs in face_c.items()})
    face, amb = {}, {}
    for who, cs in face_c.items():
        bs = [b for b, _ in cs]
        if max(adiff(a, b) for a in bs for b in bs) <= 60:
            face[who] = bs[0]
        else:
            amb[who] = cs
    return pos, face, amb


def cut_local_facing(cut_text: str, names: Names) -> dict:
    out = {}
    for sent_txt in re.split(r'[。；\n]', cut_text):
        ns = names.find(sent_txt)
        for m in re.finditer(rf'(?:面朝|面向|朝向)\s*({DIRW})(?![^，。]{{0,1}}墙)|向\s*({DIRW})\s*(?:走|跑|行|前进|移动|奔|冲)', sent_txt):
            w = _subj_before(ns, m.start(), sent_txt)
            if w:
                out[w] = DIR8[m.group(1) or m.group(2)]
    return out


# ---------------------------------------------------------------- 主检查
def check_spatial(text: str, ctx: dict | None = None, blocks: dict | None = None, n_cuts: int | None = None,
                  cut_methods: dict | None = None) -> dict[str, Any]:
    ctx = ctx or {}
    states = ctx.get('states') or _default_states()
    names = Names(name_map(states, ctx.get('legacy_world', True)))
    if blocks is None:
        _, blocks, _ = split_blocks(text)
    free_mode = ctx.get('free_combat') is True
    strict = bool(ctx.get('spatial_strict')) and not free_mode
    # v1.3 声明要求（FOV/俯仰、场地边界、场景物…）：v1.3 严格 run 缺失=错误；v1.2 旧 run=需人工核对
    level13 = strict and str(ctx.get('spatial_rules') or 'v1.3') not in ('v1.2', 'legacy')
    E, W, manual = [], [], []
    hits = []

    def err(rule, cut, msg):
        E.append(f'[{rule}] ' + (f'CUT {cut}：' if cut else '') + msg); hits.append({'rule': rule, 'cut': cut, 'msg': msg})

    layout = blocks.get('场地布局', '')
    cam_block = blocks.get('摄影机', '')
    lens_block = blocks.get('光学与景别', '')
    n = n_cuts or max(1, len(re.findall(r'^\s*\d+(?:\.\d+)?\s*s\s*[–—\-~～至到]\s*\d+(?:\.\d+)?\s*s', blocks.get('镜头模式', ''), re.M)))
    if free_mode:
        # No pre-authored camera shots exist in this mode. Keep initial-space
        # parsing and manual continuity review; do not invent a synthetic CUT.
        n = 0
        manual.append('自由打斗未预设镜头；须独立核对角色比例、起止空间与连续性，生成后审实际镜头')
    lc, cc = split_cuts(lens_block) if n > 1 else {1: lens_block}, split_cuts(cam_block) if n > 1 else {1: cam_block}
    cuts = {k: strip_quotes(lc.get(k, '') + '\n' + cc.get(k, '')) for k in range(1, n + 1)}
    first = strip_quotes(blocks.get('首帧／场面调度', ''))

    # ---------- A. 声明解析
    decl_m = re.search(r'空间坐标\s*[：:]\s*([^。\n]+)', layout)
    decl = None
    pos_d, face_d = {}, {}
    if decl_m:
        decl = decl_m.group(1)
        parse_entries(decl, names, pos_d, face_d, manual, '场地布局·空间坐标')
        if not pos_d:
            manual.append('空间坐标声明存在但没有解析出任何角色坐标')
        for sid in ctx.get('characters') or []:
            ch = (states.get('states', {}).get(sid) or {}).get('character')
            if ch and ch not in pos_d and ch in names.map.values():
                msg = f'空间坐标未声明出场角色 {ch} 的位置/朝向（本段人物无法追踪，视为凭空消失）'
                err('人物追踪', None, msg) if strict else manual.append(msg)
    else:
        msg = '场地布局缺少机器可读空间声明行「空间坐标：…」（SKILL_SUPPLEMENT v1.2 §H）'
        if strict:
            err('空间声明', None, msg)
        else:
            manual.append(msg + '；本段方位只能做文本启发式检查，须导演 QC 人工核对机位/朝向/画面左右')

    # ---------- B. 旧版推断（默认机位、人物朝向）
    lens0, lens_cands = infer_default_lens(strip_quotes(layout + '\n' + blocks.get('场景背景', '')))
    if len(lens_cands) >= 2:
        for a, b in [(x, y) for i, x in enumerate(lens_cands) for y in lens_cands[i + 1:]]:
            if adiff(a[1], b[1]) > 45:
                # 场地布局可能同时描述多个 CUT 的机位，不能断定为错 → 人工核对
                manual.append(f'场地布局方位提示不一致：「{a[0]}」意味着镜头朝{dname(a[1])}，「{b[0]}」意味着镜头朝{dname(b[1])}（若分属不同 CUT 请在空间坐标中逐 CUT 声明）')
                lens_cands = [lens_cands[0]]
                break
    pos_i, face_i, amb = infer_scene(blocks, names, lens0)
    face_all = dict(face_i); face_all.update(face_d)
    pos_all = dict(pos_i); pos_all.update(pos_d)
    for who, cs in amb.items():
        if who not in face_d:
            W.append(f'[空间一致性] {who} 的朝向在文本中自相矛盾或随段变化（{"；".join(s for _, s in cs[:3])}），罗盘方位无法核对，需人工核对')

    # 默认左右（R4 用）：旧推断位置相对默认镜头
    default_side = {}
    if lens0 is not None:
        r0 = unit(lens0 + 90)
        for who, p in pos_i.items():
            v = dot(p, r0)
            if abs(v) > 0.3:
                default_side[who] = '右' if v > 0 else '左'

    cam_side_default = (lens0 + 180) % 360 if lens0 is not None else None
    cur_pos = dict(pos_d); cur_face = dict(face_d)
    prev_geo = None
    # v1.5 §L5：对话双方（本段都有台词）的正反打，越轴不能靠“有意越轴”一句豁免；只能经中性镜头（机位在两人连线上）或人物走位重置
    spk = {names.map[m.group(1)] for m in re.finditer(rf'({names.alt})(?:[（(][^）)\n]{{0,40}}[）)])?\s*[：:]\s*「', text)} if names.alt else set()
    dlg_prev = {}
    # Independent sets use separate coordinate origins. Membership comes from
    # the imported continuity record, not an author's arbitrary per-cut subset.
    spaces, actor_spaces = {}, {}
    for endpoint in ('start_state', 'end_state'):
        for sid, state in (ctx.get('continuity', {}).get(endpoint) or {}).items():
            location = re.split(r'[：:]', state.get('position', ''), maxsplit=1)[0].strip()
            character = states.get('states', {}).get(sid, {}).get('character')
            if location and character:
                spaces.setdefault(location, set()).add(character)
                actor_spaces.setdefault(character, set()).add(location)
    space_history = {}
    active_space = None
    from .spatial_v15 import check_repeat_exit
    check_repeat_exit(text, names, err)
    vc = None
    if decl:
        from .spatial_view import ViewChecker
        vc = ViewChecker(text, blocks, names, states, ctx, decl, pos_d, face_d, err, manual, level13)
        fb = strip_quotes(blocks.get('首帧／场面调度', ''))
        for _, _, cn in names.find(fb):
            if cn not in pos_d and cn not in vc.props:
                manual.append(f'首帧提到 {cn}，但空间坐标未声明其位置/朝向，无法追踪')
    flagged: set = set()
    for k in range(1, n + 1):
        ct = cuts[k]
        ov = re.search(r'本镜人物(?:坐标)?\s*[：:]\s*([^。\n]+)', ct)
        sm = re.search(r'本镜独立空间\s*[：:]\s*([^。\n]+)', ct)
        if sm:
            scope = sm.group(1).strip()
            members = spaces.get(scope)
            if not members:
                err('空间成员', k, f'独立空间「{scope}」未在06连续性首末状态中登记，不能用于隔离坐标')
            else:
                local_pos, local_face, local_issues = {}, {}, []
                if ov:
                    parse_entries(ov.group(1), names, local_pos, local_face, local_issues, f'CUT {k}·空间成员')
                absent_match = re.search(r'本镜空间未入或已离场\s*[：:]\s*([^。\n]+)', ct)
                absent = {n for _, _, n in names.find(absent_match.group(1))} if absent_match else set()
                illegal_absent = {n for n in absent if n not in members or len(actor_spaces.get(n, ())) < 2}
                if illegal_absent:
                    err('空间成员', k, f'{sorted(illegal_absent)}没有06跨空间转移记录，不能用离场声明免除本空间追踪')
                from .spatial_temporal import temporal_absences
                nonphysical, temporal_declared = temporal_absences(ct, '本镜', ctx, names, set(local_pos), err, k, manual)
                missing, extra = members - local_pos.keys() - (absent - illegal_absent) - nonphysical, local_pos.keys() - members
                if missing or extra or local_issues:
                    err('空间成员', k, f'「{scope}」须声明完整成员坐标（含画外角色）；缺少{sorted(missing)}，额外{sorted(extra)}，解析问题{local_issues}')
                else:
                    if active_space != scope:
                        space_history[active_space] = (prev_geo, dlg_prev)
                        prev_geo, dlg_prev = space_history.get(scope, (None, {}))
                        active_space = scope
                    cur_pos, cur_face = local_pos, local_face
        elif active_space is not None:
            err('空间成员', k, '启用独立空间后，每个CUT均须声明本镜独立空间及完整成员')
        if ov:   # 本镜人物覆盖：先于所有规则生效，供 R1–R7 与严格几何共用
            parse_entries(ov.group(1), names, cur_pos, cur_face, manual, f'CUT {k}·本镜人物')
        ct_claims_src = ct + ('\n' + first if k == 1 else '')
        claims = extract_claims(ct_claims_src, names)
        anchors = find_anchors(ct, names)
        moving = camera_moves(ct, names)
        local_face = cut_local_facing(ct, names)
        is_ots = bool(re.search(r'过肩|OTS|越过', ct, re.I))

        def fface(who):
            if who in cur_face:
                return cur_face[who]
            if who in local_face:
                return local_face[who]
            return face_all.get(who)

        # R1 过肩画面左右
        for a in anchors:
            if a['kind'] != 'rear':
                continue
            exp = '右' if a['off'] < 0 else '左'
            fg = [c for c in claims if c['kind'] == 'pos' and c['who'] == a['who']]
            if not (is_ots or any('前景' in c['text'] for c in fg)):
                continue
            for c in fg:
                if c['side'] != exp:
                    msg = (f'机位在 {a["who"]}「{a["rel"]}」（{"左" if a["off"] < 0 else "右"}后方过肩），{a["who"]} 必然出现在画面{exp}侧；'
                           f'文中却写「{c["text"][:40]}」（画面{c["side"]}）')
                    (W.append('[空间一致性] ' + msg + '（镜内有机位运动，需人工核对）') if moving and c['end'] else err('过肩左右', k, msg))
        # R2 前侧朝向
        for a in anchors:
            if a['kind'] != 'front' or abs(a['off']) < 15:
                continue
            exp = '左' if a['off'] < 0 else '右'
            for c in claims:
                if c['kind'] == 'face' and c.get('body') and c['who'] == a['who'] and c['side'] != exp:
                    msg = (f'机位在 {a["who"]}「{a["rel"]}」（偏角{a["off"]:+.0f}°），{a["who"]} 应面朝画面{exp}；文中却写「{c["text"][:40]}」')
                    (W.append('[空间一致性] ' + msg + '（镜内有运动，需人工核对）') if moving and c['end'] else err('前侧朝向', k, msg))
        # R7 身体左右（正面/前侧镜像）
        for a in anchors:
            if a['kind'] not in ('front', 'front0'):
                continue
            for m in re.finditer(rf'({re.escape(a["text"].split(a["rel"])[0].strip("越过从 的") or "@@")})的?([左右])(?:肩|肩膀|手臂|胳膊|手|脸颊|侧脸|耳)[^，。；]{{0,3}}[（(]画面([左右])', ct):
                exp = '左' if m.group(2) == '右' else '右'
                if m.group(3) != exp:
                    err('身体左右', k, f'机位在 {a["who"]}「{a["rel"]}」（正面/前侧，左右镜像），其{m.group(2)}侧身体应在画面{exp}；文中写「{m.group(0)}」')
        # R3 罗盘 vs 相对方位
        for a in anchors:
            f = fface(a['who'])
            tags = compass_tags(a['clause'])
            if f is None:
                if tags:
                    manual.append(f'CUT {k}：机位「{a["text"]}」带罗盘标注 {tags[0][0]}，但 {a["who"]} 朝向无法确定，需人工核对')
                continue
            exp_b = (f + a['off']) % 360
            if not tags and cam_side_default is not None and re.search(r'不越轴|轴线同侧', ct) and a['kind'] != 'front0':
                tags = [(f'场地默认机位{dname(cam_side_default)}侧+本镜“不越轴”', cam_side_default)]
            for tg, tb in tags:
                if adiff(exp_b, tb) > 112.5:
                    err('罗盘矛盾', k, f'{a["who"]} 面朝{dname(f)}，其「{a["rel"]}」{"（约%.0f°）" % (180 - abs(a["off"]) if a["kind"] == "rear" else abs(a["off"])) if a["kind"] in ("rear", "front") else ""}'
                                     f'在罗盘上是{dname(exp_b)}方向（方位角{exp_b:.0f}°），与同一句的「{tg}」（{dname(tb)}）矛盾；子句：「{a["clause"][:50]}」')
        # R4 越轴后仍保持默认左右
        if cam_side_default is not None and default_side:
            side_tags = [(m.group(0), DIR8[m.group(1)]) for m in re.finditer(rf'(?:机位|摄影机|镜头|拍摄)[^。；\n]{{0,24}}?(?:轴线|连线)({DIRW})侧', ct)]
            side_tags += [(m.group(0), DIR8[m.group(1)]) for m in re.finditer(rf'从(?:轴线|连线)?({DIRW})侧(?:拍摄|反打|拍)', ct)]
            flipped = [t for t in side_tags if adiff(t[1], cam_side_default) >= 135]
            if flipped:
                got = {}
                for c in claims:
                    if c['kind'] == 'pos' and c['who'] in default_side:
                        got.setdefault(c['who'], c['side'])
                same = [w for w, s_ in got.items() if s_ == default_side[w]]
                opp_pairs = [(x, y) for x in same for y in same if x < y and default_side[x] != default_side[y]]
                if opp_pairs:
                    x, y = opp_pairs[0]
                    err('越轴左右', k, f'场地默认机位在{dname(cam_side_default)}侧，本镜写明「{flipped[0][0]}」（越到轴线另一侧），'
                                     f'{x}/{y} 的画面左右必然互换；文中却保持 {x}画面{got[x]}、{y}画面{got[y]}')
        # R5 画面左（X）罗盘注记（镜头朝向明确时）
        lens_k = None
        mm = re.search(rf'(?:镜头朝向|镜头朝|面向|朝向|看向|对着)\s*({DIRW})(?:墙|侧|方)?', ct)
        if mm and re.search(r'机位|摄影机', ct):
            lens_k = DIR8[mm.group(1)]

        # ---------- A. 严格几何
        cam = lens = None
        cm = re.search(r'机位坐标\s*[：:]\s*([^。\n]+)', ct)
        if cm:
            cam, lens = parse_camera(cm.group(1), names, cur_pos, manual, f'CUT {k}·机位坐标')
            if lens is not None:
                lens_k = lens
        elif decl:
            (err('空间声明', k, '缺少「机位坐标：…，镜头朝X」行（有空间坐标声明时每个 CUT 必须写）') if strict
             else manual.append(f'CUT {k} 缺少机位坐标行'))
        if lens_k is not None:
            for m in re.finditer(rf'画面(左|右)(?:侧|边|半)?\s*[（(=＝为是]\s*({DIRW})', ct):
                expb = (lens_k + (-90 if m.group(1) == '左' else 90)) % 360
                if adiff(expb, DIR8[m.group(2)]) > 67.5:
                    err('罗盘注记', k, f'镜头朝{dname(lens_k)}时画面{m.group(1)}是{dname(expb)}，文中却写「{m.group(0)}」')
        # 终点人物：镜内移动后的落点（结束构图的左右按它核对，并带入下一 CUT）
        end_pos, end_face = dict(cur_pos), dict(cur_face)
        temporal_end = False
        em = re.search(r'终点人物(?:坐标)?\s*[：:]\s*([^。\n]+)', ct)
        if em:
            from .spatial_temporal import temporal_absences
            explicit_end_pos, explicit_end_face, end_issues = {}, {}, []
            parse_entries(em.group(1), names, explicit_end_pos, explicit_end_face, end_issues, f'CUT {k}·终点人物')
            nonphysical_end, temporal_end = temporal_absences(ct, '终点', ctx, names, set(explicit_end_pos), err, k, manual)
            if temporal_end and sm and spaces.get(sm.group(1).strip()):
                members_end = spaces[sm.group(1).strip()]
                absent_end_match = re.search(r'终点空间未入或已离场\s*[：:]\s*([^。\n]+)', ct)
                absent_end = {n for _,_,n in names.find(absent_end_match.group(1))} if absent_end_match else set()
                bad_end_absent = {n for n in absent_end if n not in members_end or len(actor_spaces.get(n, ())) < 2}
                missing_end = members_end - explicit_end_pos.keys() - nonphysical_end - (absent_end - bad_end_absent)
                if missing_end or explicit_end_pos.keys()-members_end or bad_end_absent or end_issues:
                    err('空间成员',k,f'终点须追踪全部实际成员；缺少{sorted(missing_end)}，额外{sorted(explicit_end_pos.keys()-members_end)}，无跨空间依据的离场{sorted(bad_end_absent)}，解析问题{end_issues}')
                end_pos,end_face=explicit_end_pos,explicit_end_face
            else:
                end_pos.update(explicit_end_pos);end_face.update(explicit_end_face);manual.extend(end_issues)
        walkers = {cn for al, cn in names.map.items() if re.search(rf'{re.escape(al)}[^，。；]{{0,8}}(?:走|跑|冲|跳|飞|爬|退|挪|移动|扑)', ct)}
        if cam is not None and lens is not None:
            rv, fv = unit(lens + 90), unit(lens)
            for c in claims:
                claim_pos = end_pos if c['end'] else cur_pos
                claim_face = end_face if c['end'] else cur_face
                if c['who'] not in claim_pos:
                    if c['end'] and temporal_end:
                        err('变形时相', k, f'{c["who"]} 不在终点实际实体表，却声明终态画面位置或朝向：「{c["text"][:40]}」')
                    continue
                if c['kind'] == 'pos':
                    if c['end'] and c['who'] in walkers and not em:
                        manual.append(f'CUT {k} {c["who"]} 镜内移动，结束位置「{c["text"][:30]}」无坐标可核（可写「终点人物：{c["who"]}：…，面朝…」）')
                        continue
                    d = sub((end_pos if c['end'] else cur_pos)[c['who']], cam)
                    fw, lt = dot(d, fv), dot(d, rv)
                    if fw <= 0.05:
                        err('几何左右', k, f'{c["who"]} 在机位后方/侧后（镜头朝{dname(lens)}），不可能出现在画面中：「{c["text"][:40]}」'); flagged.add((c['who'], c['text'][:40])); continue
                    ang = math.degrees(math.atan2(lt, fw))
                    side = '右' if ang > 0 else '左'
                    if abs(ang) < 5:
                        continue
                    if side != c['side']:
                        msg = f'按坐标 {c["who"]} 位于镜头轴线{side}侧 {abs(ang):.0f}°（机位{_fmt(cam)}→镜头朝{dname(lens)}），应在画面{side}；文中写「{c["text"][:40]}」'
                        (W.append('[空间一致性] ' + msg + '（镜内有运动，需人工核对）') if moving and c['end'] else err('几何左右', k, msg))
                        flagged.add((c['who'], c['text'][:40]))
                elif c['kind'] == 'face' and c['who'] in claim_face:
                    fb_ = claim_face[c['who']]
                    lt = dot(unit(fb_), rv)
                    pw = (end_pos if c['end'] else cur_pos)[c['who']]
                    tc = sub(cam, pw)
                    a_cam = adiff(fb_, bearing(tc)) if norm2(tc) > 1e-6 else 90
                    qual = re.search(r'前方|后方|偏|斜|侧|略|微|半', c['text'][c['text'].find('画面'):c['text'].find('画面') + 6] if '画面' in c['text'] else '')
                    tgt_obj = re.search(r'画面[左右][上下]?(?:方|侧|边)?的', c['text'])   # “朝向画面左下的孩子们”：朝向某对象
                    if is_ots and any(o != c['who'] and norm2(sub(cur_pos[o], pw)) > 0.2 and adiff(fb_, bearing(sub(cur_pos[o], pw))) <= 30 for o in cur_pos):
                        tgt_obj = True   # 过肩反打：主体看向贴近镜头的前景人物，属正常“略侧”
                    if c.get('body') and not qual and not tgt_obj and (a_cam <= 20 or a_cam >= 160) and not (moving and c['end']):
                        cls_ = '正对镜头' if a_cam <= 20 else '背对镜头'
                        err('朝向分类', k, f'{c["who"]} 面朝{dname(fb_)}，与“朝向机位”方向夹角 {a_cam:.0f}°，属于{cls_}，'
                                        f'不能写成侧向的「面朝画面{c["side"]}」（应写“{cls_}”或“{cls_[:2]}略偏画面左/右”）：「{c["text"][:40]}」')
                        flagged.add((c['who'], c['text'][:40])); continue
                    if abs(lt) < math.sin(math.radians(15)):
                        continue
                    side = '右' if lt > 0 else '左'
                    if side != c['side']:
                        err('几何朝向', k, f'{c["who"]} 面朝{dname(fb_)}，镜头朝{dname(lens)} 时应面朝画面{side}；文中写「{c["text"][:40]}」')
            # 正对/背对镜头、“面朝镜头偏左”、“画面左（向东）”式罗盘括注
            for m in re.finditer(rf'({names.alt})[^，。；]{{0,10}}?(?:身体|脸|整个人)?(面朝|面向|正对|背对|背朝)(?:着)?\s*(?:镜头|摄影机)(?:方向)?\s*(?:偏|略偏|微偏)?\s*(?:画面)?\s*([左右])?', ct_claims_src) if names.alt else []:
                w = names.map[m.group(1)]
                if w not in cur_pos or w not in cur_face or norm2(sub(cam, cur_pos[w])) < 1e-6:
                    continue
                if re.search(r'结束|最终|落幅|转身|回头|转向|转过', _clause_of(ct_claims_src, m.start())):
                    continue
                fb_ = cur_face[w]; a_cam = adiff(fb_, bearing(sub(cam, cur_pos[w])))
                toward = m.group(2) in ('面朝', '面向', '正对')
                lt = dot(unit(fb_), rv)
                if toward and a_cam > 75:
                    err('朝向分类', k, f'{w} 面朝{dname(fb_)}，与朝向机位方向夹角 {a_cam:.0f}°（{"背对" if a_cam >= 150 else "侧向"}），不可能「{m.group(0)[-12:]}」')
                elif not toward and a_cam < 105:
                    err('朝向分类', k, f'{w} 面朝{dname(fb_)}，与朝向机位方向夹角 {a_cam:.0f}°（{"正对" if a_cam <= 30 else "侧向"}），不可能「{m.group(0)[-12:]}」')
                elif toward and m.group(3) and abs(lt) >= math.sin(math.radians(10)) and (('右' if lt > 0 else '左') != m.group(3)):
                    err('几何朝向', k, f'{w} 面朝{dname(fb_)}，朝向在画面上的投影偏画面{"右" if lt > 0 else "左"}，文中却写「{m.group(0)[-12:]}」')
            for m in re.finditer(rf'({names.alt})[^，。；]{{0,10}}?(?:面朝|面向|朝向|身体朝|脸朝)\s*画面[左右][^，。；（(]{{0,4}}[（(]\s*(?:向|朝)?\s*({DIRW})\s*[）)]', ct_claims_src) if names.alt else []:
                w = names.map[m.group(1)]
                if w in cur_face and adiff(cur_face[w], DIR8[m.group(2)]) > 67.5:
                    err('朝向分类', k, f'{w} 声明面朝{dname(cur_face[w])}，括注却写「{m.group(0)[-6:]}」（{m.group(2)}）')
            for a in anchors:
                if a['who'] not in cur_pos or a['who'] not in cur_face:
                    continue
                d = sub(cam, cur_pos[a['who']])
                if norm2(d) < 1e-6:
                    continue
                act = bearing(d); exp_b = (cur_face[a['who']] + a['off']) % 360
                tol = 50 if a['kind'] in ('front', 'rear') else 60
                if adiff(act, exp_b) > tol:
                    err('几何方位', k, f'按坐标机位在 {a["who"]} 的{dname(act)}方（方位角{act:.0f}°），而「{a["rel"]}」意味着{dname(exp_b)}（{exp_b:.0f}°），相差{adiff(act, exp_b):.0f}°')
                for tg, tb in compass_tags(a['clause']):
                    if adiff(act, tb) > 112.5:
                        err('几何方位', k, f'按坐标机位在 {a["who"]} 的{dname(act)}方，与标注「{tg}」矛盾')
            # 正反打 / 轴线
            # 180° 规则对场内任意两名（位置不重合的）角色成立，与其是否入画无关
            geo_chars = []
            for w in cur_pos:   # 位置重合（如趴在后背）的角色合并为一个点
                if all(norm2(sub(cur_pos[w], cur_pos[g])) >= 0.09 for g in geo_chars):
                    geo_chars.append(w)
            sides = {}
            for i, x in enumerate(geo_chars):
                for y in geo_chars[i + 1:]:
                    ab = sub(cur_pos[y], cur_pos[x]); ac = sub(cam, cur_pos[x])
                    if norm2(ab) < 0.09:
                        continue
                    cr = ab[0] * ac[1] - ab[1] * ac[0]
                    if abs(cr) > 1e-3:
                        sides[(x, y)] = 1 if cr > 0 else -1
            if prev_geo:
                for pair, sgn in sides.items():
                    if pair in prev_geo and prev_geo[pair] != sgn:
                        declared_cross = bool(re.search(r'(?<!不)越轴|有意越轴|越过轴线', ct))
                        if re.search(r'不越轴|轴线同侧|同侧', ct) and not declared_cross:
                            err('越轴', k, f'相对上一 CUT，机位越过了 {pair[0]}–{pair[1]} 连线（左右互换），文中却写“不越轴/同侧”')
                        elif not declared_cross:
                            err('越轴', k, f'相对上一 CUT，机位越过了 {pair[0]}–{pair[1]} 连线，须写明“有意越轴”，并直接写出越轴后各主体在画面的左右（如“阿呜在画面右、面朝画面左”，不要写“左右关系互换”之类的解释），或把机位放回同侧')
            prev_geo = sides or prev_geo
            if len(spk) >= 2:
                from .spatial_view import _walks
                for i_, x in enumerate(geo_chars):
                    for y in geo_chars[i_ + 1:]:
                        if not {x, y} <= spk:
                            continue
                        ab = sub(cur_pos[y], cur_pos[x]); L_ = norm2(ab)
                        if L_ < 0.3:
                            continue
                        ac = sub(cam, cur_pos[x]); dl = abs(ab[0] * ac[1] - ab[1] * ac[0]) / L_
                        key_ = (x, y)
                        if dl < min(0.35, 0.15 * L_) or _walks(ct, x, names) or _walks(ct, y, names):
                            dlg_prev.pop(key_, None); continue     # 中性镜头/人物走位：轴线重置
                        sg = 1 if ab[0] * ac[1] - ab[1] * ac[0] > 0 else -1
                        if key_ in dlg_prev and dlg_prev[key_][0] != sg and re.search(r'有意越轴|(?<!不)越轴|越过轴线', ct):
                            err('对话越轴', k, f'{x} 与 {y} 在本段对话（正反打），CUT {dlg_prev[key_][1]}→CUT {k} 机位越过了两人连线，'
                                             f'两人在银幕上的朝向会同向（视线不对接）；对话正反打不能用“有意越轴”豁免——'
                                             '把机位放回同侧，或在中间插一个机位落在两人连线上的中性镜头/让人物走位换边')
                        dlg_prev[key_] = (sg, k)
            if vc is not None:
                vc.check_cut(k, ct, ct_claims_src, cam, lens, cm.group(1) if cm else '', cur_pos, cur_face, end_pos, end_face, bool(em), moving,
                             (cut_methods or {}).get(k), flagged)
        # A visible in-shot move establishes the outgoing axis. Comparing the
        # next cut against this shot's *start* falsely reports a cut across it.
        end_cm = re.search(r'终点机位\s*[：:]\s*([^。\n]+)', ct)
        if cam is not None and lens is not None and (em or end_cm):
            axis_cam = cam
            if end_cm:
                parsed_end, _ = parse_camera(end_cm.group(1), names, end_pos, manual, f'CUT {k}·终点机位')
                if parsed_end is not None:
                    axis_cam = parsed_end
            outgoing = {}
            for ix, x in enumerate(geo_chars):
                for y in geo_chars[ix + 1:]:
                    if x not in end_pos or y not in end_pos:
                        continue
                    ab = sub(end_pos[y], end_pos[x]); ac = sub(axis_cam, end_pos[x])
                    cr = ab[0] * ac[1] - ab[1] * ac[0]
                    if norm2(ab) >= .09 and abs(cr) > 1e-3:
                        outgoing[(x, y)] = 1 if cr > 0 else -1
            prev_geo = outgoing
        cur_pos, cur_face = end_pos, end_face
        # 反打须说明轴线同侧/越轴
        method = (cut_methods or {}).get(k)
        if (re.search(r'反打', ct) or method == 'REVERSE CUT') and not re.search(r'同侧|越轴|轴线', ct):
            (err('反打轴线', k, '反打镜头须写明机位在轴线同侧（不越轴）或“有意越轴”') if strict
             else W.append(f'[空间一致性] CUT {k} 为反打但未写明是否在轴线同侧，需人工核对'))
        if not anchors and not cm and not re.search(rf'(?:{DIRW})(?:侧|端|面|角)', ct):
            manual.append(f'CUT {k}：机位既无相对角色方位也无罗盘方位，无法程序核对')

    W.extend('[空间一致性] 需人工核对：' + m for m in dict.fromkeys(manual))
    return {'errors': list(dict.fromkeys(E)), 'warnings': list(dict.fromkeys(W)), 'manual_review': bool(manual) or any('需人工核对' in w for w in W),
            'manual_reasons': list(dict.fromkeys(manual)), 'hits': hits, 'declared': bool(decl),
            'parsed': {'default_lens': lens0, 'positions': {k: _fmt(v) for k, v in pos_all.items()}, 'declared_chars': sorted(pos_d), 'declared_pos': {k_: [round(v[0], 2), round(v[1], 2)] for k_, v in pos_d.items()},
                       'exits': sorted({cn for _, cl, _ in clauses(strip_quotes(text)) if EXIT_RE.search(cl) for _, _, cn in names.find(cl)} |
                                       # v1.5 §L10：“X、Y和Z在…那边，被挡住，本段不入画”——不入画/画外按整句认（句内所有人物）
                                       {cn for sent in re.split(r'[。；;\n]', strip_quotes(text)) if re.search(r'本段(?:都|均|也|始终)?(?:不入画|不出现|在画外)', sent)
                                        for _, _, cn in names.find(sent)}),
                       'facings': {k: dname(v) for k, v in face_all.items()}, 'facing_sources': FACE_SRC_LAST.copy()}}


EXIT_RE = re.compile(r'出画|离开|退场|跑开|跑走|飞走|飞离|走开|走出|消失|躲进|躲到|钻进|回到驾驶|进入驾驶|被收进|装进|不入画|画外')


def track_across(seq: list[dict]) -> dict:
    """跨段人物追踪（v1.3 §J7）。seq: [{'id', 'scene', 'declared': set, 'pos': {名: (x, y)}, 'exits': set}]（按段序）。
    同一场景内 X 在 k-1 段声明、k 段未声明、k+1/k+2 段又出现，且两段都没写退场/不入画：
      · 若 k 段仍在场的某角色 Y 位置基本未动（<1.5m）且 k-1 段 X 就在 Y 身边（<6m）→ 错误：同一表演区内角色凭空消失；
      · 否则 → 需人工核对（可能是切到场景另一区域）。返回 {id: {'errors': [...], 'manual': [...]}}。"""
    out = {}
    for i in range(1, len(seq)):
        cur, prev = seq[i], seq[i - 1]
        if cur['scene'] != prev['scene'] or not cur['declared'] or cur.get('transition'):
            continue    # v1.4：同场转场/闪回段与上一段不做人物追踪
        nxt = []
        for x in seq[i + 1:i + 3]:
            if x['scene'] != cur['scene'] or x.get('transition'):
                break
            nxt.append(x)
        for ch in sorted(prev['declared'] - cur['declared']):
            if ch in prev['exits'] or ch in cur['exits']:
                continue
            px0 = prev.get('pos', {}).get(ch)
            if px0 and any(y != ch and y in cur['declared'] and math.dist(px0, p_) < 0.3 for y, p_ in prev.get('pos', {}).items()):
                continue    # 上一段与仍在场者重合（驾驶/骑乘/被抱着）：随载体追踪
            back = [x['id'] for x in nxt if ch in x['declared']]
            r = out.setdefault(cur['id'], {'errors': [], 'manual': []})
            px = prev.get('pos', {}).get(ch)
            near = [y for y in cur['declared'] & prev['declared']
                    if px and y in cur.get('pos', {}) and y in prev.get('pos', {})
                    and math.dist(cur['pos'][y], prev['pos'][y]) < 1.5 and math.dist(px, prev['pos'][y]) < 6]
            if back and near:
                r['errors'].append(f'[空间一致性] [人物追踪] {ch} 在上一段（{prev["id"]}）就在 {near[0]} 身边，{near[0]} 本段原地未动，第 {back[0]} 段 {ch} 又在场；'
                                   f'本段空间坐标却没有 {ch}，也没写其退场/不入画——同一表演区内角色凭空消失（须声明其坐标，或写明退场）')
            else:
                r['manual'].append(f'{ch} 在上一段（{prev["id"]}）在场，本段未声明也未写退场/不入画，需人工核对其去向' + (f'（第 {back[0]} 段又出现）' if back else ''))
    return {k: v for k, v in out.items() if v['errors'] or v['manual']}


def _clause_of(s, i):
    a = max(s.rfind(c, 0, i) for c in '，,。；;\n') + 1
    ends = [e for e in (s.find(c, i) for c in '，,。；;\n') if e >= 0]
    return s[a:min(ends) if ends else len(s)]


def _fmt(p):
    return f'({p[0]:+.2f}E,{p[1]:+.2f}N)'


# ---------------------------------------------------------------- C. 比例对照
PARTS_CHILD = {'头顶': 1.0, '额头': 0.95, '眉毛': 0.91, '眼睛': 0.9, '眼': 0.9, '鼻子': 0.87, '鼻尖': 0.87, '嘴': 0.84,
               '下巴': 0.8, '下颌': 0.8, '脖子': 0.78, '颈': 0.78, '肩膀': 0.77, '肩': 0.77, '胸口': 0.68, '胸': 0.68,
               '肚子': 0.6, '肚脐': 0.58, '腰': 0.58, '屁股': 0.48, '臀': 0.48, '胯': 0.47, '大腿': 0.38,
               '膝盖': 0.28, '膝': 0.28, '小腿': 0.17, '脚踝': 0.05}
PARTS_ADULT = dict(PARTS_CHILD, **{'下巴': 0.87, '下颌': 0.87, '嘴': 0.9, '鼻子': 0.92, '鼻尖': 0.92, '眼睛': 0.94, '眼': 0.94,
                                  '眉毛': 0.95, '额头': 0.97, '脖子': 0.85, '颈': 0.85, '肩膀': 0.82, '肩': 0.82, '胸口': 0.72, '胸': 0.72,
                                  '肚子': 0.62, '腰': 0.6, '屁股': 0.5, '臀': 0.5, '胯': 0.5})
PART_ALT = '|'.join(sorted(PARTS_CHILD, key=len, reverse=True))
POSTURE_X = {'stand': 1.0, 'chair': 0.79, 'floor': 0.53, 'squat': 0.62, 'lie': 0.25}
POSTURE_X_CHIBI = {'stand': 1.0, 'chair': 0.75, 'floor': 0.75, 'squat': 0.8, 'lie': 0.4}


def _posture(s: str) -> str | None:
    if re.search(r'盘腿|坐在地|坐地|席地', s): return 'floor'
    if re.search(r'坐着|坐姿|坐下|坐在|坐时|坐的', s): return 'floor_or_chair'
    if re.search(r'蹲', s): return 'squat'
    if re.search(r'趴|躺', s): return 'lie'
    if re.search(r'站着|站立|站直|站在|站时', s): return 'stand'
    return None


def _state_for(name: str, states: dict, chars: list[str] | None):
    S = states.get('states', {})
    direct = [sid for sid, st in S.items() if name in [a for a in st.get('aliases', []) if '(' not in a] and st.get('character') != name]
    if direct:
        return S[direct[0]], direct[0]
    cands = [sid for sid, st in S.items() if st.get('character') == name]
    for sid in chars or []:
        if sid in cands:
            return S[sid], sid
    return (S[cands[0]], cands[0]) if cands else (None, None)


def _height_cm(st: dict):
    ps = st.get('provisional_size', {})
    if 'height_cm' in ps: return float(ps['height_cm']), 'humanoid'
    for k in ('height_m', 'standing_height_m'):
        if k in ps: return float(ps[k]) * 100, 'humanoid'
    if 'shoulder_height_m' in ps: return float(ps['shoulder_height_m']) * 130, 'quadruped'
    return None, None


def _head_ratio(st: dict) -> float | None:
    for src in (st.get('provisional_size', {}).get('head_body_ratio', ''), json.dumps(st.get('features', ''), ensure_ascii=False)):
        m = re.search(r'头身比约?1\s*[:：]\s*(\d+(?:\.\d+)?)', str(src))
        if m: return float(m.group(1))
    return None


def check_scale(text: str, ctx: dict | None = None) -> dict[str, Any]:
    ctx = ctx or {}
    states = ctx.get('states') or _default_states()
    chars = ctx.get('characters')
    nm = name_map(states, ctx.get('legacy_world', True))
    names = Names(nm)
    t = strip_quotes(text)
    E, W, found = [], [], []
    if not names.alt:
        return {'errors': [], 'warnings': [], 'comparisons': []}
    Y = rf'(?P<y>{names.alt}|\d+\s*cm(?:的)?(?:儿童|孩子|男孩|女孩|成人|大人))'
    rx1 = re.compile(rf'(?:约|大约|大概|只|仅|刚好|正好|差不多)?(?:到|及|齐|达到|达|够到)(?P<ypre>[^，。；]{{0,6}}?){Y}(?:的)?(?P<part>{PART_ALT})(?P<bound>以下|以上|下方|上方|附近|左右|高度|位置|处)?')
    rx2 = re.compile(rf'与(?P<ypre>[^，。；]{{0,6}}?){Y}(?:的)?(?P<part>{PART_ALT})(?:高度)?(?:齐平|平齐|同高|一样高|等高)')
    for rx in (rx1, rx2):
        for m in rx.finditer(t):
            s0 = max(t.rfind(c, 0, m.start()) for c in '。；\n') + 1
            pre = t[s0:m.start()]
            if re.search(r'[移转看走跑放伸搬拿送递抬举拉推挪落滑扔荡飞跳扑冲甩弹爬游摆晃掠]$', t[max(0, m.start() - 1):m.start()]):
                continue    # v1.5：“荡到/飞到/跳到…胸前”是运动终点，不是高度对照
            xs = [n for n in names.find(pre)]
            yname = m.group('y')
            ycan = nm.get(yname)
            xs = [x for x in xs if x[2] != ycan]
            if not xs:
                continue
            xpos = xs[-1]
            x_alias = pre[xpos[0]:xpos[1]]
            between = pre[xpos[1]:]
            if len(between) > 40 or not re.search(r'头顶|身高|高度|个头|高约|cm|厘米|高', between):
                continue
            in_paren = between.count('（') > between.count('）')
            if re.search(r'(?:站|坐|放|趴|立|蹲)在[^，。；]{0,10}(?:桌|台|肩|椅|床|柜|箱|窗台|书包|头上|上)', between + m.group(0)) or re.search(r'窗台|桌面|台面', between):
                W.append(f'[比例对照] 「{(pre[xpos[0]:] + m.group(0))[:40]}」含支撑物高度，无法程序估算，需人工核对')
                continue
            xst, xsid = _state_for(x_alias, states, chars)
            if not xst:
                continue
            xh, xkind = _height_cm(xst)
            if xh is None:
                continue
            explicit = re.search(rf'(?:高度|身高|高)约?\s*{NUM}\s*(cm|厘米|m|米)', between)
            px = _posture(between) or 'stand'
            chibi = (_head_ratio(xst) or 6) <= 3
            if explicit:
                xe = float(explicit.group(1)) * (100 if explicit.group(2) in ('m', '米') else 1); xnote = f'文中给出{xe:g}cm'
            else:
                tbl = POSTURE_X_CHIBI if chibi else POSTURE_X
                key = 'floor' if px == 'floor_or_chair' else px
                xe = xh * tbl[key]; xnote = f'{xsid} {xh:g}cm×{"坐" if key == "floor" else key}系数{tbl[key]}'
            # Y
            if ycan is None:
                ym = re.match(r'(\d+)', yname); yh = float(ym.group(1)); ychild = not re.search(r'成人|大人', yname); ysid = yname
                yst = None
            else:
                yst, ysid = _state_for(yname, states, chars)
                if not yst:
                    continue
                yh, ykind = _height_cm(yst)
                if yh is None or ykind != 'humanoid':
                    W.append(f'[比例对照] {ysid} 非人形或无身高数据，「{m.group(0)}」需人工核对'); continue
                hr = _head_ratio(yst)
                ychild = (hr or 0) and hr <= 5.5 or yh < 150
            py = _posture(m.group('ypre'))
            assume = ''
            if py is None and ycan is not None and not in_paren:
                s_end = min([x for x in (t.find('。', m.end()), t.find('\n', m.end())) if x >= 0] or [len(t)])
                sent = t[max(t.rfind('。', 0, m.start()), t.rfind('\n', 0, m.start())) + 1:s_end]
                mm = re.search(rf'(?:{"|".join(re.escape(a) for a, c in nm.items() if c == ycan)})(?:正|仍|还)?(盘腿坐|坐在地|坐着|坐在|蹲)', sent)
                if mm:
                    py = _posture(mm.group(1)); assume = f'（按同句「{mm.group(0)[:16]}」推定 {yname} 为坐姿）'
            py = py or 'stand'
            part = m.group('part'); tbl = PARTS_CHILD if ychild else PARTS_ADULT; r = tbl[part]
            hip = 0.47 if ychild else 0.5
            if py in ('floor', 'floor_or_chair'):
                yp = ((r - hip) + 0.02) * yh if r > hip else 0.12 * yh; ypn = '坐地'
            elif py == 'squat':
                yp = ((r - hip) + 0.1) * yh if r > hip else 0.2 * yh; ypn = '蹲'
            elif py == 'lie':
                W.append(f'[比例对照] 「{m.group(0)}」Y 为卧姿，需人工核对'); continue
            else:
                yp = r * yh; ypn = '站'
            bound = m.group('bound') or ''
            if bound == '下方':
                yp *= 0.8
            ratio = xe / yp if yp > 0 else 99
            calc = f'X≈{xe:.0f}cm（{xnote}）；Y={ysid} {yh:g}cm {ypn}姿“{part}{bound}”≈{yp:.0f}cm（人体比例{r}{"，儿童" if ychild else "，成人"}）；比值{ratio:.2f}{assume}'
            phrase = (pre[xpos[0]:] + m.group(0))[:48]
            found.append({'phrase': phrase, 'ratio': round(ratio, 2), 'calc': calc})
            if bound == '以下':
                bad, warn = ratio > 1.5, ratio > 1.25
            elif bound == '以上':
                bad, warn = ratio < 0.67, ratio < 0.8
            else:
                bad, warn = (ratio > 1.5 or ratio < 0.67), (ratio > 1.25 or ratio < 0.8)
            if bad:
                E.append(f'[比例对照] 「{phrase}」与状态库尺寸不符：{calc}（允许 0.67–1.5）')
            elif warn:
                W.append(f'[比例对照] 「{phrase}」偏差较大，请复核：{calc}')
    # v1.3：举升高度不得超过施力者可及高度（如 9m 晶兽把 6m 雄狮提到 12m）
    from .spatial_view import check_lift, _dims
    def dims_of(cn):
        st, _ = _state_for(cn, states, chars)
        return _dims(st)
    E.extend(f'[比例对照] {e}' for e in check_lift(text, Names(nm), dims_of, {(states.get('states', {}).get(x) or {}).get('character') for x in chars} if chars else None))
    return {'errors': list(dict.fromkeys(E)), 'warnings': list(dict.fromkeys(W)), 'comparisons': found}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='空间/比例 QC（单文件）')
    ap.add_argument('paths', nargs='+'); ap.add_argument('--strict', action='store_true')
    a = ap.parse_args(argv)
    bad = 0
    for p in a.paths:
        t = Path(p).read_text(encoding='utf-8-sig')
        r = check_spatial(t, {'spatial_strict': a.strict}); s = check_scale(t)
        errs = r['errors'] + s['errors']
        bad += bool(errs)
        print(f'[{"FAIL" if errs else ("MANUAL" if r["manual_review"] else "PASS")}] {p}')
        for e in errs: print('  错误：' + e)
        for w in r['warnings'] + s['warnings']: print('  提醒：' + w)
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
