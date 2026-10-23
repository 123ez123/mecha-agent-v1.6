"""Versioned EP12 handoff, preserving original clips and prior deliveries."""
from pathlib import Path
import json,sys,shutil,hashlib,subprocess
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mecha_tools import video_channels as V
RUN=ROOT/'output/runs/EP12_PRODUCTION_V1'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assembly=V.read(RUN/'assembled/ASSEMBLY_REPORT.json')
    if assembly['status']!='ASSEMBLED_DRAFT' or assembly['missing']:
        raise RuntimeError('Complete delivery requires every planned segment; incomplete previews are not full films')
    source=Path(assembly['file'])
    decode=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(source),'-f','null','-'],capture_output=True,text=True,timeout=1200)
    if decode.returncode:raise RuntimeError('Full decode failed: '+decode.stderr[-1000:])
    target=ROOT/'output/deliveries/EP12/EP12_PRODUCTION_V1'
    target.mkdir(parents=True,exist_ok=True)
    movie=target/'EP12_记忆里的影子_完整拼接初稿_720P.mp4'
    if movie.exists() and digest(movie)!=digest(source):
        raise RuntimeError('Delivery target contains a different version; preserve it and choose a new version directory')
    if not movie.exists():shutil.copy2(source,movie)
    assert digest(movie)==digest(source)
    clips=target/'原始片段';clips.mkdir(exist_ok=True)
    tasks=[]
    for row in assembly['segments']:
        clip=clips/f'{row["id"]}.mp4';original=Path(row['path'])
        if not clip.exists():shutil.copy2(original,clip)
        if digest(clip)!=digest(original):raise RuntimeError('Clip copy hash mismatch '+row['id'])
        state=V.read(RUN/'video_tasks'/row['id']/row['provider']/'task.json')
        tasks.append({'id':row['id'],'provider':row['provider'],'task_id':state.get('task_id'),'seconds':row['actual_seconds'],'sha256':digest(original)})
    for src,name in [(RUN/'final/FINAL_PROMPTS.md','逐段提示词.md'),(RUN/'final/FINAL_PROMPTS.json','FINAL_PROMPTS.json'),(RUN/'assembled/ASSEMBLY_REPORT.json','剪辑记录.json'),(RUN/'video_manifest.json','生成清单.json'),(RUN/'assets.json','资产映射.json')]:
        shutil.copy2(src,target/name)
    if (RUN/'media_review/PRODUCTION_ISSUES.md').exists():shutil.copy2(RUN/'media_review/PRODUCTION_ISSUES.md',target/'制作问题记录.md')
    shutil.copytree(RUN/'media_review',target/'审查证据',dirs_exist_ok=True)
    shutil.copy2(RUN/'outputs/08_director_qc.json',target/'独立导演提示词审核.json')
    report={'run_id':'EP12_PRODUCTION_V1','status':'COMPLETE_TECHNICAL_DRAFT','file':str(movie),'sha256':digest(movie),
            'planned_segments':81,'delivered_segments':len(tasks),'actual_seconds':assembly['actual_seconds'],
            'full_decode_pass':True,'copy_hash_pass':True,'artistic_regenerations':0,
            'publish_ready':False,'audiovisual_acceptance':'See production review; no unobserved item is counted as passed',
            'tasks':tasks,'backup':None}
    V.write(target/'交付记录.json',report)
    backup=Path('K:/KS4/06_output/ep12/EP12_AGENT_20261022')
    try:
        if (backup/movie.name).exists() and digest(backup/movie.name)!=report['sha256']:
            raise RuntimeError('K drive contains a different existing movie; preserving that version')
        shutil.copytree(target,backup,dirs_exist_ok=True)
        if digest(backup/movie.name)!=report['sha256']:raise RuntimeError('K drive movie hash mismatch')
        report['backup']={'directory':str(backup),'movie_sha256_verified':True}
    except Exception as exc:report['backup']={'error':str(exc),'local_delivery_preserved':True}
    V.write(target/'交付记录.json',report);V.write(RUN/'DELIVERY_REPORT.json',report)
    if report['backup'].get('movie_sha256_verified'):V.write(backup/'交付记录.json',report)
    print(json.dumps({k:report[k] for k in ('status','file','delivered_segments','actual_seconds','full_decode_pass','backup')},ensure_ascii=False))


if __name__=='__main__':main()
