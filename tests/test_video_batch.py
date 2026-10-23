import json
import threading
import time

import pytest

from mecha_tools import video_batch as B, video_channels as V


@pytest.fixture
def batch_env(tmp_path, monkeypatch):
    monkeypatch.setattr(V, 'ROOT', tmp_path)
    (tmp_path / 'config').mkdir()
    (tmp_path / 'dreamina.exe').write_bytes(b'offline fixture')
    V.write(tmp_path / 'config/video_channels.json', {
        'jimeng': {'executable': 'dreamina.exe', 'model_version': 'seedance2.0mini', 'resolution': '720p'},
        'runninghub': {'app_id': 'app', 'instance_type': 'plus', 'resolution': '720p'},
        'runninghub_model': {'enabled': False, 'endpoint': '/openapi/v2/rhart-video/sparkvideo-2.0-mini/multimodal-video',
                             'query_endpoint': '/openapi/v2/query', 'upload_endpoint': '/openapi/v2/media/upload/binary',
                             'resolution': '480p', 'ratio': '16:9'}})
    jobs = [{'id': f'S{i:03d}', 'seconds': 15, 'prompt': '生成规格：总时长5秒。机器人挥手。', 'images': []}
            for i in range(1, 13)]
    manifest = tmp_path / 'jobs.json'
    V.write(manifest, {'jobs': jobs})
    return manifest, tmp_path / 'state'


def complete(root, jid, provider):
    path = V.task_dir(root, jid, provider) / 'task.json'
    state = V.read(path)
    state.update(status='success', files=[])
    V.write(path, state)
    return state


def fast_run(manifest, root, **kw):
    return B.run(manifest, root, execute=True, overrides={
        'poll_interval_seconds': 0, 'max_wait_seconds': 3, **kw})


def test_primary_success_is_concurrent_and_never_calls_fallback(batch_env, monkeypatch):
    manifest, root = batch_env
    active = 0
    high = 0
    lock = threading.Lock()
    calls = []
    def submit(prepared, directory):
        nonlocal active, high
        assert prepared['provider'] == 'jimeng'
        assert '--model_version=seedance2.0mini' in prepared['command']
        assert '--duration=5' in prepared['command']  # prompt overrides manifest 15
        with lock:
            active += 1
            high = max(high, active)
            calls.append(prepared['job']['id'])
        return {'status': 'submitted', 'task_id': 'paid-' + prepared['job']['id']}
    def poll(root, jid, provider):
        nonlocal active
        time.sleep(.02)
        with lock: active -= 1
        return complete(root, jid, provider)
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', poll)
    result = fast_run(manifest, root)
    assert result['counts'] == {'success': 12, 'skipped': 0, 'deferred': 0}
    assert high == 2
    assert len(calls) == 12


def test_no_credit_opens_primary_circuit_and_fallback_uses_five_slots(batch_env, monkeypatch):
    manifest, root = batch_env
    lock = threading.Lock()
    active = high = jm_calls = 0
    def submit(prepared, directory):
        nonlocal active, high, jm_calls
        with lock:
            if prepared['provider'] == 'jimeng':
                jm_calls += 1
                return {'status': 'rejected', 'task_id': None, 'response': {'fail_reason': '积分不足'}}
            nodes = prepared['request']['nodeInfoList']
            assert next(n for n in nodes if n['nodeId'] == '225')['fieldValue'] == '2'
            active += 1
            high = max(high, active)
        return {'status': 'submitted', 'task_id': 'rh-' + prepared['job']['id']}
    def poll(root, jid, provider):
        nonlocal active
        time.sleep(.04)
        with lock: active -= 1
        return complete(root, jid, provider)
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', poll)
    result = fast_run(manifest, root)
    assert result['counts']['success'] == 12
    assert high == 5
    assert 1 <= jm_calls <= 2


def test_both_fail_skips_segment_and_continues_next(batch_env, monkeypatch):
    manifest, root = batch_env
    def submit(prepared, directory):
        if prepared['job']['id'] == 'S001':
            return {'status': 'rejected', 'task_id': None, 'response': {'fail_reason': 'bad prompt'}}
        return {'status': 'submitted', 'task_id': prepared['job']['id']}
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', complete)
    result = fast_run(manifest, root)
    assert result['jobs'][0]['status'] == 'skipped'
    assert result['counts']['success'] == 11
    assert result['counts']['skipped'] == 1


def test_third_provider_only_runs_after_two_definitive_failures(batch_env, monkeypatch):
    manifest, root = batch_env
    cfg_path = V.ROOT / 'config/video_channels.json'
    cfg = V.read(cfg_path)
    cfg['runninghub_model']['enabled'] = True
    V.write(cfg_path, cfg)
    V.write(manifest, {'jobs': V.read(manifest)['jobs'][:1]})
    calls = []
    def submit(prepared, directory):
        calls.append(prepared['provider'])
        if prepared['provider'] != 'runninghub_model':
            return {'status': 'rejected', 'task_id': None, 'response': {'errorMessage': 'definitive rejection'}}
        return {'status': 'submitted', 'task_id': 'model-task'}
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', complete)
    result = fast_run(manifest, root)
    assert calls == ['jimeng', 'runninghub', 'runninghub_model']
    assert result['jobs'][0]['provider'] == 'runninghub_model'


def test_resume_failed_app_goes_to_model_without_repaying_primary(batch_env, monkeypatch):
    manifest, root = batch_env
    cfg_path = V.ROOT / 'config/video_channels.json'
    cfg = V.read(cfg_path)
    cfg['runninghub_model']['enabled'] = True
    V.write(cfg_path, cfg)
    V.write(manifest, {'jobs': V.read(manifest)['jobs'][:1]})
    V.write(root / 'S001/jimeng/task.json', {'status': 'failed', 'task_id': 'jm-old'})
    V.write(root / 'S001/runninghub/task.json', {'status': 'submitted', 'task_id': 'app-old'})
    calls = []
    def submit(prepared, directory):
        calls.append(prepared['provider'])
        return {'status': 'submitted', 'task_id': 'model-task'}
    def poll(root, jid, provider):
        if provider == 'runninghub':
            state = V.read(root / jid / provider / 'task.json')
            state.update(status='failed', response={'errorMessage': 'terminal failure'})
            V.write(root / jid / provider / 'task.json', state)
            return state
        return complete(root, jid, provider)
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', poll)
    result = fast_run(manifest, root)
    assert calls == ['runninghub_model']
    assert result['jobs'][0]['provider'] == 'runninghub_model'


def test_unknown_app_outcome_does_not_submit_model(batch_env, monkeypatch):
    manifest, root = batch_env
    V.write(manifest, {'jobs': V.read(manifest)['jobs'][:1]})
    V.write(root / 'S001/jimeng/task.json', {'status': 'failed', 'task_id': 'jm-old'})
    def submit(prepared, directory):
        if prepared['provider'] == 'runninghub':
            raise TimeoutError('response lost after possible submit')
        pytest.fail('Model must wait for app reconciliation')
    monkeypatch.setattr(V, 'submit_remote', submit)
    result = fast_run(manifest, root)
    assert result['jobs'][0]['status'] == 'deferred'
    assert V.read(root / 'S001/runninghub/task.json')['status'] == 'unknown'
    assert not (root / 'S001/runninghub_model/task.json').exists()


def test_enterprise_model_has_independent_twenty_task_cap(batch_env, monkeypatch):
    manifest, root = batch_env
    sample = V.read(manifest)['jobs'][0]
    V.write(manifest, {'jobs': [{**sample, 'id': f'S{i:03d}'} for i in range(1, 26)]})
    cfg_path = V.ROOT / 'config/video_channels.json'
    cfg = V.read(cfg_path)
    cfg['runninghub_model']['enabled'] = True
    V.write(cfg_path, cfg)
    lock = threading.Lock()
    active = high = 0
    release = threading.Event()
    def submit(prepared, directory):
        nonlocal active, high
        provider = prepared['provider']
        if provider in ('jimeng', 'runninghub'):
            return {'status': 'rejected', 'task_id': None, 'response': {'errorMessage': 'definitive rejection'}}
        with lock:
            active += 1
            high = max(high, active)
            if active == 20:
                release.set()
        return {'status': 'submitted', 'task_id': provider + prepared['job']['id']}
    def poll(root, jid, provider):
        nonlocal active
        assert release.wait(2)
        with lock:
            active -= 1
        return complete(root, jid, provider)
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', poll)
    result = fast_run(manifest, root)
    assert result['counts']['success'] == 25
    assert high == 20


def test_uncertain_submit_defers_without_duplicate_fallback(batch_env, monkeypatch):
    manifest, root = batch_env
    rh_calls = []
    def submit(prepared, directory):
        if prepared['provider'] == 'runninghub': rh_calls.append(prepared['job']['id'])
        if prepared['job']['id'] == 'S001': raise TimeoutError('response lost')
        return {'status': 'submitted', 'task_id': prepared['job']['id']}
    monkeypatch.setattr(V, 'submit_remote', submit)
    monkeypatch.setattr(V, 'poll', complete)
    result = fast_run(manifest, root)
    assert result['counts'] == {'success': 11, 'skipped': 0, 'deferred': 1}
    assert not rh_calls
    assert V.read(root / 'S001/jimeng/task.json')['status'] == 'unknown'


def test_resume_existing_fallback_does_not_repay_primary(batch_env, monkeypatch):
    manifest, root = batch_env
    V.write(manifest, {'jobs': V.read(manifest)['jobs'][:1]})
    V.write(root / 'S001/jimeng/task.json', {'status': 'failed', 'task_id': 'jm-old'})
    V.write(root / 'S001/runninghub/task.json', {'status': 'submitted', 'task_id': 'rh-old'})
    def no_submit(*args): pytest.fail('Resume must never submit')
    monkeypatch.setattr(V, 'submit_remote', no_submit)
    monkeypatch.setattr(V, 'poll', complete)
    result = fast_run(manifest, root)
    assert result['counts']['success'] == 1
    assert result['jobs'][0]['provider'] == 'runninghub'


def test_terminal_primary_generation_failure_falls_back(batch_env, monkeypatch):
    manifest, root = batch_env
    V.write(manifest, {'jobs': V.read(manifest)['jobs'][:1]})
    monkeypatch.setattr(V, 'submit_remote', lambda p, d: {'status': 'submitted', 'task_id': p['provider']})
    def poll(root, jid, provider):
        if provider == 'jimeng':
            state = V.read(root / jid / provider / 'task.json')
            state.update(status='failed', response={'fail_reason': 'upstream generation failed'})
            V.write(root / jid / provider / 'task.json', state)
            return state
        return complete(root, jid, provider)
    monkeypatch.setattr(V, 'poll', poll)
    result = fast_run(manifest, root)
    assert result['jobs'][0]['provider'] == 'runninghub'


def test_query_errors_do_not_stop_next_job_or_duplicate_paid_task(batch_env, monkeypatch):
    manifest, root = batch_env
    monkeypatch.setattr(V, 'submit_remote', lambda p, d: {'status': 'submitted', 'task_id': p['job']['id']})
    def poll(root, jid, provider):
        if jid == 'S001': raise ConnectionError('download temporarily failed')
        return complete(root, jid, provider)
    monkeypatch.setattr(V, 'poll', poll)
    result = fast_run(manifest, root)
    assert result['counts']['deferred'] == 1
    assert result['counts']['success'] == 11
    assert not (root / 'S001/runninghub/task.json').exists()


def test_concurrency_limit_response_reduces_future_primary_limit(batch_env, monkeypatch):
    manifest, root = batch_env
    monkeypatch.setattr(V, 'submit_remote', lambda p, d:
        {'status': 'rejected', 'task_id': None, 'response': {'msg': 'concurrent limit'}} if p['provider'] == 'jimeng'
        else {'status': 'submitted', 'task_id': p['job']['id']})
    monkeypatch.setattr(V, 'poll', complete)
    result = fast_run(manifest, root)
    assert result['counts']['success'] == 12
    assert result['effective_workers']['jimeng'] == 1


def test_invalid_duration_job_skipped_without_stopping_batch(batch_env, monkeypatch):
    manifest, root = batch_env
    data = V.read(manifest)
    data['jobs'][0]['prompt'] = '总时长5秒，总时长6秒'
    V.write(manifest, data)
    monkeypatch.setattr(V, 'submit_remote', lambda p, d: {'status': 'submitted', 'task_id': p['job']['id']})
    monkeypatch.setattr(V, 'poll', complete)
    result = fast_run(manifest, root)
    assert result['counts']['skipped'] == 1
    assert result['counts']['success'] == 11


def test_batch_dry_run_is_unpaid_and_explicit_about_resolution(batch_env):
    manifest, root = batch_env
    result = B.run(manifest, root)
    assert result['dry_run']
    assert not root.exists()
    assert result['jobs'][0]['providers']['jimeng']['job']['seconds'] == 5
    assert '--model_version=seedance2.0mini' in result['jobs'][0]['providers']['jimeng']['command']


def test_ten_dreamina_workers_do_not_expand_other_provider_limits(batch_env):
    assert B.settings({'jimeng_workers': 10})['jimeng_workers'] == 10
    for overrides in ({'jimeng_workers': 11}, {'runninghub_workers': 6},
                      {'runninghub_model_workers': 21}, {'jimeng_workers': 0}):
        with pytest.raises(V.VideoError, match='Concurrency'):
            B.settings(overrides)
