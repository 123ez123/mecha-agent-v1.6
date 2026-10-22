"""Concrete EP11 stage and shot decisions, version 2.

No random camera selection. Each row explicitly chooses narrative subjects,
framing and camera motion. Coordinates describe a continuous stage.
"""
import math,copy,re
from build_production import SPECS

# key: segment; value: first subject/view/motion, second subject/view/motion.
# W=wide, M=medium, C=face close-up, D=detail at the named visible action.
SHOT_DECISIONS='''
1 J W push J D fixed
2 J M track J D fixed
3 Y M pull Y C push
4 Y D fixed Y C fixed
5 J M rise J C fixed
6 J M fixed Y M fixed
7 J W track Y M fixed
8 Y C push
9 Y M slide
10 A M track A C fixed
11 A M pan A C push
12 A M arc
13 K D push A C fixed
14 A C fixed K D fixed
15 R D rise
16 R D arc
17 L D push A C fixed
18 C M track A C fixed
19 A M track
20 C M fixed K D fixed
21 J W fall P M track
22 J W pull J C fixed
23 A M shake L D fixed
24 A D fixed H W pull
25 L D fixed B W pull
26 B W track J M fixed
27 J W track
28 H W fixed K D push
29 K D track H W fixed
30 J M fixed H C fixed
31 B W track J M fixed
32 J W track B D fixed
33 K D slide
34 R D push
35 G D push G C fixed
36 J M push B M fixed
37 B W track
38 J W track H C fixed
39 H W track K D fixed
40 W W track J M fixed
41 J M fixed B C fixed
42 W W track B C fixed
43 G D fixed H M rise
44 B W arc M W fixed
45 H W track H M fixed
46 J C push M M fixed
47 J W track H M fixed
48 M W track J M fixed
49 J M slide J C fixed
50 K D fixed J M fixed
51 H M push
52 M M fixed H M fixed
53 M W fixed
54 M W track J W fixed
55 M W fall G D fixed
56 J C push
57 H M pull
58 G D fixed H M fixed
59 K D track
60 R D track J D fixed
61 G D track
62 H M push
63 J W rise J M fixed
64 J W track M W fixed
65 H M fixed M W fixed
66 J W track J D fixed
67 J M rise
68 J W rise
69 J W slide W W fixed
70 Y W slide Y M push
71 Y D fixed Y C fixed
72 A W push A M fixed
73 L D push A C fixed
74 L D fixed A C fixed
75 L D push
76 A M rise
77 A M pan A C push
'''

END_POSES='''
护栏被捏弯，棘暴双爪压着护栏，翼刃捻住暗紫晶石
棘暴右拳离开裂柱，碎石在脚边落定
翼刃抬手停在胸前，指尖晶石发暗光
翼刃目光从晶石转向城市
棘暴双爪摊开，背棘绷紧
棘暴转身朝楼缘，翼刃收住答话
棘暴已沿楼体下坠离开屋面；翼刃站在边缘，晶石收入掌甲
翼刃低头看城市，手掌收拢
翼刃下巴微抬，目光停在远楼
阿呜站在店内入口侧，拳头握在胸前
阿呜脚步停在手办货架前，目光锁住手办
阿呜收拳停在摆姿势的末态，露出得意笑
裂空双手撑背包口，阿呜僵住回头
阿呜双手压住包沿，裂空目镜露在手指间
雷犀和金刚各撑一个口袋，炎狮双脚站稳肩部
金刚头部转向肩上的炎狮，雷犀短手朝小猫挂件
炎狮挺胸，阿呜张嘴欲训斥
店员在阿呜前方停步，阿呜回头绷直肩膀
三只小机甲藏在背包，炎狮藏入口袋，阿呜手指游戏机柜
四只小机甲挤在背包内，店员从柜台取盒
棘暴双脚落稳，地砖开裂，路人向巷口奔逃
棘暴爪刃落在身侧，玻璃碎屑下落，路人离开中央战区
阿呜左腕手环露出，右臂托游戏机盒，炎狮从口袋探头
阿呜普通形态退出，狮牙超人20m形态持剑站稳；原尺寸背包与盒在门内侧，炎狮在空地
炎狮20cm形态退出，20m机械雄狮四爪着地，前爪有火
炎狮四爪着地与棘暴爪刃对抵，狮牙超人在撤离通道旁
棘暴绕过炎狮逼向狮牙超人，炎狮头部扭回
三只迷你伙伴冲出门边背包；两位路人离开巷口，黑网逼近
狮牙超人侧移站稳；三只小伙伴落在收缩电磁笼内
棘暴站在囚笼远侧伸爪索要，狮牙超人握剑，路人已撤离
炎狮挡在囚笼和狮牙超人前，棘暴双爪张开
炎狮左肩及背甲出现爪痕，双方脚爪落地
裂空被电流弹回，雷犀抓住他的前臂，金刚蹲笼底
雷犀扶着裂空朝笼外喊，金刚观察网纹
金刚指尖停在笼门左下弱点前，三只围拢
棘暴逼近，炎狮肩背带伤压低重心
炎狮侧倒浅坑中，狮牙超人持剑转向他
棘暴举爪停在坑边，狮牙超人持剑冲近
狮牙超人摔在囚笼旁用手撑地，三小只伏在网边
狼影挡在炎狮前，棘暴后退收爪
炎狮带伤爬起，狼影背对炎狮戒备棘暴
狼影在邻楼屋顶四爪落稳，炎狮抬头不追
狮牙超人站起举剑，金刚在笼边与他对视
炎狮兽形退出，人形机甲20m站稳并持烈焰剑
狮牙超人处在独立能量驾驶空间内握拳，炎狮外部形态持剑站立
棘暴冷笑，炎狮持剑挡在笼前
黑色爪网前进，狮牙超人在驾驶空间握剑
炎狮双脚着地完成横挥，爪网碎灭，棘暴后退一步
棘暴在笼旁悬爪，三只小伙伴缩身
三小只趴在笼底，甲缝细小电花减弱，棘暴索要晶石
狮牙超人双手握剑，肩线收紧，目镜坚定
炎狮点头答应，狮牙超人握剑不动
分屏两侧分别举剑停在蓄力顶点
棘暴后退避开火焰弧正面，炎狮剑刃与火焰弧仍有连续能量连接
火焰弧切开左下弱点，三小只伏在未受斩击的笼内侧，网束化为光点
棘暴双爪停在胸前，目镜张大
狮牙超人叉腰，烈焰剑朝身侧下方
闪回中金刚指明左下弱点，狮牙超人俯身点头
当前时间网格消散，裂空迷你人形退出，20cm飞机在棘暴头侧外围盘旋
雷犀停在棘暴左脚外侧，金刚向右脚后移动，飞机在头侧
金刚撞击后退到脚掌之外，棘暴落脚迟疑
狮牙超人在驾驶空间轻蹦后落稳握拳
棘龙虚影凝成，棘暴双脚撑地蓄力，小伙伴退在两侧
棘暴压肩冲到攻击线路中段，炎狮稳稳握剑待发
炎狮双手劈剑，驾驶空间狮牙超人同步动作
棘暴双爪犁地后稳住，虚影散去，炎狮剑刃向下
棘暴撑地站起，黑晶光减弱
棘暴双脚在楼顶落稳，面朝广场
棘暴离开楼群，狼影退入屋顶阴影
翼刃站在隐蔽楼缘捻动晶石
翼刃手指收住晶石，目镜冷光停稳
阿呜普通形态坐在店外矮台，双臂抱背包
炎狮抓包沿看楼顶，阿呜手指离开小肩甲
阿呜看着炎狮，三只小伙伴在包口旁安静听
炎狮双手抓包沿，摇头后停住
阿呜站起抱稳背包，四只小机甲探头
阿呜望着扁盒张嘴惨叫，四只小机甲缩回包口
'''.strip().splitlines()

def loc(x,y):
 return '原点'+('东' if x>=0 else '西')+f'{abs(x):g}m'+('北' if y>=0 else '南')+f'{abs(y):g}m'

def build(rows):
 tables={int(a[0]):[a[1:4],a[4:7]] if len(a)>4 else [a[1:4]] for a in (s.split() for s in SHOT_DECISIONS.strip().splitlines())}
 results={};scene=None;poses={};pre_flashback=None
 for r in rows:
  n=r['id'];sc=r['scene']
  if sc!=scene and sc not in (4,5):
   poses={
    'A':[-12,-10,0,'东','普通学生，戴手环，背包挂肩'],
    'H':[-12,-10,0,'东','20m狮牙超人，持烈焰剑'],
    'J':[22,5,0,'西','双爪戒备'], 'Y':[10,8,0,'西南','指尖持暗紫晶石'],
    'B':[-25,5,0,'东','四爪着地'], 'M':[-25,5,0,'东','双手持烈焰剑'],
    'W':[0,32,0,'南','四爪着地'], 'K':[-12,-10,1.,'东','在阿呜背包口'],
    'R':[-12,-10,.65,'东','在左口袋'], 'G':[-12,-10,.65,'东','在右口袋'],
    'L':[-12,-10,1.08,'东','双脚在阿呜肩部'], 'F':[22,5,18,'西','迷你飞机'],
    'C':[-10,-10,0,'西','柜台侧站立'], 'P':[0,-15,0,'南','普通便服路人']}
   if sc==1:poses['J']=[-20,0,0,'西','双爪攥屋缘护栏'];poses['Y']=[10,8,0,'西','指尖晶石悬在胸前']
   if sc==2:poses['A']=[0,0,0,'东','店门口，背包挂肩'];poses['C']=[2,0,0,'西','柜台前']
   if sc==7:poses['A']=[0,0,0,'东','坐在矮台，抱背包'];
  scene=sc
  if n==58:pre_flashback=copy.deepcopy(poses)
  if n==59 and pre_flashback is not None:poses=copy.deepcopy(pre_flashback)
  # Explicit entrances, support heights and battle movements.
  before={
   7:{'J':[-20,0,0,'西','楼缘蹬地前蹲身']},
   13:{'K':[0,0,1.,'东','双手撑开背包拉链缝']},
   15:{'R':[0,.18,.65,'南','阿呜左口袋内探头'],'G':[0,-.18,.65,'南','阿呜右口袋内探头'],'L':[0,.16,1.08,'南','站稳阿呜左肩'],'K':[-.2,0,1.,'南','背包口']},
   18:{'C':[2,0,0,'西','朝阿呜走近']},
   23:{'A':[-12,-10,0,'东','店门口抱盒子背包挂肩'],'L':[-12,-9.85,.65,'东','口袋口']},
   24:{'L':[-10,-10,0,'东','从口袋落到空地'],'H':[-12,-10,0,'东','变身目标位置，20m']},
   25:{'L':[-25,5,0,'东','20cm地面待激活'],'B':[-25,5,0,'东','巨大化目标位置']},
   26:{'B':[0,5,0,'东','接近棘暴，四爪承重'],'J':[22,5,0,'西','交叉爪刃迎击']},
   27:{'J':[-4,-12,0,'西北','沿炎狮南侧绕过，到达狮牙超人东南侧']},
   28:{'H':[-12,-10,0,'东','巷口示意路人撤离'],'J':[-4,-12,0,'西北','掌心发射网'],'K':[-12,-12,0,'东','门边背包口'],'R':[-11.8,-12,0,'东','门边背包口'],'G':[-12.2,-12,0,'东','门边背包口']},
   29:{'K':[-12,-10,.1,'东','跃向巨人脚踝'],'R':[-11.8,-10,.1,'东','跃向巨人脚踝'],'G':[-12.2,-10,.1,'东','跃向巨人脚踝']},
   30:{'H':[-32,-10,0,'东','避开网后站稳'],'K':[-12,-9,0,'南','电磁笼内'],'R':[-11.8,-9,0,'南','电磁笼内'],'G':[-12.2,-9,0,'南','电磁笼内'],'J':[12,-5,0,'西','俯视囚笼']},
   31:{'B':[-2,-4,0,'东','挡住囚笼与狮牙超人']},
   37:{'B':[-2,-4,0,'东','肩背带爪痕，侧甲受击']},
   38:{'B':[-18,7,0,'东','浅坑内侧倒'],'J':[3,7,0,'西','向坑边迈步'],'H':[-18,-10,0,'东北','举剑冲向坑边']},
   39:{'H':[-12,-8,0,'东北','被击退后撑地，囚笼在手边']},
   40:{'W':[-1,7,0,'东','挡在炎狮与棘暴之间'],'J':[20,7,0,'西','收爪后退']},
   42:{'W':[-1,7,0,'北','蹬地跃向北侧邻楼']},
   43:{'H':[-12,-8,0,'东','伏低用手撑地看金刚'],'G':[-12.2,-9,0,'南','在笼边抬头']},
   44:{'B':[-18,7,0,'东','四足落地启动变形'],'M':[-18,7,0,'东','人形变形目标']},
   45:{'H':[0,0,0,'南','能量驾驶空间，20m原定体型'],'M':[-18,7,0,'东','外部持剑站稳']},
   49:{'J':[5,-5,0,'西南','移到笼旁悬爪']},
   55:{'M':[-18,7,0,'东南','右脚前踏，剑光指向笼门左下']},
   58:{'H':[-12,-8,0,'东','闪回，撑地俯身听金刚'],'G':[-12.2,-9,0,'南','闪回，网笼内指向左下']},
   59:{'K':[-12,-9,0,'南','网消散后人形迷你'],'F':[-12,-9,0,'南','变成飞机的起点']},
   60:{'R':[5,-6,0,'北','棘暴左脚外侧'],'G':[5,-4,0,'北','往棘暴右脚后侧'],'F':[6,-5,18,'西','头侧外围盘旋']},
   61:{'G':[5,-4,0,'北','避开脚掌踏点，准备撞脚踝边缘']},
   63:{'J':[5,-5,0,'西','双脚蓄力背棘竖起'],'R':[12,-12,0,'北','退到冲线之外'],'G':[12,-14,0,'北','退到冲线之外']},
   64:{'J':[5,-5,0,'西北','压肩朝炎狮冲锋']},
   65:{'H':[0,0,0,'南','驾驶空间同步举剑'],'M':[-18,7,0,'东南','迎击冲锋']},
   66:{'J':[12,-8,0,'西北','受冲击后滑，双爪插地']},
   68:{'J':[12,-8,0,'北','蹬地向楼顶起跳']},
   69:{'J':[20,45,35,'北','屋顶离去'],'W':[0,45,35,'南','屋顶观察后退']},
   70:{'Y':[0,0,0,'南','隐蔽楼缘捻晶石']},
   73:{'L':[0,0,.65,'东','抱着的背包口'],'K':[0,-.12,.65,'东','背包口'],'R':[0,.12,.65,'东','背包口'],'G':[0,.24,.65,'东','背包口']}}
  start=copy.deepcopy(poses)
  for c,v in before.get(n,{}).items():poses[c]=v
  after={
   2:{'J':[-20,0,0,'东','转身面向翼刃，右拳离开裂柱']},
   7:{'J':[-20,0,-30,'西','已离开屋顶沿楼体下坠'],'Y':[10,8,0,'西南','晶石收进掌甲']},
   19:{'L':[0,0,.65,'南','藏入口袋'],'K':[0,0,1.,'南','藏入背包'],'R':[0,0,1.,'南','藏入背包'],'G':[0,0,1.,'南','藏入背包']},
   20:{'L':[0,0,1.,'南','藏入背包'],'C':[2,0,0,'东','转身拿游戏机']},
   24:{'A':[-12,-10,0,'东','普通形态退出画面'],'H':[-12,-10,0,'东','20m持烈焰剑站稳'],'L':[-8,0,0,'东','站在变身区域之外的空地']},
   25:{'L':[-8,0,0,'东','迷你形态退出'],'B':[-8,0,0,'东','20m兽形四爪落地']},
   29:{'H':[-32,0,0,'东','顺势向西侧移站稳'],'K':[-12,-9,0,'南','被网裹住落地'],'R':[-11.8,-9,0,'南','被网裹住落地'],'G':[-12.2,-9,0,'南','被网裹住落地']},
   32:{'B':[-2,-4,0,'东','左肩和背甲新爪痕，四足落地']},
   37:{'B':[-18,7,0,'东','被动撞入浅坑，侧倒']},
   38:{'H':[-10,0,0,'东','从西侧冲前，持剑拦截棘暴']},
   39:{'H':[-26,0,0,'东','被向西击退，倒在囚笼西侧，用手撑地']},
   41:{'B':[-18,7,0,'东','带伤撑地爬起']},
   42:{'W':[0,45,35,'南','邻楼四爪落稳，收住攻击']},
   43:{'H':[-26,0,0,'东','撑地站起高举烈焰剑']},
   44:{'B':[-18,7,0,'东','兽形退出'],'M':[-18,7,0,'东','人形持剑站稳，保留左肩背爪痕']},
   45:{'H':[-18,0,0,'南','炎狮体内能量驾驶空间内握拳，世界位置随炎狮']},
   59:{'K':[-12,-9,0,'南','人形迷你退出'],'F':[6,-5,18,'西','20cm飞机在棘暴头侧外围']},
   61:{'G':[8,-4,0,'北','撞后退开脚掌范围']},
   64:{'J':[-6,0,0,'西','沿东西冲线推进11m，肩甲对准西侧炎狮']},
   68:{'J':[20,45,35,'南','双脚屋顶落稳']}}
  for c,v in after.get(n,{}).items():poses[c]=v
  end=copy.deepcopy(poses)
  # Keep the principal action line on one east-west staging axis. Support
  # elevations, rooftop height and cockpit plane remain distinct.
  for frame in (start,end):
   for c,p in frame.items():
    p[1]=0
    if SPECS[c][3]>=3:
     if p[3] in ('东北','东南'):p[3]='东'
     if p[3] in ('西北','西南'):p[3]='西'
   if sc in (2,7):
    ax=frame['A'][0]
    for c,offset in [('K',-.1),('R',-.15),('G',.15),('L',.1)]:
     frame[c][0]=ax+offset
     if sc==7:frame[c][2]=.65;frame[c][4]='在阿呜抱着的背包口，双手抓包沿'
    if sc==2:
     for c in ('R','G','L'):
      if '口袋' in frame[c][4] or '肩' in frame[c][4]:
       frame[c][0]=ax;frame[c][1]=-.15 if c=='G' else .15
       frame[c][3]='南' if c=='G' else '北'
   if n in range(28,60):
    for j,c in enumerate(('K','R','G')):
     if c in frame and n<59:frame[c][0]=-8+j*.2
   if n in (59,60,61,63,64):frame['F'][0]=10
   if n in (60,61):frame['G'][0]=9
   if n==28:
    for c in ('K','R','G'):frame[c][2]=.1;frame[c][4]='店门内侧地面上原尺寸背包的包口内'
   if n==38 and frame is start:frame['H'][0]=-32
  if n==58:start['H']=[-22,0,0,'东','闪回中伏低身体听取消息']
  if n==21:start['J'][2]=12;start['J'][4]='从屋顶跃下后下落到离地12m，双脚朝地面'
  if n==23:
   start['A'][4]='店门口抱着原尺寸游戏机盒，背包挂肩'
   start['L'][2]=1.;start['L'][4]='在阿呜肩后背包口内，尚未转入口袋'
  if n==27:end['J'][1]=-12
  if n in (28,29):start['J'][1]=-12;end['J'][1]=-12
  if n>=63 and sc==5:
   for frame in (start,end):frame['R'][1]=12;frame['G'][1]=-12
  if n>=45 and n!=58 and 'H' in r['codes']:
   end['H'][0]=end['M'][0]
  # Apply the authored visible end pose to the owner rather than freezing
  # its initial prop/stance throughout the scene.
  for clause in re.split('[，；]',END_POSES[n-1]):
   for c in r['codes']:
    label='狮牙超人' if c=='H' else SPECS[c][1]
    if clause.startswith(label):end[c][4]=clause
  if n==76:end['A'][4]='站起抱稳背包，四只迷你伙伴在包口'
  poses=copy.deepcopy(end)
  results[n]={'start':start,'end':end,'shots':tables[n],'end_pose':END_POSES[n-1]}
 return results
