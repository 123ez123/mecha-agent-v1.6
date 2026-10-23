"""EP13 scene-level preparation records, not a prompt compiler."""
from pathlib import Path
import json,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];EP=ROOT/'episodes/EP13';R=ROOT/'output/runs/EP13_PRODUCTION_V1'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=read(EP/'preparation/ASSET_CANDIDATES.json');byid={r['asset_id']:r for r in rows}
unused={'A002','A003','A005','A007','A017','A035','A037','A041','A043','A044','A045','A046','A048','A049','A053','A055','A059','A060','A063','A064','A065'}
for a in rows:
 a['visual_review']={'method':'view_image 原图/编号联系表实际查看；相同SHA256沿用同文件视觉检查','status':'not_used_this_episode' if a['asset_id'] in unused else 'reviewed_candidate','note':'仅外观和用途复核，不代表最终镜头/视频通过'}
 if a['asset_id'] in ['A016','A036']:a['visual_review']['note']='核心原图已外露；A016混有炎狮。只作身份源，战斗前期需核心遮蔽版。'
 if a['asset_id']=='A013':a['visual_review']['note']='有预先绑好的网，不能用于陷阱建立前；网的竖向尺度仍需按20米晶兽复核。'
 if a['asset_id']=='A006':a['visual_review']['note']='身份可用；原卡没有帽和墨镜，度假镜头采用衍生版本。'
write(EP/'preparation/ASSET_CANDIDATES.json',rows)
states=read(EP/'config/states.json')
for sid,a in [('男生::日常','A039'),('小女孩::日常','A040'),('裂空::迷你人形态','A051'),('裂空::迷你飞机','A052')]:
 if a in byid:states['states'][sid]['reference_image']={'status':'AVAILABLE','path':byid[a]['path'],'sha256':byid[a]['sha256'],'asset_id':a,'review':'reviewed_candidate'}
states['states']['男生::日常']['identity']={'value':'本集用户模卡：棕色蓬松短发，灰色短袖小图案，深绿短裤，灰白运动鞋','source':'用户本轮补入男学生.png，已实际看图'}
states['states']['垃圾晶兽::垃圾聚合体']['provisional_size']={'standing_height_m':20,'provisional':False,'approved':True,'source':'2026-10-23用户明确回复垃圾晶兽也按20米；覆盖剧本L113五六米制作尺度，原文保留'}
states['states']['垃圾晶兽::垃圾聚合体']['relative_scale']['ratio']=20/1.4
for sid,st in states['states'].items():
 if st.get('provisional_size',{}).get('source')=='用户本轮确认沿用':st['provisional_size']['source']='往集已确认值；本轮用户授权同项目复用，不是本轮新测量'
 # Explicit dynamic constraints, not additional permanent forms.
 if st['character']=='垃圾晶兽':st['dynamic_states']={'initial':'无锤、核心遮蔽','after_L181':'自身右臂凝成垃圾重锤、核心遮蔽','L201':'狼爪划开后短暂露核，随后垃圾回填','L210_213':'双盾震和重拳反复打开同一胸口位置','after_L216':'晶石脱体，垃圾坍塌还原'}
write(EP/'config/states.json',states)
write(R/'USER_DECISIONS.json',{'date':'2026-10-23','decisions':[{'quote':'按照20米来做','scope':'问题明确询问金刚兽形/机甲及狮牙超人，按20米登记'},{'quote':'垃圾晶兽也按20米','scope':'垃圾晶兽站高20米，覆盖原文五六米；原剧本不改'},{'quote':'资产有的已经放进去了，没有的你直接生成同风格的','scope':'重扫后优先用本集资产，必要缺项内置image_gen；已受理任务不重复提交'}]})
# Source paragraph ranges are unchanged, so these identifiers are preparation shot groups, not paid segments.
camera=[
('沙坑贴地发现→女孩反应→拉开垃圾包围','A009 A019 A030','晶石留在沙中，女孩没有拾取'),
('入口下车建立→父母姿态喜剧→阿呜看父母反应','A008 A004 G_mother G_father_camera','四兽先藏在红包里，不凭空站地'),
('包口四兽递次探头→齐声急反应→抱炎狮装玩具','A004 A020 A021 A026 A033 A034','三兽齐声而非裂空一人；炎狮肩上→怀里需接触动作'),
('阿呜与四兽空间建立→逐个听令反应→炎狮礁石监督','A010 G_beach_reverse A004 A020 A021 A026 A033','各角色互相面对，不排成面向摄影机的横列'),
('伞间低位跟飞→海鸥侧瞥→短FPV竞速→广角重建','A010 A052 G_gull','飞机20厘米量级，海鸥单只；不是普通无人机'),
('雷犀观察贝壳/罐→抵钳接触→夹头追逐','A010 A026 G_crab','不能跳过夹持，阿呜后面亲手掰钳'),
('树下上仰→抱树爬升→枝桠打盹','A010 A021','金刚是迷你，不预先巨大化'),
('炎狮高处望三处→与阿呜正反打→拉向沙堆','A010 G_beach_reverse A004 A020 G_sand_lion','文戏站位/视线目标逐镜明确；前景主体背后不能拍到脸'),
('沙雕完整→裂空撞入→沙脸双反应→蟹头求救→金刚慢入','G_sand_lion A052 A004 A020 A026 A021 G_crab','沙雕损坏不复原；阿呜擦脸后污渍变化有动作依据'),
('瓶子轨迹与砸额→阿呜拉衣→男生推倒→四兽反应','G_bottle A039 A004 G_beach_reverse','同一瓶、持有者男生；推倒不是阿呜自己摔倒'),
('瓶落地紫光→晶石升起→垃圾由下向上聚合→护人','A009 G_bottle A030 G_garbage_base','核心最终在胸内隐藏，嘴部孔洞刚性固定；20米标尺'),
('入口撤离路线→手腕插入→阿呜回头后逆向返场','A008 G_beach_reverse G_father_camera G_mother A039 A004','爸爸左手妈妈右手男生；阿呜不被爸爸牵走'),
('贴沙迷你牵制→巨物挥拳险避→20米英雄急停返场','A009 A020 A026 A021 A052 A001 G_garbage_base','只有阿呜变为英雄，四兽不同时巨大化'),
('英雄观察→裂空俯视礁石→雷犀指网→金刚计算→分工','A014 G_net A001 A020 A026 A021 A052','西北不到100米是剧本事实；L156长句需自然时长复核'),
('飞机挑衅急掠→怪物转头→低位跟随朝西北移动','A014 A052 G_garbage_base','飞机引怪；雷犀和炎狮在不同路线先取网'),
('迷你金刚激活→兽形落足压沙→抱腰→反向角力顶推','A021 A024 G_garbage_base','20米金刚站高；抱腰先接触后位移，不以烟尘跳过'),
('两兽系结近景→推怪入石区→绊网收紧→炎狮认可反应','A013 G_net A020 A026 A024 G_garbage_base','网由两侧岩结固定；网先绊腿，不把网误成能量网'),
('网被吸收特写→垃圾风暴→右臂凝锤→砸石结果','A014 G_net G_garbage_hammer','强化后网不可仍留两岩间；只一把自身右臂锤'),
('金刚兽转人形→英雄入舱→舱内光盾→外景双盾护人','A022 A023 A028 A001 A020 A026 A052','内外景分开；迷你三兽在外景盾后，不进入舱内'),
('重锤预备→盾面接触短切→足下后移/裂痕→三兽撤→绕后','A022 A023 G_garbage_hammer A014','盾损伤逐次积累；不能下一段无理由恢复'),
('礁石后狼影跃起→背炮发射→手腕命中→锤偏→英雄惊讶','A025 G_garbage_hammer A022 A028 A001','落点和炮口对应；狼影四足、无悬停飞行'),
('狼影落地旋身→爪划胸→核心一瞬显露→内景识别→狼离场','A025 A030 G_garbage_hammer A028 A001','核心显露后逐渐回填，不能一直敞亮；狼影不变人形'),
('舱内合掌→外景双盾并拢→冲击接触胸口→崩落后退','A028 A001 A022 A023 G_garbage_hammer','齐声两人，分清舱内狮牙与舱外金刚'),
('松盾→双拳连续同点命中→胸坑露核→舱内右拳→外景最后击','A022 A023 A030 G_garbage_hammer A028 A001','盾离手后的去向需06锁定；末击右拳，晶石从胸口击出'),
('晶石出体→废品坍塌结果→净化浮空→狼影礁上离去','A030 A031 A025 A011 A014','废品不爆成消失；晶石随后下降落沙，为场5拾取铺接'),
('阿呜复原收晶石→炎狮到面前低头→正反打认错→望狼离去方向','A004 A020 A029 A031 A010 G_beach_reverse','晶石入阿呜手环后不重复留外景，狼影未被宣布已加入'),
('看垃圾→时间切黄昏→同方向劳动接力→干净海滩揭示','G_beach_sunset A004 G_mother G_father_camera A039','必须time转场；袋从空到满再系结；男生也参加清理'),
('海崖俯视→树林兽形狼影掠过→翼刃目镜/肩姿→升空→另颗黑晶','G_cliff_sunset A027 A025 A004 A030','翼刃始终机甲；固定面甲不做嘴角笑；不是抢回阿呜已收的晶石')]
b=read(ROOT/'output/baseline_EP13/SCRIPT_BASELINE.json');shots=[]
for e,(intent,assets,cont) in zip(b['events'],camera):
 shots.append({'shot_group_id':f'SC{e["scene"]:02}_{e["id"]}','event_id':e['id'],'scene':e['scene'],'source_lines':e['line_nos'],'purpose':e['summary'],'planned_coverage':intent,'candidate_assets':assets.split(),'continuity_lock':cont,'segment_ids':[],'status':'PREPARATION_PLAN_NOT_04_OR_07','camera_validation':'provisional；04/06逐镜确定坐标、FOV、视线、起终点后再审，不保证生成连续性'})
write(R/'preparation/SCENE_SHOT_REQUIREMENTS.json',{'shot_groups':shots,'note':'逐场覆盖需求，不是已完成分段；G_*对应生成资产谱系，尚无@image编号或最终提交清单。'})
write(R/'preparation/CONTINUITY_LEDGER.json',{'facts':['礁石滩在沙滩西北，不到100米（L144/L150）','晶兽20米、金刚兽/人形20米、狮牙20米（本轮用户）','场1早上；场2-4中午；场5 L237切黄昏；场6黄昏','狮牙超人声音身份为阿呜；机甲均固定面甲；狼影在场4始终兽形','四兽共包→分别巡查→沙雕区汇合→保护/分工；金刚独自巨大化→入舱战斗→迷你还原','女孩没有拿走晶石，男生瓶子触发；污染核心/净化核心/翼刃另持黑晶石是不同状态或实例'],
 'candidate_space':{'status':'provisional，不是测绘地图或已验证连续性','origin':'初始垃圾晶兽诞生点','north':'本集导演拟定岸上方向，需以全景与反打实际结构再校正','rocks':'相对原点西北70米，满足原文不到100米；70为临时值','evacuation':'向岸上入口；与引怪路线分开','dialogue':'文戏阿呜与炎狮相向，同侧轴线正反打；对阿呜拍应见内陆/椰林，对炎狮拍应见海/伞，按实际机位选择，不把图永久归给人物','battle':'引怪方向统一向西北；过线前插中性宽镜或可见转身；绕后袭击有外景建立','interior':'驾驶空间独立内景，20米狮牙/20米金刚的内部容纳不能声称通过物理几何验证，留06/08专项审查'},
 'props':{'bottle':'男生饮→甩出砸阿呜→落脚边→紫光吸入晶兽；此后不能回手','net':'废网→两兽取走→系两岩→绊腿→被吸收；后续无网跨岩','shield':'双盾装臂→并拢防护→裂痕→推锤侧避→双盾震→双手松盾→拳击；落盾位置待06逐镜锁','chest':'遮蔽→狼划一瞬显露→回填→盾震崩层→重拳深坑→晶石击出→坍塌','sand':'完整雏形→裂空撞坏→脸沾沙→阿呜抹脸；不能自动恢复原雕','bag':'阿呜所有；四兽离包后不在包内复制；战斗期暂放点须04/06说明','camera':'爸爸持有，不串给阿呜或男生'},'av_validation':'NOT_RUN'})
notes=['# EP13 世界观修订读取缺失的最小复现与修复','','根因：python-docx Paragraph.text 不遍历 w:ins，含修订的已显示事实在 world_text 首次解析时丢失；不是世界观文件缺字。','实际文件35处插入修订，旧输出漏掉“大人们幕后搜救”说明；EP13剧本6处（机甲）修订已由独立XML抽取保留。','最小复现：tests/test_worldview_revisions.py 首次2项1红1绿，插入文字缺失；增加 final-display 可见文本读取后2项通过。','相关回归：pytest tests/test_run_pipeline.py tests/test_worldview_revisions.py tests/test_project_isolation.py -q，29 passed。','真实世界观再次检查，插入搜救说明已恢复；源DOCX未改。','修改前当前脏工作区版本备份：episodes/EP13/preparation/pipeline_before_world_revision_fix.py。回滚只恢复该函数，不覆盖其他用户修改。','范围：本次验证覆盖普通段落、行内插入、删除排除、表格内行内插入、纯文本与运行器/项目隔离。未声称支持所有Word修订类型；整张表格被修订包装等特殊结构未实测。','原01–03输入包/输出保存后重新导出和导入，不沿用旧哈希。']
(R/'TOOL_ISSUES.md').write_text('\n'.join(notes),encoding='utf-8')
write(R/'preparation/DUPLICATE_TASK_CHECK.json',{'preparation_started_without_EP13_run':True,'observed_before_init':['EP11_PRODUCTION_V1','EP12_PRODUCTION_V1','ENV_CHECK_20261021_EP02','ENV_CHECK_20261021_EP03'],'existing_EP13_task_search':'初始化前rg检索output内任务/manifest/run/ledger未发现EP13；未访问付费生成接口','paid_video_tasks_created':0,'video_manifest_created':False,'image_generation':'单次受理保留，不因用户后补文件重复提交；生成记录见GENERATED_RECEIPTS.json'})
write(R/'preparation/EP12_EVIDENCE_REUSED.json',{'records':['output/runs/EP12_PRODUCTION_V1/POSTMORTEM.md','output/runs/EP12_PRODUCTION_V1/media_review/PRODUCTION_ISSUES.md'],'input_execution_failures':['S013可见作品未绑资产','教室默认A18、球场默认A10，已有反打A09未按机位选择'],'model_noncompliance_or_review_limits':['S049–S052尺度/状态漂移','S054身份复制','S057/S060固定面甲问题','S070能量网实体化；本集渔网本来就是实体绳网，不能照搬禁止实体网','S079人数偏差；本集齐声身份逐人保留'],'benefit_verified':False,'do_not_claim':'硬QC/抽帧/解码不是原速视听；本轮未出视频，艺术收益仍provisional'})
print('Scene requirements, decisions and continuity preparation saved')
