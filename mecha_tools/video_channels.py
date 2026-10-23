"""Video transports with shared asset binding and persistent task IDs.

The batch scheduler may switch providers after definitive failure. A timed-out
submit is unknown, never a reason to create another task. Credentials stay local.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
HOST = 'https://www.runninghub.cn'
PROVIDERS = ('jimeng', 'runninghub', 'runninghub_model')


class VideoError(RuntimeError):
    pass


class RejectedError(VideoError):
    """A known pre-submit or explicit remote rejection, safe for fallback."""


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def clean(value):
    if isinstance(value, dict):
        return {k: ('[REDACTED]' if k.lower() in ('apikey', 'authorization', 'netwssurl', 'access_token', 'refresh_token')
                    else clean(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(clean(value), ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def resolve_file(value, base):
    path = Path(value)
    return (path if path.is_absolute() else Path(base) / path).resolve()


def prompt_seconds(prompt):
    """Read the segment's declared total, never sum CUT or dialogue windows."""
    totals = re.findall(r'总时长\s*[:：=]?\s*(\d+(?:\.\d+)?)\s*秒', prompt)
    if not totals:
        first = re.match(r'^\s*(\d+(?:\.\d+)?)\s*秒', prompt)
        totals = [first[1]] if first else []
    if not totals:
        raise VideoError('Prompt must declare 总时长 N 秒 (or begin with N秒)')
    values = {float(value) for value in totals}
    if len(values) != 1:
        raise VideoError('Conflicting total durations inside prompt; do not guess')
    seconds = values.pop()
    if not seconds.is_integer() or seconds <= 0:
        raise VideoError('Prompt duration must be a positive integer; never round it')
    # Explicit output-setting duration must agree with the generation spec.
    output = re.search(r'输出设置[：:\s]*(.*?)(?=\n(?:正向锁定|硬性排除)[：:\s]|\Z)', prompt, re.S)
    if output:
        declared = re.search(r'(?:时长\s*[:：=]?\s*|^\s*)(\d+(?:\.\d+)?)\s*秒', output[1])
        if declared and float(declared[1]) != seconds:
            raise VideoError('Output settings duration conflicts with prompt total')
    return int(seconds)


def audit_image_bindings(prompt, images):
    """Check that every uploaded image has an unambiguous prompt-side slot."""
    slots = []
    errors = []
    warnings = []
    for index, image in enumerate(images, 1):
        token = f'参考图{index}'
        cited = bool(re.search(rf'参考图\s*{index}(?!\d)', prompt))
        named = f'{token}（{image["name"]}）' in prompt
        wrong_names = [other['name'] for other in images if other['name'] != image['name']
                       and f'{token}（{other["name"]}）' in prompt]
        if not cited:
            errors.append(f'Uploaded image slot {index} ({image["name"]}) is not referenced in prompt')
        if wrong_names:
            errors.append(f'Image slot {index} ({image["name"]}) is labelled as {wrong_names[0]} in prompt')
        if cited and not named and not wrong_names:
            warnings.append(f'Image slot {index} ({image["name"]}) uses only its index; add its name for review')
        slots.append({'slot': index, 'name': image['name'], 'path': image['path'],
                      'sha256': image['sha256'], 'cited': cited, 'named': named})
    return {'slots': slots, 'errors': errors, 'warnings': warnings}


def normalize_job(job, base):
    job = dict(job)
    if not re.fullmatch(r'[A-Za-z0-9_-]+', str(job.get('id', ''))):
        raise VideoError('Job id must contain only letters, digits, underscore or hyphen')
    prompt = job.get('prompt')
    if not isinstance(prompt, str) or not prompt.strip():
        raise VideoError('prompt is required')
    duration = prompt_seconds(prompt)
    if job.get('seconds') is not None and job['seconds'] != duration:
        job['manifest_seconds'] = job['seconds']
    job.update(seconds=duration, duration_source='prompt')
    if job.get('ratio', '16:9') != '16:9':
        raise VideoError('This project adapter currently supports 16:9 only')
    images = []
    for item in job.get('images', []):
        image = dict(item)
        path = resolve_file(image['path'], base)
        if not path.is_file():
            raise VideoError(f'Image does not exist: {path}')
        if not image.get('name') or image['name'] in [x['name'] for x in images]:
            raise VideoError('Each image needs a unique asset name')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if image.get('sha256') and image['sha256'] != digest:
            raise VideoError(f'Asset changed since manifest preparation: {image["name"]}')
        images.append({'name': image['name'], 'path': str(path),
                       'sha256': digest})
    if len(images) > 9:
        raise VideoError('At most 9 images are supported by the shared adapter')
    by_name = {image['name']: i for i, image in enumerate(images, 1)}

    # Reviewed production drafts can identify local slots before uploads exist.
    # Compile those slots only after real files and their hashes are validated.
    if re.search(r'本地参考\s*\d+\s*[：:]', prompt):
        source_digest = hashlib.sha256(prompt.encode('utf-8')).hexdigest()

        def replace_local(match):
            index = int(match[1])
            if not 1 <= index <= len(images):
                raise VideoError(f'Local image reference {index} has no uploaded asset')
            return f'参考图{index}（{images[index - 1]["name"]}）：'

        prompt = re.sub(r'本地参考\s*(\d+)\s*[：:]', replace_local, prompt)
        prompt = prompt.replace('无实传参考图；以下为本段文字临时视觉设定：',
                                '本段参考图按下列编号绑定；以下为本段视觉设定：')
        prompt = prompt.replace('本地参考文件已复核，平台上传尚未进行；',
                                '参考文件已复核，图片按编号顺序传入；')
        job['binding_compilation'] = {'version': 1, 'source_prompt_sha256': source_digest,
                                      'operation': 'local_slots_to_bound_images'}

    def replace_asset(match):
        name = match[1].strip()
        if name not in by_name:
            raise VideoError(f'Unbound asset in prompt: {name}')
        return f'参考图{by_name[name]}（{name}）'

    prompt = re.sub(r'\{\{asset:([^}]+)\}\}', replace_asset, prompt)

    def replace_index(match):
        i = int(match[1])
        if not 1 <= i <= len(images):
            raise VideoError(f'Image reference {i} has no uploaded asset')
        return f'参考图{i}'

    prompt = re.sub(r'@(?:image\s*|图片\s*)(\d+)', replace_index, prompt, flags=re.I)
    for match in re.finditer(r'参考图\s*(\d+)', prompt):
        if not 1 <= int(match[1]) <= len(images):
            raise VideoError(f'Image reference {match[1]} has no uploaded asset')
    if re.search(r'@(?:video|audio|视频|音频)', prompt, re.I):
        raise VideoError('Audio/video reference uploads are not implemented in this adapter')
    binding_audit = audit_image_bindings(prompt, images)
    if binding_audit['errors']:
        raise VideoError('; '.join(binding_audit['errors']))
    job.update(prompt=prompt, images=images, ratio='16:9')
    return job


def plan(job, provider, base=ROOT):
    if provider not in PROVIDERS:
        raise VideoError('Unknown provider')
    job = normalize_job(job, base)
    minimum = 5 if provider == 'runninghub' else 4
    if not minimum <= job['seconds'] <= 15:
        raise VideoError(f'{provider} supports {minimum}–15 seconds; resegment instead of silently padding')
    cfg = read(ROOT / 'config' / 'video_channels.json')[provider]
    if provider == 'jimeng' and cfg.get('model_version') == 'seedance2.0mini' and cfg['resolution'] != '720p':
        raise RejectedError('Current official CLI supports Seedance 2.0 Mini at 720p only')
    if provider == 'runninghub' and cfg['resolution'] not in ('480p', '720p'):
        raise RejectedError('RunningHub resolution must be 480p or 720p')
    if provider == 'runninghub_model' and (cfg.get('resolution') != '480p' or cfg.get('ratio') != '16:9'):
        raise RejectedError('RunningHub model backup must use 480p and 16:9')
    bindings = [{'slot': i, **image} for i, image in enumerate(job['images'], 1)]
    result = {'provider': provider, 'job': job, 'bindings': bindings, 'config': cfg,
              'binding_audit': audit_image_bindings(job['prompt'], job['images'])}
    if provider == 'runninghub':
        nodes = [{'nodeId': '250', 'fieldName': 'prompt', 'fieldValue': job['prompt']},
                 {'nodeId': '115', 'fieldName': 'aspect_ratio', 'fieldValue': '16:9 (Widescreen)'},
                 {'nodeId': '225', 'fieldName': 'select', 'fieldValue': '1' if cfg['resolution'] == '480p' else '2'},
                 {'nodeId': '205', 'fieldName': 'select', 'fieldValue': str(job['seconds'] - 4)}]
        nodes += [{'nodeId': str(i), 'fieldName': 'audio', 'fieldValue': 'None'} for i in range(247, 250)]
        nodes += [{'nodeId': str(231 + i), 'fieldName': 'image',
                   'fieldValue': f'UPLOAD_SLOT_{i+1}' if i < len(bindings) else 'None'} for i in range(9)]
        result['request'] = {'webappId': cfg['app_id'], 'instanceType': cfg['instance_type'], 'nodeInfoList': nodes}
    elif provider == 'runninghub_model':
        for field in ('upload_endpoint', 'endpoint', 'query_endpoint'):
            model_url(cfg, field)
        # The model API uses @Image N references and upload download_url values,
        # unlike the AI App's natural-language slots and ComfyUI fileName values.
        model_prompt = re.sub(r'参考图\s*(\d+)', lambda m: f'@Image {m[1]}', job['prompt'])
        result['request'] = {'prompt': model_prompt, 'resolution': '480p',
                             'duration': str(job['seconds']), 'ratio': '16:9',
                             'generateAudio': bool(cfg.get('generate_audio', True)),
                             'imageUrls': [f'UPLOAD_URL_{b["slot"]}' for b in bindings]}
        result['endpoint'] = cfg['endpoint']
        result['query_endpoint'] = cfg['query_endpoint']
        result['enabled'] = bool(cfg.get('enabled', False))
    else:
        exe = resolve_file(cfg['executable'], ROOT)
        if not exe.is_file():
            raise VideoError('Official Dreamina executable is missing; see docs/VIDEO_CHANNELS.md')
        args = [str(exe), 'multimodal2video' if bindings else 'text2video']
        for image in bindings:
            args += ['--image', image['path']]
        args += ['--prompt', job['prompt'], f'--duration={job["seconds"]}', '--ratio=16:9',
                 f'--video_resolution={cfg["resolution"]}', '--poll=0']
        if cfg.get('model_version'):
            args += ['--model_version=' + cfg['model_version']]
        result['command'] = args
    return result


def runninghub_key():
    key = os.getenv('RUNNINGHUB_API_KEY')
    if not key and (ROOT / '.env').exists():
        for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
            if line.strip().startswith('RUNNINGHUB_API_KEY='):
                key = line.split('=', 1)[1].strip().strip('"').strip("'")
    if not key:
        raise VideoError('RUNNINGHUB_API_KEY is missing')
    return key


def model_key(cfg):
    name = cfg.get('api_key_env', 'RUNNINGHUB_API_KEY')
    if name == 'RUNNINGHUB_API_KEY':
        return runninghub_key()
    if not re.fullmatch(r'[A-Z][A-Z0-9_]*', name):
        raise RejectedError('Invalid model API credential environment variable name')
    value = os.getenv(name)
    if not value and (ROOT / '.env').exists():
        for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
            if line.strip().startswith(name + '='):
                value = line.split('=', 1)[1].strip().strip('"').strip("'")
    if not value:
        raise RejectedError(f'Model API credential {name} is missing before submission')
    return value


def model_url(cfg, field):
    base = str(cfg.get('base_url', HOST)).rstrip('/')
    endpoint = cfg.get(field)
    parsed = urlparse(base)
    if parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RejectedError('Model API base_url must be an HTTPS origin')
    if not isinstance(endpoint, str) or not endpoint.startswith('/') or endpoint.startswith('//') or '..' in endpoint or '?' in endpoint or '#' in endpoint:
        raise RejectedError(f'Model API {field} must be a safe absolute path')
    return base + endpoint


def cli_json(args):
    result = subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    try:
        value = json.loads(result.stdout)
    except ValueError:
        message = result.stdout + result.stderr
        # Known local OAuth/argument errors precede task creation. Do not infer
        # rejection from arbitrary network/transport errors or an exit code.
        known = ('未检测到有效登录态', 'unknown flag:', 'required flag', 'not logged in')
        if any(term in message.lower() for term in ('积分不足', '余额不足', 'insufficient credit',
                                                   'insufficient balance', 'notenoughcredit')):
            raise RejectedError('Dreamina insufficient credits; submission rejected')
        if any(term in message for term in known):
            raise RejectedError('Dreamina login or CLI arguments are invalid before submission')
        raise VideoError(f'Dreamina did not return JSON (exit {result.returncode}); check login/model authorization')
    if result.returncode and not value.get('submit_id') and value.get('gen_status') != 'fail':
        raise VideoError(f'Dreamina command failed (exit {result.returncode})')
    return value


def submit_remote(prepared, directory):
    if prepared['provider'] == 'jimeng':
        response = cli_json(prepared['command'])
        sid = response.get('submit_id')
        if not sid and response.get('gen_status') != 'fail':
            raise VideoError('Dreamina submit returned no task ID; outcome uncertain')
        status = ('failed' if response.get('gen_status') == 'fail' else 'submitted') if sid else 'rejected'
        return {'status': status, 'task_id': sid, 'response': response}
    if prepared['provider'] == 'runninghub_model' and not prepared['enabled']:
        raise RejectedError('RunningHub model API is disabled pending enterprise API configuration')
    try:
        key = model_key(prepared['config']) if prepared['provider'] == 'runninghub_model' else runninghub_key()
    except RejectedError:
        raise
    except VideoError as exc:
        raise RejectedError('RunningHub credential is missing before submission') from exc
    headers = {'Authorization': 'Bearer ' + key}
    body = json.loads(json.dumps(prepared['request']))
    with httpx.Client(timeout=90) as client:
        for image in prepared['bindings']:
            path = Path(image['path'])
            try:
                with path.open('rb') as source:
                    upload_url = (model_url(prepared['config'], 'upload_endpoint')
                                  if prepared['provider'] == 'runninghub_model' else HOST + '/openapi/v2/media/upload/binary')
                    r = client.post(upload_url, headers=headers,
                                    files={'file': (path.name, source)})
                r.raise_for_status()
                uploaded = r.json()
            except Exception as exc:
                raise RejectedError('RunningHub upload failed before generation submission') from exc
            data = uploaded.get('data') or {}
            uploaded_value = data.get('download_url') if prepared['provider'] == 'runninghub_model' else data.get('fileName')
            if uploaded.get('code') != 0 or not uploaded_value:
                raise RejectedError('RunningHub asset upload failed before generation submission')
            if prepared['provider'] == 'runninghub_model':
                if not str(uploaded_value).startswith('https://'):
                    raise RejectedError('RunningHub model upload did not provide an HTTPS URL')
                body['imageUrls'][image['slot'] - 1] = uploaded_value
            else:
                body['nodeInfoList'][7 + image['slot'] - 1]['fieldValue'] = uploaded_value
        if prepared['provider'] == 'runninghub_model':
            target = model_url(prepared['config'], 'endpoint')
        else:
            body['apiKey'] = key
            target = HOST + '/task/openapi/ai-app/run'
        r = client.post(target, headers=headers, json=body)
        if r.status_code in (400, 401, 402, 403, 404, 409, 422, 429):
            raise RejectedError(f'RunningHub rejected submission with HTTP {r.status_code}')
        r.raise_for_status()
        response = r.json()
    if prepared['provider'] == 'runninghub_model':
        sid = response.get('taskId')
        if not sid:
            if str(response.get('status', '')).upper() in ('FAILED', 'FAIL', 'ERROR') or response.get('errorCode'):
                raise RejectedError('RunningHub model API rejected submission: ' + str(response.get('errorMessage') or response.get('errorCode'))[:300])
            raise VideoError('RunningHub model submit returned no task ID; outcome uncertain')
    else:
        sid = (response.get('data') or {}).get('taskId')
        if not sid:
            if response.get('code') not in (None, 0, '0', ''):
                raise RejectedError('RunningHub app rejected submission: ' + str(response.get('code')))
            raise VideoError('RunningHub app submit returned no task ID; outcome uncertain')
    return {'status': 'submitted' if sid else 'rejected', 'task_id': sid, 'response': clean(response)}


def task_dir(state_root, job_id, provider):
    if provider not in PROVIDERS or not re.fullmatch(r'[A-Za-z0-9_-]+', job_id):
        raise VideoError('Invalid task directory')
    return Path(state_root) / job_id / provider


def submit(job, provider, base, state_root, execute=False):
    prepared = plan(job, provider, base)
    if not execute:
        return {'dry_run': True, **prepared}
    if provider == 'runninghub' and prepared['config'].get('enabled', True) is False:
        raise RejectedError('RunningHub new submissions are disabled by user; existing task IDs remain queryable')
    directory = task_dir(state_root, job['id'], provider)
    parent = directory.parent
    parent.mkdir(parents=True, exist_ok=True)
    lock = parent / 'submission.lock'
    try:
        handle = lock.open('x')
    except FileExistsError:
        raise VideoError('Submission is locked; inspect existing task before retrying')
    try:
        handle.close()
        for other in PROVIDERS:
            old = task_dir(state_root, job['id'], other) / 'task.json'
            if old.exists():
                state = read(old)
                if other == provider or state['status'] not in ('rejected', 'failed'):
                    raise VideoError('Task already attempted; poll it instead. Provider switch requires confirmed terminal failure.')
        if provider == 'runninghub_model' and not prepared['enabled']:
            raise RejectedError('RunningHub model API is disabled pending enterprise API configuration')
        fingerprint = hashlib.sha256(json.dumps(prepared, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        state = {'provider': provider, 'job_id': job['id'], 'fingerprint': fingerprint,
                 'status': 'submitting', 'task_id': None}
        write(directory / 'request.json', prepared)
        write(directory / 'task.json', state)  # durable BEFORE upload/submission
        try:
            state.update(submit_remote(prepared, directory))
        except RejectedError as exc:
            state.update(status='rejected', error=str(exc))
        except Exception as exc:
            state.update(status='unknown', error=f'{type(exc).__name__}: submission outcome uncertain; do not resubmit')
            write(directory / 'task.json', state)
            raise VideoError(state['error']) from exc
        write(directory / 'task.json', state)
        return state
    finally:
        lock.unlink(missing_ok=True)


def poll(state_root, job_id, provider):
    directory = task_dir(state_root, job_id, provider)
    state = read(directory / 'task.json')
    if not state.get('task_id'):
        raise VideoError('No task ID; inspect the saved rejection/uncertain submission')
    if provider == 'jimeng':
        cfg = read(ROOT / 'config/video_channels.json')['jimeng']
        query = [str(resolve_file(cfg['executable'], ROOT)), 'query_result',
                 '--submit_id=' + state['task_id']]
        try:
            response = cli_json(query + ['--download_dir=' + str(directory.resolve())])
        except VideoError:
            # A CLI download error is not a failed generation. Query the same
            # paid task without downloading, then retrieve its existing output.
            response = cli_json(query)
            state['query_recovery'] = 'remote-only query after CLI query/download error; same task ID'
        status = {'querying': 'submitted', 'success': 'success', 'fail': 'failed'}.get(response.get('gen_status'), 'unknown')
        if status == 'success' and not list(directory.glob('*.mp4')):
            for index, item in enumerate((response.get('result_json') or {}).get('videos', [])):
                url = item.get('video_url', '')
                if not url.startswith('https://'):
                    raise VideoError('Dreamina output URL must be HTTPS')
                dest = directory / f'result_{index:02d}.mp4'
                with httpx.stream('GET', url, timeout=120, follow_redirects=True) as media:
                    media.raise_for_status()
                    with dest.with_suffix('.part').open('wb') as target:
                        for block in media.iter_bytes():
                            target.write(block)
                dest.with_suffix('.part').replace(dest)
    elif provider == 'runninghub_model':
        cfg = read(ROOT / 'config/video_channels.json')['runninghub_model']
        key = model_key(cfg)
        with httpx.Client(timeout=90) as client:
            r = client.post(model_url(cfg, 'query_endpoint'), headers={'Authorization': 'Bearer ' + key},
                            json={'taskId': state['task_id']})
            r.raise_for_status()
            response = r.json()
        remote_status = str(response.get('status', '')).upper()
        status = ('success' if remote_status == 'SUCCESS' else
                  'failed' if remote_status in ('FAILED', 'FAIL', 'ERROR') else
                  'submitted' if remote_status in ('RUNNING', 'PENDING', 'QUEUED', 'PROCESSING') else 'unknown')
        if status == 'success':
            results = response.get('results')
            if not isinstance(results, list):
                raise VideoError('Model task reports SUCCESS without a results list; poll existing task again')
            outputs = [item for item in results if isinstance(item, dict) and
                       (str(item.get('outputType', '')).lower() == 'mp4' or
                        urlparse(str(item.get('url', ''))).path.lower().endswith('.mp4'))]
            if not outputs:
                raise VideoError('Model task reports SUCCESS but no MP4 output; poll existing task again')
            for index, item in enumerate(outputs):
                dest = directory / f'result_{index:02d}.mp4'
                if dest.exists():
                    continue
                url = item['url']
                if not url.startswith('https://'):
                    raise VideoError('Output URL must be HTTPS')
                with httpx.stream('GET', url, timeout=120, follow_redirects=True) as media:
                    media.raise_for_status()
                    with dest.with_suffix('.part').open('wb') as target:
                        for block in media.iter_bytes():
                            target.write(block)
                dest.with_suffix('.part').replace(dest)
    else:
        key = runninghub_key()
        with httpx.Client(timeout=90) as client:
            r = client.post(HOST + '/task/openapi/outputs', headers={'Authorization': 'Bearer ' + key},
                            json={'apiKey': key, 'taskId': state['task_id']})
            r.raise_for_status()
            response = r.json()
        code = response.get('code')
        status = 'submitted' if code in (804, 813) else 'unknown'
        data = response.get('data')
        if code == 805 and isinstance(data, dict) and data.get('failedReason'):
            status = 'failed'
        if code == 0 and isinstance(response.get('data'), list):
            status = 'success'
            outputs = [item for item in response['data'] if item.get('fileType', '').lower() == 'mp4']
            if not outputs:
                raise VideoError('Task returned success but no MP4 output')
            for index, item in enumerate(outputs):
                dest = directory / f'result_{index:02d}.mp4'
                if dest.exists():
                    continue
                url = item['fileUrl']
                if not url.startswith('https://'):
                    raise VideoError('Output URL must be HTTPS')
                with httpx.stream('GET', url, timeout=120, follow_redirects=True) as media:
                    media.raise_for_status()
                    with dest.with_suffix('.part').open('wb') as target:
                        for block in media.iter_bytes():
                            target.write(block)
                dest.with_suffix('.part').replace(dest)
    write(directory / 'latest_response.json', response)
    state.update(status=status, response=clean(response), files=[str(p.resolve()) for p in directory.glob('*.mp4')])
    if status == 'success':
        if not state['files']:
            raise VideoError('Generation succeeded but download is missing; poll again, do not resubmit')
        for path in state['files']:
            checked = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type',
                                      '-of', 'json', path], capture_output=True, text=True)
            if checked.returncode or not any(s.get('codec_type') == 'video' for s in json.loads(checked.stdout).get('streams', [])):
                raise VideoError('Downloaded result is not a valid video')
    write(directory / 'task.json', state)
    return state
