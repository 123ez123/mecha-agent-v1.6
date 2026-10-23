"""Per-shot space selection and geometric realization of the EP12 shot plan."""
import copy,math,re
from shot_geometry import stage_motion,target,CARDS,camera_path


def bearing(x,y):
    a=math.degrees(math.atan2(x,y))%360
    if a<90:return f'北偏东{a:.3f}°'
    if a<180:return f'南偏东{180-a:.3f}°'
    if a<270:return f'南偏西{a-180:.3f}°'
    return f'北偏西{360-a:.3f}°'


def shot_context(r,k):
    q=copy.deepcopy(r);n=r['id'];space=r['space'];codes=r['codes'][:]
    # Explicit locations for mixed shots, rather than all entities in one layer.
    maps={13:{1:('class',['A']),2:('fantasy',['A']),3:('fantasy',['J','T','A'])},
          39:{1:('roof',['Y']),2:('roof',['Y']),3:('field',['X','D','A']),4:('field',['X','D','A'])},
          51:{1:('field',['H','D','X']),2:('memory',['Q']),3:('memory',['Q'])},
          58:{1:('cockpit',['H']),2:('field',['M','B']),3:('field',['M','B']),4:('field',['B','M']),5:('cockpit',['H'])},
          59:{1:('split_cockpit_field',['H','M']),2:('field',['M','B']),3:('field',['B','M']),4:('field',['B','M']),5:('field',['M','B'])},
          60:{1:('cockpit',['H']),2:('field',['M']),3:('field',['M'])},
          61:{1:('field',['M']),2:('field',['M']),3:('cockpit',['H']),4:('field',['M'])},
          62:{1:('field',['B','M']),2:('field',['B','M']),3:('cockpit',['H']),4:('field',['M','B'])},
          63:{1:('split_cockpit_field',['H','M']),2:('field',['B','M']),3:('field',['B','M']),4:('field',['B','M']),5:('field',['B','M'])},
          65:{1:('cockpit',['H']),2:('field',['B']),3:('cockpit',['H'])},
          71:{1:('cockpit',['H']),2:('field',['M']),3:('field',['M']),4:('cockpit',['H'])},
          72:{1:('cockpit',['H']),2:('field',['M']),3:('field',['B','M']),4:('field',['M','B'])},
          76:{1:('field',['B','M']),2:('field',['B','M']),3:('cockpit',['H']),4:('field',['M','B'])},
          79:{1:('field',['A','L']),2:('field',['A','L']),3:('memory',['R','G','Q','V']),4:('memory',['Q','R','G','V']),5:('memory',['R','G','Q','V'])}}
    if n in maps and k in maps[n]:space,codes=maps[n][k]
    if space=='transform':space='field'
    if n==11:codes=[c for c in codes if c!=('L' if k<3 else 'F')]
    if n==17:codes=[c for c in codes if c!=('F' if k==1 else 'L')]
    if n==46:codes=['A'] if k==1 else ['H']
    if n==47:codes=['F'] if k==1 else ['P','B']
    if n==56:codes=['H','P','B'] if k==1 else ['P','B'] if k==2 else ['H'] if k==3 else ['M','B']
    if n==78:codes=['M','H'] if k==1 else ['A','L']
    q['space']=space;q['codes']=codes;q['poses']={c:copy.deepcopy(r['poses'][c]) for c in codes}
    if space=='class' and n==13:q['poses']['A']={'x':0,'y':0,'z':0}
    if space=='cockpit' or space=='split_cockpit_field':
        q['poses']['H']={'x':0,'y':0,'z':0}
    if n==51 and k==1:q['poses']['H']={'x':-35,'y':-40,'z':0}
    if 48<=n<=52:
        hero=q['poses'].get('H')
        if hero:
            for code,dx in [('D',-1.2),('X',1.2)]:
                if code in q['poses']:q['poses'][code]={'x':hero['x']+dx,'y':hero['y']+2,'z':9}
    if space=='fantasy':
        pp={'A':{'x':0,'y':0,'z':1},'J':{'x':-2,'y':-4,'z':0},'T':{'x':2,'y':0,'z':0}}
        q['poses']={c:pp[c] for c in codes}
    q['space_note']={'class':'现实科学教室','fantasy':'聚光灯领奖幻想','roof':'教学楼顶',
        'field':'现实足球场','cockpit':'独立能量驾驶空间，镜头只拍内景',
        'memory':'白光中的记忆空间',
        'split_cockpit_field':'明确上下分屏，上半为独立驾驶空间、下半为外部机甲；两半各自透视'}[space]
    stage_motion(q,n,k)
    return q


def clip_cell(anchor,point,poses):
    # Keep all shot cameras within the same arrangement cell of role axes.
    pts=list(poses.values());t=1.0
    for i,a in enumerate(pts):
        for b in pts[i+1:]:
            dx,dy=b['x']-a['x'],b['y']-a['y']
            if dx*dx+dy*dy<.09:continue
            v0=dx*(anchor[1]-a['y'])-dy*(anchor[0]-a['x'])
            v1=dx*(point[1]-a['y'])-dy*(point[0]-a['x'])
            if v0*v1<0:t=min(t,.97*abs(v0)/(abs(v0)+abs(v1)))
    return (anchor[0]+t*(point[0]-anchor[0]),anchor[1]+t*(point[1]-anchor[1]))


def realize(s,r,specs,k,loc,facing,target_of):
    q=shot_context(r,k);idea=s['idea'];card=target(q,r,k,specs)
    code=next(iter(q['codes']))
    sp=specs[code];p=q['poses'][code];h=sp['height'];space=q['space'];name=sp['name']
    # Identity resolves before place, preventing ground Awu from replacing a memory hero.
    tx,ty,tz=card['point'];p={'x':tx,'y':ty,'z':0}
    micro=any(t in idea for t in ('微距','特写','插入','指示灯','螺丝'))
    wide=any(t in idea for t in ('宽镜','远景','广角','后拉','全身','中远景','高位','斜俯','两机','三机','分屏'))
    close=any(t in idea for t in ('近景','目镜','眼睛','眼神'))
    part='脚踝与地面接触' if '脚踝' in idea else '手掌与接触点' if '手掌' in idea else '机头/目镜' if sp['robot'] else '眼睛'
    if space=='class':anchor=(6,2)
    elif space=='fantasy':anchor=(6,-7)
    elif space=='cockpit' or space=='split_cockpit_field':anchor=(0,-65)
    elif space=='roof':anchor=(30,-45)
    elif space=='memory':anchor=(-5,-95)
    elif r['scene']<3:anchor=(15,-15)
    elif 125<=r['source_start']<=150:anchor=(20,-15)
    else:anchor=(0,-65)
    # Authored movements remain distinct. Geometry only clips paths to a valid axis cell.
    # Move toward this explicit target while staying on the established side of every axis.
    distance=math.hypot(tx-anchor[0],ty-anchor[1])
    desired=max(.5,card['width']*.9)
    fraction=max(0,1-desired/max(distance,.01))
    cx,cy=clip_cell(anchor,(anchor[0]+fraction*(tx-anchor[0]),anchor[1]+fraction*(ty-anchor[1])),q['poses'])
    if space!='class':cx,cy=anchor
    # Keep the lens outside the actual occupied body volume, including tiny prop inserts.
    original_anchor=anchor
    for _ in range(50):
        if all(math.hypot(cx-v['x'],cy-v['y'])>specs[c]['height']*.17+.08 for c,v in q['poses'].items()):break
        cx=original_anchor[0]+.9*(cx-original_anchor[0]);cy=original_anchor[1]+.9*(cy-original_anchor[1])
    anchor=(cx,cy)
    if card['source']:
        cx,cy,_=card['source'];anchor=(cx,cy)
    move=0.0;mx,my=0.0,0.0;kind='固定机位、固定FOV'
    if any(t in idea for t in ('跟','伴飞','FPV','扫过','横移','掠过')):
        move=min(8,max(.12,card['width']*.3))
        mx=move;kind=f'沿本镜已述路径横向跟拍约{move:.2f}m，前景产生视差'
    elif any(t in idea for t in ('推','逼近')):
        move=min(card['width']*.25,math.hypot(tx-cx,ty-cy)*.2)
        d=math.hypot(p['x']-cx,p['y']-cy);mx=move*(p['x']-cx)/d;my=move*(p['y']-cy)/d
        kind=f'固定FOV物理推进约{move:.2f}m，前段加速后制动'
    elif '后拉' in idea:
        move=max(.2,card['width']*.35);d=math.hypot(p['x']-cx,p['y']-cy);mx=-move*(p['x']-cx)/d;my=-move*(p['y']-cy)/d
        kind=f'固定FOV物理后拉约{move:.2f}m'
    ex,ey=clip_cell(anchor,(cx+mx,cy+my),q['poses'])
    if space=='class':ex=max(-6.8,min(6.8,ex));ey=max(-6.8,min(6.8,ey))
    move=math.hypot(ex-cx,ey-cy)
    if move and '跟拍' in kind:kind=f'沿本镜已述路径横向跟拍约{move:.2f}m，焦点平滑追随动作'
    d=math.hypot(p['x']-cx,p['y']-cy)
    worldwidth=card['width']
    # Width is selected to cover vertical extent too (16:9), including child/mini pairs.
    fov=max(.05,min(107,math.degrees(2*math.atan(worldwidth/(2*max(d,.1))))))
    camz=tz
    if any(t in idea for t in ('低位','贴草','贴地')):camz=max(.08,tz*.25)
    if any(t in idea for t in ('高位','斜俯','俯')):camz=tz+worldwidth*.35
    if card['source']:camz=card['source'][2]
    endz=camz;endtx,endty,endtz=tx,ty,tz
    path=camera_path(q,r['id'],k)
    if path:
        (cx,cy,camz),(ex,ey,endz),(tx,ty,tz),(endtx,endty,endtz),fov,kind=path
        d=math.hypot(tx-cx,ty-cy)
        worldwidth=2*d*math.tan(math.radians(fov/2))
    split=space=='split_cockpit_field'
    if split:
        cx,cy,camz=0,-65,10;ex,ey,endz=cx,cy,camz
        tx,ty,tz=0,0,10;endtx,endty,endtz=tx,ty,tz;d=65;fov=70
    tilt=math.degrees(math.atan2(tz-camz,d));vert='平视' if abs(tilt)<.1 else f'{"仰拍" if tilt>0 else "俯拍"}约{abs(tilt):.2f}°'
    size='ECU' if micro else 'WS' if wide else 'CU' if close else 'MS'
    focus=card['focus']
    if path:focus='本镜指定运动路径上的动作目标，起止见下列坐标'
    if split:focus='上半独立能量驾驶空间中的红金英雄持弓动作'
    lens=f'{size}，FOV {fov:.3f}°，{vert}；镜头高度{camz:.3f}m，焦点锁定{focus}。\n本镜摄影空间：{q["space_note"]}。'
    lens+=f'\n明确拍摄目标：{loc(tx,ty)}，离地{tz:.3f}m；目标平面横向画幅约{worldwidth:.3f}m。人物位置表是本镜动作锚点，飞行和接触按本镜起止行动推进，不是全段静止。'
    # Supply each form's unambiguous name so the existing per-cut form tracker can operate.
    lens+='\n本镜人物：'+'；'.join(f'{specs[c]["name"]}：{loc(v["x"],v["y"])}，面朝{bearing(math.sin(math.radians(facing(c,q))),math.cos(math.radians(facing(c,q))))}，离地{v["z"]}m' for c,v in q['poses'].items())+'。'
    lens+=f'\n机位坐标：{loc(cx,cy)}，高{camz:.3f}m，镜头朝{bearing(tx-cx,ty-cy)}。'
    lens+=f'\n终点机位：{loc(ex,ey)}，高{endz:.3f}m，镜头朝{bearing(endtx-ex,endty-ey)}。'
    if path:
        lens+=f'\n本镜路径：{kind}；镜头焦点从{loc(tx,ty)}高{tz}m连续移至{loc(endtx,endty)}高{endtz}m。终点俯仰{math.degrees(math.atan2(endtz-endz,math.hypot(endtx-ex,endty-ey))):.2f}度。'
    if split:
        mp=q['poses']['M'];dd=math.hypot(mp['x'],mp['y']+65)
        lens+=f'\n独立分屏摄影：上下各占16:4.5的半幅，各自渲染后合屏。上屏相机(0,-65,10)m，目标(0,0,10)m，水平FOV70°，平视，驾驶空间英雄居中；下屏相机(0,-65,{mp["z"]+10})m，目标({mp["x"]},{mp["y"]},{mp["z"]+10})m，水平FOV70°，朝{bearing(mp["x"],mp["y"]+65)}，平视，外部裂空居中；下屏距离{dd:.2f}m。每半幅垂直视野均覆盖20m主体，不共享透视或背景。'
    if 48<=r['id']<=52 and 'D' in q['codes']:
        lens+='\n承托：大彪、小智各在狮牙超人一只掌心中，身体离地约9m，两掌护住儿童躯干，无独立地面分身。'
        if r['id']==52 and k==3:lens+='本镜承托高度由9m降至0.3m，结束后两名儿童躯干落草、支撑面离地0m，双掌退出；此后儿童留在安全草坡。'
    start=s['start'];end=s['end'];stop=max(start+.1,end-.25)
    camera=f'起始构图：{idea}。本镜实际摄影空间为{q["space_note"]}，屏幕方向由本镜坐标及焦点确定，摄影轴线按本镜主体动作方向；{start:.1f}–{stop:.2f}秒，{kind}；{stop:.2f}–{end:.1f}秒结束构图：{idea.split("，")[-1]}，动作在该结果处收稳。'
    if path:camera+='本镜为按明确起止机位完成的连续运动；'+kind+'。'
    resets={(13,2):'领奖幻想中阿呜居中挥手，现实课桌退出画面',
            (39,3):'镜头从楼顶切到球场，黑红手柄在画面中央窜起电光',
            (51,2):'白光记忆中猎豹超人居中伸手，现实球场被白光吞没',
            (31,3):'碰撞接触插入建立局部新轴线，游隼与火烈鸟翼尖相撞点在画面中央，两个机身从两侧接近后旋转分开',
            (31,5):'切回地面儿童反应建立地面轴线，阿呜在画面右，大彪在画面中央，小智在画面左',
            (36,3):'翼尖碰撞插入结束后横跟裂空飞向游隼；两机翼根接触点在画面中央，先接触后游隼翻滚坠下',
            (36,4):'裂空在画面右从球门前掠过，火烈鸟在画面左坠向草地，以运动路径建立球门方向',
            (36,5):'切到正对风铃的接触镜，裂空翼尖在画面中央触碰风铃，赛道与下坠飞机离开画框',
            (58,4):'磁电断裂后切到巨鸟反冲，游隼晶兽在画面中央仰身，裂空不在此近景画框'}
    if (r['id'],k) in resets:camera+='有意越轴：'+resets[(r['id'],k)]+'。'
    view_resets={
      (5,3):'迷你飞机所见桌面作品在画面中央，前景翼缘在下沿，阿呜不在这个前向视野',
      (5,4):'回到客观近景，迷你裂空机头在画面中央昂起',
      (15,2):'迷你裂空所见无人机作品排在画面中央，前景肩翼在下角',
      (15,3):'回到客观机甲姿势镜，迷你裂空在画面中央自信挺胸',
      (25,2):'儿童视点看赛道，环心在画面中央，教学楼在远后方',
      (25,3):'地面三人同框，大彪在画面中央指终点，阿呜和小智分居两侧',
      (26,4):'前进FPV中圆环中心在画面中央，橙白机尾在下沿，地面儿童不在画内',
      (27,3):'追逐FPV中火烈鸟机尾与前方环心在画面中央，环边向四边扩大',
      (27,4):'地面反应镜阿呜在画面右、小智在画面左，两人抬头追踪无人机',
      (30,4):'超级1号机头视野里圆环下缘在画面中央，镜头随机头下压',
      (32,2):'拉升FPV的高环在画面中央，上升时环边从四周掠过',
      (32,3):'终点北侧迎拍，风铃在画面上方前景，迎面飞来的超级1号在画面中央下方',
      (43,4):'阿呜所见巨鸟在画面中央上方，近草地的紫灯在下沿，三名儿童不在此视野',
      (52,3):'儿童承托镜以双掌在画面中央重新建立草坡方向，镜头随掌下降，地面进入下半画面',
      (65,2):'机甲主观视点沿紫线俯摇，巨鸟由画面中央退出上沿，黑红遥控器最终居中',
      (65,3):'切回驾驶空间，英雄在画面中央抬手指向窗口'}
    if (r['id'],k) in view_resets:camera+='有意越轴：'+view_resets[(r['id'],k)]+'。'
    return lens,camera,q


# Spoken beats are scheduled against the authored actions, not a global 0.7s start.
SPEECH_STARTS={1:[2.2],2:[.3],4:[.25,3.8,8.6],5:[3.1],7:[.15,7.1],8:[4.6],9:[3.1],10:[3.1],11:[5.1],12:[.2,5.15],14:[2.1,12.0],15:[.4],16:[1.0],17:[4.1],18:[2.1],19:[2.2],20:[3.1],21:[3.1],22:[.3,1.8,5.2],23:[2.1],25:[.3,12.1],26:[.1],27:[7.1],28:[.2,8.2],29:[.4],30:[.2,2.4],31:[.2,2.6],32:[.3],33:[2.1],34:[.4,5.3],35:[2.1,10.1],36:[3.2],37:[.4],38:[.3],39:[.2],40:[.2,7.2],41:[3.1],43:[.2,5.6,9.2],44:[.2,2.7],45:[3.1,6.5],49:[.2,4.3],50:[.2,3.1],51:[3.1],52:[3.2],54:[.4,8.1],55:[6.1,8.3],57:[3.1],58:[.2,8.1],59:[3.1],60:[.2,3.2],61:[5.1],62:[6.1,8.0],63:[.2],64:[.2,5.2],66:[.4],67:[.4],68:[.4],69:[3.1],70:[6.4],71:[.2,8.1],72:[.2,4.2],73:[3.1],74:[6.1],76:[.3,5.1],78:[6.2],80:[4.1],81:[2.1]}
