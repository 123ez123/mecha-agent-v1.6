"""Read-only media inventory and static inspection sheets; never submits generation."""
from pathlib import Path
import sys,json,subprocess,hashlib,math
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mecha_tools import video_assembly as A
RUN=ROOT/'output/runs/EP12_PRODUCTION_V1'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    out=RUN/'media_review';out.mkdir(exist_ok=True)
    rows=A.collect(RUN/'video_manifest.json',RUN/'video_tasks');frames=[]
    for row in rows:
        if row['status']!='available':continue
        path=Path(row['path']);row['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
        probe=A.probe(path)
        row['streams']=[{k:s.get(k) for k in ('codec_type','codec_name','width','height','r_frame_rate','sample_rate','channels')} for s in probe['streams']]
        row['duration_difference']=round(row['actual_seconds']-row['wanted_seconds'],3)
        for fraction in (.12,.5,.86):
            at=row['actual_seconds']*fraction;target=out/f'{row["id"]}_{fraction:.2f}.jpg'
            if not target.exists():
                subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',str(at),'-i',str(path),'-frames:v','1','-vf','scale=480:-1','-y',str(target)],check=True,capture_output=True,timeout=40)
            frames.append((row['id'],at,target))
    sheets=[]
    for page in range(math.ceil(len(frames)/18)):
        page_frames=frames[page*18:(page+1)*18]
        canvas=Image.new('RGB',(1440,math.ceil(len(page_frames)/3)*300),'#17202c');draw=ImageDraw.Draw(canvas)
        for ix,(sid,at,path) in enumerate(page_frames):
            x=(ix%3)*480;y=(ix//3)*300
            canvas.paste(Image.open(path),(x,y));draw.text((x+8,y+274),f'{sid} @ {at:.2f}s',fill='white')
        dest=out/f'STATIC_REVIEW_{page+1:02d}.jpg';canvas.save(dest,quality=90);sheets.append(str(dest))
    report={'coverage':'3 static frames per available segment; NOT original-speed audiovisual acceptance',
            'rows':rows,'sheets':sheets,'reviewed_first_generation_usable_rate':None,'voice_consistency_pass':None,
            'policy':'record visual/audio defects; no automatic artistic regeneration'}
    (out/'MEDIA_INVENTORY.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'available':sum(r['status']=='available' for r in rows),'planned':len(rows),'sheets':len(sheets)},ensure_ascii=False))


if __name__=='__main__':main()
