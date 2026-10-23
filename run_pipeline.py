#!/usr/bin/env python3
"""阶段化生产运行器（外部模型导入 + 硬规则 QC）。用法见 output/WORKER_GUIDE.md。

  python run_pipeline.py baseline --episode EP03 --script episodes/EP03/script/第三集_五块钱的伙伴.txt [--manual F] [--states-from F] [--project projects/<ID>/project.json]
                                   # 旧项目默认继承 EP02；新项目按 project_id 隔离，必须有自身状态库
  python run_pipeline.py init     --run A --scope full|scene:1|lines:6-17 [--episode EP03 [--script PATH]] [--project projects/<ID>/project.json] [--legacy-spatial]
                                   # 默认 EP02；新 run 默认严格空间模式（v1.2），--legacy-spatial 仅用于回放 v1.2 之前的旧提示词
  python run_pipeline.py export   --run A --stage 04_segmentation [--segments 1-5]
  python run_pipeline.py import   --run A --stage 04_segmentation --file output/runs/A/outputs/04_segmentation.json --generator "谁生成"
  python run_pipeline.py qc       --run A
  python run_pipeline.py report   --run A
  python run_pipeline.py finalize --run A [--draft]
  python run_pipeline.py status   --run A
  python run_pipeline.py check-prompt FILE [--run A --segment 3] [--legacy-spatial]   # 单文件自查（无 run 时默认严格空间模式）
  python run_pipeline.py estimate [--episode EP03]                  # 程序启发式时长
  python run_pipeline.py api-generate --run A --stage 01            # 原 API 路径（需 LLM_API_KEY；本环境未验证）
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mecha_tools import pipeline as P, hard_qc


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    x = sub.add_parser('baseline'); x.add_argument('--episode', required=True); x.add_argument('--script', required=True)
    x.add_argument('--manual'); x.add_argument('--states-from'); x.add_argument('--project')
    x = sub.add_parser('init'); x.add_argument('--run', required=True); x.add_argument('--scope', default='full'); x.add_argument('--note', default='')
    x.add_argument('--episode', default='EP02'); x.add_argument('--script'); x.add_argument('--legacy-spatial', action='store_true'); x.add_argument('--project')
    x = sub.add_parser('export'); x.add_argument('--run', required=True); x.add_argument('--stage', required=True); x.add_argument('--segments')
    x = sub.add_parser('import'); x.add_argument('--run', required=True); x.add_argument('--stage', required=True); x.add_argument('--file', required=True); x.add_argument('--generator', required=True)
    for n in ('qc', 'report', 'status'):
        x = sub.add_parser(n); x.add_argument('--run', required=True)
    x = sub.add_parser('finalize'); x.add_argument('--run', required=True); x.add_argument('--draft', action='store_true')
    x = sub.add_parser('check-prompt'); x.add_argument('file'); x.add_argument('--run'); x.add_argument('--segment', type=int)
    x.add_argument('--legacy-spatial', action='store_true')
    x = sub.add_parser('estimate'); x.add_argument('--episode', default='EP02'); x.add_argument('--project')
    x = sub.add_parser('api-generate'); x.add_argument('--run', required=True); x.add_argument('--stage', required=True)
    a = ap.parse_args()
    try:
        if a.cmd == 'baseline': r = P.build_baseline(a.episode, a.script, a.manual, a.states_from, project=a.project)
        elif a.cmd == 'init': r = P.init_run(a.run, a.scope, a.note, episode=a.episode, script=a.script, spatial_strict=not a.legacy_spatial, project=a.project)
        elif a.cmd == 'export':
            segs = None
            if a.segments:
                lo, _, hi = a.segments.partition('-'); segs = list(range(int(lo), int(hi or lo) + 1))
            r = P.export_packet(a.run, a.stage, segs)
        elif a.cmd == 'import': r = P.import_stage(a.run, a.stage, a.file, a.generator)
        elif a.cmd == 'qc': r = P.run_qc(a.run)
        elif a.cmd == 'report': r = {'report': P.report(a.run)}
        elif a.cmd == 'finalize': r = P.finalize(a.run, a.draft)
        elif a.cmd == 'status': r = P.status(a.run)
        elif a.cmd == 'estimate': r = P.estimate_heuristic(episode=a.episode, project=a.project)
        elif a.cmd == 'api-generate': r = P.api_generate(a.run, a.stage)
        elif a.cmd == 'check-prompt':
            ctx = {'spatial_strict': not a.legacy_spatial}
            if a.run and a.segment:
                c = P.cfg_of(a.run)
                seg = {s['id']: s for s in P._segments(a.run)}[a.segment]
                ctx = {'segment_index': seg['id'], 'segment_total': len(P._segments(a.run)), 'expected_seconds': seg['seconds'],
                       'characters': seg['characters'], 'dialogue_ids': seg['dialogue_ids'], 'states': P.states_of(a.run),
                       'dialogue_baseline': P.baseline(c.get('episode', 'EP02'), P.project_from_run(c))['dialogue'], 'bound_assets': c['bound_assets'],
                       'legacy_world': not bool(c.get('project_profile')),
                       'spatial_strict': bool(c.get('spatial_strict', False)) and not a.legacy_spatial}
            r = hard_qc.assess_prompt(Path(a.file).read_text(encoding='utf-8-sig'), ctx)
            sp = r.get('parsed', {}).get('spatial', {})
            r.pop('parsed', None)
            r['spatial_manual_review'] = sp.get('manual_review', False)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        ok = r.get('ok', True) and r.get('pass', True) and r.get('all_pass', True) is not False
        sys.exit(0 if ok else 1)
    except Exception as e:
        print(json.dumps({'ok': False, 'error': f'{type(e).__name__}: {e}'}, ensure_ascii=False, indent=2), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
