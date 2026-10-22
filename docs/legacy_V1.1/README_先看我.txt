机甲动画单集 Agent V1（可运行的工程，非演示截图）
================================================

一、已经内置的资料
- sources/世界观设定.docx：你上传的世界观、角色关系、叙事设定
- skill/SKILL.md：你上传的完整机甲 3D 动画提示词 Skill，未删减
- episodes/EP01/：单集项目

二、最快使用方法（Windows）
1. 解压此 ZIP 到你电脑一个本地文件夹，路径尽量别太深。
2. 单集剧本放 episodes/EP01/script/（删除“将单集剧本放在这里.txt”）。
3. 人物各状态、场景、道具参考图放 episodes/EP01/assets/，可放子文件夹。
4. 找到 episodes/EP01/config/state_locks.json，填写每一种真正出镜的形态真实身高或确认的相对比例、参考图路径和 approved:true。缺失则阻止批量执行。
5. 双击 启动控制台.bat；浏览器打开 http://127.0.0.1:8790 。
6. 如果没有独立 LLM API，可让 Codex 打开项目文件夹，自动阅读 AGENTS.md 按步骤操作，它可用 Codex 自己的模型生成分析与提示词，再运行本工程的验收脚本。

三、第一版审批流程
扫描 -> 分析/分段 -> 用户批准 -> 检查资产/比例 -> 用户批准 -> 批量提示词 -> 用户批准 -> 用户单独确认预算 -> RunningHub Mini API -> 本地拼接。

四、限制（请看清）
- 本工程已实现可执行的审批与规则校验，但没有你下一集的实际剧本、尺寸资产，当前停在等待剧本状态。
- 未配置 LLM API 时，本地控制台不能自己生成“有导演判断力”的剧本分析或提示词；可以让 Codex 根据 AGENTS.md 用它自己的模型生成并导入。
- RunningHub 的文生视频、多模态视频、上传与任务查询按照 2026-10-19 官方文档实现，但未提供真实 API Key，真实调用尚未验证。
- 参考图上传链接可能一天过期，所以调用时才上传；暂不实现参考视频音频自动上传、首尾帧继承或本地视频结果的人工视觉评分。
- 这是本地 V1，不是云端长期开机的服务。视频任务可记录 taskId，但运行中请不要关闭控制台；重启后可恢复已有 taskId 的轮询。
- 账单额度以及运行中可能扣费的异常，由用户对照 RunningHub 控制台核实；预算上限是事前估算检查，不是第三方账户的硬支出封顶。
- 720p 是 Mini 的原生档位；最终合成按 24fps 重采样，不声称原生视频是 24fps。

五、命令行（Codex 推荐）
python -m pip install -r requirements.txt
python cli.py inspect
python cli.py export-analysis
python cli.py import-plan episodes/EP01/runtime/plan_proposal.json
python cli.py approve plan
python cli.py audit
python cli.py approve assets
python cli.py generate-prompts  （此项需要独立 LLM API）
或者 Codex 写 output/prompts/001.txt 等，再运行 python cli.py sync-prompts
python cli.py validate-prompts
python cli.py approve prompts
python cli.py estimate
python cli.py approve video
python cli.py run-video --execute --budget <你批准的金额> --workers 3
python cli.py stitch

六、服务端环境变量
复制 .env.example 为 .env；填 LLM_API_KEY、LLM_MODEL 等和 RUNNINGHUB_API_KEY；勿上传到 Github。
（也可以使用环境变量；Codex 会员通常不含 OpenAI API 额度）

七、官方 RunningHub 文档
https://rhtv.runninghub.cn/runninghub-api-doc-cn/api-494858285
https://pre.runninghub.ai/runninghub-api-doc-en/api-494859279
https://www.runninghub.cn/runninghub-api-doc-cn/api-425767306
https://rhtv.runninghub.cn/runninghub-api-doc-cn/api-425749007

八、测试
pytest -q
注意：mock 单元测试通过不能代表真实 Seedance 视频已生成。

【V1.1】已替换为 Seedance 机甲 Skill V2：独立剧组视角、逐镜时码/相机角度和高度、主角形态/比例状态、对白预算、自校验。运行 `python prompt_qc.py 路径/001.txt` 可静态质检。自动生成时最多两轮 AI 返修。旧版简短提示词将不再通过。
