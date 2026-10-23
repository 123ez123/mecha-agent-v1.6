"""PCM decode and level metering only; not speech or original-speed listening QA."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,re,sys
ROOT=Path(__file__).resolve().parents[2]
RUN=ROOT/'output/runs/EP12_PRODUCTION_V1'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    out=RUN/'media_review/AUDIO_TECHNICAL_AUDIT.json'
    old=json.loads(out.read_text(encoding='utf-8')) if out.exists() else {'rows':[]}
    cache={r['path']:r for r in old['rows'] if r.get('decode_pass')}
    paths=[]
    for task in (RUN/'video_tasks').glob('*/*/task.json'):
        q=json.loads(task.read_text(encoding='utf-8'))
        if q['status']=='success' and len(q.get('files',[]))==1:paths.append((q['job_id'],q['files'][0]))
    def inspect(item):
        sid,path=item
        if path in cache:return cache[path]
        q=subprocess.run(['ffmpeg','-hide_banner','-i',path,'-vn','-sn','-dn','-af','volumedetect','-f','null','-'],capture_output=True,text=True,timeout=90)
        levels={}
        for key in ('mean_volume','max_volume'):
            m=re.search(key+r':\s*(-?[\d.]+|[-+]?inf)\s*dB',q.stderr)
            levels[key+'_db']=float(m[1]) if m and 'inf' not in m[1] else None
        peak=levels['max_volume_db']
        return {'id':sid,'path':path,'decode_pass':q.returncode==0 and peak is not None,**levels,
                'all_silent_candidate':peak is None or peak<=-85,'speech_content_checked':False,'voice_consistency_checked':False}
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(inspect,paths))
    rows.sort(key=lambda x:x['id'])
    report={'scope':'Read-only PCM decode and digital level metering. Does not prove dialogue, sync, voice consistency or absence of music.',
            'rows':rows,'decoded':sum(x['decode_pass'] for x in rows),'all_silent_candidates':[x['id'] for x in rows if x['all_silent_candidate']]}
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('decoded','all_silent_candidates')}))


if __name__=='__main__':main()
