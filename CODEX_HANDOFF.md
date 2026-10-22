# CODEX_HANDOFF（v1.6）

> 2026-10-21 本机后续接入：新流程见 docs/EPISODE_WORKFLOW.md 与 docs/VIDEO_CHANNELS.md，视频队列/自动剪辑入口 video_generate.py。旧导演审核沿用问题已加入输入快照门禁；历史FINAL需重新QC和独立复审，不能因原status=FINAL直接生成。以下已知问题中的v6未复审事实仍保留。

## 你拿到的是什么
一个可独立运行的“剧本 → 分段导演级提示词”Agent 包。先读 README.md，再读 output/WORKER_GUIDE.md、skill/SKILL.md、skill/SKILL_SUPPLEMENT.md（§M 为用户正式裁决）。

## 你要怎么用
1. `pip install -r requirements.txt && python -m pytest -q`（应 335 passed、8 skipped）。
2. 按 README“对一个新剧本跑完整流程”逐步执行：baseline → init → 01–07 export/写 JSON/import → check-prompt → qc → 08 独立导演 QC → finalize。
3. 你自己就是生成模型：读输入包、写 JSON 与提示词文件，再 import。generator.who 如实写。
4. 不要调用任何视频生成 / 付费接口；不要改剧本、SKILL.md、QC 阈值或词表。认为工具误判 → 写 TOOL_ISSUES.md。

## 必须遵守的用户裁决（所有剧本）
- 单集不强制约 10 分钟。
- 夹娃娃机怪兽变身后固定 20m（状态库 standing_height_m=20、approved）。
- 剧本说“不会飞”的角色，任何形态都不得飞行/悬空移动/推进升空（状态库 can_fly=false + no_fly_names）。

## 已知问题（如实）
- examples/EP03（EP03_A v6）硬 QC 80/80，但**未做新的独立导演 QC**；v5 导演 QC 均分 90.44 不能直接代表 v6。
- v5 导演 QC 留下的 7 个小问题未修：S059 遮挡与远景过远、S021 前景遮挡、S004/S010 无意义越轴说明（v1.5 L5 第二条硬 QC 漏检）、S035 背向临界、S063“画面中央”不准、S016 直视镜头。
- v6 只按 20m 改了怪兽相关几何，抓娃娃怪的部位高度（腿约4m、投币口约7m、玻璃肚子约8–13m、机顶约18–20m）是本轮按 20m 设定的临时部位分布，硬 QC 不建模非人形怪物部位，需人工复核。
- check_no_fly 是“飞行词 + 就近主语”规则，复杂句可能漏判或误判；check_size_registry 只识别“X约Nm / 站高约Nm / 约Nm高的X”几种写法。
- 稳定性：A/B/C 三遍段数 80/84/86、时长 745/922/934 秒，差异约 26%（时长本身已不要求约 10 分钟）；B 有系统性问题未修，C 复审未完成，压力测试未做（见 reports/）。
- LLM API 路径（api-generate）从未用真实 Key 验证。
- examples/EP03/FINAL_PROMPTS.json 的 status=FINAL 是 finalize 沿用 v5 已导入的 08 导演 QC 得到的；08 审的是 v5 文本，**v6 改动的 22 段没有被导演重新审阅**，请把 v6 视为“硬 QC 通过、待导演复审”。
