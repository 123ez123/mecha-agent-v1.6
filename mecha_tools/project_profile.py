"""Explicit project boundary for worlds other than the original KS2 production."""
from __future__ import annotations

import json
import re
import hashlib
from pathlib import Path

from .skill_spec import SKILL, block_spec

ROOT = Path(__file__).resolve().parents[1]


def load(path: str | Path) -> dict:
    source = Path(path).resolve()
    data = json.loads(source.read_text(encoding='utf-8'))
    project_id = data.get('project_id', '')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', project_id) or project_id.lower() in {'legacy', '_template', 'replace_with_unique_project_id'}:
        raise ValueError('project_id 必须是唯一的字母数字/下划线/横线标识，不能用 legacy 或 _template')
    for field in ('title', 'audience', 'visual_style', 'world', 'skill', 'supplement', 'states_seed'):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise ValueError(f'项目配置缺少 {field}')
    paths = {}
    for field in ('world', 'skill', 'supplement', 'states_seed'):
        target = (source.parent / data[field]).resolve()
        if not target.is_file():
            raise FileNotFoundError(f'项目 {project_id} 缺少 {field}: {target}')
        paths[field] = target
    legacy = {'world': ROOT / 'sources' / '世界观设定.docx', 'skill': SKILL,
              'supplement': ROOT / 'skill' / 'SKILL_SUPPLEMENT.md'}
    for field, old_path in legacy.items():
        if paths[field] == old_path.resolve():
            raise ValueError(f'新项目不能直接引用旧题材 {field}；请使用项目专属材料或通用模板')
    if paths['world'].suffix.lower() not in ('.docx', '.txt', '.md'):
        raise ValueError('world 只支持 .docx/.txt/.md')
    seed = json.loads(paths['states_seed'].read_text(encoding='utf-8'))
    if not isinstance(seed, dict) or not isinstance(seed.get('states'), dict) or not isinstance(seed.get('_meta'), dict):
        raise ValueError('states_seed 必须包含 _meta 对象和 states 对象')
    if seed['_meta'].get('project') != project_id:
        raise ValueError('states_seed._meta.project 必须等于 project_id')
    block_spec.cache_clear()
    base, custom = block_spec(), block_spec(str(paths['skill']))
    for key in ('order', 'required', 'optional', 'camera_content_index', 'max_seconds', 'music_lock'):
        if custom[key] != base[key]:
            raise ValueError(f'项目 Skill 的固定提示词结构与原工作流不一致：{key}')
    return {'path': source, 'id': project_id, 'title': data['title'], 'audience': data['audience'],
            'visual_style': data['visual_style'], 'paths': paths}


def from_run(cfg: dict) -> dict | None:
    path = cfg.get('project_profile')
    if not path:
        return None
    profile = load(path)
    if profile['id'] != cfg['project_id']:
        raise ValueError('run 项目 ID 与配置文件不一致')
    checks = {'project_profile_sha256': profile['path'], 'skill_sha256': profile['paths']['skill'],
              'world_sha256': profile['paths']['world'], 'supplement_sha256': profile['paths']['supplement']}
    for key, path in checks.items():
        if cfg.get(key) != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f'项目材料已变更：{path}；请重新建立 baseline/run，避免旧结果与新世界观混用')
    return profile
