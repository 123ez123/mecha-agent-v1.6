"""生成覆盖率基准：场次 / 对白（含人工复核层）/ 关键剧情事件 / 状态库。

v1.2（2026-10-20）：支持任意剧本。
  python -m mecha_tools.baseline                                   # EP02（默认，输出 output/baseline/，与旧版完全一致）
  python -m mecha_tools.baseline --episode EP03 --script <剧本路径> [--manual <人工判定json>] [--states-from <状态库json>]
     → output/baseline_EP03/{SCRIPT_BASELINE,DIALOGUE_BASELINE,KEY_EVENTS,CHARACTER_STATES}.json + BASELINE_REPORT.md
  人工判定文件（默认 episodes/<EP>/config/baseline_manual.json）字段：
     dialogue_overrides {行号: {action: confirm|reject|split, ...}}、implied_dialogue [...]、events [...]、
     new_states {state_id: {...}}、state_amendments [...]、notes
  状态库默认从 EP02（output/baseline/CHARACTER_STATES.json）继承，再叠加 new_states。

来源标注：
  program_parse          —— script_parser 规则解析，未人工改动
  program_parse+manual   —— 程序解析，经人工（阶段1 AI 工作者）复核确认或补充说明
  manual                 —— 人工判定（程序未能或不应自动判断）
"""
from __future__ import annotations
import json, hashlib, re
from pathlib import Path
from .script_parser import parse_script, cjk_len, norm

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'episodes' / 'EP02' / 'script' / '第二集_失忆的英雄.txt'
OUT = ROOT / 'output' / 'baseline'

# ---- 人工复核层（阶段1工作者逐行核对后的判定）----
MANUAL_DIALOGUE = {
    243: {'action': 'reject', 'reason': '“他敏锐地捕捉到一个细节：……”是叙述（阿呜的观察），不是台词；冒号是叙述标点。该信息由下一句 L244 台词说出。'},
    10:  {'action': 'confirm', 'reason': '行首动作描述+台词，说话者阿呜正确'},
    12:  {'action': 'confirm', 'reason': '行首动作描述+台词，说话者妈妈正确'},
    13:  {'action': 'confirm', 'speaker_resolved': '阿呜', 'reason': '原文“阿鸣”，按上下文为阿呜（不改原文，提示词中写“阿呜”，并在问题清单记录）'},
    77:  {'action': 'confirm', 'reason': '行首动作“阿呜指了指旁边一排玩具”+台词'},
    129: {'action': 'confirm', 'reason': '“小智哭丧着脸：”+台词'},
    232: {'action': 'confirm', 'reason': '“炎狮稳住身形：”+台词；此时炎狮为巨大机械兽形'},
    274: {'action': 'confirm', 'reason': '“阿呜发愣：”+台词'},
    102: {'action': 'confirm', 'speaker_resolved': '大彪+小智（同声）', 'reason': '两人同声“哦？”'},
    199: {'action': 'confirm', 'speaker_resolved': '大彪+小智（同声）', 'reason': '两人同声呼救'},
    254: {'action': 'confirm', 'speaker_resolved': '阿呜+炎狮（同声）', 'reason': '必杀技同声喊出'},
    209: {'action': 'split', 'parts': [
            {'speaker': '大彪', 'spoken': '哇！是我的偶像，狮牙超人！'},
            {'speaker': '小智', 'spoken': '得救啦！'}],
          'reason': '原文“大彪/小智:A/B”，按顺序分配为大彪说A、小智说B（人工推断，待用户确认）'},
}
IMPLIED_DIALOGUE = [
    {'line_no': 230, 'speaker': '阿呜（狮牙超人形态）', 'spoken': '左边', 'reason': '动作段内引号喊话“左边”，属可听对白（人工判定）'},
    {'line_no': 230, 'speaker': '阿呜（狮牙超人形态）', 'spoken': '闪避', 'reason': '动作段内引号喊话“闪避”（人工判定）'},
]

# ---- 关键事件（人工判定；类型：喜剧/战斗/变形/转折/信息/情感/悬念）----
EVENTS = [
 (1,'喜剧',[6,7,8],'阿呜拎回酱油，瓶底开裂只剩个底','酱油'),
 (1,'喜剧',[9,10,11,12],'妈妈怒气蓄力举手，想起医生叮嘱硬忍住挤出微笑','举起的手'),
 (1,'喜剧',[13,14],'阿呜疑惑妈妈脾气变好；妈妈剁菜声响一倍','剁'),
 (1,'喜剧',[15,16,17],'炎狮从阿呜肩后探头打招呼，被一把抓住藏到身后','肩'),
 (1,'喜剧',[18,19,20,21],'妈妈端菜问谁来了，阿呜谎称练舞台剧并模仿炎狮语气','舞台剧'),
 (1,'喜剧',[22,23,24,25,26],'阿呜背着炎狮正面僵硬、螃蟹横移逃进洗手间','横'),
 (1,'信息',[27,28,29,30,31,32],'洗手间：阿呜解释不能让爸妈发现炎狮（妈妈因失忆小心翼翼）','窗'),
 (1,'喜剧',[33,34,35,36,37],'妈妈敲门催促，炎狮爬出窗外，头顶冒问号','问号'),
 (2,'信息',[44,45,46,47,48,49],'炎狮讲解铠能晶石、被犼污染、碎片散落城市制造晶兽（插入画面）','晶石'),
 (2,'信息',[50,51,52,53],'炎狮挺胸宣告阿呜拥有守护之心，阿呜表情微妙','守护之心'),
 (2,'转折',[54,55,56,57],'提到四位伙伴，阿呜完全不记得，炎狮斟酌改口“暂时不在”（含第一集闪回）','四位伙伴'),
 (2,'情感',[58,59,60,61],'阿呜拍头说失去一年记忆；炎狮心想还不是告诉他的时候','记忆'),
 (2,'喜剧',[62,63,64,65],'敲门声，阿呜慌乱把炎狮塞进书包推到柜子后','书包'),
 (2,'喜剧',[66,67,68,69,70],'妈妈送苹果，阿呜喘气谎称作业太累','苹果'),
 (2,'喜剧',[71,72,73,74],'妈妈回马枪问和谁说话，阿呜称背课文','背课文'),
 (2,'喜剧',[75,76,77,78,79,80,81,82],'炎狮问是否每次都要藏，阿呜建议扮玩具；屋外传出“什么是玩具/上学是什么”问答','玩具'),
 (3,'信息',[88,89,90,91,92],'上学路上黑眼圈阿呜与书包里的炎狮讨论上学与“像AI”（为场6伏笔）','AI'),
 (3,'喜剧',[93,94,95,96,97,98,99,100],'大彪小智出现，揽肩问失忆，阿呜缩开','大彪'),
 (3,'转折',[101,102,103,104,105,106,107,108,109,110],'“珍贵友情”回忆欺负画面；两人背身密谋后坏笑','坏'),
 (3,'喜剧',[111,112,113,114,115,116],'大彪威胁“再撞一下头”，阿呜递早餐袋求和','早餐'),
 (3,'喜剧',[117,118,119,120,121,122],'大彪咬下芹菜青椒汉堡，脸绿硬吞，大喊讨厌芹菜青椒','芹菜'),
 (3,'喜剧',[123,124,125,126,127,128,129],'阿呜拔腿跑；炎狮在书包颠簸；大彪干呕把汉堡塞给小智','颠'),
 (3,'喜剧',[130,131,132,133,134,135,136,137],'教室放学：大彪拍桌，阿呜献薯片','薯片'),
 (3,'喜剧',[138,139,140,141,142,143,144],'炎狮偷偷用绳子绑桌脚，大彪摔狗啃泥，怪阿呜','绳'),
 (3,'情感',[145,146,147,148,149],'阿呜确认是炎狮帮忙教训霸凌者，微笑道谢','谢谢'),
 (4,'悬念',[155,156,157,158,159,160,161,162,163,164],'路过废弃停车场，炎狮感应到晶石气息','气息'),
 (4,'喜剧',[165,166,167,168],'小智喊声传来，阿呜躲到旧车后','旧车'),
 (4,'转折',[169,170,171,172,173,174,175,176,177],'大彪踢打洒水车砸凹红白挡泥板、摆POSE，小智口误','挡泥板'),
 (4,'变形',[178,179,180],'洒水车被晶石污染，暗紫光、血红车灯，站起变成洒水怪','站'),
 (4,'喜剧',[181,182,183,184,185,186,187],'大彪与洒水怪对眼，“洒水……”被听成要杀谁','洒水'),
 (4,'战斗',[188,189,190,191,192,193],'洒水怪踩向大彪，追逐穿过小巷撞墙碾垃圾桶','垃圾桶'),
 (4,'喜剧',[194,195,196],'小智以为只针对大彪，水弹砸到身边','水弹'),
 (4,'战斗',[197,198,199],'逃进死胡同，洒水怪伸铁臂逼近，两人瘫坐呼救','死胡同'),
 (5,'转折',[205,206,207],'低位镜头：狮牙超人登场“住手！”','住手'),
 (5,'喜剧',[208,209],'大彪小智见偶像双眼冒星幸福晕倒','晕'),
 (5,'喜剧',[210,211,212,213,214,215],'狮牙超人冲上被一脚踢飞撞车，自嘲变身后还是弱','踢飞'),
 (5,'变形',[216,217,218,219,220],'炎狮请求激活力量，光之剑光芒托起炎狮，巨大化为机械雄狮','巨大化'),
 (5,'战斗',[221,222,223,224],'洒水怪冲来，狮牙超人闭眼喊挡住，炎狮肩甲扛住拳头火花四溅','肩'),
 (6,'战斗',[230],'开阔处远程指挥延迟，炎狮频频挨打（喊“左边”“闪避”）','左边'),
 (6,'转折',[231,232,233,234],'阿呜抱怨“像AI”，炎狮提议一起战斗','一起'),
 (6,'变形',[235,236,237,238,239,240],'变身器金光，阿呜被牵引进炎狮体内驾驶空间','驾驶'),
 (6,'转折',[241,242,243,244],'角力中阿呜发现左前装甲左转慢半拍（阿呜的高光决策）','慢半拍'),
 (6,'战斗',[245,246,247],'炎狮从左后切入冲扑，洒水怪横滑、水弹打空；后撤蓄力','冲扑'),
 (6,'变形',[248,249],'机械雄狮直立变形为炎狮神将人形机甲，凝出金色大剑','直立'),
 (6,'战斗',[250,251],'突进盲区上勾拳掀翻，阿呜锁定能量核心接口','上勾拳'),
 (6,'战斗',[252,253,254,255],'守护之心共鸣，合喊“炎狮——烈焰斩！”劈中接口','烈焰斩'),
 (6,'变形',[256,257],'洒水怪倒地还原为废弃洒水车，晶石碎片弹出','碎片'),
 (6,'情感',[258,259],'阿呜被传送出来腿软，炎狮变回迷你，“太爽了”','太爽'),
 (7,'转折',[265,266,267],'翼刃兽形从天而降，切换机甲形态捏走碎片','翼刃'),
 (7,'悬念',[268,269,270,271,272,273],'翼刃致谢收走晶石，炎狮介绍敌人；翼刃摇手指后变兽形飞走','摇手指'),
 (7,'喜剧',[274,275,276,277,278],'阿呜催抢回，炎狮“我不会飞啊”','飞'),
 (7,'悬念',[279,280,281],'伙伴散落城市，变身器浮现模糊图腾（下集伏笔）','图腾'),
]


def build(script: Path | None = None, manual: dict | None = None, extra_speakers: set[str] | None = None,
          legacy_names: bool = True) -> dict:
    """script/manual 省略时为 EP02（人工层用本文件常量）。"""
    if script is None:
        script = SCRIPT
        manual = {'dialogue_overrides': MANUAL_DIALOGUE, 'implied_dialogue': IMPLIED_DIALOGUE,
                  'events': [dict(scene=sc, type=ty, line_nos=ln, summary=su, anchor_term=an) for sc, ty, ln, su, an in EVENTS]}
    manual = manual or {}
    md = {int(k): v for k, v in (manual.get('dialogue_overrides') or {}).items()}
    parsed = parse_script(script, extra_speakers, legacy_names=legacy_names)
    raw = script.read_bytes()
    line_scene = {l['line_no']: l['scene'] for l in parsed['lines']}
    dialogue = []
    n = 0
    for ln in parsed['lines']:
        if ln['kind'] != 'dialogue':
            continue
        man = md.get(ln['line_no'])
        if man and man['action'] == 'reject':
            continue
        parts = man['parts'] if man and man['action'] == 'split' else [{'speaker': ln['speaker'], 'spoken': ln['spoken']}]
        for k, part in enumerate(parts):
            n += 1
            dialogue.append({
                'id': f'D{n:03d}', 'line_no': ln['line_no'], 'scene': ln['scene'],
                'speaker_raw': ln['speaker'],
                'speaker': (man or {}).get('speaker_resolved') or part['speaker'],
                'delivery': ln['delivery'], 'offscreen_or_inner': ln['offscreen'],
                'raw': ln['raw'], 'spoken': part['spoken'], 'norm': norm(part['spoken']),
                'chars': cjk_len(part['spoken']),
                'est_seconds_at_3_5cps_plus_pause': round(cjk_len(part['spoken']) / 3.5 + 0.5, 1),
                'source': 'program_parse+manual' if man else 'program_parse',
                'manual_note': (man or {}).get('reason'),
            })
    for imp in manual.get('implied_dialogue') or []:
        n += 1
        dialogue.append({'id': f'D{n:03d}', 'line_no': imp['line_no'], 'scene': imp.get('scene', line_scene.get(imp['line_no'])), 'speaker_raw': None,
                         'speaker': imp['speaker'], 'delivery': imp.get('delivery', '喊话（动作段内）'), 'offscreen_or_inner': bool(imp.get('offscreen', False)),
                         'raw': None, 'spoken': imp['spoken'], 'norm': norm(imp['spoken']), 'chars': cjk_len(imp['spoken']),
                         'est_seconds_at_3_5cps_plus_pause': round(cjk_len(imp['spoken']) / 3.5 + 0.5, 1),
                         'source': 'manual', 'manual_note': imp['reason'], 'implied': True})
    # 按行号稳定排序后重新编号（隐含喊话插回原位置）
    dialogue.sort(key=lambda d: (d['line_no'], d['id']))
    for i, d in enumerate(dialogue, 1):
        d['id'] = f'D{i:03d}'
    events = [{'id': f'E{i:02d}', 'scene': e['scene'], 'type': e['type'], 'line_nos': e['line_nos'], 'summary': e['summary'],
               'anchor_term': e['anchor_term'], 'source': e.get('source', 'manual')} for i, e in enumerate(manual.get('events') or [], 1)]
    scenes = parsed['scenes']
    for s in scenes:
        s['dialogue_count'] = sum(1 for d in dialogue if d['scene'] == s['scene'])
        s['dialogue_chars'] = sum(d['chars'] for d in dialogue if d['scene'] == s['scene'])
        s['source'] = 'program_parse'
    out = {
        'script_file': script.name, 'script_sha256': hashlib.sha256(raw).hexdigest(),
        'scenes': scenes, 'dialogue': dialogue, 'events': events,
        'lines': parsed['lines'],
        'counts': {
            'scenes': len(scenes),
            'dialogue_lines_in_script_program_parsed': sum(1 for l in parsed['lines'] if l['kind'] == 'dialogue'),
            'dialogue_entries_final': len(dialogue),
            'dialogue_chars': sum(d['chars'] for d in dialogue),
            'events': len(events),
            'events_by_type': {t: sum(1 for e in events if e['type'] == t) for t in sorted({e['type'] for e in events})},
            'action_lines': sum(1 for l in parsed['lines'] if l['kind'] == 'action'),
        },
    }
    if script != SCRIPT:   # 新剧本附加信息（EP02 输出保持与旧版逐字节一致）
        out['script_path'] = _rel(script)
        out['unknown_speakers'] = parsed['unknown_speakers']
        out['speaker_roster'] = parsed['roster']
        out['colon_action_lines'] = parsed.get('colon_action_lines', [])
    return out


def _rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except ValueError:
        return str(Path(p).resolve())


def out_dir(episode: str) -> Path:
    return OUT if episode == 'EP02' else ROOT / 'output' / f'baseline_{episode}'


def write_baseline(b: dict, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    (out / 'SCRIPT_BASELINE.json').write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding='utf-8')
    (out / 'DIALOGUE_BASELINE.json').write_text(json.dumps({'script_sha256': b['script_sha256'], 'dialogue': b['dialogue']}, ensure_ascii=False, indent=2), encoding='utf-8')
    (out / 'KEY_EVENTS.json').write_text(json.dumps({'script_sha256': b['script_sha256'], 'events': b['events']}, ensure_ascii=False, indent=2), encoding='utf-8')


def build_states(episode: str, manual: dict, states_from: Path) -> dict:
    """从上一集状态库继承，叠加本集人工新增状态/修订；记录继承来源与哈希。"""
    S = json.loads(states_from.read_text(encoding='utf-8'))
    S['_meta'] = dict(S['_meta'])
    S['_meta']['episode'] = episode
    S['_meta']['inherited_from'] = {'path': _rel(states_from), 'sha256': hashlib.sha256(states_from.read_bytes()).hexdigest()}
    S['_meta']['title'] = f'{episode} 角色多形态状态注册表（继承 {S["_meta"]["inherited_from"]["path"]} + 本集新增，临时）'
    new = manual.get('new_states') or {}
    S['states'].update(new)
    for a in manual.get('state_amendments') or []:
        S['states'][a['state_id']][a['field']] = a['new']
    S['_meta']['episode_additions'] = {'new_states': sorted(new), 'amendments': manual.get('state_amendments') or [],
                                       'notes': manual.get('state_notes') or []}
    return S


def report_md(episode: str, b: dict, manual: dict, S: dict | None) -> str:
    c = b['counts']
    L = [f'# {episode} 剧本基线报告（自动生成 + 人工判定层）', '',
         f'- 剧本：`{b.get("script_path", b["script_file"])}`（sha256 `{b["script_sha256"][:12]}…`，原文未改动）',
         f'- 生成：`python run_pipeline.py baseline --episode {episode} --script {b.get("script_path", b["script_file"])}`',
         '- 来源标签：`program_parse`=程序解析；`program_parse(generic_speaker)`=通用“名字：台词”规则识别、说话者不在名单中；`program_parse+manual`=人工修正；`manual`=人工判定', '',
         '## 总量', '| 项 | 数值 |', '|---|---|',
         f'| 场次 | {c["scenes"]} |', f'| 程序解析对白行 | {c["dialogue_lines_in_script_program_parsed"]} |',
         f'| 最终对白条目 | {c["dialogue_entries_final"]}（D001–D{c["dialogue_entries_final"]:03d}） |',
         f'| 对白总字数 | {c["dialogue_chars"]} |', f'| 动作描述行 | {c["action_lines"]} |',
         f'| 关键事件 | {c["events"]}（{"、".join(f"{k}{v}" for k, v in c["events_by_type"].items()) or "未标注"}；**manual**） |', '']
    L += ['## 各场', '| 场 | 时 | 景 | 对白条数 | 字数 |', '|---|---|---|---|---|']
    for s in b['scenes']:
        L.append(f'| {s["scene"]} | {s["meta"].get("time","")} | {s["meta"].get("location","")} | {s["dialogue_count"]} | {s["dialogue_chars"]} |')
    L += ['', '## 说话者校验']
    us = b.get('unknown_speakers') or {}
    L.append('- 不在名单中的说话者（已按通用规则记为对白，需确认）：' + ('；'.join(f'{k}（L{",".join(map(str, v))}）' for k, v in us.items()) if us else '无'))
    ca = b.get('colon_action_lines') or []
    L.append(f'- 含冒号但判为动作行（未当对白，请人工确认没有漏台词）{len(ca)} 条' + ('：' if ca else ''))
    L += [f'  - L{x["line_no"]}：{x["text"]}' for x in ca]
    rv = [l for l in b['lines'] if l.get('needs_review')]
    L += [f'- needs_review 行 {len(rv)} 条：'] + [f'  - L{l["line_no"]}：{l["review_reason"]}' for l in rv]
    L += ['', '## 人工判定（对白）']
    for k, v in (manual.get('dialogue_overrides') or {}).items():
        L.append(f'- L{k}：{v["action"]} —— {v.get("reason","")}')
    for imp in manual.get('implied_dialogue') or []:
        L.append(f'- L{imp["line_no"]} 补隐含可听对白 {imp["speaker"]}「{imp["spoken"]}」—— {imp["reason"]}')
    if not (manual.get('dialogue_overrides') or manual.get('implied_dialogue')):
        L.append('- 无')
    L += ['', '## 关键事件（人工判定）', '| ID | 场 | 类型 | 行 | 摘要 |', '|---|---|---|---|---|']
    for e in b['events']:
        L.append(f'| {e["id"]} | {e["scene"]} | {e["type"]} | {",".join(map(str, e["line_nos"]))} | {e["summary"]} |')
    if not b['events']:
        L.append('| — | — | — | — | **未标注关键事件**：04 分段的事件覆盖检查将为空，正式生产前须人工补充 |')
    if S:
        ad = S['_meta'].get('episode_additions', {})
        L += ['', '## 状态库', f'- 继承：`{S["_meta"]["inherited_from"]["path"]}`（sha256 `{S["_meta"]["inherited_from"]["sha256"][:12]}…`）',
              f'- 本集新增状态（临时）：{", ".join(ad.get("new_states", [])) or "无"}']
        for n_ in ad.get('notes', []):
            L.append(f'- {n_}')
    if manual.get('notes'):
        L += ['', '## 剧本疑点 / 待用户决定'] + [f'- {x}' for x in manual['notes']]
    return '\n'.join(L) + '\n'


def build_episode(episode: str, script: Path, manual_path: Path | None = None, states_from: Path | None = None,
                  out: Path | None = None, project_id: str | None = None) -> dict:
    if not re.fullmatch(r'[A-Za-z0-9_\-]+', episode):
        raise ValueError('episode 只能含字母数字下划线横线')
    script = Path(script)
    if not script.exists():
        raise FileNotFoundError(f'剧本不存在：{script}')
    if project_id is None and episode == 'EP02' and script.resolve() == SCRIPT.resolve() and manual_path is None:
        if out is not None and Path(out).resolve() != OUT.resolve():
            raise ValueError('EP02 基准固定输出到 output/baseline/')
        b = build(); write_baseline(b, OUT)
        return {'episode': episode, 'out': str(OUT), 'counts': b['counts']}
    if manual_path is None and project_id is None:
        cand = ROOT / 'episodes' / episode / 'config' / 'baseline_manual.json'
        manual_path = cand if cand.exists() else None
    manual = json.loads(Path(manual_path).read_text(encoding='utf-8')) if manual_path else {}
    states_from = Path(states_from) if states_from else OUT / 'CHARACTER_STATES.json'
    S = build_states(episode, manual, states_from)
    extra = {st['character'] for st in S['states'].values()} | {a for st in S['states'].values() for a in st.get('aliases', []) if '(' not in a}
    b = build(script, manual, extra, legacy_names=project_id is None)
    if project_id is not None:
        b['project_id'] = project_id
    b['manual_file'] = _rel(manual_path) if manual_path else None
    b['states_inherited_from'] = S['_meta']['inherited_from']
    out = Path(out) if out is not None else out_dir(episode)
    write_baseline(b, out)
    (out / 'CHARACTER_STATES.json').write_text(json.dumps(S, ensure_ascii=False, indent=2), encoding='utf-8')
    (out / 'BASELINE_REPORT.md').write_text(report_md(episode, b, manual, S), encoding='utf-8')
    return {'episode': episode, 'out': str(out), 'counts': b['counts'], 'unknown_speakers': b.get('unknown_speakers'),
            'manual_file': b['manual_file']}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='生成剧本基准（场次/对白/关键事件/状态库）')
    ap.add_argument('--episode', default='EP02'); ap.add_argument('--script'); ap.add_argument('--manual'); ap.add_argument('--states-from')
    a = ap.parse_args(argv)
    if a.episode == 'EP02' and not a.script:
        OUT.mkdir(parents=True, exist_ok=True)
        b = build(); write_baseline(b, OUT)
        print(json.dumps(b['counts'], ensure_ascii=False, indent=2)); return
    if not a.script:
        ap.error('新剧集必须提供 --script')
    r = build_episode(a.episode, Path(a.script), Path(a.manual) if a.manual else None, Path(a.states_from) if a.states_from else None)
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
