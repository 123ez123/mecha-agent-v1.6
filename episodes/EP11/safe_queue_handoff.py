"""Stop only the verified local batch after all submissions have durable IDs.

Cloud jobs remain active; this enables a manifest handoff without resubmission.
"""
from pathlib import Path
from datetime import datetime
import ctypes
from ctypes import wintypes
import json
import subprocess
import time

root = Path(__file__).resolve().parents[2] / 'output/runs/EP11_PRODUCTION_V1'
lock = root / 'video_tasks/batch.lock'
pid = json.loads(lock.read_text(encoding='utf8'))['pid']
raw = subprocess.check_output(['powershell', '-NoProfile', '-Command',
    f'Get-CimInstance Win32_Process -Filter "ProcessId = {int(pid)}" | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress'], encoding='utf8')
process = json.loads(raw)
assert 'video_generate.py batch' in process['CommandLine']
assert 'EP11_PRODUCTION_V1' in process['CommandLine']
k = ctypes.WinDLL('kernel32', use_last_error=True)
k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k.OpenProcess.restype = wintypes.HANDLE
k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
k.CloseHandle.argtypes = [wintypes.HANDLE]
nt = ctypes.WinDLL('ntdll')
nt.NtSuspendProcess.argtypes = [wintypes.HANDLE]
nt.NtResumeProcess.argtypes = [wintypes.HANDLE]
handle = k.OpenProcess(0x100801, False, pid)
if not handle:
    raise ctypes.WinError(ctypes.get_last_error())
terminated = False
try:
    assert nt.NtSuspendProcess(handle) == 0
    states = [json.loads(p.read_text(encoding='utf8')) for p in (root / 'video_tasks').glob('*/*/task.json')]
    uncertain = [s['job_id'] for s in states if s['status'] in ('submitting', 'unknown') or
                 (s['status'] not in ('failed', 'rejected') and not s.get('task_id'))]
    if uncertain:
        raise RuntimeError('Not a safe handoff point: ' + ','.join(uncertain))
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    record = root / f'video_tasks/HANDOFF_{stamp}.json'
    record.write_text(json.dumps({'pid': pid, 'states': states, 'reason': 'User requested input compliance adaptation for future jobs'}, ensure_ascii=False, indent=2), encoding='utf8')
    if not k.TerminateProcess(handle, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    terminated = True
    assert k.WaitForSingleObject(handle, 5000) == 0
    lock.rename(lock.with_name(f'batch_handoff_{stamp}.lock'))
    report = root / 'video_tasks/BATCH_REPORT.json'
    report.with_name(f'BATCH_REPORT_before_handoff_{stamp}.json').write_bytes(report.read_bytes())
    print(json.dumps({'stopped_local_pid': pid, 'saved_tasks': len(states), 'cloud_tasks_unchanged': True}))
finally:
    if not terminated:
        nt.NtResumeProcess(handle)
    k.CloseHandle(handle)
