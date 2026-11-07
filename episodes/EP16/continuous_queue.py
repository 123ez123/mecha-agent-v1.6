"""Bounded refill: a deferred receipt stops admission, never frees a paid slot."""
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED


def bounded_run(jobs, process, limit=5, notify=lambda row:None):
    pending_jobs=iter(jobs);results=[];blocked=False
    with ThreadPoolExecutor(max_workers=limit) as pool:
        active={}
        def fill():
            while not blocked and len(active)<limit:
                job=next(pending_jobs,None)
                if job is None:break
                active[pool.submit(process,job)]=job
        fill()
        while active:
            done,_=wait(active,return_when=FIRST_COMPLETED)
            completed=[]
            for future in done:
                job=active.pop(future)
                try:row=future.result()
                except Exception as exc:row=dict(id=job['id'],status='deferred',reason=str(exc))
                completed.append(row)
            if any(row['status']=='deferred' for row in completed):blocked=True
            for row in completed:results.append(row);notify(row)
            fill()
    return dict(status='NEEDS_RECONCILIATION' if blocked else 'TERMINAL',jobs=results,unstarted=[j['id'] for j in pending_jobs])
