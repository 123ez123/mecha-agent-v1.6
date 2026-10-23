# 新项目工作者入口

每一阶段先读 `output/runs/<run_id>/packets/<stage>.packet.json` 的全部 `materials`、`system_prompt`、`task`、`output_schema` 和上游输出。以该包中的项目世界观、剧本、Skill、补充规则、角色状态库为唯一设定来源。不要加载根目录 `output/decisions/GEN_PROMPT_TEMPLATE.txt`、`QC_PROMPT_TEMPLATE.txt`、`output/WORKER_GUIDE.md`、`sources/世界观设定.docx` 或旧项目 Skill；这些文件属于旧题材。

阶段 01–07 按原 `export → 写输出 JSON → import` 工作；07 的逐段提示词使用包中的固定区块顺序。08 由独立工作者读最终提示词和本项目材料后评分；评分键以当前 08 包的 `output_schema` 为准。完成硬 QC 和 08 后 `finalize`，视频批量生成再用 `video_generate.py prepare` 接终稿与逐段资产映射。
