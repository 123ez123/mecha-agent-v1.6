# 本机环境与工作流检查（2026-10-21）

结论：原始机器环境缺依赖，不能直接运行；本次已创建项目 .venv 并安装 requirements.txt，本地外部模型导入流程可运行。尚未生成整集内容或验证真实 LLM API。

## 环境与实测

- Windows / PowerShell，Python 3.14.5。
- 解释器：项目内 `.venv\Scripts\python.exe`；全局 python 仍缺 python-docx/jsonschema，请使用项目解释器。
- 依赖：requirements.txt 全部安装；官方 PyPI 读取超时后改用清华 PyPI 镜像，未更改全局 pip 配置。
- `python -m pip check`：No broken requirements found。
- `.venv\Scripts\python.exe -m pytest -q -ra`：335 passed，8 skipped，1 warning，23.89 秒。
- 8 项跳过：原始 output/runs/A 与 EP03_A 未附带；符合交付说明。
- 1 项警告：Starlette TestClient 的 httpx 弃用警告；当前测试通过。
- ffmpeg / ffprobe 已在 PATH。
- 进程环境未设置 LLM_API_KEY、OPENAI_API_KEY、LLM_MODEL、LLM_BASE_URL、RUNNINGHUB_API_KEY，项目根目录未见 .env；本地导入模式不依赖这些配置。
- run_pipeline.py --help 成功；旧 webapp 模块导入成功，网页控制台测试通过。

## 本次冒烟检查

保留两个检查 run，均只初始化并导出 01，没有生成模型内容：

- output/runs/ENV_CHECK_20261021_EP02/
- output/runs/ENV_CHECK_20261021_EP03/

两集 baseline 与剧本哈希一致；严格空间模式开启；世界观 DOCX 读取成功（9806 字符）；01 输入包及状态查询正常。

样例 examples/EP03/prompts/S024.txt 无 run 上下文检查 pass=true，但有空间人工核对提示。此结果不代表全集带状态库上下文的 QC 已重新验证。

现有回归测试包含 01–07 固定夹具导入、硬 QC、草稿合稿及导演 QC 门禁；固定夹具回放不是本次真实模型生成或独立艺术审核。

## 生产工作流

baseline → init → 01 剧本分析 → 02 情绪关系 → 03 时长估算 → 04 分段 → 05 资产状态 → 06 连续性 → 07 提示词 → 硬 QC / 返修 → 08 独立导演 QC → finalize。

01–08 采用 export → 模型阅读 packet.json 全材料并写 JSON / 提示词 → import。程序不会在外部模型模式自行写完整剧情提示词，也没有一键全自动调度。

生成者必须阅读 output/WORKER_GUIDE.md、skill/SKILL.md、skill/SKILL_SUPPLEMENT.md，遵守当前 §M 用户裁决。世界观与剧本等原材料齐全。08 需要独立审核者，不能只更换同一生成者的署名。

## 影响正式交付的问题

1. 审核失效检查不足：mecha_tools/pipeline.py finalize 中把刚读取的 07 与再次读取的同一 07 作哈希比较，不能证明硬 QC / 导演 QC 对应当前提示词。修改 07 或其引用的 txt 后，旧审核不保证失效。CODEX_HANDOFF.md 已记录 EP03 v6 沿用 v5 导演 QC 的实例。正式生产每次返修后应重新 import 07、运行 qc、export/import 08 并由独立审核者重新审阅，再 finalize；不能仅凭 FINAL 字样判断交付有效。
2. webapp.py / cli.py 是旧版流程：webapp 调用 agent_core，不是 run_pipeline 八阶段控制台，页面部分文字仍写 EP01，而实际 agent_core 固定 EP02。应优先使用 run_pipeline.py。
3. 工作者指南仍含 /workspace/mecha_work、.venv/bin/python 等旧 Linux 路径；本机替换为当前项目路径及 .venv\Scripts\python.exe。
4. requirements.txt 只有最低版本，无依赖锁文件；本机现装版本通过测试，但未来安装结果不保证一致。本次版本清单另存 LOCAL_ENV_FREEZE_20261021.txt。
5. api-generate 真实 API 路径仍未验证；旧版视频流程另需接口配置、资产和审批。本次未调用模型 API 或视频 API。

## PowerShell 入口

在项目根目录执行，无需激活虚拟环境：

```powershell
.\.venv\Scripts\python.exe run_pipeline.py --help
.\.venv\Scripts\python.exe run_pipeline.py status --run ENV_CHECK_20261021_EP03
```

新生产任务应换独立 run 名，按 README 执行 init / export / import；不要将检查 run 当作已生成或已审核内容。

本次未修改业务源码、剧本、Skill、基准或 QC 规则；新增本地虚拟环境、检查 run 和环境报告。
