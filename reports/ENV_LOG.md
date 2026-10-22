# ENV_LOG — 环境与生成方式

## 环境
- 系统：Linux 6.12（Grok Bot 共享工作机 /workspace/mecha_work）
- Python：3.13.5（.venv/bin/python）
- 代码仓库：git，交付前 HEAD = d34d7cc（v1.5 审计 diff）
- 工具版本：mecha_tools v1.5；测试 332 项通过（tests/，v1.5 记录为 324 passed / 8 skipped；合计 332 项，0 失败）
- 硬 QC：mecha_tools/hard_qc.py、spatial_qc.py、spatial_view.py（+ spatial_v15.py、episode_v15.py）
- 规则：skill/SKILL.md（未改）+ skill/SKILL_SUPPLEMENT.md §J（v1.3）/§K（v1.4）/§L（v1.5）

## 生成方式
- **外部模型导入模式**：run_pipeline.py export 输出阶段输入包 → Grok Bot 内部 AI 工作者充当导演模型完成该阶段 → run_pipeline.py import 校验后导入。每次导入在 provenance.jsonl 记录输入包哈希和 generator.who。
- generator.who 已如实标注（例：“Grok Bot 内部 AI 工作者（生成工作者EP03_A，充当导演模型；非程序 API 调用）”；QC 为“独立QC审核者EP03_A-QC”）。
- **无种子**：seed 和 temperature 字段为 null，没有伪造种子；结果不可逐字复现。
- LLM API 生成路径（api-generate）因没有 API key，**未验证**。
- **没有调用任何付费视频生成接口**，也没有生成视频。提示词里的所有尺寸、配色都是临时设定，未传参考图。

## 本次交付操作
- 只做复制、统计、写文档、打包。没有新生成、没有返修、没有新 QC、没有升级工具。
- 新增一个只读脚本 verify_coverage.py，用来复核 A final 的覆盖情况（结果见 coverage_EP03_A.json）。
