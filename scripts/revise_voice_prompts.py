"""Create an unreviewed prompt version with stable text-only voices and optional visual style.

This never submits video jobs and never changes a reviewed FINAL snapshot.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def canonical_speakers(label):
    names = []
    for part in re.split(r'[/+、]', label):
        name = re.sub(r'（[^）]*）|\([^)]*\)', '', part).strip()
        if name == '狮牙超人':
            name = '阿呜'
        if name and name not in names:
            names.append(name)
    return names


def revise_prompt(prompt, speakers, profiles):
    names = []
    for label in speakers:
        for name in canonical_speakers(label):
            if name not in profiles:
                raise ValueError(f'Missing voice profile for {name}')
            if name not in names:
                names.append(name)
    sound = re.search(r'(?m)^声音\s*\n', prompt)
    style = re.search(r'(?m)^风格\s*$', prompt)
    if not sound or not style or style.start() <= sound.end():
        raise ValueError('Expected 声音 followed by 风格 blocks')
    existing = prompt[sound.end():style.start()]
    if '固定角色声线（文字设定' in existing:
        raise ValueError('Prompt already has the generated voice note')
    if names and '「' not in existing:
        raise ValueError('Script has dialogue but prompt sound block has no quoted dialogue')
    if not names:
        return prompt, []
    note = '固定角色声线（文字设定，无声音素材）：\n'
    note += ''.join(f'{name}：{profiles[name]}\n' for name in names)
    note += '同一角色跨片段保持以上声线；本句情绪、音量与口型仍按下方剧本台词时间窗。\n'
    return prompt[:sound.end()] + note + prompt[sound.end():], names


def revise_style(prompt, previous, replacement):
    match = re.search(r'(?m)^风格\s*\n(.*?)(?=\n\n输出设置\s*\n)', prompt, re.S)
    if not match or prompt.count('\n风格\n') != 1:
        raise ValueError('Expected exactly one 风格 block before 输出设置')
    if match.group(1).strip() != previous:
        raise ValueError('Original visual style differs from the approved replacement target')
    if not replacement.strip() or '720P' in replacement or '4K' in replacement:
        raise ValueError('Visual style must be nonempty and must not override output resolution')
    return prompt[:match.start(1)] + replacement + prompt[match.end(1):]


def build(final_path, baseline_path, profiles_path, out_dir, style_path=None):
    final_path, baseline_path, profiles_path, out_dir = map(Path, (final_path, baseline_path, profiles_path, out_dir))
    if out_dir.exists():
        raise FileExistsError(f'Output version already exists: {out_dir}')
    final = json.loads(final_path.read_text(encoding='utf-8-sig'))
    if final.get('status') != 'FINAL':
        raise ValueError('Input must be a reviewed FINAL snapshot')
    dialogue = json.loads(baseline_path.read_text(encoding='utf-8-sig'))['dialogue']
    profiles = json.loads(profiles_path.read_text(encoding='utf-8-sig'))['profiles']
    style_path = Path(style_path) if style_path else None
    style = json.loads(style_path.read_text(encoding='utf-8-sig')) if style_path else None
    prepared = []
    for item in final['items']:
        source = item['prompt_text']
        digest = hashlib.sha256(source.encode('utf-8')).hexdigest()
        if digest != item['prompt_sha256']:
            raise ValueError(f'S{item["segment_id"]:03d} original prompt hash changed')
        start, end = item['lines']
        labels = [d['speaker'] for d in dialogue if start <= d['line_no'] <= end]
        revised, voices = revise_prompt(source, labels, profiles)
        if style:
            revised = revise_style(revised, style['previous_style'], style['replacement_style'])
        prepared.append((item['segment_id'], revised, voices))
    out_dir.mkdir(parents=True)
    rows = []
    for segment, prompt, voices in prepared:
        target = out_dir / f'S{segment:03d}.txt'
        target.write_text(prompt, encoding='utf-8')
        rows.append({'segment_id': segment, 'file': str(target.resolve()), 'voices': voices,
                     'sha256': hashlib.sha256(prompt.encode('utf-8')).hexdigest()})
    report = {'status': 'UNREVIEWED_DRAFT', 'video_generation': 'NOT_RUN',
              'source_final': str(final_path.resolve()),
              'source_final_sha256': hashlib.sha256(final_path.read_bytes()).hexdigest(),
              'voice_profiles': str(profiles_path.resolve()),
              'voice_profiles_sha256': hashlib.sha256(profiles_path.read_bytes()).hexdigest(),
              'segments': len(rows), 'with_dialogue_voice_notes': sum(bool(row['voices']) for row in rows),
              'rows': rows}
    if style_path:
        report['visual_quality'] = str(style_path.resolve())
        report['visual_quality_sha256'] = hashlib.sha256(style_path.read_bytes()).hexdigest()
        report['visual_style_revised'] = len(rows)
    (out_dir / 'VOICE_REVISION_REPORT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final', default=ROOT / 'output/runs/EP11_PRODUCTION_V1/final/FINAL_PROMPTS.json')
    parser.add_argument('--baseline', default=ROOT / 'output/baseline_EP11/DIALOGUE_BASELINE.json')
    parser.add_argument('--profiles', default=ROOT / 'episodes/EP11/config/voice_profiles.json')
    parser.add_argument('--style', help='Optional reviewed-target visual style JSON; creates a new draft only')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    report = build(args.final, args.baseline, args.profiles, args.out, args.style)
    print(json.dumps({k: report[k] for k in ('status', 'video_generation', 'segments', 'with_dialogue_voice_notes', 'visual_style_revised') if k in report}, ensure_ascii=False))


if __name__ == '__main__':
    main()
