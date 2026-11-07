"""Explicit opt-in free combat: review story constraints, never invent camera CUTs."""
import hashlib
import re


MARKER = '编排模式：自由高速打斗'
SPEC_RE = re.compile(r'片段\s*(\d+)\s*/\s*(\d+)\s*[；;，,]\s*自由镜头\s*[；;，,]\s*总时长\s*(\d+(?:\.\d+)?)\s*秒\s*[；;，,]\s*([0-9.]+\s*:\s*[0-9.]+)')
EVIDENCE = ('story_evidence', 'faction_power_evidence', 'asset_evidence',
            'outcome_evidence', 'continuity_evidence', 'speed_evidence', 'color_evidence')


def enabled(policy):
    return (policy or {}).get('free_combat', {}).get('enabled') is True


def declared(text):
    specification = text.split('场景背景', 1)[0]
    return bool(re.search(r'(?m)^\s*' + re.escape(MARKER) + r'\s*$', specification))


def brief_errors(blocks):
    # These labels carry plot constraints, not choreography or timecode quotas.
    body = blocks.get('动作', '')
    return [f'自由打斗缺少非空「{label}：」故事约束'
            for label in ('阵营', '强弱', '目标', '剧情结果')
            if not re.search(r'(?m)^[ \t]*' + label + r'[：:][ \t]*[^\s\n]+', body)]


def review_schema():
    return {'type': 'array', 'items': {
        'type': 'object',
        'required': ['segment_id', 'prompt_sha256', 'verdict', *EVIDENCE],
        'properties': {
            'segment_id': {'type': 'integer', 'minimum': 1},
            'prompt_sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'},
            'verdict': {'enum': ['PASS', 'REVISE']},
            **{k: {'type': 'string', 'minLength': 20, 'pattern': r'\S'} for k in EVIDENCE},
        }}}


def review_errors(rows, expected, texts):
    errors, seen = [], []
    for row in rows:
        sid = row.get('segment_id')
        seen.append(sid)
        if row.get('prompt_sha256') != hashlib.sha256(texts.get(sid, '').encode('utf-8')).hexdigest():
            errors.append(f'[自由打斗复核] {sid}证据不是当前提示词快照，须重新审核')
        if row.get('verdict') != 'PASS':
            errors.append(f'[自由打斗复核] {sid}尚有待修订问题')
        for key in EVIDENCE:
            value = row.get(key)
            if not isinstance(value, str) or len(value.strip()) < 20:
                errors.append(f'[自由打斗复核] {sid}缺少具体{key}')
    if set(seen) != expected or len(seen) != len(set(seen)):
        errors.append('[自由打斗复核] 必须覆盖每个自由打斗片段且各一次，不能用虚构CUT或旧报告代替')
    return errors
