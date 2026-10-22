"""EP11 authored production plan; serializes model-authored decisions into pipeline inputs."""
from pathlib import Path
import sys,json,re,math,copy,datetime
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from mecha_tools import pipeline as P
from mecha_tools.script_parser import cjk_len
RUN='EP11_PRODUCTION_V1'
AS=Path(r'K:\KS4\04_assets\EP11')
SCRIPT=ROOT/'episodes/EP11/script/EP11_production.txt'
DIR=ROOT/'output/runs'/RUN
WHO='Codex 当前主代理（EP11导演生成者，外部模型导入）'
def save(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def asset(name):return str(next(AS.rglob(name)))
# Each row is an authored dramatic unit, not an equal-duration splitter.
# start,end,seconds,cast,visible action,camera intent,emotion
PLAN='''
8|10|10|J Y|暮色中的宽阔废楼顶层，棘暴双爪捏扁护栏；翼刃在后方捻着暗紫晶石，黑晶能量从指缝跳动。|沿屋顶边缘低位推进到被捏弯的护栏，棘暴手部与城市楼群形成巨大尺度对照。|烦躁
11|11|6|J Y|棘暴扭腰回身，右拳砸中身侧混凝土柱；柱面蛛网裂纹扩展，碎石落到屋面，翼刃不动。|从拳头蓄力的侧面中景切到撞击点，跟住石屑落地。|暴躁
12|13|15|Y J|翼刃抬起捻着暗紫晶石的手，以平稳节奏说话；棘暴在远侧收回拳头，裂柱粉尘下沉。|从晶石近景缓慢拉开到翼刃胸像，翼刃以指尖细动作压住棘暴的暴躁。|冷静
14|14|9|Y J|翼刃转动晶石，晶体表面黑暗纹理闪过，话尾稍顿，目光掠过城市。|越过晶石边缘看翼刃侧脸，景深把城市压成暮色灯点。|算计
15|16|12|J Y|棘暴背部绿色棘板逐节绷起，双爪摊开质问翼刃，黑暗能量沿肩甲流动。|从棘暴爪刃上移到胸肩，保留翼刃的冷静侧影作反差。|愤怒
17|19|15|J Y|棘暴指向城市痛斥阻碍；翼刃平静回应，棘暴压住他的话尾粗暴打断。|同侧双人中景转向棘暴的反应，停在两种性格的对峙。|冲突
20|21|8|J Y|棘暴从屋顶边缘蹬地跃下，重力带他沿楼体下坠并出画；翼刃留在边缘收起晶石，嘴角微扬。|屋顶侧面的宽镜先看清起跳与离开，再切翼刃的静止轮廓。|分裂
22|22|13|Y|翼刃俯看棘暴离开的方向，压低声线自语，拇指轻划收起晶石的位置。|暮色中的侧面近景轻推，眼部冷光与暗处半张脸形成秘密感。|阴谋
23|23|6|Y|翼刃微抬下巴，笑意收敛，目光停在远处楼群阴影。|从翼刃侧脸略向城市横移，话尾留一秒不动。|悬念
28|29|15|A|白天玩具店门口，阿呜左看右看，竖起衣领遮半张脸溜入店内，握拳盘算攒下的钱。|从店门外跟入入口侧面，转到阿呜压不住笑的面部。|期待
30|32|8|A|阿呜看着柜台里的游戏机眼睛发亮，转身时忽然发现货架中央的狮牙超人手办，脚步急停。|视线从游戏机盒横移到红金手办，再切阿呜亮起来的眼睛。|惊喜
33|34|10|A|阿呜确认无人注意，模仿手办摆变身姿势再挥拳，左右端详自己，得意挑眉。|半身侧面跟随抬臂，轻微绕到货架侧，保留手办与真人同框比较。|自恋喜剧
35|36|13|A K|阿呜背包拉链自行滑开，橙白裂空的20cm小脑袋钻出缝隙，抬头揶揄；阿呜身体一僵。|先近拍拉链的异常运动，再从背包口高度看裂空说话和阿呜回头。|吐槽
37|38|10|A K|阿呜脸红，双手捂住背包口，低声责问裂空；裂空用手顶着包沿露出眼睛。|阿呜肩后近景俯看背包，焦点由慌乱的手切换到尴尬表情。|慌乱
39|40|13|A R G L K|20cm雷犀从阿呜左口袋探头，金刚从右口袋探头，炎狮站稳左肩；雷犀盯着货架小猫挂件发问。|从阿呜口袋高度缓慢上摇到肩头，五个角色各有明确支撑点，货架小猫处于雷犀视线前方。|好奇
41|42|12|A R G L K|雷犀向柔软小猫挂件伸出短手，金刚看着手办一本正经评价比例，并把责任推给炎狮。|双口袋小机甲的近景横移到金刚，再上切肩头炎狮被点名的反应。|一本正经的吐槽
43|45|11|A L R G K|炎狮在阿呜肩头挺胸辩解，双脚压在肩部衣料上；阿呜气得脸涨红，刚想训斥。|肩头低位近景突出炎狮理直气壮，再切阿呜被打断前的张嘴表情。|争辩
46|47|6|A C L R G K|店员从柜台一侧走近，微笑询问；阿呜回头僵住，肩头和口袋里的迷你机甲同时收紧身体。|越过阿呜背包看接近的店员，再切阿呜绷直的脖子。|被发现的惊吓
48|49|10|A C L R G K|阿呜快速把雷犀金刚裂空拢进背包，把炎狮塞入口袋，对店员挤出僵硬笑，结巴指向游戏机。|稍宽半身镜看清四个玩具的去向，再推近僵硬笑脸。|慌张掩饰
50|50|7|A C L R G K|店员狐疑地看两眼后转身取游戏机，阿呜松气；口袋里的炎狮趁店员转身钻进背包，四只迷你机甲挤成一团。|柜台侧面目送店员后切背包内部玩具尺度近景，四个头挤在包口下方。|松气喜剧
55|58|9|J P|白天广场，黑色能量击断路灯，棘暴从高处落地，双脚重砸石板；路人惊叫逃散，一人跌倒后被同伴拉起。|街角低位广角看落脚冲击，再切人类高度的奔逃反应，灯柱朝空地倒下。|危险骤至
59|61|13|J P|棘暴仰头大笑，挥爪打出黑色爪风撕碎空店铺玻璃；人群绕过碎片向巷口撤离。|从碎玻璃前景低位仰拍巨大棘暴，缓慢后拉展示店铺受损与撤离路线。|威胁
62|64|8|A L J P|阿呜抱着游戏机盒出店门，被冲击波晃退半步；炎狮先从背包转入口袋后探头，看见棘暴催促变身，阿呜露出左腕手环。|人类高度近景看盒子摇晃与肩部反应，焦点落到发光手环。|责任唤醒
65|67|9|A H L|阿呜把人类尺寸背包与游戏机盒放在店门内侧安全角，炎狮落到地面；手环金光包覆阿呜，红金装甲逐片锁合并巨大化为20m狮牙超人，随后抽剑发令。|手环特写切低位远景，建筑窗格逐渐变小衬出20m变身完成，包与盒保持原大。|英雄登场
68|70|9|L B H J|20cm炎狮立在广场空地，受烈焰剑激活光照；红金装甲分展开锁定为20m巨大机械雄狮，前爪亮火，低吼朝棘暴压低身躯。|贴地看微型爪部落定后拉远，巨大的前爪与普通路灯构成尺度对照。|迎战
71|72|15|B J H|炎狮兽形后腿蹬地短扑，前爪撞上棘暴交叉爪刃，火星四溅；四爪落地后压住地面，棘暴抵着爪子讥讽。|侧面双巨物中远景横移，清楚呈现预备、撞击、着地、角力。|压迫
73|75|9|B J H|棘暴虚晃两招侧身绕过炎狮，朝狮牙超人方向踏步突进；炎狮转头惊愕，尾部装甲随重心回摆。|广场高位斜俯镜把三者站位连起来，再切炎狮转头的反应。|目标转移
76|78|9|H J K R G P|狮牙超人示意最后两位路人逃向巷口，棘暴掌心发射黑色电磁网；店门边原尺寸背包拉链被顶开，三只20cm伙伴跃出呼喊。|先看巷口和巨大英雄的比例，再切背包口三只小机甲冲出的急促近景。|救援迫近
79|80|9|H J K R G|三只20cm伙伴跃到狮牙超人脚踝侧，合力顶推；狮牙超人感到推力顺势侧移重心避开网缘，三小只因前冲惯性被收缩电磁网裹住落地，阿呜回身惊呼。|脚踝与小机甲低位近景看接触，切宽镜确认巨人侧移和网罩小伙伴的结果。|舍身救助
81|83|13|J H K R G B|路人已撤离，棘暴俯看地面囚笼狞笑，抬爪向狮牙超人索要晶石；狮牙超人握剑咬牙。|从地面电磁笼升至棘暴俯视的头部，再切狮牙超人紧握剑柄的手。|人质危机
84|87|11|B H J K R G|炎狮掉头跑回，四爪刹停在狮牙超人与囚笼前，低压肩背发出威胁；棘暴亮出双爪冷笑。|侧面远景看清狮子挡住攻击路线，再从肩甲高度看双方对峙。|护卫
88|88|8|J B H K R G|棘暴蹬地短跃，爪刃连挥压下；炎狮侧步闪避，肩侧和背甲被擦出数条深划痕，双方落地站稳。|侧面跟拍爪路，撞击处短切火星与刮痕，落地镜显示承重。|受伤
89|90|10|K R G|电磁笼内，裂空贴着网边快速挪动，伸手碰网被电流弹回；他仰头叫骂，雷犀拉住他的手臂。|地面玩具尺度的近景沿网格横移，电流在裂空指尖与网面接触处闪开。|愤怒
91|91|9|R K G|雷犀扶稳裂空，抬头朝远处炎狮喊话，提醒守住路人的撤离通道；三只伙伴保持20cm。|囚笼内仰拍雷犀，远处空巷口虚化显示保护目标，镜头不添回人群。|克制担当
92|94|8|G K R|金刚蹲在电磁笼底，用手追踪电流纹路，看出门左下角能量薄弱；裂空和雷犀收住动作围过来。|贴地微距沿电流走到左下弱点，再切金刚有把握的蓝色目镜。|发现机会
99|100|9|J B H K R G|棘暴又逼近炎狮一步，抬爪压低声音威胁；炎狮肩背伤痕清楚，四肢分开承重。|低位侧面推进棘暴与炎狮之间的空隙，停在爪刃压来的方向。|危机升级
101|102|8|J B H K R G|棘暴沉肩蓄力重拳砸中炎狮侧甲，炎狮被动掀起滑落地面，撞出浅坑；狮牙超人喊他的名字。|侧面宽镜保留出拳与落点，镜头随冲击向地面下沉。|重创
103|106|10|J B H K R G|棘暴迈向坑边举爪，黑暗能量聚在刃尖；狮牙超人持烈焰剑冲来喝止，身体前倾拦截。|坑边斜侧远景看距离缩短，切狮牙超人加速的坚定眼部。|冲动保护
107|109|8|J B H K R G|棘暴反手甩出能量波击中同为20m的狮牙超人，冲击使其向后翻滚停在电磁笼旁；三小只惊呼，狮牙超人用手撑地。|沿能量波的侧方向跟拍，落地后用地面近景看巨大手掌和小囚笼。|失势
110|111|8|J B W H K R G|棘暴再举爪对准无力起身的炎狮，20m紫色机械狼掠入攻击线，射出一道激光迫使棘暴后退收爪。|从爪下炎狮切到横向冲入的狼影，紫光只逼退敌人，不替炎狮继续主战。|意外救场
112|114|13|J B W H K R G|棘暴盯着机械狼质问；炎狮撑着坑边爬起，伤甲摩擦掉灰，朝狼影询问立场；狼影不回头。|三角站位的宽镜交代敌我，再切炎狮困惑的目镜与狼影背影。|疑惑
115|116|7|W B J H K R G|狼影冷瞥棘暴，蹬地跃向邻楼，在屋顶落稳后收住攻势；炎狮抬头停住，没有追上。|横向跟住狼影起跳与屋顶着地，再回到炎狮停在地上的反应。|悬而未决
117|118|11|H G K R B J|狮牙超人伏低身体与笼中的金刚对上目光，轻点头后撑地起身，高举烈焰剑呼唤炎狮转换形态。|地面小机甲视角看巨大英雄俯身，再拉开看举剑的完整预备。|信任与反击
119|119|8|B M H J|炎狮四足紧贴地面，脊背与肩甲展开，前腿旋转成为双臂，后腿伸直锁定；胸甲合拢成人形炎狮机甲，烈焰剑就位。|侧面中远景缓慢绕移，让机械关节展开、旋转、锁定和20m目标形态可读。|重整
120|122|12|H M J|金光形成通向炎狮的能量驾驶空间，狮牙超人以20m已定形态进入同步光域；红银人形驾驶室内他握拳宣告反击，外部炎狮机甲站稳。|先外部宽镜看到进入光域，切人形驾驶室肩部近景，不用普通座椅暗示缩小。|振作
123|124|8|J M H|棘暴望着炎狮机甲不屑一笑，双爪开合，炎狮持烈焰剑稳稳挡在囚笼前。|从棘暴爪刃前景慢推到冷笑的面甲，远端红金机甲保持戒备。|轻敌
129|131|10|J M H|棘暴连续挥爪形成黑色压制爪网；驾驶空间里狮牙超人伸手握住烈焰剑，左右挥动发出指令。|外部侧面看爪网逼近，切驾驶室同方向挥剑的上半身动作。|反击准备
132|134|9|M J H|炎狮双脚承重，腿部推进器沿地面喷出光焰助推，双手挥剑炸开火焰冲击波，黑色爪网粉碎；棘暴踉跄一步又冷笑。|沿地面跟拍推进脚步，再切广场侧面宽镜看火焰吞没爪网。|短暂优势
135|136|8|J K R G M|棘暴快速侧移到电磁笼旁，爪刃悬在小伙伴头顶上方，以人质再度威胁。|囚笼地面视角仰看20m棘暴的爪刃，然后切他的胁迫表情。|再次要挟
137|139|8|J K R G M|棘暴指尖黑电击向笼网，电流增强，三只迷你伙伴痛叫趴倒，甲片迸出细碎电花；棘暴伸出空爪索要晶石。|玩具尺度近景看网格与甲片接触，切俯视笼子的巨爪，避免人体伤害表现。|伙伴受苦
140|141|8|H M|人形驾驶空间里，狮牙超人收紧握剑的双手，咬牙发令；炎狮外部目镜亮起。|驾驶室前侧近景轻推，握剑关节与紧绷肩线传达决心。|愤怒转决断
142|145|9|M H|炎狮握紧烈焰剑担忧伙伴；驾驶室狮牙超人坚定回应，炎狮目镜闪光答应，双手重新握稳。|外部胸像与驾驶室半身同侧切换，回应后停在机甲点头。|信任
146|147|7|H M|分屏画面左侧是人形驾驶室内举剑的狮牙超人，右侧是广场上举起烈焰剑的炎狮，两者同步蓄力齐喊。|左右分屏各用前侧中景，剑尖留出上方空间，金色能量同时聚向刃口。|共鸣
148|150|8|M J K R G|炎狮挥剑释放金色火焰剑光，冲向棘暴与囚笼所在的区域；棘暴吃惊抬爪护胸并后退，让开攻击线。|侧面高位宽镜看剑光前进路线，切棘暴后撤的脚与裂开的石板。|诱敌
151|154|8|M K R G J H|炎狮右脚踏前、屈膝沉身，持续挥剑把尚连着剑刃的火焰弧压低，准确切中笼门左下角弱点，避开笼内三小只；网束逐根崩断。|低位看踏步转腕，再切玩具尺度的弱点特写，金光穿过空隙后网格化为光点。|战术揭晓
155|155|6|J M|棘暴看着破开的笼门愕然，双爪停在胸前，目镜张大。|短促推近棘暴的侧脸，留出一句话后的僵住停顿。|惊愕
156|157|9|H M|人形驾驶室内，狮牙超人叉腰得意地笑，稍抬下巴，烈焰剑斜向身侧避开身体。|驾驶室前侧半身镜微微拉开，让叉腰的得意姿势完整可读。|计谋得逞
158|160|9|H G K R|短闪回：被击退后的狮牙超人用手撑地，俯身靠近囚笼；金刚凑到网边，指明笼门左下角薄弱位置，巨人目镜闪过理解的光。|金刚肩旁近景看他指向弱点，切巨大英雄俯身听取消息的侧面，不改变二者尺寸。|解释伏笔
161|164|12|K F R G J|回到白天战场，笼网消散，三小只落地分散；裂空展开橙白机翼变成20cm迷你飞机，升到棘暴头侧盘旋，一边嘲讽。|地面近景看落稳和机翼锁定，再跟随迷你飞机上升到棘暴头部外围。|解困反攻
165|167|11|R G J F|雷犀和金刚向棘暴两脚分开，雷犀贴地踢出石子与小碎片打向膝后关节缝，棘暴腿部动作被轻微干扰。|贴地跟拍20cm雷犀的快速步点，再切石子撞上巨甲关节缝的微火星。|机智干扰
168|169|7|G R J F|金刚点头回应，趁棘暴抬脚冲到脚踝侧顶撞关节边缘，立刻侧跳退开；棘暴为避开脚边小机甲连续调整落脚。|脚踝高度侧面近景看撞击接触与撤出，巨大脚掌迟疑落下，不能把金刚放大。|灵活协作
170|171|5|H M|驾驶室内狮牙超人看向外部战况，兴奋地轻蹦落稳，握拳称赞伙伴。|前侧半身短推，落地动作与握拳反应同镜完成。|鼓舞
172|173|10|J M F R G|棘暴挥爪抓不到盘旋小飞机，脚边干扰令他失去节奏；他仰头咆哮，背部绿色棘板立起，黑晶能量凝成巨大棘龙虚影。|由脚边小机甲上摇到巨大的棘龙轮廓，虚影与棘暴肩甲方向一致。|暴怒蓄力
174|175|8|J M F R G|棘龙虚影与棘暴身体重合，棘暴压肩猛冲，脚步震碎地砖，炎狮稳稳屈膝握剑等待时机；小伙伴退开冲撞路线。|侧向长距离跟拍棘暴重步冲锋，切炎狮前爪式双足蓄力的站姿。|决战迫近
176|178|8|M H J|分屏显示炎狮机甲与驾驶室狮牙超人同向持剑齐喊，金色能量汇入烈焰剑，炎狮双手迎着冲撞狠狠下劈。|两者中近景同步举剑，切广场斜侧远景看下劈与敌人冲线相交。|决胜
179|179|8|M J|金色剑光与棘龙虚影碰撞，火焰沿棘暴装甲表面散开，棘暴被动后滑，双爪插地拉出长痕并稳住身体。|侧面宽镜看撞击与后滑全程，再低位跟到爪刃犁地停止。|力量释放
180|181|6|J M|棘暴撑地爬起，扫视脱困伙伴与炎狮，恼怒地扔下狠话，黑晶能量渐弱。|棘暴前侧中景由低向上抬，保留爪痕与碎甲灰尘。|败退
182|183|10|J M|棘暴蹬地跃上旁边楼顶并落稳，居高临下瞪着炎狮，隔风喊出最后威胁。|从广场远景看完整起跳与楼顶着地，再切屋顶边缘轮廓。|不甘
184|184|7|J W|棘暴在楼群间数次短跃，每次踩实屋面后再起跳，离开城市轮廓；远处屋顶的机械狼缓缓后退入阴影。|城市中远景横移目送棘暴，再切狼影无声退场的侧面。|余波
189|191|13|Y|白天隐蔽楼顶，20m翼刃从结构阴影中走出，捻动暗紫晶石，俯看广场后自问狼影的打算。|从楼顶承重结构后横移露出翼刃，慢推至指尖晶石与面甲。|试探
192|193|7|Y|翼刃看着晶石，嘴角式面甲轻扬，收拢手指，冷静说出棋子之意。|晶石近景切翼刃冷光目镜，话尾保持静止。|布局
198|200|10|A|夕阳广场，工程车在远处修补碎石板；阿呜恢复1.4m普通学生形态，抱着背包坐在店外矮台边，望着店铺松气。|人类高度的广场宽镜缓推到阿呜，工程车辆保持正常人类比例。|放松
201|202|7|A L K R G|四只20cm迷你伙伴从背包口探头，炎狮望着狼影离开的楼顶沉默；阿呜用食指轻戳他的肩甲询问。|背包口近景上移到阿呜与炎狮的目光，手指接触只轻推小装甲。|关心
203|204|11|A L K R G|炎狮抬头说出狼影身上犼的能量反应，阿呜低头回应他曾经救人，另外三只安静听着。|阿呜侧面与背包口之间的同侧双人近景，焦点按发言交替。|迟疑
205|206|12|A L K R G|炎狮先点头又摇头，两手抓住包沿，抬眼看向远处楼顶，说不清狼影立场，话尾停顿。|从包沿短手缓推到炎狮红金面甲，阿呜下巴在后景柔焦。|担忧
207|208|14|A L K R G|阿呜把背包抱稳，拍掉短裤上的灰站起来，尝试用妈妈查零花钱的玩笑结束担忧。|矮台侧面中景跟随阿呜站起，肩线放松，四个小脑袋随背包轻晃。|回归日常
209|211|8|A L K R G|阿呜突然低头找游戏机，视线停在不远处被压扁的原尺寸包装盒上，呆住后惨叫；四个小机甲齐齐缩回包口。|先阿呜视线下移，再插入扁盒近景，最后推到阿呜张大嘴的崩溃表情。|结尾反差笑点
'''

SPECS={
'A':('阿呜::普通儿童形态','阿呜','普通儿童形态',1.4,'阿呜_戴手表版.png','棕色刺状短发，白色无袖连帽衫罩蓝色上衣，蓝色短裤，红白运动鞋，左腕红色手环','阿呜，棕色短发，白色，手环'),
'H':('阿呜::狮牙超人形态','阿呜','狮牙超人形态',20,'狮牙超人_拿武器.png','狮牙超人红金头盔与红金装甲，黑色贴身战衣，青色目镜和胸部发光纹，持烈焰剑','狮牙超人，红金，黑色，烈焰剑'),
'L':('炎狮::迷你人形态','炎狮','迷你人形态',.2,'炎狮_迷你人形态.png','炎狮红金狮鬃头甲、青色目镜、胸前青色核心，短小红金四肢；20cm玩具机甲，不持巨大武器','炎狮，红金，青色'),
'B':('炎狮::巨大兽形态','炎狮','巨大兽形态',20,'炎狮兽.png','炎狮红金机械雄狮，金色鬃甲、银色背刃、青色目镜与胸侧核心，四足承重，长尾末端金刃','炎狮，红金，四足'),
'M':('炎狮::人形机甲','炎狮','人形机甲',20,'炎狮_机甲拿武器.png','炎狮人形机甲，红金狮鬃头甲，青色目镜与胸口核心，厚重肩甲、红金双腿，双手持烈焰剑','炎狮，红金，烈焰剑'),
'J':('棘暴::人形机甲','棘暴','人形机甲',20,'棘暴_机甲.jpg','棘暴灰褐厚重机甲，绿色棘龙帆状背甲和青绿核心，粗大双腿、双手重型爪刃，黑晶能量沿甲缝流动','棘暴，绿色，爪刃'),
'Y':('翼刃::人形机甲','翼刃','人形机甲',20,'翼刃_机甲.png','翼刃蓝紫色修长机甲，青色胸口核心、尖角头甲与折叠翼甲，动作冷静，指尖持暗紫源能晶石','翼刃，蓝紫色，晶石'),
'W':('狼影::巨大兽形态','狼影','巨大兽形态',20,'狼影_兽形机甲.png','狼影紫色机械狼，金色关节与爪尖，青色狭长目镜，分段紫色背甲与尾刃，四足姿态','狼影，紫色，四足'),
'K':('裂空::迷你人形态','裂空','迷你人形态',.2,'裂空_大机甲版.png','裂空20cm橙白色迷你机甲，青色目镜、橙色机翼肩背、白色四肢，按人形结构缩至玩具大小，不带巨大弓箭','裂空，橙白色，青色'),
'F':('裂空::迷你飞机','裂空','迷你飞机',.2,'裂空飞机_迷你版.png','裂空20cm橙白色迷你飞机，尖鼻机头、橙色展开机翼、白色腹甲、青色驾驶窗，保持裂空身份','裂空，橙白色，机翼'),
'R':('雷犀::迷你人形态','雷犀','迷你人形态',.2,'雷犀_大机甲版.png','雷犀20cm黄色迷你机甲，青色目镜与胸前绿色晶体，犀角头甲、宽方肩与短腿，不携巨大盾炮','雷犀，黄色，犀角'),
'G':('金刚::迷你人形态','金刚','迷你人形态',.2,'金刚_人迷你.jpg','金刚20cm蓝黄迷你机甲，猩猩轮廓，宽大蓝色前臂、青色目镜，黄色肩胸装甲，动作沉稳','金刚，蓝黄，青色'),
'C':('店员::日常','店员','日常',1.65,'E11玩具店店员.jpg','店员年轻人，橙色帽子与橙色短袖制服，蓝色挂绳工牌，黑色长裤','店员，橙色，工牌'),
'P':('路人::群像','路人','群像',1.65,'一堆通用路人.jpg','路人为人类成人与儿童群像，现代便服，正常人类比例；临时成人高度约1.65m','路人，便服')}

def setup():
 states={}
 for code,(sid,ch,form,h,img,desc,tokens) in SPECS.items():
  st={'character':ch,'form':form,'aliases':(['狮牙超人'] if code=='H' else [ch]),'identity':{'value':desc,'source':'本集实传参考图与用户确认'},'colors':{'value':desc,'source':'本集参考图'},'features':{'value':desc,'source':'本集参考图'},'reference_image':{'status':'AVAILABLE','path':asset(img)},'provisional_size':{'height_m':h,'provisional':code in ('C','P'),'approved':code not in ('C','P'),'source':'用户确认' if code not in ('C','P') else '临时场面调度'},'relative_scale':{'relative_to':'阿呜::普通儿童形态','ratio':h/1.4},'joints':{'value':'机械转轴、铰链与承重关节' if code not in ('A','C','P','H') else '正常人形关节','source':'参考图'},'weapons':{'value':'烈焰剑' if code in ('H','M') else '按当前形态参考与剧本'},'damage':{'value':'动态伤痕按剧本逐段传递'},'transform_lineage':{'value':'迷你20cm与巨大20m分别注册；阿呜1.4m变身20m'},'required_tokens':tokens.split('，')}
  if ch=='炎狮':st.update(can_fly=False,no_fly_names=['炎狮','炎狮神将','机械雄狮'])
  states[sid]=st
 save(ROOT/'episodes/EP11/config/states.json',{'_meta':{'scale_root':'阿呜::普通儿童形态','source':'用户确认与本集参考图'},'states':states})
 rows=[]
 for row in PLAN.strip().splitlines():
  a,b,d,cast,act,cam,emo=row.split('|');rows.append(dict(start=int(a),end=int(b),seconds=int(d),codes=cast.split(),action=act,camera=cam,emotion=emo))
 # Final dialogue L205 originally embedded in action is now separately parsed;
 # long turns only receive paragraph breaks, all spoken content is preserved.
 manual={'dialogue_overrides':{},'implied_dialogue':[],'events':[],'notes':['用户已批准比例与同一武器；惯用镜按参考重做。生产文本仅拆长句自然停顿、分离结尾嵌入对白；SOURCE_MAP保留原段落映射。']}
 for j,r in enumerate(rows,1):
  sc=1 if r['start']<28 else 2 if r['start']<55 else 3 if r['start']<99 else 4 if r['start']<129 else 5 if r['start']<189 else 6 if r['start']<198 else 7
  r.update(id=j,scene=sc)
  manual['events'].append({'scene':sc,'type':'喜剧' if sc in (2,7) else '战斗' if sc in (3,4,5) else '悬念','line_nos':list(range(r['start'],r['end']+1)),'summary':r['action'],'anchor_term':r['action'][:4]})
 save(ROOT/'episodes/EP11/config/baseline_manual.json',manual)
 P.build_baseline('EP11',str(SCRIPT),str(ROOT/'episodes/EP11/config/baseline_manual.json'),str(ROOT/'episodes/EP11/config/states.json'))
 if not DIR.exists():P.init_run(RUN,episode='EP11',script=str(SCRIPT),scope='full')
 save(DIR/'AUTHORED_PLAN.json',rows)
 return rows

def stage(num,data):
 from mecha_tools.stages import resolve
 name=resolve(num);pk=P.export_packet(RUN,name)
 doc=dict(stage=name,run_id=RUN,input_packet_sha256=pk['packet_sha256'],generator={'who':WHO,'mode':'external_model_import','generated_at':P.now(),'seed':None,'temperature':None},**data)
 path=DIR/'outputs'/f'{name}.json';save(path,doc)
 result=P.import_stage(RUN,name,str(path),WHO)
 if not result['ok']:raise RuntimeError(json.dumps(result,ensure_ascii=False))
 print(name,'imported',flush=True)

def produce(rows):
 b=P.baseline('EP11');di=b['dialogue'];states=P.states_of(RUN)['states']
 scenes=[]
 goals=['反派急躁行动与翼刃观察狼影的布局形成伏笔','阿呜买游戏机被四个玩具伙伴打乱计划','保护市民转成人质困局，金刚发现网的弱点','狼影救场即走，阿呜与炎狮重新建立反击信任','以虚晃斩击救出伙伴，协同击退棘暴','翼刃将狼影视为可利用棋子','恢复日常仍留狼影疑问，以压扁游戏机收喜剧尾']
 for sc in range(1,8):
  rr=[r for r in rows if r['scene']==sc]
  scenes.append({'scene':sc,'summary':goals[sc-1],'dramatic_goal':goals[sc-1],'beats':[{'line_nos':list(range(r['start'],r['end']+1)),'beat':r['action']} for r in rr]})
 stage('01',{'episode_summary':'阿呜买游戏机时被棘暴袭击打断，三位迷你伙伴救人被困。狼影短暂救场不表态，阿呜与炎狮设法解网，协力击退棘暴，最后发现游戏机被压坏。','scenes':scenes,'problems':[{'severity':'中','line_nos':[50,62],'evidence':'原文炎狮先入口袋、随后书包内四个、出店又从口袋爬出。','suggestion':'在店员转身后添加可见的口袋至背包、出门前背包至口袋短动作，只衔接既有状态不改对白。','needs_user_decision':False},{'severity':'中','line_nos':[79,120],'evidence':'用户确定迷你20cm、狮牙超人及巨大机甲均20m；三个玩具推救巨人、巨人进入同高机甲。','suggestion':'救援拍脚踝接触和巨人顺势侧移；驾驶舱采用参考的能量同步空间，内景独立构图，不添加缩小变身。','needs_user_decision':False},{'severity':'低','line_nos':[81,91],'evidence':'街道已经撤空，雷犀仍说先护着路人撤退。','suggestion':'保留原话为保护撤离通道的提醒，镜头不重新增加已撤离人群。','needs_user_decision':False}]})
 stage('02',{'emotional_arc':[{'scene':r['scene'],'line_start':r['start'],'line_end':r['end'],'emotion':r['emotion'],'intensity':5 if '战' in r['emotion'] or '危' in r['emotion'] else 3,'dramatic_function':r['action']} for r in rows],'relationships':[{'a':'阿呜','b':'炎狮','start':'日常互相吐槽','end':'信任战术判断并同步战斗','event_ids':['E41','E54']},{'a':'炎狮','b':'狼影','start':'敌我未知','end':'受救但疑问未解','event_ids':['E38','E39']}],'comedy_beats':[{'event_id':f'E{r["id"]:02d}','mechanism':'英雄身份与玩具尺度／日常愿望反差','timing_note':'保留误会建立与反应停顿，不加快台词'} for r in rows if r['scene'] in (2,7)]})
 per=[]
 for sc in range(1,8):
  ds=sum(d['chars']/3 for d in di if d['scene']==sc);total=sum(r['seconds'] for r in rows if r['scene']==sc)
  per.append({'scene':sc,'dialogue_seconds':round(ds,1),'action_seconds':round(max(0,total-ds)*.78,1),'pause_seconds':round(max(0,total-ds)*.22,1),'total_seconds':total,'basis':'原对白按不快于每秒3字核算，动作时间允许与口播自然重叠，给变身与碰撞留完整预备和落点。'})
 stage('03',{'per_scene':per,'total_seconds':sum(r['seconds'] for r in rows),'deviation_note':'按剧情自然时长，不强制约10分钟；视频实际长度需在下载后复核。'})
 segs=[]
 for r in rows:
  s={'id':r['id'],'scene':r['scene'],'line_start':r['start'],'line_end':r['end'],'seconds':r['seconds'],'dialogue_ids':[d['id'] for d in di if r['start']<=d['line_no']<=r['end']],'event_ids':[f'E{r["id"]:02d}'],'characters':[SPECS[c][0] for c in r['codes']],'emotion':r['emotion'],'dramatic_purpose':r['action'],'camera_intent':r['camera'],'split_reason':'在完整台词自然停顿或可见动作结果处切段'}
  if r['start']==158:s['transition_in']={'kind':'flashback','note':'解释金刚告知弱点的早先时刻'}
  if r['start']==161:s['transition_in']={'kind':'flashback_end','note':'回到笼网破开后的当前战场'}
  segs.append(s)
 stage('04',{'segments':segs})
 stage('05',{'states_used':sorted({s for r in segs for s in r['characters']}),'new_states':{},'amendments':[],'props':['烈焰剑：光剑为同一武器；按持有者参考图','原人类尺寸背包、游戏机包装盒，变身前置于店门内侧','黑色电磁笼，门左下能量薄弱','翼刃未净化暗紫晶石（外观临时文字补充）'],'sets':['本集玩具店及正反打','本集广场玩具店外及反打','本集废楼屋顶与俯瞰：适配20m反派的大型承重结构','本集人形驾驶室：能量同步空间独立构图']})
 cont=[];last={};lastscene=None
 for r in rows:
  start={sid:copy.deepcopy(last.get(sid,{'position':'按本段空间坐标与首帧调度','facing':'朝向对话或攻击目标','holding':'按本段参考造型与剧情持物','condition':'当前已定形态'})) for sid in [SPECS[c][0] for c in r['codes']]}
  end={sid:{'position':r['action'],'facing':'本段动作完成方向','holding':'按本段动作结尾可见持物','condition':('炎狮肩背保留爪痕' if r['id']>=31 and r['id']<72 and sid.startswith('炎狮::') else '已完成本段动作并稳定承重')} for sid in start}
  transitions=[]
  for f,t in [('A','H'),('L','B'),('B','M'),('K','F')]:
   if f in r['codes'] and t in r['codes']:transitions.append({'from':SPECS[f][0],'to':SPECS[t][0],'event_id':f'E{r["id"]:02d}'})
  entry={'id':r['id'],'start_state':start,'end_state':end,'screen_direction':'广场主战轴线东西向，机位保持南侧；驾驶空间单独构图','lighting':'傍晚暖色侧光' if r['scene'] in (1,7) else '白天暖白日光','transitions':transitions}
  if r['start']==158:entry['transition_in']={'kind':'flashback','note':'金刚告知弱点的早先状态'}
  if r['start']==161:entry['transition_in']={'kind':'flashback_end','note':'回到网已破的当前状态'}
  cont.append(entry);last.update(end);lastscene=r['scene']
 stage('06',{'segments':cont})
 cfg=P.cfg_of(RUN);cfg['bound_assets']={c:asset(sp[4]) for c,sp in SPECS.items()};save(DIR/'run.json',cfg)
 prompts=[];assetmap={}
 for r,s in zip(rows,segs):
  text,images=compile_prompt(r,len(rows),[d for d in di if d['id'] in s['dialogue_ids']])
  rel=f'prompts_v1/S{r["id"]:03d}.txt';f=DIR/rel;f.parent.mkdir(exist_ok=True);f.write_text(text,encoding='utf-8')
  prompts.append({'segment_id':r['id'],'dialogue_ids':s['dialogue_ids'],'characters':s['characters'],'prompt_file':rel,'self_check':'逐段创作动作和摄影意图，待程序硬QC与独立导演审阅，不声称成片保证。'})
  assetmap[f'S{r["id"]:03d}']=images
 save(DIR/'assets.json',assetmap)
 stage('07',{'prompts':prompts})
 print(P.run_qc(RUN))

def compile_prompt(r,total,dialogues):
 from mecha_tools.skill_spec import MUSIC_LOCK
 codes=r['codes'];n=r['id'];dur=r['seconds']
 transformed='H' in codes or any(c in codes for c in ['B','M','J','Y','W'])
 # Exact character appearance paragraphs are reused; narrative and camera intention are per-row authored.
 names={c:('狮牙超人' if c=='H' else SPECS[c][1]) for c in codes}
 main=codes[0];height=SPECS[main][3]
 if r['scene']==2:scene='白天，广场玩具店内部，左侧毛绒货架、中央红金超人手办陈列、右侧游戏机与柜台，门口通向广场。';setfile='玩具店.jpg'
 elif r['scene'] in (1,6):scene=('暮色' if r['scene']==1 else '白天')+'，城市边缘废弃大楼顶层，大型混凝土承重核心、宽阔屋面和边缘金属护栏；20m反派以楼层窗格为标尺。';setfile='废弃大楼顶层.jpg'
 else:scene=('傍晚夕阳' if r['scene']==7 else '白天')+'，玩具店外开阔广场，圆形铺砖，玩具店立面与普通人类尺度路灯、长椅形成20m巨物标尺。';setfile='广场玩具店外.jpg'
 images=[];refs=[]
 for c in codes:
  sid,ch,form,h,img,desc,tokens=SPECS[c]
  label=names[c]+'（'+form+'）'
  # Transformation source and target may share character name, but distinct reference identities.
  images.append({'name':label,'path':asset(img)})
  refs.append('{{asset:'+label+'}}：'+desc.replace('棕色刺状短发','棕色短发，发束呈刺状')+f'。形态锁定：{sid}；'+('临时' if c in ('C','P') else '已确认')+f'身高{h:g}m。')
 images.append({'name':'场景','path':asset(setfile)});refs.append('{{asset:场景}}：锁定建筑、铺地、陈列及配色，角色体型遵循本段数值。')
 cockpit=any(x in r['action'] for x in ['驾驶室','驾驶空间','同步光域'])
 if cockpit and len(images)<9:
  images.append({'name':'人形驾驶室','path':asset('人形驾驶室.jpg')});refs.append('{{asset:人形驾驶室}}：红银金属环形结构，蓝色星空状外屏；内景独立拍摄能量同步空间，不添加普通座椅。')
 if len(images)>9:raise ValueError('More than 9 references')
 # The stage is a physical planning map; the named shot focuses on a subset.
 huge=[c for c in codes if SPECS[c][3]>=3]
 pos={}
 for j,c in enumerate(huge):pos[names[c]]=(float(j*24-24),0.)
 if not huge:
  for j,c in enumerate(codes):pos[names[c]]=(j*.45,0.)
 else:
  for j,c in enumerate(codes):
   if names[c] not in pos:pos[names[c]]=(-30+j*.3,-12.)
 # Explicit support positions for miniature shoulder, pocket and bag scenes.
 coords=[]
 for name,(x,y) in pos.items():
  xx=('东' if x>=0 else '西')+f'{abs(x):g}m';yy=('北' if y>=0 else '南')+f'{abs(y):g}m'
  coords.append(f'{name}：原点{xx}{yy}，面朝南')
 target=names[main];px,py=pos[target]
 # Wide staging followed by closer reaction; short action units remain continuous.
 shotcount=1 if dur<=7 else 2
 cut=round(dur*.46,1)
 distance=70 if transformed else 3.8
 camh=8 if transformed else 1.1
 fov=63
 close_dist=26 if height>=3 else 1.5 if height>=1 else .65
 close_h=height*.86
 def location(x,y,h):return f'原点'+('东' if x>=0 else '西')+f'{abs(x):g}m'+('北' if y>=0 else '南')+f'{abs(y):g}m，高{h:g}m，镜头朝北。'
 lens=f'CUT 1：'+('WS' if transformed else 'MS')+f'，FOV {fov}°，镜头高度{camh:g}m，平视，机位在东西主轴南侧，焦点锁定{target}的动作；主体正对镜头方向。\n机位坐标：'+location(px,py-distance,camh)
 mode=f'0.0s–{dur:.1f}s — 唯一连续镜头：'+r['camera'] if shotcount==1 else f'0.0s–{cut:.1f}s — CUT 1：动作建立与空间关系。\n{cut:.1f}s HARD CUT\n{cut:.1f}s–{dur:.1f}s — CUT 2：关键接触与情绪结果。'
 # Camera narrative is authored in PLAN; numeric movements stay small to preserve framing.
 cam=f'CUT 1：起始构图以{target}动作区域为中心；'+r['camera']+f' 机位在南侧，以每秒0.12m匀速向前推进约0.4m；结束构图停在动作接触区域，焦点跟随{target}，结束停留0.5秒，屏幕方向保持东在右、西在左。'
 if shotcount==2:
  lens+=f'\nCUT 2：CU，FOV 38°，镜头高度{close_h:g}m，平视，机位在{target}正前方，焦点锁定{target}的面甲或面部。\n机位坐标：'+location(px,py-close_dist,close_h)
  cam+=f'\nCUT 2：起始构图{target}面部或面甲在画面中央，固定机位、固定FOV，按现场动作转动眼神或目镜；结束构图落在{r["emotion"]}的可见反应上，停留0.6秒，机位不跨越东西轴线。'
 # No quote is rewritten. Slashes in crowd dialogue denote sequential voices.
 audio=[];t=.3
 for d in dialogues:
  spoken=d['spoken'];needed=d['chars']/3+.12
  end=round(t+needed,2)
  if end>dur-.05:raise ValueError(f'S{n:03d} speech exceeds duration: {end}/{dur}')
  audio.append(f'{t:.2f}–{end:.2f}秒，{d["speaker"]}（{d.get("delivery") or "自然语气，普通话，口型对应"}）：「{spoken}」')
  t=end+.18
 if not audio:audio=['本段无对白，口型不作无声说话。']
 lighting='夕阳从西侧斜照，橙暖边光与蓝紫环境阴影分离' if r['scene'] in (1,7) else '日光从西南高处照入，暖白主光与冷色金属反光分离'
 if r['scene']==2:lighting='店内顶棚柔和暖白灯，入口日光作为冷色侧光，皮肤曝光稳定'
 phys='机体承重时重心先下压，脚爪接触有稳定阴影，金属装甲受力产生局部颤动；碎屑沿重力下落。' if transformed else '20cm小伙伴按玩具体积与阿呜形成约1比7高度关系，站肩时双脚压实衣料；手指与背包、口袋接触受力明确。'
 initial='；'.join(coords)+'。'+r['action'].split('；')[0]+'；机体尺寸与普通窗格、门洞及铺砖建立对照。'
 blocks=[('生成规格',f'片段 {n:02d}/{total:02d}；{shotcount} 个镜头；总时长 {dur} 秒；16:9。'),('场景背景',scene+'当下事件：'+r['action']),('当前参考素材','\n'.join(refs)),('场地布局','北为主场地深处，东为右侧建筑立面；摄影轴线沿东西，摄影机位于南侧。\n空间坐标：原点=当前表演区中心，北=场地深处；'+'；'.join(coords)+'。\n场地边界：开阔。'),('首帧／场面调度','第一帧：'+initial),('镜头模式',mode),('光学与景别',lens),('摄影机',cam),('动作',f'0.0–{dur-0.7:.1f}秒：'+r['action']+f'\n{dur-0.7:.1f}–{dur:.1f}秒：结束帧停在本段动作结果，脚爪、手和持物稳定，环境碎屑自然落定。'),('表演',r['emotion']+'通过眼神停顿、目镜亮度、肩线和握拳力度变化表现。'+r['action']),('物理效果',phys),('灯光',lighting+'，PBR涂层高光稳定，不用闪白遮住关键接触。'),('声音','\n'.join(audio)+'\n环境声为风、远处城市声，动作音效依本段动作给出脚步、装甲铰链、接触和能量声；声音不覆盖对白。\n'+MUSIC_LOCK),('风格','高端3D机甲动画电影，稳定机械几何、清晰关节、受控特效；人类面部柔和SSS，儿童冒险与喜剧表演。'),('输出设置',f'720P，16:9，{dur}秒，实时速度，普通话对白，动作与声音同步。'),('正向锁定','本段人物严格使用各自参考图身份、已定形态与尺寸；20m巨大形态不得缩为普通人，20cm迷你形态不得放大；炎狮推进仅沿地面，起跳动作有明确落地。'),('硬性排除','无字幕；无水印；无额外角色；无额外肢体；无错误武器。')]
 return '\n\n'.join(k+'\n'+v for k,v in blocks)+'\n',images

if __name__=='__main__':
 rows=setup();print('Authored segments:',len(rows),'seconds:',sum(r['seconds'] for r in rows))
 if '--produce' in sys.argv:produce(rows)
