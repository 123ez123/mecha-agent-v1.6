"""One-task application API probe. Default action only polls an existing task."""
import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output' / 'api_tests' / 'runninghub_h3_20261021'
HOST = 'https://www.runninghub.cn'
APP = '2085304953094107137'


def key_from_env():
    import os
    key = os.getenv('RUNNINGHUB_API_KEY')
    if not key:
        for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
            if line.strip().startswith('RUNNINGHUB_API_KEY='):
                key = line.split('=', 1)[1].strip().strip('"').strip("'")
    if not key:
        raise RuntimeError('RUNNINGHUB_API_KEY missing')
    return key


def save(name, obj, key):
    OUT.mkdir(parents=True, exist_ok=True)
    def clean(value):
        if isinstance(value, dict):
            return {k: ('[REDACTED]' if k.lower() in ('netwssurl', 'apikey', 'authorization') else clean(v))
                    for k, v in value.items()}
        if isinstance(value, list):
            return [clean(v) for v in value]
        return value
    obj = clean(obj)
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2).replace(key, '[REDACTED]'), encoding='utf-8')


def references():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, color, round_head in [('red_robot', '#db423a', False), ('blue_robot', '#287dc5', True)]:
        im = Image.new('RGB', (640, 640), '#f2f0e9')
        d = ImageDraw.Draw(im)
        d.ellipse((140, 555, 500, 590), fill='#d3d0ca')
        d.rounded_rectangle((208, 275, 432, 442), radius=30, fill=color, outline='#253348', width=8)
        head = (d.ellipse if round_head else d.rounded_rectangle)
        head((223, 115, 417, 277), fill=color, outline='#253348', width=8)
        d.rounded_rectangle((245, 168, 395, 224), radius=15, fill='#253348')
        for x in [275, 355]:
            d.ellipse((x-12, 181, x+12, 205), fill='#f7db75')
        for x in [152, 442]:
            d.rounded_rectangle((x, 291, x+47, 447), radius=18, fill=color, outline='#253348', width=6)
        for x in [232, 344]:
            d.rounded_rectangle((x, 435, x+65, 563), radius=18, fill=color, outline='#253348', width=6)
        d.ellipse((285, 320, 355, 390), fill='#f7db75', outline='#253348', width=5)
        path = OUT / (name + '.png')
        im.save(path)
        paths.append(path)
    return paths


def submit(client, key):
    # An uncertain submission is never retried automatically.
    marker = OUT / 'submission_attempt.json'
    if marker.exists():
        raise RuntimeError('Submission already attempted; use default poll mode. No duplicate paid task.')
    headers = {'Authorization': 'Bearer ' + key}
    files = []
    for path in references():
        with path.open('rb') as f:
            r = client.post(HOST + '/openapi/v2/media/upload/binary', headers=headers,
                            files={'file': (path.name, f, 'image/png')})
        r.raise_for_status()
        j = r.json()
        save(path.stem + '_upload.json', j, key)
        filename = (j.get('data') or {}).get('fileName')
        if j.get('code') != 0 or not filename:
            raise RuntimeError('Upload failed; see saved sanitized response')
        files.append(filename)
    prompt = ('5秒单一连续镜头，16:9，明亮的简洁摄影棚，全身双人镜头，固定摄影机。'
              '参考图1是方头红色玩具机器人，参考图2是圆头蓝色玩具机器人。'
              '红色机器人站画面左侧，蓝色机器人站画面右侧，两者始终完整入画，外形和颜色分别匹配各自参考图。'
              '0至2秒两者站稳，2至4秒红色机器人举起右手挥手一次，蓝色机器人转头看向它，4至5秒停稳。'
              '无对白，无字幕，无音乐，只保留轻微机械关节音。不得融合成一个角色，不得互换颜色。')
    metadata = json.loads((ROOT / 'reports' / ('RUNNINGHUB_APP_' + APP + '_API.json')).read_text(encoding='utf-8'))
    nodes = [{'nodeId': n['nodeId'], 'fieldName': n['fieldName'], 'fieldValue': n['fieldValue']}
             for n in metadata['data']['nodeInfoList']]
    changes = {('250', 'prompt'): prompt, ('115', 'aspect_ratio'): '16:9 (Widescreen)',
               ('225', 'select'): '1', ('205', 'select'): '1',
               ('231', 'image'): files[0], ('232', 'image'): files[1]}
    for n in nodes:
        n['fieldValue'] = changes.get((n['nodeId'], n['fieldName']), n['fieldValue'])
    payload = {'webappId': APP, 'apiKey': key, 'instanceType': 'plus', 'nodeInfoList': nodes}
    save('request.json', payload, key)
    save('submission_attempt.json', {'at': datetime.now(timezone.utc).isoformat(),
                                   'seconds': 5, 'resolution': '480p', 'images': 2}, key)
    r = client.post(HOST + '/task/openapi/ai-app/run', headers=headers, json=payload)
    r.raise_for_status()
    j = r.json()
    save('submission_response.json', j, key)
    data = j.get('data') or {}
    if j.get('code') != 0 or not data.get('taskId'):
        print(json.dumps(j, ensure_ascii=False).replace(key, '[REDACTED]'))
        raise RuntimeError('Task not accepted; no automatic resubmission')
    save('task.json', {'taskId': data['taskId'], 'appId': APP, 'initialStatus': data.get('taskStatus')}, key)
    print(json.dumps({'taskId': data['taskId'], 'status': data.get('taskStatus'), 'promptTips': data.get('promptTips')}, ensure_ascii=False))


def poll(client, key):
    task = json.loads((OUT / 'task.json').read_text(encoding='utf-8'))
    r = client.post(HOST + '/task/openapi/outputs', headers={'Authorization': 'Bearer ' + key},
                    json={'apiKey': key, 'taskId': task['taskId']})
    r.raise_for_status()
    j = r.json()
    save('latest_outputs.json', j, key)
    print(json.dumps({'taskId': task['taskId'], 'code': j.get('code'), 'msg': j.get('msg'),
                      'outputs': len(j['data']) if isinstance(j.get('data'), list) else None}, ensure_ascii=False))
    if j.get('code') != 0 or not isinstance(j.get('data'), list):
        return
    for i, item in enumerate(j['data']):
        if item.get('fileType', '').lower() not in ('mp4', 'mov', 'video'):
            continue
        url = item.get('fileUrl')
        if not url:
            continue
        dest = OUT / f'result_{i:02d}.mp4'
        if not dest.exists():
            # No API credentials are forwarded to the output storage host.
            with httpx.stream('GET', url, timeout=120, follow_redirects=True) as media:
                media.raise_for_status()
                with dest.with_suffix('.part').open('wb') as f:
                    for chunk in media.iter_bytes():
                        f.write(chunk)
            dest.with_suffix('.part').replace(dest)
        probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                                'format=duration,size:stream=codec_type,width,height,r_frame_rate',
                                '-of', 'json', str(dest)], capture_output=True, text=True, check=True)
        save(f'probe_{i:02d}.json', json.loads(probe.stdout), key)
        print('VIDEO_SAVED', dest)


def retry_default_instance(client, key):
    """One controlled probe, only after a definitive 421 with no task ID."""
    previous = json.loads((OUT / 'submission_response.json').read_text(encoding='utf-8'))
    if previous.get('code') != 421 or previous.get('data') or (OUT / 'task.json').exists():
        raise RuntimeError('Previous submission is not a confirmed rejection; refusing retry')
    marker = OUT / 'default_instance_attempt.json'
    if marker.exists():
        raise RuntimeError('Default-instance probe already attempted')
    payload = json.loads((OUT / 'request.json').read_text(encoding='utf-8'))
    payload['apiKey'] = key
    payload.pop('instanceType', None)
    save('default_instance_request.json', payload, key)
    save(marker.name, {'at': datetime.now(timezone.utc).isoformat(), 'change': 'omit instanceType only'}, key)
    r = client.post(HOST + '/task/openapi/ai-app/run', headers={'Authorization': 'Bearer ' + key}, json=payload)
    r.raise_for_status()
    j = r.json()
    save('default_instance_response.json', j, key)
    data = j.get('data') or {}
    if j.get('code') == 0 and data.get('taskId'):
        save('task.json', {'taskId': data['taskId'], 'appId': APP, 'initialStatus': data.get('taskStatus')}, key)
        print(json.dumps({'taskId': data['taskId'], 'status': data.get('taskStatus'), 'promptTips': data.get('promptTips')}, ensure_ascii=False))
    else:
        print(json.dumps(j, ensure_ascii=False).replace(key, '[REDACTED]'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--submit-once', action='store_true')
    ap.add_argument('--retry-with-default-instance', action='store_true')
    args = ap.parse_args()
    key = key_from_env()
    try:
        with httpx.Client(timeout=90) as client:
            if args.submit_once:
                submit(client, key)
            elif args.retry_with_default_instance:
                retry_default_instance(client, key)
            else:
                poll(client, key)
    except Exception as exc:
        print((type(exc).__name__ + ': ' + str(exc)).replace(key, '[REDACTED]'))
        raise SystemExit(1)
