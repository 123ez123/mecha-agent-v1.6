"""Apply the user's explicit source preference without deleting any assets."""
from pathlib import Path
import json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];EP=ROOT/'episodes/EP13';R=ROOT/'output/runs/EP13_PRODUCTION_V1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
rows=read(EP/'preparation/ASSET_CANDIDATES.json');byid={x['asset_id']:x for x in rows}
reg=read(EP/'config/asset_registry.json');entries={x['asset_id']:x for x in reg['assets']}
def ensure(aid):
 if aid in entries:return entries[aid]
 a=byid[aid];src=Path(a['path']);local=EP/'assets/input_ready'/f'{aid}_{src.name}'
 if not local.exists():shutil.copy2(src,local)
 e={'asset_id':aid,'source':'user_supplied','source_path':str(src),'local_path':str(local),'sha256':hashlib.sha256(local.read_bytes()).hexdigest(),'visual_review':a['visual_review'],'planned_shot_groups':[],'actual_upload_status':'NOT_UPLOADED'}
 entries[aid]=e;reg['assets'].append(e);return e
states=read(EP/'config/states.json')
preferred={'爸爸::日常':'A040','小女孩::日常':'A038','妈妈::度假':'A006','男生::日常':'A039','炎狮::迷你人形态':'A042','雷犀::迷你人形态':'A062','金刚::迷你人形态':'A057','金刚::巨大兽形态':'A058','金刚::人形机甲':'A054','狼影::巨大兽形态':'A047','翼刃::人形机甲':'A050','裂空::迷你人形态':'A051','裂空::迷你飞机':'A052','垃圾晶兽::垃圾聚合体':'A036'}
old_to_new={}
for sid,aid in preferred.items():
 a=ensure(aid);st=states['states'][sid];old=st.get('reference_image',{}).get('asset_id')
 if old:old_to_new[old]=aid
 st['reference_image']={'status':'AVAILABLE','asset_id':aid,'path':a['local_path'],'sha256':a['sha256'],'source':'user_supplied','role':'身份主参考；用户补充优先','review':'viewed; final per-CUT validation pending'}
for sid,aid,role in [('妈妈::度假','G_mother','仅补太阳帽、墨镜和对应服饰状态，脸和红裙身份以用户A006为准'),('爸爸::日常','G_father_camera','仅补剧本相机/肩带，身份以用户A040为准'),('垃圾晶兽::垃圾聚合体','G_garbage_base','仅补胸核遮蔽、双拳无锤动态状态；外形以用户A036为准'),('垃圾晶兽::垃圾聚合体','G_garbage_hammer','仅补自身右臂垃圾重锤状态；外形以用户A036为准')]:
 states['states'][sid].setdefault('supplementary_references',[]).append({'asset_id':aid,'path':entries[aid]['local_path'],'role':role,'use_only_if_corresponding_user_variant_missing':True})
states['states']['垃圾晶兽::垃圾聚合体']['reference_transition_warning']='用户A036锁定身份，但胸核外露；L201前须遮盖。G_garbage_base/hammer只补用户未提供的遮蔽/右锤状态；不得把生成图当新身份或提前亮出胸核。'
write(EP/'config/states.json',states)
groups=read(R/'preparation/SCENE_SHOT_REQUIREMENTS.json')
replace={'A018':'A040','A019':'A038','A020':'A042','A021':'A057','A022':'A054','A023':'A056','A024':'A058','A025':'A047','A026':'A062','A027':'A050','A033':'A051','A052':'A052','A032':'A052'}
for g in groups['shot_groups']:
 g['candidate_assets']=list(dict.fromkeys(replace.get(a,a) for a in g['candidate_assets']))
 if 'G_mother' in g['candidate_assets']:g['candidate_assets'].append('A006')
 if 'G_father_camera' in g['candidate_assets']:g['candidate_assets'].append('A040')
 if any(x in g['candidate_assets'] for x in ['G_garbage_base','G_garbage_hammer']):g['candidate_assets'].append('A036')
 g['reference_selection_rule']='用户资产锁定身份；生成补图只补缺失状态/视角/道具，最终槽位由07逐CUT复核'
for g in groups['shot_groups']:
 for aid in g['candidate_assets']:
  a=ensure(aid) if aid.startswith('A') else entries[aid]
  if g['shot_group_id'] not in a.setdefault('planned_shot_groups',[]):a['planned_shot_groups'].append(g['shot_group_id'])
write(R/'preparation/SCENE_SHOT_REQUIREMENTS.json',groups)
reg['source_priority']=['user_supplied_matching_requirement','existing_same_project_authorized','generated_missing_requirement_only']
reg['selection_note']='本轮用户补充优先；未采用生成版本不删除。A037蓝裙妈妈与A006红裙阿呜妈妈为不同模卡，不按笼统文件名互换；场1女孩妈妈仅画外。'
write(EP/'config/asset_registry.json',reg)
write(R/'preparation/ASSET_LINEAGE.json',{'assets':reg['assets'],'source_priority':reg['source_priority'],'status':'PREPARATION_ONLY'})
write(EP/'config/asset_selection_policy.json',{'user_quote':'资产你刚才生成了一些，我后来补充进去了一些，我如果有补充的就用我的，没有的就用你生成的。','rule':reg['source_priority'],'preferred_identity_assets':preferred,'generated_status':'已保存，不替换已有用户身份；缺少的状态/机位/动物/道具补充使用','generated_duplicates':'若后来补同一需求，则用户文件取代生成绑定，保留生成版本与谱系；不改已受理视频任务'})
# Refresh intake with exact current paths and roles, avoiding a stale earlier source choice.
intake=read(R/'asset_intake/ASSET_INTAKE.json');known={x['asset_id']:x for x in intake['requirements']}
for aid,a in entries.items():
 uses=[g for g in groups['shot_groups'] if aid in g['candidate_assets']]
 item=known.get(aid,{'asset_id':aid,'search_scope':['K:/KS4/04_assets/EP13'],'candidate_path':a.get('source_path'),'missing_reason':None})
 item.update(type='generated_supplement' if aid.startswith('G_') else 'user_or_existing_asset',identity_or_scene=Path(a['local_path']).stem,path=a['local_path'],sha256=a['sha256'],source=a.get('source','generated'),script_lines=sorted({n for g in uses for n in g['source_lines']}),scenes=sorted({g['scene'] for g in uses}),target_shots=[{'shot_group_id':g['shot_group_id'],'view_and_purpose':g['planned_coverage']} for g in uses],user_response='有补充的用用户资产，没有的才用生成资产',status='REVIEWED_ASSET_PLANNED_BINDING' if uses else 'PRESERVED_NOT_SELECTED',segment_ids=[],submission_ready=False)
 known[aid]=item
intake['requirements']=list(known.values());intake['source_priority']=reg['source_priority'];write(R/'asset_intake/ASSET_INTAKE.json',intake)
# Semantic guard on the two newly supplied small human cards (IDs are not filenames).
assert '小女孩' in states['states']['小女孩::日常']['reference_image']['path']
assert '爸爸' in states['states']['爸爸::日常']['reference_image']['path']
print('User-supplied identities now preferred; generated assets retained as missing-state supplements')
