"""Lossless sentence-unit derivative and latest user scale clarification."""
from pathlib import Path
import json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];EP=ROOT/'episodes/EP13';R=ROOT/'output/runs/EP13_PRODUCTION_V1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
 old=EP/'script/EP13_真正的伙伴_0907.txt';lines=old.read_text(encoding='utf-8').splitlines();new=[];mapping={}
 original=lines[155].split('：',1)[1];sentences=[x+'。' for x in original.split('。') if x]
 # Last sentence ends !, not a full stop; preserve punctuation exactly.
 import re
 sentences=re.findall(r'.*?[。！](?:$|(?=.))',original)
 assert ''.join(sentences)==original and len(sentences)==4
 for n,line in enumerate(lines,1):
  pieces=['狮牙超人：'+s for s in sentences] if n==156 else [line]
  mapping[str(n)]=list(range(len(new)+1,len(new)+len(pieces)+1));new.extend(pieces)
 prod=EP/'script/EP13_制作文本_原句分单元_v1.txt';prod.write_text('\n'.join(new)+'\n',encoding='utf-8')
 write(EP/'preparation/PRODUCTION_SOURCE_MAP_V1.json',{'source_text':str(old),'production_text':str(prod),'source_paragraph_to_lines':mapping,'dialogue_splits':[{'source_paragraph':156,'original_spoken':original,'pieces':sentences,'new_lines':mapping['156'],'reason':'完整原句之间换行，原字和标点不改；分配三段保留自然语速'}],'source_docx_unchanged':True})
 m=read(EP/'config/baseline_manual.json')
 m['dialogue_overrides']={str(nn):v for k,v in m['dialogue_overrides'].items() for nn in mapping[k]}
 for e in m['events']:e['line_nos']=[nn for n in e['line_nos'] for nn in mapping[str(n)]]
 for d in m['implied_dialogue']:d['source_paragraph']=d['line_no'];d['line_no']=mapping[str(d['line_no'])][0]
 m['notes'].append('生产文本仅将原P156的四个完整句换行并重复非可听的说话人标签；映射见PRODUCTION_SOURCE_MAP_V1。')
 write(EP/'config/baseline_manual_production_v1.json',m)
 states=read(EP/'config/states.json');h=states['states']['阿呜::狮牙超人形态']
 h['provisional_size']={'height_m':1.8,'provisional':False,'approved':True,'source':'2026-10-23用户最新明确：狮牙超人正常身高1.8米；覆盖此前20米登记'}
 h['relative_scale']={'relative_to':'阿呜::普通儿童形态','ratio':1.8/1.4}
 for field in ['identity','colors','features']:
  if isinstance(h.get(field),dict):h[field]['value']=h[field].get('value','').replace('20m狮牙超人','1.8m狮牙超人');h[field]['source']='本集用户身份卡及2026-10-23最新1.8米裁决'
 states['states']['垃圾晶兽::垃圾聚合体']['identity']['source']='本集用户垃圾晶兽模卡；站高按用户明确20米，原文五六米保留为源记录'
 for st in states['states'].values():
  for field in ['identity','colors','features']:
   if isinstance(st.get(field),dict) and '科学老师' in st[field].get('source',''):st[field]['source']='同项目身份卡复用；本集实际选图见reference_image，不含EP12老师设计来源'
 for sid in ['狼影::巨大兽形态','翼刃::人形机甲']:
  states['states'][sid]['provisional_size']['source']='往集状态库沿用20米；本轮授权同项目复用，并非本轮对该角色新作裁决'
 write(EP/'config/states.json',states)
 dec=read(R/'USER_DECISIONS.json');dec['decisions'].append({'quote':'狮牙超人正常升高是1.8米','scope':'按身高理解；最新明确狮牙1.8米，覆盖此前狮牙20米登记。金刚/垃圾晶兽20米不变。'})
 write(R/'USER_DECISIONS.json',dec)
 snap=R/'preparation/snapshots_before_production_units_v1';snap.mkdir(parents=True,exist_ok=True)
 for name in ['run.json']:
  if not (snap/name).exists():shutil.copy2(R/name,snap/name)
 for name in ['SCRIPT_BASELINE.json','DIALOGUE_BASELINE.json','KEY_EVENTS.json','CHARACTER_STATES.json']:
  if not (snap/name).exists():shutil.copy2(ROOT/'output/baseline_EP13'/name,snap/name)
 print('Production sentence map saved; hero 1.8m; original DOCX untouched')
if __name__=='__main__':main()
