"""EP13 authored shot choices, followed by deterministic document serialization.

The keyed shots below are story-specific authoring, not an EP12 template reuse.
No media generation, upload, or paid submission is performed here.
"""
from .director_plan_v1 import C,R,ROOT,envelope,write
from .continuity_v1 import point,bearing
import json,math,hashlib,copy,re

# Each tuple: visible focus, framing, treatment, dramatic action. Camera positions
# are derived from the frozen blocking, with local exceptions explicitly below.
SHOTS={
1:[('g','MS','push','小女孩蹲在湿沙坑边，用蓝铲翻起一小片沙，铲尖碰出紫光'),('g','CU','fixed','紫光映亮女孩眼睛；她歪头发出疑问，手指停在晶石上方，没有捡起')],
2:[('g','MS','track','岸上传来母亲呼喊，女孩回头应答，右手带铲起身向北跑'),('g','WS','pull','女孩离开沙坑；前景紫晶留在原处，周围塑料瓶罐有轻微震动')],
3:[('ado','WS','track','小巴车门打开，三人踏下车；妈妈先向海张开手臂，爸爸护着颈前黑相机'),('a','MS','push','阿呜落足伸懒腰，眯眼迎海风，高兴呼喊；红书包鼓起')],
4:[('a','MCU','fixed','阿呜肩上书包拉链抖动，他侧眼压低肩膀，注意力从海面移向包口'),('l','CU','push','炎狮从阿呜背后包缝挤出头冠，双手扒住包沿严肃训话，包口支撑身体')],
5:[('al','MS','fixed','阿呜摊一只手解释比赛奖品，炎狮头甲不动，目镜从他转向父母'),('do','WS','track','妈妈倚椰树换姿势；爸爸蹲低取景又站起，拍照快门伴随动作；阿呜的指尖从近景指向父母')],
6:[('lrxk','CU','fixed','0至0.5秒三只伙伴从不透明红包口依次探头，与已探头的炎狮凑齐四兽；雷犀6.5秒抬胸说高歌宣言'),('lrxk','CU','push','10.2至11.2秒裂空、金刚、炎狮三双目镜转向雷犀齐声喝止；11.3至12秒雷犀、裂空、金刚把头肩收回不透明包口下，只有炎狮探头')],
7:[('l','MS','track','炎狮蹬包沿，跳到阿呜面南时的东侧左肩，双足压住肩衣后站稳'),('al','MCU','fixed','炎狮叉腰立规矩；阿呜耸另一肩，脸上还留着想去海边的笑')],
8:[('x','CU','push','裂空半身从包口探出，摊开翼肩抱怨任务；炎狮目镜朝他压低'),('a','MCU','fixed','阿呜嘴角扬起又收住，听完抱怨，将手掌抬到胸前准备打圆场')],
9:[('a','MCU','fixed','阿呜抬掌缓和，朝海滩摆手提议放松'),('l','CU','push','炎狮前压重心、双手叉腰拒绝；头冠顶住太阳亮边，面甲固定')],
10:[('do','MS','fixed','父母听见声音回头，爸爸手扶相机，妈妈偏头询问'),('al','MS','track','阿呜急把炎狮接到胸前抱紧，炎狮四肢收拢僵成玩具；阿呜抬眼露出无辜坏笑')],
11:[('alrxk','WS','track','阿呜把已经空出的红包放到北侧椰树根干沙点，四只0.2m机甲已站在他面前，向他排成弧形；不重复从包里跳下'),('a','MS','push','阿呜清嗓，双脚站定抬起手掌，摆出少年队长派任务的架势')],
12:[('ax','MS','fixed','阿呜从胸前抬手指天空，裂空人形仰头回应，翼肩开启'),('f','MS','track','裂空脚部、翼肩折转锁成迷你飞机，保持同一配色和头部标识；机腹离沙2米后翻身飞出')],
13:[('a','MS','fixed','阿呜手掌由天空落向沙地，清楚分配地面任务'),('r','MS','push','雷犀挺胸举拳应答；炎狮点头，迷你金刚目镜飘向椰树')],
14:[('ak','WS','fixed','阿呜指向东侧椰树高枝，金刚循指尖抬头'),('k','CU','push','迷你金刚搭起手掌遮光，点头答应；转身迈出第一步')],
15:[('al','MS','fixed','阿呜面对炎狮摊手交付监督任务；炎狮先挺胸接令'),('l','MS','track','炎狮跳上0.9米低礁石，双足落稳；手搭额前扫看伙伴三条出发路线')],
16:[('f','WS','track','迷你飞机在海滩上方连续两次滚转，翼尖与伞面留出间距'),('f','MS','track','飞机恢复水平飞行，自信抬机头报到；沙地离机腹3米')],
17:[('f','MS','track','裂空穿过两伞间通道，不接触伞布，机体离沙面由3米升到3.5米'),('fv','WS','track','海鸥从侧面掠到飞机前方发嘎声，游客只在远处短抬头；裂空抬机头盯上海鸥')],
18:[('fv','WS','track','海鸥先振翅抢前，裂空后仰蓄势再加速，升至离沙4米'),('f','POV','track','沿飞机前进方向穿过两顶相隔足够宽的伞；最后看见前方海鸥向海侧偏转')],
19:[('r','MS','track','贴沙跟随雷犀小步巡查，左右扫视装认真；看到半埋贝壳后刹住脚')],
20:[('r','CU','push','雷犀用指尖戳花斑贝壳，再蹲到半埋易拉罐边看罐口；身体重心由后脚移到前脚')],
21:[('rc','MS','fixed','螃蟹横移入雷犀视线，两者之间留出一掌宽沙地'),('r','CU','push','雷犀目镜变亮，蹲低举拳宣战，张开的手伸近蟹钳但未被夹')],
22:[('rc','CU','fixed','雷犀手掌顶住蟹钳试力，蟹身横移，钳口合在头甲边缘，不穿透装甲'),('rc','MS','track','雷犀僵一下后拖着悬腿螃蟹踉跄后退，摆臂求饶；蟹钳接触点始终可辨')],
23:[('k','MS','track','金刚已在树脚东侧，中心x为6.42米；手脚朝西交替抓住树皮表面，在树干外侧竖直爬至4米宽枝，身体不入树芯'),('k','MS','fixed','金刚双脚落到树干东伸的宽枝上坐稳，再把上身由西转向南方海面，伸手点评')],
24:[('k','MS','push','金刚先伸展双臂再收成趴姿，头甲贴住宽枝，目镜变暗，四肢有实物支撑')],
25:[('fv','WS','track','飞机追海鸥掠过海面一线，海鸥加速向南方远海飞离活动区'),('rc','MS','fixed','雷犀顶蟹急退，蟹钳夹在头甲边缘'),('k','MS','fixed','单独插入椰树4米宽枝上的金刚，头甲靠枝，目镜昏暗，四肢有树枝支撑'),('al','MS','push','炎狮扫过三处闹剧后扶额转向阿呜，发出质问')],
26:[('a','MCU','push','阿呜拿蓝铲凑近炎狮，夸张伸脖看一眼伙伴们'),('l','CU','fixed','炎狮站在低礁上，用手臂依次指向三条失控路线，目镜压低质问')],
27:[('a','MCU','fixed','阿呜挠后脑先笑，放下蓝铲，向沙堆伸另一只手'),('al','MS','track','阿呜轻拉炎狮前臂下到沙堆旁，自己蹲下示范拍实湿沙；炎狮脚底踏沙后才松开手')],
28:[('al','MS','push','沙质炎狮雏形及蓝铲完整可见；阿呜和炎狮一人一侧拍实沙面'),('f','MS','track','裂空下降过急，机头钻穿沙雕，机腹着沙；散沙喷到阿呜与炎狮脸上后落下，飞机抬头报胜')],
29:[('al','CU','fixed','阿呜与炎狮脸覆沙只露两双眼，身体僵住，沙粒从鼻尖和头冠掉落'),('f','CU','push','裂空机头转向两双眼，翼尖缩拢，得意停成迟疑')],
30:[('rc','MS','track','雷犀顶蟹由侧边急跑入散沙堆旁，脚步踉跄但头钳不断开'),('a','MS','fixed','阿呜把身旁蓝铲推离通道，收腿给雷犀留出落脚点')],
31:[('a','MCU','fixed','阿呜先抹脸上沙，再弯腰用双手掰开钳口'),('rc','MS','push','螃蟹放回旁边沙地，雷犀双手抱头委屈解释，甲缝留少量细沙')],
32:[('k','MS','track','迷你金刚从椰树方向走来，蹲下戳已经散开的沙堆'),('al','MS','push','炎狮目镜扫过三只伙伴，突然摊手发火；阿呜停止拍沙，抬头听他')],
33:[('u','MS','track','男生边走边喝尽汽水，透明瓶蓝盖蓝白无字标签可辨；手腕随便一甩'),('a','MCU','fixed','空瓶沿短弧轻碰阿呜额头落沙，阿呜收肩捂额；裂空停在散沙堆旁')],
34:[('au','MS','track','阿呜站起短步追近，左手抓男生衣摆，右手从额头放下并指垃圾桶方向'),('a','MCU','push','阿呜抬眼直视比他高的男生，语气坚定要求捡起空瓶')],
35:[('u','MCU','fixed','男生翻眼朝海侧甩手，衣摆被阿呜攥住而绷紧'),('a','MCU','push','阿呜压低重心抓紧衣摆反驳，额头没有破皮，不再重复捂额')],
36:[('au','MS','fixed','男生甩衣摆未脱，伸手推阿呜肩部；阿呜失去平衡落坐沙地，双手撑沙'),('lrfk','MS','push','四只迷你兽同时转目镜看向阿呜，齐声惊呼；裂空飞机短悬停后机腹落沙')],
37:[('au','MS','fixed','阿呜撑沙坐起，男生正要转身；两人先听见脚边瓶罐轻震'),('u','CU','push','紫光从男生脚前沙缝透出，塑料袋浮起；他低头由不屑变缩肩惊慌')],
38:[('m','EWS','pull','紫晶从垃圾中升起，瓶罐塑料袋绕核心由腿到头聚成20米垃圾晶兽；核心随胸层闭合被盖住'),('au','WS','track','男生与阿呜后退到怪物南侧8米外，男生瘫坐、阿呜半跪；空瓶已被吸入，不跟随男生')],
39:[('aulrfk','WS','track','四只0.2米伙伴从人类两侧跨到前方，飞机升至1米；男生瘫坐，阿呜半跪'),('l','CU','push','炎狮压低重心警告，目镜抬向远处20米晶兽，双手张开拦护人类')],
40:[('doz','WS','track','游客经西侧通道向岸上逃，爸爸护住颈前相机；妈妈停一步回头举手呼唤'),('o','MCU','push','妈妈太阳帽被风吹动，她抓帽沿大喊，视线对向南侧阿呜所在位置')],
41:[('l','CU','fixed','炎狮由面向怪物转头朝阿呜，压掌指岸上入口下令疏散'),('a','MCU','push','阿呜急点头应答，从半跪站起，视线落向男生手腕')],
42:[('adou','WS','track','阿呜拉男生站起绕西侧跑向父母；男生空着的另一只手摆动，双手不再撑沙'),('m','EWS','track','晶兽边向北走23米边用右垃圾拳砸翻无人伞椅；人群从西侧绕开，不跑进它脚下')],
43:[('dou','MS','track','爸爸左手抓妈妈右腕、右手抓男生左腕，牵着两人朝入口跑；男生边跑边回头'),('a','MS','fixed','阿呜停步目送安全后转身逆跑，双手空着；红书包留在椰树根，不背去变身')],
44:[('lrk','MS','track','三只迷你兽由南侧边踢贝壳边牵制，左右分散不排成巨人；他们在疏散时已前移到此处'),('fm','EWS','track','裂空升到17米绕晶兽头侧，怪物挥拳扑空，地面三兽仰视等待阿呜')],
45:[('h','MS','track','1.8米红金狮牙超人沿沙地跑回，脚跟犁出短沙槽急停，脚掌落稳'),('hl','MS','push','英雄蹲低向0.6米低礁上的炎狮问战况；20米怪物在北侧远处，英雄不巨大化')],
46:[('l','CU','fixed','炎狮站0.6米低礁抬目镜解释吸垃圾能力，用双手作吸入手势'),('m','EWS','fixed','晶兽远处捏碎垃圾吸入胸层；核心不露出，镜头与英雄相隔实际距离')],
47:[('h','MCU','fixed','英雄扫视沙滩提问，转目镜看上空裂空；飞机同时转机头朝向西北礁石'),('f','POV','track','飞机已朝向西北，沿机头视线看向西北约70米的礁石通道，潮沟旁卷网和两块凸岩建立方向'),('f','MS','fixed','切外景飞机悬停12米高度向英雄回报，飞机身长按原卡，机体厚度0.2米')],
48:[('r','MS','push','雷犀站沙面伸手指向西北潮沟，目镜由英雄转向卷网'),('r','CU','fixed','雷犀张开两掌说明渔网用途；插入卷着的棕色粗绳网、潮水痕与两条长边绳')],
49:[('hk','WS','fixed','英雄亮目镜转向迷你金刚提问，双手示意礁石通道'),('k','MS','track','金刚跳上1米高岩顶落稳，手掌遮眼测距；西北礁石保持在指向方向')],
50:[('m','EWS','fixed','0至3秒20米晶兽以髋脚为支撑缓缓转向南侧英雄，巨头随躯干转动，垃圾拳收紧；炎狮的急切提示从画外传来'),('hl','MS','push','炎狮急迈一步劝退，话说到5秒；英雄先看怪物，5.3秒接话，打响指并以坚定手势接管指挥')],
51:[('hf','WS','fixed','英雄手指划出从晶兽前方转向西北礁石的航线，裂空机头顺手势转动'),('h','MCU','push','英雄抬目镜确认裂空明白，完整说出第一句空中引诱命令')],
52:[('hlr','MS','fixed','英雄手掌点名雷犀和炎狮，再指向西北网与礁石；两只小兽互看点头'),('l','CU','push','炎狮目镜先疑惑再认真，雷犀肩甲抬起准备出发，取网命令说完才迈步')],
53:[('hk','MS','fixed','英雄转向迷你金刚，用掌势示意同行，再向三条任务线挥臂发令'),('h','MCU','push','英雄最后一个发令手势落下，右脚前移，给全队出发留下动作落点')],
54:[('hlrfk','WS','track','四兽齐声明白：飞机拔高向西北，雷犀拉炎狮绕侧边取网，金刚紧跟英雄'),('hlrk','EWS','track','宽镜分清三条任务线；两只取网小兽沿岩阶搬运未系的网，英雄与金刚由南侧绕行')],
55:[('f','MS','track','飞机在18米高度掠过晶兽脸前，侧转上扬，目镜朝怪物挑衅'),('fm','EWS','track','晶兽挥拳扑空后踏沙向西北追，飞机降至15米沿礁石外缘引路，深脚印依次出现')],
56:[('hk','WS','fixed','英雄停到低礁旁回身示意，迷你金刚双掌相对聚能'),('b','EWS','pull','蓝甲、金前臂依次展开，腰髋和四肢放大锁定为20米巨大兽形，脚掌压沙；原迷你金刚消失')],
57:[('h','MS','fixed','英雄站侧边挥臂发令，自己撤到无网路线，不站在两巨物中间'),('bm','EWS','track','兽形金刚压肩屈髋冲抱晶兽腰部；怪物双手抵肩，金刚后腿蹬沙顶推，两者重心逐步移向礁石')],
58:[('l','MS','fixed','炎狮站西侧3米岩突，将已预绕两圈的未锁紧边绳双结拉紧，手掌和绳结接触可辨'),('r','MS','fixed','雷犀站东侧3米岩突拉紧预绕的另一端边绳结；绳结固定后松手，网横跨10米通道'),('r','MS','push','两边绳结固定后，炎狮在另一端画外发问；雷犀拍掉手掌沙粒，抬目镜得意解释，网拉力由岩锚承受')],
59:[('bm','EWS','fixed','金刚双掌先推离晶兽腰，收回自身重心；晶兽独立踉跄跨过通道'),('m','WS','push','网下沿贴沙上沿3米，收紧束住晶兽小腿；两侧锚结拉紧，晶兽双手悬空怒吼，金刚不与它粘连')],
60:[('m','EWS','fixed','晶兽重心左右歪斜，双腿被网缠住，双拳无锤'),('h','MS','track','英雄由无网侧追到礁石边握拳称赞，保持1.8米身高；兽形金刚退开留出距离')],
61:[('l','CU','push','炎狮站在3米岩突，手握固定结之外的余绳；看战术路线再望向英雄，目镜逐渐柔和，内心声不动面甲')],
62:[('m','EWS','fixed','怪物开始吸收脚上渔网，两侧结点先断脱，再吸入绳网和旁边塑料护栏木板'),('lr','MS','track','炎狮和雷犀松开余绳，沿岩背落到低处后撤；网已全部吸走，岩锚上不复生一张网')],
63:[('hlr','WS','track','炎狮压臂示警，英雄与小兽沿开阔侧后撤'),('h','MCU','push','英雄停稳看晶兽胸层寻找核心，眼中只有厚垃圾覆盖；语气急而清楚，不凭空透视')],
64:[('m','EWS','fixed','晶兽右臂废品旋拧成一把相连重锤，左臂保持垃圾拳；胸核被盖住'),('m','WS','track','右锤抬高后下砸无人礁石，接触后礁石碎裂、碎片向南开阔地飞，锤头停在碎岩处')],
65:[('h','MS','fixed','英雄转向金刚兽形示警，喊出保护同伴命令'),('bj','EWS','pull','2.7至9秒兽形直立并转向北，肩髋和腿甲折转锁成人形，双盾展开；单膝触沙前俯使北侧胸舱下沿降至3米；英雄经东侧绕行到北侧1米低礁'),('h','WS','track','9至12秒英雄从北侧1米低礁向南蹬起、双手抓住3米舱沿、踏入；舱门关闭，外景不留英雄副本'),('j','EWS','fixed','12至15秒机甲从单膝前俯姿态向北直立，双足落稳，闭合胸舱升至正常胸位；英雄只在舱内')],
66:[('h','MS','push','舱内1.8米英雄站主控位，抬双手形成蓝黄光盾，固定面罩用目镜表达专注；高喊架盾')],
67:[('lrf','EWS','track','0至4秒三只迷你兽从晶兽侧面沿边线完整后撤到金刚南侧脚后，裂空由15米降到0.5米，均在盾后'),('j','EWS','track','金刚踏前半步，双盾胸前合并成铁壁；6秒北方碎石击盾弹开，脚后低处伙伴被护住')],
68:[('jm','EWS','fixed','晶兽短冲举起右锤，第一次撞在双盾上；接触后金刚双脚压沙后移'),('j','WS','push','第二锤砸在同一受力区，盾面出现两道裂纹；脚后形成沙槽，金刚转目镜让三兽躲开')],
69:[('lrf','WS','track','三兽沿低礁背面撤到南侧掩体，飞机离地0.5米，沙尘从岩石上方经过'),('jm','EWS','track','金刚承受一击后反推双盾，借反作用向西侧身，让右锤砸空；左脚落稳，盾裂保留')],
70:[('jm','EWS','track','宽镜让晶兽从东侧绕到金刚南后方，金刚朝北未转身；右锤举到最高点'),('w','EWS','push','西侧礁石后紫色四足狼影压低蓄力，四足尚未离地，背炮亮起蓝白电光')],
71:[('w','EWS','track','四足狼影从沙地蹬起在空中展开，背炮聚光后射出蓝白炮束，躯干有前冲惯性'),('jm','EWS','fixed','炮束命中晶兽握锤右腕，火花绽开，右锤偏砸金刚东侧沙面；金刚头部没有被砸中')],
72:[('h','MCU','push','舱内英雄转目镜看主控台后视战术监视屏；屏中显示机体南后方紫狼，英雄惊讶认出狼影')],
73:[('mw','EWS','track','狼影落地四肢承重，旋身以前爪切开晶兽胸外垃圾层，紫色核心在裂口深处一闪'),('m','WS','push','狼爪收回，废品开始向裂口缓慢回填；末帧仍有一条可见紫光缝隙，未完全遮合')],
74:[('h','MCU','fixed','舱内英雄透过后视战术监视屏看见同一次尚未合拢的紫光缝隙，立即指出心脏位置'),('mw','EWS','track','狼影蹬礁跃入西北树林阴影；晶兽胸层在本镜结束时遮合，右腕炮击痕保留')],
75:[('h','MS','push','英雄收拢心神，光盾消散，双手收至胸前并拢闪光，向金刚发出反击号令'),('j','EWS','track','金刚以双脚为轴清楚转身朝南，双盾抬起准备并拢，目镜闪亮回应')],
76:[('h','MS','fixed','舱内英雄双掌在胸前压合，蓝黄光从掌缝闪出，声音与金刚有意齐声'),('jm','EWS','track','金刚裂纹双盾猛并，盾形冲击波向南击中胸裂口；晶兽后退3米，覆盖层崩落但核心未完全露出')],
77:[('j','WS','fixed','金刚松开双盾握把，盾板沿臂甲铰链旋转扣到前臂外侧机械挂架，手掌空出后握拳'),('jm','EWS','track','金刚向南跨步，两记交替直拳砸同一心脏位置；拳面接触、胸层凹陷、垃圾崩落按先后出现，紫核彻底露出')],
78:[('h','MCU','push','舱内英雄左手放低，右手握拳抬到胸侧聚能；目镜锁住前观察窗中的暴露核心，高喊最后一击')],
79:[('j','WS','fixed','金刚右肩先回收蓄力，右拳聚光，盾板扣在前臂外侧而不挡拳路'),('jm','EWS','track','踏步转髋释放右直拳，拳面精准击中晶石；晶石沿朝北上方轨迹飞出胸口，躯体尚未全部倒下')],
80:[('m','EWS','pull','失去牵引的垃圾躯体从胸口向外坍塌，瓶罐碎玻璃落沙变成静止普通废品堆，右锤同样散开'),('m','WS','fixed','击出的晶石漂浮在原点西51米北29米上方，黑气褪去变净化绿光，缓降落到该处沙面')],
81:[('w','EWS','fixed','狼影四足站在海崖礁石，回望沙滩一拍，背炮熄灭'),('w','EWS','track','紫狼转身走进西北树林，尾刃最后没入叶影，地面脚印留住离去方向')],
82:[('j','EWS','fixed','金刚停在西51米北33米处，单膝触沙前俯降低舱口；英雄从舱内踏到舱沿，跃到东侧沙面西48米北31米'),('a','MS','track','红金护甲光中还原1.4米阿呜；他步行3.6米到西51米北29米晶石落点，俯身拾晶收进左腕'),('j','EWS','fixed','金刚双盾保持挂接，装甲与盾一同由20米收拢缩回0.2米迷你人形，沙面不遗留两块巨盾'),('k','MS','fixed','迷你金刚双足落在原机甲站位沙地，抬头望向阿呜，确认巨大形态已消失')],
83:[('al','MS','track','炎狮走到阿呜面前0.8米低礁上，肩甲放低开口道歉；阿呜蹲下偏头疑惑'),('l','CU','fixed','炎狮抬目镜对上阿呜眼睛，双手从背后移到身前，准备认真把话说清')],
84:[('l','CU','push','炎狮面对阿呜完整认错，肩甲由绷紧逐渐自然下垂，手掌摊开；机位轻推后停稳，整句不切断')],
85:[('a','MCU','fixed','0.2至1.0秒阿呜压不住得意，右手掩嘴假咳；1.0秒手放下，1.5秒才开始完整解释，目光由上飘转回炎狮'),('al','MS','push','阿呜说话同时握紧再摊开手掌说明张弛，炎狮点头；末尾两者转向狼影离开的西北树林')],
86:[('l','CU','push','炎狮先看树林再转回阿呜，单手摊开问是否相信狼影；阿呜听着，不抢先点头或承诺接纳')],
87:[('a','MCU','fixed','阿呜摇头表示尚待观察，先看树林再看满地普通垃圾'),('al','MS','track','阿呜起身转向沙滩双手叉腰招呼劳动，炎狮抬目镜回应，从谈心转为实际行动')],
88:[('adou','WS','track','黄昏低光，四人弯腰把最后几件普通瓶罐放入白色收集袋；男生低头主动捡，前5秒完成这一小片清理'),('a','MS','track','阿呜双手将满袋口绕紧打结，手指拉紧结后轻擦额头汗，干净沙滩可见'),('o','MS','track','妈妈抬眼看已经干净的海滩，7.2秒擦汗，7.4秒开始感慨；爸爸黑相机挂颈，不举机遮住脸')],
89:[('y','EWS','track','新海崖平台原点上，20米翼刃折翼站立俯视南方沙滩；摄影机沿平台外缘小幅横移'),('y','CU','push','固定封闭面甲不动，以目镜收窄和偏头表达失利后的算计，手指轻屈')],
90:[('w','POV','fixed','翼刃主观视角，从海崖平台目镜朝南偏西看树林边缘，紫色狼影一闪向西没入树影'),('y','CU','push','切翼刃目镜与封闭面甲，用头部角度和掌指节奏说完完整对白，不加机械嘴')],
91:[('y','EWS','track','翼刃先展开翼甲、脚离礁石升至25米，身体保持机甲形态；以偏头和目镜表达冷笑'),('a','EWS','fixed','海崖朝南俯看130米外沙滩，阿呜拿着系结垃圾袋，脸上汗沙保留；翼刃的威胁作为画外原句')],
92:[('y','MS','push','翼刃在离地25米处张开手爪，托起另一颗紫黑晶石，黑气只在晶体内部流动；收指停住，固定面甲不动')]
}

N={'a':'阿呜','h':'狮牙超人','l':'炎狮','r':'雷犀','x':'迷你人形裂空','f':'迷你飞机裂空','k':'迷你金刚','b':'兽形金刚','j':'机甲金刚','m':'垃圾晶兽','w':'狼影','y':'翼刃','d':'爸爸','o':'妈妈','g':'小女孩','t':'女孩妈妈','u':'男生','v':'海鸥','c':'螃蟹','z':'游客'}
PN={**N,'x':'裂空','f':'裂空','k':'金刚','b':'金刚','j':'金刚'}
ST=json.loads((ROOT/'episodes/EP13/config/states.json').read_text(encoding='utf-8'))['states']
REG={a['asset_id']:a for a in json.loads((ROOT/'episodes/EP13/config/asset_registry.json').read_text(encoding='utf-8'))['assets']}
VOICE=json.loads((ROOT/'episodes/EP13/config/voice_profiles.json').read_text(encoding='utf-8'))['voices']
BASE=json.loads((ROOT/'output/baseline_EP13/SCRIPT_BASELINE.json').read_text(encoding='utf-8'))
DIA={d['id']:d for d in BASE['dialogue']}
SIZE={k:next(v for n,v in ST[s]['provisional_size'].items() if n.endswith('_m')) for k,s in C.items()}
TIMES={1:[(3.5,4.2)],2:[(.3,1.8),(2.1,3.4)],3:[(3.4,6.5)],4:[(.5,9.7)],5:[(.3,10.1),(10.4,14.5)],6:[(.3,6.2),(6.5,9.8),(10.2,11.2)],7:[(1.8,8.5)],8:[(.3,9.5)],9:[(.3,4.7),(5,9.5)],10:[(3.3,6.8)],11:[(2.4,6.5)],12:[(.2,7),(8,10.5)],13:[(.3,6.9),(7.5,8.6)],14:[(.3,7.4),(8,8.8)],15:[(.3,3),(6,9.4)],16:[(2.1,7.6)],17:[(2.2,2.7),(3,10.5)],18:[(1,3.2)],19:[(.5,4)],20:[(.5,7.5)],21:[(1,10.5)],22:[(3.5,7.7)],23:[(4.5,7.5)],24:[(.3,3.3)],25:[(5.2,9.7)],26:[(.3,4.1),(4.4,11.5)],27:[(.3,4.4),(4.7,11.5)],28:[(4.2,10.5)],29:[(2,5.5)],30:[(.3,3.3)],31:[(.8,4),(7.3,11.5)],32:[(.5,3.3),(5.2,8.7)],33:[(3.6,4.4)],34:[(1.8,7.5)],35:[(.3,5.7),(6,12.5)],36:[(.2,2.6),(5.5,6.4)],37:[(3.5,5.3)],38:[(6.2,9.7)],39:[(.3,3),(5,7.3)],40:[(3.5,5.2)],41:[(.2,5.7),(6,6.5)],42:[(3,7.4)],43:[(1,4.5)],44:[(5.5,10.5)],45:[(1.7,9.7)],46:[(.2,12.8)],47:[(.2,5.3),(6,12.6)],48:[(.5,8.5)],49:[(.2,7),(8,12.5)],50:[(.3,5),(5.3,13.7)],51:[(.4,7.2)],52:[(.4,8.8)],53:[(.2,3.7),(4.2,6.3)],54:[(.2,1.1)],55:[(.6,6.7)],56:[(.3,3.4)],57:[(.2,4.5)],58:[(2.9,5.1),(5.4,13.9)],59:[(6.4,8.5)],60:[(2.8,6.5)],61:[(.5,11.4)],62:[(1.7,4.9)],63:[(.2,5),(5.3,13.6)],65:[(.1,2.7)],66:[(2,3.7)],68:[(.2,2.3),(7.8,9.7)],71:[(1.1,3.2)],72:[(1.4,2.7)],74:[(.3,5.1)],75:[(.2,4.6),(6.5,7.2)],76:[(2.8,4.6)],77:[(4.1,5.4)],78:[(1,2.5)],83:[(.4,3.2),(3.5,5.2)],84:[(.15,14.85)],85:[(1.5,12.8)],86:[(.3,14.7)],87:[(.3,7),(7.3,14.5)],88:[(7.4,11.9)],89:[(.5,12.6)],90:[(.4,14.6)],91:[(.5,12.5)]}
AXIS_PAIRS={15:('a','l'),26:('a','l'),31:('a','r'),32:('l','k'),35:('a','u'),36:('u','k'),39:('u','l'),63:('h','l'),83:('a','l')}
EVENT_FX={
1:'铲刃翻起湿沙，沙粒轻落',2:'女孩赤足或鞋底跑过细沙，铲柄随手摆动',3:'小巴车门滑开、鞋底踏地、衣料迎风',4:'红包拉链轻颤、包布轻摩擦',5:'爸爸按相机快门、衣料随换姿势摩擦',6:'包口受四只手掌撑动，头肩缩回时包布轻响',7:'小脚蹬包沿、落在肩衣上的轻闷接触',10:'阿呜双手接炎狮时衣料与装甲轻碰',11:'空红包落干沙、手掌轻拍包布',12:'翼肩与脚部翻转锁定、迷你引擎升调',13:'雷犀应答时手掌轻拍胸甲',14:'金刚转身时脚底轻擦沙',15:'炎狮落到低礁的两次轻碰',16:'滚转气流、微型引擎',17:'飞机掠伞气流、海鸥振翅',18:'加速气流和快速掠过的伞布风声',19:'小脚均匀踏沙',20:'指尖轻敲贝壳和罐沿',21:'蟹足划沙，雷犀蹲身关节轻响',22:'蟹钳扣住头甲的轻脆响、拖沙声',23:'掌指抓树皮、脚尖蹬树与树叶摇动',24:'树叶风声、头甲靠枝的轻接触',25:'飞机气流、雷犀拖沙、树叶分别对应三个插镜',27:'放下小铲、手掌拍实湿沙',28:'机头钻入沙雕的闷扑、散沙落衣与甲面',29:'少量细沙从鼻尖和头冠落下',30:'小脚急踩沙、蟹足轻碰甲壳',31:'蟹钳松开的轻弹、手指和头甲接触',32:'手指戳散沙、脚步到沙堆前停下',33:'空瓶掠风、轻碰额头后落沙，不加骨裂声',34:'衣摆被抓住时的织物拉紧',35:'衣摆受拉、鞋底挪沙',36:'推肩衣料摩擦、阿呜臀手落沙',37:'空瓶罐轻颤、塑料袋抖动、低能量嗡鸣',38:'大量瓶罐随吸聚升起碰撞，垃圾机体落足压沙',39:'小兽跳过沙脊落地、迷你飞机悬停气流',40:'疏散脚步远近变化、帽沿风声',41:'脚底起身拨沙、手势时关节轻响',42:'远处伞杆椅框被击断、近处逃跑脚步',43:'手腕牵拉的衣料声、三人跑步、阿呜转身脚步',44:'贝壳踢飞落物、飞机绕头气流、拳头扑空气流',45:'英雄急停时鞋底犁沙',46:'晶兽捏碎并吸入废品的咔嚓与吸卷',47:'飞机转向与悬停气流，远处礁石浪声',48:'滩涂海水轻拍，卷网插入镜不加拉绳动作声',49:'金刚小脚落上岩顶、关节测距动作',50:'巨物脚髋转动压沙、垃圾外壳相互摩擦',51:'英雄指令手势的轻衣甲声、远处飞机引擎',52:'小兽点头的轻伺服声',53:'英雄挥臂与金刚准备落脚',54:'多条出发脚步、飞机拔高、粗网搬运摩擦',55:'掠面气流、挥拳扑空、20米巨足逐个压沙',56:'机械件伸展与锁定、巨大兽形脚掌压沙',57:'冲抱接触、巨足蹬沙、兽形发力低吼',58:'预绕绳结收紧、手掌拍沙；不叠加怪物受击声',59:'怪物脚踝撞网、粗绳张紧、脚底磕岩',60:'怪物失衡脚擦沙、英雄追到礁石停步',61:'海风、绳端受轻风抖动，内心声清晰',62:'绳结断脱、网和废品吸卷、两只小兽后撤',63:'退步沙声，远处垃圾外壳吸聚',64:'右臂垃圾旋拧聚锤、重锤落岩、碎岩飞落',65:'20米形态关节展开锁定、单膝触沙、英雄抓舱沿、舱门合拢、机甲直立压沙',66:'舱内手势能量低鸣',67:'小兽退避脚步、盾板并拢、碎石击盾弹开',68:'两次明确锤盾撞击、盾裂、巨足后退犁沙',69:'退避脚步、双盾反推接触、右锤砸空落沙',70:'晶兽绕行脚步、举锤破风、狼影蓄力时背炮充能',71:'起跳压沙、背炮发射、炮束击腕火花、偏锤砸沙',72:'舱内监视屏底噪与手部伺服，不加舱内实体狼脚步',73:'狼影四足落沙、前爪切开垃圾、碎物回填',74:'狼影蹬岩离去、胸层碎物合拢',75:'舱内合掌能量、机甲转身脚步与盾架移动',76:'双盾实碰、冲击波发出、撞胸与废品落沙',77:'盾握把松开、臂侧挂架扣合、两记拳面命中胸层、废品崩落',78:'右拳聚能低鸣',79:'踏步转髋、右拳击晶的清晰接触、晶石破空',80:'瓶罐碎玻璃坠沙、垃圾锤散开、晶石净化与缓降能量声',81:'四足踏岩、尾刃擦过树叶',82:'降低舱口关节声、英雄落沙与短步、晶石拾起轻触手环、金刚装甲缩回锁定',83:'小脚登上干礁、肩甲放松轻响',84:'海浪风声与轻关节动作，完整认错不夹额外动作声',85:'0.2至1秒阿呜假咳，1.5秒后不再咳嗽打断长句',86:'风吹树林、微小掌指动作',87:'阿呜起身脚底拨沙、手掌落腰时衣料声',88:'拾瓶入袋、塑料袋扎紧、妈妈擦汗衣料轻擦',89:'海崖风声、折翼装甲轻响',90:'海崖风与树林叶声，远方狼影不加近距脚步',91:'翼甲展开锁定、脚离岩、升空气流',92:'掌指关节与晶体内部低能量嗡鸣'}

def pos(v):
 return point([round(q,3) for q in v])
def blend(a,b,t):return [round(u+(v-u)*t,3) for u,v in zip(a,b)]
def dirdx(theta):return math.sin(math.radians(theta)),math.cos(math.radians(theta))
def states_at(g,t):
 out={}
 for k in dict.fromkeys(list(g['start'])+list(g['end'])):
  s=g['start'].get(k,g['end'].get(k));e=g['end'].get(k,s)
  out[k]=copy.deepcopy(s)
  if k in g['start'] and k in g['end']:
   # Cabin and world positions are separate coordinate spaces, never interpolated.
   if k=='h' and g['source_paragraph_start']<=185<=g['source_paragraph_end']:continue
   out[k]['xyz']=blend(s['xyz'],e['xyz'],t)
   out[k]['face']=e['face'] if t>=.75 else s['face']
 if g['id']==6:
  for k in ['r','x','k']:
   z=.78+(1.05-.78)*min(1,t/.04) if t<.94 else 1.05-(1.05-.78)*(t-.94)/.06
   out[k]['xyz'][2]=z
 if g['id']==8 and 'x' in out:
  out['x']['xyz'][2]=.78+(1.05-.78)*min(1,t/.03) if t<.96 else 1.05-(1.05-.78)*(t-.96)/.04
 if g['id']==23 and 'k' in out:
  out['k']['xyz']=[6.42,-2,min(4,t*8)]
  out['k']['face']=270 if t<=.5 else 180
 if g['id']==34 and 'a' in out:out['a']['xyz']=blend(g['start']['a']['xyz'],g['end']['a']['xyz'],min(1,t/.2))
 if g['id']==39:
  for k in ['l','r','k','f']:out[k]['xyz']=blend(g['start'][k]['xyz'],g['end'][k]['xyz'],min(1,t*2))
 if g['id']==83 and 'l' in out:
  out['l']['xyz']=[-51,28,min(.8,t*1.6)]
 if g['id']==67:
  for k in ['l','r','f']:
   out[k]['xyz']=blend(g['start'][k]['xyz'],g['end'][k]['xyz'],min(1,t*2))
 if g['id']==73 and 'w' in out:
  out['w']['xyz'][2]=max(0,2-20*t)
 if g['id']==65:
  t2=max(0,min(1,(t-.18)/.42))
  for k in ['b','j']:
   if k in out:out[k]['xyz']=blend(g['start']['b']['xyz'],g['end']['j']['xyz'],t2);out[k]['face']=0 if t>=.6 else 315
 return out
def actor_line(book,keys):
 seen=set();lines=[]
 for k in keys:
  if k not in book or PN[k] in seen:continue
  seen.add(PN[k]);v=book[k]
  lines.append(f'{PN[k]}：{pos(v["xyz"])}，面朝{bearing(v["face"])}'+(f'，离地{v["xyz"][2]:g}m' if v['xyz'][2] else ''))
 return '；'.join(lines)

def visible_composition(c):
 right=dirdx(c['az']+90);front=dirdx(c['az']);parts=[]
 for k in c['keys']:
  p=c['book'][k]['xyz'];vx,vy=p[0]-c['camera'][0],p[1]-c['camera'][1]
  depth=vx*front[0]+vy*front[1];horizontal=(vx*right[0]+vy*right[1])/max(.001,depth)/math.tan(math.radians(c['fov']/2))
  side='中央' if abs(horizontal)<.15 else '左' if horizontal<0 else '右'
  parts.append(f'{PN[k]}在画面{side}')
 return '，'.join(dict.fromkeys(parts))

def shot_camera(g,keys,frame,mode,t0,t1,idx):
 b=states_at(g,t0);e=states_at(g,t1)
 # Instantiated target form is placed at its actual end location for the
 # transformation wide; the action itself describes its appearance over time.
 keys=[k for k in keys if k in b and k!='t']
 if not keys:raise ValueError((g['id'],keys))
 # Dedicated views physically inside the cockpit.
 cabin=(keys==['h'] and g['id'] in [66,72,74,75,76,78])
 if cabin:
  b['h']['xyz']=[0,0,0];e['h']['xyz']=[0,0,0]
  b['h']['face']=0;e['h']['face']=0
 if g['id']==65 and idx==2:
  b['h']['xyz']=[-47,43,1];e['h']['xyz']=[-48,42,3];b['h']['face']=e['h']['face']=180
 if g['id']==82:
  if keys==['a']:b['a']['xyz']=[-48,31,0];e['a']['xyz']=[-51,29,0]
  if keys==['k']:b['k']['xyz']=[-51,33,0];e['k']['xyz']=[-51,33,0]
 heights=[SIZE[k] for k in keys]
 centers=[b[k]['xyz'] for k in keys];endcenters=[e[k]['xyz'] for k in keys]
 cx=sum(v[0] for v in centers)/len(centers);cy=sum(v[1] for v in centers)/len(centers)
 ex=sum(v[0] for v in endcenters)/len(endcenters);ey=sum(v[1] for v in endcenters)/len(endcenters)
 h=max(heights);support=sum(v[2] for v in centers)/len(centers)
 spread=max([math.hypot(v[0]-cx,v[1]-cy) for v in centers]+[0])
 heading=b[keys[0]]['face']
 # East half-plane is the principal dramatic axis. CU cameras move to the
 # subject's physical front when an expression is required.
 angle=135 if frame in ['WS','EWS'] and len(keys)>1 else (heading+25)%360
 if g['id'] in [70,71,73,74,75,76,77,79]:angle=90
 if frame=='CU':dist=max(.42,h*.72);camh=support+h*.88;target=support+h*.89;fov=42
 elif frame=='MCU':dist=max(.7,h*1.2);camh=support+h*.82;target=support+h*.78;fov=48
 elif frame=='MS':dist=max(.65,h*1.85,spread*3.1);camh=support+h*.63;target=support+h*.60;fov=55
 else:dist=max(1.0,h*2.6,spread*3.1);camh=support+max(.13,h*.13);target=support+h*.48;fov=70 if frame=='EWS' else 63
 if len(keys)>1:dist=max(dist,spread*3.1)
 if frame=='POV':
  angle=(heading+180)%360;dist=.7;camh=support+max(.1,h*.5);target=camh;fov=76
 dx,dy=dirdx(angle);cam=[cx+dx*dist,cy+dy*dist,camh]
 goal=[ex+dx*dist,ey+dy*dist,camh+(sum(v[2] for v in endcenters)/len(endcenters)-support)] if mode=='track' else cam.copy()
 if mode=='push':goal=[ex+dx*dist*.90,ey+dy*dist*.90,camh+(sum(v[2] for v in endcenters)/len(endcenters)-support)]
 if mode=='pull':goal=[ex+dx*dist*1.15,ey+dy*dist*1.15,camh]
 if cabin:cam=[.7,2.4,1.35];goal=[.6,2.1,1.35] if mode=='push' else cam.copy();target=1.4;cx=cy=ex=ey=0;fov=54
 label=None
 if g['id']==4:
  cam=[-6.1,12.25,1.4] if idx==0 else [-6.2,12.25,1.4];goal=cam.copy();cx,cy=(-7,12.175) if idx==0 else (-7,12.35);ex,ey=cx,cy;target=1.225 if idx==0 else 1.25;fov=36;label='阿呜回看的眼角与红包拉链' if idx==0 else '炎狮单侧目镜与扒住包沿的手'
 if g['id']==6:
  cam=[-6.98,11.6,1.9];goal=[-6.98,11.65,1.9] if mode=='push' else cam.copy();cx,cy=-6.98,12.35;ex,ey=cx,cy;target=1.16;fov=65;label='红包口依次探出的四兽头甲和手掌'
 if g['id']==7 and idx==0:
  cam=[-6.2,12.5,1.2];goal=[-6.04,12.15,1.31];cx,cy=-7.2,12.35;ex,ey=-6.84,12;target=1.2;fov=55;label='炎狮从包沿跃到阿呜左肩的落足'
 if g['id']==8 and idx==0:
  cam=[-6.15,12.25,1.35];goal=[-6.2,12.25,1.35];cx,cy=-6.9,12.35;ex,ey=cx,cy;target=1.2;fov=42;label='裂空探出包口的目镜与翼肩'
 if g['id']==23 and idx==0:
  cam=[7.27,-2.3,.13];goal=[7.27,-2.3,4.13];cx,cy=6.42,-2;ex,ey=cx,cy;target=.12;fov=50;label='金刚抓住树皮的手脚接触点'
 if g['id']==23 and idx==1:
  cam=[7,-2.6,4.13];goal=cam.copy();cx,cy=6.42,-2;ex,ey=cx,cy;target=4.12;fov=55
 if g['id']==34 and idx==0:
  cam=[cx,cy-3,1.4];goal=[ex,ey-3,1.4];target=1.35;fov=42;label='阿呜抓衣摆的手与男生腰部以上'
 if g['id']==39 and idx==1:
  cam=[-1.2,-5.85,.176];goal=[-1.15,-5.85,.176];cx,cy=-.5,-6;ex,ey=cx,cy;target=.178;fov=42
 if g['id']==40 and idx==0:fov=30
 if g['id']==65 and idx==0:
  cam=[-49.6,40.6,1.13];goal=cam.copy();cx,cy=-47,38;ex,ey=cx,cy;target=1.1;fov=55
 if g['id']==65 and idx==2:
  cam=[-43,43.5,1.4];goal=[-43,42.5,3.4];cx,cy=-47,43;ex,ey=-48,42;target=1.9;fov=63;label='英雄双手抓北侧舱沿并踏入的接触'
 if g['id']==73 and idx==0:
  cam=[-85,65,4];goal=[-83,63,4];cx,cy=-51,29;ex,ey=cx,cy;target=10;fov=70;label='狼影前爪与晶兽北侧胸层的接触处'
 if g['id']==73 and idx==1:
  cam=[-43,35,12];goal=[-43.4,34.6,12];cx,cy=-51,29;ex,ey=cx,cy;target=12;fov=32;label='胸层裂口中一闪的紫色核心'
 if g['id']==82 and idx==1:
  cam=[-45.8,31,.65];goal=[-48.8,29,.65];cx,cy=-48,31;ex,ey=-51,29;target=.6;fov=65;label='阿呜拾晶右手、左腕手环与地面净化晶石'
 if g['id']==2 and idx==1:
  cam=[0,-2,.2];goal=[0,-2.5,.2];cx=cy=ex=ey=0;target=.08;fov=48;label='污染晶石'
 if g['id']==31 and idx==0:
  cam=[1.8,-.5,.5];goal=cam.copy();cx,cy=.7,.25;ex,ey=cx,cy;target=.25;fov=55;label='阿呜双手与蟹钳接触处'
 if g['id']==31 and idx==1:
  cam=[2.7,-.1,.22];goal=cam.copy();cx,cy=1.05,.05;ex,ey=cx,cy;target=.15;fov=55
 if g['id']==28 and idx==0:
  cam=[1.5,-.8,.5];goal=[1.35,-.7,.5];cx=cy=ex=ey=0;target=.2;fov=55;label='沙质炎狮与蓝色小铲'
 if g['id']==18 and frame=='POV':
  dx,dy=dirdx(b['f']['face']);cam=b['f']['xyz'].copy();goal=e['f']['xyz'].copy();cam[0]+=.15*dx;cam[1]+=.15*dy;cam[2]+=.1;goal[0]+=.15*dx;goal[1]+=.15*dy;goal[2]+=.1;cx,cy=cam[0]+10*dx,cam[1]+10*dy;ex,ey=goal[0]+10*dx,goal[1]+10*dy;target=cam[2];fov=76;label='飞机前方海鸥与伞间通道'
 if g['id']==47 and frame=='POV':
  cam=b['f']['xyz'].copy();cam[2]+=.1;goal=e['f']['xyz'].copy();goal[2]+=.1;cx,cy=-50,50;ex,ey=cx,cy;target=3;fov=76;label='西北礁石通道'
  b['f']['face']=math.degrees(math.atan2(cx-cam[0],cy-cam[1]))%360;e['f']['face']=math.degrees(math.atan2(ex-goal[0],ey-goal[1]))%360
 if g['id']==48 and idx==1:
  cam=[-33,33,.6];goal=cam.copy();cx,cy=-35,35;ex,ey=cx,cy;target=.3;fov=48;label='卷起的废渔网'
 if g['id']==90 and idx==0:
  cam=[0,0,18];goal=cam.copy();cx,cy=b['w']['xyz'][:2];ex,ey=cx,cy;target=10;fov=35;label='树林边缘的狼影'
 if g['id']==80 and idx==1:
  cam=[-50.5,27.8,.5];goal=cam.copy();cx,cy=-51,29;ex,ey=cx,cy;target=.3;fov=44;label='净化晶石'
 if g['id']==92:
  cam=[0,-10,37];goal=[0,-9.4,37];cx,cy=0,-3;ex,ey=cx,cy;target=37;fov=22;label='翼刃掌心的另一颗紫黑晶石'
 if g['id'] in [40,42] and idx==0:
  cam=[cx-32,cy-6,max(.7,h*.7)];goal=[ex-32,ey-6,max(.7,h*.7)];target=h*.6;fov=70
  if g['id']==40:fov=30
 if g['id']==57 and idx==0:
  cam=[-18,20,1.2];goal=cam.copy();cx,cy=b['h']['xyz'][:2];ex,ey=cx,cy;target=1.1;fov=42
 if g['id']==59:
  cam=[cx+55,cy,3];goal=[ex+55,ey,3];target=9;fov=70
 if g['id']==91 and keys==['a']:
  # True high observation from the cliff, rather than a cut to ground level.
  cam=[0,0,25];goal=cam.copy();cx,cy=0,-130;ex,ey=cx,cy;target=.7;fov=30
 az=math.degrees(math.atan2(cx-cam[0],cy-cam[1]))%360
 azend=math.degrees(math.atan2(ex-goal[0],ey-goal[1]))%360
 pitch=math.degrees(math.atan2(target-cam[2],max(.001,math.hypot(cx-cam[0],cy-cam[1]))))
 tilt='平视' if abs(pitch)<.5 else ('仰拍约' if pitch>0 else '俯拍约')+f'{abs(pitch):.1f}°'
 return {'book':b,'endbook':e,'keys':keys,'camera':cam,'endcamera':goal,'az':az,'endaz':azend,'tilt':tilt,'fov':fov,'frame':frame,'cabin':cabin,'label':label}

def selected_assets(seg,g):
 ids=[];roles={}
 def add(a,role):
  if a in REG and a not in ids:ids.append(a);roles[a]=role
 for k in dict.fromkeys(seg['cast_codes']):
  ref=ST[C[k]].get('reference_image',{})
  if k=='t':continue
  add(ref.get('asset_id'),N[k]+'身份与当前形态；用户原图优先')
 if 'd' in seg['cast_codes']:add('G_father_camera','只补黑相机状态，父亲脸、衣服及圆表采用用户父亲图')
 i=seg['id'];scene=seg['scene']
 if scene==1:add('A009','沙坑与垃圾区空间');add('A030','初始污染源能晶石');add('G_sand_lion','只取蓝铲的颜色和形状，不取沙雕造型')
 elif scene==2:
  add('A008','停车场入口与下车方向');add('A034','红色书包');
  if i in [5,10]:add('A010','父母拍照时从海滩侧看向椰树的场面重建');add('G_beach_reverse','从海侧看向岸上椰树与父母的反打')
  if i in [5,10] and 'A008' in ids:ids.remove('A008')
  if 'o' in seg['cast_codes']:add('G_mother','只补太阳帽墨镜，脸与红裙采用用户妈妈图')
 elif scene==3:
  add('A009' if i>=37 else 'A010','当前海滩区域；镜头重建人物、沙雕及垃圾的动态状态')
  if i<37:add('G_beach_reverse','相机朝北时的岸上反打；椰树入口背景不使用朝海图替代')
  if i in [11,12]:add('A034','红书包放椰树根的停放状态')
  if 26<=i<=32:add('G_sand_lion','沙质炎狮与蓝铲；撞坏后只用散沙不保留完整雕像')
  if 33<=i<=38:add('G_bottle','透明空瓶蓝盖蓝白无字标签，落沙后被吸收')
  if 'o' in seg['cast_codes']:add('G_mother','度假太阳帽墨镜补充，保持用户红裙妈妈身份')
  if 'm' in seg['cast_codes']:add('G_garbage_base','仅补胸核被废品覆盖且双拳无锤的状态')
 elif scene==4:
  cabin=all(s[0]=='h' for s in SHOTS[i])
  add('A028' if cabin else ('A013' if 59<=i<=61 else 'A014' if i>=54 else 'A009'),'驾驶舱局部构造' if cabin else '礁石或沙滩空间；按未系网/已系网/吸收后状态选图')
  if i==58:add('A013','仅CUT3结已系牢后的挂网状态，CUT1与CUT2用无网礁石重建未系边绳')
  if i in [48,52,54,58,59,60,61,62]:add('G_net','粗绳网结构与边绳；按当前卷起/系结/绊腿/吸收状态重建')
  if i==47:
   if 'A009' in ids:ids.remove('A009')
   add('A014','侦察CUT中西北无网礁石通道');add('G_net','侦察CUT中潮沟旁卷起的未布设渔网')
  if i==81:
   if 'A014' in ids:ids.remove('A014')
   add('A011','白天海崖回望点及树林退场方向')
  if 'm' in seg['cast_codes']:add('G_garbage_hammer' if i>=64 else 'G_garbage_base','仅补当前垃圾体覆盖及右臂锤状态，用户怪物身份图为主')
  if 'j' in seg['cast_codes']:add('A056','双盾机械结构及挂架，不取无损状态覆盖动态裂纹')
  if i in [65,72,74,75,76,78]:add('A028','1.8米驾驶者所在主控位与观察窗，外部战场只作屏内影像')
  if i in [73,74,77,79,80]:add('A030' if i!=80 else 'A031','胸核同一晶石实例或击出后的净化状态')
 elif scene==5:
  add('G_beach_sunset' if i==88 else 'A014','黄昏清理海滩' if i==88 else '战后无网礁石与普通废品堆')
  if i==82:add('A031','落沙净化晶石拾取后收入手环');add('A029','左腕收纳手环');add('A028','开场英雄确实在舱内')
  if i==88:add('G_mother','只补红裙妈妈太阳帽墨镜，不替换用户脸与服装')
 else:
  add('G_cliff_sunset','黄昏海崖向南俯视海滩');
  if i==91:add('G_beach_sunset','远处已清理海滩');
  if i==92:add('A030','另一颗紫黑晶石外形，非阿呜收回的晶石')
 # Generated supplements cannot displace a user identity or a visible key prop.
 # The nine-image limit is handled only by explicitly documented scene-role
 # consolidation; nothing is uploaded by this local binding preparation.
 omitted=[]
 if len(ids)>9 and i==42 and 'G_father_camera' in ids:
  ids.remove('G_father_camera');omitted.append({'asset_id':'G_father_camera','reason':'本段父亲只在32米以外背景，没有拍照/护机动作，相机投影约4像素不展示可辨细节；用户父亲身份卡保留，太阳帽补图保留；近处拍照护机段实际使用相机补图'})
 if len(ids)>9:
  for a in ['A056','A028','G_mother']:
   if len(ids)>9 and a in ids:
    ids.remove(a);omitted.append({'asset_id':a,'reason':'当前CUT裁切不显示该补图独有细节；身份/关键物件引用保留，具体构造已展开写入文字'})
 if len(ids)>9:raise ValueError(('asset slots',i,ids))
 return [{'slot':n+1,'asset_id':a,'path':REG[a]['local_path'],'sha256':REG[a]['sha256'],'source':REG[a].get('source','generated_missing_requirement' if a.startswith('G_') else 'user_supplied'),'role':roles[a],'status':'LOCAL_VERIFIED_NOT_UPLOADED'} for n,a in enumerate(ids)],omitted

def sounds(seg):
 ds=[DIA[k] for k in seg['dialogue_ids']];out=[]
 speakers=[]
 for d in ds:
  for n in re.split(r'[/、]',d['speaker']):
   n=re.sub(r'（.*?）|\(.*?\)','',n).strip()
   if n not in speakers:speakers.append(n)
 for n in speakers:
  v=VOICE.get('阿呜' if n=='狮牙超人' else n,'普通话原角色身份声纹；不增加合成旁白')
  out.append(f'声线：{n}＝{v}；机械角色封闭面甲保持固定。')
 total=sum(d['chars'] for d in ds);gap=.25;start=.15
 usable=seg['seconds']-.3-gap*max(0,len(ds)-1)
 if ds:
  weights=[max(d['chars'],1.5) for d in ds];scale=usable/sum(weights)
  for di,(d,w) in enumerate(zip(ds,weights)):
   start,end=TIMES[seg['id']][di]
   delivery='内心声，不动面甲' if d['offscreen_or_inner'] and d['speaker']=='炎狮' else '岸上画外呼喊' if d['speaker']=='女孩妈妈' else '有意齐声，保留每名角色声纹' if '/' in d['speaker'] else '另一端岩锚画外发问' if seg['id']==58 and di==0 else '画外急切提示，声画剪辑桥' if seg['id']==50 and di==0 else '清楚自然，按动作情绪发声'
   out.append(f'{start:.2f}–{end:.2f}秒，{d["speaker"]}（{delivery}）：「{d["spoken"]}」')
   start=end+gap
 fx=EVENT_FX.get(seg['id'],'轻衣料/关节动作，只有发生实际接触时才发声')
 out.append(('环境：舱外海浪与碰撞经舱壁衰减，舱内低伺服底噪。' if all(s[0]=='h' for s in SHOTS[seg['id']]) and seg['scene']==4 else '环境：海浪与海风。')+'动作音效：'+fx+'；按事件发生时点入声，距离越远越弱，对白辅音清楚可辨。')
 out.append('本片段全程无 BGM、无配乐、无背景音乐；音轨仅由对白、环境声和动作音效组成。')
 return '\n'.join(out)

def main():
 plans=json.loads((R/'AUTHORED_PLAN_V2.json').read_text(encoding='utf-8'))['segments']
 geos=json.loads((R/'GEOMETRY_PLAN_V1.json').read_text(encoding='utf-8'))['segments']
 cont=json.loads((R/'outputs/06_continuity.v1.json').read_text(encoding='utf-8'))['segments']
 outdir=R/'prompts_v10';outdir.mkdir(exist_ok=True)
 prompts=[];bindings=[];shotledger=[]
 for seg,g,co in zip(plans,geos,cont):
  i=seg['id'];shots=SHOTS[i];n=len(shots);sec=seg['seconds'];assets,omitted=selected_assets(seg,g)
  # Story-specific cuts: long dialogue holds; reveal/action cuts get enough setup.
  fractions={6:[0,.84,1],10:[0,.25,1],17:[0,.18,1],28:[0,.22,1],38:[0,.70,1],44:[0,.5,1],47:[0,.42,.69,1],50:[0,3/14,1],58:[0,.1,.2,1],65:[0,.18,.6,.8,1],82:[0,.34,.67,.87,1],25:[0,.18,.36,.5,1],88:[0,5/12,7.2/12,1],90:[0,.15,1]}.get(i,[q/n for q in range(n+1)])
  times=[round(sec*f,2) for f in fractions];times[-1]=float(sec)
  optics=[];cams=[];actions=[];modes=[];cutledger=[]
  screen_positions={};axis_sides={}
  for k in dict.fromkeys(seg['cast_codes']):
   root=ST[C[k]]['character'];v=g['start'].get(k,g['all_start'].get(k,g['end'].get(k)))
   if v and root not in screen_positions:screen_positions[root]=v['xyz'][:2]
  for ix,(focus,frame,mode,action) in enumerate(shots):
   t0,t1=fractions[ix:ix+2];a,b=times[ix:ix+2];c=shot_camera(g,list(focus),frame,mode,t0,t1,ix)
   if i in AXIS_PAIRS and ix:
    u,v=AXIS_PAIRS[i];u0,v0=c['book'][u]['xyz'],c['book'][v]['xyz'];ux,uy=v0[0]-u0[0],v0[1]-u0[1]
    def side(p):return ux*(p[1]-u0[1])-uy*(p[0]-u0[0])
    previous=cutledger[-1]['camera']['camera']
    if side(previous)*side(c['camera'])<0 or i==32:
     # The new camera remains on the side of the original dialogue axis,
     # including an actor who has walked since the initial establishing shot.
     if i==32:
      u0,v0=g['start'][u]['xyz'],g['start'][v]['xyz'];ux,uy=v0[0]-u0[0],v0[1]-u0[1]
     if side(previous)*side(c['camera'])>=0:pass
     else:
      for name in ['camera','endcamera']:
       p=c[name];t=((p[0]-u0[0])*ux+(p[1]-u0[1])*uy)/(ux*ux+uy*uy);px,py=u0[0]+t*ux,u0[1]+t*uy;c[name]=[2*px-p[0],2*py-p[1],p[2]]
     for pn,bn,an in [('camera','book','az'),('endcamera','endbook','endaz')]:
      target=[sum(c[bn][k]['xyz'][z] for k in c['keys'])/len(c['keys']) for z in [0,1]];p=c[pn];c[an]=math.degrees(math.atan2(target[0]-p[0],target[1]-p[1]))%360
   cam=c['camera'];end=c['endcamera'];keys=c['keys'];primary=c.get('label') or N[keys[0]]
   modeword={'fixed':'固定机位，零位移','push':'匀速物理推进','pull':'匀速后拉','track':'匀速跟拍'}[mode]
   travel=math.dist(cam,end)
   compass=bearing((c['az']+180)%360)
   detail=c.get('label') or primary+('的眼神与头甲转角' if frame in ['CU','MCU'] else '的落足、手掌与接触物' if frame in ['WS','EWS'] else '的头肩和手势')
   optics.append(f'CUT {ix+1}：{frame}，FOV {c["fov"]}°，{c["tilt"]}，机位高{cam[2]:.3f}m，摄影机位于主体{compass}方；焦点锁定{detail}。\n本镜人物：{actor_line(c["book"],keys)}。\n机位坐标：{pos(cam)}，高{cam[2]:.3f}m，镜头朝{bearing(c["az"])}。\n终点人物：{actor_line(c["endbook"],keys)}。\n终点机位：{pos(end)}，高{end[2]:.3f}m，镜头朝{bearing(c["endaz"])}。')
   for k in keys:screen_positions[ST[C[k]]['character']]=c['book'][k]['xyz'][:2]
   crossing=None;new_sides={};roots=sorted(screen_positions)
   for ui,u in enumerate(roots):
    for v in roots[ui+1:]:
     pu,pv=screen_positions[u],screen_positions[v];dx,dy=pv[0]-pu[0],pv[1]-pu[1]
     if math.hypot(dx,dy)<.09:continue
     sign=dx*(cam[1]-pu[1])-dy*(cam[0]-pu[0])
     if abs(sign)>.001:
      new_sides[(u,v)]=1 if sign>0 else -1
      if (u,v) in axis_sides and axis_sides[(u,v)]!=new_sides[(u,v)]:crossing=(u,v)
   axis_sides=new_sides or axis_sides
   has_named_body=c.get('label') and any(name in primary for name in PN.values())
   composition=f'{primary}在画面中央' if c.get('label') and not has_named_body else visible_composition(c)
   axis=(f'摄影轴线取{crossing[0]}至{crossing[1]}连线；有意越轴：' if crossing else '屏幕方向：')+composition+'。'
   for k in keys:screen_positions[ST[C[k]]['character']]=c['endbook'][k]['xyz'][:2]
   if frame=='POV':axis+=('翼刃主观视角，从目镜看出去，翼刃本体不在该主观视野内。' if i==90 else '裂空主观视角，从机头看出去；该镜先将机头朝向西北礁石通道，目标方向与机体朝向一致。' if i==47 else '裂空主观视角，从机头看出去，机体本体不在该主观视野内。')
   if i==92:axis+='只拍手爪与晶石，翼刃头部出画；手爪高度是沙面上37米（机体离地25米加局部手位12米）。'
   cams.append(f'CUT {ix+1}：{modeword}，在{a:.2f}–{b:.2f}秒内由{pos(cam)}到{pos(end)}，路径长{travel:.2f}m；起始构图以{detail}为视觉中心，结束构图呈现{action.split("；")[-1]}；焦点沿该接触或视线目标变化，切点落在本镜戏剧结果。{axis}')
   modes.append(f'{a:.2f}s–{b:.2f}s — CUT {ix+1}'+('，唯一连续镜头，不切镜' if n==1 else '')+f'：{seg["dramatic_purpose"]}，{frame}。')
   if ix<n-1:modes.append(f'{b:.2f}s HARD CUT')
   actions.append(f'{a:.2f}–{b:.2f}秒，CUT {ix+1}：{action}。')
   cutledger.append({'cut':ix+1,'start':a,'end':b,'focus':[C[k] for k in keys],'action':action,'camera':c})
  reference=['无实传参考图；以下为本段文字临时视觉设定：本地参考文件已复核，平台上传尚未进行；下列外形、尺度与状态在本段展开。']
  for k in dict.fromkeys(seg['cast_codes']):
   st=ST[C[k]];ps=st['provisional_size'];size='、'.join(f'{v:g}m' for key,v in ps.items() if key.endswith('_m'))
   desc=st['identity']['value'];tokens='、'.join(st['required_tokens'])
   reference.append(f'{N[k]}（{st["character"]}，{st["form"]}）：{desc}；尺寸{size}'+('，临时制作比例' if ps.get('provisional') else '，用户确定/同项目已确认比例')+f'；识别特征：{tokens}。')
  for a in assets:reference.append(f'本地参考{a["slot"]}：{a["role"]}。')
  scene=seg['scene'];p=g['source_paragraph_start']
  location='海崖平台' if scene==6 else '金刚驾驶舱主控地面' if all(s[0]=='h' for s in shots) and scene==4 else '海滩停车场椰树根' if scene==2 else '西北礁石通道' if scene in [4,5] and i>=54 else '海滩沙坑与活动区'
  origin='海崖观察平台中心' if scene==6 else '牵制区沙面固定标记（西北礁石中心在西50米北50米）' if scene in [4,5] else '下车点旁椰树根' if scene==2 else '沙坑中心' if scene==1 else '活动区蓝铲旁湿沙点'
  declared={k:g['start'].get(k,g['all_start'].get(k,g['end'].get(k))) for k in dict.fromkeys(seg['cast_codes'])}
  declared={k:v for k,v in declared.items() if v}
  layout=['地面是有实际起伏的沙与礁石，海在南，岸上入口在北；场地边界：开阔。',f'空间坐标：原点={origin}，北=岸上入口方向；{actor_line(declared,list(declared))}。']
  if scene==6:layout[0]='海崖平台向南俯视海滩，树林贴海滩边；场地边界：开阔。海崖新原点南130米是阿呜所在沙滩，平台高差由镜头高度表达。'
  props=[]
  if scene==1:props=['污染晶石=原点，高0.08m，宽0.07m','沙坑=原点，高0.01m，宽0.5m']
  if scene==2:props=['红书包=原点西7m北12.35m，高1.05m，宽0.38m','椰树=原点东1m南6m，高7m，宽0.6m']
  if scene==3:
   props=['椰树=原点东6m南2m，高7m，宽0.6m','垃圾桶=原点东4m北2m，高0.8m，宽0.5m']
   if 26<=i<=32:props.append('沙质炎狮及蓝铲=原点，高0.35m，宽0.6m')
   if 33<=i<=37:props.append('落沙空瓶=原点东2m北1m，高0.06m，宽0.22m')
  if scene in [4,5]:
   props=['西侧岩锚=原点西54m北49m，高3m，宽1.2m','东侧岩锚=原点西46m北55m，高3m，宽1.2m']
   if 48<=i<=57:props.append('废渔网=原点西35m北35m，高0.5m，宽2m')
   if 58<=i<=62:props.append('废渔网=原点西50m北52m，高3m，宽10m')
   if i>=80 and i<=82:props.append('净化晶石=原点西51m北29m，高0.08m，宽0.07m')
  if any(c['camera']['cabin'] for c in cutledger):
   props+=['前观察窗=原点北2m，离地0.8m，高1.4m，宽2.4m','后视战术监视屏=原点东0.7m北0.9m，离地1m，高0.5m，宽0.7m']
   layout.append('舱内CUT独立采用主控地面局部原点；前观察窗朝机甲正前，监视屏显示机甲后方的实时影像，屏内外不共享实体坐标。舱外CUT使用沙滩原点。')
  if i==65:props+=['入舱低礁=原点西47m北43m，高1m，宽1m','前俯舱口下沿=原点西48m北42m，离地3m，高2.2m，宽1.2m']
  if i==38:props+=['低沙脊=原点南9m，高0.6m，宽3m']
  if i==92:props+=['翼刃手爪=原点南3m，离地37m，高1.5m，宽2m','另一颗紫黑晶石=原点南3m，离地37.7m，高0.3m，宽0.3m']
  if props:layout.append('场景物：'+'；'.join(props)+'。')
  first=[]
  for k in dict.fromkeys(seg['cast_codes']):
   v=g['start'].get(k)
   if v:first.append(f'{N[k]}：{pos(v["xyz"])}，朝{bearing(v["face"])}；{v["holding"]}；{v["condition"]}。'.replace('依旧','').replace('再次','').replace('已从椰树','从椰树'))
   else:first.append(f'{N[k]}：首帧不是独立实体，只在本段可见变形后出现，尺寸与机械展开按本段动作执行。')
  absent_notes={
   7:'雷犀、裂空和金刚的头肩已在喝止后缩到拉链下，被不透明红色包布完整遮住，本段不入画。',
   9:'裂空说完抱怨后缩回红包，翼肩与头冠均低于不透明包沿，裂空被包布遮住不入画。',
   26:'海鸥已飞离活动区，位于东40米南55米离地9米的远海，超出炎狮近景的水平视窗。',
   34:'迷你飞机裂空在沙面0.1米处，被人类腰部以上构图的下缘裁去，裂空不入画。',
   38:'炎狮、雷犀、裂空、金刚先被吸聚卷流遮住，随人后撤至低沙脊北侧，0.2米身体被0.6米沙脊挡住，本段不入画。',
   40:'本镜采用朝向父母的30度水平视场，阿呜和男生在镜轴以外约26度的南侧区域，均不入画。',
   42:'疏散宽镜中后方0.2米伙伴只呈不可辨甲色微点，不展示面甲、独立表演或身份特征。',
   43:'游客已沿入口向北跑至西15米北40米，位于家人近景镜头背侧，游客不入画。',
   55:'取网的两只0.2米伙伴沿潮沟钻进低礁背面，被岩体遮住；远景只有不可辨甲色微点。'}
  if i in absent_notes:first.append(absent_notes[i])
  cabin_only=all(s[0]=='h' for s in shots) and scene==4
  if cabin_only:first.append('金刚机体是这间驾驶舱的载体，内景只拍驾驶者与主控设施；舱外角色只通过观察窗或监视屏形成影像，不在驾驶舱内生成实体。')
  if i>1 and plans[i-2]['scene']==scene and i not in absent_notes and not cabin_only:
   castnames={ST[C[k]]['character'] for k in seg['cast_codes']};written=set()
   for k in dict.fromkeys(plans[i-2]['cast_codes']):
    if ST[C[k]]['character'] not in castnames and PN[k] not in written:
     written.add(PN[k]);v=g['all_start'].get(k)
     first.append(f'{PN[k]}本段不入画，位于{pos(v["xyz"])}的当前取景边界之外。' if v else f'{PN[k]}已经离开本段取景区。')
  endtext='；'.join(f'{N[k]}在{pos(v["xyz"])}面朝{bearing(v["face"])}，{v["holding"]}，{v["condition"]}' for k,v in g['end'].items())
  physical='沙粒与物件受重力落地，手脚与支撑面保持接触；机械关节不穿模。当前尺度：'+'；'.join(f'{N[k]}为{SIZE[k]:g}m' for k in dict.fromkeys(seg['cast_codes']) if k!='t')+'，按当前可见主体尺度构图。'
  if i==58:physical+='废网临时展开长14米、有效拦截宽10米、高3米，两端各留2米余绳绕岩，锚结承力；网脚贴沙，缠的是20米怪物小腿。'
  if 28<=i<=43:physical+='沙质炎狮已在撞击后成为散沙；背景参考内原有沙堡或完整雕塑不作为动态实物保留。'
  blocks=[('生成规格',f'片段 {i:02d}/{len(plans):02d}；{n} 个镜头；总时长 {sec} 秒；16:9。'),('场景背景',f'{co["lighting"]}，{location}，晴朗海风；当下目标是{seg["dramatic_purpose"]}。'+('场景由战后中午明确转为黄昏，沙滩清理动作从弯腰捡拾开始。' if i==88 else '')),
   ('当前参考素材','\n'.join(reference)),('场地布局','\n'.join(layout)),('首帧／场面调度','\n'.join(first)),('镜头模式','\n'.join(modes)),('光学与景别','\n'.join(optics)),('摄影机','\n'.join(cams)),('动作','\n'.join(actions)),('表演',seg['camera_intent']+'。人的眼神、呼吸、重心先于手势变化；机甲通过目镜亮度、头甲转角、肩髋与掌指表达，固定面甲无嘴部开合。动作与对白并行，不把每句说完都停成摆拍。'),('物理效果',physical),('灯光',co['lighting']+'；金属边缘受光保留，暗部由沙面反光补亮；粒子不盖住接触点与角色眼睛。'),('声音',sounds(seg)),('风格','同项目高质量3D儿童机甲动画，清楚的红蓝金角色配色，PBR金属粗糙度分区，皮肤柔和次表面散射；清晰关节、实物接触与可读表演。'),('输出设置',f'{sec}秒，16:9，720P，24fps；动作正常速度，时间轴与镜头数按生成规格；不嵌字幕、标注或水印。'),('正向锁定','最后一帧：'+endtext+'。相同角色的变形前后只出现一个本体，外部事件只能经观察窗或监视屏进入舱内画面。')]
  text='\n\n'.join(k+'\n'+v for k,v in blocks)+'\n'
  file=outdir/f'S{i:03d}.txt';file.write_text(text,encoding='utf-8')
  prompts.append({'segment_id':i,'dialogue_ids':seg['dialogue_ids'],'characters':seg['characters'],'prompt_file':str(file.relative_to(R)).replace('\\','/')})
  bindings.append({'segment_id':i,'prompt_sha256':hashlib.sha256(text.encode()).hexdigest(),'assets':assets,'explicit_omissions':omitted,'actual_upload_status':'NOT_UPLOADED','per_cut_required_roles':[{'cut':q+1,'focus':s[0],'action':s[3],'slots':[a['slot'] for a in assets]} for q,s in enumerate(shots)]})
  shotledger.append({'segment_id':i,'source_paragraphs':[g['source_paragraph_start'],g['source_paragraph_end']],'dialogue_ids':seg['dialogue_ids'],'cuts':cutledger})
 write(R/'outputs/07_prompts.v10.json',envelope('07_prompts',{'prompts':prompts}))
 write(R/'LOCAL_ASSET_BINDINGS_V10.json',{'policy':'用户适用资产优先；生成图仅补缺失状态、视角或道具；尚未上传或付费提交','segments':bindings})
 write(R/'AUTHORED_CUT_LEDGER_V10.json',{'author':'Codex本会话主作者；不是独立审核意见','segments':shotledger})
 print('authored prompts',len(prompts),'cuts',sum(len(v) for v in SHOTS.values()))
if __name__=='__main__':main()
