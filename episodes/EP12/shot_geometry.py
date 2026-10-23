"""Explicit EP12 shot cards: no automatic first-name/face fallback."""
from pathlib import Path
import math

CARDS={}
for line in Path(__file__).with_name('shot_targets.txt').read_text(encoding='utf-8').splitlines():
    if line and not line.startswith('#'):
        key,words=line.split('|');CARDS[int(key)]=words.split()


def place(q,code,x,y,z):
    if code in q['poses']:q['poses'][code]={'x':x,'y':y,'z':z}


def stage_motion(q,n,k):
    """Real contact staging in world metres; positions are this CUT's action anchor."""
    if n==7:
        place(q,'F',-1.4,.6,.84);place(q,'Z',-1.6,.6,.9)
    if n==8:place(q,'F',1.4,.6,.85)
    if n==10 and k==3:place(q,'F',.2,.3,1.7)
    if n==22 and k==2:place(q,'F',.1,.15,.85)
    if n==28 and k in (2,3):place(q,'D',5.1,-25,0)
    if n in (26,27,29,30,31,32):
        for c in ('U','E','Z'):
            if c in q['poses']:q['poses'][c]['z']=0 if n==26 and k<=3 else 2
    if n==26 and k==4:place(q,'U',-6,-4,2)
    if n==27 and k==3:place(q,'Z',0,10,2)
    if n==30 and k==4:place(q,'U',-6,0,1.8)
    if n==32 and k==2:place(q,'U',-6,16,2.2)
    if n==32 and k==3:place(q,'U',-6,35,3)
    if n==31 and k in (3,4):
        place(q,'E',3,-5,1.7);place(q,'Z',3.3,-5,1.7)
    if n==33 and k in (1,2):place(q,'D',-5.3,-25,0)
    if n==36:
        if k==1:place(q,'F',0,-14,1.4);place(q,'Z',0,-12,1.4)
        if k==2:place(q,'F',0,-12.25,1.4);place(q,'Z',0,-12,1.4)
        if k==3:place(q,'F',5.7,-12,1.4);place(q,'E',6,-12,1.4)
        if k==4:place(q,'F',3,0,2.2);place(q,'Z',0,-10,.35)
        if k==5:place(q,'F',0,49.9,2.4)
    if n==37:place(q,'F',0,50,2.4)
    if n==37 and k==2:place(q,'F',-1,49,2.4)
    if n==41:place(q,'E',6,-12,.1 if k==1 else 1 if k==2 else 2)
    if n==44:
        if k>=2:place(q,'A',-.6,-25,0)
        if k>=5:place(q,'D',5.3,-25,0)
    if n>=75 and 'M' in q['poses']:place(q,'M',6,-20,0)
    if n>=78:
        place(q,'A',6,-22,0);place(q,'L',6.6,-22,0)


def target(q,r,k,specs):
    n=r['id'];token=CARDS[n][k-1];poses=q['poses'];space=q['space']
    def xyz(code,part='body'):
        p=poses[code];h=specs[code]['height']
        fractions={'face':.9,'full':.5,'hands':.56,'feet':.07,'wing':.55,'wrist':.6,'nozzle':.52,'bow':.58,'torso':.55,'body':.6}
        return [p['x'],p['y'],p['z']+h*fractions[part]]
    if token.startswith('$'):
        key=token[1:]
        a=poses.get('A',{'x':-6,'y':-25,'z':0});x=poses.get('X',{'x':6,'y':-25,'z':0})
        handA=(a['x'],a['y']+.25,a['z']+.85)
        handX=(x['x'],x['y']+.25,x['z']+.85)
        tableX=(1,.6,.8)
        remote=(6,-22,.06)
        objects={
          'wing':((0,.6,.78),.8,'桌面静止机翼'),
          'remoteX':(tableX if space=='class' else handX,.34,'小智手中或桌面的游隼遥控器及紫灯'),
          'drawer':((.1,.6,.72),.8,'阿呜螺丝工具至抽屉缝'),
          'deskplanes':((0,1,.85),5,'桌面普通无人机作品，不是裂空的脸'),
          'switch':((-1.3,.6,.82),.48,'裂空翼尖与火烈鸟遥控器开关接触点'),
          'paint':((1.4,.6,.82),.55,'被翼尖扫翻的颜料罐及向小智方向飞出的颜料'),
          'teacherPalm':((0,3.7,.95),.9,'老师手掌拍讲台的接触点和震起粉笔'),
          'screw':((-.3,.6,.8),.4,'最后一颗螺丝及持工具的手指'),
          'poke':((.1,.15,.85),.6,'裂空翼尖戳到阿呜腰侧的接触点'),
          'bag':((-.5,.3,.7) if space=='class' else (-6,-25,.35),.9,'红书包拉链口和探出的裂空迷你机头'),
          'course':((0,18,2.5),65,'彩色穿越环、球门及终点风铃的完整路线'),
          'remoteA':(handA,.55,'阿呜双拇指搭住橙白超级1号遥控器'),
          'threeControls':((-0.,-24.7,.85),19,'三名儿童各持自己的遥控器同时拨杆'),
          'shoulder':((5.7,-25,1.12),1.5,'大彪右掌拍小智左肩接触点及身体偏移'),
          'elbow':((-5.7,-24.8,.85),1.1,'大彪肘部撞阿呜手腕，橙白遥控器脱手'),
          'remoteDrop':((-6,-24.75,.4),1.7,'橙白遥控器从手腕高度落草的完整路径'),
          'remoteGroundA':((-6,-24.75,.06),.7,'阿呜脚边橙白遥控器'),
          'bell':((0,50,2.4),.9,'裂空翼尖与球门风铃轻碰点'),
          'roofView':((6,-25,.85),22,'俯瞰球场起点三人及黑红遥控器'),
          'energyPath':((6,-25,3),35,'楼顶发出的黑能量抵达小智手持遥控器的方向'),
          'remoteGroundX':(remote,.65,'落在草地固定位置的黑红游隼遥控器及紫电'),
          'magneticWave':((6,-12,.4),85,'游隼周围草地扩散的磁波'),
          'schoolWindow':((0,65,6),25,'教学楼无人窗口破裂与飞出的备用无人机'),
          'wrecks':((12,-8,.35),28,'草地无人机零件堆及紫电牵引路径'),
          'push':((-.3,-25,.95),1.8,'阿呜掌心推大彪肩部的接触点'),
          'bracelet':((a['x'],a['y']+.2,a['z']+1),.65,'阿呜抬起左腕的红金变身手环'),
          'windowRemote':((0,4,12),10,'驾驶空间能量窗口中黑红遥控器的实时放大画面'),
          'lightning':((0,-5,20),38,'横切裂空飞行路线的紫色闪电前缘'),
          'footRemote':((6,-21,.55),7,'裂空抬起的巨型脚掌与旁边普通手柄的大小对照'),
          'remoteHit':(remote,2,'闪电击中地面黑红手柄的接触与爆碎'),
          'crystal':((6.3,-22,.07),.6,'从手柄中滚出并净化的绿色晶石'),
          'pickup':((6.3,-22,.14),.8,'阿呜俯身右手捏住地面绿色晶石，手指接触后提起'),
          'absorb':((6,-21.8,.9),.8,'阿呜左腕手环与右手绿色晶石同框，双手抬至胸前，晶石能量流入手环')}
        pos,width,label=objects[key]
        # Source POV is an actual camera origin, not a shot-label attached to a side camera.
        source=(0,0,48) if key=='roofView' else (0,0,14) if key=='windowRemote' else None
        return {'point':pos,'width':width,'focus':label,'token':token,'source':source}
    ids,_,part=token.partition('/');part=part or 'body';codes=ids.split('+')
    missing=set(codes)-set(poses)
    if missing:raise ValueError(f'S{n:03d} CUT{k}: missing explicit targets {missing}')
    points=[xyz(c,part) for c in codes]
    pos=[sum(p[i] for p in points)/len(points) for i in range(3)]
    h=max(specs[c]['height'] for c in codes)
    width=h*({'face':.9,'full':3.4,'hands':1.5,'feet':1.8,'wing':1.0,'wrist':.8,'nozzle':.8,'bow':1.25,'torso':1.4,'body':2.3}[part])
    if len(codes)>1:
        width=max(width,max(math.dist(p,pos) for p in points)*2.5+h*1.4)
    labels={'face':'眼神或固定面甲','full':'全身与动作空间','hands':'手部动作及所持物','feet':'脚部与支撑面','wing':'机翼及接触/受击点','wrist':'腕部磁电束缚及断裂点','nozzle':'炮口或尾喷能量释放点','bow':'弓形武器及能量口','torso':'躯干能量接触点','body':'上半身表演'}
    label='、'.join(specs[c]['name'] for c in codes)+'的'+labels[part]
    if space=='memory':label=label.replace('全身与动作空间','悬空轮廓与白光中的动作空间')
    return {'point':pos,'width':max(width,.15),'focus':label,'token':token,'source':None}


def camera_path(q,n,k):
    # cam start/end; look-at start/end; horizontal FOV; concrete movement/result.
    # FPV cameras advance through the same ring as the aircraft, without a lateral-only substitute.
    paths={
      (5,3):((.2,.6,.9),(.2,.9,.9),(0,2,.85),(1,2,.85),82,'裂空迷你飞机主观视角，从机头目镜看向桌面作品，机翼边缘留在画框下沿，视线由左至右扫过'),
      (15,2):((.2,.35,.93),(.3,.5,.93),(0,2,.85),(1.5,2,.85),86,'裂空迷你人形主观视角，从目镜稍后方越过肩翼，前景肩翼只占下角，扫过桌面作品'),
      (25,2):((0,-25,1.3),(0,-24,1.3),(0,18,2.5),(0,30,2.5),72,'大彪主观视角，从眼睛高度顺手指看圆环直至球门风铃'),
      (26,3):((12,-16,.3),(12,-12,2.2),(0,-12,.2),(0,-8,2.2),80,'起飞前普通三架无人机支撑面离地0m，螺旋推进启动后同步升至2m，摄影机由0.3m升至2.2m并向前跟进，升空和起飞后的北向窜出连续完成'),
      (26,4):((-6,-5,2.2),(-6,5,2.2),(-6,1,2.2),(-6,11,2.2),88,'超级1号后方贴飞FPV，跟随无人机从南向北穿过圆环；圆环中心(-6,0,2.2)m，半径1.2m，环框先扩大扫过四边再退到身后，无人机尾部在下沿'),
      (27,3):((0,4,2.2),(0,16,2.2),(0,10,2.2),(0,22,2.2),90,'追逐FPV贴火烈鸟后方前进12m，穿过中心(0,10,2.2)m半径1.2m圆环；火烈鸟从画面中下部窜到前方，环边掠过镜头，普通无人机保持0.4m尺度'),
      (30,4):((-6,0,1.8),(-6,3,1.5),(-6,6,1.6),(-6,9,1.3),84,'超级1号主观视角，从机头看中心(-6,7,2.4)m圆环下缘；逐步压低飞行高度，环底向画面上方滑过'),
      (32,2):((-6,15,2),(-6,30,5),(-6,21,3.2),(-6,36,6.2),88,'超级1号后方FPV随尾部向前拉升，穿过中心(-6,25,4)m半径1.5m高环，镜头由2m升至5m，环边扫过后向风铃加速'),
      (32,3):((0,53,2.4),(0,52,2.4),(-6,35,3),(-2,46,2.5),72,'风铃前方迎拍，风铃在镜头上缘近前景，超级1号从赛道方向迎面接近，机位在北侧只后退1m'),
      (37,2):((1,52,2.6),(2,52,2.6),(-1,49,2.4),(1,49,2.4),70,'球门旁弧线跟拍，裂空迷你飞机从(-1,49,2.4)m转至(1,49,2.4)m；风铃(0,50,2.4)m始终在近前景轻晃'),
      (41,1):((7,-14,.3),(7,-13,.7),(6,-12,.3),(6,-12,1.2),52,'普通游隼从草地离地0.1m震颤升至支撑面1m，相机推进并从0.3m升至0.7m，仰摇追随黑红机体'),
      (41,2):((8,-14,1.2),(8,-13,2.2),(6,-12,1.2),(6,-12,2.2),55,'普通游隼支撑面由1m升至2m，相机从1.2m升至2.2m并小弧伴飞，始终对准机身；紫光只映机腹，遥控器不出现在此窄框'),
      (43,4):((-6,-25,1.26),(-6,-25,1.26),(15,5,10),(15,5,10),88,'阿呜主观视角，仰看悬空巨鸟，草地紫灯留在画面下沿，实际眼睛高度1.26m'),
      (53,1):((-10,5,22),(10,5,22),(0,5,22),(20,5,22),94,'巨大飞机裂空主观FPV，从机头迎着闪电间隙前进20m，左右两道电流(0,1,22)m与(0,9,22)m从两侧掠过，青色翼缘在下角'),
      (61,4):((-20,5,30),(-20,5,30),(6,-22,.06),(12,-8,.35),40,'英雄所见的机甲目镜主观视角，经驾驶空间观察窗传回实景；从地面遥控器沿紫电摇向零件堆'),
      (65,2):((-20,5,30),(-20,5,30),(25,15,22),(6,-22,.06),48,'英雄所见的机甲目镜主观视角，先看巨鸟背部紫电，再俯摇反向追至草地遥控器，焦点从外甲转至普通手柄'),
      (67,1):((0,-1,18),(0,-1,18),(0,4,12),(0,4,12),70,'英雄主观视角，越过前景肩甲看独立驾驶空间实时能量窗；窗内放大紫线尽头遥控器，外景只作为窗口显示'),
      (69,1):((-20,5,30),(-20,5,30),(6,-22,.06),(6,-22,.06),6,'裂空主观视角，从机甲目镜长焦锁定鸟侧草地遥控器，普通手柄的紫灯清楚，目镜不出现在此视野'),
      (70,2):((-22,3,28),(-5,8,28),(25,15,24),(30,15,24),94,'裂空主观视角，贴肩FPV随机甲向目标突进，机甲从(-20,5,12)m推进至(-3,10,12)m，前景肩翼在下角，草地和电网产生高速视差'),
      (74,1):((-22,4,28),(-32,-6,28),(0,10,22),(0,5,22),96,'裂空主观视角，肩后向后看的FPV随逃跑机甲退行，机甲向西南飞10m，巨鸟追近，闪电由前方逼近镜头并从侧边掠过'),
      (52,3):((-35,-55,10),(-35,-55,1.5),(-35,-38,9),(-35,-38,.6),74,'摄影机随英雄双掌从9m降至草坡0.3m，向下摇并下降8.5m，孩子躯干接触草地后手掌向两侧退出；孩子终点分别(-36.2,-38,0)m和(-33.8,-38,0)m')}
    return paths.get((n,k))
