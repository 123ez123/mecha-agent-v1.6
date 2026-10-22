# CHANGELOG（V1.1 → v1.6）

## V1.1（起点）
Skill V2 协议、prompt_qc.py 单文件检查、agent_core 导演 QC 与两轮返修、RunningHub 异步与 FFmpeg 拼接（需用户付费授权）。问题：提示词 QC 主要数关键词，空间与比例错误查不出；只支持 EP01/EP02 路径。

## v1.0–v1.1 阶段1工具链（run_pipeline.py + mecha_tools/）
- 为什么：V1.1 无法让外部模型分阶段生产、无法复现与溯源。
- 改了什么：8 阶段 export/import（包哈希、schema、provenance）；hard_qc.py 硬规则 QC（区块顺序、时间码、台词逐字与语速、角色状态展开、无 BGM 原句、硬性排除≤5 等）；SKILL_SUPPLEMENT §A–§G。

## v1.2 空间坐标与多剧集
- 为什么：A/B/C 三遍硬 QC 全过，但导演 QC 发现大量机位/朝向错误。
- 改了什么：§H 空间坐标与机位一致性、§I 比例对照（spatial_qc.py）；baseline 命令支持任意剧本（output/baseline_<EP>/）。

## v1.3 视场/体量/道具/身体侧/人物追踪/慢速对白（§J）
- 为什么：EP03_A v2 导演 QC 未过而硬 QC 80/80 全过。改了什么：视场三分、巨物上下视野、道具连续、跨段人物追踪、慢速台词 ≤3 字/秒。

## v1.4 复审问题补漏（§K）
- 审核说明外泄、视场三分精确化、运镜主语与推进终点、台词引号内禁括注、巨物焦点部位、段内转场/闪回。

## v1.5 机位入体/背面锁脸/中央定义/对话越轴/公共句状态/模板残留/镜头单调（§L）
- 为什么：EP03_C 硬 QC 87/87 全过、导演 QC 发现系统性几何错误；B 审核 84 条人工核对 26 条判错。只加严，不放宽阈值。

## v1.6 用户裁决（§M，2026-10-20）
- 为什么：用户对三处长期“待确认”问题做了正式裁决，并要求对所有剧本生效。
- M1 单集时长不强制约 10 分钟（stages.py 03 阶段说明同步）。
- M2 夹娃娃机怪兽变身后身高固定 20m：EP03 状态库 9m(临时)→20m(approved)；`hard_qc.RULE_M2_CLAW_MONSTER_HEIGHT_M=20`。
- M3 “不会飞”绝对不会飞：状态库 `can_fly=false` + `no_fly_names`；`hard_qc.check_no_fly` 拦截飞起/飞行/起飞/腾空/悬浮/悬停/升空/冲上云霄/悬空移动等（否定、硬性排除、台词不算）。
- M4 尺寸与注册表一致：`hard_qc.check_size_registry` 拦截提示词里与状态库不一致的巨物身高。
- 新检查项名“用户裁决”；新增 tests/test_user_rulings_v16.py（11 条）；smoke 回放数据改为 tests/fixtures/smoke_run/ 只读副本，使包不依赖 output/runs/。全部 343 条测试通过。
- 文档：WORKER_GUIDE 第7节；decisions 改为“用户已确认 U1–U3 + 临时决策”；GEN/QC 提示模板改为不绑定 EP02 的通用版（EP02 原版保留为 *_EP02原版.txt）。
- 样例：EP03_A v6（22 段改动，16 段逐镜重写几何，硬 QC 80/80；未做新导演 QC）。
