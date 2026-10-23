"""Persist reviewed preparation assets and bind them to scene shot requirements."""
from pathlib import Path
import json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];EP=ROOT/'episodes/EP13';R=ROOT/'output/runs/EP13_PRODUCTION_V1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy_safe(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():assert sha(src)==sha(dst),f'Will not overwrite {dst}'
 else:shutil.copy2(src,dst)
generated=read(EP/'preparation/GENERATED_RECEIPTS_V2.json')
groups=read(R/'preparation/SCENE_SHOT_REQUIREMENTS.json')['shot_groups']
for r in generated:
 src=Path(r['source_path']);p=Path('K:/KS4/04_assets/EP13/generated')/f'EP13_{r["id"]}_v1.png';copy_safe(src,p)
 local=EP/'assets/generated'/p.name;copy_safe(p,local)
 r.update(project_path=str(p),local_path=str(local),sha256=sha(local),reference_hashes={ref:sha(Path(ref)) for ref in r['refs']},planned_shot_groups=[g['shot_group_id'] for g in groups if r['asset_id'] in g['candidate_assets']],bound_segment_ids=[],actual_upload_status='NOT_UPLOADED')
write(EP/'preparation/GENERATED_RECEIPTS_V2.json',generated)
gen={r['asset_id']:r for r in generated}
allrows=read(EP/'preparation/ASSET_CANDIDATES.json');rows={r['asset_id']:r for r in allrows}
selected={a for g in groups for a in g['candidate_assets'] if a.startswith('A')}
states=read(EP/'config/states.json')
for st in states['states'].values():
 aid=st.get('reference_image',{}).get('asset_id')
 if aid:selected.add(aid)
selected|={'A039','A051','A052','A036'}
registry=[]
for aid in sorted(selected):
 a=rows[aid];p=Path(a['path']);local=EP/'assets/input_ready'/f'{aid}_{p.name}';copy_safe(p,local)
 registry.append({'asset_id':aid,'source':'user_supplied' if 'EP13' in str(p) else 'existing_same_project_authorized','source_path':str(p),'local_path':str(local),'sha256':sha(local),'visual_review':a['visual_review'],'planned_shot_groups':[g['shot_group_id'] for g in groups if aid in g['candidate_assets']],'actual_upload_status':'NOT_UPLOADED'})
for r in generated:registry.append(r)
byid={r['asset_id']:r for r in registry}
def bind(sid,aid):
 a=byid[aid];states['states'][sid]['reference_image']={'status':'AVAILABLE','path':a['local_path'],'sha256':a['sha256'],'asset_id':aid,'source':'generated' if aid.startswith('G_') else a['source'],'review':'visual_asset_reviewed; per-CUT binding pending'}
for sid,aid in [('妈妈::度假','G_mother'),('爸爸::日常','G_father_camera'),('海鸥::普通动物','G_gull'),('螃蟹::普通动物','G_crab'),('垃圾晶兽::垃圾聚合体','G_garbage_base')]:bind(sid,aid)
for sid,st in states['states'].items():
 aid=st.get('reference_image',{}).get('asset_id')
 if aid in byid:bind(sid,aid)
states['states']['垃圾晶兽::垃圾聚合体']['dynamic_reference_images']={'L181右臂凝锤':byid['G_garbage_hammer']['local_path'],'核心外观身份源':byid['A036']['local_path']}
states['states']['垃圾晶兽::垃圾聚合体']['reference_transition_warning']='A036只作核心和原设计证据，胸核外露；L201前不得直接绑定外露核心图作为全身基础形态。L201胸裂后回填、L210/213再露核需逐CUT写明并专项审核。'
write(EP/'config/states.json',states)
write(EP/'config/asset_registry.json',{'assets':registry,'binding_status':'SCENE_SHOT_REQUIREMENTS_ONLY；04分段及07逐CUT槽位未完成；不冒充已上传'})
scope=['K:/KS4/04_assets/EP13','K:/KS4/03_desgin/E13','K:/KS4/03_desgin/人物','K:/KS4/04_assets/EP01-EP12','episodes/EP12/assets/input_ready']
intake=[]
for a in registry:
 uses=[g for g in groups if a['asset_id'] in g['candidate_assets']]
 intake.append({'asset_id':a['asset_id'],'type':'generated_asset' if a['asset_id'].startswith('G_') else 'existing_asset','identity_or_scene':Path(a['local_path']).stem,'script_lines':sorted({n for g in uses for n in g['source_lines']}),'scenes':sorted({g['scene'] for g in uses}),'target_shots':[{'shot_group_id':g['shot_group_id'],'view_and_purpose':g['planned_coverage']} for g in uses],'search_scope':scope,'candidate_path':a.get('source_path'),'judgment':a.get('review',a.get('visual_review')),'missing_reason':('原有素材不覆盖剧本状态/所需机位；先询问并留补充机会' if a['asset_id'].startswith('G_') else None),'user_response':'资产有的已经放进去了，没有的你直接生成同风格的','status':'REVIEWED_ASSET_PLANNED_BINDING' if uses else 'AVAILABLE_LIBRARY_ONLY','path':a['local_path'],'sha256':a['sha256'],'source':a.get('source','generated'),'segment_ids':[],'submission_ready':False})
write(R/'asset_intake/ASSET_INTAKE.json',{'episode':'EP13','requirements':intake,'remaining':['04确定分段与逐镜调度后，复查每CUT可见实体及背景','金刚盾从松手到拳击的落置点和盾裂动态连续性','狼爪划开后胸核回填及后续再露核的动态状态','20米机体全身入画、巨物与迷你及独立驾驶空间几何专审','9图额度逐段分配，不能把谱系表当已上传清单'],'unresolved_missing_files':[],'claim':'列出当前场级需求；不声称后续所有机位已覆盖或正式生成已通过'})
write(R/'preparation/ASSET_LINEAGE.json',{'assets':registry,'hash_verification':'All local files checked during preparation','status':'PREPARATION_ONLY'})
# Preserve previous preparation snapshots before rebuilding the baseline/packets.
snap=R/'preparation/snapshots_before_world_revision_fix'
for folder in ['packets','outputs','states']:
 for p in (R/folder).glob('*.json'):copy_safe(p,snap/folder/p.name)
print('Saved and hashed',len(generated),'generated assets;',len(registry),'selected lineage entries')
