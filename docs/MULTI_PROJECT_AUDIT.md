# 多项目适配审查（2026-10-22）

## 结论与证据

修改前，阶段化流程不能安全地“只换剧本与资产”用于另一题材。以下均由代码直接证实：

| 观察点 | 原代码证据 | 对新题材的实际影响 | 本次处理 |
| --- | --- | --- | --- |
| 状态库继承 | `mecha_tools/pipeline.py` 的 `build_baseline` 默认 `output/baseline/CHARACTER_STATES.json` | 新项目自动继承旧角色/尺寸 | 新项目必须带 `--project`，从本项目 `states_seed` 或本项目上集状态库继承；校验 `_meta.project` |
| 基准路径 | `base_dir` 只按剧集号命名 | 两项目同为 EP01 会覆盖/混用 | 新项目放在 `output/projects/<project_id>/baseline_<episode>/`；旧路径不变 |
| 世界观与提示词 Skill | `WORLD`、`SKILL`、`SUPPLEMENT` 原为固定文件，`export_packet` 无条件装入 | 输入包带入凯兽世界观与机甲创作规则 | 新项目使用配置指定的世界、通用 Skill、补充规则；原三份文件未改 |
| 阶段角色 | `mecha_tools/stages.py` 的 `COMMON_SYS` 写死《KS2》/3D 机甲；03/07 等任务有旧题材词 | 模型从任务指令继承旧定位 | 仅新项目按通用 system/task 发包；旧项目继续原文 |
| 导演 QC | 08 的评分键 `人物机甲比例一致性` | 新题材评分名不合语义 | 新项目改为 `角色与场景比例一致性`，仍为原来 10 项、相同 JSON 结构；旧项目键不变 |
| 硬 QC 与解析 | `hard_qc.py` 的阿呜别名、夹娃娃机怪兽 20m、3D 风格提醒；`script_parser.py` 旧角色名单；`spatial_qc.py` 旧角色别名 | 会误判新角色、错误拒绝尺寸或提示风格 | 新项目只使用本项目状态库/说话者，关闭旧项目特例；格式、对白、时长、空间等通用规则保留 |
| 视频批处理 | `video_generate.py prepare` 从终稿和逐段资产映射建任务；`video_batch.py` 按 provider 配置运行 | 代码未发现角色/世界观固定映射 | 不修改视频通道；新项目仍需显式提供每段资产映射并先完成终稿审查 |

原始 `agent_core.py`、`cli.py`、`webapp.py` 及 `scripts/revise_voice_prompts.py` 有旧项目定值，是历史/专项入口。本次没有改写它们。**新项目的受支持入口是 `run_pipeline.py --project`，视频阶段使用 `video_generate.py`。** 如果后续需要把旧 V1.1 CLI 也改成通用入口，应另行审查其调用链和回归影响。

## 新项目接入

1. 复制 `projects/_template/` 为 `projects/<你的项目ID>/`，填写唯一 `project_id`、名称、观众、视觉风格和 `world.md`。在 `states_seed.json` 登记本项目角色/形态、别名、尺寸；`_meta.project` 必须等于 `project_id`。模板的空状态库只用于启动，真实剧集应在分段前登记出场角色。需要更细致的题材表演/摄影规则时，可在本项目目录内另写 Skill 并修改 `project.json` 的 `skill` 路径；程序会验证其输出区块结构与原版一致。
2. 在本项目目录内放剧本，沿用现有剧本解析格式（`场1`、`时：`、`景：`、`人：`、`角色：台词`）。对新项目提供本项目的角色状态和必要的 `--manual` 复核，不借用旧项目的 `episodes/<EP>/config/baseline_manual.json`。
3. 运行：

   ```powershell
   .\.venv\Scripts\python.exe run_pipeline.py baseline --project projects/my_project/project.json --episode EP01 --script projects/my_project/EP01.txt
   .\.venv\Scripts\python.exe run_pipeline.py init --project projects/my_project/project.json --run my_project_EP01_A --episode EP01 --scope full
   .\.venv\Scripts\python.exe run_pipeline.py export --run my_project_EP01_A --stage 01
   ```

   后续 02–08、`qc`、`finalize` 的命令和输出 JSON 结构沿用旧流程（08 的比例评分键换成新项目通用名称）。给模型的是导出包中的本项目 Skill/补充规则；不要再额外加载旧项目的 `skill/SKILL.md` 或 `skill/SKILL_SUPPLEMENT.md`。输出视频提示词的区块顺序、可选项、摄影机第 7 位、15 秒上限及无 BGM 硬锁与旧流程一致。
4. 下一集若需沿用本项目上集状态，用 `baseline --states-from output/projects/<项目ID>/baseline_EP01/CHARACTER_STATES.json`。跨项目状态库会被拒绝。项目配置/世界/Skill 改动后须新建 baseline 和 run；旧 run 的发包会阻断，防止混用。

## 验证范围

自动化回归包含两个不同世界同为 EP02 时的基准/输入包隔离、旧角色词不进入新输入包、提示词区块结构相同、跨项目状态拒绝、世界材料变化阻断以及旧 20m 特例只在旧项目生效。旧流程全套测试仍执行。尚未给真实新题材剧本/资产进行 01–08 生成或视频实跑，因此目前证明的是接口与规则隔离，不等于证明新题材的美学质量或模型表现。

本次本地验证：`.venv\Scripts\python.exe -m pytest -q` 为 **406 passed、8 skipped**；`git diff --check` 通过。`skill/SKILL.md`、`skill/SKILL_SUPPLEMENT.md` 和 `sources/世界观设定.docx` 均无改动。工作区里原本已有视频第三通道的未提交修改，本次保留，未撤销。
