"""硬规则 QC：解析提示词结构与内容，而非关键词计数。

assess_prompt(text, ctx) -> {'pass', 'errors', 'warnings', 'checks', 'parsed'}
  ctx 可包含：
    segment_index, segment_total, expected_seconds,
    characters: [state_id, ...]            —— 本段出场角色状态
    dialogue_ids: [D001, ...]              —— 本段应包含的剧本对白
    bound_assets: {'@image1': 'x.png'}     —— 实际上传素材（默认无）
    states: CHARACTER_STATES.json 的 dict  —— 状态库
    dialogue_baseline: [ {...}, ... ]      —— DIALOGUE_BASELINE.json['dialogue']
    spatial_strict: bool                   —— v1.2：True 时缺少“空间坐标/机位坐标”机器可读声明即不合格
缺少 ctx 的检查项记为 skipped，不记为通过。
空间一致性/比例对照（mecha_tools/spatial_qc.py）：解析不出时记为 MANUAL_REVIEW（须导演 QC 人工核对），不记为 PASS。
"""
from __future__ import annotations
import difflib, json, re
from pathlib import Path
from typing import Any
from .skill_spec import block_spec, MUSIC_LOCK
from .script_parser import norm, cjk_len
from . import free_combat

ROOT = Path(__file__).resolve().parents[1]
CTX_TERMS = json.loads((ROOT / 'config' / 'context_terms.json').read_text(encoding='utf-8'))

NUM = r'(\d+(?:\.\d+)?)'
DASH = r'\s*[–—\-~～至到]\s*'
SHOT_LINE = re.compile(rf'^\s*{NUM}\s*s{DASH}{NUM}\s*s\s*[—–\-:：]+\s*(.*)$')
CUT_LINE = re.compile(rf'^\s*{NUM}\s*s\s+((?:HARD|SMASH|MATCH|INSERT|REVERSE|WHIP)\s+CUT)\b', re.I)
SPEC_RE = re.compile(rf'片段\s*(\d+)\s*/\s*(\d+)\s*[；;，,]\s*(\d+)\s*个镜头\s*[；;，,]\s*总时长\s*{NUM}\s*秒\s*[；;，,]\s*([0-9.]+\s*:\s*[0-9.]+)')
QUOTE_RE = re.compile(r'「([^」]*)」')
TIME_RANGE = re.compile(rf'{NUM}\s*(?:s|秒)?{DASH}{NUM}\s*(?:s|秒)')

CAM_CATS = {
    '景别': r'(?<![A-Za-z])(?:ECU|CU|MCU|MS|MWS|MLS|WS|EWS|LS|OTS|POV)(?![A-Za-z])|大特写|特写|近景|中近景|中景|中全景|全景|远景|大远景|双人镜头|过肩',
    '机位高度': rf'(?:高度|高约|离地|机位高|镜头高)\s*约?\s*{NUM}\s*(?:m|米|cm|厘米)|{NUM}\s*(?:m|米|cm|厘米)\s*(?:高|高度)|贴地|地面高度|齐眼|眼平高度|俯瞰高度\s*{NUM}',
    '拍摄方向': r'[东南西北]侧|[东南西北]方|偏[东南西北左右]|[左右][前后]|[前后][左右]|正前|正后|正面|侧面|背面|背后|身后|左侧|右侧|前方|后方|上方|下方|对面|OTS|过肩',
    '俯仰': rf'平视|仰拍|俯拍|仰角|俯角|顶拍|鸟瞰|虫视|向上\s*(?:约)?\s*{NUM}\s*°|向下\s*(?:约)?\s*{NUM}\s*°|上仰|下俯|水平视角',
    '运动路径': r'固定机位|固定相机|锁定机位|静止机位|机位固定|推进|推近|PUSH\s*IN|后拉|拉远|PULL\s*BACK|横移|TRACKING|跟拍|跟随|环绕|ARC|ORBIT|升降|CRANE|上升|下降|甩镜|WHIP\s*PAN|手持|CRASH\s*ZOOM|摇镜|横摇|竖摇|PAN|TILT|后退',
    '起止构图': None,  # 特殊：需起+止
    '焦点': r'焦点|对焦|跟焦|RACK\s*FOCUS|焦距锁定|景深',
    '速度': rf'匀速|缓慢|慢速|快速|急速|急推|加速|减速|{NUM}\s*(?:m/s|米/秒)|{NUM}\s*秒内|{NUM}\s*(?:s|秒)?{DASH}{NUM}\s*(?:s|秒)|静止|零位移|固定机位|固定相机|锁定机位',
    '切镜方式': None,  # 特殊：由镜头模式切点判定
    '轴线/屏幕方向': r'轴线|越轴|屏幕方向|画面[左右中上下]|画[左右]|[左右]三分之一|[左右]半|中偏[左右]|入画|出画|从左到右|从右到左|向画面[左右]',
}
START_RE = r'起始|起幅|开始时|首帧|起点|开场构图|(?<![\d.])0(?:\.0)?\s*(?:s|秒)?\s*[–—\-~至]|起于|从[^，。]{0,12}开始'
END_RE = r'结束|落幅|最终|停在|停于|停住|终止|落点|收于|末帧|最后|落稳|定格'
FIXED_COMPOSITION = r'(?:固定机位|固定相机|锁定机位|机位固定|相机锁定)[^。]{0,40}(?:保持|锁定)[^。]{0,20}构图|(?:保持|锁定)[^。]{0,20}构图[^。]{0,30}(?:固定|不动)'
VAGUE = [r'合适的?(?:位置|角度|高度|距离|景别|机位)?', r'适中', r'良好', r'一定(?:的)?角度', r'某个', r'某些', r'一些',
         r'相应的?', r'若干', r'适当的?', r'合理的?(?:位置|角度|高度|路径)', r'正常(?:机位|角度|高度)', r'常规(?:机位|角度|高度)',
         r'(?:在|位于|于|从|向|的|朝)一侧|^一侧|[，。；：]一侧', r'随意', r'大概', r'视情况', r'酌情']
MUSIC_WORDS = re.compile(r'BGM|配乐|背景音乐|音乐|旋律|乐器|伴奏|主题曲|鼓点')
NEG_BEFORE = re.compile(r'(?:无|不|没有|禁止|不加|不要|不得|拒绝|排除|去除|零)[^，。；]{0,6}$')
BRANDS = re.compile(r'ARRI|Alexa|RED\s?(?:Komodo|V-Raptor)|IMAX|库布里克|诺兰|宫崎骏|斯皮尔伯格|Panavision|Cooke|蔡司', re.I)
# v1.3：说话人必须与剧本一致。只允许“同名异写/称谓”变体；变身/形态别名（狮牙超人↔阿呜、炎狮神将↔炎狮、洒水车↔洒水怪）不得互代
SPEAKER_SPELLING = {'阿鸣': '阿呜', '啊呜': '阿呜', '阿呜妈妈': '妈妈'}
SLOW_CUE = re.compile(r'(?<![傲怠轻快])慢(?![待性])|拖长|放缓|一字一顿|迟疑|斟酌|低声|轻声|小声|嘀咕|喃喃|自言自语|犹豫|吞吞吐吐|越来越轻|停顿越来越长|压低声音|悄声|耳语|呢喃|有气无力')
FAST_CUE = re.compile(r'快|急|连珠炮|脱口|抢着|一口气')


# v1.4 §K1：写给审核/QC 看的说明、越轴理由等元叙述不得进入生成提示词（模型会把它当画面内容）
META_RULES = [
    ('补充调度说明', re.compile(r'补充调度')),
    ('剧本取舍说明', re.compile(r'剧本(?:里|中|原文)?(?:只|没|未|并未|没有)(?:写|提|交代)')),
    ('跨段衔接说明', re.compile(r'以便(?:下一|上一|后一|前一)(?:段|镜|片段|个镜头)|为(?:了)?(?:衔接|配合|对上)(?:下一|上一|前后)(?:段|片段)')),
    ('越轴归类说明', re.compile(r'(?:属|属于|是|为)有意越轴(?=\s*(?:[，,。；;）)]|$))')),
    ('左右关系解释', re.compile(r'左右(?:关系)?(?:随之|也|都|与\s*(?:CUT|镜头)\s*\d+|与上一?镜)?\s*(?:互换|对调|调换|改变)|左右关系[^，。；\n]{0,12}(?:互换|改变|对调|调换)')),
    ('拍摄目的说明', re.compile(r'为了?(?:拍到|拍得到|拍清|正对|看清|露出|满足|符合|避免)[^，。；\n]{0,16}[，,][^。；\n]{0,12}(?:机位|镜头|越轴)')),
    ('跨镜可见性说明', re.compile(r'(?:这两者|二者|两者|它们|他们)在\s*CUT\s*\d+\s*中')),
    ('审核/规则术语', re.compile(r'审核|复审|硬\s*QC|(?<![A-Za-z])QC(?![A-Za-z])|校验器|检查程序|SKILL|§\s*[A-Z]\d*|（注[：:]|（说明[：:]|备注[：:]')),
    # v1.5 §L8：评价性/写作意图元话语（写给读者看的“爽点/铺垫/收尾”），不是画面指令
    ('评价性说明', re.compile(r'(?:全集|本集|整集)(?:最|的)[^，。；\n]{0,8}|(?:全集|本集|整集)(?:高潮|看点|名场面|收尾)|为(?:全集|本集|整集)收尾|爽点|名场面|高光时刻')),
    ('写作意图说明', re.compile(r'(?:为|好为|给|替)[^，。；\n（）()]{0,14}?(?:做|作|打)?铺垫|笑点(?:铺垫|回扣|担当|所在|的?来源)')),
    ('跨段剧情指代', re.compile(r'[（(][^（）()\n]{0,8}(?:下一段|下段|后一段|后面|后文|之后|下一镜)(?:才|再|会|将|要)[^（）()\n]{0,12}[）)]|(?:下一段|后一段|下段)(?:才|再)')),
]


FRAME_POS = r'(?:正中央|中央偏左|中央偏右|中间偏左|中间偏右|左侧三分之一|右侧三分之一|左三分之一|右三分之一|左边缘|右边缘|中央|中间|左侧|右侧|左半|右半|左上方?|右上方?|左下方?|右下方?|左|右|上方|下方|前景|背景)'


def check_repeated_phrases(text: str) -> list[str]:
    """v1.5 §L7：模板拼装残留——“画面左侧画面左侧”“画面中央的画面中央”“画面中央偏左画面左侧远端”、
    相邻重复的 ≥4 字短语。台词「」内不查。"""
    body = re.sub(r'「[^」]*」', '「」', text)
    out = []
    for m in re.finditer(rf'画面(?:的)?{FRAME_POS}(?:的)?\s*画面(?:的)?{FRAME_POS}', body):
        out.append(f'位置短语重复/拼接「{m.group(0)}」')
    for m in re.finditer(r'([\u4e00-\u9fff]{4,12}?)(?:的)?\1', body):
        u = m.group(1)
        if len(set(u)) <= 2 or any(m.group(0) in o for o in out) or re.fullmatch(r'(.)\1*(.)\2*', u):
            continue
        out.append(f'相邻重复短语「{m.group(0)}」')
    # “有意越轴：…”说明里原样重复本行前面的构图分句（EP03_A S004：“起始构图阿呜在画面中央偏左侧卧…；有意越轴：机位在阿呜房间内，阿呜在画面中央偏左侧卧”）
    for line in body.split('\n'):
        mx = re.search(r'有意越轴[：:，,]', line)
        if not mx:
            continue
        pre = {re.sub(r'^(?:起始构图|结束构图|起幅|落幅)', '', c.strip()) for c in re.split(r'[，,；;：:。]', line[:mx.start()])}
        for cl in re.split(r'[，,；;：:。]', line[mx.end():]):
            cl = cl.strip()
            if len(cl) >= 6 and cl in pre:
                out.append(f'越轴说明重复构图分句「{cl[:30]}」')
    return list(dict.fromkeys(out))


def check_meta_wording(text: str) -> list[str]:
    """返回命中的 (类别, 片段) 描述；台词「」内不查（台词逐字来自剧本）。"""
    body = re.sub(r'「[^」]*」', '「」', text)
    frags = {}
    for name, rx in META_RULES:
        for m in rx.finditer(body):
            a = max(body.rfind(c, 0, m.start()) for c in '。；\n') + 1
            ends = [e for e in (body.find(c, m.end()) for c in '。；\n') if e >= 0]
            frag = body[a:min(ends) if ends else len(body)].strip()
            if name not in frags.setdefault(frag, []):
                frags[frag].append(name)
    return [f'{"/".join(ns)}「{fr[:60]}」' for fr, ns in frags.items()]


def _slow_hit(t: str | None):
    """慢速/低声提示（排除“毫不犹豫/不慢”等否定，以及同处写了“快/急”的）。"""
    if not t or FAST_CUE.search(t):
        return None
    for m in SLOW_CUE.finditer(t):
        if not re.search(r'(?:毫不|不|没有|别|并不|绝不|丝毫不)$', t[max(0, m.start() - 3):m.start()]):
            return m.group(0)
    return None
SPEAKER_ALIAS = {'狮牙超人': '阿呜', '炎狮神将': '炎狮', '翼刃（机甲）': '翼刃', '翼刃（兽）': '翼刃', '阿鸣': '阿呜', '啊呜': '阿呜', '洒水车': '洒水怪', '阿呜妈妈': '妈妈'}


def _heading_of(line: str, order: list[str]) -> str | None:
    t = line.strip().strip('#*').strip().rstrip(':：').strip()
    t = re.sub(r'（可选）$', '', t)
    return t if t in order else None


def parse_blocks(text: str) -> tuple[list[str], dict[str, str], list[str]]:
    spec = block_spec()
    heads, blocks, pre = [], {}, []
    cur = None
    for line in text.splitlines():
        h = _heading_of(line, spec['order'])
        if h:
            heads.append(h); cur = h; blocks.setdefault(h, '')
            continue
        if cur is None:
            if line.strip():
                pre.append(line)
        else:
            blocks[cur] += line + '\n'
    return heads, blocks, pre


def _split_cuts(block: str, n: int) -> dict[int, str]:
    """按 'CUT n' 标签切分区块；单镜头返回整个区块。"""
    if n <= 1:
        return {1: block}
    out = {}
    marks = [(m.start(), int(m.group(1))) for m in re.finditer(r'CUT\s*(\d+)\s*[：:]', block)]
    for i, (pos, k) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(block)
        out[k] = out.get(k, '') + block[pos:end]
    return out


def _strip_quotes(s: str) -> str:
    return QUOTE_RE.sub('「」', s)



# ---------------- v1.6 §M 用户裁决（永久规则，适用于所有剧本） ----------------
RULE_M2_CLAW_MONSTER_HEIGHT_M = 20   # §M2 夹娃娃机怪兽变身后身高固定 20m
FLY_WORDS = re.compile(r'飞起|飞行|起飞|飞上|飞向(?:天|空|高)|飞到(?:空中|半空|天上)|飞离地|飞走|腾空|悬空移动|悬浮|悬停|升空|冲上(?:云霄|天|高空)|凌空飞')
FLY_NEG = re.compile(r'(?:不|无|没有?|禁止|不得|不能|不会|严禁|绝不)[^，,。；;\n]{0,2}$')
_HEIGHT_KEYS = ('height_m', 'standing_height_m')


def _no_fly_names(st: dict) -> list[str]:
    names = list(st.get('no_fly_names') or [])
    names += [st.get('character', '')] + [a for a in st.get('aliases', []) if '(' not in a and '（' not in a]
    return sorted({n for n in names if len(n) >= 2}, key=len, reverse=True)


def check_no_fly(blocks: dict, states: dict, chars) -> list[str]:
    """§M3：状态库标 can_fly=false 的角色（剧本写“不会飞”）不得出现飞行/悬空移动/推进升空。
    硬性排除区块与「」台词不查；“不飞行/不会飞”等否定不算；无主语分句沿用本句上一个点名的主语。"""
    nofly = {}
    for sid in chars or []:
        st = (states or {}).get(sid) or {}
        if st.get('can_fly') is False:
            for n in _no_fly_names(st): nofly[n] = st.get('character', sid)
    if not nofly:
        return []
    others = {n for s_, st in (states or {}).items() if st.get('can_fly') is not False
              for n in [st.get('character', '')] + list(st.get('aliases', [])) if len(n) >= 2 and n not in nofly and not any(n in k for k in nofly)}
    errs = []
    for name, body in blocks.items():
        if name == '硬性排除':
            continue
        for sent in re.split(r'[。！？!?\n]', _strip_quotes(body)):
            subj = None
            for cl in re.split(r'[，,；;：:→]', sent):
                m = FLY_WORDS.search(cl)
                pre = cl[:m.start()] if m else cl
                hits = [(pre.rfind(n), n) for n in nofly if n in pre] + [(pre.rfind(n), n) for n in others if n in pre]
                if hits:
                    subj = max(hits)[1]       # 飞行词之前最近点名的角色为主语
                if m and not hits and subj is None:
                    continue
                if not m or subj not in nofly:
                    if not m:
                        allh = [(cl.rfind(n), n) for n in list(nofly) + list(others) if n in cl]
                        if allh: subj = max(allh)[1]
                    continue
                if FLY_NEG.search(cl[:m.start()]):
                    continue
                errs.append(f'{nofly[subj]} 剧本写明“不会飞”（§M3），「{name}」出现飞行画面：…{cl.strip()[:40]}…；改成地面动作（跳跃落地、奔跑、被外力提起须按剧本原文）')
    return list(dict.fromkeys(errs))


def check_size_registry(text: str, blocks: dict, states: dict, chars, legacy_world: bool = True) -> list[str]:
    """§M2/§M4：提示词里写出的巨物身高必须与状态库一致；夹娃娃机怪兽变身后固定 20m。"""
    errs = []
    body = _strip_quotes(text)
    for sid in chars or []:
        st = (states or {}).get(sid) or {}
        ps = st.get('provisional_size', {})
        hv = next((ps[k] for k in _HEIGHT_KEYS if isinstance(ps.get(k), (int, float)) and not isinstance(ps.get(k), bool)), None)
        if hv is None:
            continue
        names = [n for n in [st.get('character', '')] + [a for a in st.get('aliases', []) if '(' not in a and '（' not in a] if len(n) >= 2]
        if legacy_world and any('娃娃' in n for n in names) and float(hv) != RULE_M2_CLAW_MONSTER_HEIGHT_M:
            errs.append(f'{sid} 状态库身高 {hv}m 违反用户裁决 §M2（夹娃娃机怪兽变身后固定 {RULE_M2_CLAW_MONSTER_HEIGHT_M}m）')
        alt = '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        pats = [rf'(?<![距离到与和向至])(?:{alt})(?:（[^）\n]{{0,12}}）)?(?:站高|身高|高)?约?(\d+(?:\.\d+)?)\s*(?:m|米)(?=高|[、，,；;。]|在|站)',
                rf'(?m)^(?:{alt})（[^）\n]{{0,20}}）：[^。；;\n]{{0,40}}?(?<![车与和比像])(?:站高|身高)约?(\d+(?:\.\d+)?)\s*(?:m|米)',
                rf'(?<![到至离在])约(\d+(?:\.\d+)?)\s*(?:m|米)高的(?:{alt})']
        seen = set()
        for pat in pats:
            for m in re.finditer(pat, body):
                v = float(m.group(1))
                allowed = {float(v_) for v_ in ps.values() if isinstance(v_, (int, float)) and not isinstance(v_, bool)}   # 本形态登记的长/宽/高都算
                for st2 in (states or {}).values():          # 同一句里点名的其他形态（如“由废弃洒水车变成的洒水车晶兽，站高约7m”）按其身高放行
                    ps2 = st2.get('provisional_size', {})
                    h2 = next((ps2[k] for k in _HEIGHT_KEYS if isinstance(ps2.get(k), (int, float)) and not isinstance(ps2.get(k), bool)), None)
                    if h2 is not None and any(len(n) >= 2 and n in m.group(0) and n not in names for n in [st2.get('character', '')] + list(st2.get('aliases', []))):
                        allowed.add(float(h2))
                if all(abs(v - a) > 0.01 for a in allowed) and v not in seen:
                    seen.add(v)
                    errs.append(f'{sid} 尺寸与状态库不一致：提示词写“{m.group(0)[-24:]}”，状态库为 {hv}m（§M4）')
    return errs


def check_context_terms(blocks: dict[str, str]) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    for name, body in blocks.items():
        t = _strip_quotes(body)
        for a in CTX_TERMS['allow']:
            t = re.sub(a, '', t)
        for term in CTX_TERMS['hard']:
            for m in re.finditer(term, t):
                ctx = t[max(0, m.start() - 12): m.end() + 12].replace('\n', ' ')
                errs.append(f'上下文依赖词「{m.group(0)}」出现在【{name}】：…{ctx}…（独立剧组无法理解，须改为具体可见描述）')
        for term in CTX_TERMS['soft']:
            for m in re.finditer(term, t):
                ctx = t[max(0, m.start() - 12): m.end() + 12].replace('\n', ' ')
                if name in CTX_TERMS['establishing_blocks'] and re.match(r'(?:还在|仍在|依旧在|还|仍)$', m.group(0)) and \
                        re.match(r'[^，。；\n]{0,3}(?:睡|躺|趴|坐|站|蹲|哭|笑|等|发呆|打呼|呼呼|玩|忙|写|吃|看)', t[m.end():]):
                    warns.append(f'上下文依赖倾向词「{m.group(0)}」出现在【{name}】：…{ctx}…（v1.5：“还在/仍在+持续状态动词”描述的是本段可见状态，降为提醒）')
                    continue
                msg = f'上下文依赖倾向词「{m.group(0)}」出现在【{name}】：…{ctx}…'
                (errs if name in CTX_TERMS['establishing_blocks'] else warns).append(
                    msg + ('（建立实体的区块禁止使用，须写首次可见状态）' if name in CTX_TERMS['establishing_blocks'] else '（若指本段内持续动作可保留，请复核）'))
    return errs, warns


def _speaker_before(sound: str, qpos: int, names: list[str]) -> str | None:
    seg = sound[:qpos]
    cut = max(seg.rfind('\n'), seg.rfind('。'), seg.rfind('」'))
    clause = seg[cut + 1:]
    best, bpos = None, -1
    for n in names:
        p = clause.rfind(n)
        if p > bpos or (p == bpos and p >= 0 and best and len(n) > len(best)):
            best, bpos = n, p
    return best if bpos >= 0 else None


def _label_before(sound: str, qpos: int, names: list[str]) -> str | None:
    """台词前的说话人标签：“1.0–3.5秒，狮牙超人（干脆）：「”→ 狮牙超人（取括号/冒号前的名字，不看括注）。"""
    seg = sound[:qpos]
    cut = max(seg.rfind('\n'), seg.rfind('。'), seg.rfind('」'), seg.rfind('；'))
    clause = re.sub(r'^.*?\d(?:\.\d+)?\s*(?:秒|s)\s*[，,：:]?\s*', '', seg[cut + 1:], count=1)
    head = re.split(r'[（(：:「]', clause, maxsplit=1)[0].strip(' ，,')
    for n in names:
        if head.endswith(n) and len(head) - len(n) <= 4:
            return n
    return None


def _slow_context(blocks: dict, window, speaker: str | None, names: list[str], aliases: dict | None = None) -> str | None:
    """动作区块时间条目 / 表演区块中针对该说话人的慢速、低声提示（v1.3：不只看台词前的括注）。"""
    if not speaker:
        return None
    aliases = SPEAKER_ALIAS if aliases is None else aliases
    al = {speaker} | {k for k, v in aliases.items() if v == aliases.get(speaker, speaker)} | {aliases.get(speaker, speaker)}
    act = blocks.get('动作', '')
    if window:
        a, b = window
        for m in re.finditer(r'(\d+(?:\.\d+)?)\s*[–—\-~～至到]\s*(\d+(?:\.\d+)?)\s*秒\s*[：:]([^。\n]*)', act):
            x, y = float(m.group(1)), float(m.group(2))
            body = re.sub(r'「[^」]*」', '', m.group(3))
            if min(y, b) - max(x, a) > 0.1 and _slow_hit(body) and \
                    re.search(r'说|讲|念|问|答|喊|嘀咕|自言自语|喃喃|话|声音|语速|开口', body) and \
                    (any(n in body for n in al) or re.match(r'\s*(?:他|她|它)', body) or not any(n in body for n in names)):
                return f'动作{m.group(1)}–{m.group(2)}秒：{body.strip()[:24]}'
    for sent in re.split(r'[。；\n]', re.sub(r'「[^」]*」', '', blocks.get('表演', ''))):
        if any(n in sent for n in al) and re.search(r'语速|说|台词|念|嘀咕|自言自语|喃喃|话|声音', sent):
            if _slow_hit(sent):
                return f'表演：{sent.strip()[:30]}'
    return None


def _time_before(sound: str, qpos: int) -> tuple[float, float] | None:
    seg = sound[:qpos]
    cut = max(seg.rfind('\n'), seg.rfind('」'))
    clause = seg[cut + 1:]
    ms = list(TIME_RANGE.finditer(clause))
    if not ms:
        return None
    m = ms[-1]
    return float(m.group(1)), float(m.group(2))


def assess_prompt(text: str, ctx: dict | None = None) -> dict[str, Any]:
    ctx = ctx or {}
    legacy_world = ctx.get('legacy_world', True)
    speaker_alias = SPEAKER_ALIAS if legacy_world else {}
    speaker_spelling = SPEAKER_SPELLING if legacy_world else {}
    spec = block_spec()
    E: list[str] = []; W: list[str] = []; checks: dict[str, str] = {}

    def fail(cat, msg): E.append(f'[{cat}] {msg}'); checks[cat] = 'FAIL'
    def ok(cat):
        checks.setdefault(cat, 'PASS')
    def skip(cat, why): checks[cat] = 'SKIPPED: ' + why

    heads, blocks, pre = parse_blocks(text)
    free_declared = free_combat.declared(text)
    free_mode = free_declared and ctx.get('allow_free_combat') is True
    if free_declared and not free_mode:
        fail('自由打斗模式', '当前冻结策略未启用自由打斗；不能借标记跳过逐镜检查')
    if free_mode:
        for problem in free_combat.brief_errors(blocks):
            fail('自由打斗故事', problem)
    # 1 区块结构
    cat = '区块顺序'
    first = next((l.strip() for l in text.splitlines() if l.strip()), '')
    if _heading_of(first, spec['order']) != '生成规格':
        fail(cat, f'提示词必须以「生成规格」开头，实际首行：{first[:20]}')
    if pre:
        fail(cat, f'「生成规格」之前存在非区块文本：{pre[0][:30]}')
    dup = sorted({h for h in heads if heads.count(h) > 1})
    if dup:
        fail(cat, f'区块重复：{dup}')
    missing = [h for h in spec['required'] if h not in heads]
    if missing:
        fail(cat, f'缺少必需区块：{missing}')
    idx = [spec['order'].index(h) for h in heads]
    if idx != sorted(idx):
        wrong = [f'{heads[i]}→{heads[i+1]}' for i in range(len(heads) - 1) if idx[i] > idx[i + 1]]
        fail(cat, f'区块顺序与 SKILL.md 固定结构不一致：{wrong}')
    content_heads = [h for h in heads if h != '生成规格']
    if len(content_heads) >= 7 and content_heads[6] != '摄影机' and spec['camera_content_index'] == 7:
        fail(cat, f'「摄影机」必须是第 7 个内容区块，实际第 7 个是「{content_heads[6]}」')
    for h in spec['required']:
        if h in blocks and not blocks[h].strip():
            fail(cat, f'区块为空：{h}')
    ok(cat)

    # 2 生成规格
    cat = '生成规格'
    sp = blocks.get('生成规格', '')
    m = free_combat.SPEC_RE.search(sp) if free_mode else SPEC_RE.search(sp)
    duration = shots = None
    if not m:
        expected_format = '片段 NN/MM；自由镜头；总时长 X 秒；16:9。' if free_mode else '片段 NN/MM；K 个镜头；总时长 X 秒；16:9。'
        fail(cat, f'生成规格须写成「{expected_format}」')
    else:
        if free_mode:
            si, st, duration, ratio = int(m.group(1)), int(m.group(2)), float(m.group(3)), m.group(4).replace(' ', '')
        else:
            si, st, shots, duration, ratio = int(m.group(1)), int(m.group(2)), int(m.group(3)), float(m.group(4)), m.group(5).replace(' ', '')
        if ctx.get('segment_index') is not None and si != ctx['segment_index']:
            fail(cat, f'片段编号 {si} ≠ 计划 {ctx["segment_index"]}')
        if ctx.get('segment_total') is not None and st != ctx['segment_total']:
            fail(cat, f'片段总数 {st} ≠ 计划 {ctx["segment_total"]}')
        if ratio != ctx.get('aspect_ratio', '16:9'):
            fail(cat, f'画幅 {ratio} ≠ {ctx.get("aspect_ratio", "16:9")}')
    ok(cat)

    cat = '时长上限'
    if duration is not None:
        if duration > spec['max_seconds']:
            fail(cat, f'总时长 {duration:g} 秒超过 Skill 上限 {spec["max_seconds"]} 秒')
        if duration < 4 or duration != int(duration):
            fail(cat, f'总时长 {duration:g} 秒不符合接口要求（4–15 的整数秒；见 agent_core.validate_plan / RunningHub duration 字段）')
        if ctx.get('expected_seconds') is not None and abs(duration - ctx['expected_seconds']) > 1e-6:
            fail(cat, f'总时长 {duration:g} 秒 ≠ 分段计划 {ctx["expected_seconds"]} 秒')
        os_ = blocks.get('输出设置', '')
        if not re.search(rf'(?<![\d.]){int(duration)}\s*(?:秒|s)', os_):
            fail(cat, f'输出设置未写与生成规格一致的时长 {int(duration)} 秒')
        ok(cat)
    else:
        skip(cat, '生成规格无法解析时长')

    # Free combat retains story/identity/duration/audio checks, but has no
    # authored CUT inventory or camera coordinates to pretend to validate.
    if free_mode:
        shot_list, cutmarks, n = [], {}, 0
        for category in ('镜头时间码', '切镜方式', '摄影机要素'):
            checks[category] = 'MANUAL_REVIEW: 自由打斗不预设镜头，须独立剧情与连续性审核'
        for block_name in ('镜头模式', '光学与景别', '摄影机', '动作'):
            body = blocks.get(block_name, '')
            if re.search(r'(?<![A-Za-z])CUT\s*\d+|\d+(?:\.\d+)?\s*(?:s|秒)?\s*[–—~～至到-]\s*\d+(?:\.\d+)?\s*(?:s|秒)', body):
                fail('自由打斗模式', '自由打斗区块不应混入逐镜编号或精确动作时间表：' + block_name)
    else:
        # 3 镜头时间码
        cat = '镜头时间码'
        mode = blocks.get('镜头模式', '')
        shot_list, cutmarks = [], {}
        for line in mode.splitlines():
            sm = SHOT_LINE.match(line)
            if sm:
                shot_list.append((float(sm.group(1)), float(sm.group(2)), sm.group(3)))
                continue
            cm = CUT_LINE.match(line)
            if cm:
                cutmarks[round(float(cm.group(1)), 2)] = cm.group(2).upper()
        if not shot_list:
            fail(cat, '镜头模式没有逐镜时间码行（格式：0.0s–4.0s — CUT 1：…）')
        else:
            t = 0.0
            for i, (a, b, desc) in enumerate(shot_list, 1):
                if abs(a - t) > 0.05:
                    fail(cat, f'镜头{i} 起点 {a:g}s，应为 {t:g}s（{"缺口" if a > t else "重叠"} {abs(a-t):g}s）')
                if b <= a:
                    fail(cat, f'镜头{i} 结束 {b:g}s 不晚于开始 {a:g}s')
                if len(shot_list) > 1 and not re.search(rf'CUT\s*{i}\b', desc):
                    fail(cat, f'镜头{i} 时间码行未标注 CUT {i}')
                t = b
            if duration is not None and abs(t - duration) > 0.05:
                fail(cat, f'镜头时间码总和结束于 {t:g}s，≠ 片段总时长 {duration:g}s')
            if shots is not None and len(shot_list) != shots:
                fail(cat, f'生成规格声明 {shots} 个镜头，镜头模式列出 {len(shot_list)} 个')
        ok(cat)

        cat = '切镜方式'
        if len(shot_list) > 1:
            for i in range(len(shot_list) - 1):
                bnd = round(shot_list[i][1], 2)
                if bnd not in cutmarks:
                    fail(cat, f'CUT {i+1}→CUT {i+2} 的切点 {bnd:g}s 未写切法行（如「{bnd:g}s HARD CUT」；可用：{"/".join(spec["cut_methods"])}）')
            for tm in cutmarks:
                if not any(abs(tm - s[1]) < 0.05 for s in shot_list[:-1]):
                    fail(cat, f'切法行 {tm:g}s 不在任何镜头边界上')
        elif shot_list:
            if not re.search(r'唯一连续镜头|一个连续镜头|单一连续镜头|不切镜', mode):
                fail(cat, '单镜头片段须写明「唯一连续镜头 / 不切镜」')
        ok(cat)

        # 4 摄影机十要素（逐镜）
        cat = '摄影机要素'
        n = max(1, len(shot_list))
        lens_cuts = _split_cuts(blocks.get('光学与景别', ''), n)
        cam_cuts = _split_cuts(blocks.get('摄影机', ''), n)
        for k in range(1, n + 1):
            if n > 1 and (k not in lens_cuts or k not in cam_cuts):
                fail(cat, f'CUT {k} 在「光学与景别」或「摄影机」中缺少以「CUT {k}：」开头的独立段落')
                continue
            body = lens_cuts.get(k, '') + '\n' + cam_cuts.get(k, '')
            missing_c = []
            for c, rx in CAM_CATS.items():
                if c == '起止构图':
                    if not (re.search(START_RE, body) and re.search(END_RE, body)) and not re.search(FIXED_COMPOSITION, body):
                        missing_c.append(c)
                elif c == '切镜方式':
                    continue
                elif not re.search(rx, body, re.I):
                    missing_c.append(c)
            if re.search(r'推进|推近|后拉|拉远|横移|跟拍|跟随|环绕|升降|上升|下降|后退|TRACKING|ARC|ORBIT|CRANE|PUSH|PULL', body, re.I) and \
               not re.search(rf'{NUM}\s*(?:m|米|cm|厘米|°|度)|沿[^，。]{{1,20}}(?:移动|推进|后退|横移|环绕|上升|下降)|从[^，。]{{1,20}}(?:到|至)', body):
                missing_c.append('运动路径(移动镜头缺距离/路线)')
            if missing_c:
                fail(cat, f'CUT {k} 缺少摄影机要素：{missing_c}')
            vag = sorted({mm.group(0) for v in VAGUE for mm in re.finditer(v, body)})
            if vag:
                fail(cat, f'CUT {k} 摄影描述含笼统表述 {vag}，须改为具体方位/高度/距离/构图')
        ok(cat)

    # 4b 空间坐标与机位一致性 / 比例对照（SKILL_SUPPLEMENT v1.2 §H §I）
    from .spatial_qc import check_spatial, check_scale
    cut_methods = {}
    for i in range(len(shot_list) - 1):
        bnd = round(shot_list[i][1], 2)
        if bnd in cutmarks:
            cut_methods[i + 2] = cutmarks[bnd]
    cat = '空间一致性'
    spatial_ctx = {**ctx, 'free_combat': free_mode}
    sp = check_spatial(text, spatial_ctx, blocks, n_cuts=n, cut_methods=cut_methods)
    for e in sp['errors']:
        fail(cat, e)
    W.extend(sp['warnings'])
    if sp['manual_review'] and checks.get(cat) != 'FAIL':
        checks[cat] = 'MANUAL_REVIEW: ' + '；'.join(sp['manual_reasons'][:3] or ['见提醒'])
    ok(cat)
    cat = '比例对照'
    sc = check_scale(text, ctx)
    for e in sc['errors']:
        fail(cat, e.replace('[比例对照] ', '', 1))
    W.extend(sc['warnings'])
    if any('需人工核对' in w for w in sc['warnings']) and checks.get(cat) != 'FAIL':
        checks[cat] = 'MANUAL_REVIEW: 含无法程序估算的比例表述'
    ok(cat)

    # 5 声音：无 BGM + 对白节奏
    cat = '无BGM硬锁'
    sound = blocks.get('声音', '')
    if MUSIC_LOCK not in sound:
        fail(cat, '声音区块缺少原句：' + MUSIC_LOCK)
    rest = sound.replace(MUSIC_LOCK, '')
    rest_nq = _strip_quotes(rest)
    for mm in MUSIC_WORDS.finditer(rest_nq):
        if not NEG_BEFORE.search(rest_nq[:mm.start()]):
            fail(cat, f'声音区块出现音乐相关正向描述「{rest_nq[max(0,mm.start()-8):mm.end()+4]}」')
    for name, body in blocks.items():
        if name != '声音' and MUSIC_WORDS.search(_strip_quotes(body)):
            fail(cat, f'无 BGM/音乐相关表述只能写在「声音」区块，【{name}】中出现「{MUSIC_WORDS.search(_strip_quotes(body)).group(0)}」')
    ok(cat)

    cat = '对白时长'
    quotes = []
    base_norms = [d['norm'] for d in (ctx.get('dialogue_baseline') or [])]
    rest_masked = re.sub(r'「[^」]*」', lambda m_: '「' + '＿' * (len(m_.group(0)) - 2) + '」', rest)   # v1.4：台词「」内的“不卖”是台词本身
    for bm in re.finditer(r'[“『"]([^”』"]{2,})[”』"]', rest_masked):
        clause = rest[max(rest.rfind('\n', 0, bm.start()), rest.rfind('。', 0, bm.start())) + 1: bm.start()]
        looks_spoken = bool(re.search(r'(?:说|喊|道|问|答|念|叫)\s*[：:]?\s*$|[：:]\s*$', clause)) or \
            any(difflib.SequenceMatcher(None, norm(bm.group(1)), bn).ratio() >= 0.6 for bn in base_norms if bn)
        if looks_spoken:
            fail(cat, f'台词须用「」并带时间与说话者，发现用其他引号书写的台词：{bm.group(1)[:12]}…（无法核对，视为不合格）')
        else:
            W.append(f'[对白时长] 声音区块中“{bm.group(1)[:10]}”按拟声/音效处理（非台词）；若是台词请改用「」')
    # Script labels may be longer than state character names (天狮子 vs 天狮).
    # Recognize the exact baseline label first; coverage below still rejects a
    # different alias/form, rather than normalizing it into a false pass.
    baseline_names = {name.strip() for d in (ctx.get('dialogue_baseline') or [])
                      for name in re.split(r'[+/、]', re.sub(r'（[^）]*）|\([^)]*\)', '', d.get('speaker', '')))
                      if name.strip()}
    names = sorted({*baseline_names, *speaker_alias.keys(), *[s.get('character', '') for s in (ctx.get('states') or {}).get('states', {}).values()],
                    *(('阿呜', '炎狮', '妈妈', '大彪', '小智', '洒水怪', '翼刃', '狮牙超人', '炎狮神将') if legacy_world else ())} - {''}, key=len, reverse=True)
    for qm in QUOTE_RE.finditer(sound):
        tw = _time_before(sound, qm.start())
        spk = _speaker_before(sound, qm.start(), names)
        pre_clause = sound[max(sound.rfind('\n', 0, qm.start()), sound.rfind('」', 0, qm.start())) + 1: qm.start()]
        dm = re.findall(r'（([^）]*)）', pre_clause)
        lab = _label_before(sound, qm.start(), names)
        quotes.append({'text': qm.group(1), 'norm': norm(qm.group(1)), 'chars': cjk_len(qm.group(1)), 'window': tw, 'speaker': spk,
                       'label': lab or spk, 'delivery': '；'.join(dm) if dm else None})
    need_total = 0.0
    fast_lines = []
    for q in quotes:
        if q['chars'] == 0:
            continue
        # v1.4 §K6：台词引号里不得夹剧本舞台括注/嵌套「」（会被配音念出或误判字数）
        pm_ = re.search(r'（[^）]*）|\([^)]*\)|【[^】]*】|\[[^\]]*\]|「', q['text'])
        if pm_:
            fail(cat, f'台词「{q["text"][:16]}…」引号内夹有剧本括注/嵌套引号「{pm_.group(0)[:16]}」——舞台动作须移到动作/表演区块或引号外（如“1.0–3.0秒，妈妈（拿起炎狮）：「…」”），台词引号内只放口播字句')
        if q['window'] is None:
            if free_mode:
                need_total += q['chars'] / (3.0 if _slow_hit(q.get('delivery')) else 4.0)
            else:
                fail(cat, f'台词「{q["text"][:16]}」前没有时间区间（格式：1.0–3.5秒，角色（语气）：「台词」）')
            continue
        a, b = q['window']; L = b - a
        if duration is not None and (b > duration + 0.05 or a < 0):
            fail(cat, f'台词「{q["text"][:12]}」时间 {a:g}–{b:g}s 超出片段 0–{duration:g}s')
        mn = q['chars'] / 4.0
        if L + 1e-6 < mn:
            fail(cat, f'台词「{q["text"][:12]}」{q["chars"]}字 需≥{mn:.1f}s（4字/秒上限），只给 {L:g}s —— 对白过密')
        elif L < q['chars'] / 3.0 and (_slow_hit(q.get('delivery')) or _slow_context(blocks, q['window'], q.get('label'), names, speaker_alias)):
            src = ('语气括注（' + _slow_hit(q['delivery']) + '）') if _slow_hit(q.get('delivery')) else _slow_context(blocks, q['window'], q.get('label'), names, speaker_alias)
            fail(cat, f'台词「{q["text"][:12]}」被要求慢速/低声/拖长（{src}），却以 {q["chars"]/L:.1f} 字/秒说完（>3字/秒上限），表演与时长矛盾')
        elif L < q['chars'] / 3.0:
            fast_lines.append(f'「{q["text"][:8]}」{q["chars"]}字/{L:g}s')   # v1.5 §L10：3–4 字/秒合规，只汇总成一条提醒
        need_total += mn
    if fast_lines:
        W.append(f'[对白时长] {len(fast_lines)} 句台词语速在 3–4 字/秒（合规上限内，偏快）：{"；".join(fast_lines[:6])}{"…" if len(fast_lines) > 6 else ""}，请试读复核')
    timed = [q for q in quotes if q['window'] and q['chars']]
    if (timed or (free_mode and quotes)) and duration is not None:
        need_total += 0.3 * (len(quotes if free_mode else timed) - 1)
        if need_total > duration + 1e-6:
            fail(cat, f'本段对白最少需 {need_total:.1f}s（4字/秒+换人停顿0.3s），超过片段 {duration:g}s')
        ts = sorted(timed, key=lambda q: q['window'][0])
        for x, y in zip(ts, ts[1:]):
            if y['window'][0] < x['window'][1] - 0.05 and x['speaker'] != y['speaker'] and '有意重叠' not in sound:
                fail(cat, f'台词「{x["text"][:8]}」与「{y["text"][:8]}」时间重叠且未注明“有意重叠”')
    ok(cat)

    # 6 对白覆盖
    cat = '对白覆盖'
    base = {d['id']: d for d in (ctx.get('dialogue_baseline') or [])}
    exp_ids = ctx.get('dialogue_ids')
    matched_q = set()
    coverage = {}
    if exp_ids is None or not base:
        skip(cat, '未提供本段 dialogue_ids 或对白基准')
    else:
        for did in exp_ids:
            d = base.get(did)
            if not d:
                fail(cat, f'对白ID {did} 不存在于基准'); continue
            best, bi = 0.0, None
            for i, q in enumerate(quotes):
                r = 1.0 if q['norm'] == d['norm'] else difflib.SequenceMatcher(None, q['norm'], d['norm']).ratio()
                if r > best:
                    best, bi = r, i
            if best >= 0.999:
                coverage[did] = 'exact'; matched_q.add(bi)
                exp_raw = [x.strip() for x in re.split(r'[+/、]', re.sub(r'（[^）]*）|\([^)]*\)', '', d['speaker'])) if x.strip()]
                exp_spk = {speaker_spelling.get(x, x) for x in exp_raw}
                got = quotes[bi].get('label') or quotes[bi]['speaker']
                if got is None:
                    fail(cat, f'{did}「{d["spoken"][:10]}」未标明说话者')
                elif speaker_spelling.get(got, got) not in exp_spk:
                    same_person = speaker_alias.get(got, got) in {speaker_alias.get(x, x) for x in exp_raw}
                    fail(cat, f'{did}「{d["spoken"][:10]}」说话者应为 {d["speaker"]}（剧本原文），提示词标成 {got}'
                              + ('（同一角色的另一形态/称呼也不行：变身后剧本写谁就标谁，否则配音与口型会用错形态）' if same_person else ''))
            elif best >= 0.6:
                coverage[did] = f'rewritten({best:.2f})'; matched_q.add(bi)
                fail(cat, f'{did} 台词被改写（相似度{best:.2f}）：原文「{d["spoken"]}」 / 提示词「{quotes[bi]["text"]}」')
            else:
                coverage[did] = 'missing'
                fail(cat, f'{did} 台词遗漏：{d["speaker"]}「{d["spoken"]}」')
        seen = {}
        for i, q in enumerate(quotes):
            if q['norm'] and q['norm'] in seen:
                fail(cat, f'台词重复出现：「{q["text"][:16]}」')
            seen[q['norm']] = i
        for i, q in enumerate(quotes):
            if i in matched_q or not q['norm']:
                continue
            other = [d for d in base.values() if d['norm'] == q['norm'] or difflib.SequenceMatcher(None, q['norm'], d['norm']).ratio() >= 0.85]
            if other:
                fail(cat, f'台词「{q["text"][:16]}」属于 {other[0]["id"]}，不在本段对白计划中（越段/重复）')
            else:
                W.append(f'[对白覆盖] 新增非剧本台词/拟声「{q["text"][:16]}」，需导演确认不改变剧情')
    ok(cat)

    # 7 角色状态
    cat = '角色状态'
    states = (ctx.get('states') or {}).get('states')
    chars = ctx.get('characters')
    ref = blocks.get('当前参考素材', '')
    first_frame = blocks.get('首帧／场面调度', '')
    if not ctx.get('bound_assets') and '无实传参考图' not in ref:
        fail(cat, '无实传素材时「当前参考素材」须写明“无实传参考图；以下为本段文字临时视觉设定”')
    if chars is None or states is None:
        skip(cat, '未提供本段角色状态清单或状态库')
    else:
        for sid in chars:
            st = states.get(sid)
            if not st:
                fail(cat, f'状态 {sid} 不在 CHARACTER_STATES.json 中'); continue
            name = st['character']
            miss = [tk for tk in st.get('required_tokens', []) if tk not in ref]
            if miss:
                fail(cat, f'{sid} 在「当前参考素材」中未展开身份/外形/颜色/形态，缺：{miss}')
            sizes = [v for k, v in st.get('provisional_size', {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if sizes and not any(re.search(rf'(?<![\d.]){re.escape(str(v).rstrip("0").rstrip(".") if isinstance(v, float) else str(v))}\s*(?:cm|厘米|m|米)', ref) for v in sizes):
                fail(cat, f'{sid} 未写出状态库中的暂定尺寸（{st["provisional_size"]}）')
            if st.get('provisional_size', {}).get('provisional') and '临时' not in ref:
                fail(cat, f'{sid} 尺寸为临时设定，提示词须标注“临时”')
            names_ok = [name] + [a for a in st.get('aliases', []) if '(' not in a]
            if not any(nm in first_frame for nm in names_ok):
                fail(cat, f'{sid} 未在「首帧／场面调度」中交代初始位置/朝向')
            # 只写编号
            if re.search(r'\b[A-Z]{2,}_?\d{1,3}\b|资产编号|见资产库|见状态库', ref):
                fail(cat, '「当前参考素材」出现资产编号/“见资产库”式写法，必须展开文字描述')
        declared_chars = {states[s]['character'] for s in chars if s in states}
        # v1.5 §L10：先去掉本段已声明形态的别名与必需词（如“驾驶空间内的阿呜（狮牙超人）”“恢复形态的粉色旧抓娃娃机”），再找未声明形态
        ref_rest = _strip_quotes(ref)
        for s_ in chars:
            if s_ in states:
                for tk in sorted([states[s_].get('form', '')] + list(states[s_].get('aliases', [])) + list(states[s_].get('required_tokens', [])), key=len, reverse=True):
                    if tk and len(tk) >= 2 and tk != states[s_]['character']:
                        ref_rest = ref_rest.replace(tk, '〇')
        for sid, st in states.items():
            if st['character'] in declared_chars and sid not in chars:
                for al in [st['form']] + [a for a in st.get('aliases', []) if '(' not in a and a != st['character']]:
                    if len(al) >= 3 and al in ref_rest:
                        W.append(f'[角色状态] 参考素材提到未声明形态「{al}」({sid})，若本段确有变形须在 characters 中声明')
                        break
    ok(cat)

    # 8 其他 Skill 硬规则
    cat = 'Skill其他硬规则'
    tags = set(t.lower() for t in re.findall(r'@(?:image|video|audio)\s*\d+', text, re.I))
    bound = {k.lower() for k in (ctx.get('bound_assets') or {})}
    for t_ in sorted(tags - bound):
        fail(cat, f'引用了未实际上传的素材标签 {t_}')
    hx = blocks.get('硬性排除')
    if hx is not None:
        items = [x for x in re.split(r'[、，,；;。\n]', hx) if x.strip()]
        if len(items) > spec['max_hard_exclusions']:
            fail(cat, f'硬性排除 {len(items)} 项，超过 Skill 上限 5 项')
    if not re.search(r'最后一帧|末帧|结束帧|最终帧|最终一帧|片段结束时', blocks.get('正向锁定', '') + blocks.get('动作', '')):
        fail(cat, '未写明本段最后一帧的稳定状态（正向锁定/动作）')
    if BRANDS.search(text):
        fail(cat, f'出现导演姓名/摄影机品牌/镜头型号：{BRANDS.search(text).group(0)}（Skill 最终规则禁止）')
    if legacy_world and ('阿鸣' in _strip_quotes(text) or '啊呜' in _strip_quotes(text)):
        W.append('[Skill其他硬规则] 出现“阿鸣/啊呜”，与主角名“阿呜”不一致（剧本原文疑似笔误，待确认）')
    if legacy_world and not re.search(r'高端\s*3D|3D', blocks.get('风格', '')):
        W.append('[Skill其他硬规则] 风格区块未写高端3D机甲动画电影基线')
    ok(cat)

    # 8b v1.4 §K1 审核说明外泄
    cat = '审核说明外泄'
    for hit in check_meta_wording(text):
        fail(cat, f'提示词混入写给审核/QC 看的说明或解释：{hit}；生成模型会把它当画面内容。'
             + ('越轴请直接写画面结果（“有意越轴：机位在两人连线北侧，阿呜在画面右、面朝画面左”），补充调度直接写成动作' if '越轴' in hit else '请删掉说明，改成可见的动作/表情'))
    ok(cat)

    # 8c v1.5 §L7 模板拼装残留（重复短语）
    cat = '重复短语'
    for hit in check_repeated_phrases(text):
        fail(cat, f'{hit}——疑似模板/占位符拼装残留，生成模型会照字面重复或混淆位置；请改成一处明确的画面位置')
    ok(cat)

    # 8d v1.6 §M 用户裁决：不会飞 / 尺寸与注册表一致
    cat = '用户裁决'
    if chars is not None and states is not None:
        for e in check_no_fly(blocks, states, chars): fail(cat, e)
        for e in check_size_registry(text, blocks, states, chars, legacy_world): fail(cat, e)
    ok(cat)

    # 9 上下文依赖词
    cat = '上下文依赖词'
    ce, cw = check_context_terms(blocks)
    for e in ce:
        fail(cat, e)
    W.extend('[上下文依赖词] ' + w for w in cw)
    ok(cat)

    return {'pass': not E, 'errors': list(dict.fromkeys(E)), 'warnings': list(dict.fromkeys(W)), 'checks': checks,
            'parsed': {'headings': heads, 'duration': duration, 'shots': shots, 'free_combat': free_mode,
                       'shot_timecodes': [(a, b) for a, b, _ in shot_list], 'cut_marks': cutmarks,
                       'quotes': [{k: v for k, v in q.items() if k != 'norm'} for q in quotes], 'dialogue_coverage': coverage,
                       'spatial': {'declared': sp['declared'], 'manual_review': sp['manual_review'] or checks.get('比例对照', '').startswith('MANUAL'),
                                   'manual_reasons': sp['manual_reasons'], 'scale_comparisons': sc['comparisons'],
                                   'parsed': {'declared_chars': sp['parsed'].get('declared_chars', []), 'declared_pos': sp['parsed'].get('declared_pos', {}), 'exits': sp['parsed'].get('exits', [])}}}}


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description='硬规则 QC（单文件，无上下文时跳过覆盖/状态检查）')
    p.add_argument('paths', nargs='+')
    p.add_argument('--json', action='store_true')
    p.add_argument('--spatial-strict', action='store_true', help='v1.2 新提示词：缺少空间坐标/机位坐标声明即不合格')
    a = p.parse_args(argv)
    allok = True
    for path in a.paths:
        r = assess_prompt(Path(path).read_text(encoding='utf-8-sig'), {'spatial_strict': a.spatial_strict})
        allok &= r['pass']
        if a.json:
            print(json.dumps({path: r}, ensure_ascii=False, indent=2))
        else:
            print(f'[{"PASS" if r["pass"] else "FAIL"}] {path}')
            for e in r['errors']: print('  错误：' + e)
            for w in r['warnings']: print('  提醒：' + w)
            for k, v in r['checks'].items():
                if v.startswith('SKIPPED'): print(f'  跳过：{k} {v}')
                if v.startswith('MANUAL_REVIEW'): print(f'  需人工核对：{k} {v}')
    return 0 if allok else 1

if __name__ == '__main__':
    raise SystemExit(main())
