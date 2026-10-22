"""v1.5 几何补漏（SKILL_SUPPLEMENT v1.5 §L，2026-10-20）。由 spatial_view.ViewChecker.check_cut 在每个 CUT 末尾调用。

  L1 机位入体 / 贴得太近（按形态体积与占地半径；最小距离按景别）
  L2 机位在背后却锁定脸/表情/胸前元素
  L3 作者手写的“从画面X侧伸进/入画/出画”与几何
  L4 部位竖向（剑尖/拳头/价签/迷你头部/被提起的人）、“在机位背后/身体在画外/头部出画”与几何
  L6 前景人物/巨物完全挡住锁焦主体
  L9 越轴说明句：双方须在同一空间且至少一方入画
坐标约定同 spatial_qc：x=东、y=北、z=离地；方位角从北顺时针。
"""
from __future__ import annotations
import math, re

from .spatial_qc import unit, bearing, adiff, dname, sub, add, mul, dot, norm2, NUM, strip_quotes, _fmt

D2R = math.pi / 180
SHOT_RX = re.compile(r'(?<![A-Z])(ECU|BCU|CU|MCU|MS|MWS|WS|FS|LS|ELS|EWS)(?![A-Z])|(大特写|特写|近景|中近景|中景|全景|远景|大远景|微距)')
# 景别 → 机位到人体表面的最小距离（m）。特写可以贴近，但不能进入身体；全景/中景机位贴在人身上必然被其身体挡住或穿模
MIN_GAP = {'ECU': 0.0, 'BCU': 0.0, '大特写': 0.0, '微距': 0.0, 'CU': 0.05, '特写': 0.05, 'MCU': 0.15, '近景': 0.15, '中近景': 0.15,
           'MS': 0.25, '中景': 0.25, 'MWS': 0.3, 'WS': 0.3, 'FS': 0.3, 'LS': 0.3, 'ELS': 0.3, 'EWS': 0.3, '全景': 0.3, '远景': 0.3, '大远景': 0.3}
SUBJECTIVE = r'主观|视角|视点|视线位置|眼睛位置|POV|第一人称|眼中|眼里看|透过.{0,4}眼'
INTERIOR = r'驾驶空间|驾驶舱|舱内|体内|肚子里|肚子内|玻璃肚子|机腹内|内景'
FACE_PART = r'脸(?!颊)|面部|面孔|表情|双眼|眼睛|眼神|眼珠|眼镜|目光|嘴角|嘴唇|嘴巴|嘴|微笑|笑容|额头|额角|前额|鼻子|面罩|目镜|眉毛|眉头|胸口|胸前|胸甲|胸膛|图腾|晶体|价签'
EXPR = r'微笑|咧嘴|笑着|笑起来|露出笑|瞪眼|瞪大眼|眨眼|皱眉|撇嘴|噘嘴|咬着嘴唇|咬嘴唇|眼神|表情|眼珠|嘴角|翘起|眯眼|眯起眼|挤眉|哭|流泪|眼眶'
TURN = r'回头|转头|扭头|转身|回身|侧过|转过脸|转过来|看向镜头|望向镜头|朝镜头|对着镜头|镜子|镜中|倒影|屏幕里|屏幕上|主屏|画中画'
ENTER = r'伸进来|伸进|伸入|探进|探入|入画|进入画面|进画|闯入|冲入|冲进画面|钻进画面|滑入|飞入|递进来|递入'
EXIT_MV = r'跃出|冲出|跑出|飞出|走出|退出|滑出|跳出|弹出'
WEAPON = r'光之剑|火焰大剑|能量大剑|大剑|长剑|巨剑|剑|长刀|大刀|长枪|长矛|锤'


def shot_of(ct):
    head = re.match(r'\s*(?:CUT\s*\d+|唯一连续镜头)\s*[：:]\s*([^，,。；\n]+)', ct)
    m = SHOT_RX.search(head.group(1) if head else ct[:16])
    return (m.group(1) or m.group(2)) if m else None


def _owner_alias(vc, who):
    return sorted({a for a, cn in vc.names.map.items() if cn == who} | {who}, key=len, reverse=True)


def _alt(xs):
    return '|'.join(map(re.escape, sorted(xs, key=len, reverse=True)))


def body_shape(vc, E):
    """返回 ('cyl', r, zlo, zhi) 或 ('ell', a, b, zlo, zhi)。"""
    H = E.H or 1.4
    if E.prop:
        return None
    if E.kind == 'quad':
        L = E.L or H * 1.8
        return ('ell', 0.5 * L, 0.25 * H, E.z0 + 0.45 * H, E.z0 + 1.35 * H)
    if H >= 3:
        st = vc.state_of(E.name) or {}
        ps = st.get('provisional_size', {})
        if 'body_width_m' in ps:
            r = float(ps['body_width_m']) / 2
        elif 'standing_height_m' in ps:
            r = 0.2 * H       # 非人形怪物（站高）：抓娃娃机式机身宽≈0.4×站高
        else:
            r = 0.16 * H      # 人形机甲：躯干/双腿占地半径
        return ('cyl', r, E.z0, E.z0 + H)
    # 人体占地半径（肩宽一半+手臂）≈0.3m，迷你角色 0.12m；竖向只取躯干到头顶 [0.3H, H+0.1]（贴地/腿间低机位不算入体）
    r = 0.3 if H >= 1.0 else 0.12
    return ('cyl', r, E.z0 + 0.3 * H, E.z0 + H + 0.1)


def inside_depth(shape, E, cam, camz):
    """机位相对体积的“归一化深度”：<1 在体内；返回 (d_norm, 表面距离m)。"""
    rel = sub(cam, E.pos)
    if shape[0] == 'ell':
        _, a, b, zlo, zhi = shape
        if E.face is None:
            return None
        f = unit(E.face); r_ = unit(E.face + 90)
        u, v = dot(rel, f), dot(rel, r_)
        dn = math.sqrt((u / a) ** 2 + (v / b) ** 2)
        if not (zlo <= camz <= zhi):
            return None
        return dn, None
    _, r, zlo, zhi = shape
    if not (zlo <= camz <= zhi):
        return None
    d = norm2(rel)
    return d / r, d - r


def check_body(vc, k, ct, cam, camz, ents, pos, err, flagged):
    """L1 机位入体 / 贴得太近。"""
    if cam is None or camz is None:
        return
    shot = shot_of(ct)
    gap = MIN_GAP.get(shot or '', 0.25)
    ots = set()
    for m in re.finditer(rf'(?:越过|过|从)\s*({vc.names.alt})[^，。；]{{0,4}}?(?:的)?(?:左|右)?(?:肩|肩头|肩膀|身后|背后|头顶)', ct) if vc.names.alt else []:
        ots.add(vc.names.map[m.group(1)])
    if re.search(r'OTS|过肩', ct) and vc.names.alt:    # “OTS…机位位于大彪左后方约0.3m”“前景妈妈左耳虚化”
        for m in re.finditer(rf'({vc.names.alt})(?:的)?(?:左|右)?(?:后方|身后|背后|肩后|肩头|肩膀)|前景\s*({vc.names.alt})', ct):
            ots.add(vc.names.map[m.group(1) or m.group(2)])
    # 家具类场景物（有坐标与宽、高）：机位落在家具占地内且低于家具高度 → 机位在家具里
    for nm, E in vc.props.items():
        if E.implicit or not E.W or not re.search(r'衣柜|书桌|书柜|鞋柜|柜|桌|床|沙发|茶几|货架|架子|椅|凳|箱', nm) or re.search(r'窗|门|墙|屏|帘|画', nm):
            continue
        r = min(E.W / 2, 0.4) * 0.9
        top = E.H if E.H is not None else 0.8
        d = norm2(sub(cam, E.pos))
        if d < r and camz < top and (nm, 'bodyf' + str(k)) not in flagged:
            flagged.add((nm, 'bodyf' + str(k)))
            err('机位入体', k, f'机位{_fmt(cam)}（高{camz:g}m）距场景物「{nm}」中心仅 {d:.2f}m，低于其高度 {top:g}m——机位在家具内部；请把机位移到家具外')
    for who, p in pos.items():
        E = ents.get(who)
        if E is None or E.prop:
            continue
        co = [o for o in pos if o != who and norm2(sub(p, pos[o])) < 0.15]
        if any(ents.get(o) is not None and (ents[o].H or 0) > (E.H or 0) for o in co):
            continue    # 与更大的角色同点（趴在肩上/被抱着/关在玻璃肚子里）：位置是载体的代称，随载体
        if E.giant and co and re.search(r'驾驶空间|驾驶舱', vc.decl or ''):
            continue    # 驾驶空间就在巨物体内：坐标原点是驾驶空间，机位在舱内
        if vc.form_unsure(who):
            continue
        if E.giant and re.search(r'机位(?:位于|在|架在)[^，。；]{0,12}(?:顶盖|头顶|机顶|顶部|肩|背)[^，。；]{0,2}(?:上方|之上|上面)', ct):
            continue    # 明写机位在巨物某部位“上方”：模型里该部位顶面高度不可知，按作者放在表面外处理
        shape = body_shape(vc, E)
        if shape is None:
            continue
        r = inside_depth(shape, E, cam, camz)
        if r is None:
            continue
        dn, surf = r
        torso = 0.2 if (E.H or 1.4) >= 1.0 else 0.08
        if shape[0] == 'cyl' and not E.giant and (shot in ('ECU', 'BCU', '大特写', '微距', 'CU', '特写', 'MCU', '近景', '中近景') or who in ots):
            dn = dn * shape[1] / torso      # 特写/近景/过肩前景：只要求不进入躯干（半厚 0.2m）；中景及更宽按占地半径 0.3m
        if shape[0] == 'cyl' and not E.giant:
            surf = norm2(sub(cam, E.pos)) - torso
        key = (who, 'body' + str(k))
        if key in flagged:
            continue
        als = _alt(_owner_alias(vc, who))
        subj = re.search(rf'(?:{als})[^，。；]{{0,6}}(?:{SUBJECTIVE})|(?:{SUBJECTIVE})[^，。；]{{0,4}}(?:{als})', ct)
        if E.giant and re.search(INTERIOR, ct):
            continue
        dist = norm2(sub(cam, p))
        if dn < 1.0:
            if subj:
                continue
            flagged.add(key)
            size = f'{"肩高" if E.kind == "quad" else "身高"}{E.H:g}m'
            err('机位入体', k, f'机位{_fmt(cam)}（高{camz:g}m）距 {who} 中心仅 {dist:.2f}m，落在其身体体积内（{size}，'
                            f'{"体长%gm 椭圆" % (E.L or 0) if shape[0] == "ell" else "占地半径约%.2fm" % shape[1]}）——摄影机穿模；'
                            '请把机位移到身体之外，或明写“X主观视角/从X眼中看出去”')
            continue
        if E.giant or surf is None or who in ots or subj:
            continue
        a, fw, _ = vc._V0.ang(p) if getattr(vc, '_V0', None) else (0, 1, 0)
        if fw <= 0.05:
            continue
        if surf < gap:
            flagged.add(key)
            err('机位入体', k, f'机位距 {who} 中心 {dist:.2f}m（离身体表面约 {max(surf, 0):.2f}m），{shot or "未标景别"}镜头最少要离开 {gap:.2f}m——'
                            f'{who} 的身体会糊满/挡住镜头；若是过肩镜请写明“越过{who}肩头”，主观镜请写明“{who}主观视角”')


def _face_ok_clause(cl):
    return bool(re.search(TURN, cl))


def check_back(vc, k, ct, cam, pos, face, end_pos, end_face, err, flagged, src=''):
    """L2 机位在人物背后/侧后，却锁定脸、表情、胸前元素。夹角=人物朝向与“人物→机位”方向之差；>105° 视为看不到正面。"""
    if cam is None or not vc.names.alt:
        return
    alt = vc.names.alt
    hits = []
    for fm in re.finditer(r'焦点(?:锁定|对准|落在|在|跟随|保持在)?\s*(?:于)?\s*([^。；\n]{0,30})', ct):
        frag = fm.group(1)
        if re.search(r'从|转移|移到|转到|切到|→', frag):
            continue
        for m in re.finditer(rf'({alt})(?:的)?(?:[^，。；、和与及在他她它]{{0,4}}?)({FACE_PART})', frag):
            hits.append((vc.names.map[m.group(1)], m.group(2), '焦点' + frag[:24], False))
    for sent in re.split(r'[。；\n]', ct + '\n' + src):
        if re.search(r'前景[^，。；]{0,10}虚|虚化[^，。；]{0,4}前景', sent):
            continue     # 过肩前景的虚化人物：不要求看到正面
        for m in re.finditer(rf'({alt})(?:的)?[^，。；在他她它]{{0,6}}?(胸口|胸前|胸甲|图腾|晶体|价签|额头|面罩|双眼|眼睛)[^，。；]{{0,8}}?(?:亮起|一闪|闪着|闪光|发光|可见|看到|看见|露出|映出)', sent):
            end = bool(re.search(r'结束|最终|落幅|最后', sent[:m.start()]))
            hits.append((vc.names.map[m.group(1)], m.group(2), sent.strip()[:30], end))
        if re.search(r'焦点', sent):
            continue
        for m in re.finditer(rf'({alt})[^，。；]{{0,6}}?({EXPR})', sent):
            end = bool(re.search(r'结束|最终|落幅|最后', sent[:m.start()]))
            hits.append((vc.names.map[m.group(1)], m.group(2), sent.strip()[:30], end))
    seen = set()
    for who, part, txt, end in hits:
        P, F = (end_pos, end_face) if end else (pos, face)
        if who not in P or who not in F or (who, part) in seen:
            continue
        seen.add((who, part))
        if re.search(TURN, txt) or re.search(rf'(?:{_alt(_owner_alias(vc, who))})[^。；]{{0,10}}(?:{TURN})', ct):
            continue
        d = sub(cam, P[who])
        if norm2(d) < 0.05:
            continue
        th = adiff(F[who], bearing(d))
        key = (who, 'back' + str(k))
        if th > 105 and key not in flagged:
            flagged.add(key)
            err('背面锁脸', k, f'{who} 面朝{dname(F[who])}，机位在其{dname(bearing(d))}方，与其朝向夹角 {th:.0f}°（>105°，看到的是后脑/背面），'
                             f'却要求可见「{part}」：「{txt}」——正面元素拍不到；请把机位移到其前方 ±100° 内，或写明回头/转身')


def check_entry(vc, k, ct, V, pos, err, flagged):
    """L3 “X的手从画面右侧伸进来 / 从画面左侧入画” 与 X 的坐标（X 在画外时只能从其所在一侧入画）。"""
    if V is None or not vc.names.alt:
        return
    alt = vc.names.alt
    for sent in re.split(r'[。；\n]', ct):
        for m in re.finditer(rf'从画面(?:的)?(左|右)(?:侧|边|方|边缘|下方|上方|下角|上角)?(?:[^，。；]{{0,4}}?)(?:{ENTER})', sent):
            pre = sent[:m.start()]
            ns = [(mm.start(), vc.names.map[mm.group(0)]) for mm in re.finditer(alt, pre)]
            if not ns:
                continue
            who = ns[-1][1]
            if who not in pos:
                continue
            p = pos[who]
            a, fw, dist = V.ang(p)
            lat = dot(sub(p, V.cam), V.rv)
            x = V.x(p)
            if abs(x) <= 1.0 and fw > 0.05:
                continue    # 本人在画内：手可从任意方向伸入
            if abs(lat) < 0.25:
                continue
            exp = '右' if lat > 0 else '左'
            key = (who, 'enter' + str(k))
            if exp != m.group(1) and key not in flagged:
                flagged.add(key)
                err('入画方向', k, f'按坐标 {who} 在镜头{"右" if lat > 0 else "左"}侧画外（偏角{a:+.0f}°，x≈{x:+.2f}），'
                                 f'其手/身体只能从画面{exp}侧进入，文中却写「{m.group(0)}」')
        for m in re.finditer(rf'({alt})[^，。；]{{0,16}}?(?:{EXIT_MV})画面(?:的)?(左|右)(?:侧|边|方)?|({alt})[^，。；]{{0,16}}?从画面(左|右)(?:侧|边)?出画', sent):
            who = vc.names.map[m.group(1) or m.group(3)]
            side = m.group(2) or m.group(4)
            tm = re.search(rf'(?:跳向|冲向|扑向|飞向|跑向|奔向|跃向|朝)\s*({alt})', sent)
            if not tm or who not in pos or vc.names.map[tm.group(1)] not in pos:
                continue
            tgt = pos[vc.names.map[tm.group(1)]]
            dv = sub(tgt, pos[who])
            if norm2(dv) < 0.5:
                continue
            u = unit(bearing(dv))
            lat, fwd = dot(u, V.rv), dot(u, V.fv)
            key = (who, 'exit' + str(k))
            if key in flagged:
                continue
            if abs(lat) >= 0.35 and ('右' if lat > 0 else '左') != side:
                flagged.add(key)
                err('入画方向', k, f'{who} 冲向 {tm.group(1)}（方向{dname(bearing(dv))}），镜头朝{dname(V.lens)} 时这是向画面{"右" if lat > 0 else "左"}运动，文中却写「{m.group(0)[-12:]}」')
            elif abs(lat) < 0.3 and fwd < -0.85 and dot(sub(tgt, V.cam), V.fv) < 0:
                flagged.add(key)
                err('入画方向', k, f'{who} 冲向 {tm.group(1)}（方向{dname(bearing(dv))}），几乎正对镜头运动、目标在机位身后，不会从画面{side}侧出画：「{m.group(0)[-12:]}」')


def weapon_len(vc, who):
    t = strip_quotes(vc.text)
    als = _alt(_owner_alias(vc, who))
    best = None
    for m in re.finditer(rf'(?:约\s*{NUM}\s*(m|cm|米)\s*长的[^，。；]{{0,6}}?({WEAPON}))|(?:({WEAPON})[^，。；\d]{{0,4}}?(?:长|长度)\s*约?\s*{NUM}\s*(m|cm|米))', t):
        v = float(m.group(1) or m.group(5)); u = m.group(2) or m.group(6)
        v = v / 100 if u == 'cm' else v
        ctx = t[max(0, m.start() - 40):m.end()]
        if re.search(als, ctx) or best is None:
            best = v
    return best


def raised_top(vc, E, sent):
    """举起武器时的最高点：有剑长 → 身高 + 0.85×剑长（剑竖直举过头顶），否则 1.2×身高。"""
    H = E.H or 1.4
    Ls = weapon_len(vc, E.name) if re.search(WEAPON, sent) else None
    return E.z0 + max(1.2 * H, H + 0.85 * Ls) if Ls else E.z0 + 1.2 * H, Ls


def check_vertical_v15(vc, k, ct, src, V0, V1, ents0, ents1, camz, err, flagged):
    """L4 竖向：举起的武器“完整入画”、只拍到某部位、迷你角色头部、被提起的人；“头部出画”却在画内。"""
    if V0 is None or V0.v is None or camz is None or not vc.names.alt:
        return
    alt = vc.names.alt
    shot = shot_of(ct)
    for sent in re.split(r'[。；\n]', src):
        end = bool(re.search(r'结束|最终|落幅', sent))
        V = V1 if end else V0
        ents = ents1 if end else ents0
        if V is None or V.v is None:
            continue
        lo_w, hi_w = V.tilt - V.v / 2, V.tilt + V.v / 2
        # a) 举起的武器 + “完整在画内/完整入画/剑尖也在画内”
        if re.search(r'(?:高举|举过头顶|举起|举向|高高举起|上举)', sent) and re.search(WEAPON, sent) and \
                re.search(r'完整(?:地)?(?:在|入|出现在)?画|完整在画面|都在画(?:面|内)|剑尖(?:也)?在画|从[^，。；]{0,8}剑尖到', sent) and not re.search(r'出画|画外|切', sent):
            ns = [vc.names.map[m.group(1)] for m in re.finditer(f'({alt})', sent)]
            for who in dict.fromkeys(ns):
                E = ents.get(who)
                if E is None or E.prop:
                    continue
                top, Ls = raised_top(vc, E, sent)
                el = V.elev((E.pos[0], E.pos[1], top))
                key = (who, 'raisedfull' + str(k))
                if el > hi_w + 2.5 and key not in flagged:
                    flagged.add(key)
                    err('上下视野', k, f'{who} 举起的武器最高点约 {top:.1f}m（{"剑长%gm，按身高+0.85×剑长" % Ls if Ls else "按1.2×身高"}），'
                                     f'仰角约{el:+.0f}°，超出竖向窗口上沿{hi_w:+.0f}°（机位高{V.z:g}m、{"仰" if V.tilt >= 0 else "俯"}{abs(V.tilt):.0f}°、竖向视场{V.v:.0f}°），'
                                     f'文中却写「{sent.strip()[:40]}」')
        # b) 只拍到/拍到 部位（含拳头、价签、前腿）：部位在竖向窗口之外 → 矛盾
        mm = re.search(r'(?:只拍到|只拍|仅拍到|只露出|画面里只有|只拍下)([^，。；]{0,30})', sent)
        if mm:
            owner = None
            ns = [vc.names.map[m.group(1)] for m in re.finditer(f'({alt})', sent)]
            gi = [n for n in dict.fromkeys(ns) if ents.get(n) is not None and ents[n].giant]
            if len(gi) == 1:
                owner = gi[0]
            elif not ns and getattr(vc, '_gi_one', None):
                owner = vc._gi_one
            E = ents.get(owner) if owner and not vc.form_unsure(owner) else None
            if E is not None and E.kind == 'quad' and re.search(r'低头|垂头|俯身|趴|卧|伏', sent):
                E = None     # 四足低头/趴卧：头部高度未建模
            ps = (vc.state_of(owner) or {}).get('provisional_size', {}) if owner else {}
            if E is not None and not E.prop and (E.kind == 'quad' or 'height_m' in ps):   # 非人形怪物（站高）部位分布未建模
                H = E.H or 1.4
                parts = []
                for pm in re.finditer(r'拳头|拳|胸口价签|胸口|胸前|价签|前腿|腿部|腿|脚|头部|头|肩', mm.group(1)):
                    w = pm.group(0)
                    if re.match(r'(?:部|顶)?(?:出画|在画外|在画面外|切出)', mm.group(1)[pm.end():]) or re.search(r'头顶的|顶的', mm.group(1)[pm.start():pm.end() + 2]):
                        continue
                    if E.kind == 'quad':
                        pt = E.points('胸' if w in ('胸口价签', '胸口', '胸前', '价签') else ('头' if w in ('头部', '头') else ('脚' if w in ('前腿', '腿部', '腿', '脚') else '肩')))[0]
                        if w in ('前腿', '腿部', '腿'):
                            pt = (pt[0], pt[1], E.z0 + 0.3 * H)
                    else:
                        z = {'拳头': 0.45, '拳': 0.45, '胸口价签': 0.72, '胸口': 0.72, '胸前': 0.72, '价签': 0.72, '前腿': 0.25, '腿部': 0.25, '腿': 0.25,
                             '脚': 0.03, '头部': 0.93, '头': 0.93, '肩': 0.82}[w]
                        if w in ('拳头', '拳') and re.search(r'举|扬|高', mm.group(1)):
                            z = 1.15
                        pt = (E.pos[0], E.pos[1], E.z0 + z * H)
                    parts.append((w, pt))
                for w, pt in parts:
                    el = V.elev(pt)
                    key = (owner, 'only' + w + str(k))
                    if (el > hi_w + 5 or el < lo_w - 5) and key not in flagged:
                        flagged.add(key)
                        err('上下视野', k, f'{owner}{w}（按体型模型离地约{pt[2]:.1f}m）仰角约{el:+.0f}°，在竖向窗口 {lo_w:+.0f}°…{hi_w:+.0f}°之外'
                                         f'（机位高{V.z:g}m，{"仰" if V.tilt >= 0 else "俯"}{abs(V.tilt):.0f}°），文中却写「{mm.group(0)[:30]}」')
        # c) 迷你/小型角色（<0.6m）坐在地上时，其头部/全身写在画面某处 → 竖向核
        for m in re.finditer(rf'({alt})(?:的)?(头部|头|脸|全身|身体)?[^，。；]{{0,4}}?(?:在|位于|居|占)\s*画面', sent):
            who = vc.names.map[m.group(1)]
            E = ents.get(who)
            if E is None or E.prop or (E.H or 1.4) >= 0.6:
                continue
            if not re.search(rf'(?:{_alt(_owner_alias(vc, who))})[^。；]{{0,16}}(?:坐在地板|坐在地上|在地板上|在地上|趴在地上|站在地上|地板上)', strip_quotes(vc.text)):
                continue
            if re.search(r'肩|手心|手里|怀里|掌心|桌上|床上|架上|举', sent):
                continue
            part = m.group(2) or '头'
            z = E.z0 + (E.H or 0.25) * (0.85 if part in ('头部', '头', '脸') else 0.5)
            el = V.elev((E.pos[0], E.pos[1], z))
            key = (who, 'mini' + str(k))
            # 坐标精度约 ±0.3m：近距离俯仰角对水平距离很敏感，取 ±0.3m 内最有利的仰角再判
            dh = V.ang(E.pos)[2]
            els = [math.degrees(math.atan2(z - V.z, max(dh + dd, 0.05))) for dd in (-0.3, 0.0, 0.3)]
            if all(e < lo_w - 5 or e > hi_w + 5 for e in els) and key not in flagged:
                flagged.add(key)
                err('上下视野', k, f'{who}（约{(E.H or 0.25) * 100:.0f}cm，坐在地上）{part}离地约{z:.2f}m，距机位{V.ang(E.pos)[2]:.2f}m，俯仰角约{el:+.0f}°，'
                                 f'在竖向窗口 {lo_w:+.0f}°…{hi_w:+.0f}°之外（机位高{V.z:g}m），文中却写「{m.group(0)[:30]}」')
        # d) 被提起/悬空的人（离地 Nm）写在画面某处 → 其身体中心须在竖向窗口内
        for m in re.finditer(rf'((?:{alt})(?:[和与、及](?:{alt}))*|两人|他们|两个孩子)[^，。；]{{0,12}}?(?:被拎到|被提到|被举到|悬在|吊在|拎到)\s*画面(?:的)?(上部|上方|中央|下方|上半)', sent):
            hz = re.search(rf'(?:悬在|吊在|离地|提到|拎到|举到)\s*约?\s*{NUM}\s*m\s*(?:高|半空|空中)?', sent)
            if not hz:
                continue
            z = float(hz.group(1))
            ns = [vc.names.map[x] for x in re.findall(alt, m.group(1))] or [n for n, e in ents.items() if not e.prop and not e.giant][:2]
            for who in ns:
                E = ents.get(who)
                if E is None or E.giant or E.prop:
                    continue
                el = V.elev((E.pos[0], E.pos[1], z + 0.5 * (E.H or 1.4)))
                key = (who, 'lift' + str(k))
                if (el > hi_w + 2.5 or el < lo_w - 2.5) and key not in flagged:
                    flagged.add(key)
                    err('上下视野', k, f'{who} 被提到约{z:g}m 高，身体中心仰角约{el:+.0f}°，超出竖向窗口 {lo_w:+.0f}°…{hi_w:+.0f}°（机位高{V.z:g}m），'
                                     f'文中却写「{m.group(0)[:30]}」')
    # e) 写“X头部出画/切头”，按几何巨物头顶却明显在画内 → 矛盾
    for m in re.finditer(rf'({alt})(?:的)?(?:头部|头顶|头)(?:出画|在画面?外|被画框切)', src):
        who = vc.names.map[m.group(1)]
        E = ents0.get(who)
        if E is None or not E.giant or E.prop or vc._form_ambiguous(who, m.group(0)):
            continue
        top = E.z0 + (E.H or 2) * (1.15 if E.kind == 'quad' else 1.0)
        a, fw, dist = V0.ang(E.pos)
        el = V0.elev((E.pos[0], E.pos[1], top))
        hi_w = V0.tilt + V0.v / 2
        key = (who, 'headcutclaim' + str(k))
        if fw > 0.3 and abs(V0.x(E.pos)) < 1.0 and el < hi_w - 3 and key not in flagged:
            flagged.add(key)
            err('画外矛盾', k, f'{who}（{"肩高" if E.kind == "quad" else "身高"}{E.H:g}m）距机位{dist:.1f}m，头顶仰角约{el:+.0f}°，在竖向窗口上沿{hi_w:+.0f}°以内——'
                             f'头部在画内，文中却写「{m.group(0)}」')


def check_outclaim_v15(vc, k, ct, src, V0, ents0, pos, camz, err, flagged):
    """L4 “本镜在机位背后看不见 / X的身体在画面外”与几何。"""
    if V0 is None or not vc.names.alt:
        return
    alias = vc._alias()
    alt = _alt(alias)
    for sent in re.split(r'[。；\n]', src):
        for m in re.finditer(rf'((?:{alt})(?:\s*(?:与|和|及|、)\s*(?:{alt}))*)(?:(?:的身体|身体|整体)?\s*(?:本镜|也|同样|都|均|仍)?|[^。；]{{0,16}}?[，,]\s*本镜)\s*(?:在|位于)(?:机位|镜头|摄影机)(?:的)?(?:背后|身后|后方|后面)', sent):
            if re.search(r'走|跑|退|移|飞|冲|结束|最终|落幅', sent[m.start():m.end()]):
                continue
            for nm in dict.fromkeys(re.findall(alt, m.group(1))):
                who = alias[nm]
                E = ents0.get(who)
                if E is None or who not in pos and not E.prop or (E.prop and E.implicit):
                    continue
                a, fw, dist = V0.ang(E.pos)
                key = (who, 'behindclaim' + str(k))
                if fw > 0.5 and abs(V0.x(E.pos)) < 0.9 and key not in flagged:
                    vis = True
                    if V0.v is not None and camz is not None:
                        top = E.z0 + (E.H or 1.4) * (1.35 if E.kind == 'quad' else 1.0)
                        e0, e1 = V0.elev((E.pos[0], E.pos[1], E.z0)), V0.elev((E.pos[0], E.pos[1], top))
                        vis = e1 > V0.tilt - V0.v / 2 + 2 and e0 < V0.tilt + V0.v / 2 - 2
                    if vis:
                        flagged.add(key)
                        err('画外矛盾', k, f'按坐标 {who} 在机位前方、镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（x≈{V0.x(E.pos):+.2f}，距{dist:.1f}m），在画内；'
                                         f'文中却写「{m.group(0)[:30]}」')
        # 巨物“身体在画面外/不入画”，按体量其腿或身体的一部分在画内
        for m in re.finditer(rf'({alt})(?:的)?(?:身体|身子|整体|本体|机身)\s*(?:都|均|仍)?\s*(?:在画面外|在画外|不入画|在画面之外)', sent):
            who = alias[m.group(1)]
            E = ents0.get(who)
            if E is None or E.prop or not E.giant or V0.v is None or camz is None:
                continue
            a, fw, dist = V0.ang(E.pos)
            if fw < 0.5 or abs(V0.x(E.pos)) > 0.9:
                continue
            top = E.z0 + (E.H or 2) * (1.35 if E.kind == 'quad' else 1.0)
            e0, e1 = V0.elev((E.pos[0], E.pos[1], E.z0)), V0.elev((E.pos[0], E.pos[1], top))
            lo_w, hi_w = V0.tilt - V0.v / 2, V0.tilt + V0.v / 2
            ov = min(e1, hi_w) - max(e0, lo_w)
            key = (who, 'bodyout' + str(k))
            if ov > 0.25 * V0.v and key not in flagged:
                flagged.add(key)
                err('画外矛盾', k, f'{who}（{E.H:g}m）在镜头轴线附近（x≈{V0.x(E.pos):+.2f}），竖向范围 {e0:+.0f}°…{e1:+.0f}° 与竖向窗口 {lo_w:+.0f}°…{hi_w:+.0f}° '
                                 f'重叠约{ov:.0f}°——身体有相当一部分在画内，文中却写「{m.group(0)}」')


def _hw(E):
    """遮挡用的“实心”半宽：人物取躯干半宽 0.13H（不含手臂），巨物 0.16H，四足 0.25×肩高。"""
    if E.prop:
        return (E.W or 0.4) / 2
    if E.kind == 'quad':
        return 0.25 * (E.H or 2)
    return (0.16 if (E.H or 1.4) >= 3 else 0.13) * (E.H or 1.4)


def check_occlusion(vc, k, ct, src, V, ents, pos, camz, err, flagged):
    """L6 锁焦/写在画面中的主体 T 被更近的 G（人物或巨物）完全挡住：横向 T 的角宽度整体落在 G 的角宽度内，竖向 G 从脚到头覆盖 T。"""
    if V is None or V.v is None or camz is None or not vc.names.alt:
        return
    alt = vc.names.alt
    targets = []
    for fm in re.finditer(r'焦点(?:锁定|对准|落在)\s*([^，。；]{0,16})', ct):
        mm = re.match(rf'\s*({alt})', fm.group(1))
        if mm:
            targets.append((vc.names.map[mm.group(1)], fm.group(0)))
    for sent in re.split(r'[。；\n]', src):
        for m in re.finditer(rf'({alt})[^，。；]{{0,6}}?在画面(?:的)?(?:正中央|中央|中间|左侧|右侧|左|右)', sent):
            if not re.search(r'结束|最终|落幅', sent[:m.start()]):
                targets.append((vc.names.map[m.group(1)], m.group(0)))
    done = set()
    for T, txt in targets:
        if T in done or T not in pos:
            continue
        done.add(T)
        ET = ents.get(T)
        if ET is None or ET.prop or (ET.H or 1.4) < 0.6:
            continue     # 迷你角色常在桌上/手里/肩上，离地高度未建模，不判被挡
        aT, fwT, dT = V.ang(ET.pos)
        if fwT <= 0.3 or abs(V.x(ET.pos)) > 1.0:
            continue
        if re.search(rf'(?:{_alt(_owner_alias(vc, T))})[^。；]{{0,12}}(?:探出|露出|只露|被[^，。；]{{0,6}}挡|躲在|藏在|后面|身后)', src):
            continue
        if re.search(r'屏内|屏幕里|屏幕上|屏中|主屏|副屏|画中画|显示屏|监视器', txt) or \
                re.search(rf'(?:屏内|屏幕里|屏幕上|屏中|画中画)[^，。；]{{0,4}}(?:{_alt(_owner_alias(vc, T))})', src + ct):
            continue     # 屏幕里的影像，不是在场的实体
        if re.search(rf'(?:{_alt(_owner_alias(vc, T))})[^。；]{{0,12}}(?:走|跑|滚|爬|钻|冲|跳|扑|出来|闪出|飞出)', src + ct):
            continue     # 主体本镜内移动：起始被挡、随后露出属于调度，不判
        hwT = math.degrees(math.atan2(_hw(ET), dT))
        topT = ET.z0 + (ET.H or 1.4) * (1.35 if ET.kind == 'quad' else 1.0)
        eT0, eT1 = V.elev((ET.pos[0], ET.pos[1], ET.z0)), V.elev((ET.pos[0], ET.pos[1], topT))
        for G, pg in pos.items():
            if G == T:
                continue
            EG = ents.get(G)
            if EG is None or EG.prop or norm2(sub(pg, ET.pos)) < 0.15:
                continue
            aG, fwG, dG = V.ang(pg)
            if fwG <= 0.15 or dG >= dT - 0.3:
                continue
            if any(o not in (G, T) and norm2(sub(pg, pos[o])) < 0.15 for o in pos):
                continue
            if not EG.giant and re.search(rf'(?:{_alt(_owner_alias(vc, G))})[^。；]{{0,16}}(?:坐|蹲|跪|躺|趴|钻|弯腰|弯着腰|缩)', strip_quotes(vc.text)):
                continue    # 前景人物姿态降低（坐/蹲/趴）：高度未建模，不判遮挡
            hwG = math.degrees(math.atan2(_hw(EG), dG))
            topG = EG.z0 + (EG.H or 1.4) * (1.35 if EG.kind == 'quad' else 1.0)
            eG0, eG1 = V.elev((pg[0], pg[1], EG.z0)), V.elev((pg[0], pg[1], topG))
            if abs(aT - aG) + hwT <= hwG and eG1 >= eT1 + 1.0 and eG0 <= eT0 + 0.5:
                key = (T, 'occl' + str(k))
                if key in flagged:
                    continue
                flagged.add(key)
                kind = '巨物' if EG.giant else '前景人物'
                err('遮挡', k, f'从机位看 {T}（偏角{aT:+.0f}°，距{dT:.1f}m）被更近的{kind} {G}（偏角{aG:+.0f}°，距{dG:.1f}m，角宽约±{hwG:.0f}°、高{EG.H:g}m）完全挡住，'
                               f'却要求「{txt[:30]}」——请让两者在画面上错开，或改机位')
                break


AXIS_SENT = re.compile(r'有意越轴[：:]\s*([^。\n]*)')


def cockpit_of(vc):
    """空间坐标里写“X：…（在…驾驶空间/驾驶舱里）”的角色。"""
    out = set()
    for ent in re.split(r'[；;。\n]', (vc.decl or '')):
        mm = vc.names.rx.match(ent.strip()) if vc.names.alt else None
        if mm and re.search(r'[（(][^）)]*(?:驾驶空间|驾驶舱)[^）)]*[）)]', ent):
            out.add(vc.names.map[mm.group(0)])
    return out


def check_axis_sentence(vc, k, ct, V, pos, err, cockpit):
    """L9 “有意越轴：本镜机位换到/越过 X 与 Y 连线…”——只有 X、Y 同在一个空间且至少一方入画时才有画面意义。"""
    if not vc.names.alt:
        return
    alt = vc.names.alt
    for m in AXIS_SENT.finditer(ct):
        body = m.group(1)
        pm = re.search(rf'({alt})\s*(?:与|和|跟)\s*({alt})(?:的)?(?:连线|轴线)', body)
        if not pm:
            continue
        A, B = vc.names.map[pm.group(1)], vc.names.map[pm.group(2)]
        why = None
        for n in (A, B):
            st = vc.state_of(n) or {}
            if re.search(r'驾驶', str(st.get('form', '')) + ''.join(st.get('aliases', [])) + str(vc.form_cur.get(n, ''))):
                cockpit = set(cockpit) | {n}
        E_in = [n for n in (A, B) if n in pos and re.search(INTERIOR, ct) and (vc.ent(n, pos[n], None).giant)]
        if E_in:
            why = f'本镜是 {E_in[0]} 体内（驾驶空间）内景，机位在其体内'
        elif A in cockpit or B in cockpit:
            why = f'{A if A in cockpit else B} 在驾驶空间内（与另一方不在同一空间）'
        elif isinstance(vc.bound, dict) and any(p in pos and not (vc.bound['x'][0] - 0.05 <= pos[p][0] <= vc.bound['x'][1] + 0.05 and vc.bound['y'][0] - 0.05 <= pos[p][1] <= vc.bound['y'][1] + 0.05) for p in (A, B)):
            why = '一方在场地边界（墙）之外，与另一方不在同一空间'
        elif A in pos and B in pos and norm2(sub(pos[A], pos[B])) < 0.5:
            why = f'{A} 与 {B} 位置重合（相距 {norm2(sub(pos[A], pos[B])):.2f}m），两人之间没有可越的轴线'
        else:
            tags = [re.search(rf'{re.escape(n)}[^，。；]{{0,4}}?在[^，。；]{{0,8}}?画外', body) for n in (pm.group(1), pm.group(2))]
            vis = []
            for n in (A, B):
                if V is not None and n in pos:
                    a, fw, _ = V.ang(pos[n]); vis.append(fw > 0.05 and abs(V.x(pos[n])) <= 1.05)
                else:
                    vis.append(None)
            if all(tags) or (vis[0] is False and vis[1] is False):
                why = '双方都不在画内'

        if why:
            err('越轴说明', k, f'「有意越轴：{body[:40]}」——{why}，越轴对画面没有意义，这句只会误导模型；'
                              '越轴说明只写在双方同处一个空间、且至少一方入画的镜头里，否则删掉')


def check_repeat_exit(text, names, err):
    """L5b 为过检堆砌“本段不入画”：同一角色在 ≥2 句“本段不入画/本段在画外”里出现 → 错误。"""
    if not names.alt:
        return
    from .spatial_qc import split_blocks
    lay = strip_quotes(split_blocks(text)[1].get('场地布局', ''))
    cnt = {}
    for sent in re.split(r'[。；;\n]', lay):
        if re.search(r'本段(?:都|均|也|始终)?(?:不入画|不出现|在画外)', sent):
            for who in dict.fromkeys(names.map[m.group(0)] for m in names.rx.finditer(sent)):
                cnt.setdefault(who, []).append(sent.strip()[:24])
    for who, ss in cnt.items():
        if len(ss) >= 2:
            err('不入画堆砌', None, f'场地布局里 {who} 出现在 {len(ss)} 句“本段不入画”中（「{ss[0]}」「{ss[1]}」）——同一事实重复堆砌是写给校验器看的，'
                               '对生成没有意义；每个不入画的角色只写一次去向')
