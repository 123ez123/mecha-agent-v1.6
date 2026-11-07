import importlib.util
from pathlib import Path
import threading,time
spec=importlib.util.spec_from_file_location('ep16_queue',Path(__file__).resolve().parents[1]/'episodes/EP16/continuous_queue.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def test_refill_does_not_wait_for_slowest_group_member():
    release=threading.Event();started=[];lock=threading.Lock();active=0;peak=0
    def process(job):
        nonlocal active,peak
        with lock:started.append(job['id']);active+=1;peak=max(peak,active)
        if job['id']==0:assert release.wait(2),'unused slots failed to refill'
        if job['id']==3:release.set()
        time.sleep(.005)
        with lock:active-=1
        return dict(id=job['id'],status='success')
    result=module.bounded_run([{'id':i} for i in range(10)],process,limit=3)
    assert result['status']=='TERMINAL' and len(result['jobs'])==10 and peak<=3
    assert sorted(started)==list(range(10))


def test_deferred_receipt_stops_new_admission():
    barrier=threading.Barrier(3);started=[]
    def process(job):
        started.append(job['id']);barrier.wait(timeout=2)
        if job['id']==0:return dict(id=0,status='deferred')
        time.sleep(.05)
        return dict(id=job['id'],status='success')
    result=module.bounded_run([{'id':i} for i in range(10)],process,limit=3)
    assert result['status']=='NEEDS_RECONCILIATION'
    assert sorted(started)==[0,1,2] and result['unstarted']==list(range(3,10))
