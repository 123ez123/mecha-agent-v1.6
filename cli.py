import argparse,json,sys
from pathlib import Path
import agent_core as a

def main():
 p=argparse.ArgumentParser(description='机甲单集 Agent V1')
 sub=p.add_subparsers(dest='cmd',required=True)
 for name in ('inspect','export-analysis','analyze','audit','generate-prompts','validate-prompts','estimate','stitch','status','serve','sync-prompts'):
  sub.add_parser(name)
 ap=sub.add_parser('approve');ap.add_argument('stage',choices=['plan','assets','prompts','video'])
 ip=sub.add_parser('import-plan');ip.add_argument('jsonfile',help='Codex 写出的分段计划 JSON 路径')
 vp=sub.add_parser('run-video');vp.add_argument('--execute',action='store_true');vp.add_argument('--budget',type=float,required=True);vp.add_argument('--workers',type=int,default=3)
 args=p.parse_args()
 try:
  a.ensure()
  if args.cmd=='inspect': result=a.inspect()
  elif args.cmd=='export-analysis':result={'packet':str(a.export_plan_packet())}
  elif args.cmd=='analyze':result=a.analyze_with_llm()
  elif args.cmd=='import-plan':result=a.save_plan(json.loads(Path(args.jsonfile).read_text(encoding='utf-8')))
  elif args.cmd=='audit':result=a.asset_audit()
  elif args.cmd=='approve':result=a.approve(args.stage)
  elif args.cmd=='generate-prompts':result=a.generate_prompts()
  elif args.cmd=='sync-prompts':
   plan=a.read_json(a.RT/'plan.json');items={};fail={}
   for s in plan.get('segments',[]):
    file=a.PROMPTS/f"{s['id']:03d}.txt"
    if file.exists():
     pp=a.prompt_packet(s,plan);errs=a.check_prompt(file.read_text(encoding='utf-8'),s,len(plan['segments']),pp['reference_images'])
     if errs:fail[str(s['id'])]=errs
     else:items[str(s['id'])]={'file':file.name,'images':pp['reference_images']}
    else:fail[str(s['id'])]=['提示词文件不存在']
   result={'items':items,'failures':fail};a.write_json(a.RT/'prompts.json',result)
  elif args.cmd=='validate-prompts':result={'errors':a.validate_prompts()}
  elif args.cmd=='estimate':result=a.estimate_cost()
  elif args.cmd=='run-video':result=a.render_videos(args.execute,args.budget,args.workers)
  elif args.cmd=='stitch':result={'final':a.stitch()}
  elif args.cmd=='serve':
   import uvicorn
   uvicorn.run('webapp:app',host='127.0.0.1',port=8790,reload=False);return
  elif args.cmd=='status':
   result={'inspect':a.inspect()['status'],'approvals':a.read_json(a.RT/'approvals.json'),
    'plan_segments':len(a.read_json(a.RT/'plan.json').get('segments',[])),
    'prompts':len(a.read_json(a.RT/'prompts.json').get('items',{})),
    'videos':len(list(a.VIDEOS.glob('*.mp4')))}
  print(json.dumps(result,ensure_ascii=False,indent=2))
 except Exception as e:
  print(json.dumps({'ok':False,'blocked_or_error':str(e)},ensure_ascii=False,indent=2),file=sys.stderr)
  sys.exit(2)

if __name__=='__main__':main()
