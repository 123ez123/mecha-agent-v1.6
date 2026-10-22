"""Serializes the separately authored staging and shot plan into v2 prompts."""
from pathlib import Path
import sys,json,math,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_production as B
from directed_staging import build,loc
from mecha_tools.skill_spec import MUSIC_LOCK
from mecha_tools.script_parser import cjk_len

ROOT=B.ROOT;DIR=B.DIR
rows=json.loads((DIR/'AUTHORED_PLAN.json').read_text(encoding='utf-8'))
maps=build(rows);di=B.P.baseline('EP11')['dialogue'];segdoc=B.P.imported(B.RUN,'04_segmentation');segs=segdoc['segments']
names=lambda c: '狮牙超人' if c=='H' else B.SPECS[c][1]
def trans(r):
 return [(f,t) for f,t in [('A','H'),('L','B'),('B','M'),('K','F')] if f in r['codes'] and t in r['codes']]
def frame(r,side):
 skip={t for f,t in trans(r)} if side=='start' else {f for f,t in trans(r)}
 result={}
 for c in r['codes']:
  if c in skip:continue
  x,y,z,facing,pose=maps[r['id']][side][c]
  result[B.SPECS[c][0]]={'position':loc(x,y)+f'，支撑面离地{z:g}m','facing':facing,'holding':('烈焰剑' if c in ('H','M') else '暗紫晶石' if c=='Y' else '背包和游戏机盒' if c=='A' and r['id'] in (23,) else '背包' if c=='A' else '无手持武器'),'condition':(pose.replace('左肩','右肩') if c in ('B','M') else pose)+('；右肩与背甲保留爪痕' if c in ('B','M') and r['id']>=32 else '')}
 return result

def continuity():
 cc=[]
 for r in rows:
  n=r['id'];item={'id':n,'start_state':frame(r,'start'),'end_state':frame(r,'end'),'screen_direction':'广场东西对战轴线；人类与玩具镜头单独按支撑关系构图；驾驶空间为独立内景','lighting':'傍晚暖色侧光' if r['scene'] in (1,7) else '白天暖白日光','transitions':[{'from':B.SPECS[f][0],'to':B.SPECS[t][0],'event_id':f'E{n:02d}'} for f,t in trans(r)]}
  if n==58:item['transition_in']={'kind':'flashback','note':'回看被击倒后金刚告知弱点'}
  if n==59:item['transition_in']={'kind':'flashback_end','note':'网已破的当前时间'}
  cc.append(item)
 # Exact shared physical states across adjacent units; walking needed to reach
 # a new position is contained in the current segment, not teleported between.
 for i in range(1,len(cc)):
  if rows[i]['scene']!=rows[i-1]['scene'] or i+1 in (58,59):continue
  for sid in set(cc[i]['start_state'])&set(cc[i-1]['end_state']):
   cc[i]['start_state'][sid]=copy.deepcopy(cc[i-1]['end_state'][sid])
 return cc

DETAIL_HEIGHT={1:9,2:9,4:11,35:.06,43:.14,55:.06,58:1.6,60:5.6,66:.7,71:11}
def shot(r,idx,spec,at,end):
 n=r['id'];c,view,motion=spec
 p=maps[n]['start' if idx==0 else 'end'][c];x,y,z,facing,pose=p
 h=B.SPECS[c][3]
 # Target elevation follows the visible form/support plane, not its source form.
 if view=='W':distance=65 if h>=3 else 5;fov=63;camh=z+(10 if h>=3 else 1.);aimz=z+(10 if h>=3 else .7);sb='WS'
 elif view=='M':distance=25 if h>=3 else 2.;fov=47;camh=z+h*.70;aimz=camh;sb='MS'
 elif view=='C':distance=8 if h>=3 else .95;fov=29;camh=z+h*.88;aimz=camh;sb='CU'
 else:
  distance=5 if h>=3 else .5;fov=38;aimz=z+(DETAIL_HEIGHT.get(n,h*.70) if h>=3 else h*.72);camh=aimz;sb='ECU' if h<1 else 'CU'
 if n==58 and c=='H':camh=aimz=14;distance=25;fov=47
 if n==59 and c=='F':z=18;camh=aimz=18.12;distance=.65;fov=47
 # Pick a front-side bearing compatible with each actor's authored facing.
 bearing=205 if facing in ('西','西南','西北') else 135 if facing=='东北' else 155 if facing in ('东','东南') else 180
 dx=math.sin(math.radians(bearing))*distance;dy=math.cos(math.radians(bearing))*distance
 cx,cy=x+dx,y+dy
 theta=(bearing+180)%360
 heading=f'北偏西{360-theta:g}°' if theta>270 else f'北偏东{theta:g}°' if theta<90 else '北'
 # No camera claims a face close-up while framing tens of metres of background.
 desc={'W':'动作与落点的宽画面','M':'上半身与手部动作','C':'面部或目镜的反应','D':'本镜关键接触细节'}[view]
 name=names(c)
 target=f'{name}的'+('动作和支撑点' if view=='W' else '上半身' if view=='M' else '目镜或双眼' if view=='C' else '手部、机件与接触点')
 if n==35 and idx==0:target='金刚手指所指的笼门左下网纹'
 if n==55 and c=='G':target='金刚前方笼门左下断裂网束'
 if n==60 and c=='J':target='棘暴膝弯关节缝及石子接触点'
 if n==66 and c=='J':target='棘暴插地爪刃与犁出的沟痕'
 if n==32 and c=='B':target='炎狮肩甲与背甲的刮擦损伤';camh=16.4
 if n==58 and c=='H':target='狮牙超人伏低身体听取消息的反应'
 if n==24 and c=='A':target='发光手环表面'
 if n==4 or n==71:
  if view=='D':target='翼刃指尖的暗紫晶石'
 # The movement is matched to the shot's actual scale.
 amount=2.4 if h>=3 else .22 if h>=1 else .05
 verb={'push':f'机位向主体前推约{amount:g}m','pull':f'机位沿观察线后拉约{amount:g}m','slide':f'机位向画面右横移约{amount:g}m','track':f'机位平行主体移动路线跟拍约{amount:g}m','rise':f'机位垂直上移约{amount:g}m','fall':f'机位垂直下移约{amount:g}m','arc':f'机位沿主体南侧弧线环绕约{amount:g}m','pan':'机位原地向右横摇约6°','shake':'机位小幅震动后稳定','fixed':'固定机位、固定FOV'}[motion]
 # Explicit end camera for paths not inferable from a one-dimensional move.
 ex,ey,eh=cx,cy,camh
 if motion=='push':ex=cx-dx/distance*amount;ey=cy-dy/distance*amount
 if motion=='pull':ex=cx+dx/distance*amount;ey=cy+dy/distance*amount
 if motion in ('slide','track','arc'):ex=cx+amount
 if motion=='rise':eh=camh+amount
 if motion=='fall':eh=camh-amount
 if eh<.03:eh=.03
 phase=maps[n]['start' if idx==0 else 'end'];entries=[];seen=set()
 skip={t for f,t in trans(r)} if idx==0 else {f for f,t in trans(r)}
 for pc in r['codes']:
  if pc in skip:continue
  if names(pc) in seen:continue
  seen.add(names(pc));xx,yy,zz,ff,_=phase[pc]
  entries.append(f'{names(pc)}：{loc(xx,yy)}，面朝{ff}，离地{zz:g}m')
 lens=f'CUT {idx+1}：{sb}，FOV {fov}°，平视；机位位于{target}的前侧，焦点锁定{target}，镜头高度{camh:.3f}m。\n本镜人物：'+'；'.join(entries)+f'。\n机位坐标：{loc(round(cx,3),round(cy,3))}，高{camh:.3f}m，镜头朝{heading}。'
 if n==24 and idx==0:lens=lens.replace('机位位于','阿呜变身前手环的主观视角，机位位于')
 if c=='H' and n>=45 and n!=58:lens+='\n驾驶空间内独立内景，摄影机处于能量同步光域中，外部机甲不作为本镜实景主体。'
 if n==59:
  lens=lens.replace('裂空的手部、机件与接触点','橙白机件展开与机翼锁定')
  target='橙白机件展开与机翼锁定'
 if n==59 and c=='F':
  lens=lens.replace('裂空的手部、机件与接触点','20cm橙白迷你飞机的机翼与机头')
  target='20cm橙白迷你飞机的机翼与机头'
 if motion in ('track','arc','rise','fall','slide') and n not in (15,16,59):
  lens+=f'\n终点机位：{loc(round(ex,3),round(ey,3))}，高{eh:.3f}m，镜头朝{heading}。'
 if n==68:lens+='\n0.0–6.0秒，机位从地面起跳点向上摇约30°，结束俯仰为仰拍30°，跟随棘暴落上屋顶。'
 if n==42 and idx==0:lens+='\n机位随狼影上摇约30°到屋顶着地点，结束仰拍30°。'
 camera=f'CUT {idx+1}：起始构图以{target}为中心的{desc}；{at:.1f}–{end-.6:.1f}秒，{verb}，焦点跟随{target}；结束构图保留{target}的动作结果，{end-.6:.1f}–{end:.1f}秒停稳。东西轴线为主动作方向，摄影机保持在场地南侧，向北偏向主体拍摄。'
 if n==15:
  lens='CUT 1：ECU，FOV38°，平视，从阿呜北侧看左口袋与左肩，焦点先锁定雷犀再上移到炎狮，机位高度0.794m。\n机位坐标：原点北0.65m，高0.794m，镜头朝南。\n终点机位：原点北0.65m，高1.224m，镜头朝南。'
  camera='CUT 1：唯一连续镜头，起始构图近拍左口袋雷犀探头；0.0–8.0秒升降机位垂直上移约0.43m，从0.794m匀速到1.224m，焦点由口袋探头转到阿呜左肩上的炎狮；结束构图停在肩头小机甲，8.0–13.0秒停稳，摄影机在阿呜北侧向南拍摄，口袋与肩头的支撑面在身体外侧，屏幕方向不交换。'
 if n==16:
  lens='CUT 1：ECU，FOV38°，平视，从阿呜北侧朝南近拍左口袋雷犀，机位高度0.794m，焦点由雷犀转到右口袋金刚。\n机位坐标：原点北0.65m，高0.794m，镜头朝南。\n终点机位：原点南0.65m，高0.794m，镜头朝北。'
  camera='CUT 1：唯一连续镜头，起始构图为阿呜北侧左口袋中的雷犀，0.0–3.0秒停住听他发言；3.0–6.0秒机位沿阿呜东侧前方环绕半径0.65m的半圆约2.04m，从北侧左口袋绕到南侧右口袋，沿途动态跟焦；6.0–12.0秒结束构图近拍金刚在右口袋的一本正经反应，机位停稳，金刚开始说话时先闻声再显脸，轴线变化在连续环绕中可见。'
 if n==17:
  if idx==0:
   lens='CUT 1：ECU，FOV38°，平视，从阿呜北侧朝南拍左肩炎狮，焦点锁定炎狮目镜，机位高度1.224m。\n机位坐标：原点北0.65m，高1.224m，镜头朝南。\n终点机位：原点北0.6m，高1.224m，镜头朝南。'
   camera=f'CUT 1：起始构图炎狮在阿呜左肩挺胸，北侧机位缓慢向前推进约0.05m；焦点锁定炎狮目镜，结束构图停在小机甲辩解的表情，停留0.5秒，东西轴线关系稳定。'
  else:
   lens='CUT 2：CU，FOV29°，平视，从阿呜东北前侧看他的左侧面，机位高度1.232m，焦点锁定阿呜双眼。\n机位坐标：原点东0.401m北0.861m，高1.232m，镜头朝南偏西25°。'
   camera='CUT 2：起始构图阿呜的脸位于画面中央，东北前侧固定机位、固定FOV；焦点锁定他涨红的脸与张嘴欲训斥的动作；结束构图停稳0.5秒，机位在肩头反应轴的北侧。'
 if n in (35,55) and ((n==35 and idx==0) or (n==55 and idx==1)):
  lens=f'CUT {idx+1}：ECU，FOV38°，平视，机位在笼门南侧，焦点锁定笼门左下弱点网纹；机位高度0.12m。\n机位坐标：原点西8.45m南1.05m，高0.12m，镜头朝北。'
  camera=f'CUT {idx+1}：起始构图为朝南笼门的左下能量网纹，弱点位于画面中央偏下；南侧固定机位、固定FOV38°，焦点锁定薄弱网束，机位速度为0m/s；结束构图保留'+('金刚指向的较暗网纹' if n==35 else '火焰切开网纹后消散的光点')+'，停留0.5秒。'
 if n==28 and idx==1:camera+='插入镜越过轴线：机位在店门边背包南侧，画面中央是裂空从包口探出的头部。'
 if n==29 and idx==1:camera+='狮牙超人向西走位换边，镜头越过轴线回到南侧宽镜；狮牙超人在画面中央，棘暴在画面右侧。'
 if n==30 and idx==1:camera+='棘暴边说边走到囚笼远侧，越过轴线完成站位变化，镜头切到狮牙超人的正面反应。'
 if n==63 and idx==1:camera+='雷犀向北退开、金刚向南退开，镜头越过轴线切回棘暴蓄力的上半身。'
 if n==64 and idx==1:camera+='镜头越过轴线切到炎狮持剑等待的宽镜，冲线从东侧棘暴通向西侧炎狮。'
 if n==42 and idx==0:
  camera+=f'0.0–{end-.6:.1f}秒，机位同时随狼影向上摇约30°，结束仰拍30°；末段锁住屋顶落稳的四爪与头部。'
 if n==68:
  camera+='0.0–6.0秒，机位同时向上摇约30°，结束俯仰仰拍30°；6.0秒后保持这一俯仰看楼顶上的棘暴，普通窗格衬出20m高度。'
 if n==59:
  lens+='\n终点机位：原点东10.211m南0.453m，高18.144m，镜头朝北偏西25°。'
  camera='CUT 1：唯一连续跟随镜头，起始构图为20cm裂空的橙白机件近景；0.0–3.5秒固定在地面高度看机翼展开锁定，3.5–10.5秒机位与迷你飞机保持0.5m距离，向东平移约18m并同时升高18m，焦点跟住机翼与机头；结束构图为18m高空盘旋的20cm橙白迷你飞机，10.5–12.0秒停稳。机位沿南侧观察线跟随，东西屏幕方向保持。'
 if n in (38,39) and idx==1:
  camera+='狮牙超人沿浅坑南侧走位换边，越过轴线后'+('站在炎狮东侧，画面中英雄在炎狮右方。' if n==38 else '向西退至炎狮西侧，画面中英雄在炎狮左方。')
 return lens,camera,desc

def compile(r,total):
 n=r['id'];dur=r['seconds'];m=maps[n]
 old,images=B.compile_prompt(r,total,[d for d in di if r['start']<=d['line_no']<=r['end']])
 from mecha_tools.hard_qc import parse_blocks
 heads,blocks,_=parse_blocks(old)
 # Resolve shot syntax directly from this segment's authored shot decisions.
 shots=m['shots'];times=[0,round(dur*(.72 if n==42 else .48),1),dur] if len(shots)==2 else [0,dur]
 lenses=[];cams=[];modes=[]
 for j,spec in enumerate(shots):
  lens,cam,desc=shot(r,j,spec,times[j],times[j+1]);lenses.append(lens);cams.append(cam)
  modes.append(f'{times[j]:.1f}s–{times[j+1]:.1f}s — '+(f'CUT {j+1}' if len(shots)>1 else '唯一连续镜头')+'：'+desc+'。')
  if j<len(shots)-1:modes.append(f'{times[j+1]:.1f}s HARD CUT')
 blocks['生成规格']=f'片段 {n:02d}/{total:02d}；{len(shots)} 个镜头；总时长 {dur} 秒；16:9。'
 blocks['镜头模式']='\n'.join(modes)
 blocks['光学与景别']='\n'.join(lenses)
 blocks['摄影机']='\n'.join(cams)
 # Single source of truth for each character's support point and direction.
 items=[];initial=[]
 seen=set()
 startskip={t for f,t in trans(r)}
 for c in r['codes']:
  if c in startskip:continue
  name=names(c)
  if name in seen:continue
  seen.add(name);x,y,z,facing,pose=m['start'][c]
  if c in ('B','M'):pose=pose.replace('左肩','右肩')
  items.append(f'{name}：{loc(x,y)}，面朝{facing}，离地{z:g}m')
  initial.append(f'{name}位于{loc(x,y)}，支撑面离地{z:g}m，面朝{facing}，{pose}')
 blocks['场地布局']='摄影轴线沿东西，北为场地深处；实景角色与能量驾驶空间分别构图。\n空间坐标：原点=本段场地固定表演区，北=场地深处；'+'；'.join(items)+'。\n场地边界：开阔。'
 if n in (35,55,58):blocks['场地布局']+='\n电磁笼为宽0.9m、高0.5m的网状囚笼，笼门朝南；从南侧正看笼门，左侧为西，左下薄弱网纹位于原点西8.45m南0.25m、离地0.05m。金刚用手指比划方向，不把手伸入带电网束。'
 blocks['首帧／场面调度']='第一帧：'+'；'.join(initial)+'。'
 if n==56:blocks['场地布局']+='\n阿呜不入画；阿呜以狮牙超人形态处在炎狮的独立驾驶空间内。'
 blocks['动作']=f'0.0–{dur-.7:.1f}秒：'+r['action']+f'\n{dur-.7:.1f}–{dur:.1f}秒：结束帧：'+m['end_pose'].replace('炎狮左肩','炎狮右肩')+'。'
 # Dialogue follows reveals, transformations and impacts rather than starting
 # every line at 0.3 seconds regardless of the action it responds to.
 starts={10:3.,13:1.,14:.8,21:3.,22:1.,23:1.4,24:6.2,25:6.2,26:1.5,27:4.,28:7.1,29:6.,30:.8,37:6.,39:6.8,41:.6,43:3.5,45:5.8,47:4.8,48:5.5,49:2.,50:2.3,53:4.,54:3.2,55:3.5,56:.5,57:.5,58:1.5,59:4.5,60:2.8,61:.5,62:2.4,63:3.5,64:5.3,65:2.6,67:3.1,68:5.5,70:3.,71:1.3,72:2.5,73:2.5,76:2.}
 t=starts.get(n,.3);aud=[]
 dd=[d for d in di if r['start']<=d['line_no']<=r['end']]
 for j,d in enumerate(dd):
  if n==77 and j==1:t=3.8
  stop=round(t+d['chars']/3+.12,2)
  if stop>dur-.03:raise ValueError(f'S{n} action/dialogue timing needs {stop}s not {dur}s')
  aud.append(f'{t:.2f}–{stop:.2f}秒，{d["speaker"]}（{d.get("delivery") or "自然语气，普通话，口型对应"}）：「{d["spoken"]}」')
  t=stop+.18
 blocks['声音']='\n'.join(aud or ['本段无对白。'])+'\n环境声为风与远处城市声；脚步、装甲关节、接触和能量音效按动作发生时间同步，不覆盖对白。\n'+MUSIC_LOCK
 # Do not repeat the full action paragraph in performance or invent unseen characters.
 blocks['表演']=r['emotion']+'以本段动作中的视线、肩线、手指与机械目镜变化呈现；对白按声音时间窗完成，不抢掉动作接触的反应。'
 # Emit end-of-shot physical states so movement never silently rearranges the set.
 ends=[];seen=set()
 for c in r['codes']:
  if c in {f for f,t in trans(r)}:continue
  if names(c) in seen:continue
  seen.add(names(c));x,y,z,fa,po=m['end'][c]
  ends.append(f'{names(c)}：{loc(x,y)}，面朝{fa}，离地{z:g}m')
 if len(shots)>1:blocks['光学与景别']+='\n终点人物：'+'；'.join(ends)+'。'
 if n==7:blocks['首帧／场面调度']+='翼刃在棘暴东侧，屋面开裂结构承重尺度匹配20m机甲。'
 if n==8:blocks['动作']=blocks['动作'].replace('棘暴离开的方向','楼体下方的城市方向')
 if n in (53,65):
  # Two simultaneously visible spaces require two independently defined cameras.
  left_l,left_c,_=shot(r,0,['H','M','fixed'],0,3.8 if n==65 else dur)
  right_l,right_c,_=shot(r,0,['M','W','fixed'],0,3.8 if n==65 else dur)
  phase_end=3.8 if n==65 else dur
  split_l=right_l+'\n左屏独立摄影：MS，FOV63°，平视，20m狮牙超人在能量驾驶空间内；左屏机位在狮牙超人南30m、高18m朝北，胸肩与举剑手臂占左半幅。右屏按上述广场机位显示炎狮。'
  split_c=right_c+'\n左屏：起始构图为驾驶室内狮牙超人肩胸与持剑双臂，南侧机位固定、高18m、FOV63°朝北；与右屏同时举剑，目镜与动作同步，结束停稳0.5秒。左右屏为同时发生的两个独立空间。'
  if n==53:
   blocks['镜头模式']=f'0.0s–{dur:.1f}s — 唯一连续镜头：左右分屏同时举剑蓄力，不顺切两者。'
   blocks['光学与景别']=split_l;blocks['摄影机']=split_c
  else:
   l2,c2,_=shot(r,1,['M','W','fixed'],3.8,dur)
   blocks['镜头模式']='0.0s–3.8s — CUT 1：左右分屏同时蓄力齐喊。\n3.8s HARD CUT\n3.8s–8.0s — CUT 2：广场外部炎狮迎击下劈。'
   blocks['光学与景别']=split_l+'\n'+l2;blocks['摄影机']=split_c+'\n'+c2
 if n==24:blocks['首帧／场面调度']+='狮牙超人装甲是4.5秒之后才完成的目标形态；初始只有普通阿呜，不出现第二个巨人。'
 if n==77:
  # Dedicated insert is necessary for the cause of the final cry.
  blocks['动作']='0.0–2.0秒：阿呜低头寻找游戏机。\n2.0–3.5秒：插入画面，原尺寸游戏机盒在阿呜脚边东1.2m，被压扁，封面图案皱裂。\n3.5–7.3秒：切回阿呜，他看见盒子，眼睛睁大后惨叫；四只小机甲缩回背包。\n7.3–8.0秒：结束帧阿呜抱包看扁盒，嘴张大、肩膀垮下。'
  blocks['生成规格']=f'片段 {n:02d}/{total:02d}；3 个镜头；总时长 8 秒；16:9。'
  blocks['镜头模式']='0.0s–2.0s — CUT 1：阿呜找盒子。\n2.0s HARD CUT\n2.0s–3.5s — CUT 2：扁盒插入特写。\n3.5s HARD CUT\n3.5s–8.0s — CUT 3：阿呜惨叫。'
  l1,c1,_=shot(r,0,['A','M','pan'],0,2);l3,c3,_=shot(r,2,['A','C','push'],3.5,8)
  blocks['光学与景别']=l1+'\nCUT 2：ECU，FOV 38°，俯拍约55°，镜头高度0.55m，焦点锁定被压扁的游戏机包装盒。\n机位坐标：原点东1.2m南0.35m，高0.55m，镜头朝北。\n'+l3.replace('CUT 3','CUT 3')
  blocks['摄影机']=c1+'\nCUT 2：机位在盒子南侧向北俯拍，起始构图盒子压扁的折痕位于画面中央，固定机位、固定FOV；结束构图停在裂开的封面，停留0.3秒。\n'+c3
 if n==46:
  for heading in ('场景背景','动作'):blocks[heading]=blocks[heading].replace('炎狮持烈焰剑稳稳挡在囚笼前','炎狮在囚笼西侧远处持烈焰剑戒备').replace('炎狮持剑挡在笼前','炎狮在囚笼西侧远处持剑戒备')
 if n==48:blocks['动作']+='火焰冲击波在巨物胸肩高度约10m化解爪网，离开地面小囚笼。'
 if n==27:blocks['动作']+='棘暴先向南绕开炎狮的身体占地，再沿空地向西，结束到达原点西4m南12m；不是停在炎狮东侧。'
 if n==30:blocks['动作']+='棘暴边威胁边绕到囚笼远侧站定，脚步避开囚笼本体。'
 return '\n\n'.join(h+'\n'+blocks[h].strip() for h in heads)+'\n',images

if __name__=='__main__':
 cc=continuity();B.stage('06',{'segments':cc})
 pp=[];aa={}
 for r,s in zip(rows,segs):
  text,assets=compile(r,len(rows));rel=f'prompts_v18/S{r["id"]:03d}.txt';p=DIR/rel;p.parent.mkdir(exist_ok=True);p.write_text(text,encoding='utf-8')
  pp.append({'segment_id':r['id'],'dialogue_ids':s['dialogue_ids'],'characters':s['characters'],'prompt_file':rel,'self_check':'固定场景地图、逐段摄影主体与支撑点、独立审核待完成'})
  aa[f'S{r["id"]:03d}']=assets
 B.save(DIR/'assets.json',aa);B.stage('07',{'prompts':pp});print(B.P.run_qc(B.RUN))
