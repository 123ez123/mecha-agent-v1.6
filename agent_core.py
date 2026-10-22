"""机甲动画单集生产 Agent V1：真实门禁、可复核输出、无模拟成功。"""
from __future__ import annotations
import hashlib, json, os, re, shutil, subprocess, tempfile, time, threading
from pathlib import Path
from typing import Any
import httpx
from docx import Document
from prompt_qc import assess as director_qc
from mecha_tools import hard_qc as _hard_qc  # 阶段1新增：真实解析的硬规则 QC

ROOT = Path(__file__).resolve().parent
EP = ROOT / 'episodes' / 'EP02'
CFG = EP / 'config'
RT = EP / 'runtime'
OUT = EP / 'output'
PROMPTS = OUT / 'prompts'
VIDEOS = OUT / 'videos'
WORLD = ROOT / 'sources' / '世界观设定.docx'
SKILL = ROOT / 'skill' / 'SKILL.md'
HEADINGS = ['生成规格','场景背景','当前参考素材','场地布局','首帧／场面调度','镜头模式',
 '光学与景别','摄影机','动作','表演','物理效果','灯光','色彩分级','服装',
 '声音','风格','输出设置','正向锁定','硬性排除']
OPTIONAL = {'色彩分级','服装','硬性排除'}
MUSIC_LOCK = '本片段全程无 BGM、无配乐、无背景音乐；音轨仅由对白、环境声和动作音效组成。'
API_PATHS = {
 'multimodal':'/openapi/v2/rhart-video/sparkvideo-2.0-mini/multimodal-video',
 'text':'/openapi/v2/rhart-video/sparkvideo-2.0-mini/text-to-video',
 'upload':'/openapi/v2/media/upload/binary',
 'query':'/openapi/v2/query',
}

class Blocked(RuntimeError): pass

def ensure():
 for p in (CFG, RT, PROMPTS, VIDEOS, EP/'assets', EP/'script'): p.mkdir(parents=True,exist_ok=True)

def read_json(path:Path, default:Any=None):
 if not path.exists(): return {} if default is None else default
 return json.loads(path.read_text(encoding='utf-8'))

def write_json(path:Path, data:Any):
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_suffix(path.suffix+'.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 tmp.replace(path)

def load_dotenv():
 path=ROOT/'.env'
 if path.exists():
  for line in path.read_text(encoding='utf-8').splitlines():
   if '=' in line and not line.strip().startswith('#'):
    k,v=line.split('=',1)
    os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))

def text_of(path:Path)->str:
 if path.suffix.lower()=='.docx':
  d=Document(path)
  parts=[p.text for p in d.paragraphs if p.text.strip()]
  for tab in d.tables:
   parts.extend(' | '.join(c.text.strip() for c in row.cells) for row in tab.rows)
  return '\n'.join(parts)
 if path.suffix.lower() in {'.txt','.md'}: return path.read_text(encoding='utf-8-sig')
 raise Blocked(f'不支持的文本类型：{path.suffix}')

def scripts():
 return sorted(p for p in (EP/'script').iterdir() if p.suffix.lower() in {'.docx','.txt','.md'} and not p.name.startswith('将单集剧本放在这里'))

def current_script():
 ss=scripts()
 if not ss: raise Blocked('请先把真实单集剧本放入 episodes/EP02/script/（不是世界观大纲）')
 if len(ss)!=1: raise Blocked(f'发现 {len(ss)} 份剧本，请保留本轮要处理的一份：{[p.name for p in ss]}')
 return ss[0]

def fingerprint(paths:list[Path])->str:
 h=hashlib.sha256()
 for p in sorted(paths):
  h.update(str(p.relative_to(ROOT)).encode())
  if p.exists():h.update(p.read_bytes())
  else:h.update(b'MISSING')
 return h.hexdigest()

def base_sig()->str:
 return fingerprint([WORLD,SKILL,current_script()])

def assets()->dict:
 found={}
 for p in sorted((EP/'assets').rglob('*')):
  if not p.is_file() or p.name.startswith('.'): continue
  key=p.relative_to(EP/'assets').as_posix()
  found[key]={'path':key,'type':p.suffix.lower().lstrip('.'),'bytes':p.stat().st_size}
 return found

def lock_data():return read_json(CFG/'state_locks.json')

def asset_registry():return read_json(CFG/'asset_registry.json')

def validate_lock(lock:dict)->list[str]:
 err=[]
 if not lock or lock.get('approved') is not True:err.append('形态比例未获得用户核准')
 h=lock.get('height_cm')
 if h is None and not (lock.get('relative_to') and lock.get('scale_ratio')):err.append('缺少 height_cm 或参照形态的 relative_to + scale_ratio')
 elif h is not None and (not isinstance(h,(int,float)) or h<=0):err.append('身高尺寸必须为正数')
 if not lock.get('reference_assets'):err.append('缺少该形态的参考图')
 return err

def resolved_height(key:str, locks:dict, visited:set|None=None)->float:
 visited=visited or set()
 if key in visited:raise Blocked('形态相对比例参照形成循环：'+key)
 data=locks.get(key)
 if not data or data.get('approved') is not True:raise Blocked('参照形态未由用户确认：'+key)
 if isinstance(data.get('height_cm'),(int,float)) and data['height_cm']>0:return float(data['height_cm'])
 target=data.get('relative_to');ratio=data.get('scale_ratio')
 if not target or not isinstance(ratio,(int,float)) or ratio<=0:raise Blocked('相对尺度缺少已核准的参照及正数比例：'+key)
 return resolved_height(target,locks,visited|{key})*ratio

def beats_from_text(text:str)->list[dict]:
 # 这里做可追溯的原文分块；由 LLM 负责决定戏剧分段，不机械按 15 秒截断。
 lines=[x.strip() for x in text.splitlines() if x.strip()]
 units=[]
 for line in lines:
  if len(line)>95:
   chunks=re.split(r'(?<=[。！？；;])',line)
   temp=''
   for c in chunks:
    if len(temp)+len(c)>95 and temp:
     units.append(temp);temp=''
    if len(c)>95:
     for i in range(0,len(c),85):
      if temp:units.append(temp);temp=''
      units.append(c[i:i+85]);continue
    temp+=c
   if temp:units.append(temp)
  else:units.append(line)
 return [{'id':i+1,'text':txt} for i,txt in enumerate(units)]

def inspect()->dict:
 ensure()
 try:
  script=current_script()
  beat_count=len(beats_from_text(text_of(script)))
 except Blocked:
  script=None;beat_count=0
 sk=SKILL.read_text(encoding='utf-8')
 report={
  'world':{'exists':WORLD.exists(),'filename':WORLD.name,'characters':['阿呜','狮心','银铃','猩吉','非攻','九尾','棘暴','翼刃','犼'],'note':'来自世界观；没有凭空设定机体厘米尺寸'},
  'skill':{'exists':SKILL.exists(),'name':'seedance-3d-mecha-independent-director-pro','has_15s_limit':'15 秒' in sk,'has_structure':all(x in sk for x in HEADINGS),'music_rule':MUSIC_LOCK in sk},
  'script':{'exists':bool(script),'filename':script.name if script else None,'units':beat_count},
  'assets':assets(),'state_locks':lock_data(),
  'status':'READY_TO_ANALYZE' if script else 'WAITING_FOR_EPISODE_SCRIPT',
  'note':('世界观/Skill/单集剧本已导入；当前缺少正式角色参考图与形态尺寸，概念提示词必须标注为临时设定。' if script else '世界观/Skill 已导入，等待单集剧本。')
 }
 write_json(RT/'inspection.json',report)
 return report

def llm(messages:list[dict],max_output_tokens:int=12000)->str:
 load_dotenv()
 key=os.environ.get('LLM_API_KEY') or os.environ.get('OPENAI_API_KEY')
 model=os.environ.get('LLM_MODEL')
 base=os.environ.get('LLM_BASE_URL','https://api.openai.com/v1').rstrip('/')
 if not key or not model:raise Blocked('缺少 LLM_API_KEY / LLM_MODEL：需接入一个真实文本模型 API，或让 Codex 按 AGENTS.md 生产 JSON 文件再导入；Codex 订阅不会自动提供 API Key。')
 with httpx.Client(timeout=180) as cli:
  r=cli.post(base+'/chat/completions',headers={'Authorization':f'Bearer {key}'},json={'model':model,'messages':messages,'temperature':0.35,'max_tokens':max_output_tokens})
  r.raise_for_status()
  return r.json()['choices'][0]['message']['content']

def unpack_json(text:str)->dict:
 t=text.strip();t=re.sub(r'^```(?:json)?\s*|\s*```$','',t).strip()
 try:return json.loads(t)
 except Exception as exc:raise Blocked(f'LLM 未输出有效 JSON，需要返修；错误：{exc}') from exc

def plan_packet()->dict:
 sc=current_script(); raw=text_of(sc)
 if len(raw.strip())<30:raise Blocked('剧本文字内容过短，不能做有效拆分')
 return {'project':'KS2 机甲 3D 动画','script_file':sc.name,'signature':base_sig(),
         'worldview':text_of(WORLD),'script_text':raw,'script_units':beats_from_text(raw),
         'existing_assets':list(assets()),'state_locks':lock_data(),
         'instructions':('分析故事因果、情绪弧线、对白自然时长、结构；按完整戏剧节拍分段，必须4-15秒，'
                         '不在一句对白或连续动作中间硬切；每个 script_unit ID 只出现一次且全部覆盖。'
                         '分段必须注明所有人物具体形态和使用资产；不允许凭空填写尺寸。')}

def export_plan_packet():
 p=plan_packet();write_json(RT/'analysis_packet_for_codex.json',p);return RT/'analysis_packet_for_codex.json'

def validate_plan(doc:dict)->list[str]:
 err=[]
 beat_total=len(beats_from_text(text_of(current_script())))
 if doc.get('signature')!=base_sig():err.append('来源文件已变化，计划签名失效')
 if not isinstance(doc.get('story_analysis'),dict):err.append('缺少剧本分析 story_analysis')
 segs=doc.get('segments',[])
 if not isinstance(segs,list) or not segs:err.append('没有分段');return err
 ids=[]
 for i,s in enumerate(segs,1):
  if s.get('id')!=i:err.append(f'片段 {i} 编号必须等于 {i}')
  sec=s.get('seconds')
  if type(sec) is not int or not 4<=sec<=15:err.append(f'片段{i} 时长必须为 4–15 的整数秒（符合 RunningHub API 时长字段）')
  a,b=s.get('start_unit'),s.get('end_unit')
  if not isinstance(a,int) or not isinstance(b,int) or a>b:err.append(f'片段{i} 原文编号范围非法')
  else:ids.extend(range(a,b+1))
  for field in ('emotion','dramatic_purpose','camera_intent','continuity_before','continuity_after'):
   if not isinstance(s.get(field),str) or not s.get(field).strip():err.append(f'片段{i} 缺少 {field}')
  chars=s.get('character_forms')
  if not isinstance(chars,list) or any(not isinstance(c,dict) or not c.get('character') or not c.get('form') for c in chars):err.append(f'片段{i} 角色形态清单格式错误')
  assets_=s.get('required_assets')
  if not isinstance(assets_,list) or any(not isinstance(a,str) or not a.strip() for a in assets_):err.append(f'片段{i} 资产清单格式错误')
 if ids!=list(range(1,beat_total+1)):
  err.append('原文覆盖不完整或顺序错乱：每个剧本单元需要完整、按序覆盖恰好一次')
 return err

def save_plan(doc:dict):
 errs=validate_plan(doc)
 if errs:raise Blocked('分段计划不合格：\n'+'\n'.join(errs))
 write_json(RT/'plan.json',doc)
 write_json(RT/'approvals.json',{})
 return {'segments':len(doc['segments']),'total_seconds':sum(s['seconds'] for s in doc['segments'])}

def analyze_with_llm():
 packet=plan_packet();write_json(RT/'analysis_packet_for_codex.json',packet)
 schema_example={'signature':packet['signature'], 'story_analysis':{'summary':'','emotional_arc':[], 'problems':[], 'suggestions':[], 'estimated_total_seconds':0},
  'segments':[{'id':1,'start_unit':1,'end_unit':1,'seconds':8,'emotion':'','dramatic_purpose':'','camera_intent':'','character_forms':[{'character':'阿呜','form':'日常态'}], 'required_assets':['阿呜日常态正面.png','街道场景.png'], 'continuity_before':'','continuity_after':''}]}
 messages=[{'role':'system','content':'你是中国儿童3D机甲动画的专业导演、故事编辑、分镜统筹。严格尊重给定世界观，不可臆造角色尺寸。必须输出合法 JSON，没有 markdown。分段优先戏剧完整性，4–15秒。必须保持原文单元的全部覆盖且顺序不变。'},
 {'role':'user','content':'根据下面资料输出一份完整可验收 JSON，结构参考'+json.dumps(schema_example,ensure_ascii=False)+'。每个片段需要情绪、时长、形态、全部必要参考资产文件名（如果没有已有参考则写“缺失：xxx”）、首尾连续性。剧本若不适合当前时长，不要强行缩短剧情。资料：'+json.dumps(packet,ensure_ascii=False)}]
 doc=unpack_json(llm(messages,24000));return save_plan(doc)

def asset_audit()->dict:
 plan=read_json(RT/'plan.json');err=validate_plan(plan)
 if err:raise Blocked('先生成有效剧本分析与分段：'+str(err[:3]))
 found=assets();locks=lock_data();map_=asset_registry(); missing=[];checked=[]
 for seg in plan['segments']:
  for item in seg.get('character_forms',[]):
   key=f"{item.get('character','')}::{item.get('form','')}"
   lock=locks.get(key,{});problems=validate_lock(lock)
   if not problems:
    try: resolved_height(key,locks)
    except Blocked as exc:problems.append(str(exc))
   for path in lock.get('reference_assets',[]):
    if path not in found:problems.append(f'锁定参考图不存在：{path}')
   for p in map_.get(key,[]):
    if p not in found:problems.append(f'形态绑定资产不存在：{p}')
   if problems:missing.append({'segment':seg['id'],'type':'state_lock','name':key,'issues':problems})
   else:checked.append({'segment':seg['id'],'type':'state_lock','name':key,'verified':True})
  for name in seg.get('required_assets',[]):
   if name.startswith('缺失：') or name not in found:missing.append({'segment':seg['id'],'type':'asset','name':name,'issues':['所需图片/场景/道具原始文件缺失']})
   else:checked.append({'segment':seg['id'],'type':'asset','name':name,'verified':True})
 audit={'ready':not missing,'missing':missing,'verified':checked,'segment_count':len(plan['segments'])}
 write_json(RT/'asset_audit.json',audit);return audit

def signature_plan():return fingerprint([RT/'plan.json',WORLD,SKILL,current_script()])

def signature_assets():return fingerprint([RT/'plan.json',CFG/'state_locks.json',CFG/'asset_registry.json',WORLD,SKILL,current_script()]+[EP/'assets'/a for a in assets()])

def signature_prompts():return fingerprint([RT/'prompts.json',RT/'plan.json',CFG/'state_locks.json',CFG/'asset_registry.json',SKILL]+sorted(PROMPTS.glob('*.txt')))

def approve(stage:str):
 approvals=read_json(RT/'approvals.json')
 if stage=='plan':
  e=validate_plan(read_json(RT/'plan.json'))
  if e:raise Blocked('分段计划不可审批：'+';'.join(e))
  approvals={'plan':signature_plan()}
 elif stage=='assets':
  if approvals.get('plan')!=signature_plan():raise Blocked('必须先人工确认当前版本分段计划')
  audit=asset_audit()
  if not audit['ready']:raise Blocked(f"有 {len(audit['missing'])} 个资产/形态锁定问题，不能通过")
  approvals['assets']=signature_assets();approvals.pop('prompts',None);approvals.pop('video',None)
 elif stage=='prompts':
  if approvals.get('assets')!=signature_assets():raise Blocked('资产或形态已变化，需重新审核')
  e=validate_prompts()
  if e:raise Blocked('提示词不通过：'+';'.join(e[:8]))
  approvals['prompts']=signature_prompts();approvals.pop('video',None)
 elif stage=='video':
  if approvals.get('prompts')!=signature_prompts():raise Blocked('提示词审核未通过或文件已变化')
  approvals['video']=signature_prompts()
 else:raise Blocked('仅允许 plan/assets/prompts/video')
 write_json(RT/'approvals.json',approvals)
 return approvals

def checked_assets(seg:dict):
 found=assets();lock=lock_data();lst=[]
 for entry in seg.get('required_assets',[]):
  if entry in found and entry not in lst:lst.append(entry)
 for ch in seg.get('character_forms',[]):
  key=ch['character']+'::'+ch['form']
  for filename in lock.get(key,{}).get('reference_assets',[]):
   if filename in found and filename not in lst:lst.append(filename)
 if len(lst)>9:raise Blocked(f"片段{seg['id']} 参考图片超过平台常见9张限制，请合成拼版参考图或精简参考")
 return lst

def prompt_packet(seg:dict,plan:dict):
 packet=plan_packet()
 images=checked_assets(seg)
 relevant_units=packet['script_units'][seg['start_unit']-1:seg['end_unit']]
 return {'skill':SKILL.read_text(encoding='utf-8'), 'world':packet['worldview'],
 'story_analysis':plan.get('story_analysis',{}),'segment':seg,'total_segments':len(plan['segments']),
 'script_excerpt':relevant_units,'character_state_locks':{k:v for k,v in lock_data().items() if k in {z['character']+'::'+z['form'] for z in seg.get('character_forms',[])}},
 'reference_images':{f'@image{i+1}':f for i,f in enumerate(images)}, 'aspect_ratio':'16:9','native_resolution':'720p','required_model':'Seedance 2.0 Mini'}

def prompt_one(seg:dict,plan:dict)->str:
 packet=prompt_packet(seg,plan)
 return llm([{'role':'system','content':packet['skill']+'\n【执行方式】先在内部形成该段独立上下文包，随后按V2导演级标准产出，逐镜写角度、高度、时码、路径和结束构图；不能写任何上一段的代词型省略。你只输出当前片段原生提示词，不要JSON、代码围栏或解释。'} ,
 {'role':'user','content':'严格按照以下输入生成一个**无需任何前文**的完整独立镜头提示词；摄影机必须逐镜有方向、高度、角度、起止构图，逐镜时间码完整。禁止写依然在/仍然在/继续上段。引用表里的 @image 标签必须对应实际图片。每个素材标签都要放入“当前参考素材”。对每个出镜角色必须明确写出角色名、完整形态名和锁定的真实厘米身高（或批准的相对尺寸）；锁定多形态比例，不要臆造参数。'+json.dumps({k:v for k,v in packet.items() if k!='skill'},ensure_ascii=False)}],9500)

def parse_heads(content:str)->list[str]:
 out=[]
 for line in content.splitlines():
  t=line.strip().strip(':：').strip(' #*-')
  if t in HEADINGS:out.append(t)
 return out

def check_prompt(content:str, seg:dict, total:int, image_map:dict)->list[str]:
 error=[]; heads=parse_heads(content)
 expected=[x for x in HEADINGS if x not in OPTIONAL]
 seen=[x for x in heads if x not in OPTIONAL]
 if seen!=expected:error.append('必需区块顺序/数量错误：'+repr(seen))
 ix=[HEADINGS.index(x) for x in heads]
 if ix!=sorted(ix) or len(heads)!=len(set(heads)):error.append('区块顺序错误或重复')
 if MUSIC_LOCK not in content:error.append('缺少精确无 BGM 锁定语句')
 if re.search(r'(?:同上|延续上一段|继续上一镜)',content):error.append('不允许省略前段上下文')
 if not re.search(rf'片段\s*0?{seg["id"]}\s*/\s*0?{total}',content):error.append('片段编号错误')
 spec=content.split('场景背景')[0]
 if not re.search(rf'总时长\s*{seg["seconds"]}(?:\.0)?\s*秒',spec):error.append('时长与分段计划不一致')
 if '16:9' not in spec:error.append('缺少 16:9 画幅')
 for tag in re.findall(r'@image\d+',content,re.I):
  if tag.lower() not in {x.lower() for x in image_map}:error.append(f'引用了未绑定的参考图 {tag}')
 for k in image_map:
  if k.lower() not in content.lower():error.append(f'缺少必要参考图 {k}')
 if not all(x in content for x in ('首帧／场面调度','正向锁定')):error.append('缺少首帧或正向锁定')
 for ch in seg.get('character_forms',[]):
  if ch['character'] not in content or ch['form'] not in content:error.append(f"未锁定出镜角色及完整形态：{ch['character']}::{ch['form']}")
  lock=lock_data().get(ch['character']+'::'+ch['form'],{})
  if lock.get('height_cm') is not None and str(lock['height_cm']) not in content:
   error.append(f"未明确写出机体/人物高度 {ch['character']}::{ch['form']} {lock['height_cm']}cm")
  if lock.get('relative_to') and lock.get('scale_ratio') is not None and str(lock['scale_ratio']) not in content:
   error.append(f"未明确写出形态相对比例 {ch['character']}::{ch['form']}")
 if content.count('生成规格')!=1:error.append('生成规格数量错误')
 # V2: 不再只校验标题、标签与时长，还必须经过具体机位、独立场景、镜头时码等质量门禁。
 director_report=director_qc(content,expected_seconds=seg['seconds'],expected_segments=total)
 for issue in director_report['errors']:
  if issue not in error:error.append('导演级QC：'+issue)
 # 阶段1新增：硬规则 QC（区块顺序/时码/摄影十要素/对白时长/上下文依赖/无BGM等）。
 # 旧路径没有对白基准与状态库上下文，因此覆盖率与角色状态两项在此为 SKIPPED，须走 run_pipeline 完整校验。
 hard=_hard_qc.assess_prompt(content,{'segment_index':seg['id'],'segment_total':total,'expected_seconds':seg['seconds'],'bound_assets':image_map})
 for issue in hard['errors']:
  error.append('硬规则QC：'+issue)
 return error

def repair_prompt(text:str, seg:dict, plan:dict, issues:list[str])->str:
 """自动返修不合格段，最长重试两轮；仍失败则拦截。

 仅交付格式与导演级检查通过的文本；不承诺模型遵从程度。
 """
 packet=prompt_packet(seg,plan)
 return llm([
  {'role':'system','content':packet['skill']+'\n你是一名导演级提示词返修编辑。不得省略原文、不得依赖任何前一片段；必须按 Skill 固定区块输出完整成品。不要解释和代码围栏。'},
  {'role':'user','content':'上一版本未通过质量门禁，必须按这些问题**重写完整本段**：\n'+json.dumps(issues,ensure_ascii=False)+'\n\n本段独立资料：'+json.dumps({k:v for k,v in packet.items() if k!='skill'},ensure_ascii=False)+'\n\n旧稿：\n'+text}
 ],9500)

def generate_prompts():
 plan=read_json(RT/'plan.json');ap=read_json(RT/'approvals.json')
 if ap.get('assets')!=signature_assets():raise Blocked('请先通过分段审核、资产完整性和形态比例锁定审核')
 completed={};failures={}
 for seg in plan['segments']:
  i=seg['id'];path=PROMPTS/f'{i:03d}.txt'
  refs=prompt_packet(seg,plan)['reference_images']
  if path.exists():
   old=path.read_text(encoding='utf-8')
   if not check_prompt(old,seg,len(plan['segments']),refs):
    completed[str(i)]={'file':path.name,'images':refs};continue
  try:
   text=prompt_one(seg,plan)
   errors=[]
   for attempt in range(3):
    if text.strip().startswith('```'):
     text=re.sub(r'^```(?:text)?\s*|\s*```$','',text.strip()).strip()
    errors=check_prompt(text,seg,len(plan['segments']),refs)
    if not errors:break
    if attempt<2:text=repair_prompt(text,seg,plan,errors)
   if errors:
    failures[str(i)]={'issues':errors,'attempts':3}
    continue
   path.write_text(text,encoding='utf-8')
   completed[str(i)]={'file':path.name,'images':refs}
  except Exception as ex:failures[str(i)]={'issues':[str(ex)]}
 doc={'items':completed,'failures':failures,'quality_standard':'Skill V2 独立导演级静态QC（不能保证模型视频质量）'}
 write_json(RT/'prompts.json',doc)
 return doc

def validate_prompts():
 plan=read_json(RT/'plan.json');prom=read_json(RT/'prompts.json');err=[]
 for seg in plan.get('segments',[]):
  id_=str(seg['id']);entry=prom.get('items',{}).get(id_)
  path=PROMPTS/f"{seg['id']:03d}.txt"
  if not entry or not path.exists():err.append(f'片段{id_} 缺少已通过提示词');continue
  try:err.extend(f'片段{id_}: {x}' for x in check_prompt(path.read_text(encoding='utf-8'),seg,len(plan['segments']),prompt_packet(seg,plan)['reference_images']))
  except Exception as e:err.append(str(e))
 return err

def estimate_cost()->dict:
 plan=read_json(RT/'plan.json')
 seconds=sum(s['seconds'] for s in plan.get('segments',[]))
 load_dotenv();rate=float(os.environ.get('ESTIMATED_CNY_PER_SECOND','0.30'))
 return {'seconds':seconds,'segments':len(plan.get('segments',[])), 'estimated_cny':round(seconds*rate,2), 'rate_cny_per_second':rate,'disclaimer':'仅公开标价估算；参考素材、重试、特殊计费、实际账单可能不同。'}

def runninghub_client():
 load_dotenv();key=os.environ.get('RUNNINGHUB_API_KEY')
 if not key:raise Blocked('没有 RUNNINGHUB_API_KEY，绝不提交付费视频任务')
 base=os.environ.get('RUNNINGHUB_BASE_URL','https://www.runninghub.cn').rstrip('/')
 if base not in ('https://www.runninghub.cn','https://www.runninghub.ai'):
  raise Blocked('API 主机仅允许 RunningHub 官方 CN/Global HTTPS 域名，避免 Key 泄露')
 return base,{'Authorization':'Bearer '+key}

def api_upload(cli:httpx.Client,base:str,h:dict,p:Path)->str:
 with p.open('rb') as f:
  res=cli.post(base+API_PATHS['upload'],headers=h,files={'file':(p.name,f)},timeout=120)
 res.raise_for_status();payload=res.json()
 url=payload.get('data',{}).get('download_url')
 if not url or not url.startswith('https://'):raise Blocked('RunningHub 上传未返回有效 download_url：'+str(payload)[:300])
 return url

def api_post(cli:httpx.Client,url:str,h:dict,payload:dict)->dict:
 res=cli.post(url,headers=h,json=payload,timeout=90)
 if res.status_code in (429,500,502,503,504):raise RuntimeError(f'可重试 HTTP {res.status_code}')
 res.raise_for_status()
 j=res.json()
 if not j.get('taskId'):raise Blocked('RunningHub 提交返回无 taskId：'+str(j)[:400])
 return j

def api_query(cli:httpx.Client,base:str,h:dict,task_id:str):
 res=cli.post(base+API_PATHS['query'],headers=h,json={'taskId':str(task_id)},timeout=60)
 res.raise_for_status();return res.json()

def safe_media_url(url:str)->bool:
 from urllib.parse import urlsplit
 from ipaddress import ip_address
 if not isinstance(url,str):return False
 try:
  u=urlsplit(url)
  if u.scheme!='https' or not u.hostname or u.username:return False
  if u.hostname.lower() in ('localhost','localhost.localdomain'):return False
  try:
   ip=ip_address(u.hostname)
   if not ip.is_global:return False
  except ValueError:pass
  return True
 except Exception:return False

def download_video(cli:httpx.Client,url:str,path:Path):
 if not safe_media_url(url):raise Blocked('API 视频结果 URL 非安全公网 HTTPS：'+str(url)[:100])
 temp=path.with_suffix('.part')
 with cli.stream('GET',url,follow_redirects=False,timeout=180) as r:
  r.raise_for_status()
  with temp.open('wb') as f:
   for part in r.iter_bytes():f.write(part)
 if temp.stat().st_size<1000:
  temp.unlink(missing_ok=True);raise Blocked('视频下载过小，可能是失效链接')
 if not check_video(temp):raise Blocked('下载结果不是有效视频：'+str(path))
 temp.replace(path)

def check_video(path:Path)->bool:
 if not shutil.which('ffprobe'):return path.exists() and path.stat().st_size>1000
 p=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_type','-of','default=nw=1',str(path)],capture_output=True,text=True)
 return p.returncode==0 and 'codec_type=video' in p.stdout

def render_videos(execute:bool=False,budget:float=0,max_workers:int=3,max_wait:int=900):
 # API 真正执行前必须双重显式确认：审批状态+CLI --execute 与预算参数。
 plan=read_json(RT/'plan.json');ap=read_json(RT/'approvals.json')
 if ap.get('video')!=signature_prompts() or ap.get('prompts')!=signature_prompts():
  raise Blocked('未完成人工提示词和付费执行确认，绝不提交')
 if not execute:raise Blocked('未传 --execute，未执行任何付费任务')
 if max_workers<1 or max_workers>20:raise Blocked('并发仅允许 1–20；以账号真实配额为准')
 estimate=estimate_cost()
 if budget<estimate['estimated_cny']:
  raise Blocked(f"估算费用 ¥{estimate['estimated_cny']} 超出本轮批准预算 ¥{budget}，不提交。")
 base,h=runninghub_client()
 from concurrent.futures import ThreadPoolExecutor, as_completed
 jobs=read_json(RT/'jobs.json')
 state_lock=threading.Lock()
 def save_jobs():
  with state_lock: write_json(RT/'jobs.json',jobs)
 def work(seg):
  sid=str(seg['id']);dest=VIDEOS/f"{seg['id']:03d}.mp4"
  if dest.exists() and check_video(dest):return {'status':'already_downloaded','path':str(dest)}
  entry=read_json(RT/'prompts.json')['items'][sid]
  images=list(entry['images'].values())
  path=PROMPTS/f"{seg['id']:03d}.txt"
  prompt=path.read_text(encoding='utf-8')
  try:
   with httpx.Client() as client:
    if jobs.get(sid,{}).get('taskId'):
     tid=jobs[sid]['taskId']
    else:
     urls=[api_upload(client,base,h,EP/'assets'/im) for im in images]
     content={'prompt':prompt,'resolution':'720p','duration':str(seg['seconds']),'generateAudio':True,'ratio':'adaptive','returnLastFrame':False,'seed':-1}
     if urls:
      content['imageUrls']=urls
      # Skill 标注 @image1；平台的内嵌引用语法可能使用 @Image 1。按 API 习惯转换传入模型提示词。
      for n in range(1,len(urls)+1):content['prompt']=re.sub(r'@image'+str(n)+r'(?!\d)','@Image '+str(n),content['prompt'],flags=re.I)
     elif '@image' in content['prompt'].lower():raise Blocked('存在未上传的图片引用')
     path_api=API_PATHS['multimodal'] if urls else API_PATHS['text']
     response=api_post(client,base+path_api,{**h,'Content-Type':'application/json'},content)
     tid=response['taskId'];jobs[sid]={'taskId':tid,'status':'submitted','api_mode':'multimodal' if urls else 'text'};save_jobs()
    started=time.time()
    while time.time()-started<max_wait:
     res=api_query(client,base,{**h,'Content-Type':'application/json'},tid)
     status=str(res.get('status','')).upper()
     if status=='SUCCESS':
      rs=res.get('results') or []
      url=next((r.get('url') for r in rs if isinstance(r,dict) and r.get('url') and (r.get('outputType','').lower() in ('mp4','mov','video','') or str(r.get('url')).split('?')[0].endswith('.mp4'))),None)
      if not url:raise Blocked('任务标记成功，但未返回视频链接')
      download_video(client,url,dest);jobs[sid]['status']='downloaded';save_jobs();return {'status':'downloaded','path':str(dest),'taskId':tid}
     if status in ('FAILED','FAILURE','ERROR','CANCELLED','CANCELED'):
      raise Blocked('RunningHub 任务失败：'+str(res.get('errorMessage','')))
     time.sleep(8)
    raise Blocked(f'查询超时，但已保留 taskId={tid} 供下次继续，不自动重复扣费')
  except Exception as exc:
   jobs.setdefault(sid,{})['status']='failed_or_pending';jobs[sid]['error']=str(exc);save_jobs();return {'status':'failed_or_pending','error':str(exc)}
 # 有界线程池并发；仅提交一次，已持久化 taskId 的镜头只恢复轮询，不重复提交。
 results={}
 with ThreadPoolExecutor(max_workers=max_workers) as pool:
  future_map={pool.submit(work,s):s['id'] for s in plan['segments']}
  for fut in as_completed(future_map):results[str(future_map[fut])]=fut.result()
 return results

def stitch():
 plan=read_json(RT/'plan.json');segs=plan.get('segments',[])
 if not segs:raise Blocked('没有分段计划')
 missing=[s['id'] for s in segs if not check_video(VIDEOS/f"{s['id']:03d}.mp4")]
 if missing:raise Blocked('缺少有效视频，不能拼接整集：'+str(missing))
 if not shutil.which('ffmpeg'):raise Blocked('未安装 FFmpeg，不能实际合成')
 if not shutil.which('ffprobe'):raise Blocked('未安装 ffprobe，不能检验视频')
 with tempfile.TemporaryDirectory() as tmp:
  tmp=Path(tmp);ls=[]
  for s in segs:
   src=VIDEOS/f"{s['id']:03d}.mp4";dst=tmp/f"{s['id']:03d}.mp4"
   probe=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type','-of','json',str(src)],capture_output=True,text=True)
   streams=json.loads(probe.stdout).get('streams',[]) if probe.returncode==0 else []
   has_audio=any(st['codec_type']=='audio' for st in streams)
   # 音轨缺失时添加静音，防止 concat 音轨错位；统一 24fps / 1280x720。
   cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(src)]
   if not has_audio:cmd+=['-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000']
   cmd+=['-vf','fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1',
         '-c:v','libx264','-crf','19','-preset','veryfast','-c:a','aac','-ar','48000','-ac','2','-shortest',str(dst)]
   r=subprocess.run(cmd,capture_output=True,text=True)
   if r.returncode:raise Blocked(f'片段 {s["id"]} 编码失败：{r.stderr[-350:]}')
   ls.append(dst)
  lst=tmp/'concat.txt';lst.write_text(''.join("file '"+str(p).replace("'", "'\\''")+"'\n" for p in ls),encoding='utf-8')
  final=OUT/'episode_draft_720p_24fps.mp4'
  r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(lst),'-c','copy',str(final)],capture_output=True,text=True)
  if r.returncode or not check_video(final):raise Blocked('成片拼接失败：'+r.stderr[-350:])
  return str(final)
