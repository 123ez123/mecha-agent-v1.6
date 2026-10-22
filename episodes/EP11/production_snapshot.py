"""Read saved task ledgers without submitting or polling paid services."""
from pathlib import Path
from collections import Counter
import json
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[2] / 'output/runs/EP11_PRODUCTION_V1'
states = []
for path in sorted((root / 'video_tasks').glob('*/*/task.json')):
    task = json.loads(path.read_text(encoding='utf8'))
    states.append({k: task.get(k) for k in ('job_id', 'provider', 'status', 'task_id')})
report = json.loads((root / 'video_tasks/BATCH_REPORT.json').read_text(encoding='utf8'))
status_path = root / 'PRODUCTION_STATUS.json'
status = json.loads(status_path.read_text(encoding='utf8'))
status.update(
    phase=('delivered' if (root / 'DELIVERY_REPORT.json').exists() else
           'video_batch_running' if (root / 'video_tasks/batch.lock').exists() else 'check_batch_process_or_assembly'),
    updated_at=datetime.now(timezone.utc).isoformat(),
    accepted_video_tasks=sum(bool(t['task_id']) for t in states),
    billing_verified=False,
    counts=report['counts'],
    active_manifest=report['manifest'],
    task_ids={t['job_id'] + '/' + t['provider']: t['task_id'] for t in states if t['task_id']},
    pending=None if (root / 'DELIVERY_REPORT.json').exists() else '继续77段生成与合成；画面问题仅记录复盘，不重生成',
    visual_issue_policy='record_only_no_regeneration',
)
status.pop('paid_video_submissions', None)
status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps({
    'counts': report['counts'],
    'states': dict(Counter(t['provider'] + '/' + str(t['status']) for t in states)),
    'active': [t for t in states if t['status'] not in ('success', 'failed', 'rejected')],
    'failures': [t for t in states if t['status'] in ('failed', 'rejected')],
    'assembly': report.get('assembly'),
}, ensure_ascii=False))
