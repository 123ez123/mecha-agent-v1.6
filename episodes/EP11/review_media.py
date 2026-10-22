"""Read-only media inspection plus review stills; never submits generation."""
from pathlib import Path
import argparse,json,subprocess
from PIL import Image,ImageOps,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parents[2]/'output/runs/EP11_PRODUCTION_V1'
def inspect(video,out):
 data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)],encoding='utf8'))
 stream=next(s for s in data['streams'] if s['codec_type']=='video')
 duration=float(data['format']['duration'])
 frames=[]
 for i,fraction in enumerate((.12,.5,.88)):
  p=out/f'{video.parent.parent.name}_{video.parent.name}_{i}.jpg'
  if not p.exists():subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',str(duration*fraction),'-i',str(video),'-frames:v','1','-vf','scale=640:-1',str(p)],check=True)
  frames.append(p)
 return {'path':str(video.resolve()),'duration':duration,'width':stream['width'],'height':stream['height'],'fps':stream.get('r_frame_rate'),'audio':any(s['codec_type']=='audio' for s in data['streams']),'frames':[str(p.resolve()) for p in frames]}
def main():
 p=argparse.ArgumentParser();p.add_argument('--segment');a=p.parse_args()
 out=ROOT/'media_review';out.mkdir(exist_ok=True)
 rows=[]
 for statepath in (ROOT/'video_tasks').glob('*/ */task.json'.replace(' ','')):
  if a.segment and statepath.parent.parent.name!=a.segment:continue
  state=json.loads(statepath.read_text(encoding='utf8'))
  if state.get('status')!='success':continue
  for v in state.get('files',[]):
   if Path(v).exists():rows.append(inspect(Path(v),out))
 font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',20)
 for start in range(0,len(rows),5):
  sheet=Image.new('RGB',(1920,5*400),'#eeeeee');d=ImageDraw.Draw(sheet)
  for j,row in enumerate(rows[start:start+5]):
   for k,path in enumerate(row['frames']):
    with Image.open(path) as im:sheet.paste(ImageOps.contain(im.convert('RGB'),(635,355)),(640*k,j*400))
   d.text((10,j*400+360),Path(row['path']).parent.parent.name+f' | {row["width"]}x{row["height"]} | {row["duration"]:.2f}s | audio={row["audio"]}',font=font,fill='black')
  sheet=sheet.crop((0,0,1920,min(5,len(rows)-start)*400));sheet.save(out/f'contact_{start//5+1:02d}.jpg')
 (out/'MEDIA_TECHNICAL_REVIEW.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps({'reviewed':len(rows),'out':str(out),'rows':[{k:v for k,v in r.items() if k!='frames'} for r in rows]},ensure_ascii=False))
if __name__=='__main__':main()
