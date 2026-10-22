#!/usr/bin/env python3
"""Seedance 机甲独立片段 V2 静态质量门禁。

用法：python prompt_qc.py 文件.txt [其他文件.txt ...] [--json]
仅检查形式、时码和明显缺项；不能代替剧情覆盖/审美/真实视频质检。
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

HEADINGS = [
    '生成规格', '场景背景', '当前参考素材', '场地布局', '首帧／场面调度', '镜头模式',
    '光学与景别', '摄影机', '动作', '表演', '物理效果', '灯光', '色彩分级',
    '服装', '声音', '风格', '输出设置', '正向锁定', '硬性排除'
]
OPTIONAL = {'色彩分级', '服装', '硬性排除'}
MUSIC_LOCK = '本片段全程无 BGM、无配乐、无背景音乐；音轨仅由对白、环境声和动作音效组成。'
TIMECODE = re.compile(r'(?m)^\s*(\d+(?:\.\d+)?)\s*s\s*[—–\-]\s*(\d+(?:\.\d+)?)\s*s')
SPECS = re.compile(r'总时长\s*(\d+(?:\.\d+)?)\s*秒')
SHOTS = re.compile(r'(\d+)\s*个镜头')
CONTEXT_SHORTCUTS = [
    r'同上', r'沿用上一(?:段|镜)', r'接上场', r'上一段', r'上一镜',
    r'前面已经', r'按照前文', r'按照上文', r'如前所述', r'保持之前',
    r'仍然?在', r'依然在', r'继续上一', r'延续上一',
]
CAMERA_ANGLE = r'\d+\s*(?:°|度)|平视|仰拍|俯拍|顶拍|鸟瞰|侧面|斜侧|前左|前右|四分之三|正面|虫视|低角度|高角度'
CAMERA_HEIGHT = r'(?:高度|高约|高于|低于|贴地|地面上|机位|眼平|齐平|俯拍|鸟瞰|虫视|仰拍)'
CAMERA_MOVE = r'固定|锁定|静止|推进|推近|急推|后退|拉远|后拉|跟随|跟拍|横移|环绕|升降|上升|下降|甩镜|转动|摇镜|抬头|下摇|移向|运动|轨道'
SHOT_LABEL = re.compile(r'CUT\s*([1-9]\d*)', re.I)


def _parse(text: str) -> tuple[dict[str,str],list[str]]:
    blocks: dict[str,str] = {}
    headings: list[str] = []
    current: str | None = None
    for line in text.splitlines():
        value = line.strip().strip(' #*：:')
        if value in HEADINGS:
            headings.append(value)
            current = value
            blocks.setdefault(value, '')
        elif current:
            blocks[current] += line + '\n'
    return blocks, headings


def assess(text: str, *, expected_seconds: float | None = None, expected_segments: int | None = None) -> dict[str,Any]:
    """返回 errors=阻断交付；warnings=需导演复核。"""
    errors: list[str] = []
    warnings: list[str] = []
    blocks,heads = _parse(text)
    required=[h for h in HEADINGS if h not in OPTIONAL]
    if [h for h in heads if h not in OPTIONAL] != required:
        errors.append('必需区块缺失/重复/顺序错误（注意生成规格、摄影机和声音）')
    if len(heads) != len(set(heads)) or heads != sorted(heads, key=HEADINGS.index):
        errors.append('区块重复或排列不按 Skill 固定顺序')
    for h in required:
        if not blocks.get(h, '').strip():
            errors.append(f'区块为空：{h}')
    if len(re.findall(r'(?m)^\s*生成规格\s*$', text)) != 1:
        errors.append('一个片段必须且只能出现一个「生成规格」')
    spec = blocks.get('生成规格','')
    times = SPECS.search(spec)
    duration = float(times.group(1)) if times else None
    if duration is None:errors.append('生成规格未写「总时长 N 秒」')
    elif duration > 15 or duration <= 0:errors.append(f'片段时长 {duration} 秒越界，应大于0且不超过15秒')
    elif expected_seconds is not None and abs(duration - expected_seconds) > .001:
        errors.append(f'与分段计划时长不符：文件 {duration} 秒，计划 {expected_seconds} 秒')
    num = SHOTS.search(spec)
    shot_count = int(num.group(1)) if num else None
    if shot_count is None or shot_count < 1:errors.append('生成规格必须包含「N 个镜头」')
    if expected_segments is not None and not re.search(rf'片段\s*\d+\s*/\s*0?{expected_segments}\b',spec):
        errors.append('片段总编号与计划不一致')
    if '16:9' not in spec: warnings.append('生成规格未写 16:9；若其他画幅被批准，可忽略')
    if MUSIC_LOCK not in blocks.get('声音',''):
        errors.append('声音区块缺少完整无 BGM 硬锁句')
    if re.search('|'.join(CONTEXT_SHORTCUTS),text):
        errors.append('使用跨段省略/上文依赖写法（如「仍在」「同上」「接上场」）：独立任务不能理解')
    if re.search(r'@(?:image|video|audio)\d+',text,re.I):
        # 图片真正绑定应由代理端比对任务资产清单；这里仅提醒
        warnings.append('发现 @ 素材标签：请对照实际上传的片段素材绑定表验证，脚本无法单独确认它存在')
    ref=blocks.get('当前参考素材','').strip()
    if (ref.startswith('无') or re.match(r'无[实参]',ref)) and len(ref) < 70:
        errors.append('没有实传素材时，「当前参考素材」仍须提供本段角色/机体的自足临时外形、当前形态、相对尺寸')
    if not re.search(r'形态|比例|尺寸|身高|体型|约\s*\d+\s*(?:cm|厘米|米)|兽形|人形',ref):
        warnings.append('参考素材区缺乏明确形态/尺寸关系；请核对本段是否涉及出镜角色')
    if len(blocks.get('场景背景','').strip()) < 35:
        warnings.append('场景背景偏短，核对地点、时间、当前事件以及出场者是否独立交代')
    if len(blocks.get('场地布局','').strip()) < 50:
        errors.append('场地布局过于概略；应包含前中后景、角色相对站位、空间轴线/镜头侧和主光方向')
    if len(blocks.get('首帧／场面调度','').strip()) < 55:
        errors.append('首帧信息不足；需要说明每个主角画面位置、朝向/视线、初始动作、关键持物和构图关系')
    mode=blocks.get('镜头模式','')
    intervals = [(float(a),float(b)) for a,b in TIMECODE.findall(mode)]
    if not intervals:
        errors.append('镜头模式没有完整逐镜时间码（例 0.0s–4.0s — CUT 1）')
    elif duration is not None:
        end=0.0
        for i,(start,stop) in enumerate(intervals,1):
            if abs(start-end)>.01:errors.append(f'镜头{i} 时码有缺口/重叠，预期从 {end:g}s 开始，实际 {start:g}s')
            if stop <= start:errors.append(f'镜头{i} 结束早于或等于开始')
            end=stop
        if abs(end-duration)>.01:errors.append(f'逐镜最后结束于 {end:g}s，与片段 {duration:g}s 不符')
    if shot_count is not None and intervals and len(intervals)!=shot_count:
        errors.append(f'声明 {shot_count} 镜，但仅找到 {len(intervals)} 个逐镜时间区间')
    lens=blocks.get('光学与景别','')
    camera=blocks.get('摄影机','')
    if not re.search(CAMERA_ANGLE,lens):errors.append('光学与景别缺机位角度（如前左25°/平视/仰拍/俯拍）')
    if not re.search(CAMERA_HEIGHT,lens):errors.append('光学与景别缺高度/尺度参照（如镜头高度1.4m/贴地）')
    if not re.search(r'FOV|广角|长焦|景别|MS|MCU|CU|WS|ECU|EWS|近景|中景|特写|全景',lens,re.I):
        errors.append('光学与景别没有明确景别及透视设定')
    if len(lens.strip()) < 45:errors.append('光学与景别内容太概括，缺少具体画面目的和摄影空间')
    if not re.search(CAMERA_MOVE,camera):errors.append('摄影机没有写清固定还是移动及移动方式')
    if not re.search(r'起始|开始|起点|固定|锁定|首帧',camera):warnings.append('摄影机未明确起点构图')
    if not re.search(r'最后|结束|落|停|固定|锁定|收尾',camera):warnings.append('摄影机未明确最终构图或落稳')
    if len(camera.strip())<65:errors.append('摄影机内容过短，应逐镜写空间方位、路径、起止构图、焦点')
    if shot_count is not None and shot_count>1:
        for n in range(1,shot_count+1):
            if not re.search(rf'CUT\s*{n}\b',mode,re.I):errors.append(f'镜头模式缺 CUT {n}')
            lens_match=re.search(rf'CUT\s*{n}\b(.*?)(?=CUT\s*\d+\b|$)',lens,re.I|re.S)
            camera_match=re.search(rf'CUT\s*{n}\b(.*?)(?=CUT\s*\d+\b|$)',camera,re.I|re.S)
            if lens_match is None:
                errors.append(f'光学与景别缺 CUT {n} 具体镜位')
            else:
                shot_lens=lens_match.group(1)
                if not re.search(CAMERA_ANGLE,shot_lens):errors.append(f'CUT {n} 缺独立观察角度')
                if not re.search(CAMERA_HEIGHT,shot_lens):errors.append(f'CUT {n} 缺独立机位高度')
            if camera_match is None:
                errors.append(f'摄影机缺 CUT {n} 起点/路径/落点')
            elif not re.search(CAMERA_MOVE,camera_match.group(1)):
                errors.append(f'CUT {n} 未说明该镜是固定机位还是如何移动')
    if len(blocks.get('动作','').strip()) < 55:
        warnings.append('动作描述偏短；核对时间顺序、接触与实际结果')
    if len(blocks.get('表演','').strip()) < 35:
        warnings.append('表演描述偏短；核对情绪变化、视线/机械重心、反应停顿')
    if len(blocks.get('正向锁定','').strip()) < 40:
        errors.append('正向锁定太薄弱；应重申所有核心身份、形态尺寸、道具/空间及末帧状态')
    if not re.search(r'末帧|最后一帧|最终|结束时|片尾|收尾|落点',blocks.get('正向锁定','')):
        warnings.append('正向锁定没有明确描述本段最终可见状态')
    audio=blocks.get('声音','')
    quotes = re.findall(r'[“「](.*?)[”」]',audio)
    spoken = sum(len(re.findall(r'[\u4e00-\u9fff]',q)) for q in quotes)
    if duration and spoken > duration*4.2:
        errors.append(f'对白 {spoken} 字已经超过 {duration:g} 秒的较快口播容量，必须重新拆段')
    elif duration and spoken > duration*2.8:
        warnings.append(f'对白约需 {spoken/3.4:.1f}s（{spoken}字/3.4字每秒），尚未计入动作/停顿；导演必须复核后才批准')
    if shot_count and shot_count>1 and not re.search(r'\d+(?:\.\d+)?\s*[–—-]\s*\d+(?:\.\d+)?\s*秒|\d+(?:\.\d+)?s',audio):
        warnings.append('多镜头声音未标明台词相对时间，难以保证音画对应')
    return {'pass':not errors,'errors':list(dict.fromkeys(errors)),'warnings':list(dict.fromkeys(warnings)), 'duration_seconds':duration,'shot_count':shot_count}


def main()->int:
    p=argparse.ArgumentParser(description='机甲提示词 V2 独立性/镜头/时码静态质检')
    p.add_argument('paths',nargs='+',type=Path)
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    reports={}
    # 阶段1：CLI 同时运行 mecha_tools.hard_qc（真实解析的硬规则）；旧 assess() 函数保持原样以兼容原测试。
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from mecha_tools.hard_qc import assess_prompt
    for path in args.paths:
        text=path.read_text(encoding='utf-8-sig')
        result=assess(text)
        hard=assess_prompt(text)
        result['errors']+=['硬规则QC：'+e for e in hard['errors']]
        result['warnings']+=['硬规则QC：'+w for w in hard['warnings']]+[f'硬规则QC 跳过：{k}（单文件无上下文，请用 run_pipeline.py qc）' for k,v in hard['checks'].items() if v.startswith('SKIPPED')]
        result['pass']=not result['errors']
        reports[str(path)] = result
    if args.json:print(json.dumps(reports,ensure_ascii=False,indent=2))
    else:
        for file,res in reports.items():
            print(f'[{"PASS" if res["pass"] else "FAIL"}] {file} | {res["duration_seconds"]}s, {res["shot_count"]}镜')
            for msg in res['errors']:print('  错误：'+msg)
            for msg in res['warnings']:print('  提醒：'+msg)
    return 0 if all(r['pass'] for r in reports.values()) else 1

if __name__=='__main__':sys.exit(main())
