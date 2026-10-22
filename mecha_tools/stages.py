"""七个生成阶段（+ 独立导演 QC）的定义：system prompt、依赖、输出 JSON Schema、语义校验。

导出给“导演模型”的输入包 = system_prompt + 任务说明 + 世界观全文 + 剧本全文(带行号) + Skill V2 全文
+ SKILL_SUPPLEMENT + 状态库 + 对白/事件基准 + 上游已导入阶段输出 + 本阶段 output_schema。
"""
from __future__ import annotations
import re
from typing import Any

COMMON_SYS = (
    '你是中国 4–8 岁儿童 3D 机甲动画剧集《KS2》的资深导演兼故事编辑。你在为程序“机甲动画 Agent V1.1”的一个阶段产出机器可读 JSON。'
    '必须严格尊重输入包中的世界观、剧本原文与 Skill V2；不得私自删改剧情、台词或事件顺序；剧本中的名称/形态/地点冲突只记录为问题并提交用户决定，不得自行改写原文。'
    '所有尺寸、颜色等非原文设定一律标注“临时”。只输出一个合法 JSON 对象（UTF-8，无 markdown 围栏、无解释），'
    '必须包含字段 stage、run_id、input_packet_sha256（逐字复制输入包 packet_sha256）、generator（你是谁、何时生成，不得编造 API 调用、seed、temperature）。'
)

def _gen_schema():
    return {'type': 'object', 'required': ['who', 'mode', 'generated_at'],
            'properties': {'who': {'type': 'string', 'minLength': 2}, 'mode': {'enum': ['external_model_import', 'program_api']},
                           'generated_at': {'type': 'string'}, 'seed': {'type': ['null', 'integer']}, 'temperature': {'type': ['null', 'number']},
                           'notes': {'type': 'string'}}}

def _base(stage, props, req):
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema', 'type': 'object',
            'required': ['stage', 'run_id', 'input_packet_sha256', 'generator'] + req,
            'properties': {'stage': {'const': stage}, 'run_id': {'type': 'string'}, 'input_packet_sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'},
                           'generator': _gen_schema(), **props}}

LINES = {'type': 'array', 'items': {'type': 'integer', 'minimum': 1}, 'minItems': 1}
STR = {'type': 'string', 'minLength': 1}
# v1.4（TOOL_ISSUES#8，SKILL_SUPPLEMENT §K8）：同一场内的地点/时间转场与闪回
TRANSITION_KINDS = ['location', 'time', 'flashback', 'flashback_end']
TRANSITION_IN = {'type': 'object', 'required': ['kind', 'note'], 'properties': {'kind': {'enum': TRANSITION_KINDS}, 'note': STR}}
MID_TRANSITIONS = {'type': 'array', 'items': {'type': 'object', 'required': ['at_seconds', 'kind', 'note'], 'properties': {
    'at_seconds': {'type': 'number', 'exclusiveMinimum': 0}, 'kind': {'enum': TRANSITION_KINDS}, 'note': STR}}}

STAGES: dict[str, dict[str, Any]] = {
 '01_script_analysis': {
  'title': '剧本分析', 'deps': [],
  'task': '逐场分析：场景戏剧目标、节拍（每拍引用原文行号）、冲突与因果；列出原文疑点（名称/形态/地点/逻辑矛盾），每条给严重度、证据行号、建议，并标注是否需要用户决定。',
  'schema': _base('01_script_analysis', {
     'episode_summary': STR,
     'scenes': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['scene', 'summary', 'dramatic_goal', 'beats'], 'properties': {
        'scene': {'type': 'integer'}, 'summary': STR, 'dramatic_goal': STR,
        'beats': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['line_nos', 'beat'], 'properties': {'line_nos': LINES, 'beat': STR}}}}}},
     'problems': {'type': 'array', 'items': {'type': 'object', 'required': ['severity', 'line_nos', 'evidence', 'suggestion', 'needs_user_decision'], 'properties': {
        'severity': {'enum': ['高', '中', '低']}, 'line_nos': {'type': 'array', 'items': {'type': 'integer'}}, 'evidence': STR, 'suggestion': STR, 'needs_user_decision': {'type': 'boolean'}}}}},
     ['episode_summary', 'scenes', 'problems'])},
 '02_emotion_relations': {
  'title': '情绪与人物关系', 'deps': ['01_script_analysis'],
  'task': '给出情绪弧线（按行号区间，情绪、强度1–5、戏剧功能）、人物关系起止变化（引用事件ID）、喜剧桥段机制与节奏要点。',
  'schema': _base('02_emotion_relations', {
     'emotional_arc': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['scene', 'line_start', 'line_end', 'emotion', 'intensity', 'dramatic_function'], 'properties': {
        'scene': {'type': 'integer'}, 'line_start': {'type': 'integer'}, 'line_end': {'type': 'integer'}, 'emotion': STR, 'intensity': {'type': 'integer', 'minimum': 1, 'maximum': 5}, 'dramatic_function': STR}}},
     'relationships': {'type': 'array', 'items': {'type': 'object', 'required': ['a', 'b', 'start', 'end', 'event_ids'], 'properties': {
        'a': STR, 'b': STR, 'start': STR, 'end': STR, 'event_ids': {'type': 'array', 'items': {'type': 'string', 'pattern': '^E\\d{2}$'}}}}},
     'comedy_beats': {'type': 'array', 'items': {'type': 'object', 'required': ['event_id', 'mechanism', 'timing_note'], 'properties': {
        'event_id': {'type': 'string', 'pattern': '^E\\d{2}$'}, 'mechanism': STR, 'timing_note': STR}}}},
     ['emotional_arc', 'relationships', 'comedy_beats'])},
 '03_duration_estimate': {
  'title': '时长估算', 'deps': ['01_script_analysis', '02_emotion_relations'],
  'task': '按 3–4 汉字/秒估算对白，加换气/反应停顿（0.3–0.8s）、动作完成与镜头落稳时间，逐场给出秒数与依据；按剧本内容自然估算，单集不强制约10分钟（用户裁决 §M1）；如与世界观“正片约10分钟”有差异只需如实说明，不得为凑时长删内容或注水。',
  'schema': _base('03_duration_estimate', {
     'per_scene': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['scene', 'dialogue_seconds', 'action_seconds', 'pause_seconds', 'total_seconds', 'basis'], 'properties': {
        'scene': {'type': 'integer'}, 'dialogue_seconds': {'type': 'number', 'minimum': 0}, 'action_seconds': {'type': 'number', 'minimum': 0},
        'pause_seconds': {'type': 'number', 'minimum': 0}, 'total_seconds': {'type': 'number', 'minimum': 0}, 'basis': STR}}},
     'total_seconds': {'type': 'number', 'minimum': 0}, 'deviation_note': STR},
     ['per_scene', 'total_seconds', 'deviation_note'])},
 '04_segmentation': {
  'title': '分段', 'deps': ['01_script_analysis', '02_emotion_relations', '03_duration_estimate'],
  'task': '按戏剧动作切分为独立 Seedance 片段：每段 4–15 的整数秒；不在一句台词/一个接触动作中间切；按行号连续、无重叠、完整覆盖范围内所有内容行；dialogue_ids 必须覆盖范围内全部对白且各一次、顺序不变；列出本段 event_ids 与出场 characters（状态库 state_id）；复杂动作/密集对白优先 5–10 秒。v1.4：同一场内本段开头发生地点/时间转场或进入/结束闪回时，给本段加 transition_in：{"kind": "location|time|flashback|flashback_end", "note": "从操场转到傍晚卧室"}（该段与上一段不做首末帧相等校验；flashback_end 与闪回开始前那一段做校验）。',
  'schema': _base('04_segmentation', {
     'segments': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['id', 'scene', 'line_start', 'line_end', 'seconds', 'dialogue_ids', 'event_ids', 'characters', 'emotion', 'dramatic_purpose', 'camera_intent', 'split_reason'], 'properties': {
        'id': {'type': 'integer', 'minimum': 1}, 'scene': {'type': 'integer'}, 'line_start': {'type': 'integer'}, 'line_end': {'type': 'integer'},
        'seconds': {'type': 'integer', 'minimum': 4, 'maximum': 15},
        'dialogue_ids': {'type': 'array', 'items': {'type': 'string', 'pattern': '^D\\d{3}$'}},
        'event_ids': {'type': 'array', 'items': {'type': 'string', 'pattern': '^E\\d{2}$'}},
        'characters': {'type': 'array', 'minItems': 1, 'items': {'type': 'string', 'pattern': '::'}},
        'emotion': STR, 'dramatic_purpose': STR, 'camera_intent': STR, 'split_reason': STR, 'transition_in': TRANSITION_IN}}}},
     ['segments'])},
 '05_asset_states': {
  'title': '资产与多形态状态库', 'deps': ['01_script_analysis', '04_segmentation'],
  'task': '确认本 run 用到的全部角色状态（state_id 来自状态库）；如需新增状态或修订临时设定，给出完整状态对象/修订（字段同 CHARACTER_STATES.json，来源标注 S:行号 / W / 临时）；列出道具与场景资产，参考图状态一律如实写 MISSING。',
  'schema': _base('05_asset_states', {
     'states_used': {'type': 'array', 'minItems': 1, 'items': {'type': 'string', 'pattern': '::'}},
     'new_states': {'type': 'object'},
     'amendments': {'type': 'array', 'items': {'type': 'object', 'required': ['state_id', 'field', 'new', 'reason'], 'properties': {
        'state_id': STR, 'field': STR, 'new': {}, 'reason': STR}}},
     'props': {'type': 'array', 'items': STR}, 'sets': {'type': 'array', 'items': STR}},
     ['states_used', 'new_states', 'amendments', 'props', 'sets'])},
 '06_continuity': {
  'title': '连续性规划', 'deps': ['04_segmentation', '05_asset_states'],
  'task': '为每段写首帧/末帧状态（每个出场 state_id 的位置、朝向、持物、可见状态），屏幕方向与轴线、光线；同场相邻段：上一段 end_state 必须等于下一段 start_state（同一 state_id 字段逐字一致），形态变化必须在 transitions 中声明（对应事件ID）。v1.4：段首有同场地点/时间转场或闪回 → 在 04 或本阶段该段写 transition_in（kind=location|time|flashback|flashback_end，note 说明），首帧照实写新地点状态，不必等于上一段末帧；段内转场写 mid_transitions：[{"at_seconds": 6.0, "kind": "location", "note": "…"}]，end_state 写转场后的状态。',
  'schema': _base('06_continuity', {
     'segments': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['id', 'start_state', 'end_state', 'screen_direction', 'lighting', 'transitions'], 'properties': {
        'id': {'type': 'integer'},
        'start_state': {'type': 'object', 'additionalProperties': {'type': 'object', 'required': ['position', 'facing', 'holding', 'condition']}},
        'end_state': {'type': 'object', 'additionalProperties': {'type': 'object', 'required': ['position', 'facing', 'holding', 'condition']}},
        'screen_direction': STR, 'lighting': STR, 'transition_in': TRANSITION_IN, 'mid_transitions': MID_TRANSITIONS,
        'transitions': {'type': 'array', 'items': {'type': 'object', 'required': ['from', 'to', 'event_id'], 'properties': {'from': STR, 'to': STR, 'event_id': STR}}}}}}},
     ['segments'])},
 '07_prompts': {
  'title': '逐段提示词', 'deps': ['04_segmentation', '05_asset_states', '06_continuity'],
  'task': '严格按 SKILL.md 固定区块与 V2 协议、以及 SKILL_SUPPLEMENT 的机器可校验格式，为指定片段写完整独立中文提示词。prompt_text 为完整提示词（或 prompt_file 指向 run 目录内 .txt）；dialogue_ids/characters 必须与分段一致。v1.2 起：场地布局必须写一行「空间坐标：原点=…，北=…；角色：原点东1.2m，面朝西；…」，摄影机区块每个 CUT 写一行「机位坐标：<位置>，高<h>m，镜头朝<方向>。」，v1.4 起：不得写给审核看的说明（补充调度/剧本只写/属有意越轴/左右关系互换等，§K1），台词「」内不得夹括注（§K6），巨物整体入画按最高点核竖向视野（§K2），场景物坐标与画面/移走一致（§K3），“画面外”须与几何一致（§K4）；v1.3 起：每个 CUT 写水平 FOV（或焦距）与俯仰、场地布局写「场地边界：…」（室外“开阔”），有位置要求的道具写「场景物：…」、伤痕/创可贴写「身体标记：…」，巨物写体长/离地，写入画/三分区/全身入画前按视场核算，正对/背对镜头不得写成面朝画面左右，慢速/低声台词 ≤3 字/秒，说话人与剧本同名（SKILL_SUPPLEMENT §J）；画面左右与“前左/右后/左肩后”等相对方位词必须与坐标一致（见 SKILL_SUPPLEMENT §H），大小体型对照按状态库尺寸换算（§I）。',
  'schema': _base('07_prompts', {
     'prompts': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['segment_id', 'dialogue_ids', 'characters'], 'properties': {
        'segment_id': {'type': 'integer'}, 'prompt_text': {'type': 'string'}, 'prompt_file': {'type': 'string'},
        'dialogue_ids': {'type': 'array', 'items': {'type': 'string'}}, 'characters': {'type': 'array', 'items': {'type': 'string'}},
        'self_check': {'type': 'string'}},
        'anyOf': [{'required': ['prompt_text']}, {'required': ['prompt_file']}]}}},
     ['prompts'])},
 '08_director_qc': {
  'title': '独立导演 QC 评分', 'deps': ['04_segmentation', '07_prompts'],
  'task': '独立导演 QC：不看生成过程，只看最终提示词+剧本+状态库，按 10 维度逐段评分（每维 0–10，合计 100）。v1.2：硬 QC 报告“需人工核对（空间坐标/机位/比例）”列出的每个片段，必须在 spatial_manual_review 中逐段写 {segment_id, confirmed, note}：按 SKILL_SUPPLEMENT §H/§J 自己画出俯视图核对机位方向、画面左右、相对方位词与比例，v1.3 起还要核水平视场入画、巨物上下视野、道具与身体标记可见性、机位是否在场地边界内、正反打视线、跨段人物去向，v1.4 起还要核巨物最高点（含高举肢体/武器）是否出画上沿、场景物坐标与画面/移走是否一致、“画面外”与几何是否一致、提示词里是否混入写给审核的说明，note 写依据（≥10字）；发现矛盾则 confirmed=false 并在 issues 中按“摄影机 −3/阻断”扣分。',
  'schema': _base('08_director_qc', {
     'reviewer_independent_of_generator': {'type': 'boolean'},
     'segments': {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['segment_id', 'scores', 'total', 'verdict', 'issues'], 'properties': {
        'segment_id': {'type': 'integer'},
        'scores': {'type': 'object', 'required': ['独立完整性', '剧情原意', '摄影机', '表演情绪', '人物机甲比例一致性', '动作物理', '对白时间匹配', '连续性', 'Skill结构遵守', 'Seedance可执行性'],
                   'additionalProperties': False, 'patternProperties': {'.*': {'type': 'number', 'minimum': 0, 'maximum': 10}}},
        'total': {'type': 'number', 'minimum': 0, 'maximum': 100}, 'verdict': {'enum': ['PASS', 'REVISE']},
        'issues': {'type': 'array', 'items': {'type': 'object', 'required': ['dimension', 'severity', 'evidence', 'fix'], 'properties': {
           'dimension': STR, 'severity': {'enum': ['阻断', '重要', '建议']}, 'evidence': STR, 'fix': STR}}}}}},
     'average': {'type': 'number'},
     # v1.2：硬 QC 标为 MANUAL_REVIEW（空间/比例程序无法判定）的片段，导演 QC 必须逐段确认
     'spatial_manual_review': {'type': 'array', 'items': {'type': 'object', 'required': ['segment_id', 'confirmed', 'note'], 'properties': {
        'segment_id': {'type': 'integer'}, 'confirmed': {'type': 'boolean'}, 'note': STR}}}},
     ['reviewer_independent_of_generator', 'segments', 'average'])},
}
QC_DIMENSIONS = ['独立完整性', '剧情原意', '摄影机', '表演情绪', '人物机甲比例一致性', '动作物理', '对白时间匹配', '连续性', 'Skill结构遵守', 'Seedance可执行性']
QC_SEG_MIN, QC_AVG_MIN = 85, 90

ALIASES = {'01': '01_script_analysis', '02': '02_emotion_relations', '03': '03_duration_estimate', '04': '04_segmentation',
           '05': '05_asset_states', '06': '06_continuity', '07': '07_prompts', '08': '08_director_qc'}

def resolve(stage: str) -> str:
    s = ALIASES.get(stage, stage)
    if s not in STAGES:
        raise KeyError(f'未知阶段 {stage}；可选：{list(STAGES)}')
    return s
