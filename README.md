# 机甲动画 Agent v1.6（独立可用包）

> 视频统一入口 `video_generate.py`：即梦 Seedance2.0 Mini、720P、16:9，默认5路，支持显式设置至10路；受理并不代表实际计算并发上限已验证。按用户最新要求，RunningHub应用和企业备用通道均关闭新提交。已有任务可续查。使用说明见 [docs/VIDEO_CHANNELS.md](docs/VIDEO_CHANNELS.md)。

## 导演指令 v1.7（2026-10-23）

凯兽项目新规划目标约10分钟，保留原句对白与关键情节；喜剧镜头加强有动机的急推、急拉、急摇与倾斜。独立导演逐CUT核查首、中、末尺度、站位、摄影和连续性，并绑定当前提示词哈希。旧EP13提示词和成片保持冻结。这是提示词及流程升级，不是模型权重微调；真实成片收益仍待原速视听验证。详见 [导演执行补充](skill/references/DIRECTOR_V1_7.md)。

## 多项目入口

现有凯兽/机甲题材继续使用原命令、世界观、Skill 和状态库；新建规划使用下述导演指令v1.7。新题材请按 [多项目审查与接入说明](docs/MULTI_PROJECT_AUDIT.md) 复制 `projects/_template/`，用 `run_pipeline.py baseline/init --project <项目配置>` 建立独立项目；后续阶段、提示词区块结构与视频批处理命令沿用原流程。旧版 `agent_core.py/cli.py` 是历史专项入口，不用于新题材。

## 这是什么
把一集**机甲动画剧本**（中文 .txt）变成一段段可直接喂给视频模型（Seedance 2.0 等）的**中文导演级提示词**的工具链。
它本身不写提示词，写提示词的是“生成模型”（你自己的 Codex / ChatGPT / Claude 等）；本 Agent 负责：
1. 把剧本拆成**基准**（场次、逐句对白、关键事件、角色多形态状态库）；
2. 分 8 个阶段（01 剧本分析 → 02 情绪关系 → 03 时长估算 → 04 分段 → 05 资产状态 → 06 连续性 → 07 提示词 → 08 导演 QC）给模型出“输入包”，再把模型写的结果“导入”；
3. 用**硬规则 QC**（程序检查：区块顺序、时间码、台词逐字、空间几何/机位、比例、用户裁决等）逐段把关；
4. 全部通过后 `finalize` 合成终稿。

`run_pipeline.py` 全程只读写本地文件。视频入口 `video_generate.py` 显式执行生成时会调用付费通道，须遵守当前任务授权；旧版 `cli.py run-video` 不作为本工作流入口。

## 目录结构
```
README.md               ← 本文件
CHANGELOG.md            ← V1.1 → v1.6 改了什么、为什么
CODEX_HANDOFF.md        ← 交给 Codex 时的说明与已知问题
run_pipeline.py         ← 主入口（阶段化流水线 + 硬 QC）
agent_core.py cli.py prompt_qc.py webapp.py   ← V1.1 原始 Agent 源码（LLM 调用、旧 CLI、旧单文件 QC、网页）
requirements.txt
mecha_tools/            ← 流水线与 QC 源码（pipeline/hard_qc/spatial_qc/spatial_view/spatial_v15/episode_v15/...）
skill/SKILL.md          ← 导演方法与固定输出结构，含v1.7补充入口
skill/SKILL_SUPPLEMENT.md ← 机器可校验的写法补充 §A–§M（§M = 用户正式裁决，永久规则）
sources/世界观设定.docx  ← 世界观
config/context_terms.json
episodes/EP02/ EP03/    ← 剧本与手工基准配置（新剧本放 episodes/<EP>/script/）
output/baseline/        ← EP02 基准 + 默认继承的角色状态库
output/baseline_EP03/   ← EP03 基准与状态库（抓娃娃怪 20m、炎狮不会飞）
output/WORKER_GUIDE.md  ← 生成工作者 / QC 工作者操作手册（必读）
output/decisions/       ← 用户已确认的规则 + 临时决策；GEN/QC 通用提示模板
tests/                  ← 回归测试与夹具（本轮424通过、8跳过）
reports/                ← EP03 测试报告（稳定性/QC/分段/最终报告/硬 QC），结论如实
examples/EP03/          ← 样例输出：EP03_A v6 的 80 段提示词、终稿、状态库、连续性
examples/合格样例_10秒.txt
docs/legacy_V1.1/       ← V1.1 原说明（AGENTS.md 等，EP02 黑盒任务用，仅供参考）
```

## 安装（第一次）
需要 Python 3.10+（测试过 3.13）。
```bash
cd Mecha_Agent_v1.6
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # 应全部通过：424 passed + 8 skipped（需要原始 output/runs 才能做的逐字比对测试自动跳过）
```
下面命令里的 `python` 指 venv 里的 python。

## 对一个新剧本跑完整流程（外部模型导入模式，推荐）
假设剧本是 `episodes/EP04/script/第四集.txt`，run 名叫 `EP04_A`。

```bash
# 0) 生成基准（场次/对白/事件/状态库）→ output/baseline_EP04/
python run_pipeline.py baseline --episode EP04 --script episodes/EP04/script/第四集.txt
#    状态库默认继承 output/baseline/CHARACTER_STATES.json；新角色/新形态请编辑 output/baseline_EP04/CHARACTER_STATES.json
#    （或写 episodes/EP04/config/baseline_manual.json 后用 --manual 重建）。
#    按 §M：夹娃娃机怪兽变身后 standing_height_m=20；剧本说“不会飞”的角色加 "can_fly": false 和 "no_fly_names"。

# 1) 初始化 run
python run_pipeline.py init --run EP04_A --episode EP04 --script episodes/EP04/script/第四集.txt --scope full

# 2) 阶段 01–07：每个阶段都是 export → 模型写 JSON → import
python run_pipeline.py export --run EP04_A --stage 01_script_analysis
#    把 output/runs/EP04_A/packets/01_script_analysis.packet.md（及 .json）交给你的模型，
#    让它按包里的 output_schema 写 output/runs/EP04_A/outputs/01_script_analysis.json
#    （input_packet_sha256 必须逐字复制包里的 packet_sha256）
python run_pipeline.py import --run EP04_A --stage 01_script_analysis \
       --file output/runs/EP04_A/outputs/01_script_analysis.json --generator "你的模型名"
#    依次重复：02_emotion_relations 03_duration_estimate 04_segmentation 05_asset_states 06_continuity 07_prompts
#    07 阶段：每段完整中文提示词写成 output/runs/EP04_A/prompts_v1/S001.txt …，07 JSON 里 prompt_file 指向它们

# 3) 单段自查（写一段查一段）
python run_pipeline.py check-prompt output/runs/EP04_A/prompts_v1/S001.txt --run EP04_A --segment 1

# 4) 全集硬 QC 与报告
python run_pipeline.py qc --run EP04_A          # all_pass=true 才继续；不过就在 prompts_v2/ 返修后重新 import 07
python run_pipeline.py report --run EP04_A

# 5) 阶段 08：独立导演 QC（换一个没参与生成的模型/人）
python run_pipeline.py export --run EP04_A --stage 08_director_qc
#    审核者写 outputs/08_director_qc.json 后 import（同上）

# 6) 终稿
python run_pipeline.py finalize --run EP04_A      # 08 未通过时只能 --draft
#    终稿：output/runs/EP04_A/final/FINAL_PROMPTS.md / .json
python run_pipeline.py status --run EP04_A
```
原凯兽项目给模型的“工作者提示”可直接用 `output/decisions/GEN_PROMPT_TEMPLATE.txt`（生成）和 `QC_PROMPT_TEMPLATE.txt`（导演 QC），把 `{RUN_ID}` `{EPISODE}` `{SCRIPT_PATH}` `{PROJECT_DIR}` 换掉即可。原项目生成者先读 `output/WORKER_GUIDE.md`、`skill/SKILL.md`、`skill/SKILL_SUPPLEMENT.md`；新项目工作者只按 `projects/<项目ID>/WORKER_INSTRUCTIONS.md` 和当前阶段输入包加载本项目材料。

## 外部模型导入模式是什么
Agent 不需要 API Key：它把每个阶段需要的材料打成“输入包”（packets/），你把包交给任何模型（例如 Codex 在本目录里直接读文件），模型写出 JSON / 提示词文件，再用 `import` 导入。导入时会校验包哈希、schema 与生成者记录（provenance.jsonl），不能伪造“程序自动生成”。

## 接自己的 LLM API（未验证）
```bash
export LLM_API_KEY=...            # 或 OPENAI_API_KEY
export LLM_MODEL=模型名
export LLM_BASE_URL=https://api.openai.com/v1   # 任何 OpenAI 兼容接口
python run_pipeline.py api-generate --run EP04_A --stage 01
```
这条路径（`agent_core.llm` → `pipeline.api_generate`）**在本环境从未用真实 Key 验证过**，可能需要调整；建议优先用外部模型导入模式。文本模型 API 会按你的账户计费，由你自己决定是否使用。

## 凯兽项目用户裁决（v1.6，适用于该项目所有剧本）
见 `skill/SKILL_SUPPLEMENT.md §M`：单集不强制约 10 分钟；夹娃娃机怪兽变身后固定 20m；剧本说“不会飞”就绝对不会飞。硬 QC 检查项“用户裁决”会自动拦截尺寸不一致和飞行画面。

## 诚实说明
- 硬 QC 只能证明格式、台词、几何等可程序检查的项目；镜头美学、剧情把握需要 08 导演 QC 与人工审阅。
- EP03 样例（examples/EP03，v6）硬 QC 80/80，但 v6 **没有做新的独立导演 QC**；总结论见 reports/FINAL_REPORT.md：**部分通过，还需要修复**。
