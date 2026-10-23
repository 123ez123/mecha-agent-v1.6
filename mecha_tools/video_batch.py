"""Concurrent, resumable ordered-provider queue. No paid retries on ambiguity."""
from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import video_channels as V


class Lane:
    def __init__(self, limit):
        self.limit = limit
        self.active = 0
        self.disabled = ''
        self.condition = threading.Condition()

    def acquire(self, resume=False):
        with self.condition:
            while self.active >= self.limit and (resume or not self.disabled):
                self.condition.wait()
            if self.disabled and not resume:
                return False
            self.active += 1
            return True

    def release(self):
        with self.condition:
            self.active -= 1
            self.condition.notify_all()

    def failure(self, reason):
        with self.condition:
            reason = reason.lower()
            if any(term in reason for term in ('余额不足', '积分不足', 'insufficient', 'not enough',
                                               'notenough', 'creditnot', 'wallet', 'login',
                                               'credential', 'token_invalid', 'unauthorized',
                                               'apikey_un', 'confirmationrequired')):
                self.disabled = reason[:300]
            if any(term in reason for term in ('concurrent', '并发', 'queue_maxed', 'rate limit', '429',
                                               'too many', 'too_many', 'task_limit', '请求频繁')):
                self.limit = 1
            self.condition.notify_all()


def reason_of(state):
    response = state.get('response') or {}
    return str(state.get('error') or response.get('fail_reason') or response.get('errorMessage') or response.get('msg')
               or response.get('data') or state.get('status'))[:1000]


class Queue:
    def __init__(self, base, state_root, settings, notify=None):
        self.base = Path(base)
        self.root = Path(state_root)
        self.settings = settings
        self.lanes = {provider: Lane(settings[provider + '_workers']) for provider in V.PROVIDERS}
        self.notify = notify or (lambda result: None)

    def attempt(self, job, provider):
        path = V.task_dir(self.root, job['id'], provider) / 'task.json'
        state = V.read(path) if path.exists() else None
        if state and state['status'] in ('rejected', 'failed'):
            reason = reason_of(state)
            self.lanes[provider].failure(reason)
            return {'outcome': 'failed', 'provider': provider, 'reason': reason}
        if state and not state.get('task_id'):
            return {'outcome': 'deferred', 'provider': provider, 'reason': 'Prior submission outcome is unknown; retained for reconciliation'}
        try:
            prepared = V.plan(job, provider, self.base)
        except Exception as exc:
            return {'outcome': 'deferred' if state else 'failed', 'provider': provider,
                    'reason': str(exc), 'stage': 'preflight'}
        if state:
            request_file = path.parent / 'request.json'
            if request_file.exists() and V.read(request_file)['job'] != prepared['job']:
                return {'outcome': 'deferred', 'provider': provider,
                        'reason': 'Prompt or assets changed since submission; use a new version job ID'}
        if state and state['status'] == 'success' and state.get('files') and all(Path(p).is_file() for p in state['files']):
            return {'outcome': 'success', 'provider': provider, 'state': state, 'reused': True}
        lane = self.lanes[provider]
        if not lane.acquire(resume=bool(state)):
            return {'outcome': 'failed', 'provider': provider, 'reason': lane.disabled, 'circuit_open': True}
        try:
            if state is None:
                try:
                    state = V.submit(job, provider, self.base, self.root, execute=True)
                except Exception as exc:
                    # Upload/preflight failures can be definitive; uncertain
                    # submits retain their journal and may not fall back.
                    saved = V.read(path) if path.exists() else None
                    if saved and saved['status'] in ('unknown', 'submitting', 'submitted', 'success'):
                        return {'outcome': 'deferred', 'provider': provider, 'reason': str(exc)}
                    return {'outcome': 'failed', 'provider': provider, 'reason': str(exc)}
            if state['status'] in ('rejected', 'failed'):
                reason = reason_of(state)
                lane.failure(reason)
                return {'outcome': 'failed', 'provider': provider, 'reason': reason}
            deadline = time.monotonic() + self.settings['max_wait_seconds']
            errors = 0
            while time.monotonic() < deadline:
                try:
                    state = V.poll(self.root, job['id'], provider)
                    if state['status'] == 'success':
                        return {'outcome': 'success', 'provider': provider, 'state': state}
                    if state['status'] in ('failed', 'rejected'):
                        reason = reason_of(state)
                        lane.failure(reason)
                        return {'outcome': 'failed', 'provider': provider, 'reason': reason}
                    if state['status'] == 'unknown':
                        errors += 1
                    else:
                        errors = 0
                except Exception as exc:
                    errors += 1
                    if errors >= self.settings['max_query_errors']:
                        return {'outcome': 'deferred', 'provider': provider,
                                'reason': f'Query/download failed: {exc}; resume the existing task ID'}
                if errors >= self.settings['max_query_errors']:
                    return {'outcome': 'deferred', 'provider': provider,
                            'reason': 'Repeated unrecognized query responses; retain task ID'}
                time.sleep(self.settings['poll_interval_seconds'])
            return {'outcome': 'deferred', 'provider': provider,
                    'reason': 'Wait budget reached; continue next segment and retain task ID'}
        finally:
            lane.release()

    def process(self, job):
        attempts = []
        try:
            # On resume, a fallback task takes priority over a fresh primary
            # submit, even if a previously failed provider is now healthy.
            existing = [(provider, V.read(V.task_dir(self.root, job['id'], provider) / 'task.json'))
                        for provider in V.PROVIDERS
                        if (V.task_dir(self.root, job['id'], provider) / 'task.json').exists()]
            active = [(p, s) for p, s in existing if s['status'] not in ('failed', 'rejected')]
            if len(active) > 1:
                return {'id': job['id'], 'status': 'deferred', 'reason': 'Multiple prior live tasks; manual reconciliation required'}
            route = [self.settings[k] for k in ('primary', 'fallback', 'backup')]
            providers = route[route.index(active[0][0]):] if active else route
            for provider in providers:
                result = self.attempt(job, provider)
                attempts.append(result)
                if result['outcome'] == 'success':
                    return {'id': job['id'], 'status': 'success', 'provider': provider, 'attempts': attempts}
                if result['outcome'] == 'deferred':
                    return {'id': job['id'], 'status': 'deferred', 'attempts': attempts}
                # A resumed accepted task may now definitively fail; the
                # remaining providers are already in route order.
            return {'id': job['id'], 'status': 'skipped', 'attempts': attempts}
        except Exception as exc:
            return {'id': job.get('id', '?'), 'status': 'deferred', 'reason': str(exc), 'attempts': attempts}


def settings(overrides=None):
    cfg = {'primary': 'jimeng', 'fallback': 'runninghub', 'backup': 'runninghub_model',
           'jimeng_workers': 2, 'runninghub_workers': 5, 'runninghub_model_workers': 20,
           'poll_interval_seconds': 20,
           'max_wait_seconds': 1800, 'max_query_errors': 3}
    cfg.update(V.read(V.ROOT / 'config/video_channels.json').get('batch', {}))
    cfg.update({k: v for k, v in (overrides or {}).items() if v is not None})
    if tuple(cfg[k] for k in ('primary', 'fallback', 'backup')) != V.PROVIDERS:
        raise V.VideoError('Batch route is jimeng, runninghub app, runninghub model')
    if any(not isinstance(cfg[p + '_workers'], int) or not 1 <= cfg[p + '_workers'] <= limit
           for p, limit in (('jimeng', 10), ('runninghub', 5), ('runninghub_model', 20))):
        raise V.VideoError('Concurrency must be 1–10 for Dreamina, 1–5 for the app and 1–20 for the enterprise model')
    if cfg['poll_interval_seconds'] < 0 or cfg['max_wait_seconds'] <= 0 or cfg['max_query_errors'] < 1:
        raise V.VideoError('Invalid wait/query settings')
    return cfg


def run(manifest_path, state_root=None, execute=False, overrides=None, notify=None):
    manifest_path = Path(manifest_path).resolve()
    manifest = V.read(manifest_path)
    if manifest.get('source_final_sha256'):
        source = Path(manifest['source_final'])
        if not source.is_file() or V.hashlib.sha256(source.read_bytes()).hexdigest() != manifest['source_final_sha256']:
            raise V.VideoError('Final prompt source changed after preparing manifest; prepare it again')
    jobs = manifest.get('jobs')
    if not isinstance(jobs, list):
        raise V.VideoError('Manifest jobs must be an array')
    ids = [job.get('id') for job in jobs]
    if any(not isinstance(i, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', i) for i in ids) or len(ids) != len(set(ids)):
        raise V.VideoError('Manifest job IDs must be unique safe strings')
    cfg = settings(overrides)
    root = Path(state_root) if state_root else manifest_path.parent / 'video_tasks'
    if not execute:
        rows = []
        for job in jobs:
            row = {'id': job['id'], 'providers': {}}
            for provider in V.PROVIDERS:
                try:
                    row['providers'][provider] = V.plan(job, provider, manifest_path.parent)
                except Exception as exc:
                    row['providers'][provider] = {'error': str(exc)}
            rows.append(row)
        return {'dry_run': True, 'settings': cfg, 'jobs': rows}
    root.mkdir(parents=True, exist_ok=True)
    lock = root / 'batch.lock'
    try:
        handle = lock.open('x')
    except FileExistsError:
        raise V.VideoError('A batch is already running or needs crash recovery; inspect batch.lock before starting another')
    queue = Queue(manifest_path.parent, root, cfg, notify)
    result = {'settings': cfg, 'manifest': str(manifest_path), 'jobs': [],
              'counts': {'success': 0, 'skipped': 0, 'deferred': 0}}
    try:
        handle.write(json.dumps({'pid': V.os.getpid(), 'manifest': str(manifest_path)}))
        handle.close()
        with ThreadPoolExecutor(max_workers=sum(cfg[p + '_workers'] for p in V.PROVIDERS)) as pool:
            futures = {pool.submit(queue.process, job): job['id'] for job in jobs}
            for future in as_completed(futures):
                row = future.result()
                result['jobs'].append(row)
                result['counts'][row['status']] += 1
                result['effective_workers'] = {p: queue.lanes[p].limit for p in V.PROVIDERS}
                V.write(root / 'BATCH_REPORT.json', result)
                if notify:
                    notify({'id': row['id'], 'status': row['status'], 'provider': row.get('provider'), 'counts': dict(result['counts'])})
        result['jobs'].sort(key=lambda j: ids.index(j['id']))
        V.write(root / 'BATCH_REPORT.json', result)
        return result
    finally:
        handle.close()
        lock.unlink(missing_ok=True)
