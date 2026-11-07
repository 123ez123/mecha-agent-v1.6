"""v1.5 全集级检查（SKILL_SUPPLEMENT v1.5 §L6/§L8/§L9，2026-10-20）。

纯函数：输入各段提示词文本、04 分段、06 连续性、05 状态；输出逐段错误/警告与全集警告。
  L6  道具/状态不更新：06 已松手/投出仍写“攥着”；抱走的箱子仍“放着”；光脚→鞋；时段词与 06 灯光矛盾；同一道具长度跨段跳变
  L8  镜头过密（警告）
  L9  全集机位单调、“有意越轴”滥用（警告）
"""
from __future__ import annotations
import re

from .spatial_qc import split_blocks, split_cuts, strip_quotes, name_map, NUM
from .free_combat import declared as free_combat_declared

STATIC_BLOCKS = ('当前参考素材', '场地布局', '首帧／场面调度')
HOLD_V = r'攥着|握着|抓着|抱着|拿着|捧着|举着|攥住|握住|抓住|拎着|提着|死死攥着|紧紧攥着'
RELEASE = r'松开|放开|扔|投进|投入|塞进|插进|丢|甩开|放下|交给|递给'
CARRY = r'(?:抱起|搬起|端起|提起|拎起|抱走|搬走|拿走|带走|收走)'
CONTAINER = r'[\u4e00-\u9fff]?(?:纸箱|箱子|书包|药箱|盒子|袋子|篮子|筐|桶)'
EVE = r'傍晚|黄昏|夕阳|晚霞|落日|夜晚|夜里|深夜|月光'
MORN = r'清晨|早晨|晨光|朝阳|晨曦|上午'
# 运镜：固定 = 只写“固定机位”且无推/拉/摇/移/跟/升降/环绕/手持
MOVE = re.compile(r'推进|推近|前推|急推|后拉|拉远|拉开|后退|后撤|横移|平移|左摇|右摇|上摇|下摇|摇镜|竖摇|甩镜|跟拍|跟随|跟着|环绕|绕行|升降|升起|上升|下降|降下|手持|斯坦尼康|变焦|推拉|ARC|ORBIT|WHIP|DOLLY|PAN|TILT', re.I)
# 阈值（§L9）：单段 15s 生成里，每镜需≥3–4s 才能建立构图并完成一个动作；平均镜长 < 3.75s 且 ≥4 镜视为过密
DENSE_MIN_CUTS, DENSE_AVG_S = 4, 3.75
# 全集固定镜头占比 > 80% 且无任何运镜的段 > 60% → 机位单调（常规剧集固定镜头约占 50–70%）
MONO_FIXED, MONO_SEG = 0.80, 0.60
AXIS_SEG_RATIO = 0.25


def _char(key):
    return key.split('::')[0]


def _noun(h):
    """持物描述 → 物体名（取末尾两字；“把X举过头顶”取 X；去掉“在手里/举过头顶”等方位尾巴）。"""
    h = h or ''
    m = re.search(r'把([\u4e00-\u9fff]{2,6}?)(?:举|放|抱|攥|捧|夹|扛|搂)', h)
    t = m.group(1) if m else re.sub(r'(?:举过头顶|举在头顶|在手里|在手心|在怀里|在拳头里|在胸前|在身后)$', '', re.sub(r'[^\u4e00-\u9fff]', '', h))
    return t[-2:] if len(t) >= 2 else None


def _aliases(states, who):
    al = {who}
    for sid, st in (states or {}).get('states', {}).items():
        if st.get('character') == who:
            al |= {a for a in st.get('aliases', []) if '(' not in a and '（' not in a}
    return sorted(al, key=len, reverse=True)


def _vague(h):
    return not h or bool(re.search(r'见|同上|首帧|本段|未定|不详', h))


def check_episode(seg_ids, segs, cont, texts, states):
    """返回 (per_err{id:[...]}, per_warn{id:[...]}, ep_warn[...])"""
    per_err = {i: [] for i in seg_ids}; per_warn = {i: [] for i in seg_ids}; ep_warn = []
    blocks = {i: split_blocks(texts[i])[1] for i in seg_ids}
    static = {i: strip_quotes('\n'.join(blocks[i].get(b, '') for b in STATIC_BLOCKS)) for i in seg_ids}
    # ---- L6a 06 已不再持有，静态区块仍写“攥着”
    held = {}      # who → {名词: (段号, 原持物描述)}：曾经持有过的东西
    allchars = {_char(k) for c_ in cont.values() for sd in ('start_state', 'end_state') for k in ((c_ or {}).get(sd) or {})}
    for i in seg_ids:
        cs = cont.get(i) or {}
        st = cs.get('start_state') or {}
        for key, v in st.items():
            who = _char(key); h = (v or {}).get('holding') or ''
            if _vague(h) or who not in held:
                continue
            als = '|'.join(map(re.escape, _aliases(states, who)))
            others = [o for o in allchars if o != who and o not in _aliases(states, who)]
            for n, (j, hh) in held[who].items():
                dyn = strip_quotes('\n'.join(v_ for b_, v_ in blocks[i].items() if b_ not in STATIC_BLOCKS))
                if re.search(rf'(?:{als})[^。；\n]{{0,12}}(?:一把|又|重新)?(?:抓住|握住|拿起|捡起|接住|提起|拎起|抱起|攥住|{HOLD_V})[^，。；\n]{{0,8}}{re.escape(n[-2:])}', dyn):
                    continue     # 本段动作里重新拿起/抓住：静态区块写的是本段内状态
                if n in h or n[-2:] in h or re.search(rf'(?:{HOLD_V}|手)[^，。；]{{0,6}}{re.escape(n[-1])}', h):
                    continue     # 06 本段仍持有（“左手提袋”≈“漏光的塑料袋”：中心词相同即视为仍持有）
                hit = None
                refl = [l for l in strip_quotes(blocks[i].get('当前参考素材', '')).split('\n') if re.match(rf'\s*(?:{als})\s*[（(：:]', l)]
                for sent in re.split(r'[。；\n]', static[i]) + refl:
                    own = sent in refl
                    m = re.search(rf'{"" if own else "(?:" + als + ")[^。；\\n]{0,48}?"}(?:{HOLD_V})[^，。；\n]{{0,10}}?{re.escape(n)}', sent)
                    if m and not own:
                        mid = m.group(0)
                        mo = re.match(rf'(?:{als})', mid)
                        if mo and re.search(r'(?:面朝|朝着|朝|看向|望向|对着|向|给|跟|和|与|把|被|让)$', sent[:m.start()]):
                            m = None    # “面朝阿呜转身”里阿呜是宾语
                        elif mo and all(re.search(rf'(?:{"|".join(map(re.escape, _aliases(states, o)))})', mid[mo.end():]) is None
                                      for o in others):
                            pass
                        else:
                            m = None    # 持物动词前最近的人物不是 who（“阿呜……；妈妈……左手提着袋”）
                    if m and not re.search(RELEASE, sent):
                        hit = m; break
                if hit:
                    per_err[i].append(f'[道具状态] 06 本段首帧 {who} 持物为「{h}」（S{j:03d} 时是「{hh}」，之后已松开/投出），'
                                      f'提示词静态区块仍写「{hit.group(0)[-30:]}」——公共句没有随状态更新')
                    break
        for side in ('start_state', 'end_state'):
            for key, v in (cs.get(side) or {}).items():
                h = (v or {}).get('holding')
                n = _noun(h) if h and not _vague(h) and not re.fullmatch(r'\s*(?:无|空手|没有|—|-)\s*', h) else None
                if n:
                    held.setdefault(_char(key), {})[n] = (i, h)
    # ---- L6b 被抱走/搬走的箱包：同一场景后续段场地布局仍“放着”；同段先“放着”后“已被搬走”
    removed = {}
    for i in seg_ids:
        sc = (segs.get(i) or {}).get('scene')
        lay = strip_quotes(blocks[i].get('场地布局', ''))
        pres = [m for m in re.finditer(rf'(?:放着|摆着|立着|堆着|搁着)(?:一只|一个|一张|一台|一堆|只|个)?[^，。；]{{0,14}}?({CONTAINER})', lay)]
        gone = re.search(rf'({CONTAINER})[^，。；]{{0,4}}(?:已经|已)?(?:被[^，。；]{{0,6}})?(?:搬走|抱走|拿走|带走|收走)', lay)
        if pres and gone and any(gone.group(1)[-2:] == p.group(1)[-2:] for p in pres):
            per_err[i].append(f'[道具状态] 场地布局先写「{pres[0].group(0)}」，后文又写「{gone.group(0)}」——同一区块前后矛盾（公共句未更新）')
        elif pres:
            for p in pres:
                n = p.group(1)[-2:]
                if (sc, n) in removed and not re.search(rf'(?:搬回|放回|抱回|拿回)[^，。；]{{0,6}}{n}', texts[i]):
                    j, what = removed[(sc, n)]
                    per_err[i].append(f'[道具状态] S{j:03d} 已写「{what}」（同一场景），本段场地布局仍写「{p.group(0)}」——道具已被拿走，公共句没有更新')
                    break
        body = strip_quotes('\n'.join(v for k, v in blocks[i].items() if k not in STATIC_BLOCKS))
        for m in re.finditer(rf'{CARRY}(?:了)?[^，。；]{{0,4}}?({CONTAINER})[^。；]{{0,24}}?(?:走|离开|出门|出画|拿出)', body):
            removed[(sc, m.group(1)[-2:])] = (i, m.group(0))
    # ---- L6c 光脚 → 鞋（相邻 3 段内未交代穿鞋）
    bare = {}
    for i in seg_ids:
        t = strip_quotes(texts[i])
        for who in {s.split('::')[0] for s in (segs.get(i) or {}).get('characters', [])}:
            als = '|'.join(map(re.escape, _aliases(states, who)))
            ref = strip_quotes(blocks[i].get('当前参考素材', ''))
            line = next((l for l in ref.split('\n') if re.match(rf'\s*(?:{als})', l)), '')
            if re.search(r'光脚|赤脚|光着脚|赤着脚', line):
                bare[who] = i
            elif who in bare and i - bare[who] <= 3 and re.search(r'鞋', line) and not re.search(r'光脚|赤脚', line):
                between = '\n'.join(strip_quotes(texts[j]) for j in seg_ids if bare[who] <= j <= i)
                if not re.search(r'穿(?:上|好)?[^，。；]{0,6}鞋|套上[^，。；]{0,6}鞋|蹬上|换上[^，。；]{0,6}鞋', between):
                    m = re.search(r'[^，。；]{0,10}鞋[^，。；]{0,4}', line)
                    per_err[i].append(f'[道具状态] {who} 在 S{bare[who]:03d} 还是光脚，本段参考素材却写「{m.group(0) if m else "鞋"}」，其间没有穿鞋的动作——服装状态跳变')
                del bare[who]
    # ---- L6d 时段词与 06 灯光矛盾
    for i in seg_ids:
        lt = (cont.get(i) or {}).get('lighting') or ''
        ev, mo = bool(re.search(EVE, lt)), bool(re.search(MORN, lt))
        if ev == mo:
            continue
        bad = MORN if ev else EVE
        t = strip_quotes(texts[i])
        m = re.search(rf'[^，。；\n]{{0,12}}(?:{bad})[^，。；\n]{{0,8}}', t)
        if m:
            per_err[i].append(f'[时段矛盾] 06 本段灯光为{"傍晚/夕阳" if ev else "早晨/上午"}（「{lt[:20]}」），提示词却写「{m.group(0).strip()}」——共用场地句没有按时段更新')
    # ---- L6e 同一道具长度跨段跳变（相邻段比值 1.1–2 之间；>2 视为不同形态的同名道具）
    prev = {}
    for i in seg_ids:
        t = strip_quotes(texts[i]); found = {}
        for m in re.finditer(rf'(?:约\s*{NUM}\s*(m|cm|米)\s*长的[^，。；]{{0,6}}?((?:金色|火焰|能量|光之|巨)?[\u4e00-\u9fff]{{0,3}}(?:大剑|长剑|巨剑|剑|长枪|长矛|锤)))|'
                             rf'(((?:金色|火焰|能量|光之|巨)?[\u4e00-\u9fff]{{0,3}}(?:大剑|长剑|巨剑|长枪|长矛))[^，。；\d]{{0,4}}?(?:长|长度|剑长)\s*约?\s*{NUM}\s*(m|cm|米))', t):
            v = float(m.group(1) or m.group(6)); u = m.group(2) or m.group(7)
            nm = (m.group(3) or m.group(5))[-2:]
            found.setdefault(nm, v / 100 if u == 'cm' else v)
        for nm, v in found.items():
            if nm in prev:
                j, pv = prev[nm]     # 首次出现的长度 = 锁定值
                r = max(v, pv) / min(v, pv)
                if 1.1 < r <= 2.0:
                    per_err[i].append(f'[道具尺寸] 「{nm}」在 S{j:03d} 首次写作约 {pv:g}m，本段写约 {v:g}m（相差 {abs(v - pv) / pv:.0%}）——同一道具长度跨段跳变')
                elif r > 2.0:
                    prev[nm] = (i, v)     # 相差一倍以上：换了形态的同名道具（如 0.9m 光之剑 → 9m 巨剑），重新锁定
            else:
                prev[nm] = (i, v)
    # ---- L8 段内镜头过密（警告）；L9 机位单调、有意越轴滥用（全集警告）
    fixed = total = still = axis_seg = 0
    planned_ids = [i for i in seg_ids if not free_combat_declared(texts[i])]
    for i in planned_ids:
        cam = blocks[i].get('摄影机', '')
        cuts = split_cuts(cam) if cam else {}
        n = len(cuts) if cuts else 1
        sec = float((segs.get(i) or {}).get('seconds') or 0)
        trans = len((cont.get(i) or {}).get('transitions') or [])
        if n >= DENSE_MIN_CUTS and sec and sec / n < DENSE_AVG_S:
            per_warn[i].append(f'[镜头过密] {sec:g} 秒 {n} 个镜头（平均 {sec / n:.1f} 秒/镜，低于 {DENSE_AVG_S} 秒）'
                               f'{"，且含 %d 次形态变化" % trans if trans else ""}——每镜难以建立构图并完成动作，模型易在切点跳状态；建议合并镜头或拆段')
        mv = 0
        for c in (cuts.values() if cuts else [cam]):
            total += 1
            if MOVE.search(re.sub(r'(?:不|无|没有)(?:推进|横移|摇|跟|升降|运镜)', '', c)):
                mv += 1
            else:
                fixed += 1
        if not mv:
            still += 1
        if re.search(r'有意越轴', texts[i]):
            axis_seg += 1
    N = len(planned_ids) or 1
    if total and fixed / total > MONO_FIXED and still / N > MONO_SEG:
        ep_warn.append(f'[机位单调] 全集 {total} 个镜头中固定机位 {fixed} 个（{fixed / total:.0%}，阈值 {MONO_FIXED:.0%}），{still}/{N} 段（{still / N:.0%}，阈值 {MONO_SEG:.0%}）'
                       '没有任何运镜——镜头语言单调；动作/情绪高点请逐镜设计推、移、跟、升降或手持')
    if axis_seg / N > AXIS_SEG_RATIO:
        ep_warn.append(f'[越轴频繁] {axis_seg}/{N} 段（{axis_seg / N:.0%}，阈值 {AXIS_SEG_RATIO:.0%}）写了“有意越轴”——越轴应是少数有动机的设计；'
                       '频繁越轴说明机位没有按轴线规划，请先按 180° 规则排机位')
    return per_err, per_warn, ep_warn
