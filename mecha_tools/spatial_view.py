"""v1.3/v1.4 视场 / 体量 / 道具 / 边界 / 身体侧 / 正反打 / 消失 几何检查（SKILL_SUPPLEMENT v1.3 §J，2026-10-20）。

由 spatial_qc.check_spatial 在每个 CUT 解析出机位坐标后调用（ViewChecker.check_cut）。
v1.4（SKILL_SUPPLEMENT §K，2026-10-20）：巨物最高点（含高举肢体）竖向入画、全身横向容纳、场景物别名/中心入画/已移走、
“画面外/不入画”与几何矛盾、人物部位中心出画。
坐标约定同 spatial_qc：x=东、y=北、z=离地高度（m）；方位角从北顺时针。
画面横坐标 x = tan(水平偏角)/tan(水平FOV/2)：-1=画面左边缘，+1=右边缘；纵向用仰角对照 [俯仰角 ± 竖向FOV/2]。
"""
from __future__ import annotations
import math, re

from .spatial_qc import (unit, bearing, adiff, dname, sub, add, mul, dot, norm2, DIR8, DIRW, NUM, parse_pos, strip_quotes, _fmt)

D2R = math.pi / 180
MARK_NOUN = r'划痕|伤痕|擦伤|划伤|创可贴|绷带|贴纸|价签|标签|印记|裂痕|伤口|疤痕|疤'
BODY_SIDE_PART = r'肩膀|肩甲|肩|额头|额角|额|眉骨|眉|脸颊|脸|耳朵|耳|手臂|胳膊|小臂|前臂|手腕|腕|手背|手|膝盖|膝|腿|胸口|胸|腰'
PROP_WORDS = ('主屏幕|主屏|副屏|屏幕|显示屏|大门|房门|门口|窗户|窗台|窗|鞋柜|药箱|衣钩|衣柜|书桌|书架|书包|床头|床|椅子|沙发|茶几|餐桌|'
              '冰箱|镜子|洗手台|马桶|柜台|摊位|货架|抓娃娃机|路灯|长椅|操纵杆|仪表盘|座椅|碎片|断爪|钢索|钩爪|价签|台灯|电视|讲台|黑板|纸箱|箱子|衣架|门框')
PROP_SET = set(PROP_WORDS.split('|'))
# v1.4 §K2：景别——特写/近景不要求巨物头顶入画；其余景别写了巨物整体在画面某处，就要求其最高点在竖向视野内
TIGHT_SHOT = re.compile(r'(?<![A-Z])(?:ECU|BCU|CU|MCU)(?![A-Z])|特写|近景')
RAISED = re.compile(r'高举|举过头顶|高高扬起|高高举起|扬起|举起|上举|举向天空|举到头顶')
# 明确写了有意切头/局部构图/出画 → 豁免（只认明确表述）
HEAD_CUT = re.compile(r'切头|切掉头|切去头|头(?:部|顶|盔|冠)?(?:被画框切|切出画|出画|在画(?:面)?(?:的)?(?:上方|上沿|顶端|之)?外|不入画|超出画面|超出画框|切在画外)|'
                      r'(?:只|仅)(?:拍|拍到|露出|见|保留|锁|锁定)[^，。；]{0,8}(?:脚|腿|下半身|躯干|胸|腰|身体|手|爪)|上半身(?:出画|在画外)')
OUT_FRAME = r'(?:都|均|也|仍|此时|本镜|这时)?\s*(?:在画面外|在画外|位于画面外|在画面之外|不在画面(?:内|中|里)?|(?:本镜)?不入画|在镜头外)'
OCCLUDE = re.compile(r'挡|遮|隔壁|另一房间|门外|墙外|窗外|隔着|背后|身后|后面|看不见|看不到')
# 人形部位：相对身高的高度比例（单值=点；二元组=范围）
PART_Z = {'头盔': 0.97, '头冠': 1.0, '冠饰': 1.0, '头顶': 1.0, '头部': 0.93, '狮首': 0.93, '头': 0.93, '目镜': 0.94, '双眼': 0.94, '眼睛': 0.94,
          '面罩': 0.93, '脸': 0.92, '面部': 0.92, '下巴': 0.88, '脖子': 0.85, '左肩': 0.82, '右肩': 0.82, '肩膀': 0.82, '肩甲': 0.82, '肩': 0.82,
          '胸甲': 0.72, '胸口': 0.72, '胸': 0.72, '上半身': (0.5, 1.0), '腰': 0.55, '手掌': 0.5, '左手': 0.5, '右手': 0.5, '手': 0.5, '巨爪': 0.5, '爪子': 0.5, '爪': 0.5,
          '膝盖': 0.28, '腿': (0.0, 0.5), '双脚': 0.03, '巨脚': 0.03, '脚': 0.03, '全身': (0.0, 1.0)}
PART_ALT = '|'.join(sorted(PART_Z, key=len, reverse=True))
HEADISH = {'头盔', '头冠', '冠饰', '头顶', '头部', '狮首', '头', '目镜', '双眼', '眼睛', '面罩', '脸', '面部', '下巴', '脖子'}
# 画面横向位置词 → x 区间（[-1,1]）
FRAME_CLS = [
    (r'正中央|正中间|正中|中央|中间|中心|居中', (-0.40, 0.40), 'center'),
    (r'中央偏左|中间偏左|中偏左|偏左', (-0.85, 0.10), 'cl'), (r'中央偏右|中间偏右|中偏右|偏右', (-0.10, 0.85), 'cr'),
    (r'左侧三分之一|左三分之一', (-1.0, -0.20), 'l3'), (r'右侧三分之一|右三分之一', (0.20, 1.0), 'r3'),
    (r'左侧边缘|左边缘|左缘|左边沿', (-1.0, -0.45), 'le'), (r'右侧边缘|右边缘|右缘|右边沿', (0.45, 1.0), 're'),
    (r'左半边|左半|左下角|左上角|左下|左上|左前景|左侧|左边|左', (-1.0, 0.10), 'l'),
    (r'右半边|右半|右下角|右上角|右下|右上|右前景|右侧|右边|右', (-0.10, 1.0), 'r'),
]
CLS_ALT = '|'.join(sorted({w for rx, _, _ in FRAME_CLS for w in rx.split('|')}, key=len, reverse=True))
CLS_CENTER = {'center': 0, 'cl': -0.3, 'cr': 0.3, 'l3': -0.66, 'r3': 0.66, 'le': -0.85, 're': 0.85, 'l': -0.5, 'r': 0.5}
LOOSE_EDGE = re.compile(r'边缘|露出半|露半|只露|半个|局部|一角|一部分|入画一半|探出|切出|切到|被画框|伸入|伸进|探入|伸到')
LOCATIVE = re.compile(r'(?:的)?(?:左|右|正)?(?:前|后)?(?:方|侧|边|旁|身边|身后|身前|脚下|脚边|面前|头顶|下方|上方|胸前|附近|怀里|手里|背上|肩上|对面)')


def cls_of(word: str):
    for rx, rng, tag in FRAME_CLS:
        if re.fullmatch(rx, word):
            return rng, tag
    return None, None


def hfov_from(ct: str):
    """返回 (起始水平FOV, 结束水平FOV, 来源)；焦距按全画幅 36mm 宽换算。"""
    m = re.search(r'(?:水平)?(?:FOV|视场角?|水平视角)\s*(?:约|为|=|：|:)?\s*(\d+(?:\.\d+)?)\s*°(?:\s*(?:→|->|到|至|变为|收窄到|收到|推到|放宽到)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*°)?', ct, re.I)
    if m:
        a = float(m.group(1)); return a, float(m.group(2)) if m.group(2) else a, m.group(0)
    m = re.search(r'(\d+(?:\.\d+)?)\s*mm(?=\s*(?:焦距|镜头|定焦|广角|长焦))|(?:焦距|等效)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*mm', ct)
    if m:
        f = float(m.group(1) or m.group(2)); a = 2 * math.degrees(math.atan(18 / f)); return a, a, m.group(0)
    return None, None, None


def tilt_from(ct: str):
    """俯仰角：平视=0，仰拍约X°=+X，俯拍约X°=-X；返回 (起始, 结束, 来源) 或 (None, None, None)。"""
    cands = []
    for m in re.finditer(r'(仰|俯)(?:拍|角|视|摄)?\s*(?:约|大约)?\s*(\d+(?:\.\d+)?)\s*°', ct):
        cands.append((m.start(), (1 if m.group(1) == '仰' else -1) * float(m.group(2)), m.group(0)))
    for m in re.finditer(r'平视|水平视角|水平机位|镜头水平', ct):
        cands.append((m.start(), 0.0, m.group(0)))
    if not cands:
        return None, None, None
    cands.sort()
    t0 = cands[0][1]; t1 = t0
    # v1.4：镜内俯仰变化——“上摇/上仰/微仰约X°”（增量）、“…逐渐加大到约X°/改为…约X°”（终值）；只写“逐步上仰/下俯”无数值 → 终点俯仰未知(None)
    mm = re.search(r'(上|下)摇\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*°', ct) or re.search(r'(?:匀速|逐渐|逐步|缓缓|随后|再)?(上|下|微)(?:仰|俯)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*°', ct[ct.find(cands[0][2]) + len(cands[0][2]):] if cands[0][2] in ct else '')
    mfin = re.search(r'(?:逐渐|逐步|慢慢)?(?:加大|增大|抬高|压低|减小|改为|变为)到?\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*°', ct)
    if mfin:
        t1 = math.copysign(float(mfin.group(1)), t0 if t0 else 1)
    elif mm:
        sgn = -1 if mm.group(1) == '下' or (mm.group(1) == '微' and '俯' in mm.group(0)) else 1
        t1 = t0 + sgn * float(mm.group(2))
    elif re.search(r'(?:逐步|逐渐|慢慢|缓缓|并)(?:上仰|下俯|抬起镜头|压低镜头|仰起)|(?:上仰|下俯)(?:跟随|跟拍)', ct):
        t1 = None
    explicit_end = re.search(r'终点俯仰\s*[：:]\s*([^。\n]+)', ct)
    if explicit_end:
        t1 = tilt_from(explicit_end.group(1))[0]
    return t0, t1, cands[0][2]


class Ent:
    """一个有体量的对象：角色或场景物。"""
    def __init__(self, name, pos, face=None, H=None, kind='biped', L=None, z0=0.0, prop=False, implicit=False, W=None):
        self.name, self.pos, self.face, self.H, self.kind, self.L, self.z0 = name, pos, face, H, kind, L, z0
        self.prop, self.implicit, self.W = prop, implicit, W

    @property
    def giant(self):
        return (self.H or 0) >= 3 or (self.L or 0) >= 3

    def points(self, part=None):
        """返回 [(x, y, z)]：部位点或整体包络点（用于横向/纵向容纳判断）。"""
        p, H = self.pos, self.H or 1.4
        f = unit(self.face) if self.face is not None else None
        if self.prop:
            top = self.H if self.H is not None else 1.0
            pts = [(p[0], p[1], self.z0), (p[0], p[1], top)]
            if self.W and f is None:
                pass
            return pts
        if self.kind == 'quad':
            L = self.L or H * 1.8; sh = H
            if f is None:
                return [(p[0], p[1], 0), (p[0], p[1], sh * 1.3)]
            head = add(p, mul(f, 0.42 * L)); tail = add(p, mul(f, -0.5 * L))
            if part is None or part in ('全身',):
                return [(head[0], head[1], sh * 1.35 + self.z0), (tail[0], tail[1], self.z0), (p[0], p[1], sh + self.z0)]
            if part in HEADISH:
                return [(head[0], head[1], sh * 1.15 + self.z0)]
            if part in ('左肩', '右肩', '肩', '肩膀', '肩甲'):
                q = add(p, mul(f, 0.3 * L))
                if part != '肩' and part != '肩膀' and part != '肩甲':
                    q = add(q, mul(unit(self.face + (-90 if part == '左肩' else 90)), 0.2 * sh))
                return [(q[0], q[1], sh + self.z0)]
            if part in ('胸', '胸口', '胸甲'):
                q = add(p, mul(f, 0.38 * L)); return [(q[0], q[1], sh * 0.75 + self.z0)]
            if part in ('爪', '爪子', '巨爪', '脚', '巨脚', '双脚'):
                q = add(p, mul(f, 0.35 * L)); return [(q[0], q[1], self.z0)]
            return [(head[0], head[1], sh * 1.35 + self.z0), (tail[0], tail[1], self.z0)]
        z = PART_Z.get(part, (0.0, 1.0)) if part else (0.0, 1.0)
        q = p
        if part in ('左肩', '右肩') and f is not None:
            q = add(p, mul(unit(self.face + (-90 if part == '左肩' else 90)), 0.13 * H))
        if part in ('胸', '胸口', '胸甲') and f is not None and self.giant:
            q = add(p, mul(f, 0.06 * H))     # v1.4：巨物胸前表面（价签/图腾）在身体中心前方约 0.06H
        if isinstance(z, tuple):
            return [(q[0], q[1], self.z0 + z[0] * H), (q[0], q[1], self.z0 + z[1] * H)]
        return [(q[0], q[1], self.z0 + z * H)]

    def half_width(self):
        if self.prop:
            return (self.W or 0.4) / 2
        if self.kind == 'quad':
            return 0.25 * (self.H or 2)
        return 0.13 * (self.H or 1.4)


class View:
    def __init__(self, cam, z, lens, hfov, tilt, aspect=16 / 9):
        self.cam, self.z, self.lens, self.h, self.tilt = cam, z, lens, hfov, tilt
        self.v = 2 * math.degrees(math.atan(math.tan(hfov * D2R / 2) / aspect)) if hfov else None
        self.rv, self.fv = unit(lens + 90), unit(lens)

    def ang(self, p):
        d = sub(p[:2], self.cam)
        return math.degrees(math.atan2(dot(d, self.rv), dot(d, self.fv))), dot(d, self.fv), norm2(d)

    def x(self, p):
        a, fw, _ = self.ang(p)
        if fw <= 0.02 or abs(a) >= 89:
            return math.copysign(99, a if a else 1)
        return math.tan(a * D2R) / math.tan(self.h * D2R / 2)

    def elev(self, p):
        _, _, dist = self.ang(p)
        return math.degrees(math.atan2(p[2] - self.z, max(dist, 0.05)))

    def xspan(self, ent: Ent, part=None, force=False):
        pts = ent.points(part)
        xs = [self.x(p) for p in pts]
        hw = ent.half_width() if (ent.giant or ent.prop or force) and part is None else (0.15 if force else 0.0)
        if hw:
            ext = []
            for p in pts:
                a, fw, dist = self.ang(p)
                if fw > 0.02:
                    da = math.degrees(math.atan2(hw, max(dist, 0.05)))
                    for s in (-1, 1):
                        aa = a + s * da
                        ext.append(math.tan(aa * D2R) / math.tan(self.h * D2R / 2) if abs(aa) < 89 else math.copysign(99, aa))
            xs += ext
        return min(xs), max(xs)


def _dims(st: dict | None):
    ps = (st or {}).get('provisional_size', {})
    if 'shoulder_height_m' in ps:
        return 'quad', float(ps['shoulder_height_m']), float(ps.get('body_length_m', ps['shoulder_height_m'] * 1.8))
    if 'wingspan_m' in ps or ('body_length_m' in ps and 'height_m' not in ps):
        L = float(ps.get('body_length_m', ps.get('wingspan_m', 4) / 2))
        return 'quad', L * 0.4, L
    if 'height_cm' in ps:
        return 'biped', float(ps['height_cm']) / 100, None
    for k in ('height_m', 'standing_height_m'):
        if k in ps:
            return 'biped', float(ps[k]), None
    return None, None, None


class ViewChecker:
    def __init__(self, text, blocks, names, states, ctx, decl, pos_d, face_d, err, manual, level13):
        self.text, self.blocks, self.names, self.states, self.ctx = text, blocks, names, states or {}, ctx or {}
        self.decl, self.err, self.manual, self.v13 = decl, err, manual, level13
        a = str(self.ctx.get('aspect_ratio') or '16:9')
        m = re.match(r'(\d+)\s*[:：]\s*(\d+)', a)
        self.aspect = (int(m.group(1)) / int(m.group(2))) if m else 16 / 9
        self.layout = blocks.get('场地布局', '')
        self.raw_alias = {}
        if decl:
            for ent in re.split(r'[；;。]', decl):
                mm = names.rx.match(ent.strip()) if names.alt else None
                if mm:
                    self.raw_alias[names.map[mm.group(0)]] = mm.group(0)
        self.attrs = self._entry_attrs(decl or '')
        # 未写“离地Xm”时，从正文“翼刃悬停在约6m高”取离地高度（仅巨物上下视野使用）
        if names.alt:
            for m in re.finditer(rf'({names.alt})[^。；]{{0,14}}?(?:悬停|悬浮|飞|浮)在?[^，。；\d]{{0,6}}?约?\s*{NUM}\s*m\s*(?:高|半空|空中|上空)', strip_quotes(text)):
                self.attrs.setdefault(names.map[m.group(1)], {}).setdefault('z0', float(m.group(2)))
        self.props = {}
        self.prop_alias = {}
        self._parse_props()
        self._check_prop_presence()
        self.bound = self._parse_boundary()
        self.marks = self._parse_marks()
        self.relations = self._parse_relations()
        self.default_owner = None
        self.prev = None          # 上一 CUT 的 (view, positions, facings, subject)
        self.formal = []
        # v1.5 §L10：06 transitions 声明了本段内的形态变化 → 从 from 形态开始，镜内出现变身动词后切到 to 形态
        self.form_cur, self.form_next, self.form_sure, self._form_fired = {}, {}, {}, {}
        S = self.states.get('states', {})
        for t in self.ctx.get('transitions') or []:
            fr, to = t.get('from'), t.get('to')
            if fr in S and to in S and S[fr].get('character') == S[to].get('character'):
                who = S[fr]['character']
                self.form_next.setdefault(who, fr)
                self._form_to = getattr(self, '_form_to', {}); self._form_to.setdefault(who, []).append(to)

    # ---------------- 声明解析
    def formal_issue(self, k, msg):
        """v1.3 新增的声明要求：v1.3 严格 run → 错误；旧 run → 需人工核对（不放行）。"""
        if self.v13:
            self.err('空间声明', k, msg)
        else:
            self.manual.append((f'CUT {k}：' if k else '') + msg + '（v1.3 新要求；旧 run 无法程序核对）')

    def _entry_attrs(self, body):
        out = {}
        for ent in re.split(r'[；;。]', body):
            mm = self.names.rx.match(ent.strip()) if self.names.alt else None
            if not mm:
                continue
            who = self.names.map[mm.group(0)]; a = {}
            for key, rx in (('L', rf'体长\s*约?\s*{NUM}\s*m'), ('H', rf'(?:身高|高度|高)\s*约?\s*{NUM}\s*m(?!m)'), ('z0', rf'离地\s*约?\s*{NUM}\s*m')):
                m2 = re.search(rx, ent)
                if m2:
                    a[key] = float(m2.group(1))
            m2 = re.search(r'头部\s*[=＝在于：:]\s*([^，,；;]+)', ent)
            if m2:
                a['head'] = m2.group(1)
            out[who] = a
        return out

    def state_of(self, who, raw=None):
        S = self.states.get('states', {})
        if raw is None and who in getattr(self, 'form_cur', {}):
            return S.get(self.form_cur[who])     # v1.5 §L10：变身段逐镜跟踪当前形态
        raw = raw or self.raw_alias.get(who, who)
        cands = [sid for sid, st in S.items() if st.get('character') == who]
        for sid in cands:
            al = [x for x in S[sid].get('aliases', []) if '(' not in x and '（' not in x]
            if raw != who and (raw in al or any(raw in x for x in al)):
                return S[sid]
        ctxc = [sid for sid in (self.ctx.get('characters') or []) if sid in cands]
        if len(ctxc) == 1:
            return S[ctxc[0]]
        if raw == who:
            base = [sid for sid in cands if who in S[sid].get('aliases', [])]
            if len(base) == 1 and (not ctxc or base[0] in ctxc):
                return S[base[0]]
        if ctxc:
            return S[ctxc[0]]
        return S[cands[0]] if len(cands) == 1 else None

    def ent(self, who, pos, face, raw=None):
        if who in self.props:
            return self.props[who]
        kind, H, L = _dims(self.state_of(who, raw))
        a = self.attrs.get(who, {})
        H = a.get('H', H); L = a.get('L', L)
        # 尺寸未知：按普通人物 1.4m 只做水平视场核对（巨物上下视野需要确切尺寸）
        return Ent(who, pos, face, H=H or 1.4, kind=kind or 'biped', L=L, z0=a.get('z0', 0.0))

    def _parse_props(self):
        m = re.search(r'空间坐标\s*[：:]\s*([^；;。\n]+)', self.layout)
        if m:   # 原点说明中“北=主屏”式隐含场景物：方向很远处的一个点
            for mm in re.finditer(r'(东|西|南|北)\s*[=＝]\s*([^，,；;。]{1,10})', m.group(1)):
                nm = re.sub(r'方向$|一侧$|侧$|方$', '', mm.group(2).strip('“”" '))
                for w in re.findall(PROP_WORDS, nm) or ([nm] if 1 < len(nm) <= 6 else []):
                    if w not in self.names.map:
                        self.props[w] = Ent(w, mul(unit(DIR8[mm.group(1)]), 40.0), prop=True, implicit=True, H=None)
            # “北=机体正前方” + 文中“平台正前方（机体前方）的主屏” → 主屏在北方
            body = re.sub(r'（[^）]*）|\([^)]*\)', '', strip_quotes('\n'.join(self.blocks.get(x, '') for x in ('场景背景', '当前参考素材', '场地布局'))))
            for mm in re.finditer(r'(东|西|南|北)\s*[=＝]\s*([^，,；;。]{1,12})', m.group(1)):
                core = re.search(r'正前方|正后方|前方|后方|左侧|右侧', mm.group(2))
                if not core:
                    continue
                for pw in re.finditer(rf'{core.group(0)}[^，。；]{{0,6}}?的?({PROP_WORDS})', body):
                    if pw.group(1) not in self.props and pw.group(1) not in self.names.map:
                        self.props[pw.group(1)] = Ent(pw.group(1), mul(unit(DIR8[mm.group(1)]), 40.0), prop=True, implicit=True, H=None)
        pm = re.search(r'场景物\s*[：:]\s*([^。\n]+)', self.layout)
        self.props_declared = bool(pm)
        if not pm:
            return
        for ent in re.split(r'[；;]', pm.group(1)):
            ent = ent.strip()
            if not ent:
                continue
            mm = re.match(r'^([^=＝：:，,]{1,10})\s*[=＝：:]\s*([^，,]+)(.*)$', ent)
            p = parse_pos(mm.group(2), {}, self.names) if mm else None
            if p is None:
                self.formal_issue(None, f'无法解析场景物条目「{ent[:24]}」（格式：主屏=原点北2m，高1.5m）'); continue
            rest = mm.group(3)
            g = lambda rx: (float(x.group(1)) if (x := re.search(rx, rest)) else None)
            self.props[mm.group(1).strip()] = Ent(mm.group(1).strip(), p, prop=True, H=g(rf'(?<!离地)高\s*约?\s*{NUM}\s*m'), z0=g(rf'离地\s*约?\s*{NUM}\s*m') or 0.0,
                                                 W=g(rf'宽\s*约?\s*{NUM}\s*m'))
        # v1.4 §K3：场景物简称（“义卖纸箱”→正文“纸箱”）：取名称后缀中的常用物名或≥3字后缀，且在场景物之间唯一、不与角色名冲突
        cnt = {}
        for nm in self.props:
            if self.props[nm].implicit:
                continue
            for i in range(1, len(nm) - 1):
                suf = nm[i:]
                if suf in PROP_SET or len(suf) >= 3:
                    cnt.setdefault(suf, set()).add(nm)
        for suf, owners in cnt.items():
            if len(owners) == 1 and suf not in self.props and suf not in self.names.map:
                self.prop_alias[suf] = next(iter(owners))

    def _parse_boundary(self):
        m = re.search(r'场地边界\s*[：:]\s*([^。\n]+)', self.layout)
        self.bound_declared = bool(m)
        if not m:
            return None
        s = m.group(1)
        if re.match(r'\s*(?:开阔|室外开阔|无边界|无)', s):
            return 'open'
        rng = {}
        for ax, (neg, pos_) in (('x', ('西', '东')), ('y', ('南', '北'))):
            mm = re.search(rf'([{neg}{pos_}])\s*约?\s*{NUM}\s*m\s*(?:至|到|~|～|—|-|－)\s*([{neg}{pos_}])\s*约?\s*{NUM}\s*m', s)
            if mm:
                v = lambda d, n: float(n) * (-1 if d == neg else 1)
                a, b = v(mm.group(1), mm.group(2)), v(mm.group(3), mm.group(4))
                rng[ax] = (min(a, b), max(a, b))
        if len(rng) != 2:
            self.formal_issue(None, f'场地边界「{s[:30]}」无法解析（格式：场地边界：西2.0m至东2.0m，南1.9m至北1.9m；室外写“开阔”）')
            return None
        return rng

    def _parse_marks(self):
        """身体侧标记：{角色: [(侧, 部位, 标记)]}。来源：身体标记行 + 当前参考素材/场景背景描述。"""
        out = {}
        def put(who, side, part, mark):
            if who and (side, part, mark) not in out.setdefault(who, []):
                out[who].append((side, part, mark))
        bm = re.search(r'身体标记\s*[：:]\s*([^。\n]+)', self.layout)
        if bm:
            for ent in re.split(r'[；;]', bm.group(1)):
                mm = re.match(rf'^\s*({self.names.alt})\s*的?\s*(?:({BODY_SIDE_PART})(左|右)侧|(左|右)\s*({BODY_SIDE_PART}))\s*(?:侧)?\s*[=＝：:]\s*(.+)$', ent) if self.names.alt else None
                if not mm:
                    self.formal_issue(None, f'无法解析身体标记「{ent[:24]}」（格式：炎狮左肩=划痕）'); continue
                put(self.names.map[mm.group(1)], mm.group(3) or mm.group(4), mm.group(2) or mm.group(5), mm.group(6).strip())
        src = '\n'.join(strip_quotes(self.blocks.get(b, '')) for b in ('当前参考素材', '场景背景'))
        for line in re.split(r'[\n]', src):
            ns = self.names.find(line)
            for m in re.finditer(rf'(?:(左|右)\s*({BODY_SIDE_PART})(?:上|处|侧)?|({BODY_SIDE_PART})(左|右)侧)([^，。；]{{0,26}}?)({MARK_NOUN})'
                                 rf'|({MARK_NOUN})[^，。；]{{0,8}}?(?:在|贴在|位于|留在)\s*(左|右)\s*({BODY_SIDE_PART})', line):
                if m.group(6) and re.search(r'指|拿|捏|攥|握|举|递|撕|摸|看|打量|按|抓', m.group(5) or ''):
                    continue
                # 归属：该行开头的条目主语（“阿呜（…）：…”），否则取最近的前置名字
                head = [n for n in ns if n[0] <= 2 and re.match(r'[^：:]{0,30}[：:]', line[n[0]:])]
                before = [n for n in ns if n[1] <= m.start()]
                who = head[0][2] if head else (before[-1][2] if before else None)
                if m.group(6):
                    put(who, m.group(1) or m.group(4), m.group(2) or m.group(3), m.group(6))
                else:
                    put(who, m.group(8), m.group(9), m.group(7))
        return out

    def _parse_relations(self):
        """布局文本中的物体相对罗盘关系：(A, 方向, B) 表示 B 在 A 的该方向。"""
        rel = []
        txt = strip_quotes('\n'.join(self.blocks.get(b, '') for b in ('场地布局', '场景背景')))
        P = PROP_WORDS + ('|' + '|'.join(map(re.escape, self.props)) if self.props else '')
        for m in re.finditer(rf'({P})(?:的)?({DIRW})(?:侧|边|面)(?:是|有|放着|摆着|立着|靠着|挂着)[^，。；]{{0,8}}?({P})', txt):
            rel.append((m.group(1), DIR8[m.group(2)], m.group(3)))
        for m in re.finditer(rf'({P})[^，。；]{{0,4}}?(?:在|位于|靠在|放在|立在)({P})(?:的)?({DIRW})(?:侧|边|面)', txt):
            rel.append((m.group(2), DIR8[m.group(3)], m.group(1)))
        return rel

    # ---------------- 画面声明抽取（角色/角色部位/场景物）
    def frame_claims(self, src, ents):
        alias = self._alias()
        subj_alt = '|'.join(sorted(map(re.escape, alias), key=len, reverse=True))
        rx_subj = re.compile(rf'({subj_alt})(?:的)?\s*({PART_ALT})?') if subj_alt else None
        rx_pp = re.compile(rf'画面(?:的)?\s*({CLS_ALT})')
        out = []
        for sent in re.split(r'[。；;\n]', src):
            sent_np = re.sub(r'（[^）]*）|\([^)]*\)', lambda m: '　' * len(m.group(0)), sent)
            last = None
            for cm in re.finditer(r'[^，,、]+', sent_np):
                cl, off = cm.group(0), cm.start()
                subs = [(m.start(), m.end(), alias[m.group(1)], m.group(2), m.group(1)) for m in rx_subj.finditer(cl)
                        if m.group(2) or not LOCATIVE.match(cl, m.end())] if rx_subj else []
                for pm in rx_pp.finditer(cl):
                    pre = cl[max(0, pm.start() - 2):pm.start()]
                    if re.search(r'(?:朝|向|往|看|望|对|入|出|从|自|移出|离开)\s*$', pre):
                        continue
                    tail = cl[pm.end():pm.end() + 5]
                    if re.match(r'\s*(?:外|之外|以外|边缘外)|[^，。]{0,2}(?:入画|出画)', tail) or re.search(r'出画|画外|移出画面', cl):
                        continue
                    if pm.group(1) in ('中', '偏左', '偏右') and not re.match(r'(?:央|间|心)', tail):
                        pass
                    before = [s for s in subs if s[1] <= pm.start()]
                    after = [s for s in subs if s[0] >= pm.end() and s[0] - pm.end() <= 10]
                    if before and not re.search(r'与|和|及|跟|、', cl[before[0][0]:pm.start()]):
                        before = [before[-1]]
                    who = before or after   # 不跨子句沿用主语：宁可漏核也不张冠李戴
                    if after and not before and re.match(r'\s*(?:是|为|有|放着|摆着|挂着|露出)', cl[pm.end():]):
                        who = after
                        tailtxt = cl[pm.end():]
                        who = [s for s in subs if s[0] >= pm.end() and re.fullmatch(r'[^，。；]*', cl[pm.end():s[0]]) and len(cl[pm.end():s[0]]) <= 12]
                    rng, tag = cls_of(pm.group(1))
                    is_end = bool(re.search(r'结束|最终|落幅|停在|终点', cl)) or bool(re.search(r'(?:到|至|→|移到|变成)\s*$', cl[max(0, pm.start() - 3):pm.start()]))
                    if re.search(r'→', cl[pm.end():]) or re.search(r'起始|开始|起幅', cl):
                        is_end = False if not re.search(r'结束|最终|落幅', cl[:pm.start()]) else is_end
                    if re.search(r'屏幕方向一致|一致|恒在|始终在画面|延续', cl):
                        continue    # 连续性说明，不是本镜构图
                    for s in who:
                        out.append({'who': s[2], 'raw': s[4] if len(s) > 4 else None, 'part': s[3], 'cls': pm.group(1), 'rng': rng, 'tag': tag, 'end': is_end,
                                    'loose': bool(LOOSE_EDGE.search(cl)) or '前景' in cl, 'text': sent[off:off + len(cl)].strip(), 'fg': '前景' in cl})
                # “、中央是衣钩与大门”：省略“画面”的续写
                if out and out[-1]['text'] and re.match(rf'\s*({CLS_ALT})(?:是|为|有)', cl) and re.search(r'画面', sent_np[:off]):
                    mm = re.match(rf'\s*({CLS_ALT})(?:是|为|有)', cl)
                    rng, tag = cls_of(mm.group(1))
                    for s in subs:
                        out.append({'who': s[2], 'part': s[3], 'cls': mm.group(1), 'rng': rng, 'tag': tag, 'end': False, 'loose': False, 'text': cl.strip(), 'fg': False})
                if not subs and self.default_owner:   # “左肩装甲在画面中央”：省略主语的巨物部位
                    bp = re.match(rf'\s*(?:起始构图|结束构图|起幅|落幅|最终)?\s*({PART_ALT})(?:装甲)?\s*(?:在|位于|居|占)?\s*画面(?:的)?\s*({CLS_ALT})', cl)
                    if bp and bp.group(1) not in ('全身',):
                        rng, tag = cls_of(bp.group(2))
                        out.append({'who': self.default_owner, 'part': bp.group(1), 'cls': bp.group(2), 'rng': rng, 'tag': tag,
                                    'end': bool(re.search(r'结束|最终|落幅', cl)), 'loose': bool(LOOSE_EDGE.search(cl)), 'text': cl.strip(), 'fg': False})
                if subs:
                    last = subs[-1]
        # 去重
        seen, res = set(), []
        for c in out:
            key = (c['who'], c['part'], c['tag'], c['end'], c['text'])
            if key not in seen and c['rng']:
                seen.add(key); res.append(c)
        return res

    # ---------------- 每个 CUT 的检查
    def _cut_forms(self, ct, src):
        """本镜形态：上一镜结束时的形态；本镜文字出现某形态专有别名（如“机械雄狮”“炎狮神将”）时以别名为准。"""
        S = self.states.get('states', {})
        self.form_cur = dict(self.form_next)
        self.form_sure = {w: self._form_fired.get(w, False) for w in self.form_next}
        txt = ct + '\n' + src
        for who, sid in list(self.form_next.items()):
            sids = [x for x in (self.ctx.get('characters') or []) if S.get(x, {}).get('character') == who]
            own = {x: [a for a in S[x].get('aliases', []) if a != who and '?' not in a and '？' not in a and not any(a in S[y].get('aliases', []) for y in sids if y != x)] for x in sids}
            hits = [x for x in sids if any(a in txt for a in own[x])]
            if len(hits) == 1:
                self.form_cur[who] = hits[0]; self.form_sure[who] = True
            kinds = {_dims(S[x])[0] for x in sids}
            if len(kinds) > 1 and re.search(r'四足|雄狮|狮形|兽形|趴伏', txt) and re.search(r'直立|人形|站起|两足|双足', txt):
                self.form_sure[who] = False     # 同一镜里既写兽形又写人形：镜内变形，体量不确定
            als = '|'.join(map(re.escape, sorted({a for x in sids for a in S[x].get('aliases', [])} | {who}, key=len, reverse=True)))
            if re.search(rf'(?:{als})[^。；\n]{{0,14}}(?:巨大化|变大|变身|变成|化身|合体|变回|缩小|缩回|变形|还原成|恢复成|扣合|翻转成|组合成)', txt) and self._form_to.get(who):
                nxt = self._form_to[who][0]
                self.form_next[who] = nxt; self._form_fired[who] = True
                self.form_sure[who] = False     # 本镜内正在变身：体量不确定
                if len(self._form_to[who]) > 1:
                    self._form_to[who] = self._form_to[who][1:]
            elif len(hits) == 1:
                self.form_next[who] = hits[0]

    def check_cut(self, k, ct, src, cam, lens, cam_line, cur_pos, cur_face, end_pos, end_face, has_end, moving, method, flagged):
        err, man = self.err, self.manual
        if self.form_next:
            self._cut_forms(ct, src)
        hf0, hf1, hsrc = hfov_from(ct)
        t0, t1, tsrc = tilt_from(ct)
        zm = re.search(rf'高\s*约?\s*{NUM}\s*(m|cm)', cam_line or '') or re.search(rf'镜头高度\s*(?:约)?\s*{NUM}\s*(m|cm)', ct)
        camz = (float(zm.group(1)) / (100 if zm.group(2) == 'cm' else 1)) if zm else None
        if hf0 is None:
            self.formal_issue(k, '光学未写可解析的水平视场「FOV 47°」或焦距「35mm」，画面左/中/右与入画无法核对')
        if t0 is None:
            self.formal_issue(k, '光学未写俯仰「平视 / 仰拍约20° / 俯拍约30°」，上下视野无法核对')
        # 终点机位：显式声明 > 可推算的运镜 > 未知
        end_cam, end_lens, end_known = cam, lens, True
        ecm = re.search(r'终点机位\s*[：:]\s*([^。\n]+)', ct)
        if ecm:
            from .spatial_qc import parse_camera
            ec, el = parse_camera(ecm.group(1), self.names, cur_pos, man, f'CUT {k}·终点机位')
            end_cam, end_lens = ec or cam, el if el is not None else lens
            end_known = ec is not None
        else:
            computed = False
            mm = re.search(r'(左|右)(?:横)?摇(?:镜头|镜)?\s*(?:约|大约)?\s*(\d+(?:\.\d+)?)\s*°', ct)
            if mm:
                end_lens = (lens + (-1 if mm.group(1) == '左' else 1) * float(mm.group(2))) % 360; computed = True
            # v1.4：推进量（含“以匀速极慢推进约0.3m”“推近0.5米”“急推约0.4m”）沿镜头方向推算终点
            mm = re.search(rf'(推进|推近|前推|急推|推向前|后拉|拉远|后退|后撤|拉开)\s*(?:约|大约)?\s*{NUM}\s*(m|cm|米|厘米)', ct)
            if mm:
                d = float(mm.group(2)) / (100 if mm.group(3) in ('cm', '厘米') else 1)
                end_cam = add(cam, mul(unit(lens), d if mm.group(1) in ('推进', '推近', '前推', '急推', '推向前') else -d))   # 推拉不属 MOVE_WORDS，不能“抵消”环绕/甩镜
            mm = re.search(rf'向画面(左|右)(?:横移|平移|移动)\s*(?:约)?\s*{NUM}\s*m', ct) or \
                re.search(rf'从(?:画面)?[左右]向(?:画面)?(左|右)[^，。；]{{0,6}}?(?:横移|平移|移动)\s*(?:约)?\s*{NUM}\s*m', ct)
            if mm:
                end_cam = add(cam, mul(unit(lens + (-90 if mm.group(1) == '左' else 90)), float(mm.group(2)))); computed = True
            if moving and not computed:     # 环绕/甩镜等无法推算；摇与横移可推算
                end_known = False
        aspect = self.aspect
        V0 = View(cam, camz if camz is not None else 1.2, lens, hf0, t0 if t0 is not None else 0.0, aspect) if hf0 else None
        end_z = camz
        if ecm:
            ezm = re.search(rf'高\s*约?\s*{NUM}\s*(m|cm)', ecm.group(1))
            if ezm:
                end_z = float(ezm.group(1)) / (100 if ezm.group(2) == 'cm' else 1)
        V1 = View(end_cam, end_z if end_z is not None else 1.2, end_lens, hf1, t1 if t1 is not None else (t0 or 0.0), aspect) if hf1 and end_known else None
        if V1 is not None and t1 is None:
            V1.v = None     # 终点俯仰未知：只核水平，不核上下视野
        entry = re.search(r'本镜人物(?:坐标)?\s*[：:]\s*([^。\n]+)', ct)
        if entry:
            for who, attrs in self._entry_attrs(entry.group(1)).items():
                self.attrs.setdefault(who, {}).update(attrs)
        ents0 = {w: self.ent(w, p, cur_face.get(w)) for w, p in cur_pos.items()}
        start_attrs = self.attrs
        end_attrs = {who: dict(attrs) for who, attrs in start_attrs.items()}
        entry_end = re.search(r'终点人物(?:坐标)?\s*[：:]\s*([^。\n]+)', ct)
        if entry_end:
            for who, attrs in self._entry_attrs(entry_end.group(1)).items():
                end_attrs.setdefault(who, {}).update(attrs)
        self.attrs = end_attrs
        ents1 = {w: self.ent(w, p, end_face.get(w)) for w, p in end_pos.items()}
        self.attrs = start_attrs
        for nm, pe in self.props.items():
            ents0[nm] = pe; ents1[nm] = pe
        # v1.5 §L1：机位入体先判；入体的对象，本镜其余几何报错没有意义（机位在其身体里），只报入体
        from . import spatial_v15 as L
        self._V0 = V0 if hf0 else None
        if hf0:
            self._V0 = View(cam, camz if camz is not None else 1.2, lens, hf0, t0 if t0 is not None else 0.0, self.aspect)
        inside = set()
        L.check_body(self, k, ct, cam, camz, ents0, cur_pos, lambda c_, k_, m_: (inside.add(m_.split(' 中心')[0].split('距 ')[-1]), err(c_, k_, m_)), flagged)
        self._err_cut = err
        if inside:
            _err0 = err
            def err(c_, k_, m_, _e=_err0, _in=frozenset(inside)):
                if c_ in ('机位入体',) or not any(w in m_[:60] for w in _in):
                    _e(c_, k_, m_)
            self._err_cut = err
        # 1) 场地边界
        if self.bound is None and not self.bound_declared:
            if re.search(rf'房间|室内|屋内|卧室|客厅|厨房|洗手间|卫生间|浴室|教室|驾驶空间|驾驶舱|走廊|门厅|玄关|店内|车内|{NUM}\s*m\s*[×xX＊*]\s*{NUM}\s*m', self.layout + self.blocks.get('场景背景', '')):
                if k == 1:
                    self.formal_issue(None, '室内/有限场地未写「场地边界：西…至东…，南…至北…」，机位是否在墙内无法核对')
        elif isinstance(self.bound, dict):
            (x0, x1), (y0, y1) = self.bound['x'], self.bound['y']
            outside_ok = re.search(r'墙外|窗外|门外|透过|隔着|室外|屋外', ct)
            for tag, c in (('起始', cam), ('终点', end_cam if end_known else None)):
                if c is None or outside_ok:
                    continue
                if not (x0 - 0.05 <= c[0] <= x1 + 0.05 and y0 - 0.05 <= c[1] <= y1 + 0.05):
                    err('场地边界', k, f'{tag}机位{_fmt(c)}在场地边界（东西{x0:+.1f}…{x1:+.1f}m，南北{y0:+.1f}…{y1:+.1f}m）之外，摄影机穿墙；'
                                     '若确为窗外/门外拍摄须写明“透过窗户/门外”')
        if V0 is None:
            return self._remember(k, None, cur_pos, cur_face, ct, method)
        # 2) 画面左/中/右与入画（水平视场）
        gi = {cn for _, _, cn in self.names.find(ct) if ents0.get(cn) is not None and ents0[cn].giant}
        self.default_owner = next(iter(gi)) if len(gi) == 1 else None
        gi_one = self.default_owner
        claims = self.frame_claims(src, ents0)
        self.default_owner = None
        unk_end = False
        for c in claims:
            V = V1 if c['end'] else V0
            E_ = (ents1 if c['end'] else ents0).get(c['who'])
            if c['end'] and (V is None or (c['who'] not in self.props and not has_end and c['who'] in end_pos and _walks(ct, c['who'], self.names))):
                unk_end = True; continue
            if E_ is not None and not E_.prop and c.get('raw') and c['raw'] != c['who']:
                E_ = self.ent(c['who'], E_.pos, E_.face, raw=c['raw'])
            if E_ is None or (c['part'] and re.search(r'手|爪', c['part'])):
                continue    # 手/爪位置随动作变化，未建模
            if E_.prop and c['end'] and self._carried(c['who']):
                continue    # 场景物在本段被人抱起/拿走：坐标只代表起始位置，结束构图不核
            if E_.prop and E_.implicit:
                continue    # “北=…”推出的隐含场景物只有方向、没有距离，不核画面位置（只用于“身后”判断）
            lo, hi = V.xspan(E_, c['part'])
            # 人物整体（非巨物、无部位）左右号已由 v1.2 几何左右检查覆盖 → 这里只核入画与三分区间
            key = (c['who'], c['text'][:40])
            if key in flagged:
                continue
            a, fw, dist = V.ang(E_.points(c['part'])[0])
            tol = 0.08 if not (E_.giant and c['part']) else 0.2
            edge = 1.35 if c['loose'] else 1.06
            # v1.4 §K3：小件场景物（宽≤2m）写在画面某处，其中心必须在画框内（只露一角须写“边缘/一角/局部”）
            if E_.prop and not c['loose'] and (E_.W or 0.5) <= 2.0 and fw > 0.02 and key not in flagged:
                xc = V.x(E_.points()[0])
                if abs(xc) > 1.06:
                    err('视场入画', k, f'按场景物坐标 {c["who"]} 中心在镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（x≈{xc:+.2f}，距机位{dist:.1f}m，FOV {V.h:.0f}°），'
                                     f'物体主体在画外（最多露出一角）；文中却写「{c["text"][:40]}」')
                    flagged.add(key); continue
            # v1.4 §K4：人物部位（头/下巴/脸…，不含手）写在画面某处，部位中心不得在画框外（x 超出 ±1.15）
            if not (E_.giant or E_.prop) and c['part'] and not c['loose'] and fw > 0.02 and not re.search(r'手|爪|全身', c['part']) and key not in flagged:
                xc = V.x(E_.points(c['part'])[0])
                if abs(xc) > 1.15:
                    err('视场入画', k, f'按坐标 {c["who"]}{c["part"]} 在镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（x≈{xc:+.2f}，距机位{dist:.1f}m，'
                                     f'水平视场半角 {V.h / 2:.1f}°），部位已在画外；文中却写「{c["text"][:40]}」')
                    flagged.add(key); continue
            if not (E_.giant or E_.prop):
                # 人物/部位的角宽度：身体半宽≈0.13×身高，部位≈0.1m（手含臂展 0.6m）；FOV 按“约”放宽 1.5°
                hw = 0.13 * (E_.H or 1.4) if not c['part'] else (0.6 if '手' in c['part'] else 0.1)
                dd = math.degrees(math.atan2(hw, max(dist, 0.05))) + 1.5
                if fw > 0.02:
                    edge_a = math.degrees(math.atan(edge * math.tan(V.h * D2R / 2)))
                    lo = hi = (abs(a) - dd > edge_a) and (99 if a > 0 else -99) or 0.0
            rlo, rhi = c['rng']
            if c['tag'] in ('le', 're', 'l', 'r', 'l3', 'r3') and c['loose']:
                rlo, rhi = (rlo - 0.4, rhi) if rlo < 0 else (rlo, rhi + 0.4)
            what = c['who'] + (c['part'] or '')
            if hi < -edge or lo > edge:
                if fw <= 0.05 and not (E_.giant or E_.prop or c['part']):
                    continue    # 机位后方：v1.2 几何左右已报
                msg = (f'按坐标 {what} 在镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（距机位{dist:.1f}m），超出水平视场半角 {V.h / 2:.1f}°'
                       f'（FOV {V.h:.0f}°），在画外；文中却写「{c["text"][:40]}」')
                if E_.implicit:
                    msg += '（场景物方向取自“北=…”声明）'
                err('视场入画', k, msg); flagged.add(key); continue
            # v1.5 §L3：人物写“在画面中央”，按人物中心点判定（|x|≤0.40+0.08，约等于画面中间 40% 宽），不再用身体宽度区间“沾边即过”
            if c['tag'] == 'center' and not (E_.giant or E_.prop or c['part'] or c['loose']) and fw > 0.05 and \
                    not re.search(rf'{re.escape(c["who"])}(?:的)?(?:双|两只|左|右)?(?:手|脚|眼|脸|头|嘴|肩|爪|胸|价签|手里|掌)', c['text']):   # 写的是部位（“阿呜双手在画面中央”）不按人物中心判
                xc = V.x(E_.pos)
                if abs(xc) > 0.52 and key not in flagged:
                    err('视场三分', k, f'按坐标 {what} 中心在画面横坐标 x≈{xc:+.2f}（偏角{a:+.0f}°，FOV {V.h:.0f}°；“画面中央”指人物中心在 |x|≤0.40 的中间区，坐标/朝向精度容差 0.12），'
                                     f'已偏到画面{"右" if xc > 0 else "左"}侧三分之一：「{c["text"][:40]}」')
                    flagged.add(key); continue
            # v1.5 §L3：“画面中央偏左/偏右”——人物中心点不得落在中线另一侧超过容差 0.12（EP03_A S004：写“中央偏左”，实际 x≈+0.29）
            if c['tag'] in ('cl', 'cr') and re.search(r'中央偏|中间偏|中偏', c['text']) and not (E_.giant or E_.prop or c['part'] or c['loose']) and fw > 0.05 and \
                    not re.search(r'群众|人群|观众|路人|同学们|们$', c['who']) and (c['who'], 'clcr' + str(k)) not in flagged and \
                    not re.search(rf'{re.escape(c["who"])}(?:的)?(?:双|两只|左|右)?(?:手|脚|眼|脸|头|嘴|肩|爪|胸|价签|手里|掌)', c['text']):
                xc = V.x(E_.pos)
                if (xc > 0.12 if c['tag'] == 'cl' else xc < -0.12) and key not in flagged:
                    err('视场三分', k, f'按坐标 {what} 中心在画面横坐标 x≈{xc:+.2f}（偏角{a:+.0f}°，FOV {V.h:.0f}°），在中线{"右" if xc > 0 else "左"}侧；'
                                     f'文中却写「画面{c["cls"]}」（中心点须在中线{"左" if c["tag"] == "cl" else "右"}侧，容差 0.12）：「{c["text"][:40]}」')
                    flagged.add(key); flagged.add((c['who'], 'clcr' + str(k))); continue
            lo, hi = V.xspan(E_, c['part'], force=True)
            # v1.4 §K2：巨物写“全身在画面…”，头尾/左右两端都必须在画框内（v1.3 只要求与区间相交）
            if E_.giant and (c['part'] == '全身' or re.search(rf'{re.escape(c["who"])}?全身|从头到(?:脚|尾)|整个身体|完整', c['text'])) and not c['loose'] \
                    and (lo < -1.06 or hi > 1.06):
                xh, xt = (V.x(E_.points('头')[0]), V.x(add(E_.pos, mul(unit(E_.face), -0.5 * (E_.L or 2))) + (0,))) if E_.kind == 'quad' and E_.face is not None else (None, None)
                over = ('尾部' if xt is not None and abs(xt) > 1.06 else '') + ('头部' if xh is not None and abs(xh) > 1.06 else '') or '身体一侧'
                err('视场入画', k, f'按坐标 {c["who"]}（全身）横向范围 x≈{lo:+.2f}…{hi:+.2f}（FOV {V.h:.0f}°，-1/+1=左右缘），'
                                 f'{over}超出画框，「全身」不成立：「{c["text"][:40]}」')
                flagged.add(key); continue
            if hi < rlo - tol or lo > rhi + tol:
                if not (E_.giant or E_.prop or c['part']) and abs(a) >= 5 and (a > 0) != (CLS_CENTER[c['tag']] > 0) and c['tag'] not in ('center', 'cl', 'cr'):
                    continue    # 左右号相反：v1.2 几何左右已报
                xs = f'{(lo + hi) / 2:+.2f}' if hi - lo < 0.05 else f'{lo:+.2f}…{hi:+.2f}'
                err('视场三分', k, f'按坐标 {what} 在画面横坐标 x≈{xs}（-1=左缘，+1=右缘；偏角{a:+.0f}°，FOV {V.h:.0f}°），'
                                 f'与「画面{c["cls"]}」（x∈[{c["rng"][0]:+.2f},{c["rng"][1]:+.2f}]）不符：「{c["text"][:40]}」')
                flagged.add(key)
        # 2b) 物体相对罗盘关系 vs 画面左右顺序（鞋柜在大门西侧 → 镜头朝西南时鞋柜在大门画面右侧）
        bycls = {}
        for c in claims:
            if not c['end'] and c['part'] is None:
                bycls.setdefault(c['who'], c)
        for raw in self.frame_claims_raw(src):
            bycls.setdefault(raw['who'], raw)
        for A, b, B in self.relations:
            ca, cb = bycls.get(A), bycls.get(B)
            if not ca or not cb:
                continue
            dx = CLS_CENTER[cb['tag']] - CLS_CENTER[ca['tag']]
            s = dot(unit(b), V0.rv)
            if abs(dx) >= 0.45 and abs(s) >= 0.35 and (dx > 0) != (s > 0):
                err('道具左右', k, f'布局写明 {B} 在 {A} 的{dname(b)}侧；镜头朝{dname(lens)} 时{dname(b)}方向在画面{"右" if s > 0 else "左"}，{B} 应在 {A} 的画面{"右" if s > 0 else "左"}侧；'
                                 f'文中却写 {B}「画面{cb["cls"]}」、{A}「画面{ca["cls"]}」（左右镜像）')
        # 3) 焦点主体必须在视场内（含纵向）
        for fm in re.finditer(r'焦点(?:锁定|对准|落在|在|跟随|保持在|始终在)?\s*(?:于)?\s*([^，。；]{0,24})', ct):
            frag = fm.group(1)
            if re.search(r'从|转移|移到|转到|切到|→|拉到', frag):
                continue
            ms = self._subject(frag)
            if not ms and gi_one and re.match(rf'\s*(?:{PART_ALT})', frag) and len(self._forms(gi_one)) == 1 and \
                    len({cn for _, _, cn in self.names.find(ct)}) == 1:     # v1.5：省略所有者的部位，只有本镜只提到这一个角色时才归给它
                # v1.4：“焦点锁定左肩装甲与胸前价签”——省略主语的巨物多个部位，逐个核水平入画
                E_ = ents0.get(gi_one)
                for pp in dict.fromkeys(re.findall(PART_ALT, frag)):
                    if re.search(r'手|爪|全身', pp) or E_ is None:
                        continue
                    a, fw, dist = V0.ang(E_.points(pp)[0]); xc = V0.x(E_.points(pp)[0])
                    key = (gi_one, 'focus' + pp + str(k))
                    if abs(xc) <= 1.06 and V0.v is not None and (gi_one, 'vfocus' + pp + str(k)) not in flagged:
                        flagged.add((gi_one, 'vfocus' + pp + str(k)))
                        self._vert(k, V0, E_, pp, '焦点' + fm.group(0)[2:30])    # v1.5：省略主语的巨物部位也核竖向（S060 左肩装甲超出上沿）
                    if abs(xc) > 1.06 and key not in flagged:
                        flagged.add(key)
                        err('视场入画', k, f'焦点部位 {gi_one}{pp} 按体型模型在镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（x≈{xc:+.2f}，距{dist:.1f}m，'
                                         f'水平视场半角 {V0.h / 2:.1f}°），焦点锁定的部位不在画内：「焦点{fm.group(0)[2:30]}」')
                continue
            if not ms:
                continue
            who, part = ms
            E_ = ents0.get(who)
            if E_ is None:
                continue
            if part and re.search(r'手|爪', part):
                continue
            lo, hi = V0.xspan(E_, part)
            a, fw, dist = V0.ang(E_.points(part)[0])
            key = (who, 'focus' + str(k))
            if not (E_.giant or E_.prop) and fw > 0.02:
                hw = 0.13 * (E_.H or 1.4) if not part else 0.1
                dd = math.degrees(math.atan2(hw, max(dist, 0.05))) + 1.5
                lo = hi = (99 if a > 0 else -99) if abs(a) - dd > V0.h / 2 else 0.0
            if (hi < -1.06 or lo > 1.06) and key not in flagged:
                err('视场入画', k, f'焦点主体 {who}{part or ""} 按坐标在镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（距{dist:.1f}m），'
                                 f'超出水平视场半角 {V0.h / 2:.1f}°，焦点锁定的对象不在画内：「焦点{fm.group(0)[2:30]}」')
                flagged.add(key)
            elif part and camz is not None and t0 is not None and E_.giant:
                self._vert(k, V0, E_, part, f'焦点{fm.group(0)[2:30]}')
        # 4) 上下视野：全身/头部/脚 等对巨物（及所有人物）的可容纳性
        if camz is None and re.search(r'全身|头部|头盔|目镜|脚', ct + src) and any(e and e.giant for e in ents0.values()):
            man.append(f'CUT {k}：涉及巨物全身/部位构图，但机位高度无法解析，上下视野未核对')
        elif t0 is not None:
            for vm in re.finditer(rf'({self.names.alt})(?:的)?\s*(全身|{PART_ALT})', src) if self.names.alt else []:
                who = self.names.map[vm.group(1)]; part = vm.group(2)
                cl = _clause_at(src, vm.start())
                if part == '全身':
                    if not re.search(r'全身(?:都|完整|完整地)?\s*(?:入画|在画面|出现在画面|居画面|位于画面|占|可见|在画内|在画中|收入|都在画)|(?:画面|构图)[^，。；]{0,10}全身', cl):
                        continue
                elif not re.search(r'画面|入画|在画内|构图|占满', cl):
                    continue
                if re.search(r'出画|画外|切出|切掉|被画框', cl):
                    continue
                is_end = bool(re.search(r'结束|最终|落幅|终点', cl))
                V = V1 if is_end else V0
                E_ = (ents1 if is_end else ents0).get(who)
                if V is None or E_ is None:
                    continue
                if not E_.giant:
                    continue    # 普通人物姿态（蹲/坐/跪）常未声明，上下视野只核巨物
                self._vert(k, V, E_, part, cl.strip())
        # 4b) v1.4 §K2：巨物整体写在画面某处（特写/近景除外）→ 最高点（头顶，含高举的手臂/武器/钩爪）须在竖向视野内
        if t0 is not None and camz is not None:
            shot = re.match(r'\s*(?:CUT\s*\d+|唯一连续镜头)\s*[：:]\s*([^，,。；\n]+)', ct)
            if not TIGHT_SHOT.search(shot.group(1) if shot else ct[:12]):
                done = set()
                for c in claims:
                    if c['part'] is not None or c['loose'] or (c['who'], c['end']) in done:
                        continue
                    V = V1 if c['end'] else V0
                    E_ = (ents1 if c['end'] else ents0).get(c['who'])
                    if V is None or V.v is None or E_ is None or E_.prop or not E_.giant:
                        continue
                    done.add((c['who'], c['end']))
                    if self._form_ambiguous(c['who'], c['text']):
                        continue
                    als = sorted((a_ for a_, cn in self.names.map.items() if cn == c['who']), key=len, reverse=True)
                    alt = '|'.join(map(re.escape, als))
                    whole = ct + '\n' + src
                    if HEAD_CUT.search(whole) or re.search(rf'(?:{alt})[^，。；]{{0,10}}?(?:出画|走出画面|离开画面|移出画面|飞出画面|切出画)', whole):
                        continue    # 明确写了有意切头/局部/出画
                    i0 = src.find(c['text'])
                    sent = src[max(src.rfind(x, 0, i0) for x in '。；\n') + 1:][:200] if i0 >= 0 else c['text']
                    sent = re.split(r'[。；\n]', sent)[0]
                    raised = RAISED.search(sent)
                    if E_.kind == 'quad':
                        top_z = E_.z0 + (E_.H or 2) * 1.15; what_top = f'狮头（约{top_z:.1f}m，按肩高1.15倍计）'
                    else:
                        top_z = E_.z0 + (E_.H or 1.4) * (1.2 if raised else 1.0)
                        what_top = f'高举的肢体/武器（约{top_z:.1f}m，按身高1.2倍计）' if raised else f'头顶（{top_z:.1f}m）'
                    _, _, dist = V.ang(E_.pos)
                    el = V.elev((E_.pos[0], E_.pos[1], top_z))
                    hi_w = V.tilt + V.v / 2
                    if el > hi_w + 2.5:
                        err('上下视野', k, f'{c["who"]}（{"肩高" if E_.kind == "quad" else "身高"}{E_.H:g}m）距机位{dist:.1f}m，机位高{V.z:.1f}m、{"仰" if V.tilt >= 0 else "俯"}{abs(V.tilt):.0f}°、'
                                         f'竖向视场{V.v:.0f}°（上沿{hi_w:+.0f}°）：{what_top}仰角约{el:+.0f}°，已出画上沿——巨物被切头；文中却写「{c["text"][:36]}」'
                                         f'{"（" + raised.group(0) + "）" if raised else ""}。若有意切头须明写“头部出画/只拍到腿部”等')
        # 4c) v1.4 §K4：写“X 在画面外 / 本镜不入画”，按坐标 X 却完整在画内 → 文字与几何矛盾
        alias = self._alias()
        if alias:
            alt = '|'.join(sorted(map(re.escape, alias), key=len, reverse=True))
            for sent in re.split(r'[。；\n]', src):
                for m in re.finditer(rf'((?:{alt})(?:\s*(?:与|和|及|、)\s*(?:{alt}))*)\s*{OUT_FRAME}', sent):
                    if OCCLUDE.search(sent) or re.search(r'结束|最终|落幅|终点|走|跑|离开|退出|出画|飞', _clause_at(sent, m.start())):
                        continue
                    for nm in re.findall(alt, m.group(1)):
                        who = alias[nm]
                        E_ = ents0.get(who)
                        if E_ is None or (E_.prop and E_.implicit) or (who not in cur_pos and not E_.prop):
                            continue
                        if isinstance(self.bound, dict):
                            (x0, x1), (y0, y1) = self.bound['x'], self.bound['y']
                            if not (x0 - 0.05 <= E_.pos[0] <= x1 + 0.05 and y0 - 0.05 <= E_.pos[1] <= y1 + 0.05):
                                continue    # 在边界（墙）外：被墙挡住
                        a, fw, dist = V0.ang(E_.pos)
                        if fw < 0.3:
                            continue
                        if E_.prop:
                            lo, hi = V0.xspan(E_)
                        else:
                            dd = math.degrees(math.atan2(E_.half_width(), max(dist, 0.05)))
                            lo, hi = (math.tan((a - dd) * D2R) / math.tan(V0.h * D2R / 2), math.tan((a + dd) * D2R) / math.tan(V0.h * D2R / 2)) if abs(a) + dd < 89 else (-99, 99)
                        if not (-0.9 <= lo and hi <= 0.9):
                            continue
                        if V0.v is not None and camz is not None and t0 is not None:
                            top = (E_.H if E_.H is not None else 1.0) if E_.prop else (E_.H or 1.4) * (1.35 if E_.kind == 'quad' else 1.0)
                            ez = V0.elev((E_.pos[0], E_.pos[1], E_.z0 + top / 2 if not E_.prop else (E_.z0 + top) / 2))
                            if not (V0.tilt - V0.v / 2 + 2 <= ez <= V0.tilt + V0.v / 2 - 2):
                                continue
                        key = (who, 'outframe' + str(k))
                        if key in flagged:
                            continue
                        flagged.add(key)
                        err('画外矛盾', k, f'按坐标 {who} 在镜头轴线{"右" if a > 0 else "左"}侧约{abs(a):.0f}°（x≈{(lo + hi) / 2:+.2f}，距机位{dist:.1f}m，FOV {V0.h:.0f}°），'
                                         f'完整在画内；文中却写「{m.group(0).strip()[:30]}」——画面外/不入画与几何矛盾（被遮挡须写明“被…挡住”）')
        if unk_end:
            man.append(f'CUT {k}：镜内运镜/走位后的结束构图无法确定终点机位或人物落点（可写「终点机位：…」「终点人物：…」）')
        # 5) 背景/身后 中的道具与人物
        for bm in re.finditer(r'背景(?!音|声|乐|音乐)(?:里|中|是|为|上|有|处|里是|中是)?([^。；]{0,16})', src):
            if re.search(r'不|没有|无', bm.group(1)[:3]):
                continue
            ms = self._subject(bm.group(1), allow_part=True)
            if not ms:
                continue
            who, part = ms
            E_ = ents0.get(who)
            if E_ is None or (E_.prop and E_.implicit):
                continue
            pts = E_.points(part)
            a, fw, dist = V0.ang(pts[0])
            lo, hi = V0.xspan(E_, part)
            if fw <= 0.05 and hi < -1.1 or fw <= 0.05 and lo > 1.1 or (hi < -1.3 or lo > 1.3):
                err('道具可见', k, f'{who}{part or ""} 按坐标在机位{"身后" if fw <= 0.05 else "侧方"}（偏角{a:+.0f}°），不可能出现在画面背景中：「背景{bm.group(1)[:20]}」')
        for bm in re.finditer(rf'({PROP_WORDS}|{self.names.alt})[^，。；]{{0,8}}?在\s*({self.names.alt}|他|她|它)\s*(?:的)?\s*(?:正)?身后', src):
            P = self.names.map.get(bm.group(1), bm.group(1)); host = self.names.map.get(bm.group(2)) or self._pronoun(src, bm.start())
            EP_, EH = ents0.get(P), ents0.get(host) if host else None
            if not EP_ or not EH or EH.face is None or P == host:
                continue
            pp = EP_.points()[0]; ph = EH.pos
            body = dot(sub(pp[:2], ph), unit(EH.face)); dist = norm2(sub(pp[:2], ph))
            depth = dot(sub(pp[:2], V0.cam), V0.fv) - dot(sub(ph, V0.cam), V0.fv)
            if dist > 0.2 and body > 0.3 * dist and depth <= 0.1:
                err('道具可见', k, f'{host} 面朝{dname(EH.face)}，{P} 在其正前方（不在身后）；且从机位看 {P} 也不在 {host} 背后'
                                 f'（{"在机位身后" if dot(sub(pp[:2], V0.cam), V0.fv) <= 0 else "更靠近镜头"}）：「{bm.group(0)[:30]}」')
        # 6) 身体侧标记（左肩划痕 / 额头左侧创可贴）从机位是否可见
        for who, ms_ in self.marks.items():
            e = ents0.get(who)
            if e is None or e.face is None or who not in cur_pos:
                continue
            for side, part, mark in ms_:
                als = [a for a, cn in self.names.map.items() if cn == who]
                hit = None
                for sent in re.split(r'[。；\n]', ct + '\n' + (src if k == 1 else '')):
                    if not re.search(r'焦点|特写|大特写|ECU|\bCU\b|清晰|锁定|聚焦|看清|露出|对准|一闪|闪着|闪光|可见|看到|看见', sent):
                        continue
                    if not any(a in sent for a in als) and not re.search(r'他|她|它', sent):
                        continue
                    explicit = re.search(rf'(左|右)\s*(?:{BODY_SIDE_PART})', sent)
                    m_noun = mark.split('（')[0][-3:]
                    pm_ = re.search(rf'(?:(左|右)\s*)?{re.escape(part)}(?:(左|右)侧)?[^，。；]{{0,6}}?(?:{re.escape(mark)}|{MARK_NOUN})', sent)
                    if pm_ and (pm_.group(1) or pm_.group(2) or side) == side and (not explicit or explicit.group(1) == side or part not in explicit.group(0)):
                        hit = sent; break
                if not hit:
                    continue
                left = unit(e.face - 90)
                s = dot(unit(bearing(sub(cam, e.pos))), left) if norm2(sub(cam, e.pos)) > 1e-6 else 0
                if (side == '左' and s < -0.25) or (side == '右' and s > 0.25):
                    err('身体侧可见', k, f'{who} 面朝{dname(e.face)}，标记「{side}{part}·{mark}」在其{side}侧；机位{_fmt(cam)}在其{"右" if side == "左" else "左"}侧'
                                       f'（方位{dname(bearing(sub(cam, e.pos)))}），{side}{part}在远侧不可见，却要求「{hit.strip()[:36]}」——极易被画到另一侧')
        # 7) 机位在两人连线上 / 过肩前景比主体更远
        geo = [w for w in cur_pos if w not in self.props]
        side_claim = {}
        for c in claims:
            if c['part'] is None and c['who'] in cur_pos and not c['end'] and c['tag'] != 'center':
                side_claim.setdefault(c['who'], CLS_CENTER[c['tag']])
        if True:   # 主观视线也不例外：机位在连线上时两人必然前后重叠
            for i, A in enumerate(geo):
                for B in geo[i + 1:]:
                    pa, pb = cur_pos[A], cur_pos[B]
                    ab = sub(pb, pa)
                    if norm2(ab) < 0.3:
                        continue
                    t = dot(sub(cam, pa), ab) / dot(ab, ab)
                    proj = add(pa, mul(ab, t)); dl = norm2(sub(cam, proj))
                    if dl < 0.25 and (t < -0.05 or t > 1.05) and A in side_claim and B in side_claim and side_claim[A] * side_claim[B] < 0:
                        err('机位在连线上', k, f'机位{_fmt(cam)}几乎在 {A}–{B} 连线的延长线上（偏离 {dl:.2f}m），两人在画面中前后重叠、横向几乎同位；'
                                         f'文中却写 {A} 与 {B} 分处画面两侧')
        fg_done = set()
        for c in claims:
            if c['fg'] and c['who'] in cur_pos and not c['end'] and c['who'] not in fg_done:
                fg_done.add(c['who'])
                fgd = norm2(sub(cur_pos[c['who']], cam))
                others = [w for w in cur_pos if w != c['who'] and w not in self.props and any(o['who'] == w and not o['fg'] for o in claims)]
                for w in others:
                    od = norm2(sub(cur_pos[w], cam))
                    if od + 0.15 < fgd:
                        err('前景纵深', k, f'{c["who"]} 写作前景，但按坐标距机位 {fgd:.1f}m，比 {w}（{od:.1f}m）更远：「{c["text"][:36]}」')
                    elif abs(od - fgd) < 0.08 * max(od, fgd) and max(od, fgd) > 2 and re.search(r'虚化|虚焦', c['text'] + ct):
                        err('前景纵深', k, f'{c["who"]}（{fgd:.1f}m）与 {w}（{od:.1f}m）距机位几乎相同，不可能一个前景虚化一个清晰：「{c["text"][:36]}」')
        # 8) v1.5 §L 几何补漏
        self._gi_one = gi_one
        cockpit = L.cockpit_of(self)
        L.check_back(self, k, ct, cam, cur_pos, cur_face, end_pos, end_face, err, flagged, src if src != ct else '')
        L.check_entry(self, k, ct, V0, cur_pos, err, flagged)
        if t0 is not None:
            L.check_vertical_v15(self, k, ct, src, V0, V1, ents0, ents1, camz, err, flagged)
            L.check_occlusion(self, k, ct, src, V0, ents0, cur_pos, camz, err, flagged)
        L.check_outclaim_v15(self, k, ct, src, V0, ents0, cur_pos, camz if t0 is not None else None, err, flagged)
        L.check_axis_sentence(self, k, ct, V0, cur_pos, err, cockpit)
        self.attrs = end_attrs
        return self._remember(k, V0, cur_pos, cur_face, ct, method)

    def frame_claims_raw(self, src):
        """布局关系中出现的普通物体名（未声明为场景物）的画面位置。"""
        nouns = {a for a, _, b in self.relations} | {b for a, _, b in self.relations}
        nouns -= set(self.props)
        if not nouns:
            return []
        out = []
        alt = '|'.join(sorted(map(re.escape, nouns), key=len, reverse=True))
        for sent in re.split(r'[。；;\n]', src):
            cur = None
            for cl in re.split(r'[，,、]', sent):
                if re.search(r'结束|最终|落幅|终点', cl):
                    cur = None; continue
                mm = re.search(rf'画面(?:的)?\s*({CLS_ALT})', cl) or (re.match(rf'\s*({CLS_ALT})(?=是|为|有)', cl) if cur else None)
                if not mm:
                    continue
                cur = mm.group(1)
                rng, tag = cls_of(cur)
                aft = cl[mm.end():]
                seg = aft if re.match(r'\s*(?:是|为|有|放着|摆着|挂着|露出)', aft) else cl[:mm.start()]
                for nm in re.findall(alt, seg):
                    out.append({'who': nm, 'cls': cur, 'tag': tag, 'rng': rng})
        return out

    def _alias(self):
        alias = dict(self.names.map); alias.update({p: p for p in self.props}); alias.update(self.prop_alias)
        return alias

    def _carried(self, nm):
        als = [nm] + [a for a, o in self.prop_alias.items() if o == nm]
        alt = '|'.join(sorted(map(re.escape, als), key=len, reverse=True))
        return bool(re.search(rf'(?:抱|拿|提|搬|端|举|捧|拎|扛|抬|推)(?:起|着|走|上)?[^，。；]{{0,4}}?(?:{alt})', strip_quotes(self.text)))

    def _forms(self, who):
        S = self.states.get('states', {})
        return {_dims(S[sid])[0] for sid in (self.ctx.get('characters') or []) if S.get(sid, {}).get('character') == who}

    def form_unsure(self, who):
        """v1.5：变身段中本镜形态无法确认（变身尚未发生且本镜无形态专名，或本镜内正在变身）。"""
        return who in self.form_cur and not self.form_sure.get(who, False)

    def _form_ambiguous(self, who, text):
        """本段 characters 含该角色的巨物与非巨物两种形态（变身段），且文字没用巨物专名 → 体量不确定。"""
        if self.form_unsure(who):
            return True
        S = self.states.get('states', {})
        sids = [sid for sid in (self.ctx.get('characters') or []) if S.get(sid, {}).get('character') == who]
        g = {sid: (lambda d: (d[1] or 0) >= 3 or (d[2] or 0) >= 3)(_dims(S[sid])) for sid in sids}
        if len(set(g.values())) < 2:
            return False
        small_als = [a for sid in sids if not g[sid] for a in S[sid].get('aliases', []) + [S[sid].get('form', '')] if a and '(' not in a and '（' not in a]
        big_als = [a for sid in sids if g[sid] for a in S[sid].get('aliases', []) if a and '(' not in a and '（' not in a and a != who]
        if any(a in text for a in small_als) or re.search(r'\d+\s*cm|迷你|小炎狮', text):
            return True
        return not any(a in text for a in big_als)

    def _check_prop_presence(self):
        """v1.4 §K3：声明为场景物（有坐标）的物体，正文却写它“已不在/已被拿走” → 段内矛盾。"""
        names = {}
        for a, nm in list({p: p for p in self.props if not self.props[p].implicit}.items()) + list(self.prop_alias.items()):
            names.setdefault(nm, []).append(a)
        body = strip_quotes(self.text)
        for nm, als in names.items():
            alt = '|'.join(sorted(map(re.escape, als), key=len, reverse=True))
            for m in re.finditer(rf'(?:{alt})[^，。；\n]{{0,4}}?(?:已经|已|早已|早就)(?:不在(?!画|镜|焦)|被[^，。；]{{0,6}}?(?:抱|拿|搬|带|运|收|拖)走|(?:抱|拿|搬|带|运|收|拖)走)|'
                                 rf'(?:{alt})(?:已经|已)?不在(?:客厅|房间|屋里|家里|原处|原位|场内|现场|这里|此处|操场|教室|卧室)', body):
                if re.search(r'场景物', body[max(0, body.rfind('\n', 0, m.start())):m.start()]):
                    continue
                self.err('场景物', None, f'场景物声明了「{nm}」的坐标（本段在场），正文却写「{m.group(0)}」——段内矛盾；已移走的物体不得列入「场景物」')
                break

    def _subject(self, frag, allow_part=True):
        alias = self._alias()
        if not alias:
            return None
        alt = '|'.join(sorted(map(re.escape, alias), key=len, reverse=True))
        m = re.search(rf'({alt})(?:的)?\s*({PART_ALT})?', frag)
        if not m or m.start() > 8:
            return None
        return alias[m.group(1)], (m.group(2) if allow_part else None)

    def _pronoun(self, src, i):
        ns = self.names.find(src[max(0, i - 120):i])
        return ns[-1][2] if ns else None

    def _vert(self, k, V, E_, part, text):
        if V.v is None:
            return
        pts = E_.points(part)
        es = [V.elev(p) for p in pts]
        lo_w, hi_w = V.tilt - V.v / 2, V.tilt + V.v / 2
        tol = 2.5 if part in (None, '全身') else 5.0   # 部位位置是体型模型估算，放宽
        what = E_.name + (part or '')
        if part == '全身' or part is None:
            bad = [e for e in (min(es), max(es)) if e < lo_w - tol or e > hi_w + tol]
            if bad:
                getattr(self, '_err_cut', self.err)('上下视野', k, f'{what}：按机位高{V.z:.1f}m、距离与{"仰" if V.tilt >= 0 else "俯"}{abs(V.tilt):.0f}°、竖向视场{V.v:.0f}°（{lo_w:+.0f}°…{hi_w:+.0f}°），'
                                      f'其竖向范围{min(es):+.0f}°…{max(es):+.0f}°，{"头顶" if max(es) > hi_w + tol else ""}{"脚部" if min(es) < lo_w - tol else ""}出画，「全身入画」不成立：「{text[:36]}」')
        else:
            if max(es) < lo_w - tol or min(es) > hi_w + tol:
                getattr(self, '_err_cut', self.err)('上下视野', k, f'{what} 仰角约{es[0]:+.0f}°，超出竖向视野 {lo_w:+.0f}°…{hi_w:+.0f}°（机位高{V.z:.1f}m，{"仰" if V.tilt >= 0 else "俯"}{abs(V.tilt):.0f}°，竖向视场{V.v:.0f}°），不在画内：「{text[:36]}」')

    def _remember(self, k, V, pos, face, ct, method):
        subj = None
        fm = re.search(r'焦点(?:锁定|对准|落在|在|跟随)?\s*([^，。；]{0,12})', ct)
        if fm:
            s = self._subject(fm.group(1), allow_part=False)
            subj = s[0] if s else None
        cur = {'k': k, 'V': V, 'pos': dict(pos), 'face': dict(face), 'subj': subj}
        prev = self.prev
        reverse = (method == 'REVERSE CUT') or bool(re.search(r'反打', ct))
        if prev and reverse and V is not None and prev['V'] is not None and subj and prev['subj'] and subj != prev['subj']:
            A, B = prev['subj'], subj
            for (VV, P, F, who, tgt, kk) in ((prev['V'], prev['pos'], prev['face'], A, B, prev['k']), (V, pos, face, B, A, k)):
                if who in P and tgt in P and who in F:
                    lf = dot(unit(F[who]), VV.rv)
                    lt = dot(sub(P[tgt], VV.cam), VV.rv) - dot(sub(P[who], VV.cam), VV.rv)
                    if abs(lf) >= math.sin(20 * D2R) and abs(lt) > 0.2 and (lf > 0) != (lt > 0) and adiff(F[who], bearing(sub(P[tgt], P[who]))) > 60:
                        self.err('正反打视线', k, f'CUT {kk} 中 {who} 面朝{dname(F[who])}（画面{"右" if lf > 0 else "左"}），而对话对象 {tgt} 在其画面{"右" if lt > 0 else "左"}侧——'
                                                 f'正反打两镜视线不对接（{who} 朝向未指向 {tgt}）')
            if prev['subj'] in prev['face'] and subj in face and prev['V'] is not None:
                l1 = dot(unit(prev['face'][prev['subj']]), prev['V'].rv); l2 = dot(unit(face[subj]), V.rv)
                if abs(l1) >= math.sin(20 * D2R) and abs(l2) >= math.sin(20 * D2R) and (l1 > 0) == (l2 > 0):
                    self.err('正反打视线', k, f'正反打：CUT {prev["k"]} {prev["subj"]} 面朝画面{"右" if l1 > 0 else "左"}，CUT {k} {subj} 也面朝画面{"右" if l2 > 0 else "左"}，两人视线同向不对接')
        self.prev = cur


def _clause_at(s, i):
    a = max(s.rfind(c, 0, i) for c in '，,。；;\n') + 1
    ends = [e for e in (s.find(c, i) for c in '，,。；;\n') if e >= 0]
    return s[a:min(ends) if ends else len(s)]


def _walks(ct, who, names):
    return any(re.search(rf'{re.escape(al)}[^，。；]{{0,8}}(?:走|跑|冲|跳|飞|爬|退|挪|移动|扑)', ct) for al, cn in names.map.items() if cn == who)


# ---------------- 比例：举升高度
def check_lift(text, names, dims_of, in_seg=None):
    """“X 被 Y 提到约 Nm 高”：N 不得超过 Y 的可及高度（人形≈1.25×身高，四足≈1.5×肩高）。"""
    errs = []
    t = strip_quotes(text)
    if not names.alt:
        return errs
    rx1 = re.compile(rf'被\s*({names.alt}|[^，。；]{{0,6}}?)[^，。；]{{0,14}}?(?:提|吊|举|拎|抬|抓|拉)(?:到|至|在|起到|上|离地面)?[^，。；\d]{{0,6}}?约?\s*{NUM}\s*(?:m|米)\s*(?:高|半空|高空)')
    rx2 = re.compile(rf'({names.alt})[^，。；]{{0,10}}?把[^，。；]{{0,12}}?(?:提|吊|举|拎|抬)(?:到|至|在)[^，。；\d]{{0,4}}?约?\s*{NUM}\s*(?:m|米)')
    for m in list(rx1.finditer(t)) + list(rx2.finditer(t)):
        lifter = names.map.get(m.group(1))
        if not lifter:
            # 无名施力者：取同一段中“钩爪/巨爪/钢索”所属的最近巨物
            ns = names.find(t[max(0, m.start() - 200):m.end() + 60])
            cands = [n[2] for n in ns if dims_of(n[2])[1] and dims_of(n[2])[1] >= 3 and (in_seg is None or n[2] in in_seg)]
            sent = t[max(0, m.start() - 60):m.end()]
            if not re.search(r'钩爪|巨爪|钢索|爪', sent):
                continue
            lifted_name = names.find(t[max(0, t.rfind('。', 0, m.start()) + 1):m.start()])
            cands = [c for c in cands if not lifted_name or c != lifted_name[-1][2]]
            if not cands:
                continue
            lifter = cands[-1]
        kind, H, L = dims_of(lifter)
        if not H:
            continue
        N = float(m.group(2))
        reach = H * (1.5 if kind == 'quad' else 1.25)
        if N > reach + 0.5:
            errs.append(f'{lifter}（{"肩高" if kind == "quad" else "身高"}约{H:g}m）最多把物体举/提到约{reach:.1f}m，文中「{m.group(0)[:36]}」写约{N:g}m，体量上不可能')
    return list(dict.fromkeys(errs))
