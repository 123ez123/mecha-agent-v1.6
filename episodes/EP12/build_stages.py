"""Import the director-authored EP12 plan through the existing stage gates."""
from pathlib import Path
import copy,json,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mecha_tools import pipeline as P
from mecha_tools.stages import resolve
from mecha_tools.script_parser import cjk_len
from prepare_production import EP,RUN,DIR,save
WHO='Codex 当前主执行代理：EP12导演规划与逐段写作；external_model_import；非LLM API调用'


def stage(n,data):
    name=resolve(n); packet=P.export_packet(RUN,name)
    doc={'stage':name,'run_id':RUN,'input_packet_sha256':packet['packet_sha256'],
         'generator':{'who':WHO,'mode':'external_model_import','generated_at':P.now(),'seed':None,'temperature':None},**data}
    f=DIR/'outputs'/f'{name}.json';save(f,doc)
    result=P.import_stage(RUN,name,str(f),WHO)
    if not result['ok']: raise RuntimeError(json.dumps(result,ensure_ascii=False))
    print(name,'IMPORTED',flush=True)


def load_plan():
    mapping=json.loads((EP/'script/PRODUCTION_SOURCE_MAP.json').read_text(encoding='utf-8'))['lines']
    specs=json.loads((EP/'config/specs.json').read_text(encoding='utf-8'))
    rows=[]
    for line in (EP/'director_plan.txt').read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):continue
        source,seconds,cast,space,action,shots=line.split('|')
        if source[-1:] in ('a','b','c'):
            orig=int(source[:-1]);part='abc'.index(source[-1])+1
            selected=[m['line'] for m in mapping if m['source_paragraph']==orig and m['part']==part]
            a=b=orig
        else:
            a,b=map(int,source.split('-'))
            selected=[m['line'] for m in mapping if a<=m['source_paragraph']<=b]
        shotrows=[];t=0
        for s in shots.split(';'):
            d,idea=s.split(':',1);d=int(d)
            shotrows.append({'start':t,'end':t+d,'idea':idea});t+=d
        assert t==int(seconds),(source,t,seconds)
        codes=cast.split()
        # The speaking drone has not yet formed the giant crystal beast.
        if source=='135-136':codes.remove('B')
        sc=1 if a<75 else 2 if a<121 else 3 if a<181 else 4
        rows.append({'id':len(rows)+1,'source_range':source,'source_start':a,'source_end':b,
                     'start':min(selected),'end':max(selected),'seconds':int(seconds),'codes':codes,
                     'space':space,'scene':sc,'action':action,'shots':shotrows})
    return rows,specs


def condition(code,r,end=False):
    n=r['source_start']
    if code in ('D','X') and 146<=n<=175:return '昏迷；由狮牙超人掌心稳定托住，放至场边安全草地后不再入战场'
    if code=='P' and n>=159:return '翼根受磁电击中有焦痕；磁电束缚阶段按本段动作收紧'
    if code=='B':
        if n>=230:return '失去遥控器供能，机身崩解成飞机零件，落草后不再复原'
        if n>=194:return '可被击碎但在遥控器供能下重组；破坏与复原仅在剧本节点发生'
    if code=='M' and 185<=n<189:return '悬空受磁电捆绑；弓形武器尚未生成'
    if code=='M' and n>=192:return '右手持弓形武器；肩翼、推进器和固定面甲完整'
    if code=='X' and 32<=n<75:return '面部有课堂颜料污迹，捧持的飞机与遥控器归属小智'
    if code=='U' and n>=107:return '普通无人机坠草损坏，不会自行变为裂空'
    if code=='E' and n>=115:return '普通无人机坠草，受晶石能量激活后拼接进晶兽'
    return '参考图对应当前形态；固定外形与服装；按本段剧情动作完成前后状态变化'


def pose(code,r):
    n=r['source_start'];space=r['space']
    if space=='class':
        xy={'A':(0,0),'D':(-1.6,.4),'X':(1.6,.4),'T':(0,4),'C':(3,2),'L':(.2,.6),'F':(.2,.6),'U':(-.4,.6),'E':(1.6,.6),'Z':(-1.6,.6)}
        x,y=xy.get(code,(0,0));z=.75 if code in ('L','F','U','E','Z') else 0
    elif space=='fantasy':
        x,y={'A':(0,0),'J':(-2,-4),'T':(2,0)}.get(code,(0,0));z=1 if code=='A' else 0
    elif space=='roof' or (space=='roof_field' and code=='Y'):
        x,y,z=0,0,30
    elif space=='memory' and code in ('Q','R','G','V'):
        x,y={'Q':(-20,0),'R':(-45,10),'G':(5,15),'V':(30,8)}[code];z=35
    elif space=='memory' and r['source_start']>=236:
        x,y,z=0,-35,0
    elif space=='cockpit' or (space in ('cockpit_field','field_cockpit') and code=='H'):
        x,y,z=0,0,0
    else:
        xy={'A':(-6,-25),'D':(0,-25),'X':(6,-25),'F':(-6,-24),'L':(-5.5,-25),'U':(-6,-12),'E':(6,-12),'Z':(0,-12),'H':(-20,-25),'P':(-20,5),'M':(-20,5),'B':(25,15),'Y':(0,70)}
        x,y=xy.get(code,(0,0));z=12 if code in ('P','M','B') else 1 if code in ('F',) else 0
        if code=='H' and 154<=n<=173:x,y=-35,-40
        if code in ('D','X') and 154<=n<=168:
            x,y,z=(-36.2 if code=='D' else -33.8),-38,9
        if code=='M' and n>=225:x,y=6,-20;z=0
        if code=='B' and n>=223:x,y=0,10;z=12
        if code in ('A','L') and n>=233:x,y=(6,-22) if code=='A' else (6.6,-22);z=0
    return {'x':x,'y':y,'z':z}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows,specs=load_plan();src=EP/'script/第12集_记忆里的影子_制作文本.txt'
    manual={'dialogue_overrides':{'85':{'action':'confirm','speaker_resolved':'阿呜/大彪/小智','reason':'原段落明确三人同声倒数；只记一次共同台词，保留三人声音身份'}},
            'implied_dialogue':[],'events':[],
            'notes':['所有原句保留；源210按原标点分成三段，SOURCE_MAP可追溯。','用户授权缺资产生成、沿用同项目素材及1.4m/0.2m/20m尺度。','机甲固定面甲不做嘴部动画。']}
    manual['dialogue_overrides']['165']={'action':'confirm','speaker_resolved':'猎豹超人','reason':'源164明确猎豹超人身影，源165为该角色模糊画外声；只解析说话者身份，不改口播原句'}
    for r in rows:
        manual['events'].append({'scene':r['scene'],'type':'喜剧' if r['scene'] in (1,2) else '情感' if r['space']=='memory' else '战斗',
                                 'line_nos':list(range(r['start'],r['end']+1)),'summary':r['action'],'anchor_term':r['action'][:4]})
    save(EP/'config/baseline_manual.json',manual)
    P.build_baseline('EP12',str(src),str(EP/'config/baseline_manual.json'),str(EP/'config/states.json'))
    if not (DIR/'run.json').exists():P.init_run(RUN,episode='EP12',script=str(src),scope='full',note='用户自主制作授权；活泼文戏/热血打斗；机甲无嘴；问题视频只记录不重生成')
    # Before any paid task, keep this draft run's reviewed state refinements current.
    if (DIR/'video_tasks').exists():raise RuntimeError('Do not rebuild state baseline after video submission')
    save(DIR/'states/CHARACTER_STATES.json',P.rj(ROOT/'output/baseline_EP12/CHARACTER_STATES.json'))
    assets=json.loads((EP/'assets/ASSET_LINEAGE.json').read_text(encoding='utf-8'))
    cfg=P.cfg_of(RUN);cfg['bound_assets']={a['name']:a['path'] for a in assets.values()};save(DIR/'run.json',cfg)
    b=P.baseline('EP12');di=b['dialogue']
    goals={1:'无人机组装课闹剧与自力获胜的坚持，紫光遥控器埋下危机伏笔',2:'不公平竞速引发裂空替阿呜出头，三架普通无人机与伙伴身份始终区分',3:'翼刃激活遥控器，游隼晶兽成形；裂空替救人英雄挡电触发记忆',4:'找出遥控器供能真相，以诱敌反击摧毁源头，晶石唤醒失去伙伴的记忆'}
    scenes=[{'scene':sc,'summary':goals[sc],'dramatic_goal':goals[sc],
             'beats':[{'line_nos':[l['line_no'] for l in b['lines'] if r['start']<=l['line_no']<=r['end']],'beat':r['action']} for r in rows if r['scene']==sc]} for sc in range(1,5)]
    stage('01',{'episode_summary':'阿呜在无人机组装与竞速中同裂空拌嘴并遭大彪小智耍赖；翼刃以受污染遥控器激活巨鸟。裂空掩护救人触发阿呜对旧伙伴的模糊记忆。阿呜识破供能源头、诱敌击毁遥控器，净化晶石并记起四名伙伴失踪。',
                'scenes':scenes,'problems':[
                    {'severity':'中','line_nos':[71],'evidence':'裂空先在桌上，被戳后声音从书包传来。','suggestion':'用戳腰后钻回阿呜红书包口的可见动作衔接，不改台词。','needs_user_decision':False},
                    {'severity':'中','line_nos':[178],'evidence':'用户指定英雄与机甲巨大形态均20m。','suggestion':'驾驶舱沿已确认的独立能量同步空间表达，内外分镜不以普通座椅或透明剖面推导容积；不新增缩小设定。','needs_user_decision':False},
                    {'severity':'低','line_nos':[205],'evidence':'连续击碎两次与复原的叙述发生在首次击碎之后。','suggestion':'保留该段两次短促打击/复原的动作循环，以清楚说明遥控器不断供能。','needs_user_decision':False},
                    {'severity':'低','line_nos':[151,152,237],'evidence':'剧本要求惯用镜和第一集剪辑，未提供成片。','suggestion':'按用户本轮确认用同项目形象新制作，不声称为旧成片原镜头。','needs_user_decision':False}]})
    stage('02',{'emotional_arc':[{'scene':r['scene'],'line_start':r['start'],'line_end':r['end'],
                'emotion':('轻快喜剧' if r['scene']==1 else '不服气的竞速对抗' if r['scene']==2 else '守护同伴的紧张热血' if r['source_start']<233 else '失落的记忆余韵'),
                'intensity':5 if 143<=r['source_start']<=232 else 3,'dramatic_function':r['action']} for r in rows],
                'relationships':[{'a':'阿呜','b':'裂空','start':'互相吐槽、坚持不用铠兽力量作弊','end':'彼此掩护并共同智斗，裂空理解阿呜的记忆困惑','event_ids':['E01',f'E{len(rows):02d}']},
                                 {'a':'阿呜','b':'大彪/小智','start':'组装争抢、竞速作弊对立','end':'危机中仍优先救助他们','event_ids':[f'E{r["id"]:02d}' for r in rows if r['source_start'] in (17,105,143)]}],
                'comedy_beats':[{'event_id':f'E{r["id"]:02d}','mechanism':r['action'],'timing_note':'按逐镜时长给铺垫、接触/误会、对手反应与落点；不拖长平均两镜，不加速原句'} for r in rows if r['source_start'] in (27,31,36,46,60,68,99,111,218,221)]})
    per=[]
    for sc in range(1,5):
        ds=round(sum(d['chars']/3.5 for d in di if d['scene']==sc),1)
        total=sum(r['seconds'] for r in rows if r['scene']==sc)
        remain=round(total-ds,1);assert remain>=0
        per.append({'scene':sc,'dialogue_seconds':ds,'action_seconds':round(remain*.8,1),'pause_seconds':round(remain*.2,1),
                    'total_seconds':total,'basis':'逐句按约3.5字每秒估算，慢语单独放宽；镜头随戏剧动作切分，给接触/受力/反应留时间；对白可与简单姿态重叠'})
    stage('03',{'per_scene':per,'total_seconds':sum(r['seconds'] for r in rows),'deviation_note':'81段、874秒是按剧本自然估算，非凑10分钟；312计划镜头平均约2.80秒，实际模型切镜需成片复核'})
    segments=[]
    for r in rows:
        ds=[d for d in di if r['start']<=d['line_no']<=r['end']]
        minneed=sum(d['chars']/4 for d in ds)+.3*max(0,len(ds)-1)
        if minneed>r['seconds']:raise RuntimeError(f'Need more duration {r["source_range"]}: {minneed}')
        seg={'id':r['id'],'scene':r['scene'],'line_start':r['start'],'line_end':r['end'],'seconds':r['seconds'],
             'dialogue_ids':[d['id'] for d in ds],'event_ids':[f'E{r["id"]:02d}'],
             'characters':[specs[c]['state_id'] for c in r['codes']],
             'emotion':'活泼的对抗与伙伴互信' if r['scene']<3 else '危险中的决断与热血，结尾记忆失落',
             'dramatic_purpose':r['action'],'camera_intent':'；'.join(s['idea'] for s in r['shots']),
             'split_reason':'按完整对白、动作因果和表演落点切分，不按固定秒数或两镜均分'}
        prev=rows[r['id']-2] if r['id']>1 else None
        if prev and prev['scene']==r['scene'] and prev['space']!=r['space']:
            seg['transition_in']={'kind':'location','note':f'由{prev["space"]}切到{r["space"]}，按本段明确摄影空间执行'}
        segments.append(seg);r['dialogue_ids']=seg['dialogue_ids']
    stage('04',{'segments':segments})
    stage('05',{'states_used':sorted({s for r in segments for s in r['characters']}),'new_states':{},'amendments':[],
                'props':['超级1号橙白无人机与橙白遥控器归阿呜；裂空为独立20cm伙伴，二者不能互换',
                         '火烈鸟黑红双环无人机与红黑遥控器归大彪；游隼黑红尖机头无人机与带紫灯遥控器归小智',
                         '小智遥控器被扔落后留在草地，持续向晶兽供能；末尾被自身闪电毁坏后晶石净化',
                         '阿呜红色书包、红金左腕手环；裂空的橙白弓形武器与金色破空光波',
                         '十余穿越环、终点球门下风铃；课堂机翼电机螺旋桨电池盒颜料罐'],
                'sets':['E12科学教室，南侧摄影轴与北侧讲台，右窗日光','EP12无人机赛足球场正反打，学校在北、起点南侧、终点北侧',
                        '同校教学楼顶的大型承重屋面，远离普通尺寸护栏的错误标尺',
                        '独立能量驾驶空间，沿人形驾驶室参考，不与外部20m机体剖面对照',
                        '领奖幻想仅一次，白光记忆两次；四名旧伙伴只在结尾记忆中出现']})
    cont=[];last={}
    for r,seg in zip(rows,segments):
        start={};end={};poses={}
        for code in r['codes']:
            sid=specs[code]['state_id'];p=pose(code,r);poses[code]=p
            state={'position':f'原点东{p["x"]}m北{p["y"]}m，离地{p["z"]}m',
                   'facing':'北' if r['scene']<3 else '东' if code in ('P','M','H') else '西' if code=='B' else '南',
                   'holding':'阿呜持超级1号遥控器；大彪持火烈鸟遥控器；小智持游隼遥控器' if code in ('A','D','X') and 79<=r['source_start']<105 else
                             '右手弓形武器' if code=='M' and r['source_start']>=192 else '按参考形态与本段逐镜动作持物',
                   'condition':condition(code,r)}
            same_scene=bool(cont) and rows[r['id']-2]['scene']==r['scene'] and 'transition_in' not in seg
            start[sid]=copy.deepcopy(last.get(sid,state) if same_scene else state)
            end[sid]={**state,'condition':condition(code,r,True)+'；本段收束：'+r['action']}
        trans=[]
        for f,t in [('A','H'),('L','F'),('F','L'),('F','P'),('P','M'),('M','L'),('H','A'),('E','B')]:
            if f in r['codes'] and t in r['codes']:
                trans.append({'from':specs[f]['state_id'],'to':specs[t]['state_id'],'event_id':f'E{r["id"]:02d}'})
        entry={'id':r['id'],'start_state':start,'end_state':end,'screen_direction':'课堂南侧轴；球场东向竞速与双方对抗轴线分明，转向用可见连续运动建立',
               'lighting':'白天东南自然光；内景右窗柔光；驾驶空间青红能量辅光；闪回白光','transitions':trans}
        if 'transition_in' in seg:entry['transition_in']=seg['transition_in']
        if r['space'] in ('roof_field','cockpit_field','field_cockpit','memory'):
            entry['mid_transitions']=[{'at_seconds':float(r['shots'][0]['end']),'kind':'location','note':'按本段镜头意图明确切换摄影空间；内外景不混层'}]
        cont.append(entry);last.update(end);r['poses']=poses
    stage('06',{'segments':cont})
    save(DIR/'AUTHORED_PLAN.json',rows)
    save(DIR/'PRODUCTION_STATUS.json',{'episode':'EP12','run_id':RUN,'phase':'STAGES_01_06_IMPORTED',
        'segments':len(rows),'planned_seconds':sum(r['seconds'] for r in rows),'planned_shots':sum(len(r['shots']) for r in rows),
        'generation_requests_sent':0,'visual_issue_policy':'record_only_no_regeneration','robot_speech':'无嘴，不张嘴；肢体和目镜表达',
        'user_authorization':'用户开始制作并授权离开后自主决策，最终交付完整全片；缺资产可生成'})
    print(json.dumps({'segments':len(rows),'dialogues':len(di),'seconds':sum(r['seconds'] for r in rows)},ensure_ascii=False))


if __name__=='__main__':main()
