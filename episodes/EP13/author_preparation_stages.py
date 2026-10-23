"""Save Codex-authored preparation analyses in the exported stage envelope."""
import json
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]; R=ROOT/'output/runs/EP13_PRODUCTION_V1'
def get(p):return json.loads(p.read_text(encoding='utf-8'))
def save(stage,content):
    mp=ROOT/'episodes/EP13/preparation/PRODUCTION_SOURCE_MAP_V1.json'
    if mp.exists():
        mapping=get(mp)['source_paragraph_to_lines']
        if stage=='01_script_analysis':
            for p in content['problems']:p['line_nos']=[nn for n in p['line_nos'] for nn in mapping[str(n)]]
        if stage=='02_emotion_relations':
            for p in content['emotional_arc']:p['line_start']=mapping[str(p['line_start'])][0];p['line_end']=mapping[str(p['line_end'])][-1]
    packet=get(R/'packets'/f'{stage}.packet.json')
    data={'stage':stage,'run_id':'EP13_PRODUCTION_V1','input_packet_sha256':packet['packet_sha256'],'generator':{'who':'Codex EP13准备作者（当前会话，非程序API）','mode':'external_model_import','generated_at':datetime.now(timezone.utc).isoformat(),'seed':None,'temperature':None},**content}
    (R/'outputs'/f'{stage}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
stage=__import__('sys').argv[1]
b=get(ROOT/'output/baseline_EP13/SCRIPT_BASELINE.json')
if stage=='01':
    goals=['用小女孩发现但未拾起晶石，建立垃圾与污染的因果伏笔','以炎狮的戒备与一家度假的反差，建立纪律争执','巡查变玩耍与环境冲突升级，同时埋入后续战术资源；阿呜先疏散再返场','由侦察信息产生团队计划，陷阱失效后转防御；狼影救援揭露核心，阿呜与金刚完成决胜','炎狮承认张弛的价值；狼影信任保持悬而未决，行动清理沙滩','翼刃窥视狼影的两难并持另一晶石埋下礼物阴谋']
    problems=[
      ('低',[113,164,188],'垃圾晶兽原文五六米；用户最新澄清狮牙超人正常身高1.8米；金刚兽/机甲与垃圾晶兽按20米制作。','USER_DECISIONS.json保留裁决；制作提示词和状态库按最新1.8米英雄/20米巨物，不修改源剧本。',False),
      ('中',[249],'翼刃机甲原文“嘴角微微上扬”与用户固定面甲要求冲突。','遵用户更高优先级要求，把笑意改由目镜亮度、偏头和肩姿表达；对白原句不变。',False),
      ('中',[156],'长指令57计数字，按3.5字/秒约16.3秒，超15秒；4字/秒仅余0.75秒给停顿。','已在原句号处拆成生产文本四行并分配三段，字和标点相同；保留DOCX原段号映射。',False),
      ('低',[32,110,157,209],'多人齐声原文要保留每人身份；解析L32/L110只取首人。','人工基准已补回身份，声音表分别列出各人；不把群声换单人。',False),
      ('低',[11,176],'O.S.、OS未被当前解析器自动列为画外/内心。','本集声线表和逐段声音显式标注；不要从程序false推断为画内讲话。',False),
      ('低',[20,44,134,224,244],'人表不等于全部出场：狼影在场4后半到场；妈妈爸爸在场3疏散出现；大彪小智有文件但本集未出演。','按动作与对白确定出场者，不能按资产目录或人表自动补人。',False),
      ('低',[237,242],'场5标中午，L237明确镜头一转黄昏。','在04/06标time转场；场6承接黄昏，不用整场统一中午。',False),
      ('低',[218,225,251],'L218净化晶石浮空，L225称掉落地上；L251翼刃另持黑晶石。','补晶石自然下降落沙的可见动作，不新增对白；净化与翼刃黑晶石分为两个资产实例，不交叉归属。',False),
      ('中',[184,185,186,188],'此前狮牙20米登记已被用户最新1.8米澄清覆盖；金刚仍20米，入舱不需要另造异空间设定。','按1.8米英雄进入20米金刚驾驶舱设计；仍核对入舱前后状态和内外景分离。',False),
      ('低',[21,63,73,83,89,145],'用户已补入男学生等资产；内置生图12张均已返回并完成外观用途检查，后续仍需逐CUT选择与空间核对。','按ASSET_INTAKE和GENERATED_RECEIPTS_V2选择实际文件；视觉候选不等于最终机位或视频通过。',False),
      ('低',[25,233],'世界观使用狮心、非攻等策划名，EP13使用炎狮、雷犀、裂空、金刚、狼影。','本集按剧本角色名、同项目实际模卡锁定，不擅自把狼影换成九尾或改对白。',False)]
    save('01_script_analysis',{'episode_summary':'阿呜把度假巡查中的各人兴趣转成战术优势，带领团队击败吸收垃圾的晶兽；狼影救援后离场，炎狮重新理解队长与伙伴，翼刃暗藏新阴谋。','scenes':[{'scene':i,'summary':goals[i-1],'dramatic_goal':goals[i-1],'beats':[{'line_nos':e['line_nos'],'beat':e['summary']} for e in b['events'] if e['scene']==i]} for i in range(1,7)],'problems':[{'severity':s,'line_nos':ls,'evidence':e,'suggestion':f,'needs_user_decision':u} for s,ls,e,f,u in problems]})
elif stage=='02':
    arcs=[(1,7,14,'好奇转不安',2,'净垃圾的反差伏笔'),(2,21,39,'兴奋与戒备冲突',2,'父母度假与炎狮纪律构成双层喜剧'),(3,45,101,'自信巡逻逐步闹剧',3,'每人有独立笑点和回归反应，不让同一静态对话拖长'),(3,102,129,'愤怒转危险与主动保护',4,'阿呜守护环境及家人；误牵手让疏散有清楚喜剧结果'),(4,135,176,'受压转协同得意',4,'阿呜整合玩耍收集的信息；网陷阱短暂成功'),(4,177,195,'反转危机与防守吃力',5,'网成为养料，盾裂和绕后升级压力'),(4,196,219,'救援惊喜转反击胜利',5,'狼影短暂救援揭露核心，阿呜仍作最后战术决策'),(5,225,239,'真诚、开放信任与轻松劳动',2,'不宣布狼影已加入；清理完成环保行动闭环'),(6,245,251,'窥视与阴谋',3,'翼刃手中另一黑晶石保持悬念')]
    save('02_emotion_relations',{'emotional_arc':[{'scene':s,'line_start':a,'line_end':z,'emotion':e,'intensity':i,'dramatic_function':f} for s,a,z,e,i,f in arcs],'relationships':[{'a':'阿呜','b':'炎狮','start':'炎狮坚持紧绷纪律，阿呜借巡逻度假','end':'炎狮公开认错，认可阿呜领导与伙伴能力','event_ids':['E03','E04','E14','E17','E26']},{'a':'阿呜及伙伴','b':'狼影','start':'行踪不明，炎狮因犼力量不信任','end':'亲眼受救，仍观察选择，不直接改为正式入队','event_ids':['E02','E21','E22','E26']},{'a':'阿呜','b':'男生','start':'环境责任冲突，被推倒','end':'男生被疏散，黄昏低头一起捡垃圾','event_ids':['E10','E12','E27']}],'comedy_beats':[{'event_id':e,'mechanism':m,'timing_note':t} for e,m,t in [('E02','父母尽兴和爸爸累瘫的姿态反差','妈妈换姿势→爸爸切换高低拍角→阿呜看见反应；不复制同一停顿'),('E03','雷犀唱歌冲动被三兽齐声制止','抬胸吸气预备→三兽突转头齐声→雷犀缩颈；机甲不张嘴'),('E05','裂空单方面把海鸥一瞥理解成挑衅','先海鸥侧瞥再裂空挺机头，短加速追逐接空间全景'),('E06','雷犀过度自信比力气反被夹','抵钳预备→钳子夹头→夸张急退→求救；接触与夹持不能凭空跳过'),('E09','三组巡逻失败撞到同一个沙雕落点','先撞雕、沙盖脸反应，再顶蟹冲入，最后金刚慢到形成速度反差'),('E12','爸爸误牵男生，阿呜获得返场窗口','腕部插入明确左妈妈右男生→阿呜停步目送→反向跑回')]]})
elif stage=='03':
    # Director estimates, not a measured read-through or final segment duration.
    action=[17,31,112,176,23,16]; pause=[3,11,32,31,12,9]; notes=['含发现、离开和晶石拉开揭示','下车、父母拍照、探包与假装玩具','分派、三组巡查喜剧、撞雕、争执、聚合及疏散','含变大/入舱；接触-结果完整；强化/破盾/救援/决胜均独立给动作时间','认错保留换气和反应；另给黄昏清理转场','黄昏窥视、视线目标、展翼、黑晶石揭示']
    rows=[]
    for i in range(1,7):
        ds=[d for d in b['dialogue'] if d['scene']==i]; sec=round(sum(d['chars'] for d in ds)/3.5,1)
        rows.append({'scene':i,'dialogue_seconds':sec,'action_seconds':action[i-1],'pause_seconds':pause[i-1],'total_seconds':round(sec+action[i-1]+pause[i-1],1),'basis':notes[i-1]+'；对白按3.5计数字/秒粗估，未实读计时；长句需在04前作原句单元拆分和来源映射。'})
    save('03_duration_estimate',{'per_scene':rows,'total_seconds':round(sum(x['total_seconds'] for x in rows),1),'deviation_note':'只按本集原文估算；不强凑10分钟，不删对白。此为导演准备估算，未实读或生成，04逐段动作与对白还需重新计时。'})
else:raise ValueError(stage)
print('saved',stage)
