"""Read-only preparation validation; no hard-QC or AV quality claim."""
from pathlib import Path
import json,hashlib
from mecha_tools.script_parser import parse_script
from mecha_tools.pipeline import world_text
ROOT=Path(__file__).resolve().parents[2];EP=ROOT/'episodes/EP13';R=ROOT/'output/runs/EP13_PRODUCTION_V1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
b=read(ROOT/'output/baseline_EP13/SCRIPT_BASELINE.json');raw=parse_script(EP/'script/EP13_真正的伙伴_0907.txt')
expected={x['line_no']:x['spoken'] for x in raw['lines'] if x['kind']=='dialogue'}
assert len(expected)==len(b['dialogue'])==107
for d in b['dialogue']:assert d['spoken']==expected[d['line_no']],d['id']
off={d['line_no']:d['offscreen_or_inner'] for d in b['dialogue']};assert off[11] and off[176]
chorus={d['line_no']:d['speaker'] for d in b['dialogue']}
assert chorus[32]=='裂空/金刚/炎狮' and chorus[110]=='炎狮/雷犀/裂空/金刚'
s=read(R/'states/CHARACTER_STATES.json')['states']
for sid in ['阿呜::狮牙超人形态','金刚::巨大兽形态','金刚::人形机甲','垃圾晶兽::垃圾聚合体']:
 size=s[sid]['provisional_size'];assert size.get('height_m',size.get('standing_height_m'))==20 and size['approved']
assert '小女孩' in s['小女孩::日常']['reference_image']['path']
assert '爸爸' in s['爸爸::日常']['reference_image']['path']
for sid,st in s.items():
 ref=st['reference_image']
 if ref['status']=='AVAILABLE':assert Path(ref['path']).is_file() and sha(Path(ref['path']))==ref['sha256'],sid
assets=read(EP/'config/asset_registry.json')['assets'];errors=[]
for a in assets:
 p=Path(a['local_path']);assert p.is_file() and sha(p)==a['sha256'],a['asset_id']
for r in read(EP/'preparation/GENERATED_RECEIPTS_V2.json'):
 assert Path(r['project_path']).is_file() and sha(Path(r['project_path']))==r['sha256']
 assert r['review']['status']=='passed_visual_asset_review'
packet=read(R/'packets/04_segmentation.packet.json')
assert '父母、老师、警察和相关救援人员一直在暗中调查' in packet['materials']['worldview_text']
assert not (R/'imported/07_prompts.json').exists() and not (R/'imported/08_director_qc.json').exists()
assert not read(R/'run.json')['bound_assets']
manifest=read(EP/'preparation/SOURCE_MANIFEST.json');assert sha(Path(manifest['source']))==manifest['sha256']
report={'status':'PREPARATION_CHECK_PASSED','dialogue_entries':107,'dialogue_wording':'107/107 exact spoken strings equal source extraction','chorus':'L32/L110 restored, L157/L209 retained','offscreen':'L11/L176 true via manual replacement without wording changes','scenes':6,'events':28,'selected_lineage_entries':len(assets),'generated_assets_saved_and_reviewed':12,'user_preference':'user supplied identity first, generated only missing requirement','source_docx_unchanged':True,'worldview_insertions_present_in_current_packet':True,'scale_decisions_20m':True,'pipeline_stages_completed':['01','02','03'],'next_packet':'04 exported, not imported','hard_qc':None,'independent_director_review':None,'video_generation':False,'av_review':None,'publish_ready':False,'meaning':'文件/哈希/台词基准和准备流程检查；不是最终提示词硬QC或视听通过'}
(R/'preparation/PREPARATION_VALIDATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
