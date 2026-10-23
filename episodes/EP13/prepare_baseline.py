"""EP13 preparation only: provenance, reviewed baseline inputs; no media submission."""
from pathlib import Path
import json, hashlib, re, shutil
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from mecha_tools.script_parser import parse_script

ROOT=Path(__file__).resolve().parents[2]
EP=ROOT/'episodes/EP13'
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
src=next(Path('K:/KS4/02_script/E13').glob('*.docx'))
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
with ZipFile(src) as z: xml=ET.fromstring(z.read('word/document.xml'))
pars=[''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in xml.findall('.//w:body/w:p',ns)]
script=EP/'script/EP13_真正的伙伴_0907.txt'
assert script.read_text(encoding='utf-8')=='\n'.join(pars)+'\n'
copy=EP/'script'/src.name
if not copy.exists(): shutil.copy2(src,copy)
dump(EP/'preparation/SOURCE_MANIFEST.json',{'source':str(src),'sha256':sha(src),'local_copy':str(copy),'extracted_text':str(script),'extracted_sha256':sha(script),'paragraphs':len(pars),'tables':len(xml.findall('.//w:tbl',ns)),'insertions':[{'attributes':x.attrib,'text':''.join(t.text or '' for t in x.findall('.//w:t',ns))} for x in xml.findall('.//w:ins',ns)],'deletions':len(xml.findall('.//w:del',ns)),'extraction_policy':'保留空段和原段号；读取含插入修订的最终显示文本；原DOCX未改，修订未接受/拒绝。'})
data=parse_script(script)
overrides={}
for l in data['lines']:
    if l['kind']=='dialogue':
        base=re.sub('（.*?）','',l['speaker'])
        overrides[str(l['line_no'])]={'action':'confirm','speaker_resolved':base,'reason':'逐段通读原文复核；形态/语气另存，不把动作括注当作说话人名字。'}
overrides['32'].update(speaker_resolved='裂空/金刚/炎狮',reason='原文裂空、金刚、炎狮齐声；解析器只取到裂空，补回另两名身份，不改原句。')
overrides['110'].update(speaker_resolved='炎狮/雷犀/裂空/金刚',reason='原文四兽齐声阿呜；解析器只取到炎狮，补回三名身份。')
overrides['176'].update(reason='原文OS，内心声；固定面甲不产生嘴部动画。')
events=[
(1,7,14,'悬念','女孩发现污染晶石未拾取，垃圾包围晶石','晶石'),
(2,21,28,'喜剧','下车度假，父母拍照，炎狮催寻狼影','度假'),
(2,29,39,'喜剧','四兽探头，齐声制止雷犀唱歌，炎狮严肃被抱作玩具','闭嘴'),
(3,45,60,'信息','阿呜分派空中地面椰树巡查，炎狮监督','指挥'),
(3,61,68,'喜剧','裂空翻滚穿伞，与海鸥竞速','海鸥'),
(3,69,76,'喜剧','雷犀研究贝壳罐子，较劲螃蟹反被夹','螃蟹'),
(3,77,80,'喜剧','金刚爬椰树偷懒','偷懒'),
(3,81,88,'喜剧','炎狮指责安排，阿呜邀堆沙','沙子'),
(3,89,101,'喜剧','裂空撞沙雕，雷犀顶蟹冲来，金刚加入','沙雕'),
(3,102,110,'转折','男生扔瓶砸阿呜，争执推倒，四兽惊呼','垃圾'),
(3,111,118,'变形','污染晶石升起，垃圾聚合成晶兽，四兽护人','晶兽'),
(3,119,129,'喜剧','游客撤离，爸爸误牵男生，阿呜确认安全返场','手腕'),
(4,135,140,'战斗','迷你四兽牵制，狮牙超人返场','垃圾'),
(4,141,157,'信息','阿呜整合巡查发现，布置引诱与网陷阱','渔网'),
(4,158,161,'战斗','裂空引怪朝西北礁石，炎狮雷犀取网','礁石'),
(4,162,167,'变形','金刚变巨大兽形抱腰顶推晶兽','金刚'),
(4,168,176,'转折','两兽系网，晶兽绊入网，炎狮认可阿呜','陷阱'),
(4,177,182,'转折','晶兽吸收渔网强化，右臂凝锤砸碎礁石','重锤'),
(4,183,188,'变形','金刚转人形，狮牙超人入舱，双盾护住三兽','架盾'),
(4,189,195,'战斗','连续砸盾出现裂痕，三兽躲掩体，晶兽绕后','重锤'),
(4,196,200,'战斗','狼影兽形跃起背炮击手腕偏转重锤救援','雷光炮'),
(4,201,204,'转折','狼影落地划胸露晶石后离场，裂口回填','心脏'),
(4,205,210,'战斗','舱内外同步双盾震击胸裂口','双盾震'),
(4,211,216,'战斗','放盾连拳开胸，右拳击飞晶石','源能晶石'),
(4,217,219,'变形','垃圾散落还原废品，晶石净化，狼影融入树林','净化'),
(5,225,234,'情感','阿呜还原收晶石，炎狮认错，狼影信任保留开放','信任'),
(5,235,239,'情感','从中午转黄昏，全家和男生清理沙滩','沙滩'),
(6,245,251,'悬念','翼刃机甲窥视狼影并飞起，另持黑晶石筹划礼物','礼物')]
dump(EP/'config/baseline_manual.json',{'dialogue_overrides':overrides,'events':[{'scene':s,'type':t,'line_nos':list(range(a,b+1)),'summary':summary,'anchor_term':anchor,'source':'manual: Codex本集逐段阅读'} for s,a,b,t,summary,anchor in events],'notes':['保留原句，不照搬EP12镜头。','L156共57计数字，3.5字/秒约16.3秒；04需按完整句分配时长，不能超4字/秒或删句。','L237同场时间转黄昏必须登记transition。','L32/L110齐声身份已补回；L11画外、L176内心声需按原文登记。']})
# Use only this episode's needed identities; remove old episode dynamic state strings.
s11=json.loads((ROOT/'episodes/EP11/config/states.json').read_text(encoding='utf-8'))['states']
s12=json.loads((ROOT/'episodes/EP12/config/states.json').read_text(encoding='utf-8'))['states']
assets=json.loads((EP/'preparation/ASSET_CANDIDATES.json').read_text(encoding='utf-8'))
byid={a['asset_id']:a for a in assets}
mapping={'阿呜::普通儿童形态':('A004',s12),'阿呜::狮牙超人形态':('A001',s12),'炎狮::迷你人形态':('A020',s11),'雷犀::迷你人形态':('A026',s11),'裂空::迷你人形态':('A033',s12),'裂空::迷你飞机':('A032',s12),'金刚::迷你人形态':('A021',s11),'狼影::巨大兽形态':('A025',s11),'翼刃::人形机甲':('A027',s11)}
states={}
for sid,(aid,sd) in mapping.items():
    st=json.loads(json.dumps(sd[sid])); st['reference_image']={'status':'AVAILABLE','path':byid[aid]['path'],'sha256':byid[aid]['sha256'],'asset_id':aid,'review':'contact_sheet_visual_review; submission crop/numbering still pending'}
    st['damage']={'value':'仅按EP13逐镜损伤，不继承往集'};st['transform_lineage']={'value':'只按EP13 L49/L138/L163-188/L225-226显式形态切换'}
    states[sid]=st
def add(sid,aid,identity,size,source='导演临时制作设定'):
    ch,form=sid.split('::')
    states[sid]={'character':ch,'form':form,'aliases':[ch],'identity':{'value':identity,'source':source},'colors':{'value':identity},'features':{'value':identity},'required_tokens':[ch],'provisional_size':{**size,'provisional':'用户裁决' not in source,'approved':'用户裁决' in source,'source':source},'relative_scale':{'relative_to':'阿呜::普通儿童形态','ratio':next(iter(size.values()))/1.4},'reference_image':({'status':'AVAILABLE','path':byid[aid]['path'],'sha256':byid[aid]['sha256'],'asset_id':aid} if aid else {'status':'MISSING'}),'joints':{'value':'机械按参考承重；人类按人体'},'weapons':{'value':'按本集原文'},'damage':{'value':'按本集动态状态'},'transform_lineage':{'value':'按EP13原文'}}
add('金刚::巨大兽形态','A024','蓝金机械巨猩，粗壮双臂、蓝色硬甲与金色指爪，固定面甲',{'standing_height_m':20},'用户裁决2026-10-23：金刚兽形/机甲按20米')
add('金刚::人形机甲','A022','蓝金人形机甲，蓝色胸甲、封闭面甲、双前臂装配蓝金实体盾',{'height_m':20},'用户裁决2026-10-23：金刚兽形/机甲按20米')
add('垃圾晶兽::垃圾聚合体','A016','废品聚合躯体，紫色胸部核心，多种瓶罐管道垃圾层；参考右侧怪兽，左侧炎狮不是出场资产',{'standing_height_m':5.5},'剧本L113五六米，暂取5.5米；待用户确认是否也改20米')
for sid,aid,identity,h in [('爸爸::日常','A018','棕发眼镜，红格衬衫棕马甲牛仔裤；脖子相机按L21',1.75),('妈妈::度假',None,'阿呜妈妈棕色短发红裙；太阳帽墨镜按L21',1.65),('小女孩::日常','A019','蓝裙双辫女孩，五六岁，按原文配塑料小铲',1.05),('女孩妈妈::画外',None,'只发声不出镜，不虚构身份外观',1.65),('男生::日常',None,'乱扔瓶子的男学生；不使用大彪或小智代替',1.65),('海鸥::普通动物',None,'白灰海鸥，非拟人机甲',0.25),('螃蟹::普通动物',None,'大螃蟹，双钳可夹迷你雷犀头部，非巨大怪兽',0.08),('游客::群像','A015','按通用路人组合，不引入可辨识既有主角',1.65)]:add(sid,aid,identity,{'height_m':h})
states['阿呜::狮牙超人形态']['provisional_size']={'height_m':20,'provisional':False,'approved':True,'source':'用户裁决2026-10-23：按20米来做'}
for sid,st in states.items():
    if st['character'] in ['金刚','炎狮','雷犀','裂空','翼刃','狼影','狮牙超人'] or '狮牙超人' in sid:st['speech_structure']='固定封闭面甲，无嘴部开合；目镜和肢体表演'
dump(EP/'config/states.json',{'_meta':{'episode':'EP13','scale_root':'阿呜::普通儿童形态','source':'EP13剧本、同项目资产实际看图、用户本轮裁决；其余拟定项保留临时'},'states':states})
voices={'阿呜':'普通话男童，明亮清脆中高音；狮牙超人同一声纹','炎狮':'普通话青年男性，中低音，胸腔共鸣稳，认真时短促','雷犀':'普通话青年男性，中音偏厚略鼻音，好奇时尾音扬起','裂空':'沿用EP12拟定：普通话年轻男性，清亮偏高有锋芒','金刚':'普通话男性，低中音厚实松弛，爆发时气息有力；三形态同声纹','狼影':'普通话男性，低音微沙哑，短促沉着','翼刃':'沿用EP12拟定：普通话男性低中音，冷静轻气声','垃圾晶兽':'普通话沙哑低音，破碎停顿，不改变原句','爸爸':'普通话成年男性，中音温和，慌张气短','妈妈':'普通话成年女性，清亮中高音，亲切但急促时清晰','小女孩':'普通话幼女，轻亮高音','女孩妈妈':'普通话成年女性，中音温暖，画外呼喊；区别阿呜妈妈','男生':'普通话少年男性，中音稍粗，傲慢后转惊慌','海鸥':'原文嘎——作鸟鸣，不加人类对白'}
dump(EP/'config/voice_profiles.json',{'status':'provisional，导演拟定；没有音频参考或听审证据','voices':voices,'aliases':{'狮牙超人':'阿呜','炎狮（迷你）':'炎狮','金刚（机甲）':'金刚','裂空（迷你飞机）':'裂空','翼刃（机甲）':'翼刃'},'chorus':{'L32':['裂空','金刚','炎狮'],'L110':['炎狮','雷犀','裂空','金刚'],'L157':['裂空','炎狮','雷犀','金刚'],'L209':['狮牙超人','金刚']},'offscreen':['L11女孩妈妈','L176炎狮内心声'],'robot_speech':'固定面甲，目镜、头肩、重心和肢体表演，不产生嘴部动画'})
files=['AGENTS.md','docs/EPISODE_WORKFLOW.md','docs/CONTINUOUS_IMPROVEMENT.md','docs/ASSET_INTAKE.md','skill/SKILL.md','skill/SKILL_SUPPLEMENT.md','run_pipeline.py','sources/世界观设定.docx','.dao/evolution/ledger.json']
dump(EP/'preparation/INPUT_VERSIONS.json',{f:sha(ROOT/f) for f in files})
ledger=json.loads((ROOT/'.dao/evolution/ledger.json').read_text(encoding='utf-8'))
dump(EP/'preparation/LEARNING_RETRIEVAL.json',{'phase':'EP13准备/资产/基准/镜头需求','entries':ledger['entries'],'note':'艺术相关均为provisional；只把不明受理防重复切换接受在已验证工程范围。本轮不提交视频。'})
print('EP13 baseline inputs prepared; no pipeline mutation, network, or video submission.')
