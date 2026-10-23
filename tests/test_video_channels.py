import json
from pathlib import Path

import pytest

from mecha_tools import video_channels as V


@pytest.fixture
def job(tmp_path, monkeypatch):
    cfg = tmp_path / 'config'
    cfg.mkdir()
    (cfg / 'video_channels.json').write_text(json.dumps({
        'runninghub': {'app_id': 'app', 'instance_type': 'plus', 'resolution': '480p'},
        'runninghub_model': {'enabled': False, 'endpoint': '/openapi/v2/rhart-video/sparkvideo-2.0-mini/multimodal-video',
                             'query_endpoint': '/openapi/v2/query', 'upload_endpoint': '/openapi/v2/media/upload/binary',
                             'resolution': '480p', 'ratio': '16:9'},
        'jimeng': {'executable': 'dreamina.exe', 'resolution': '720p'},
    }))
    (tmp_path / 'dreamina.exe').write_bytes(b'test fixture; never executed')
    (tmp_path / 'red.png').write_bytes(b'red image fixture')
    (tmp_path / 'blue.png').write_bytes(b'blue image fixture')
    monkeypatch.setattr(V, 'ROOT', tmp_path)
    return {'id': 'S001', 'seconds': 5, 'prompt': '生成规格：总时长5秒。{{asset:红机器人}}挥手，@image2转头',
            'images': [{'name': '红机器人', 'path': 'red.png'}, {'name': '蓝机器人', 'path': 'blue.png'}]}


def test_bindings_follow_asset_order_for_both_providers(job, tmp_path):
    for provider in V.PROVIDERS:
        result = V.plan(job, provider, tmp_path)
        assert result['job']['prompt'] == '生成规格：总时长5秒。参考图1（红机器人）挥手，参考图2转头'
        assert [b['name'] for b in result['bindings']] == ['红机器人', '蓝机器人']
        assert [b['cited'] for b in result['binding_audit']['slots']] == [True, True]
        assert result['binding_audit']['errors'] == []


def test_uploaded_image_without_prompt_slot_is_rejected(job, tmp_path):
    job['prompt'] = '生成规格：总时长5秒。{{asset:红机器人}}挥手'
    with pytest.raises(V.VideoError, match='slot 2'):
        V.plan(job, 'jimeng', tmp_path)


def test_reviewed_local_slots_compile_only_with_real_bound_images(job, tmp_path):
    source = ('生成规格：总时长5秒。\n无实传参考图；以下为本段文字临时视觉设定：'
              '本地参考文件已复核，平台上传尚未进行；\n'
              '本地参考1：红色身份。\n本地参考2：蓝色身份。\n对白：你好。')
    job['prompt'] = source
    result = V.normalize_job(job, tmp_path)
    assert '参考图1（红机器人）：红色身份。' in result['prompt']
    assert '参考图2（蓝机器人）：蓝色身份。' in result['prompt']
    assert result['prompt'].endswith('对白：你好。')
    assert result['binding_compilation']['source_prompt_sha256'] == V.hashlib.sha256(source.encode()).hexdigest()
    assert V.normalize_job(result, tmp_path) == result
    job['images'].reverse()
    reverse = V.normalize_job(job, tmp_path)
    assert '参考图1（蓝机器人）：红色身份。' in reverse['prompt']
    job['prompt'] = source.replace('本地参考2：', '本地参考3：')
    with pytest.raises(V.VideoError, match='Local image reference 3'):
        V.normalize_job(job, tmp_path)


def test_named_prompt_slot_must_not_point_to_other_image(job, tmp_path):
    job['prompt'] = '生成规格：总时长5秒。参考图1（蓝机器人）挥手，参考图2（蓝机器人）转头'
    with pytest.raises(V.VideoError, match='labelled as'):
        V.plan(job, 'runninghub', tmp_path)


def test_runninghub_duration_is_option_index_and_unused_slots_clear(job, tmp_path):
    job['seconds'] = 15
    job['prompt'] = job['prompt'].replace('总时长5秒', '总时长15秒')
    nodes = V.plan(job, 'runninghub', tmp_path)['request']['nodeInfoList']
    fields = {(n['nodeId'], n['fieldName']): n['fieldValue'] for n in nodes}
    assert fields['205', 'select'] == '11'
    assert fields['231', 'image'] == 'UPLOAD_SLOT_1'
    assert fields['232', 'image'] == 'UPLOAD_SLOT_2'
    assert fields['233', 'image'] == fields['239', 'image'] == 'None'


def test_jimeng_has_repeated_image_args_and_no_shell(job, tmp_path):
    command = V.plan(job, 'jimeng', tmp_path)['command']
    assert command[1] == 'multimodal2video'
    assert command.count('--image') == 2
    assert '--video_resolution=720p' in command
    assert '--poll=0' in command
    assert not any(x.startswith('--model_version') for x in command)


@pytest.mark.parametrize('prompt', ['@image3出现', '{{asset:未知角色}}出现', '@audio1对白', '参考图9的人物'])
def test_missing_reference_rejected_before_network(job, tmp_path, prompt):
    job['prompt'] = prompt
    with pytest.raises(V.VideoError):
        V.plan(job, 'runninghub', tmp_path)


def test_four_seconds_valid_only_for_jimeng(job, tmp_path):
    job['seconds'] = 4
    job['prompt'] = job['prompt'].replace('总时长5秒', '总时长4秒')
    V.plan(job, 'jimeng', tmp_path)
    with pytest.raises(V.VideoError, match='5–15'):
        V.plan(job, 'runninghub', tmp_path)


def test_dry_run_creates_no_paid_task_marker(job, tmp_path):
    state = tmp_path / 'state'
    result = V.submit(job, 'runninghub', tmp_path, state)
    assert result['dry_run']
    assert not state.exists()


def test_task_id_saved_and_duplicate_cross_provider_blocked(job, tmp_path, monkeypatch):
    calls = []
    def accept(prepared, directory):
        calls.append(prepared['provider'])
        return {'status': 'submitted', 'task_id': 'paid-task-1'}
    monkeypatch.setattr(V, 'submit_remote', accept)
    state = tmp_path / 'state'
    V.submit(job, 'runninghub', tmp_path, state, execute=True)
    assert V.read(state / 'S001/runninghub/task.json')['task_id'] == 'paid-task-1'
    for provider in V.PROVIDERS:
        with pytest.raises(V.VideoError, match='already attempted'):
            V.submit(job, provider, tmp_path, state, execute=True)
    assert calls == ['runninghub']


def test_network_timeout_marks_unknown_and_does_not_switch(job, tmp_path, monkeypatch):
    def timeout(*args):
        raise TimeoutError('simulate lost response after remote accepted')
    monkeypatch.setattr(V, 'submit_remote', timeout)
    state = tmp_path / 'state'
    with pytest.raises(V.VideoError, match='uncertain'):
        V.submit(job, 'runninghub', tmp_path, state, execute=True)
    assert V.read(state / 'S001/runninghub/task.json')['status'] == 'unknown'
    with pytest.raises(V.VideoError, match='already attempted'):
        V.submit(job, 'jimeng', tmp_path, state, execute=True)


def test_explicit_provider_switch_after_definitive_rejection(job, tmp_path, monkeypatch):
    state = tmp_path / 'state'
    monkeypatch.setattr(V, 'submit_remote', lambda *args: {'status': 'rejected', 'task_id': None})
    V.submit(job, 'runninghub', tmp_path, state, execute=True)
    monkeypatch.setattr(V, 'submit_remote', lambda *args: {'status': 'submitted', 'task_id': 'jimeng-id'})
    result = V.submit(job, 'jimeng', tmp_path, state, execute=True)
    assert result['task_id'] == 'jimeng-id'


def test_secrets_redacted_in_nested_responses(tmp_path):
    path = tmp_path / 'result.json'
    V.write(path, {'apiKey': 'sensitive', 'data': {'netWssUrl': 'ws-secret', 'access_token': 'oauth-secret'}})
    text = path.read_text()
    assert all(secret not in text for secret in ['sensitive', 'ws-secret', 'oauth-secret'])


def test_missing_image_and_path_traversal_job_rejected(job, tmp_path):
    job['id'] = '../escape'
    with pytest.raises(V.VideoError):
        V.plan(job, 'runninghub', tmp_path)
    job['id'] = 'S001'
    job['images'][0]['path'] = 'missing.png'
    with pytest.raises(V.VideoError, match='does not exist'):
        V.plan(job, 'runninghub', tmp_path)


def test_runninghub_uses_each_uploaded_filename_in_its_own_slot(job, tmp_path, monkeypatch):
    sent = []
    class Response:
        status_code = 200
        def __init__(self, value): self.value = value
        def raise_for_status(self): pass
        def json(self): return self.value
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url, **kwargs):
            sent.append((url, kwargs))
            if 'files' in kwargs:
                return Response({'code': 0, 'data': {'fileName': 'api/' + kwargs['files']['file'][0]}})
            return Response({'code': 0, 'data': {'taskId': 'accepted'}})
    monkeypatch.setattr(V, 'runninghub_key', lambda: 'secret-test-key')
    monkeypatch.setattr(V.httpx, 'Client', Client)
    result = V.submit_remote(V.plan(job, 'runninghub', tmp_path), tmp_path)
    assert result['task_id'] == 'accepted'
    body = sent[-1][1]['json']
    images = {n['nodeId']: n['fieldValue'] for n in body['nodeInfoList'] if n['fieldName'] == 'image'}
    assert images['231'] == 'api/red.png'
    assert images['232'] == 'api/blue.png'
    assert images['233'] == 'None'


def test_model_plan_uses_mini_480p_ratio_and_prompt_duration(job, tmp_path):
    job['seconds'] = 15
    result = V.plan(job, 'runninghub_model', tmp_path)
    body = result['request']
    assert body['resolution'] == '480p'
    assert body['ratio'] == '16:9'
    assert body['duration'] == '5'
    assert body['imageUrls'] == ['UPLOAD_URL_1', 'UPLOAD_URL_2']
    assert '@Image 1（红机器人）' in body['prompt']
    assert '@Image 2' in body['prompt']


def test_model_stays_disabled_before_enterprise_configuration(job, tmp_path, monkeypatch):
    monkeypatch.setattr(V, 'runninghub_key', lambda: pytest.fail('Disabled model must not read credentials'))
    with pytest.raises(V.RejectedError, match='disabled'):
        V.submit_remote(V.plan(job, 'runninghub_model', tmp_path), tmp_path)
    state_root = tmp_path / 'state'
    with pytest.raises(V.RejectedError, match='disabled'):
        V.submit(job, 'runninghub_model', tmp_path, state_root, execute=True)
    assert not (state_root / 'S001/runninghub_model/task.json').exists()


def test_model_upload_uses_download_urls_and_submits_distinct_endpoint(job, tmp_path, monkeypatch):
    cfg_path = tmp_path / 'config/video_channels.json'
    cfg = V.read(cfg_path)
    cfg['runninghub_model']['enabled'] = True
    V.write(cfg_path, cfg)
    sent = []
    class Response:
        status_code = 200
        def __init__(self, value): self.value = value
        def raise_for_status(self): pass
        def json(self): return self.value
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url, **kwargs):
            sent.append((url, kwargs))
            if 'files' in kwargs:
                name = kwargs['files']['file'][0]
                return Response({'code': 0, 'data': {'fileName': 'wrong/' + name,
                                                      'download_url': 'https://assets.example/' + name}})
            return Response({'taskId': 'model-task', 'status': 'RUNNING'})
    monkeypatch.setattr(V, 'runninghub_key', lambda: 'secret-test-key')
    monkeypatch.setattr(V.httpx, 'Client', Client)
    result = V.submit_remote(V.plan(job, 'runninghub_model', tmp_path), tmp_path)
    assert result['task_id'] == 'model-task'
    assert sent[-1][0].endswith('/openapi/v2/rhart-video/sparkvideo-2.0-mini/multimodal-video')
    assert sent[-1][1]['json']['imageUrls'] == ['https://assets.example/red.png', 'https://assets.example/blue.png']
    assert 'apiKey' not in sent[-1][1]['json']


def test_model_ambiguous_submit_is_journaled_unknown_not_retried(job, tmp_path, monkeypatch):
    cfg_path = tmp_path / 'config/video_channels.json'
    cfg = V.read(cfg_path)
    cfg['runninghub_model']['enabled'] = True
    V.write(cfg_path, cfg)
    class Response:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {'status': 'RUNNING'}
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url, **kwargs): return Response()
    monkeypatch.setattr(V, 'runninghub_key', lambda: 'secret-test-key')
    monkeypatch.setattr(V.httpx, 'Client', Client)
    text_only = {**job, 'images': [], 'prompt': '总时长5秒。机器人挥手。'}
    root = tmp_path / 'state'
    with pytest.raises(V.VideoError, match='uncertain'):
        V.submit(text_only, 'runninghub_model', tmp_path, root, execute=True)
    assert V.read(root / 'S001/runninghub_model/task.json')['status'] == 'unknown'
    with pytest.raises(V.VideoError, match='already attempted'):
        V.submit(text_only, 'runninghub', tmp_path, root, execute=True)


def test_model_query_failure_is_terminal_without_app_output_endpoint(job, tmp_path, monkeypatch):
    directory = V.task_dir(tmp_path / 'state', 'S001', 'runninghub_model')
    V.write(directory / 'task.json', {'task_id': 'model-task', 'status': 'submitted'})
    sent = []
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'taskId': 'model-task', 'status': 'FAILED', 'errorMessage': 'generation failed'}
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url, **kwargs):
            sent.append((url, kwargs))
            return Response()
    monkeypatch.setattr(V, 'runninghub_key', lambda: 'secret-test-key')
    monkeypatch.setattr(V.httpx, 'Client', Client)
    state = V.poll(tmp_path / 'state', 'S001', 'runninghub_model')
    assert state['status'] == 'failed'
    assert sent[0][0].endswith('/openapi/v2/query')
    assert sent[0][1]['json'] == {'taskId': 'model-task'}


def test_model_success_downloads_mp4_and_keeps_task_id(job, tmp_path, monkeypatch):
    directory = V.task_dir(tmp_path / 'state', 'S001', 'runninghub_model')
    V.write(directory / 'task.json', {'task_id': 'model-task', 'status': 'submitted'})
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {'taskId': 'model-task', 'status': 'SUCCESS',
                    'results': [{'url': 'https://assets.example/clip.mp4?token=temporary', 'outputType': 'mp4'}]}
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url, **kwargs): return Response()
    class Media:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def raise_for_status(self): pass
        def iter_bytes(self): yield b'mock video bytes'
    class Probe:
        returncode = 0
        stdout = '{"streams":[{"codec_type":"video"}]}'
    monkeypatch.setattr(V, 'runninghub_key', lambda: 'secret-test-key')
    monkeypatch.setattr(V.httpx, 'Client', Client)
    monkeypatch.setattr(V.httpx, 'stream', lambda *args, **kwargs: Media())
    monkeypatch.setattr(V.subprocess, 'run', lambda *args, **kwargs: Probe())
    state = V.poll(tmp_path / 'state', 'S001', 'runninghub_model')
    assert state['status'] == 'success'
    assert state['task_id'] == 'model-task'
    assert Path(state['files'][0]).read_bytes() == b'mock video bytes'


def test_remote_success_without_local_video_is_not_completed(job, tmp_path, monkeypatch):
    directory = V.task_dir(tmp_path / 'state', 'S001', 'jimeng')
    V.write(directory / 'task.json', {'task_id': 'already-paid', 'status': 'submitted'})
    monkeypatch.setattr(V, 'cli_json', lambda *args: {'gen_status': 'success'})
    with pytest.raises(V.VideoError, match='download is missing'):
        V.poll(tmp_path / 'state', 'S001', 'jimeng')
    assert V.read(directory / 'task.json')['task_id'] == 'already-paid'


def test_disabled_runninghub_blocks_new_submission_before_network(job, tmp_path, monkeypatch):
    cfg_path = tmp_path / 'config/video_channels.json'
    cfg = V.read(cfg_path)
    cfg['runninghub']['enabled'] = False
    V.write(cfg_path, cfg)
    monkeypatch.setattr(V, 'submit_remote', lambda *a: pytest.fail('must not submit'))
    with pytest.raises(V.RejectedError, match='disabled by user'):
        V.submit(job, 'runninghub', tmp_path, tmp_path / 'state', execute=True)
    assert not (tmp_path / 'state').exists()


def test_cli_download_error_recovers_existing_paid_output_without_resubmit(job, tmp_path, monkeypatch):
    directory = V.task_dir(tmp_path / 'state', 'S001', 'jimeng')
    V.write(directory / 'task.json', {'task_id': 'already-paid', 'status': 'submitted'})
    calls = []
    def query(args):
        calls.append(args)
        if any(a.startswith('--download_dir=') for a in args):
            raise V.VideoError('non-JSON CLI download failure')
        return {'gen_status': 'success', 'result_json': {'videos': [{'video_url': 'https://assets.example/paid.mp4'}]}}
    class Media:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def raise_for_status(self): pass
        def iter_bytes(self): yield b'existing video'
    class Probe:
        returncode = 0
        stdout = '{"streams":[{"codec_type":"video"}]}'
    monkeypatch.setattr(V, 'cli_json', query)
    monkeypatch.setattr(V, 'submit_remote', lambda *a: pytest.fail('must not regenerate'))
    monkeypatch.setattr(V.httpx, 'stream', lambda *a, **kw: Media())
    monkeypatch.setattr(V.subprocess, 'run', lambda *a, **kw: Probe())
    state = V.poll(tmp_path / 'state', 'S001', 'jimeng')
    assert state['status'] == 'success' and state['task_id'] == 'already-paid'
    assert Path(state['files'][0]).read_bytes() == b'existing video'
    assert len(calls) == 2 and all('query_result' in a for a in calls)


def test_prompt_duration_overrides_manifest_without_padding(job, tmp_path):
    job['seconds'] = 15
    result = V.plan(job, 'runninghub', tmp_path)
    assert result['job']['seconds'] == 5
    assert result['job']['manifest_seconds'] == 15
    assert result['job']['duration_source'] == 'prompt'
    assert next(n for n in result['request']['nodeInfoList'] if n['nodeId'] == '205')['fieldValue'] == '1'


@pytest.mark.parametrize('prompt', ['没有声明总时长', '总时长5秒，总时长6秒', '总时长5.5秒', '总时长5秒\n输出设置：时长6秒',
                                 '总时长5秒\n输出设置\n时长6秒\n正向锁定\n稳定主体'])
def test_ambiguous_prompt_duration_rejected(prompt):
    with pytest.raises(V.VideoError):
        V.prompt_seconds(prompt)


def test_cut_times_do_not_replace_total():
    assert V.prompt_seconds('总时长10秒\nCUT1 0–3秒\nCUT2 3–10秒') == 10


def test_cli_exit_zero_can_still_report_rejection(job, tmp_path, monkeypatch):
    monkeypatch.setattr(V, 'cli_json', lambda *args: {'submit_id': '', 'gen_status': 'fail', 'fail_reason': '积分不足'})
    result = V.submit_remote(V.plan(job, 'jimeng', tmp_path), tmp_path)
    assert result['status'] == 'rejected'
    assert not result['task_id']


def test_known_rejection_is_safe_for_fallback(job, tmp_path, monkeypatch):
    def reject(*args):
        raise V.RejectedError('login invalid before submit')
    monkeypatch.setattr(V, 'submit_remote', reject)
    state = V.submit(job, 'jimeng', tmp_path, tmp_path/'state', execute=True)
    assert state['status'] == 'rejected'


def test_asset_modified_after_manifest_is_not_silently_rebound(job, tmp_path):
    normalized = V.normalize_job(job, tmp_path)
    (tmp_path/'red.png').write_bytes(b'different image')
    with pytest.raises(V.VideoError, match='Asset changed'):
        V.normalize_job(normalized, tmp_path)
