"""Serialize EP12's individually authored shot intents and measured assets."""
from pathlib import Path
import json,math,re,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from mecha_tools import pipeline as P
from mecha_tools.skill_spec import MUSIC_LOCK
from mecha_tools.script_parser import cjk_len
from prepare_production import EP,RUN,DIR,save
from build_stages import stage
from cinematography import realize,SPEECH_STARTS


def loc(x,y):
    return f'原点{"东" if x>=0 else "西"}{abs(x):.3f}m{"北" if y>=0 else "南"}{abs(y):.3f}m'


def direction(a):
    a=round(a)%360
    return {0:'北',45:'东北',90:'东',135:'东南',180:'南',225:'西南',270:'西',315:'西北'}[a]


def facing(code,r):
    if r['space']=='class':return 180 if code=='T' else 90 if code=='D' else 0
    if r['space']=='fantasy':return 180 if code=='A' else 0
    if r['space']=='roof' or (r['space']=='roof_field' and code=='Y'):return 180
    if r['space']=='cockpit' or (code=='H' and 'cockpit' in r['space']):return 180
    if r['scene']<3:return 0
    if 125<=r['source_start']<=150 and code in ('A','D','X','F','L'):return 0
    if r['space']=='memory':return 180 if r['source_start']<200 else 0
    if code=='M' and r['source_start']>=225:return 270
    return 225 if code=='B' else 90 if code in ('H','M','P') else 180 if code in ('A','D','X','F','L') else 0


def target_of(idea,r,specs):
    order=[('老师','T'),('佳欣','J'),('小智','X'),('大彪','D'),('阿呜','A'),('英雄','H'),
           ('狮牙超人','H'),('巨鸟','B'),('鸟','B'),('裂空','M' if 'M' in r['codes'] else 'P' if 'P' in r['codes'] else 'L' if 'L' in r['codes'] else 'F'),
           ('猎豹','Q'),('超级1号','U'),('火烈鸟','Z'),('游隼','E'),('翼刃','Y')]
    matches=[(idea.index(word),-len(word),c) for word,c in order if word in idea and c in r['codes']]
    if matches:return sorted(matches)[0][2]
    return r['codes'][0]


def shot_camera(s,r,specs):
    idea=s['idea'];code=target_of(idea,r,specs);sp=specs[code];p=r['poses'][code];h=sp['height']
    micro=any(t in idea for t in ('微距','特写','插入','指示灯','炮口','脚踝','螺丝'))
    wide=any(t in idea for t in ('宽镜','远景','广角','后拉','全身','中远景','高位','斜俯','两机','三机'))
    close=any(t in idea for t in ('近景','目镜','眼睛','眼神'))
    pov=any(t in idea for t in ('FPV','视点','视线镜'))
    fov=18 if micro else 84 if wide else 29 if close else 63 if pov else 47
    scale=max(h,.35)
    d=max(.5,scale*(1.8 if wide else 1.25 if micro else 1.5 if close else 1.6))
    if r['space']=='class':d=min(d,4.5)
    face=facing(code,r)
    # Front-quarter views preserve readable identity without staring into lens.
    az=(face+45)%360
    tx,ty=p['x'],p['y'];tz=p['z']+h*(.84 if close or micro else .52)
    camz=tz
    if any(t in idea for t in ('低位','贴草','贴地')):camz=max(.08,p['z']+h*.12)
    if any(t in idea for t in ('高位','斜俯','俯')):camz=p['z']+h*1.9
    cx,cy=tx+d*math.sin(math.radians(az)),ty+d*math.cos(math.radians(az))
    heading=(az+180)%360
    tilt=math.degrees(math.atan2(tz-camz,d))
    vertical='平视' if abs(tilt)<1 else f'{"仰拍" if tilt>0 else "俯拍"}约{abs(tilt):.1f}°'
    move=0;kind='固定机位、固定FOV'
    if any(t in idea for t in ('跟','伴飞','FPV','扫过','横移','掠过')):
        move=max(.16,scale*(1.25 if r['scene']>=2 else .4))
        kind=f'沿本镜动作轨迹横向跟拍约{move:.2f}m，前景产生可见视差'
    elif any(t in idea for t in ('推','逼近')):
        move=max(.08,scale*.22);kind=f'固定FOV物理推进约{move:.2f}m，前半程迅速接近后制动'
    elif '后拉' in idea:
        move=max(.2,scale*.8);kind=f'固定FOV物理后拉约{move:.2f}m'
    ex,ey=cx,cy
    if '推进' in kind:
        ex=cx-move*math.sin(math.radians(az));ey=cy-move*math.cos(math.radians(az))
    elif '后拉' in kind:
        ex=cx+move*math.sin(math.radians(az));ey=cy+move*math.cos(math.radians(az))
    elif move:
        # Camera and target move together along the authored tracking shot.
        ex=cx+move;ey=cy
    size='ECU' if micro else 'WS' if wide else 'CU' if close else 'MS'
    name=sp['name'];focus=(name+'的机头/目镜与动作接触点') if sp['robot'] else (name+'的眼神与手部动作')
    lens=f'{size}，FOV {fov}°，{vertical}；镜头高度{camz:.3f}m；焦点锁定{focus}。'
    pose_lines='；'.join(f'{specs[c]["name"]}：{loc(q["x"],q["y"])}，面朝{direction(facing(c,r))}，离地{q["z"]}m' for c,q in r['poses'].items())
    lens+='\n本镜人物：'+pose_lines+'。'
    lens+=f'\n机位坐标：{loc(cx,cy)}，高{camz:.3f}m，镜头朝{direction(heading)}。'
    lens+=f'\n终点机位：{loc(ex,ey)}，高{camz:.3f}m，镜头朝{direction(heading)}。'
    if move and '跟拍' in kind:
        lens+=f'\n终点人物：{name}：{loc(tx+move,ty)}，面朝{direction(face)}，离地{p["z"]}m。'
    camera=f'起始构图：{idea}；{s["start"]:.1f}–{max(s["start"]+.2,s["end"]-.3):.1f}秒，{kind}；结束构图收在该镜指定的表情、接触或位置结果，{s["end"]-.3:.1f}–{s["end"]:.1f}秒收稳；焦点跟随{focus}。'
    return lens,camera


def compile_one(r,total,specs,assets,dialogues,voices):
    from cinematography import shot_context
    initial=shot_context(r,1)
    dur=r['seconds'];codes=r['codes'];space=r['space'];refs=[];images=[]
    def bind(i,name=None):
        a=assets[str(i)];name=name or a['name']
        if name not in [x['name'] for x in images]:images.append({'name':name,'path':a['path']})
        return '{{asset:'+name+'}}'
    for c in codes:
        sp=specs[c];a=bind(sp['asset'],sp['name']+'（'+sp['state_id'].split('::')[1]+'）')
        refs.append(f'{a}：{sp["description"]}。状态ID={sp["state_id"]}；'+
                    (f'临时制作尺度约{sp["height"]}m。' if c in ('D','X','T','C','J','U','E','Z') else f'用户确认本形态尺度约{sp["height"]}m。'))
    scene_i=18 if space=='class' else 25 if space=='cockpit' else 10
    if len(images)<9:refs.append(bind(scene_i,'场景参考')+'：仅锁定本镜实际空间的建筑、配色和材质；只取需要的视角。')
    if 'cockpit' in space and space!='cockpit' and len(images)<9:
        refs.append(bind(25,'驾驶空间参考')+'：仅用于驾驶空间镜头，外部球场不进入同一内景层。')
    needed=[]
    n=r['source_start']
    if 17<=n<=21 or 60<=n<=73 or 128<=n<=142 or 197<=n<=232:needed.append((12,'小智游隼遥控器'))
    if 79<=n<=110:needed.extend([(16,'阿呜超级1号遥控器'),(14,'大彪火烈鸟遥控器'),(12,'小智游隼遥控器')])
    if n in (68,111):needed.append((31,'阿呜红色书包'))
    if n>=233:needed.extend([(32,'净化晶石'),(33,'阿呜变身手环')])
    if 192<=n<=232 and 'M' in codes:needed.append((23,'裂空弓形武器'))
    for i,name in needed:
        if len(images)>=9:break
        refs.append(bind(i,name)+'：仅取道具造型，所有者和当前位置以本段动作定义。')
    if space=='class':background='白天科学教室，北侧讲台、长桌堆有无人机零件，东侧窗户照入日光。'
    elif space=='fantasy':background='阿呜的领奖幻想，聚光灯照着学校领奖台，台下有佳欣与鼓掌老师，只有幻想中的人物。'
    elif space=='roof':background='白天学校教学楼顶的大型承重屋面，南向可俯看无人机赛足球场；屋面留出20m机甲站立空间。'
    elif space=='cockpit':background='独立能量驾驶空间，红银环形结构与青色能量窗口，红金英雄与外部机甲动作同步，摄影机只拍内景。'
    elif space=='memory':background='白光触发的记忆片段，与现实球场以明确切镜分开；回忆中的英雄只以各自参考形象出现。'
    else:background='白天学校无人机障碍赛足球场，北为教学楼，南侧起点，北侧球门与风铃；绿草、红跑道、彩色穿越环保持固定几何。'
    layout='空间坐标：原点=本镜表演区域中心，北=教学楼方向；'+'；'.join(f'{specs[c]["name"]}：{loc(p["x"],p["y"])}，面朝{direction(facing(c,initial))}，离地{p["z"]}m' for c,p in initial['poses'].items())+'。后续镜头以逐CUT空间与位置为准，转场人物不提前出现在首帧。'
    layout+='\n场地边界：开阔。' if space!='class' else '\n场地边界：西7m至东7m，南7m至北7m。'
    layout+='\n三套遥控器分别归阿呜、大彪、小智；紫光源仅在小智的游隼遥控器中。超级1号是普通无人机，裂空是独立伙伴。'
    if r['id'] in (4,8):layout+='\n同学在长桌后方被前景零件遮挡，本段同学不入画。'
    first='第一帧：'+ '；'.join(f'{specs[c]["name"]}位于{loc(p["x"],p["y"])}，支撑面离地{p["z"]}m，面朝{direction(facing(c,r))}，'+
                             ('固定机甲面甲与青色/紫色目镜，四肢或机翼按该形态参考展开' if specs[c]['robot'] else '人物服装、身体或普通无人机结构依当前参考素材') for c,p in initial['poses'].items())+'。'
    first+='本段从已列初始姿态进入以下具体动作：'+r['action']
    later={c:p for c,p in r['poses'].items() if c not in initial['poses']}
    if later:
        entries='；'.join(f'{specs[c]["name"]}：{loc(p["x"],p["y"])}，面朝{direction(facing(c,r))}，离地{p["z"]}m' for c,p in later.items())
        head,tail=layout.split('。',1)
        layout=head+'；后续独立摄影空间（转场后才出现）；'+entries+'。'+tail
        first+='\n后续出场调度登记（不是现实首帧的同框人物）：'+entries+'。'
    timing=[];lenses=[];cameras=[];actions=[]
    for k,s in enumerate(r['shots'],1):
        timing.append(f'{s["start"]:.1f}s–{s["end"]:.1f}s — CUT {k}：{s["idea"]}。')
        if k<len(r['shots']):timing.append(f'{s["end"]:.1f}s HARD CUT')
        lens,cam,shotctx=realize(s,r,specs,k,loc,facing,target_of)
        if k>1:
            from cinematography import shot_context
            previous=shot_context(r,k-1)
            if previous['space']!=shotctx['space']:
                cam+='转场：切入'+shotctx['space_note'].split('，')[0]+'，本镜按新摄影空间建立独立轴线。'
        lenses.append(f'CUT {k}：'+lens);cameras.append(f'CUT {k}：'+cam)
        actions.append(f'{s["start"]:.1f}–{s["end"]:.1f}秒：{s["idea"]}；动作因果按本段演出顺序完成。')
    sound=[]
    speakers=[]
    for d in dialogues:
        for spk in d['speaker'].split('/'):
            name=re.sub(r'（.*?）','',spk)
            vname='阿呜' if name=='狮牙超人' else name
            if vname not in speakers:
                sound.append('角色声线 '+name+'：'+voices.get(vname,'普通话，清晰自然，与本角色既定身份一致')+'。');speakers.append(vname)
    slow=any(t in r['action'] for t in ('低声','喃喃','压低声音'))
    cps=2.85 if slow else 3.5
    lengths=[max(.65,d['chars']/cps) for d in dialogues]
    need=sum(lengths)+.3*max(0,len(lengths)-1)
    if need>dur-.35:
        cps=3.0 if slow else 3.9;lengths=[max(.65,d['chars']/cps) for d in dialogues]
        need=sum(lengths)+.3*max(0,len(lengths)-1)
    if need>dur-.1:raise RuntimeError(f'Dialogue too long {r["id"]}: {need}/{dur}')
    t=max(.05,min(.7,(dur-need)/2))
    starts=SPEECH_STARTS.get(r['id'],[])
    for idx,(d,length) in enumerate(zip(dialogues,lengths)):
        if idx<len(starts):t=starts[idx]
        end=t+length
        if end>dur-.05:
            length=d['chars']/(3.0 if slow else 3.9);end=t+length
        if end>dur:raise RuntimeError(f'Timed dialogue exceeds segment {r["id"]}: {end}')
        robot=d['speaker'].startswith(('裂空','游隼晶兽','翼刃','模糊声音')) or ('H' in codes and d['speaker'] in ('阿呜','狮牙超人'))
        if d['speaker'] in ('猎豹超人','角犀超人','巨猩超人','灵狐超人'):robot=True
        if r['id']==78 and d['speaker']=='阿呜':robot=False
        delivery='固定面甲、无嘴部运动、肢体对应语意' if robot else '清楚自然、活泼表演、口型与原句同步'
        if slow:delivery+='，低声自然说完原句'
        if r['id']==80:delivery='低声喃喃，困惑失落，口型自然缓和'
        if '/' in d['speaker']:delivery='三人同声倒数，各自声音身份可辨，人类口型同步'
        sound.append(f'{t:.2f}–{end:.2f}秒，{d["speaker"]}（{delivery}）：「{d["spoken"]}」')
        t=end+.3
    sound.append('环境声为本镜实际空间的风、教室细声或能量低鸣；接触镜的触碰、撞击、落地与能量释放音效在该镜接触瞬间同步，留出对白清晰度。')
    sound.append(MUSIC_LOCK)
    blocks=[('场景背景',background+'当下事件：'+r['action']),('当前参考素材','\n'.join(refs)+'\n参考图只锁定对应身份、形态、材质与场景；不复制多视图底板、文字、黑背景或重复人物。'),
            ('场地布局',layout),('首帧／场面调度',first),('镜头模式','\n'.join(timing)),('光学与景别','\n'.join(lenses)),('摄影机','\n'.join(cameras)),
            ('动作',r['action']+'\n'+'\n'.join(actions)+'\n结束帧：'+r['action'].split('；')[-1]+'动作完成后身体和关键道具收稳。'),
            ('表演',r['action']+'\n文戏由明确的眼神、重心、手势与对手反应传递，不以匀速移动替代演出。机甲全程固定面甲，没有嘴唇和可开合嘴部；只以目镜、肩翼、手臂、机头倾斜和身体动作表达声音。人类未戴头盔时按原句做自然口型。'),
            ('物理效果','每次触碰先有接近和接触，再有受力方向及结果；脚掌、手掌或机翼接触点可辨，装甲受冲击出现延迟颤动。飞行有推进方向、惯性和制动；碎屑按重力落下。特效亮度不遮挡接触和受击结果。'),
            ('灯光','自然日光从东南上方照入，教室用东窗柔光；驾驶空间由青色窗口与红色结构辅光照亮；记忆白光保留人物轮廓。每个镜头只用其实际空间光源。'),
            ('声音','\n'.join(sound)),('风格','高端3D儿童机甲动画电影质感，活泼夸张而动作可读；PBR装甲喷漆与裸露金属区分、清楚机械关节、稳定参考身份；人类皮肤柔和SSS。特效保留表演和动作接触的可见性。'),
            ('输出设置',f'720P，16:9，24fps，总时长{dur}秒；除本镜明确指定的短慢动作外按实时动作速度；普通话对白与动作音效同步。'),
            ('正向锁定','每个实体采用当前参考素材中的唯一身份和当前形态；原句对白不增删；机甲固定面甲、不张嘴；拍摄实际空间清楚，内外景分镜表达。'),
            ('硬性排除','无水印；无非剧情字幕；无额外角色或重复分身；无额外肢体；机甲不生成嘴唇或张嘴动画。')]
    blocks=[(h,b.replace('再次','第二次') if h in ('场景背景','首帧／场面调度') else b) for h,b in blocks]
    text=f'生成规格\n片段 {r["id"]:02d}/{total:02d}；{len(r["shots"])} 个镜头；总时长 {dur} 秒；16:9。\n\n'+'\n\n'.join(h+'\n'+b for h,b in blocks)+'\n'
    return text,images


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows=P.rj(DIR/'AUTHORED_PLAN.json');specs=P.rj(EP/'config/specs.json');assets=P.rj(EP/'assets/ASSET_LINEAGE.json');voices=P.rj(EP/'config/voice_profiles.json')['voices']
    dialogue=P.baseline('EP12')['dialogue'];prompts=[];mapping={}
    versions=[int(p.name.split('_v')[-1]) for p in DIR.glob('prompts_v*') if p.name.split('_v')[-1].isdigit()]
    dest=DIR/f'prompts_v{max(versions,default=0)+1}';dest.mkdir(exist_ok=False)
    if (DIR/'qc/HARD_QC_REPORT.json').exists():
        save(DIR/'qc'/f'HARD_QC_REPORT.before_{dest.name}.json',P.rj(DIR/'qc/HARD_QC_REPORT.json'))
    for r in rows:
        dd=[d for d in dialogue if d['id'] in r['dialogue_ids']]
        text,images=compile_one(r,len(rows),specs,assets,dd,voices)
        f=dest/f'S{r["id"]:03d}.txt';f.write_text(text,encoding='utf-8')
        mapping[f'S{r["id"]:03d}']=images
        prompts.append({'segment_id':r['id'],'dialogue_ids':r['dialogue_ids'],'characters':[specs[c]['state_id'] for c in r['codes']],
                        'prompt_file':str(f.relative_to(DIR)),'self_check':'依据逐镜导演方案编译固定资产和几何数值；待硬QC和独立导演审阅；不宣称成片效果已验证'})
    save(DIR/'assets.json',mapping);stage('07',{'prompts':prompts})
    P.run_qc(RUN);q=P.rj(DIR/'qc/HARD_QC_REPORT.json')
    print(json.dumps({k:q[k] for k in ('all_pass','segments_planned','segments_pass','episode_errors')},ensure_ascii=False))


if __name__=='__main__':main()
