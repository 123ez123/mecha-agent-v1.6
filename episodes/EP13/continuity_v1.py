"""Authored EP13 state transitions and scene coordinates for 06/07."""
from .director_plan_v1 import C,R,ROOT,envelope,write
import json,copy,math
def obj(x,y,z=0,face=0,holding='无',condition='干燥完整'):
 return {'xyz':[x,y,z],'face':face,'holding':holding,'condition':condition}
INITIAL={
1:{'g':obj(0,0,face=180,holding='蓝色塑料小铲'),'t':obj(0,20,face=180,condition='只在岸上画外呼喊，不出镜')},
2:{'a':obj(-7,14,face=180,holding='背着红色鼓书包'),'d':obj(-8,15,face=180,holding='黑相机挂在颈前，小圆表在相机上方'),'o':obj(-9,15,face=180,holding='戴浅麦色太阳帽与黑色墨镜'),'l':obj(-7,13.9,1,180,condition='藏在阿呜背后书包内'),'r':obj(-7.12,14.35,.78,180,condition='藏在阿呜书包内'),'x':obj(-6.9,14.35,.78,180,condition='藏在阿呜书包内'),'k':obj(-7,14.35,.78,180,condition='藏在阿呜书包内')},
3:{'a':obj(0,1,face=180,holding='红书包背在身后'),'l':obj(0,-.3,face=0),'r':obj(-.5,-.5,face=0),'x':obj(.5,-.5,face=0),'f':obj(.5,-.5,face=0,condition='飞机形态未出现，只有裂空迷你人形'),'k':obj(1,-.5,face=0),'v':obj(10,-7,4,180),'c':obj(3.1,-2.1,face=315),'u':obj(3,1,face=270,holding='透明汽水瓶，蓝盖蓝白无字标签'),'d':obj(-8,12,face=180,holding='黑相机挂在颈前'),'o':obj(-7,12,face=180,holding='戴太阳帽和墨镜'),'m':obj(2,1,face=180,condition='垃圾尚未聚形成晶兽'),'z':obj(-10,4,face=0,condition='同项目通用游客，互不重叠地散布岸上路线')},
4:{'h':obj(2,-4,face=0,holding='无，左腕变身装置闭合'),'l':obj(1,-4.8,face=0),'r':obj(1.6,-4.8,face=0),'f':obj(0,17,17,180,condition='飞机离沙面17米绕头牵制'),'k':obj(2.2,-4.8,face=0),'b':obj(2.2,-4.8,face=315,condition='巨大兽形未出现'),'j':obj(-43,40,face=315,condition='人形机甲未出现'),'m':obj(0,25,face=180,condition='20米垃圾聚合体，胸部核心被废品遮蔽，双臂是垃圾拳，无锤'),'w':obj(-70,45,face=90,condition='紫色四足狼形藏在礁石之后，背部双炮未充能')},
5:{'h':obj(0,0,face=0,condition='1.8米狮牙超人在驾驶舱主控位，等待从舱门出舱；局部舱内坐标'),'a':obj(-48,31,face=180,condition='阿呜形态尚未出现'),'j':obj(-51,33,face=180,holding='裂纹双盾扣在两侧前臂外侧挂架，双手空出'),'k':obj(-51,33,face=180,condition='迷你形态尚未恢复'),'l':obj(-50,28,face=0),'r':obj(-49,28,face=0),'f':obj(-48,28,1,0,condition='迷你飞机离沙面1米悬浮'),'d':obj(-30,40,face=180,holding='相机挂在颈前'),'o':obj(-29,40,face=180,holding='戴太阳帽和墨镜'),'u':obj(-28,40,face=180,condition='不再持有汽水瓶')},
6:{'y':obj(0,0,face=180,condition='20米翼刃机甲站在海崖平台，翼甲折叠，固定封闭面甲'),'w':obj(-25,-60,face=270,condition='四足兽形沿沙滩边缘树林行走'),'a':obj(0,-130,face=90,holding='装满普通垃圾的塑料袋',condition='黄昏清理后有轻微汗与沙，站在海崖原点南130米的沙滩')}
}
def point(p):
 x,y,z=p;parts=[]
 if abs(x)>.0001:parts.append(('东' if x>0 else '西')+f'{abs(x):g}m')
 if abs(y)>.0001:parts.append(('北' if y>0 else '南')+f'{abs(y):g}m')
 return '原点'+(''.join(parts) if parts else '位置')
def bearing(a):
 a=a%360
 if abs(a%45)<.01:return ['北','东北','东','东南','南','西南','西','西北'][round(a/45)%8]
 return f'北偏东{a:g}°' if a<=180 else f'北偏西{360-a:g}°'
def state_text(v):
 return {'position':point(v['xyz'])+(f'，支撑面离地{v["xyz"][2]:g}m' if v['xyz'][2] else '，双足/支撑点接触沙面或礁面'),'facing':bearing(v['face']),'holding':v['holding'],'condition':v['condition']}
def move(book,key,xyz=None,face=None,holding=None,condition=None):
 if key not in book:book[key]=obj(0,0)
 if xyz is not None:book[key]['xyz']=list(xyz)
 if face is not None:book[key]['face']=face
 if holding is not None:book[key]['holding']=holding
 if condition is not None:book[key]['condition']=condition
def updates(book,p):
 # Each boundary is a visible result of an authored source action.
 if p==10:move(book,'g',holding='右手蓝铲停在沙坑边，左手尚未触碰紫晶')
 if p==15:move(book,'g',(0,8,0),0,holding='右手带走蓝色塑料小铲',condition='站起跑向岸上母亲，晶石留在沙坑')
 if p==23:
  for k,xyz in [('a',(-7,12,0)),('d',(-8,12,0)),('o',(-7,11,0))]:move(book,k,xyz)
  for k,x in [('l',-7.2),('r',-7.05),('x',-6.9),('k',-6.75)]:move(book,k,(x,12.35,.78),180)
 if p==25:move(book,'l',(-7,12.35,1.1),180,condition='只有头冠从阿呜背包拉链缝探出')
 if p==28:move(book,'d',(-4,-6,0),90);move(book,'o',(-2,-6,0),270)
 if p==32:
  move(book,'l',(-7.2,12.35,1.05),180,condition='头肩从敞开包口探出')
  for k,x in [('r',-7.05),('x',-6.9),('k',-6.75)]:move(book,k,(x,12.35,.78),180,condition='喝止后头肩缩回不透明红色包布下，未露出可辨认部分')
 if p==34:move(book,'l',(-6.84,12,1.16),90,condition='站在阿呜左肩的肩衣支撑面上，面甲固定')
 if p==39:move(book,'l',(-7,11.9,.9),180,condition='被阿呜双手抱在胸前假装不动玩具');move(book,'a',holding='胸前双手抱住炎狮，红书包背在身后')
 if p==46:move(book,'a',holding='双手空着，红书包放在北侧椰树脚干沙安全点')
 if p==50:move(book,'f',(.5,-1,2),180,condition='飞机形态已完成，离沙面2米飞出');book.pop('x',None)
 if p==53:move(book,'r',(-1,-1,0),180)
 if p==56:move(book,'k',(2,-1,0),135)
 if p==60:move(book,'l',(0,-.3,.9),0,condition='站在高0.9米的低礁石顶端，手搭额前监督');move(book,'a',face=180)
 if p==62:move(book,'f',(5,-5,3),135,condition='完成两次滚转，水平前飞，离地3米')
 if p==65:move(book,'f',(7,-7,3.5),135,condition='水平追随海鸥，机腹离沙面3.5米');move(book,'v',(8,-8,3.5),135)
 if p==68:move(book,'f',(10,-10,4),135,condition='水平追逐海鸥，机腹离沙面4米');move(book,'v',(11,-11,4.1),135)
 if p==70:move(book,'r',(2,-1,0),135)
 if p==72:move(book,'r',(3,-2,0),135)
 if p==74:move(book,'r',(3,-2,0),135);move(book,'c',(3.2,-2.2,0),315)
 if p==76:move(book,'r',(4,-2,0),90,condition='头甲边缘被一只蟹钳夹住，身体踉跄退走');move(book,'c',(4,-2,.15),270,condition='钳口夹住雷犀头甲，蟹腿悬在沙面上方')
 if p==78:move(book,'k',(6.42,-2,4),180,condition='沿树干东侧表皮爬到4米高宽枝桠，脚底在枝上坐稳，身体不入树芯')
 if p==80:move(book,'k',(6.42,-2,4),180,condition='趴在树干东侧宽枝桠上打盹，目镜变暗但无闭嘴动画')
 if p==82:move(book,'v',(40,-55,9),180,condition='飞向南方远海，离开日常活动区')
 if p==85:move(book,'a',(0,.7,0),180,holding='右手蓝色小铲')
 if p==88:move(book,'a',(0,.6,0),180,holding='蓝铲放在身侧沙地，双手堆沙',condition='蹲在湿沙堆边');move(book,'l',(0,-.25,0),0,condition='从低礁跳落并被阿呜轻拉到沙堆旁')
 if p==90:move(book,'f',(.15,-.1,.1),0,condition='机头钻破沙雕后抬起，机腹由沙面支撑');move(book,'a',condition='蹲在撞坏的沙雕旁，脸覆沙只露双眼');move(book,'l',condition='脸甲覆沙，只露青色双目镜')
 if p==94:move(book,'r',(.9,.2,0),270,condition='顶着夹住头甲的大螃蟹，跑到阿呜旁');move(book,'c',(.9,.2,.15),90,condition='钳口夹住雷犀头甲')
 if p==97:move(book,'a',holding='双手空着，小铲在身侧沙地',condition='已抹去脸上大部分沙，手掌沾沙');move(book,'r',condition='蟹钳已被阿呜掰开，双手抱头，甲上有沙');move(book,'c',(1.5,-.4,0),90,condition='被放回旁边沙地，钳口已松开')
 if p==101:move(book,'k',(1,.5,0),270,condition='已从树上下来，慢步走到散沙堆旁戳沙')
 if p==103:move(book,'u',(2,1,0),270,holding='无，汽水瓶已落在脚边沙地');move(book,'a',condition='额头刚被空瓶轻砸，右手捂额，脸上沙已擦去大半')
 if p==105:move(book,'a',(1.45,1,0),90,holding='左手抓男生衣摆，右手指垃圾桶方向',condition='站立追上男生，额头无伤，右手已从额头放下');move(book,'u',face=270)
 if p==110:move(book,'a',(1.2,.8,0),45,holding='双手撑沙',condition='被推倒坐在沙上，无流血');move(book,'u',face=225)
 if p==114:
  move(book,'m',(2,1,0),180,condition='20米垃圾晶兽聚合完成，核心深藏胸内，两个垃圾拳，无锤')
  move(book,'a',(0,-8,0),0,holding='双手空着',condition='惊讶后退到晶兽脚前8米外，半跪撑起')
  move(book,'u',(2,-8,0),0,holding='双手撑沙，空瓶已吸入晶兽',condition='受惊后退瘫坐在晶兽脚前8米外')
  for k,x in [('l',-.5),('r',0),('k',.5),('f',1)]:move(book,k,(x,-8.5,.1 if k=='f' else 0),0,condition='与人类后撤到0.6米低沙脊北侧，被沙脊与吸聚卷流遮住，准备跳出护人')
 if p==118:
  for k,xy in [('l',(-.5,-6)),('r',(0,-6)),('k',(.5,-6)),('f',(1,-6))]:move(book,k,(*xy,1 if k=='f' else 0),0,condition='护在人类前方，飞机离地1米' if k=='f' else '护在人类前方，压低重心警戒')
 if p==120:move(book,'z',(-12,24,0),0,condition='游客沿西侧通道跑到岸上入口，未回头挤入战场')
 if p==122:move(book,'a',face=180)
 if p==125:
  for k,xyz in [('a',(-2,9,0)),('u',(-2,9.5,0)),('d',(-3,11,0)),('o',(-2,11,0))]:move(book,k,xyz,0)
  move(book,'a',holding='左手拉男生手腕，右手指岸上入口',condition='已站起拖男生奔跑');move(book,'u',holding='一只手腕被阿呜牵住，另一手摆臂，空手',condition='被拉起站立跟跑，双手不持瓶');move(book,'m',(0,25,0),90,condition='核心遮蔽，边向北走23米边用右垃圾拳砸翻无人伞椅，疏散人群已从西侧绕离')
  move(book,'z',(-15,40,0),0,condition='游客穿过入口向北跑走，已离开沙滩活动区')
 if p==129:
  move(book,'d',(-4,20,0),0,holding='左手妈妈手腕，右手男生手腕，相机挂颈前');move(book,'o',(-4.6,20,0),0,holding='右腕被爸爸左手牵住');move(book,'u',(-3.4,20,0),0,holding='左腕被爸爸右手牵住',condition='站立跟爸爸向北跑，无瓶');move(book,'a',(-2,10,0),180,holding='双手空着，父母已到入口安全区',condition='停步目送后转身跑回战场')
 if p==139:move(book,'h',(2,-4,0),0,condition='1.8米红金英雄急停，脚后沙槽，无损');move(book,'l',(1,-4.8,.6),45,condition='跳上0.6米低礁石抬头向英雄汇报')
 if p==144:move(book,'f',(-5,20,12),315,condition='迷你飞机离地12米，指示西北礁石方向')
 if p==150:move(book,'k',(2.2,-4.8,1),315,condition='站在1米高礁石目测距离')
 if p==158:
  move(book,'f',(-10,20,18),315,condition='迷你飞机在晶兽脸前18米高度向西北引诱')
  move(book,'l',(-35,35,0),315,holding='无',condition='和雷犀一起绕到西北潮沟取网')
  move(book,'r',(-35.4,35,0),315,holding='抓住炎狮前臂同行',condition='沿侧边路线奔向渔网')
  move(book,'h',(-25,25,0),315,condition='跑向西北礁石外缘，身高1.8米');move(book,'k',(-24.7,24.8,0),315,condition='迷你金刚跟在英雄身侧')
 if p==161:move(book,'f',(-45,48,15),315,condition='飞机离地15米引怪接近礁石');move(book,'m',(-35,40,0),315,condition='双拳无锤，核心遮蔽，踩出连续深脚印')
 if p==164:move(book,'b',(-29,30,0),315,condition='20米巨大兽形已完成，蓝金双臂展开，脚掌压沙');book.pop('k',None)
 if p==167:move(book,'b',(-40,38,0),315,holding='双臂抱住晶兽腰部',condition='20米兽形双足陷沙顶推');move(book,'m',(-46,44,0),135,holding='双臂抵住金刚肩臂',condition='核心遮蔽，双拳无锤，被向西北礁石区顶推')
 if p==170:move(book,'l',(-54,49,3),135,holding='手握废网西侧边绳',condition='站在3米高岩凸起，两侧绳结已系牢');move(book,'r',(-46,55,3),225,holding='无，刚系好东侧边绳并拍手去沙',condition='站在3米高岩凸起，网已横在通道')
 if p==172:move(book,'b',(-43,41,0),315,holding='双掌已推离晶兽腰',condition='兽形重心回收');move(book,'m',(-50,50,0),135,holding='双手悬空挣扎，不接触金刚',condition='双腿被绊网束住，重心歪斜，核心遮蔽，无锤')
 if p==174:move(book,'h',(-48,38,0),315,condition='1.8米英雄沿无网侧追到礁石边称赞，位于兽形金刚占地体积之外')
 if p==178:
  move(book,'m',condition='渔网及邻近废品已吸收入体，腿不再被绳网束缚，核心遮蔽')
  move(book,'l',(-56,44,0),135,holding='无，网绳断脱后已松手',condition='从岩背落到低处后撤');move(book,'r',(-54,43,0),135,holding='无，渔网已被吸收',condition='后撤到开阔礁石边缘')
 if p==180:move(book,'h',(-47,38,0),0,condition='后撤到开阔地观察晶兽胸部垃圾层')
 if p==182:move(book,'m',(-50,50,0),180,holding='自身右臂与单一垃圾重锤相连',condition='胸核遮蔽，右锤已砸碎正前方礁石')
 if p==185:
  move(book,'j',(-48,40,0),0,holding='双前臂各装一面蓝金盾',condition='20米人形机甲完成，盾面尚完整');book.pop('b',None)
  move(book,'h',(0,0,0),0,holding='双手空着',condition='1.8米英雄蹬低礁跃起抓住半跪金刚降至3米的舱沿踏入，舱门合拢后机甲直立；坐标改为舱内局部坐标，外景不留副本')
 if p==187:move(book,'h',holding='双手举起形成蓝黄色光盾',condition='站在驾驶舱主控位，目镜看北侧观察窗，面甲固定')
 if p==188:
  move(book,'j',(-48,41,0),0,holding='双前臂盾在胸前合并',condition='碎石在完整盾面上弹开，三只迷你兽在脚后低处')
  for k,xy in [('l',(-49,37)),('r',(-48,36)),('f',(-47,36))]:move(book,k,(*xy,.5 if k=='f' else 0),0,condition='沿侧边撤到金刚南侧盾后，飞机离地0.5米' if k=='f' else '沿侧边撤到金刚南侧盾后压低身体')
 if p==192:move(book,'j',(-48,38,0),0,holding='双盾合拢，盾面出现两道新裂痕',condition='连受两锤，脚后退形成沙槽');move(book,'m',(-48,49,0),180,holding='自身右臂单一垃圾重锤',condition='核心遮蔽，连续两击已落盾')
 if p==194:
  move(book,'j',(-51,38,0),0,holding='双前臂装裂纹蓝金盾',condition='反推后侧身让过右锤，左脚落稳')
  for k,xy in [('l',(-57,34)),('r',(-56,33)),('f',(-55,33))]:move(book,k,(*xy,.5 if k=='f' else 0),0,condition='躲在低礁石背面，飞机离地0.5米' if k=='f' else '躲在低礁石背面')
 if p==195:move(book,'m',(-51,27,0),0,holding='右臂锤举高，准备打金刚背侧',condition='绕到金刚南侧后方，核心遮蔽');move(book,'w',(-69,34,0),90,condition='四足狼形由侧礁后压低蓄力，四足尚未离沙，背炮开始亮蓝白电光')
 if p==198:move(book,'m',holding='右腕受炮击，右锤偏落在金刚东侧沙面',condition='右臂受击冒火花，核心遮蔽');move(book,'w',(-62,31,2),90,condition='跃起背炮射击完成，正在下降，四足将落沙')
 if p==200:move(book,'h',condition='1.8米英雄转看主控台后视战术监视屏；屏幕显示机甲南后方狼影，前观察窗依旧朝北，舱内没有实体狼影')
 if p==201:move(book,'w',(-57,29,0),90,condition='四足落地旋身划胸，前爪收回');move(book,'m',condition='右臂受击，胸部狼爪裂口短暂露紫晶，废品开始回填')
 if p==204:move(book,'w',(-70,40,0),315,condition='蹬礁跃入树林阴影并离开战斗区');move(book,'m',condition='胸前狼爪裂口已被回填遮蔽，但较薄弱；右腕受击痕保留');move(book,'h',condition='1.8米英雄从后视战术监视屏看见回填中的胸核缝隙并识别；屏内景象是外部影像')
 if p==207:move(book,'j',face=180,holding='双盾抬至胸前准备并拢，盾裂保留',condition='20米机甲转身面对南侧晶兽');move(book,'h',holding='光盾消散，双手收至胸前准备合掌',condition='1.8米英雄站稳主控位，面甲固定，观察窗朝机甲正前方')
 if p==210:move(book,'j',(-51,38,0),180,holding='双盾刚并拢释放蓝黄冲击波，盾裂保留');move(book,'m',(-51,24,0),0,condition='受盾波后退，胸前回填垃圾层再次崩落，核心尚被薄层遮住');move(book,'h',holding='双掌已在胸前并拢，蓝黄光从掌间闪出')
 if p==213:move(book,'j',(-51,33,0),180,holding='双手握拳，裂纹双盾沿臂甲转扣前臂外侧挂架',condition='松开盾握把后连续直拳命中同一胸口，盾保持机械挂接');move(book,'m',(-51,22,0),0,condition='胸口被重拳砸出深坑，紫色核心已彻底暴露，右锤仍连右臂')
 if p==215:move(book,'h',holding='右手握拳在胸侧聚能，左手放低',condition='1.8米英雄目镜锁住前观察窗中的晶兽胸核')
 if p==216:move(book,'j',holding='右拳已击中源能晶石，裂纹双盾扣在前臂外侧',condition='右拳完成终结冲程，目镜发光');move(book,'m',condition='胸内源能晶石被右拳击出，垃圾躯体即将失去支撑')
 if p==218:move(book,'m',holding='无，右锤与右臂均散为普通废品',condition='失去晶石后全部坍塌为普通废品，不再是站立角色，净化晶石由胸前击出轨迹缓降至原点西51m北29m沙面');move(book,'j',holding='右拳收回，裂纹双盾机械挂接前臂外侧',condition='在原位恢复重心，看垃圾体坍塌')
 if p==219:move(book,'w',(-85,60,0),315,condition='海崖回望后四足走入树林，背炮不发光')
 if p==226:
  move(book,'a',(-51,29,0),180,holding='净化源能晶石已收入左腕手环',condition='英雄从舱门落在东侧沙面并还原1.4米儿童，步行至净化晶石落点拾起；无英雄分身');book.pop('h',None)
  move(book,'k',(-51,33,0),0,holding='无',condition='已恢复0.2米迷你人形，盾与机体共同缩回小型装甲，巨大形态不另留实体');book.pop('j',None)
 if p==228:move(book,'l',(-51,28,.8),0,condition='走近后站在0.8米低礁石，低头道歉');move(book,'a',face=180,condition='蹲下与0.8米礁上的炎狮对视，偏头疑惑')
 if p==229:move(book,'l',condition='完整说出认错，肩甲放松，抬目镜等待回应');move(book,'a',condition='蹲下认真听完认错，神情放松')
 if p==230:move(book,'a',holding='右手掩嘴假咳，左手自然放松',condition='听完认错后压不住得意')
 if p==232:move(book,'l',face=315,condition='点头后望向狼影离去的西北树林');move(book,'a',holding='双手作一紧一松的解释手势')
 if p==233:move(book,'l',face=0,condition='从树林方向转回阿呜，摊手询问信任')
 if p==236:move(book,'a',face=90,holding='双手叉腰',condition='转向满地普通垃圾，准备劳动')
 if p==239:
  for k,xy in [('a',(-40,35)),('d',(-39,36)),('o',(-38,35)),('u',(-37,36))]:move(book,k,(*xy,0),180,holding='已装满并系结的普通白色塑料垃圾袋' if k=='a' else '手边普通白色塑料垃圾袋',condition='黄昏清理后有轻微汗与沙，沙滩已干净')
 if p==248:move(book,'w',(-30,-60,0),270,condition='兽形一闪没入沙滩边树林');move(book,'y',face=180,condition='机甲翼甲折叠，面甲固定，以目镜与偏头表演算计')
 if p==250:move(book,'y',(0,0,25),180,holding='双手空着，翼甲已展开',condition='机甲从礁石升到离地25米，俯看远处沙滩')
 if p==251:move(book,'y',holding='手爪托着另一颗紫黑源能晶石，黑气只在晶体内部流动',condition='离地25米维持机甲形态，固定面甲')
def main():
 plan=json.loads((R/'AUTHORED_PLAN_V2.json').read_text(encoding='utf-8'))['segments']
 mp=json.loads((ROOT/'episodes/EP13/preparation/PRODUCTION_SOURCE_MAP_V1.json').read_text(encoding='utf-8'))['source_paragraph_to_lines'];inv={n:int(p) for p,ns in mp.items() for n in ns}
 book={};scene=None;results=[];geometry=[]
 for seg in plan:
  p0,p1=inv[seg['line_start']],inv[seg['line_end']]
  if scene!=seg['scene']:scene=seg['scene'];book=copy.deepcopy(INITIAL[scene])
  # A returning character may have travelled off camera while absent.
  if p0==98:move(book,'k',(3,-1,0),315,condition='已从椰树下到地面，慢步走向沙堆')
  if p0==77:move(book,'k',(6.42,-2,0),270,condition='其他伙伴巡逻期间已步行到椰树东侧表皮外，双手将抓住树皮；树干半径0.3米，机体半厚0.1米，留0.02米间隙')
  if p0==135:
   for k,xy in [('l',(1,-4.8)),('r',(1.6,-4.8)),('k',(2.2,-4.8))]:move(book,k,(*xy,0),0,condition='人类疏散期间由南侧移到此处牵制晶兽')
  if p0==168:
   move(book,'l',(-54,49,3),135,holding='未系的废网西侧边绳',condition='引怪期间已取网沿岩阶攀上3米高岩凸起，准备系牢')
   move(book,'r',(-46,55,3),225,holding='未系的废网东侧边绳',condition='引怪期间已取网沿岩阶攀上3米高岩凸起，准备系牢')
  active=list(dict.fromkeys(seg['cast_codes']));before=copy.deepcopy(book)
  for k in active:
   if k not in before:before[k]=copy.deepcopy(INITIAL[scene].get(k,obj(0,0)))
  start={k:v for k,v in before.items() if k in active and not any(t in v['condition'] for t in ['未出现','尚未出现','尚未恢复','尚未聚形'])}
  updates(book,p1)
  after={k:copy.deepcopy(book[k]) for k in active if k in book and not any(t in book[k]['condition'] for t in ['未出现','尚未出现','尚未恢复','尚未聚形'])}
  transitions=[]
  for fr,to,paragraph in [('x','f',50),('k','b',164),('b','j',185),('h','a',226),('j','k',226)]:
   if p0<=paragraph<=p1 and (fr in active or to in active):
    transitions.append({'from':C[fr],'to':C[to],'event_id':seg['event_ids'][0]})
  data={'id':seg['id'],'start_state':{C[k]:state_text(v) for k,v in start.items()},'end_state':{C[k]:state_text(v) for k,v in after.items()},'screen_direction':'北为岸上/主控观察窗方向，海在南；文戏相向对话的机位守东半边，追逐引怪朝西北；战斗换面前用宽镜显示转身或绕行。','lighting':('黄昏低角度暖金光从西南海面斜入，长阴影向东北' if scene==6 or p0>=237 and scene==5 else '早上东侧柔光' if scene==1 else '中午东南高角度日光，沙地暖反射补光'),'transitions':transitions}
  if seg.get('transition_in'):data['transition_in']=seg['transition_in']
  results.append(data);geometry.append({'id':seg['id'],'source_paragraph_start':p0,'source_paragraph_end':p1,'start':start,'end':after,'all_start':before,'all_end':copy.deepcopy(book)})
 write(R/'outputs/06_continuity.v1.json',envelope('06_continuity',{'segments':results}))
 write(R/'GEOMETRY_PLAN_V1.json',{'segments':geometry,'coordinate_policy':'各场原点是场面基准；场4取初始牵制沙地为原点，西北礁石中心约(-50,50)m；舱内镜头使用自身观察窗局部坐标，与外景明确分切。'})
 print('continuity segments',len(results))
if __name__=='__main__':main()
