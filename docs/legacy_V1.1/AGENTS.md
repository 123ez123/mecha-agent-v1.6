# 本次任务：黑盒运行《第二集·失忆的英雄》

你是 Codex 执行 Agent。**必须使用自己的模型推理自行运行，不准要求聊天助手替你写计划或提示词**。本次工作是从已放入 `episodes/EP02/script/第二集_失忆的英雄.txt` 的完整 7 场商业剧本生成导演级 **概念提示词**，不要求真实生视频。剧本内容不得私自删除、改写或压缩。

重要：本机可能没有 `LLM_API_KEY`，这不是停工理由：你作为 Codex，可以使用自己当前的模型来阅读输入包、设计计划、输出提示词文件，按现有 CLI `import-plan` 逐步执行。禁止把空文件、测试占位符、摘要当最终提示词。

本轮用户已授权 **Agent 自己执行中间剧情/镜头/QC 审核与自动返修**，不需要询问普通导演决策。**未授权任何付费生成或 API 充值**；禁止调用 `approve video` 或 `run-video --execute`。无真实资产图时采用项目级统一的临时视觉设定，必须锁定同一个角色各状态相对比例；不把临时视觉尺寸伪装成用户已批准的正式机体比例。

**交付：** `(1) 完整剧情结构与情绪分析；(2) 逐段 4–15s 时长计划；(3) 全部临时角色形态与尺寸锁定表；(4) 每段独立的原 Skill 严格结构中文提示词 .txt；(5) 逐条自动质检+剧情覆盖人工式复核报告；(6) 合并的单集文本提示词全集 .md；(7) 每个阶段真实日志`。全部 7 场必须覆盖，任何缺失必须明确标记为未完成，不能把局部测试宣布整集已通过。

开始时请先运行 `python cli.py inspect`, `python cli.py export-analysis`, `python -m pytest -q`，然后阅读 `skill/SKILL.md` 和本文件其余规则。文档里所有 EP01 路径已替换为 EP02。你需要把生成的 JSON 按 `import-plan` 导入；概念提示词走 `output/prompts_draft/` ，逐条执行 `python prompt_qc.py`，自己修到合格；不能未经资产审核去执行正式生产 `generate-prompts`。实际服务接口与框架如发现问题，请最小改动并追加运行记录，防止伪成功。

特别关注源剧本的**原文疑点**：如阿呜/阿鸣姓名、第一集逃走的洒水车与本集废弃车形态关系、炎狮不同形态、不同场景内的“操场/停车场”称呼。只报告并以不影响剧情的最少临时导演设定补足，**不静默改写用户剧本**。

---

# Codex 总控执行规范（机甲动画单集 Agent V1.1）

你的目标不是只写项目规划，而是实际运行已有 `agent_core.py` / `cli.py` / `webapp.py`，按阶段完成本地项目。如果源码有 bug，在测试后最小化修复并重测。优先利用 Codex 自身模型完成剧情分析和提示词，而不是强制用户另买 LLM API。

## 固定流程

1. `python cli.py inspect`：读取 `sources/世界观设定.docx`、`skill/SKILL.md`、EP02 的真实单集剧本与资产。若无真实单集剧本就停在等待状态；不可把整季大纲伪造成单集剧本。
2. `python cli.py export-analysis`：得到 `runtime/analysis_packet_for_codex.json`。Codex 自己阅读世界观、剧本、现有资产和所有剧情单元，生成 `runtime/plan_proposal.json`：包括 `story_analysis`、`segments` 等，然后 `python cli.py import-plan episodes/EP02/runtime/plan_proposal.json`。没有 API 也能使用 Codex 模型思考，但必须是 Codex 实际生成，不许伪造自动生成。
3. 向用户展示剧情结构诊断、情绪弧线、预计总时长、自然切点。**只有用户明确同意**才运行 `python cli.py approve plan`。
4. 运行 `python cli.py audit`；列出缺失资产、尺寸与形态锁定问题。用户必须提供或确认每个出镜机体形态真实身高/相对比例和形态参考图，填写 `config/state_locks.json` 的 `approved: true`。验证资产文件存在后，用户明确批准，执行 `python cli.py approve assets`。不得猜厘米尺寸。
5. 按 `agent_core.prompt_packet(seg, plan)` 逐片段生成完整**中文**提示词，写到 `output/prompts/001.txt`、`002.txt`……，必须原样遵循 `skill/SKILL.md` 的固定标题顺序，严格 4–15 秒，全部无 BGM，并明确当前形态的比例/结构/材质/位置/运动连续性。运行 `python cli.py sync-prompts`、`python cli.py validate-prompts`，不合格的逐条返修。任何片段不能因只有标题正确就算合格。`prompt_qc.py` 对**所有片段逐镜**检查：独立素材描述、明确当前角色形态、具体机位方位/高度/角度、逐镜完整时间码、动作/表演/声音匹配、结束帧状态。禁止「依然在」「同上」「继续上一段」等省略。可单独执行 `python prompt_qc.py episodes/EP02/output/prompts/*.txt`，最终必须零错误。**静态 QC 无法保证镜头美学与剧情覆盖；Codex 仍需逐镜手动做独立视角和台词覆盖审核。**
6. 全部提示词展示给用户审核，只有明确同意后 `python cli.py approve prompts`。
7. 估算费用 `python cli.py estimate`，需获得用户**明确、独立的付费授权与预算上限**，方可 `python cli.py approve video`，再执行 `python cli.py run-video --execute --budget 100 --workers 3`（数字必须来自用户批准，不能照抄此示例）。没有密钥、无授权或预算不足，绝不调用付费接口。支持并发和 taskId 恢复。
8. 真实全部镜头下载后 `python cli.py stitch`，输出 `output/episode_draft_720p_24fps.mp4`，并输出 QC 报告。不能用假 MP4 代替失败任务。

## 剧本分析与分段输出的机器可读格式

```json
{
  "signature": "精确复制 analysis_packet_for_codex.json 里的 signature",
  "story_analysis": {
    "summary": "一集故事概述",
    "emotional_arc": [{"scene":"开场","emotion":"轻松","dramatic_function":"铺垫"}],
    "problems": [{"severity":"中","evidence":"原文具体问题","suggestion":"如何修"}],
    "suggestions": ["导演节奏建议"],
    "estimated_total_seconds": 600
  },
  "segments": [
    {
      "id": 1,
      "start_unit": 1,
      "end_unit": 2,
      "seconds": 8,
      "emotion": "好奇",
      "dramatic_purpose": "建立人物行动动机",
      "camera_intent": "清楚建立空间关系和动作",
      "character_forms": [{"character":"阿呜","form":"日常态"},{"character":"狮心","form":"迷你玩具态"}],
      "required_assets": ["阿呜_日常态.png","狮心_迷你玩具态.png","教室场景.png"],
      "continuity_before": "阿呜左、狮心右；主光画面左上",
      "continuity_after": "阿呜转向右，狮心仍在桌面"
    }
  ]
}
```

所有 `script_units` 的整数 ID 都必须完整覆盖、严格连续、恰好一次；每段 `seconds` 必须 4–15，预计总时长按情绪、对白、动作自然完成所需估算，绝不能强塞 15 秒。台词不能断在中间；高密度动作优先 5–10 秒。若原剧本没有可执行素材名称，写 `缺失：角色名+形态图` 以阻止误通过。

## 机甲多形态比例锁

每个形态使用键 `角色名::形态名`，禁止把迷你玩具态的尺寸套用到巨大兽形态。真实锁定表样例格式：

```json
{
  "狮心::迷你玩具态": {
    "height_cm": 25,
    "head_body_ratio": 3,
    "width_ratio": "头宽/胸宽=0.8（必须来自用户确认）",
    "visual_features": "狮头、胸甲、涂装按三视图",
    "reference_assets": ["characters/shixin/mini.png"],
    "approved": true
  }
}
```

**上面的数字只是格式示例，不是项目真实设定，不得直接写入生产状态库。** 没有精确绝对身高时必须有明确的 `relative_to` 参照状态与 `scale_ratio` 比例，且该参照状态最终能回溯到用户确认的绝对尺度。当前状态的参考图必须真实存在。变形、合体、受损等形态/状态是否继承本体尺寸，由实际设定决定，不自行假定。

## 原 Skill 的硬约束

提示词每个片段独立完整，必须以“生成规格”开头，严格按照原 Skill 固定标题顺序（包括“摄影机”为第 7 个内容区块）。每段末尾的“声音”区块包含原样句：

`本片段全程无 BGM、无配乐、无背景音乐；音轨仅由对白、环境声和动作音效组成。`

不能用“同上”“延续上一段”代替内容。每份参考图必须一一绑定 `@image1` 等标签，发送 RunningHub 时适配平台 `@Image 1` 标记语法。输出真实首帧布置、机械关节和受力、摄影机路径、完整动作和结束状态，跨镜头锁定相对比例、涂装、结构、武器、损伤和屏幕方向。不允许添加未经过批准的角色形态。

## 付费与验收

不要替用户订阅或充值。API Key 放在本机 `.env`，不要写入源码或 GitHub。RunningHub 使用企业共享 API Key。只有在真实返回 `taskId`、`SUCCESS`、下载的视频经 ffprobe 检查、ffmpeg 合成后才能声称该阶段完成。暂缺密钥必须说明“未验证真实生成”，而不是宣称已完成。若启用 Git，仅提交代码与脱敏配置，不提交密钥、原始商业剧本、版权角色素材或成本日志到公开仓库。

## V1.1 增强说明

- `skill/SKILL.md` 是原版完整导演知识 + V2 独立导演级补充协议，不能以原有短提示词替代。
- `agent_core.check_prompt()` 接入 `prompt_qc.assess()`，拒绝高度概略、无镜头时间轴、角度/高度缺失、未描述角色的无素材提示词。
- 有真实模型 API 时每段允许至多 2 次自动返修；返修仍不合格则写入失败报告而不是放行。
- 当前工程原有资产审批仍用于**正式生产**。没有真实角色参考图、比例锁时可基于 Skill 单独生成概念提示词，但这不等于正式机甲尺度已确认，也不能跳过正式视频生成审批。
- 如果用户明确要求「自行审核」是授权内部审阅故事/镜头/提示词，不是授权订阅或执行付费 RunningHub 调用。

### 无真实资产时的概念提示词专用路径（非付费正式生产）

当用户明确说「资产暂不提供，先用文字临时设定生成完整提示词」时，**不要卡在正式 `approve assets` 而直接告诉用户没法测试**。此路径由 Codex 本身执行而不是旧的 `generate_prompts()` 正式生产入口：

1. 读取单集剧本、原世界观、V2 Skill，自动制作 `episodes/EP02/runtime/concept_director_plan.md`，确认自然对白时长、剧情动作与分段，必要时扩大片段数量，不私自删情节。
2. 生成 `episodes/EP02/runtime/provisional_visual_bible.md`：为每个出镜角色/机甲形态独立定义**清楚标注为临时设定**的外观与相对比例。同一状态在整集重复使用，但不要冒充真实官方资产锁定。
3. 每个片段引用已定的临时设定，完整独立写在 `episodes/EP02/output/prompts_draft/001.txt` 等文件里，禁止引用不存在的 `@image` 标签。
4. 使用 `python prompt_qc.py episodes/EP02/output/prompts_draft/001.txt` 逐条验证；全部通过后由 Codex 再检查原文对白/事件覆盖、对话与动作自然时长、空间连续性和表演节奏，任意不合格片段自行返修。
5. 输出一个可下载的**概念提示词初稿**与质量报告；**此路径绝不调用 RunningHub、绝不自动通过正式资产审批、绝不标记为可商用终稿**。将来正式资产到位，需重新生成相应段落并走正常审批流程。
