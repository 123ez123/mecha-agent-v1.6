"""Run 目录管理：init / export / import(+校验+provenance) / qc / report / finalize / api-generate。

每个 run 完全独立：output/runs/<run_id>/
  run.json                 —— run 配置（scope、创建时间）
  states/CHARACTER_STATES.json  —— 本 run 的状态库副本（05 阶段修订只改副本）
  packets/<stage>.packet.json / .md   —— 导出的输入包（含 packet_sha256）
  outputs/                 —— 生成工作者写 JSON 的位置（自由命名）
  imported/<stage>.json + <stage>.vN.json  —— 已通过校验的导入版本
  rejected/<stage>.<ts>.json + .errors.json —— 未通过校验的导入尝试
  provenance.jsonl         —— 每次导出/导入/QC 的记录
  qc/ reports/ final/
"""
from __future__ import annotations
import hashlib, json, os, re, shutil, datetime as dt, copy
from pathlib import Path
from typing import Any
import jsonschema
from .stages import STAGES, resolve, COMMON_SYS, QC_DIMENSIONS, QC_SEG_MIN, QC_AVG_MIN
from .skill_spec import SKILL, MUSIC_LOCK
from . import hard_qc
from . import director_policy
from . import free_combat
from .project_profile import load as load_project, from_run as project_from_run

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / 'output' / 'runs'
BASE = ROOT / 'output' / 'baseline'
EP_BASE_ROOT = ROOT / 'output'          # 新剧集基准：EP_BASE_ROOT/baseline_<EP>/
WORLD = ROOT / 'sources' / '世界观设定.docx'
SCRIPT = ROOT / 'episodes' / 'EP02' / 'script' / '第二集_失忆的英雄.txt'
SUPPLEMENT = ROOT / 'skill' / 'SKILL_SUPPLEMENT.md'
DIRECTOR_POLICY = ROOT / 'config' / 'director_v1_7.json'
CONTENT_KINDS = {'dialogue', 'action', 'transition'}

GENERIC_SYS = (
    '你是本项目的资深导演兼故事编辑，为机器可读视频制作流程的一个阶段产出 JSON。'
    '项目名称、目标观众、视觉风格、世界规则和角色状态只从本输入包获取；不得继承其他项目的角色或设定。'
    '尊重剧本原文与项目 Skill；疑点记录并提交决定，不擅改剧情、台词或事件顺序。'
    '只输出一个合法 JSON 对象，包含 stage、run_id、input_packet_sha256 和 generator。'
)
GENERIC_TASKS = {
    '02_emotion_relations': '给出情绪弧线与人物关系变化，引用剧本行号和事件 ID；若有喜剧桥段再说明机制与节奏，没有则 comedy_beats 写空数组。',
    '03_duration_estimate': '按对白字数、换气/反应停顿、动作与镜头完成时间逐场估算；总时长由本项目剧本和世界观决定，不套用其他项目的集长。',
    '04_segmentation': '按戏剧动作切分独立 4–15 秒整数片段；行号连续覆盖，对白 ID 各一次且顺序不变；复杂动作/密集对白优先短段。同场地点/时间或闪回变化使用 transition_in 标注。',
    '07_prompts': '严格按本项目 Skill 的固定区块顺序和补充规则写完整独立中文提示词。dialogue_ids/characters 与分段一致；使用本项目角色状态、世界观、参考资产与视觉风格。每个 CUT 写时码、景别、FOV/焦距、俯仰、机位坐标与运动；场地写空间坐标、边界、场景物。比例按本项目状态库核算，台词逐字准确，声音写无 BGM 硬锁。',
    '08_director_qc': '独立导演 QC：仅依据本项目世界观、剧本、状态库和最终提示词按 10 维度逐段评分。硬 QC 的空间人工核对项须在 spatial_manual_review 中逐段确认并写依据；发现矛盾如实扣分或阻断。',
}


def stage_spec(stage: str, profile: dict | None) -> dict:
    if profile is None:
        return STAGES[stage]
    spec = copy.deepcopy(STAGES[stage])
    spec['task'] = GENERIC_TASKS.get(stage, spec['task'])
    if stage == '08_director_qc':
        required = spec['schema']['properties']['segments']['items']['properties']['scores']['required']
        required[required.index('人物机甲比例一致性')] = '角色与场景比例一致性'
    return spec


def run_stage_spec(stage: str, cfg: dict) -> dict:
    return director_policy.apply_spec(stage_spec(stage, project_from_run(cfg)), stage,
                                      cfg.get('director_policy'))


def qc_dimensions(profile: dict | None) -> list[str]:
    return [d if d != '人物机甲比例一致性' or profile is None else '角色与场景比例一致性' for d in QC_DIMENSIONS]


class PipelineError(RuntimeError):
    pass


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def sha(obj: Any) -> str:
    if isinstance(obj, (bytes, bytearray)):
        return hashlib.sha256(obj).hexdigest()
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def rj(p: Path, default=None):
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default


def wj(p: Path, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def run_dir(run_id: str) -> Path:
    if not re.fullmatch(r'[A-Za-z0-9_\-]+', run_id):
        raise PipelineError('run_id 只能含字母数字下划线横线')
    return RUNS / run_id


def log(run_id: str, rec: dict):
    rec = {'ts': now(), **rec}
    with (run_dir(run_id) / 'provenance.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def base_dir(episode: str = 'EP02', project: dict | None = None) -> Path:
    """旧项目沿用基准路径；新项目按 project_id 和 episode 双重隔离。"""
    if not re.fullmatch(r'[A-Za-z0-9_\-]+', episode or ''):
        raise PipelineError('episode 只能含字母数字下划线横线')
    if project is not None:
        return ROOT / 'output' / 'projects' / project['id'] / f'baseline_{episode}'
    return BASE if episode == 'EP02' else EP_BASE_ROOT / f'baseline_{episode}'


def script_path(episode: str = 'EP02', project: dict | None = None) -> Path:
    if project is None and episode == 'EP02':
        return SCRIPT
    b = rj(base_dir(episode, project) / 'SCRIPT_BASELINE.json')
    if not b or not b.get('script_path'):
        raise PipelineError(f'剧集 {episode} 尚无基准，先运行：python run_pipeline.py baseline --episode {episode} --script <剧本路径>')
    p = Path(b['script_path'])
    return p if p.is_absolute() else ROOT / p


def baseline(episode: str = 'EP02', project: dict | None = None) -> dict:
    bd = base_dir(episode, project)
    b = rj(bd / 'SCRIPT_BASELINE.json')
    if not b:
        raise PipelineError(f'缺少 {bd.relative_to(ROOT) if ROOT in bd.parents else bd}/SCRIPT_BASELINE.json，请先运行 python run_pipeline.py baseline --episode {episode} --script <剧本路径>')
    if project is not None and b.get('project_id') != project['id']:
        raise PipelineError('基准项目 ID 与项目配置不一致')
    if project is not None and (b.get('project_profile') != str(project['path']) or
                                b.get('project_profile_sha256') != sha(project['path'].read_bytes())):
        raise PipelineError('项目配置与基准建立时不同；请重新生成该项目 baseline')
    if project is not None:
        current = {kind: sha(path.read_bytes()) for kind, path in project['paths'].items()}
        if b.get('project_material_hashes') != current:
            raise PipelineError('项目世界观/Skill/状态种子已变化；请重新生成该项目 baseline')
    if b['script_sha256'] != sha(script_path(episode, project).read_bytes()):
        raise PipelineError('剧本已变化，baseline 失效，请重新生成 baseline 并人工复核')
    return b


def build_baseline(episode: str, script: str, manual: str | None = None, states_from: str | None = None,
                   project: str | None = None) -> dict:
    """旧项目沿用 EP02 状态源；新项目只接受属于自身的状态源。"""
    from . import baseline as BL
    profile = load_project(project) if project else None
    seed = profile['paths']['states_seed'] if profile else BASE / 'CHARACTER_STATES.json'
    state_source = Path(states_from) if states_from else seed
    state_doc = rj(state_source)
    if profile and (not isinstance(state_doc, dict) or state_doc.get('_meta', {}).get('project') != profile['id']):
        raise PipelineError(f'状态库不属于项目 {profile["id"]}：{state_source}')
    result = BL.build_episode(episode, Path(script), Path(manual) if manual else None,
                              state_source, out=base_dir(episode, profile),
                              project_id=profile['id'] if profile else None)
    if profile:
        bp = base_dir(episode, profile) / 'SCRIPT_BASELINE.json'
        data = rj(bp)
        data.update(project_profile=str(profile['path']), project_profile_sha256=sha(profile['path'].read_bytes()),
                    project_material_hashes={kind: sha(path.read_bytes()) for kind, path in profile['paths'].items()})
        wj(bp, data)
    return result


def episode_of(run_id: str) -> str:
    return cfg_of(run_id).get('episode', 'EP02')


def world_text(path: Path = WORLD) -> str:
    if path.suffix.lower() in ('.txt', '.md'):
        return path.read_text(encoding='utf-8-sig')
    from docx import Document
    from docx.oxml.ns import qn
    d = Document(path)
    # python-docx Paragraph.text omits w:ins descendants. Read final-display
    # text without accepting/rejecting revisions or changing the source DOCX.
    def visible_text(node):
        if node.tag in (qn('w:del'), qn('w:moveFrom')):
            return ''
        if node.tag == qn('w:t'):
            return node.text or ''
        if node.tag == qn('w:tab'):
            return '\t'
        if node.tag in (qn('w:br'), qn('w:cr')):
            return '\n'
        return ''.join(visible_text(child) for child in node)
    paragraphs = d._element.body.xpath('.//w:p[not(ancestor::w:tbl) and not(ancestor::w:del) and not(ancestor::w:moveFrom)]')
    parts = [text for p in paragraphs if (text := visible_text(p)).strip()]
    for t in d.tables:
        parts.extend(' | '.join('\n'.join(visible_text(p._p) for p in c.paragraphs).strip() for c in r.cells) for r in t.rows)
    return '\n'.join(parts)


def parse_scope(scope: str, b: dict) -> list[int]:
    """返回范围内的内容行号。scope: full | scene:1,2 | lines:6-17"""
    content = [l for l in b['lines'] if l['kind'] in CONTENT_KINDS]
    if scope == 'full':
        return [l['line_no'] for l in content]
    if scope.startswith('scene:'):
        sc = {int(x) for x in scope[6:].split(',')}
        return [l['line_no'] for l in content if l['scene'] in sc]
    if scope.startswith('lines:'):
        a, c = map(int, scope[6:].split('-'))
        return [l['line_no'] for l in content if a <= l['line_no'] <= c]
    raise PipelineError('scope 格式：full | scene:1,2 | lines:6-17')


SPATIAL_RULES = 'v1.4'


def init_run(run_id: str, scope: str = 'full', note: str = '', episode: str = 'EP02', script: str | None = None,
             spatial_strict: bool = True, project: str | None = None) -> dict:
    """episode/script：按项目建立基准；新项目传 --project，旧项目路径保持不变。
    spatial_strict=True（默认，v1.2 起）：提示词必须写机器可读空间声明，缺失即硬 QC 不合格。"""
    d = run_dir(run_id)
    profile = load_project(project) if project else None
    if (d / 'run.json').exists():
        raise PipelineError(f'run {run_id} 已存在（每个 run 独立，不覆盖；如需重来请换 run_id）')
    if script is not None:
        sp = Path(script)
        if not sp.exists():
            raise PipelineError(f'剧本不存在：{script}')
        if not (base_dir(episode, profile) / 'SCRIPT_BASELINE.json').exists():
            build_baseline(episode, str(sp), project=project)
        elif sha(sp.read_bytes()) != sha(script_path(episode, profile).read_bytes()):
            raise PipelineError(f'{episode} 已有基准，但 --script 与基准登记的剧本内容不同；请先重新生成基准并人工复核')
    b = baseline(episode, profile)
    lines = parse_scope(scope, b)
    for sub in ('packets', 'outputs', 'imported', 'rejected', 'qc', 'reports', 'final', 'states'):
        (d / sub).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base_dir(episode, profile) / 'CHARACTER_STATES.json', d / 'states' / 'CHARACTER_STATES.json')
    spath = script_path(episode, profile)
    skill_path = profile['paths']['skill'] if profile else SKILL
    world_path = profile['paths']['world'] if profile else WORLD
    cfg = {'run_id': run_id, 'episode': episode, 'script_path': str(spath.relative_to(ROOT)) if ROOT in spath.resolve().parents else str(spath),
           'scope': scope, 'content_lines': lines, 'created_at': now(), 'note': note,
           'spatial_rules': SPATIAL_RULES if spatial_strict else 'legacy', 'spatial_strict': bool(spatial_strict),
           'script_sha256': b['script_sha256'], 'skill_sha256': sha(skill_path.read_bytes()),
           'world_sha256': sha(world_path.read_bytes()), 'aspect_ratio': '16:9', 'bound_assets': {}}
    if profile:
        cfg.update(project_id=profile['id'], project_profile=str(profile['path']),
                   project_profile_sha256=sha(profile['path'].read_bytes()),
                   supplement_sha256=sha(profile['paths']['supplement'].read_bytes()))
    elif DIRECTOR_POLICY.exists():
        # Copy the policy into new runs, so later edits cannot silently change
        # a production already planned or reviewed. Foreign projects opt in separately.
        cfg['director_policy'] = rj(DIRECTOR_POLICY)
        reference = SKILL.parent / 'references' / 'DIRECTOR_V1_7.md'
        if reference.exists():
            cfg['director_policy_reference'] = reference.read_text(encoding='utf-8')
    wj(d / 'run.json', cfg)
    log(run_id, {'event': 'init', 'episode': episode, 'scope': scope, 'content_lines': len(lines), 'spatial_strict': bool(spatial_strict)})
    return cfg


def cfg_of(run_id: str) -> dict:
    c = rj(run_dir(run_id) / 'run.json')
    if not c:
        raise PipelineError(f'run {run_id} 不存在，先 init')
    return c


def imported(run_id: str, stage: str) -> dict | None:
    return rj(run_dir(run_id) / 'imported' / f'{stage}.json')


def states_of(run_id: str) -> dict:
    return rj(run_dir(run_id) / 'states' / 'CHARACTER_STATES.json')


def scoped_baseline(run_id: str) -> dict:
    c = cfg_of(run_id); b = baseline(c.get('episode', 'EP02'), project_from_run(c))
    ls = set(c['content_lines'])
    return {'dialogue': [d for d in b['dialogue'] if d['line_no'] in ls],
            'events': [e for e in b['events'] if set(e['line_nos']) & ls],
            'scenes': sorted({l['scene'] for l in b['lines'] if l['line_no'] in ls})}


def numbered_script(lines_filter: set[int] | None = None, episode: str = 'EP02', project: dict | None = None) -> str:
    out = []
    for i, l in enumerate(script_path(episode, project).read_text(encoding='utf-8-sig').splitlines(), 1):
        if l.strip() and (lines_filter is None or i in lines_filter):
            out.append(f'L{i:03d}｜{l}')
    return '\n'.join(out)


def export_packet(run_id: str, stage: str, segments: list[int] | None = None) -> dict:
    stage = resolve(stage); c = cfg_of(run_id); profile = project_from_run(c); spec = run_stage_spec(stage, c)
    system_prompt = (GENERIC_SYS + f'当前项目：{profile["title"]}；目标观众：{profile["audience"]}；视觉风格：{profile["visual_style"]}。') if profile else COMMON_SYS
    skill_path = profile['paths']['skill'] if profile else SKILL
    world_path = profile['paths']['world'] if profile else WORLD
    supplement_path = profile['paths']['supplement'] if profile else SUPPLEMENT
    ups = {}
    for dep in spec['deps']:
        u = imported(run_id, dep)
        if u is None:
            raise PipelineError(f'阶段 {stage} 依赖 {dep}，尚未导入通过')
        ups[dep] = u
    sb = scoped_baseline(run_id)
    packet = {
        'packet_version': '1.0', 'stage': stage, 'stage_title': spec['title'], 'run_id': run_id, 'exported_at': now(),
        'scope': c['scope'], 'scope_content_lines': c['content_lines'], 'target_segments': segments,
        'system_prompt': system_prompt, 'task': spec['task'],
        'hard_rules_summary': {
            'max_seconds_per_segment': 15, 'min_seconds_per_segment': 4, 'integer_seconds': True,
            'music_lock_sentence': MUSIC_LOCK, 'dialogue_speed_cps': '3–4 字/秒（硬上限 4 字/秒，换人停顿≥0.3s）',
            'aspect_ratio': c['aspect_ratio'], 'bound_assets': c['bound_assets'] or '无（不得出现任何 @image/@video/@audio 标签）'},
        'materials': {
            'worldview_text': world_text(world_path),
            'episode': c.get('episode', 'EP02'),
            'script_full_numbered': numbered_script(episode=c.get('episode', 'EP02'), project=profile),
            'script_scope_numbered': numbered_script(set(c['content_lines']), c.get('episode', 'EP02'), profile),
            'skill_v2_full_text': skill_path.read_text(encoding='utf-8'),
            'skill_supplement_full_text': supplement_path.read_text(encoding='utf-8') if supplement_path.exists() else '',
            'character_states': states_of(run_id),
            'dialogue_baseline_in_scope': sb['dialogue'],
            'key_events_in_scope': sb['events'],
        },
        'upstream_outputs': ups,
        'upstream_hashes': {k: sha(v) for k, v in ups.items()},
        'output_schema': spec['schema'],
        'output_instructions': f'把 JSON 写入 output/runs/{run_id}/outputs/{stage}.json，然后运行：python run_pipeline.py import --run {run_id} --stage {stage} --file output/runs/{run_id}/outputs/{stage}.json --generator "<你的身份>"',
    }
    if profile:
        packet['materials']['project'] = {'id': profile['id'], 'title': profile['title'],
                                          'audience': profile['audience'], 'visual_style': profile['visual_style']}
    if c.get('director_policy'):
        packet['materials']['director_policy'] = c['director_policy']
        packet['materials']['director_policy_reference'] = c.get('director_policy_reference', '')
    if stage == '08_director_qc':
        packet['review_snapshot'] = review_snapshot(run_id)
    packet['packet_sha256'] = sha({k: v for k, v in packet.items() if k != 'exported_at'})
    d = run_dir(run_id)
    wj(d / 'packets' / f'{stage}.packet.json', packet)
    md = [f'# 输入包 {stage}（{spec["title"]}） run={run_id}', f'packet_sha256: `{packet["packet_sha256"]}`', '',
          '## System prompt', system_prompt, '', '## 任务', spec['task'], '',
          '## 硬规则摘要', '```json', json.dumps(packet['hard_rules_summary'], ensure_ascii=False, indent=1), '```',
          f'## 本 run 范围内剧本（{c.get("episode", "EP02")}，带行号）', '```', packet['materials']['script_scope_numbered'], '```',
          '## 范围内对白基准', '```json', json.dumps(sb['dialogue'], ensure_ascii=False, indent=1), '```',
          '## 范围内关键事件', '```json', json.dumps(sb['events'], ensure_ascii=False, indent=1), '```',
          '## 上游阶段输出', '```json', json.dumps(ups, ensure_ascii=False, indent=1), '```',
          '## 输出 JSON Schema', '```json', json.dumps(spec['schema'], ensure_ascii=False, indent=1), '```',
          '## 完整材料', '世界观全文、剧本全文、Skill V2 全文、SKILL_SUPPLEMENT 全文与状态库全文见同目录 .packet.json 的 materials 字段（必须全部阅读）。',
          '', '## 输出方式', packet['output_instructions']]
    (d / 'packets' / f'{stage}.packet.md').write_text('\n'.join(md), encoding='utf-8')
    log(run_id, {'event': 'export', 'stage': stage, 'packet_sha256': packet['packet_sha256'], 'upstream_hashes': packet['upstream_hashes']})
    return {'packet': str(d / 'packets' / f'{stage}.packet.json'), 'packet_sha256': packet['packet_sha256']}


# ---------------- 语义校验 ----------------

def _segments(run_id):
    s = imported(run_id, '04_segmentation')
    return s['segments'] if s else []


def _actor_endpoint_errors(i, chars, s):
    errors = []
    # One logical actor must have a state at each endpoint, including
    # when offscreen. Explicit transformations may change its state ID
    # (or name); they must not force two forms to exist simultaneously.
    actor_parent = {}
    def actor(state_id):
        name = state_id.split('::', 1)[0]
        while name in actor_parent:
            name = actor_parent[name]
        return name
    for transition in s['transitions']:
        before, after = actor(transition['from']), actor(transition['to'])
        if before != after:
            actor_parent[after] = before
    for side in ('start_state', 'end_state'):
        keys = set(s[side])
        present = {actor(k) for k in keys}
        missing = sorted({actor(k) for k in chars} - present)
        if missing:
            errors.append(f'片段{i} {side} 缺少出场角色状态 {missing}；画外/遮挡也须记录去向，变形按transitions记录实际形态')
    # Coverage alone cannot prove a declared form change. For the
    # unambiguous one-form-at-each-end case, require a directed path;
    # an inverse declaration must not authorize the forward change.
    edges = {}
    for transition in s['transitions']:
        edges.setdefault(transition['from'], set()).add(transition['to'])
    for identity in {actor(k) for k in chars}:
        starts = [k for k in s['start_state'] if actor(k) == identity]
        ends = [k for k in s['end_state'] if actor(k) == identity]
        if len(starts) != 1 or len(ends) != 1 or starts == ends:
            continue
        reachable, pending = set(), [starts[0]]
        while pending:
            current = pending.pop()
            if current in reachable:
                continue
            reachable.add(current)
            pending.extend(edges.get(current, set()) - reachable)
        if ends[0] not in reachable:
            errors.append(f'片段{i} 首末形态 {starts[0]}→{ends[0]} 缺少有向transitions路径；反向声明不能代替实际变化')
    return errors


def validate_semantic(run_id: str, stage: str, doc: dict) -> tuple[list[str], list[str]]:
    E, W = [], []
    c = cfg_of(run_id); profile = project_from_run(c); b = baseline(c.get('episode', 'EP02'), profile); sb = scoped_baseline(run_id)
    ls = c['content_lines']; lset = set(ls)
    st = states_of(run_id)['states']
    line_scene = {l['line_no']: l['scene'] for l in b['lines']}
    did = {d['id']: d for d in b['dialogue']}
    eids = {e['id'] for e in b['events']}
    if stage == '01_script_analysis':
        got = {s['scene'] for s in doc['scenes']}
        if set(sb['scenes']) - got:
            E.append(f'缺少场次分析：{sorted(set(sb["scenes"]) - got)}')
        for s in doc['scenes']:
            for bt in s['beats']:
                bad = [x for x in bt['line_nos'] if x not in line_scene]
                if bad:
                    E.append(f'场{s["scene"]} 节拍引用不存在的行号 {bad}')
        covered = {x for s in doc['scenes'] for bt in s['beats'] for x in bt['line_nos']}
        miss = [x for x in ls if x not in covered]
        if len(miss) > 0.2 * len(ls):
            W.append(f'节拍未引用的内容行较多（{len(miss)}/{len(ls)}），如 {miss[:8]}')
    elif stage == '02_emotion_relations':
        for r in doc['relationships']:
            for e in r['event_ids']:
                if e not in eids: E.append(f'关系引用未知事件 {e}')
        for cb in doc['comedy_beats']:
            if cb['event_id'] not in eids: E.append(f'喜剧桥段引用未知事件 {cb["event_id"]}')
    elif stage == '03_duration_estimate':
        tot = sum(p['total_seconds'] for p in doc['per_scene'])
        if abs(tot - doc['total_seconds']) > 1:
            E.append(f'逐场合计 {tot} ≠ total_seconds {doc["total_seconds"]}')
        for p in doc['per_scene']:
            s_ = p['dialogue_seconds'] + p['action_seconds'] + p['pause_seconds']
            if abs(s_ - p['total_seconds']) > 1:
                E.append(f'场{p["scene"]} 分项和 {s_} ≠ total {p["total_seconds"]}')
            chars = sum(d['chars'] for d in sb['dialogue'] if d['scene'] == p['scene'])
            if chars and p['dialogue_seconds'] < chars / 4 - 0.5:
                E.append(f'场{p["scene"]} 对白 {chars} 字，按 4 字/秒至少 {chars/4:.0f}s，估算只有 {p["dialogue_seconds"]}s')
    elif stage == '04_segmentation':
        segs = doc['segments']
        if [s['id'] for s in segs] != list(range(1, len(segs) + 1)):
            E.append('片段 id 必须从 1 连续编号')
        covered = []
        for s in segs:
            rng = [x for x in ls if s['line_start'] <= x <= s['line_end']]
            if s['line_start'] not in lset or s['line_end'] not in lset:
                E.append(f'片段{s["id"]} 起止行 {s["line_start"]}-{s["line_end"]} 不是范围内的内容行')
            if any(line_scene.get(x) != s['scene'] for x in rng):
                E.append(f'片段{s["id"]} 跨场或场次标注错误')
            covered += rng
            for d in s['dialogue_ids']:
                if d not in did: E.append(f'片段{s["id"]} 未知对白 {d}')
                elif not (s['line_start'] <= did[d]['line_no'] <= s['line_end']):
                    E.append(f'片段{s["id"]} 对白 {d}（L{did[d]["line_no"]}）不在本段行号范围内')
            exp = [d['id'] for d in sb['dialogue'] if s['line_start'] <= d['line_no'] <= s['line_end']]
            if exp != s['dialogue_ids']:
                E.append(f'片段{s["id"]} dialogue_ids 应为 {exp}（行号范围内全部对白、按序），实际 {s["dialogue_ids"]}')
            need = sum(did[d]['chars'] / 4 for d in s['dialogue_ids'] if d in did) + 0.3 * max(0, len(s['dialogue_ids']) - 1)
            if need > s['seconds']:
                E.append(f'片段{s["id"]} 对白至少需 {need:.1f}s（4字/秒），超过 {s["seconds"]}s —— 须拆段')
            elif sum(did[d]['chars'] / 3.5 + 0.5 for d in s['dialogue_ids'] if d in did) > s['seconds']:
                W.append(f'片段{s["id"]} 按 3.5字/秒+0.5s停顿估算对白已超过 {s["seconds"]}s，偏紧')
            for e in s['event_ids']:
                if e not in eids: E.append(f'片段{s["id"]} 未知事件 {e}')
            for ch in s['characters']:
                if ch not in st: E.append(f'片段{s["id"]} 状态 {ch} 不在本 run 状态库（若需新增，请在 05 阶段 new_states 中定义并先导入 05——注意 05 依赖 04，可先用已有状态）')
        if covered != ls:
            dup = sorted({x for x in covered if covered.count(x) > 1})
            miss = [x for x in ls if x not in covered]
            E.append(f'行号覆盖不完整/重叠/乱序：缺 {miss[:10]}，重复 {dup[:10]}')
        seen_fb = set()
        for j, s in enumerate(segs):
            tr = s.get('transition_in')
            if not tr:
                continue
            prev_s = segs[j - 1] if j else None
            if prev_s is None or prev_s['scene'] != s['scene']:
                W.append(f'片段{s["id"]} transition_in 位于场首（换场本来就不校验首末帧），可删除')
            if tr['kind'] == 'flashback':
                seen_fb.add(s['scene'])
            if tr['kind'] == 'flashback_end' and s['scene'] not in seen_fb:
                E.append(f'片段{s["id"]} transition_in=flashback_end，但本场之前没有 flashback 开始段')
        evc = {e for s in segs for e in s['event_ids']}
        miss_e = [e['id'] for e in sb['events'] if e['id'] not in evc]
        if miss_e:
            E.append(f'关键事件未分配到任何片段：{miss_e}')
    elif stage == '05_asset_states':
        used = {ch for s in _segments(run_id) for ch in s['characters']}
        all_ids = set(st) | set(doc['new_states'])
        if used - set(doc['states_used']):
            E.append(f'states_used 漏掉分段中使用的状态：{sorted(used - set(doc["states_used"]))}')
        for x in doc['states_used']:
            if x not in all_ids: E.append(f'状态 {x} 既不在状态库也不在 new_states')
        need = ['character', 'form', 'identity', 'colors', 'features', 'reference_image', 'provisional_size', 'relative_scale', 'joints', 'weapons', 'damage', 'transform_lineage', 'required_tokens']
        for k, v in doc['new_states'].items():
            miss = [f for f in need if f not in v]
            if miss: E.append(f'new_states.{k} 缺字段 {miss}')
            if v.get('reference_image', {}).get('status') not in ('MISSING', None):
                W.append(f'new_states.{k} 参考图状态不是 MISSING，请确认实物文件存在')
        for a in doc['amendments']:
            if a['state_id'] not in all_ids: E.append(f'修订了不存在的状态 {a["state_id"]}')
    elif stage == '06_continuity':
        segs = {s['id']: s for s in _segments(run_id)}
        cs = {s['id']: s for s in doc['segments']}
        if set(cs) != set(segs):
            E.append(f'连续性规划片段与分段不一致：{sorted(set(segs) ^ set(cs))}')
        for i, s in cs.items():
            if i not in segs: continue
            chars = set(segs[i]['characters'])
            for side in ('start_state', 'end_state'):
                keys = set(s[side])
                if keys - chars - {k for t in s['transitions'] for k in (t['from'], t['to'])}:
                    E.append(f'片段{i} {side} 含未出场状态 {sorted(keys - chars)}')
            if (c.get('director_policy') or {}).get('continuity_contract', {}).get('require_actor_endpoints'):
                E.extend(_actor_endpoint_errors(i, chars, s))
            if not chars & (set(s['start_state']) | set(s['end_state'])):
                E.append(f'片段{i} 没有任何出场状态的首/末帧描述')
            for mt in s.get('mid_transitions') or []:
                if not (0 < mt['at_seconds'] < segs[i]['seconds']):
                    E.append(f'片段{i} mid_transitions 时间 {mt["at_seconds"]}s 不在本段 0–{segs[i]["seconds"]}s 内')
            nxt = cs.get(i + 1)
            anchor = s
            if nxt and segs.get(i + 1) and segs[i + 1]['scene'] == segs[i]['scene']:
                tr = segs[i + 1].get('transition_in') or nxt.get('transition_in')
                if tr and tr['kind'] in ('location', 'time', 'flashback'):
                    continue    # v1.4：同场转场/进入闪回 → 不要求末帧=首帧
                if tr and tr['kind'] == 'flashback_end':
                    # 闪回结束：与闪回开始前那一段的末帧接续
                    st_ = [j for j in range(i, 0, -1) if (segs.get(j, {}).get('transition_in') or cs.get(j, {}).get('transition_in') or {}).get('kind') == 'flashback']
                    j0 = st_[0] - 1 if st_ else None
                    if j0 is None or j0 not in cs or segs[j0]['scene'] != segs[i]['scene']:
                        continue
                    anchor = cs[j0]
                for k, v in anchor['end_state'].items():
                    if k in nxt['start_state'] and nxt['start_state'][k] != v:
                        E.append(f'片段{anchor.get("id", i)}→{i+1} 状态 {k} 末帧≠下一段首帧：{v} vs {nxt["start_state"][k]}')
                for k in nxt['start_state']:
                    if k not in anchor['end_state']:
                        ch = k.split('::')[0]
                        prev = [x for x in anchor['end_state'] if x.split('::')[0] == ch]
                        if prev and not any(t['from'] in prev and t['to'] == k for t in s['transitions'] + nxt['transitions']):
                            E.append(f'片段{i}→{i+1} {ch} 形态由 {prev} 变为 {k}，未声明 transitions')
    elif stage == '07_prompts':
        segs = {s['id']: s for s in _segments(run_id)}
        for p in doc['prompts']:
            s = segs.get(p['segment_id'])
            if not s:
                E.append(f'prompts 含未知片段 {p["segment_id"]}'); continue
            if p['dialogue_ids'] != s['dialogue_ids']:
                E.append(f'片段{s["id"]} dialogue_ids 与分段不一致')
            if sorted(p['characters']) != sorted(s['characters']):
                E.append(f'片段{s["id"]} characters 与分段不一致')
            if 'prompt_file' in p and 'prompt_text' not in p:
                f = (run_dir(run_id) / p['prompt_file']).resolve()
                if run_dir(run_id).resolve() not in f.parents or not f.exists():
                    E.append(f'片段{s["id"]} prompt_file 不存在或不在 run 目录内')
    elif stage == '08_director_qc':
        tot = []
        expected_ids = {s['id'] for s in _segments(run_id)}
        reviewed_ids = [s['segment_id'] for s in doc['segments']]
        if len(reviewed_ids) != len(set(reviewed_ids)) or set(reviewed_ids) != expected_ids:
            E.append('导演 QC 必须逐段覆盖当前分段，各一次，不得遗漏或重复')
        if doc['reviewer_independent_of_generator'] is not True:
            E.append('QC 必须由独立于生成者的工作者完成（reviewer_independent_of_generator=true）')
        g7 = (imported(run_id, '07_prompts') or {}).get('generator', {}).get('who')
        if g7 and doc.get('generator', {}).get('who', '').strip() == g7.strip():
            E.append('QC 工作者身份（generator.who）与 07 提示词生成者完全相同，不是独立 QC')
        for sgm in doc['segments']:
            sc = sgm['scores']
            if set(sc) != set(qc_dimensions(profile)):
                E.append(f'片段{sgm["segment_id"]} 维度不完整')
            if abs(sum(sc.values()) * 1 - sgm['total']) > 0.01:
                E.append(f'片段{sgm["segment_id"]} total {sgm["total"]} ≠ 维度和 {sum(sc.values())}')
            should = 'PASS' if sgm['total'] >= QC_SEG_MIN and not any(i['severity'] == '阻断' for i in sgm['issues']) else 'REVISE'
            if sgm['verdict'] != should:
                E.append(f'片段{sgm["segment_id"]} verdict 应为 {should}（≥{QC_SEG_MIN} 且无阻断问题才 PASS）')
            tot.append(sgm['total'])
        if tot and abs(sum(tot) / len(tot) - doc['average']) > 0.05:
            E.append(f'average {doc["average"]} ≠ 实际均分 {sum(tot)/len(tot):.2f}')
        hq = rj(run_dir(run_id) / 'qc' / 'HARD_QC_REPORT.json')
        miss = spatial_review_missing(hq, doc) if hq else []
        if miss:
            W.append(f'硬 QC 要求人工核对空间/比例的片段 {miss} 未在 spatial_manual_review 中确认（confirmed=true + note），finalize 将拒绝 FINAL')
    if c.get('director_policy'):
        texts = ({p['segment_id']: prompt_text_of(run_id, p)
                  for p in (imported(run_id, '07_prompts') or {}).get('prompts', [])}
                 if stage == '08_director_qc' else None)
        E.extend(director_policy.validate(c['director_policy'], stage, doc,
                                         texts=texts, full_episode=c['scope'] == 'full'))
    return E, W


def import_stage(run_id: str, stage: str, file: str, generator: str | None = None, allow_hash_mismatch: bool = False) -> dict:
    stage = resolve(stage); d = run_dir(run_id); cfg_of(run_id)
    raw = Path(file).read_bytes()
    errors, warnings = [], []
    try:
        doc = json.loads(raw.decode('utf-8-sig'))
    except Exception as e:
        doc = None; errors.append(f'不是合法 JSON：{e}')
    pk = rj(d / 'packets' / f'{stage}.packet.json')
    if doc is not None:
        if pk is None:
            errors.append(f'尚未导出 {stage} 输入包，无法核对 input_packet_sha256')
        elif doc.get('input_packet_sha256') != pk['packet_sha256']:
            errors.append(f'input_packet_sha256 与最近导出的输入包不一致（期望 {pk["packet_sha256"][:12]}…）：输出不是基于当前输入包生成或输入包已重新导出')
        if pk is not None:
            if stage == '08_director_qc' and pk.get('review_snapshot') != review_snapshot(run_id):
                errors.append('导演 QC 输入文本或状态已变化，输入包过期，请重新 export 和审阅')
            for dep, h in pk['upstream_hashes'].items():
                cur = imported(run_id, dep)
                if cur is None or sha(cur) != h:
                    errors.append(f'上游 {dep} 在导出后已变更，本阶段输入包过期，请重新 export')
        v = jsonschema.Draft202012Validator(run_stage_spec(stage, cfg_of(run_id))['schema'])
        for e in sorted(v.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f'schema: {"/".join(map(str, e.path)) or "<root>"}: {e.message[:200]}')
        if doc.get('run_id') not in (None, run_id):
            errors.append(f'run_id {doc.get("run_id")} ≠ {run_id}')
        if not errors:
            se, sw = validate_semantic(run_id, stage, doc)
            errors += se; warnings += sw
        g = doc.get('generator', {}) if isinstance(doc.get('generator'), dict) else {}
        if g.get('mode') == 'external_model_import' and (g.get('seed') is not None or g.get('temperature') is not None):
            errors.append('external_model_import 模式不得填写 seed/temperature（不可控、不可伪造）')
    rec = {'event': 'import', 'stage': stage, 'file': str(file), 'output_sha256': sha(raw),
           'input_packet_sha256': (doc or {}).get('input_packet_sha256'), 'generator_cli': generator,
           'generator_declared': (doc or {}).get('generator'), 'errors': len(errors), 'warnings': len(warnings)}
    ts = dt.datetime.now().strftime('%Y%m%dT%H%M%S%f')
    if errors:
        (d / 'rejected').mkdir(exist_ok=True)
        (d / 'rejected' / f'{stage}.{ts}.json').write_bytes(raw)
        wj(d / 'rejected' / f'{stage}.{ts}.errors.json', {'errors': errors, 'warnings': warnings})
        rec['result'] = 'REJECTED'; log(run_id, rec)
        return {'ok': False, 'errors': errors, 'warnings': warnings}
    n = len(list((d / 'imported').glob(f'{stage}.v*.json'))) + 1
    wj(d / 'imported' / f'{stage}.v{n}.json', doc)
    wj(d / 'imported' / f'{stage}.json', doc)
    if stage == '08_director_qc':
        wj(d / 'qc' / 'DIRECTOR_QC_ATTESTATION.json', {
            'review_sha256': sha(doc), 'input_snapshot': pk['review_snapshot'],
            'packet_sha256': pk['packet_sha256']})
    if stage == '05_asset_states':
        sp = d / 'states' / 'CHARACTER_STATES.json'; S = rj(sp)
        S['states'].update(doc['new_states'])
        for a in doc['amendments']:
            S['states'][a['state_id']][a['field']] = a['new']
        S['_meta'].setdefault('run_amendments', []).append({'ts': now(), 'from_stage_version': n})
        wj(sp, S)
    rec.update(result='IMPORTED', version=n); log(run_id, rec)
    return {'ok': True, 'version': n, 'warnings': warnings}


def prompt_text_of(run_id: str, p: dict) -> str:
    if p.get('prompt_text'):
        return p['prompt_text']
    return (run_dir(run_id) / p['prompt_file']).read_text(encoding='utf-8-sig')


def review_snapshot(run_id: str, texts: dict | None = None) -> dict:
    """Bind audits to actual prompt text, upstream data, assets and rules."""
    cfg = cfg_of(run_id)
    profile = project_from_run(cfg)
    pr = imported(run_id, '07_prompts') or {'prompts': []}
    if texts is None:
        texts = {p['segment_id']: prompt_text_of(run_id, p) for p in pr['prompts']}
    files = ([profile['path'], *profile['paths'].values()] if profile else [SKILL, SUPPLEMENT, WORLD]) + [ROOT / 'config' / 'context_terms.json']
    return {'stage_hashes': {stage: sha(imported(run_id, stage)) for stage in STAGES if stage != '08_director_qc'},
            'prompt_hashes': {str(sid): sha(text.encode('utf-8')) for sid, text in texts.items()},
            'states_hash': sha(states_of(run_id)), 'run_hash': sha(cfg),
            'script_hash': sha(script_path(cfg.get('episode', 'EP02'), profile).read_bytes()),
            'materials': {str(p) if profile else p.name: sha(p.read_bytes()) for p in files if p.exists()}}


def run_qc(run_id: str) -> dict:
    d = run_dir(run_id)
    rep = evaluate_run(run_id)
    total = rep['segments_planned']; ep_err = rep['episode_errors']; manual_sp = rep['spatial_manual_review']
    per = {int(k): v for k, v in rep['per_segment'].items()}
    return _write_qc(run_id, d, rep, per, total, ep_err, manual_sp)


def evaluate_run(run_id: str, prompt_dir: str | None = None) -> dict:
    """纯计算（不写任何文件）：逐段硬 QC + 跨段追踪 + 全集级检查。prompt_dir 用于只读重扫（如 prompts_v4）。"""
    d = run_dir(run_id); c = cfg_of(run_id); profile = project_from_run(c); b = baseline(c.get('episode', 'EP02'), profile)
    segs = {s['id']: s for s in _segments(run_id)}
    pr = imported(run_id, '07_prompts')
    if not pr:
        raise PipelineError('尚未导入 07_prompts')
    S = states_of(run_id)
    cont = {cs['id']: cs for cs in (imported(run_id, '06_continuity') or {}).get('segments', [])}
    per, ep_err, ep_warn = {}, [], []
    if c.get('director_policy'):
        # Also check the actual imported plan during QC. A migrated old plan
        # must not skip the new budget merely by avoiding a fresh 04 import.
        ep_err.extend(director_policy.validate(c['director_policy'], '04_segmentation',
                                               {'segments': list(segs.values())},
                                               full_episode=c['scope'] == 'full'))
    total = len(segs)
    texts = {}
    for p in pr['prompts']:
        s = segs[p['segment_id']]
        ctx = {'segment_index': s['id'], 'segment_total': total, 'expected_seconds': s['seconds'],
               'characters': s['characters'], 'dialogue_ids': s['dialogue_ids'], 'states': S,
               'dialogue_baseline': b['dialogue'], 'bound_assets': c['bound_assets'], 'aspect_ratio': c['aspect_ratio'],
               'spatial_strict': bool(c.get('spatial_strict', False)), 'spatial_rules': c.get('spatial_rules', 'legacy'),
               'legacy_world': profile is None,
               'allow_free_combat': free_combat.enabled(c.get('director_policy')),
               'continuity': cont.get(s['id']) or {},
               'transitions': (cont.get(s['id']) or {}).get('transitions') or []}
        txt = (d / prompt_dir / f'S{s["id"]:03d}.txt').read_text(encoding='utf-8-sig') if prompt_dir else prompt_text_of(run_id, p)
        texts[s['id']] = txt
        r = hard_qc.assess_prompt(txt, ctx)
        per[s['id']] = r
    # v1.3：跨段人物追踪（同场景内凭空消失又出现 → 错误；去向不明 → 人工核对）
    from .spatial_qc import track_across
    seq = [{'id': i, 'scene': segs[i].get('scene'), 'transition': bool(segs[i].get('transition_in')), 'declared': set(per[i]['parsed'].get('spatial', {}).get('parsed', {}).get('declared_chars', [])),
            'pos': per[i]['parsed']['spatial'].get('parsed', {}).get('declared_pos', {}) if 'parsed' in per[i]['parsed'].get('spatial', {}) else {},
            'exits': set(per[i]['parsed'].get('spatial', {}).get('parsed', {}).get('exits', []))} for i in sorted(per)]
    for i, r in track_across(seq).items():
        sp = per[i]['parsed'].setdefault('spatial', {})
        if r['errors']:
            per[i]['errors'] = per[i]['errors'] + r['errors']; per[i]['pass'] = False
            per[i].setdefault('checks', {})['人物追踪'] = 'FAIL'
        if r['manual']:
            sp['manual_reasons'] = list(sp.get('manual_reasons', [])) + r['manual']; sp['manual_review'] = True
    # v1.5 §L6/§L8/§L9：全集级道具状态、时段、尺寸、镜头密度、机位单调
    from .episode_v15 import check_episode
    ids = sorted(per)
    pe, pw, ew = check_episode(ids, segs, cont, texts, S)
    for i in ids:
        if pe[i]:
            per[i]['errors'] = per[i]['errors'] + pe[i]; per[i]['pass'] = False
            per[i].setdefault('checks', {})['全集状态'] = 'FAIL'
        if pw[i]:
            per[i]['warnings'] = per[i]['warnings'] + pw[i]
    ep_warn.extend(ew)
    have = set(per)
    if set(segs) - have:
        ep_err.append(f'以下片段没有提示词：{sorted(set(segs) - have)}')
    # 全局对白覆盖
    sb = scoped_baseline(run_id)
    cnt = {}
    for sid, r in per.items():
        for dd, how in r['parsed']['dialogue_coverage'].items():
            if how == 'exact': cnt[dd] = cnt.get(dd, 0) + 1
    for dd in sb['dialogue']:
        if cnt.get(dd['id'], 0) == 0 and any(dd['id'] in segs[x]['dialogue_ids'] for x in have):
            ep_err.append(f'对白 {dd["id"]} 未在提示词中逐字出现')
        if cnt.get(dd['id'], 0) > 1:
            ep_err.append(f'对白 {dd["id"]} 在多个片段重复')
    planned = {x for s in segs.values() for x in s['dialogue_ids']}
    for dd in sb['dialogue']:
        if dd['id'] not in planned:
            ep_err.append(f'对白 {dd["id"]} 未分配到任何片段')
    # 连续性：首帧/末帧描述中出场者一致（结构层面），详细比对在 06 已做
    manual_sp = {str(k): v['parsed'].get('spatial', {}).get('manual_reasons', []) or ['比例对照需人工核对']
                 for k, v in sorted(per.items()) if v['parsed'].get('spatial', {}).get('manual_review')}
    if manual_sp:
        ep_warn.append(f'空间/比例需导演 QC 人工核对的片段：{sorted(map(int, manual_sp))}（08 须在 spatial_manual_review 中逐段确认，否则不能 FINAL）')
    rep = {'input_snapshot': review_snapshot(run_id, texts), 'spatial_rules': c.get('spatial_rules', 'legacy'), 'spatial_manual_review': manual_sp,'run_id': run_id, 'ts': now(), 'segments_planned': total, 'prompts_checked': len(per),
           'segments_pass': sum(1 for r in per.values() if r['pass']), 'episode_errors': ep_err, 'episode_warnings': ep_warn,
           'per_segment': {str(k): {kk: vv for kk, vv in v.items()} for k, v in sorted(per.items())},
           'all_pass': not ep_err and all(r['pass'] for r in per.values()) and len(per) == total,
           'note': '硬规则 QC 只证明格式/时间/覆盖/状态等可机检项；镜头美学、剧情原意、表演仍需 08 独立导演 QC。'}
    return rep


def _write_qc(run_id, d, rep, per, total, ep_err, manual_sp):
    n = len(list((d / 'qc').glob('HARD_QC_REPORT.v*.json'))) + 1
    wj(d / 'qc' / f'HARD_QC_REPORT.v{n}.json', rep); wj(d / 'qc' / 'HARD_QC_REPORT.json', rep)
    md = [f'# 硬规则 QC 报告 run={run_id} v{n}', f'时间：{rep["ts"]}', f'片段：{rep["segments_pass"]}/{total} 通过；整体：{"PASS" if rep["all_pass"] else "FAIL"}', '']
    if ep_err:
        md += ['## 全集级错误'] + [f'- {e}' for e in ep_err] + ['']
    if manual_sp:
        md += ['## 需人工核对（空间坐标/机位/比例，程序无法判定）'] + [f'- 片段 {k}：{"；".join(v[:3])}' for k, v in manual_sp.items()] + \
              ['', '> 导演 QC（08）必须在 `spatial_manual_review` 中逐段写明核对结论（confirmed=true + 依据），否则 finalize 不会给 FINAL。', '']
    for k, r in sorted(per.items()):
        md.append(f'## 片段 {k:02d}：{"PASS" if r["pass"] else "FAIL"}')
        md += [f'- 错误：{e}' for e in r['errors']] + [f'- 提醒：{w}' for w in r['warnings']]
        md.append('- 检查项：' + '；'.join(f'{a}={b}' for a, b in r['checks'].items()))
        md.append('')
    (d / 'qc' / f'HARD_QC_REPORT.v{n}.md').write_text('\n'.join(md), encoding='utf-8')
    (d / 'qc' / 'HARD_QC_REPORT.md').write_text('\n'.join(md), encoding='utf-8')
    log(run_id, {'event': 'hard_qc', 'version': n, 'all_pass': rep['all_pass'], 'segments_pass': rep['segments_pass'], 'total': total})
    return {'all_pass': rep['all_pass'], 'segments_pass': rep['segments_pass'], 'total': total, 'report': str(d / 'qc' / 'HARD_QC_REPORT.md'),
            'episode_errors': ep_err, 'spatial_manual_review': sorted(map(int, manual_sp))}


def spatial_review_missing(hq: dict, dq: dict | None) -> list[int]:
    """硬 QC 标为“需人工核对”的片段中，08 未给出确认（confirmed=true 且 note≥10 字）的片段号。"""
    need = sorted(int(k) for k in (hq or {}).get('spatial_manual_review', {}))
    got = {x['segment_id'] for x in ((dq or {}).get('spatial_manual_review') or [])
           if x.get('confirmed') is True and len((x.get('note') or '').strip()) >= 10}
    return [k for k in need if k not in got]


def report(run_id: str) -> str:
    d = run_dir(run_id); c = cfg_of(run_id)
    prov = [json.loads(x) for x in (d / 'provenance.jsonl').read_text(encoding='utf-8').splitlines()]
    hq = rj(d / 'qc' / 'HARD_QC_REPORT.json', {})
    dq = imported(run_id, '08_director_qc')
    L = [f'# Run 报告：{run_id}', f'- 范围：{c["scope"]}（内容行 {len(c["content_lines"])} 行）', f'- 创建：{c["created_at"]}', '',
         '## 阶段与来源（provenance）', '| 时间 | 事件 | 阶段 | 结果 | 生成者 | 输入包哈希 |', '|---|---|---|---|---|---|']
    for p in prov:
        g = p.get('generator_declared') or {}
        L.append(f'| {p["ts"]} | {p["event"]} | {p.get("stage","")} | {p.get("result", p.get("all_pass",""))} | {(g.get("who") if isinstance(g, dict) else "") or p.get("generator_cli") or ""} | {(p.get("input_packet_sha256") or p.get("packet_sha256") or "")[:12]} |')
    L += ['', '## 硬规则 QC', f'{hq.get("segments_pass","-")}/{hq.get("segments_planned","-")} 片段通过；整体 {"PASS" if hq.get("all_pass") else "FAIL/未运行"}']
    if dq:
        L += ['', '## 独立导演 QC', f'均分 {dq["average"]}（门槛：每段≥{QC_SEG_MIN}，均分≥{QC_AVG_MIN}）']
        for s in dq['segments']:
            L.append(f'- 片段{s["segment_id"]}：{s["total"]} {s["verdict"]}')
    else:
        L += ['', '## 独立导演 QC', '未导入（08_director_qc）——不得宣称最终合格']
    L += ['', '## 生成方式声明', '本 run 中由“外部模型导入”路径产生的内容，由 AI 工作者充当导演模型生成后经程序校验导入；非程序内 API 调用，无可控 seed/temperature。']
    out = '\n'.join(L)
    (d / 'reports' / 'RUN_REPORT.md').write_text(out, encoding='utf-8')
    return str(d / 'reports' / 'RUN_REPORT.md')


def finalize(run_id: str, draft: bool = False) -> dict:
    d = run_dir(run_id)
    hq = rj(d / 'qc' / 'HARD_QC_REPORT.json')
    pr = imported(run_id, '07_prompts')
    if not hq or not pr:
        raise PipelineError('先导入 07_prompts 并运行 qc')
    snapshot = review_snapshot(run_id)
    if hq.get('input_snapshot') != snapshot:
        raise PipelineError('硬 QC 已过期：提示词或输入已变化，请重新运行 qc')
    dq = imported(run_id, '08_director_qc')
    attestation = rj(d / 'qc' / 'DIRECTOR_QC_ATTESTATION.json') or {}
    if dq and (attestation.get('input_snapshot') != snapshot or attestation.get('review_sha256') != sha(dq)):
        if not draft:
            raise PipelineError('导演 QC 已过期：请重新 export 08、独立审阅并 import')
        dq = None
    dq_ok = bool(dq) and dq['average'] >= QC_AVG_MIN and all(s['total'] >= QC_SEG_MIN and s['verdict'] == 'PASS' for s in dq['segments'])
    sp_missing = spatial_review_missing(hq, dq)
    status = 'FINAL' if hq['all_pass'] and dq_ok and not sp_missing else ('DRAFT_HARDQC_PASS_DIRECTORQC_PENDING' if hq['all_pass'] else 'DRAFT_NOT_PASSED')
    if status != 'FINAL' and not draft and hq['all_pass'] and dq_ok and sp_missing:
        raise PipelineError(f'硬 QC 标记需人工核对空间/比例的片段 {sp_missing} 未在 08 spatial_manual_review 中确认；不能 FINAL')
    if status != 'FINAL' and not draft:
        raise PipelineError(f'未满足最终交付条件（{status}）；如需导出带“未通过”标记的草稿，加 --draft')
    segs = {s['id']: s for s in _segments(run_id)}
    items = []
    (d / 'final' / 'prompts').mkdir(parents=True, exist_ok=True)
    for p in sorted(pr['prompts'], key=lambda x: x['segment_id']):
        t = prompt_text_of(run_id, p); sid = p['segment_id']
        r = hq['per_segment'].get(str(sid), {})
        (d / 'final' / 'prompts' / f'S{sid:03d}.txt').write_text(t, encoding='utf-8')
        items.append({'segment_id': sid, 'scene': segs[sid]['scene'], 'seconds': segs[sid]['seconds'], 'lines': [segs[sid]['line_start'], segs[sid]['line_end']],
                      'hard_qc_pass': r.get('pass'), 'prompt_sha256': sha(t.encode()), 'prompt_text': t})
    meta = {'review_snapshot': snapshot, 'run_id': run_id, 'status': status, 'generated_at': now(), 'total_seconds': sum(i['seconds'] for i in items),
            'segments': len(items), 'hard_qc_all_pass': hq['all_pass'], 'director_qc': (None if not dq else {'average': dq['average']}),
            'disclaimer': '概念提示词（无实传参考图、尺寸为临时设定）；未调用任何视频生成 API；不是可商用终稿。'}
    wj(d / 'final' / 'FINAL_PROMPTS.json', {**meta, 'items': items})
    md = [f'# FINAL_PROMPTS — run {run_id}（状态：{status}）', '', f'> {meta["disclaimer"]}', f'> 片段 {len(items)}，总时长 {meta["total_seconds"]} 秒；硬规则QC：{"全部通过" if hq["all_pass"] else "存在未通过"}；独立导演QC：{"通过" if dq_ok else "未完成/未通过"}', '']
    for i in items:
        md += [f'## 片段 {i["segment_id"]:02d}（场{i["scene"]}，L{i["lines"][0]}–L{i["lines"][1]}，{i["seconds"]}秒，硬QC {"PASS" if i["hard_qc_pass"] else "FAIL"}）', '', '```text', i['prompt_text'].strip(), '```', '']
    (d / 'final' / 'FINAL_PROMPTS.md').write_text('\n'.join(md), encoding='utf-8')
    log(run_id, {'event': 'finalize', 'status': status})
    return {'status': status, 'md': str(d / 'final' / 'FINAL_PROMPTS.md')}


def api_generate(run_id: str, stage: str) -> dict:
    """原 API 路径：用 agent_core.llm（OpenAI 兼容）生成本阶段 JSON，再走同一导入校验。未在本环境验证（无 Key）。"""
    import agent_core
    stage = resolve(stage)
    pk = rj(run_dir(run_id) / 'packets' / f'{stage}.packet.json')
    if not pk:
        raise PipelineError('先 export')
    msgs = [{'role': 'system', 'content': pk['system_prompt']},
            {'role': 'user', 'content': json.dumps({k: v for k, v in pk.items() if k != 'system_prompt'}, ensure_ascii=False)}]
    txt = agent_core.llm(msgs, 24000)  # 无 LLM_API_KEY 时抛 Blocked
    doc = agent_core.unpack_json(txt)
    doc.setdefault('generator', {}).update({'who': os.environ.get('LLM_MODEL', '?'), 'mode': 'program_api', 'generated_at': now(), 'temperature': 0.35, 'seed': None})
    out = run_dir(run_id) / 'outputs' / f'{stage}.api.json'
    wj(out, doc)
    return import_stage(run_id, stage, str(out), generator='program_api:' + os.environ.get('LLM_MODEL', '?'))


def status(run_id: str) -> dict:
    d = run_dir(run_id); c = cfg_of(run_id)
    st = {}
    for s in STAGES:
        pk = rj(d / 'packets' / f'{s}.packet.json')
        st[s] = {'exported': bool(pk), 'imported_versions': len(list((d / 'imported').glob(f'{s}.v*.json'))),
                 'rejected_attempts': len(list((d / 'rejected').glob(f'{s}.*.errors.json')))}
    return {'run': run_id, 'scope': c['scope'], 'stages': st, 'hard_qc': (rj(d / 'qc' / 'HARD_QC_REPORT.json') or {}).get('all_pass')}


def estimate_heuristic(scope_run: str | None = None, episode: str = 'EP02', project: str | None = None) -> dict:
    """纯程序启发式估算（非模型判断）：对白 3.5 字/秒 + 每句 0.5s；动作行按字数/10 秒，最少 1.5s。"""
    b = baseline(episode, load_project(project) if project else None)
    per = {}
    for l in b['lines']:
        if l['kind'] not in CONTENT_KINDS: continue
        sc = l['scene']; per.setdefault(sc, {'dialogue': 0.0, 'action': 0.0})
        if l['kind'] == 'action':
            per[sc]['action'] += max(1.5, len(l['raw']) / 10)
    for dd in b['dialogue']:
        per[dd['scene']]['dialogue'] += dd['chars'] / 3.5 + 0.5
    tot = sum(v['dialogue'] + v['action'] for v in per.values())
    return {'method': 'program_heuristic', 'per_scene': {k: {kk: round(vv, 1) for kk, vv in v.items()} | {'total': round(v['dialogue'] + v['action'], 1)} for k, v in per.items()},
            'total_seconds': round(tot), 'segments_at_avg_9s': round(tot / 9), 'segments_at_avg_11s': round(tot / 11)}
