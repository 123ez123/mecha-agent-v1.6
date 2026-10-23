"""Shared Dreamina, RunningHub app and RunningHub model entry point."""
import argparse
import json
from pathlib import Path

from mecha_tools import video_channels as V
from mecha_tools import video_batch as B
from mecha_tools import video_assembly as A


def audit_manifest(path):
    """Read-only, per-segment evidence of uploaded image order and prompt slots."""
    path = Path(path).resolve()
    manifest = V.read(path)
    problems = []
    if manifest.get('source_final_sha256'):
        source = Path(manifest['source_final'])
        if not source.is_file() or V.hashlib.sha256(source.read_bytes()).hexdigest() != manifest['source_final_sha256']:
            problems.append('Final prompt source changed after manifest preparation')
    if not isinstance(manifest.get('jobs'), list):
        raise V.VideoError('Manifest jobs must be an array')
    rows = []
    seen = set()
    for job in manifest['jobs']:
        ident = job.get('id')
        if ident in seen:
            rows.append({'id': ident, 'error': 'Duplicate job ID'})
            continue
        seen.add(ident)
        try:
            normalized = V.normalize_job(job, path.parent)
            binding = V.audit_image_bindings(normalized['prompt'], normalized['images'])
            rows.append({'id': ident, 'seconds': normalized['seconds'], 'image_count': len(binding['slots']),
                         'bindings': binding['slots'], 'warnings': binding['warnings']})
        except Exception as exc:
            rows.append({'id': ident, 'error': str(exc)})
    errors = sum('error' in row for row in rows) + len(problems)
    return {'ok': errors == 0, 'manifest': str(path), 'jobs': len(rows),
            'errors': errors, 'warnings': sum(len(row.get('warnings', [])) for row in rows),
            'problems': problems, 'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('plan', 'submit'):
        p = sub.add_parser(action)
        p.add_argument('--manifest', required=True)
        p.add_argument('--segment', required=True)
        p.add_argument('--provider', choices=V.PROVIDERS, required=True)
        p.add_argument('--state-dir')
        p.add_argument('--execute', action='store_true')
    p = sub.add_parser('poll')
    p.add_argument('--state-dir', required=True)
    p.add_argument('--segment', required=True)
    p.add_argument('--provider', choices=V.PROVIDERS, required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--final', required=True)
    p.add_argument('--assets', required=True, help='JSON mapping segment ID to named local asset files')
    p.add_argument('--out', required=True)
    p = sub.add_parser('audit', help='Read-only image/slot and prompt-duration preflight; no generation')
    p.add_argument('--manifest', required=True)
    p.add_argument('--out', help='Optional JSON report path')
    p = sub.add_parser('batch', help='Concurrent queue: jimeng, RunningHub app, RunningHub model backup')
    p.add_argument('--manifest', required=True)
    p.add_argument('--state-dir')
    p.add_argument('--execute', action='store_true')
    p.add_argument('--jimeng-workers', type=int)
    p.add_argument('--runninghub-workers', type=int)
    p.add_argument('--runninghub-model-workers', type=int)
    p.add_argument('--poll-interval', type=float)
    p.add_argument('--max-wait', type=float)
    p.add_argument('--no-stitch', action='store_true', help='Skip automatic local assembly after batch')
    p.add_argument('--out-dir')
    p = sub.add_parser('stitch', help='Assemble successful clips; visibly mark incomplete previews')
    p.add_argument('--manifest', required=True)
    p.add_argument('--state-dir', required=True)
    p.add_argument('--out-dir', required=True)
    p.add_argument('--execute', action='store_true')
    a = parser.parse_args()
    try:
        if a.action == 'audit':
            result = audit_manifest(a.manifest)
            if a.out:
                V.write(a.out, result)
        elif a.action == 'batch':
            result = B.run(a.manifest, a.state_dir, execute=a.execute, overrides={
                'jimeng_workers': a.jimeng_workers, 'runninghub_workers': a.runninghub_workers,
                'runninghub_model_workers': a.runninghub_model_workers,
                'poll_interval_seconds': a.poll_interval, 'max_wait_seconds': a.max_wait},
                notify=lambda event: print(json.dumps(event, ensure_ascii=False), flush=True))
            if a.execute and not a.no_stitch:
                root = Path(a.state_dir) if a.state_dir else Path(a.manifest).resolve().parent / 'video_tasks'
                try:
                    result['assembly'] = A.assemble(a.manifest, root, a.out_dir or root.parent / 'assembled', execute=True)
                except Exception as exc:
                    # Generation results are still useful even if local editing fails.
                    result['assembly'] = {'status': 'ASSEMBLY_ERROR', 'error': str(exc)}
                V.write(root / 'BATCH_REPORT.json', result)
        elif a.action == 'stitch':
            result = A.assemble(a.manifest, a.state_dir, a.out_dir, execute=a.execute)
        elif a.action == 'prepare':
            final = V.read(a.final)
            if final.get('status') != 'FINAL':
                raise V.VideoError('Production manifests require FINAL input')
            snapshot = final.get('review_snapshot')
            if not snapshot or not final.get('hard_qc_all_pass'):
                raise V.VideoError('Final lacks current review evidence; rerun QC, independent review and finalize')
            from mecha_tools import pipeline as P
            if final.get('run_id') and (P.run_dir(final['run_id']) / 'run.json').exists():
                if P.review_snapshot(final['run_id']) != snapshot:
                    raise V.VideoError('Final source changed after review; rerun QC and finalize')
            mapping = V.read(a.assets)
            jobs = []
            for item in final['items']:
                digest = V.hashlib.sha256(item['prompt_text'].encode('utf-8')).hexdigest()
                if digest != item.get('prompt_sha256') or digest != snapshot['prompt_hashes'].get(str(item['segment_id'])):
                    raise V.VideoError('Final prompt does not match reviewed text')
                sid = f'S{item["segment_id"]:03d}'
                if sid not in mapping:
                    raise V.VideoError(f'Explicit asset list required for {sid}; use [] for text-only')
                images = [{**image, 'path': str(V.resolve_file(image['path'], Path(a.assets).resolve().parent))}
                          for image in mapping[sid]]
                jobs.append(V.normalize_job({'id': sid, 'seconds': item['seconds'],
                                            'prompt': item['prompt_text'], 'images': images}, Path(a.assets).resolve().parent))
            V.write(a.out, {'version': 1, 'source_final': str(Path(a.final).resolve()),
                            'source_final_sha256': V.hashlib.sha256(Path(a.final).read_bytes()).hexdigest(), 'jobs': jobs})
            result = {'manifest': str(Path(a.out).resolve()), 'jobs': len(jobs)}
        elif a.action == 'poll':
            result = V.poll(a.state_dir, a.segment, a.provider)
        else:
            manifest = Path(a.manifest).resolve()
            matches = [j for j in V.read(manifest)['jobs'] if j['id'] == a.segment]
            if len(matches) != 1:
                raise V.VideoError('Segment must occur exactly once in manifest')
            state_root = a.state_dir or manifest.parent / 'video_tasks'
            result = V.submit(matches[0], a.provider, manifest.parent, state_root,
                              execute=a.action == 'submit' and a.execute)
        shown = ({k: result[k] for k in ('ok', 'manifest', 'jobs', 'errors', 'warnings', 'problems')}
                 | {'report': str(Path(a.out).resolve())} if a.action == 'audit' and a.out else result)
        print(json.dumps(V.clean(shown), ensure_ascii=False, indent=2))
        if a.action == 'audit' and not result['ok']:
            raise SystemExit(1)
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
