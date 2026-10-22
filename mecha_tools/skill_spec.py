"""从 skill/SKILL.md 的「固定输出结构」代码块中程序化解析区块顺序（以 Skill 原文为准，不手抄）。"""
from __future__ import annotations
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skill' / 'SKILL.md'
MUSIC_LOCK = '本片段全程无 BGM、无配乐、无背景音乐；音轨仅由对白、环境声和动作音效组成。'


@lru_cache(maxsize=4)
def block_spec(skill_path: str = str(SKILL)) -> dict:
    text = Path(skill_path).read_text(encoding='utf-8')
    sec = text.split('## 固定输出结构', 1)[1]
    code = re.search(r'```text\n(.*?)```', sec, re.S).group(1)
    order, optional = [], set()
    for line in code.splitlines():
        t = line.strip()
        if not t or t.startswith('['):
            continue
        m = re.match(r'^(.+?)（可选）$', t)
        name = m.group(1) if m else t
        order.append(name)
        if m:
            optional.add(name)
    # 规则文字：“只有‘色彩分级’‘服装’和‘硬性排除’可在确实无关时省略。`摄影机`保持为第 7 个内容区块。”
    rule = re.search(r'只有(.*?)可在确实无关时省略', sec)
    stated_optional = set(re.findall(r'“([^”]+)”', rule.group(1))) if rule else set()
    camera_pos = re.search(r'`摄影机`保持为第\s*(\d+)\s*个内容区块', sec)
    max_seconds = 15  # SKILL: “单个片段总时长不得超过 15 秒”
    assert '单个片段总时长不得超过 15 秒' in text
    assert MUSIC_LOCK in text
    return {
        'order': order, 'optional': optional | stated_optional, 'required': [b for b in order if b not in (optional | stated_optional)],
        'camera_content_index': int(camera_pos.group(1)) if camera_pos else None,
        'max_seconds': max_seconds, 'music_lock': MUSIC_LOCK,
        'cut_methods': ['HARD CUT', 'SMASH CUT', 'MATCH CUT', 'INSERT CUT', 'REVERSE CUT', 'WHIP CUT'],
        'max_hard_exclusions': 5,
    }

if __name__ == '__main__':
    import json
    s = block_spec(); s['optional'] = sorted(s['optional'])
    print(json.dumps(s, ensure_ascii=False, indent=1))
