"""Versioned director instructions and evidence checks for new legacy-project runs.

These checks validate planning/review evidence, never the generated film itself.
Old runs without a copied policy and unrelated project profiles stay unchanged.
"""
from __future__ import annotations

import copy
import hashlib
import re
from . import free_combat


def apply_spec(spec, stage, policy):
    spec = copy.deepcopy(spec)
    if not policy:
        return spec
    instruction = policy.get('stage_instructions', {}).get(stage, '')
    if stage == '03_duration_estimate':
        spec['task'] = instruction
        spec['schema']['properties']['runtime_budget'] = {
            'type': 'object',
            'required': ['target_seconds', 'dialogue_floor_seconds', 'compression_choices', 'content_changes_needed'],
            'properties': {
                'target_seconds': {'const': policy['runtime']['target_seconds']},
                'dialogue_floor_seconds': {'type': 'number', 'minimum': 0},
                'compression_choices': {'type': 'array', 'items': {'type': 'string', 'minLength': 1}},
                'content_changes_needed': {'type': 'array', 'items': {'type': 'string'}},
            },
        }
        spec['schema']['required'].append('runtime_budget')
    else:
        spec['task'] += '\n' + instruction
    if free_combat.enabled(policy) and stage in ('03_duration_estimate', '04_segmentation', '06_continuity', '07_prompts', '08_director_qc'):
        spec['task'] += '\n' + policy['free_combat']['instruction']
    if stage == '06_continuity':
        row = spec['schema']['properties']['segments']['items']['properties']
        if policy.get('continuity_contract', {}).get('require_actor_endpoints'):
            for side in ('start_state', 'end_state'):
                row[side]['additionalProperties']['properties'] = {
                    key: {'type': 'string', 'minLength': 1, 'pattern': r'\S'}
                    for key in ('position', 'facing', 'holding', 'condition')}
        if policy.get('color_review', {}).get('require_cut_evidence'):
            row['lighting'] = {'type': 'string', 'minLength': 1, 'pattern': r'\S'}
    if stage == '08_director_qc':
        text = {'type': 'string', 'minLength': 20}
        spec['schema']['properties']['cut_reviews'] = {
            'type': 'array', 'minItems': 1,
            'items': {'type': 'object',
                     'required': ['segment_id', 'cut_id', 'prompt_sha256', 'checkpoints',
                                  'scale_evidence', 'layout_evidence', 'camera_evidence',
                                  'continuity_evidence', 'verdict'],
                     'properties': {
                         'segment_id': {'type': 'integer', 'minimum': 1},
                         'cut_id': {'type': 'integer', 'minimum': 1},
                         'prompt_sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'},
                         'checkpoints': {'const': ['start', 'mid', 'end']},
                         'scale_evidence': text, 'layout_evidence': text,
                         'camera_evidence': text, 'continuity_evidence': text,
                         'verdict': {'enum': ['PASS', 'REVISE']},
                     }},
        }
        spec['schema']['required'].append('cut_reviews')
        if policy.get('color_review', {}).get('require_cut_evidence'):
            row = spec['schema']['properties']['cut_reviews']['items']
            row['required'].append('color_evidence')
            row['properties']['color_evidence'] = {'type': 'string', 'minLength': 20, 'pattern': r'\S'}
        if free_combat.enabled(policy):
            spec['schema']['properties']['cut_reviews']['minItems'] = 0
            spec['schema']['properties']['combat_reviews'] = free_combat.review_schema()
    return spec


def validate(policy, stage, doc, segments=(), texts=None, full_episode=True):
    if not policy:
        return []
    errors = []
    if full_episode and stage in ('03_duration_estimate', '04_segmentation'):
        seconds = (doc['total_seconds'] if stage == '03_duration_estimate'
                   else sum(s['seconds'] for s in doc['segments']))
        ceiling = policy['runtime']['planning_ceiling_seconds']
        if seconds > ceiling:
            errors.append(f'[导演预算] {seconds:g}秒超过新规划上沿{ceiling:g}秒；先压重复动作/空停顿，'
                          '原句和关键剧情若无法容纳须报告并获得用户裁决，不得加速对白或自称已获例外')
        if stage == '03_duration_estimate':
            budget = doc.get('runtime_budget') or {}
            if budget.get('content_changes_needed'):
                errors.append('[导演预算] 存在尚未裁决的内容删改，不得作为已完成压缩进入分段')
            if budget.get('dialogue_floor_seconds', 0) > seconds:
                errors.append('[导演预算] 总时长低于声明的自然对白下界')
    if stage == '08_director_qc':
        texts = texts or {}
        expected = set()
        expected_combat = set()
        for sid, text in texts.items():
            if free_combat.declared(text):
                if free_combat.enabled(policy):
                    expected_combat.add(int(sid))
                    continue
                errors.append(f'[自由打斗复核] 片段{sid}当前冻结策略未启用自由打斗')
            cuts = {int(x) for x in re.findall(r'(?m)^\s*CUT\s*(\d+)\s*[：:]', text)}
            if not cuts and '唯一连续镜头' in text:
                cuts = {1}
            if not cuts:
                errors.append(f'[逐镜复核] 片段{sid}无法识别CUT，需人工补齐可解析镜头编号')
            expected.update((int(sid), cut) for cut in cuts)
        got = []
        for row in doc.get('cut_reviews', []):
            key = (row['segment_id'], row['cut_id'])
            got.append(key)
            text = texts.get(key[0], '')
            if row['prompt_sha256'] != hashlib.sha256(text.encode('utf-8')).hexdigest():
                errors.append(f'[逐镜复核] {key}证据不是当前提示词快照，须重新复核')
            if row['verdict'] != 'PASS':
                errors.append(f'[逐镜复核] {key}比例/站位/运镜或连续性尚待修订')
            if policy.get('color_review', {}).get('require_cut_evidence'):
                evidence = row.get('color_evidence')
                if not isinstance(evidence, str) or len(evidence.strip()) < 20:
                    errors.append(f'[色调复核] {key}缺少具体色调承接依据；须对照06灯光、参考及相邻镜，不能以空白代替')
        if set(got) != expected or len(got) != len(set(got)):
            errors.append('[逐镜复核] 必须覆盖所有片段的每个CUT且各一次，不能只审核硬QC标记项')
        errors.extend(free_combat.review_errors(doc.get('combat_reviews', []), expected_combat, texts))
    return errors
