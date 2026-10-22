# 视频生成双通道

2026-10-21：已真实验证 RunningHub 指定应用及即梦官方 Dreamina CLI 的双图视频生成、结果查询和下载。现已加入并发批量、即梦优先与自动兜底。统一入口为 `video_generate.py`，不替换旧 `cli.py`，不改八阶段 QC 规则。

## 当前批量默认（用户已确认）

- 优先：即梦 `seedance2.0mini`、720P、16:9。
- 兜底：RunningHub 应用 2085304953094107137、720P、16:9。
- RunningHub 并发5，已通过此 Key 的队列查询确认 concurrentLimit=5。
- 即梦初始并发2，官方CLI没有暴露账户并发额度，尚未进行付费并发压力测试；遇到明确的并发限制会自动降到1。可通过 `--jimeng-workers` 调整。
- 单段时长以提示词“总时长N秒”为准（简短提示可用“N秒”开头）；清单秒数不同会记录 manifest_seconds 并以提示词覆盖。段内CUT/台词窗口不当作总时长。提示词缺少总时长、内部时长矛盾或非整数时记错跳过。
- 当前官方CLI实测拒绝 Mini+480P（返回 fail、空submit_id，无生成任务）。按用户后续确认改为Mini720P，不擅自换成Seedance2.5。
- EP11生产已真实完成77段：即梦Seedance2.0 Mini720P 52段、RunningHub720P 25段；额度不足时自动切换已在本次运行中触发。画面质量与节奏问题见 `output/runs/EP11_PRODUCTION_V1/media_review/EP11_REVIEW_SUMMARY.md` 和 `reports/EP11_PACING_DIAGNOSIS_20261022.md`，接口成功不代表艺术质量通过。

批量预览（不扣费）：

```powershell
.\.venv\Scripts\python.exe video_generate.py batch --manifest output/runs/你的RUN/video_manifest.json
```

正式批量生成（会扣两个平台对应积分）：

```powershell
.\.venv\Scripts\python.exe video_generate.py batch --manifest output/runs/你的RUN/video_manifest.json --state-dir output/runs/你的RUN/video_tasks --execute
```

默认即梦2路、RunningHub5路，各自的并发槽覆盖“提交→等待→下载”，不会无限提交平台任务。状态写入 `BATCH_REPORT.json`，含逐段成功、跳过或待续查及原因；一段失败不会抛出异常终止其余段。任务按完成进度输出事件。

即梦明确提交拒绝、余额不足或生成终态失败后进入RunningHub。余额不足/登录失效会在本轮停用该通道的新提交，已有任务仍可续查。两个通道明确失败则该段标 skipped，继续后续。提交超时等不确定结果、下载/查询连续错误或等待超时则标 deferred，也继续后续；保存原任务ID，避免把可能已扣费的任务重复交给另一通道。默认最多等待单任务1800秒、连续查询错误3次后留待续查。

重复运行同一命令可恢复已受理任务并复用已完成视频，不重新付费提交；已明确失败的旧尝试不自动重付费。需要有意重做时使用新版本任务ID/独立账本。账本中多个活跃通道、输入变更或上次提交结果不确定时，保留证据待核对。`batch.lock` 防止同一账本运行两份调度；崩溃遗留锁时，先确认原进程已退出和原任务状态再清理。

## 通道与凭据

| 参数 | 通道 | 本次测试 |
|---|---|---|
| `runninghub` | 应用 2085304953094107137，MiniMax H3 | 5秒双图，44 RH币，实际960×544/24fps |
| `jimeng` | 即梦官方 Dreamina CLI 1.4.21 | 5秒双图，70即梦积分，实际1280×720/60fps |

两种积分不是同一种货币，不能直接按数值比较价格；以上是各一条测试，不保证其他参数同价或同速度。

- RunningHub：项目 `.env` 中配置 `RUNNINGHUB_API_KEY`，或使用同名环境变量。不得将 Key 放进清单。
- 即梦：已安装项目内 `.tools/dreamina/dreamina.exe`，登录由官方 CLI 在用户目录管理，本项目不复制浏览器 Cookie。
- 配置文件：`config/video_channels.json`。当前两通道均为720P；即梦显式指定 `seedance2.0mini`，配置中同时保存并发与兜底策略。
- 可重装：在项目根目录执行 `.\scripts\install_dreamina.ps1`。该脚本只下载官网安装器所列官方文件到项目目录；无需修改全局 PATH。也可以直接运行官方提供的安装方式，随后调整配置的 executable。
- 登录失效时先执行 `.\.tools\dreamina\dreamina.exe login`，按官方页面完成设备授权；余额查询为 `.\.tools\dreamina\dreamina.exe user_credit`。
- `.env`、`.tools/`、`.local_state/` 已加入忽略规则。不要共享 `.local_state/` 或用户目录的 OAuth 凭据。

## 一份清单，选择一个通道

示例清单：`examples/video_channels/two_robots.json`。这个文件使用本机冒烟测试生成的两张机器人图片；复制到另一台机器时需同时带上图片或替换路径。

```json
{
  "version": 1,
  "jobs": [{
    "id": "S001",
    "seconds": 5,
    "ratio": "16:9",
    "prompt": "{{asset:阿呜}}在左侧挥手，{{asset:迷你炎狮}}在右侧转头。",
    "images": [
      {"name": "阿呜", "path": "assets/awu.png"},
      {"name": "迷你炎狮", "path": "assets/lion_mini.png"}
    ]
  }]
}
```

图片路径相对于清单文件。图片数组顺序决定图1、图2的顺序；`{{asset:资产名}}` 自动编译为对应的“参考图N（资产名）”。也接受 `@image1` / `@图片1`，但会转换为本次两通道均实测过的自然语言“参考图1”，不是模拟网页中的素材标签。不存在的名称、越界编号、缺图、重复资产名会在提交前报错。

**即梦网页端没有显示 `@` 的原因**：本适配器调用官方 CLI 的 `multimodal2video`，按图片数组顺序为每张资产单独传一个 `--image <文件>`；提示词只保留与之对应的“参考图N（资产名）”。网页编辑器的 `@` 素材标签不是这条 CLI 请求的必要文本格式。EP11 的 59 份即梦提交记录中，`--image` 路径顺序与绑定表一致；全 77 段清单的 2–8 张图都在提示词中有对应编号和名字。这证明本地请求确实绑定并传图，仍不能单靠提交记录证明模型准确利用了每张图，画面要逐段审。

目前公共适配层支持文生视频、最多9张图片、16:9；未接入音频或视频素材上传。即梦原生 CLI 能力更广，不能据此认为公共适配器也支持全部能力。

先预览，**没有任何生成消耗**：

```powershell
.\.venv\Scripts\python.exe video_generate.py plan --manifest examples/video_channels/two_robots.json --segment S001 --provider jimeng
.\.venv\Scripts\python.exe video_generate.py plan --manifest examples/video_channels/two_robots.json --segment S001 --provider runninghub
```

明确执行单段（会消耗所选平台积分）：

```powershell
.\.venv\Scripts\python.exe video_generate.py submit --manifest examples/video_channels/two_robots.json --segment S001 --provider jimeng --execute
```

`submit` 不带 `--execute` 也只预览。使用 `--provider runninghub` 选择另一通道。不要为同一段在两通道同时付费生成，除非另建独立测试任务并明确希望比较。

默认账本位于清单同目录 `video_tasks/`，可以用 `--state-dir` 指定到对应 run 目录。提交成功会保留任务ID；后续只查询下载：

```powershell
.\.venv\Scripts\python.exe video_generate.py poll --state-dir examples/video_channels/video_tasks --segment S001 --provider jimeng
```

查询直到 `status=success`，同时本地 MP4 通过 ffprobe 视频流检查，才认定成功。平台返回失败、登录失效或还在生成都会明确保留状态。单段可用上面的命令；整集用 `batch` 调度。

## 从八阶段终稿建立清单

先按原流程得到 FINAL。另提供明确的逐段资产映射，例如 `assets.json`：

```json
{
  "S001": [{"name": "阿呜", "path": "assets/awu.png"}],
  "S002": []
}
```

`[]` 表示该段有意使用纯文本。每段都必须显式列出；程序不会从文件名猜角色和形态。资产路径相对于这个映射文件。

```powershell
.\.venv\Scripts\python.exe video_generate.py prepare --final output/runs/你的RUN/final/FINAL_PROMPTS.json --assets assets.json --out output/runs/你的RUN/video_manifest.json
```

再对清单执行 plan / submit / poll。旧导演审核沿用问题已修复：硬QC与导演QC均绑定实际提示词、阶段数据、状态库及材料快照；任何相关改动需要重新校验/审阅。历史FINAL没有新快照时不能直接prepare，需重新QC、独立审阅并finalize。prepare也会核对终稿文本哈希；资产文件在清单建立后变化会被拦截。

付费批量前先做只读绑定核查，核对每段的资产名、图片槽位、文件哈希与提示词引用；完全不提交任务：

```powershell
.\.venv\Scripts\python.exe video_generate.py audit --manifest output/runs/你的RUN/video_manifest.json --out output/runs/你的RUN/ASSET_BINDING_AUDIT.json
```

上传图没有在提示词中引用，或者“参考图N（资产名）”明显指向另一张已绑定资产，会报错；只写编号、没有写名称会提醒人工核对。独立片段里的声音没有音频参考输入，应在生成提示词审核前建立角色声线表并逐段写入【声音】区块；文字声线是提示要求，不能当成跨片段声纹锁定能力。EP11 的示例声线表在 `episodes/EP11/config/voice_profiles.json`，原 FINAL 仍保持原貌，新声线稿必须重新审核才能用于新清单。

## 自动剪辑与交付

`batch --execute` 完成后默认接着本地拼接，可用 `--no-stitch` 只生成视频；`--out-dir` 指定成片目录，默认账本上级的 assembled/。

也可以独立执行：

```powershell
.\.venv\Scripts\python.exe video_generate.py stitch --manifest output/runs/你的RUN/video_manifest.json --state-dir output/runs/你的RUN/video_tasks --out-dir output/runs/你的RUN/assembled --execute
```

不带--execute只预览可用/缺失片段，不编码、不生成付费任务。

- 按片段编号排序，选择批量报告中成功的通道输出；多通道都有成功结果却没有明确选择时标记歧义，避免随意拼错版本。
- 统一为1280×720、24fps、AAC双声道48kHz；保留原音轨，没有音轨的片段补静音，不加BGM或过渡特效。保留已生成视频的实际长度，在报告中对照提示词目标秒数，不为凑时长压缩对白。
- 全段齐备输出 episode_assembled_draft.mp4（技术拼接初稿，仍需内容审片）。有缺段输出 episode_INCOMPLETE_PREVIEW.mp4，持续显示醒目的缺段预览标记，并按能解析的提示词时长插入对应占位卡；未知时长只记缺段，不编造秒数。全部缺失只出NO_VIDEO报告，不伪造整集视频。
- 输出 ASSEMBLY_REPORT.json，记录来源通道、实际时长、目标时长和缺失原因。旧成片保留，新一次使用版本文件名。
- 本地拼接失败会记为ASSEMBLY_ERROR，已有视频与生成账本保留，可以单独重跑stitch，不再次付费生成。

## 续跑和切换规则

- 网络超时不等于失败：任务标为 unknown，保留提交前账本，不自动再付费、不自动切换平台。
- 同一段有提交中、未知、已受理或成功任务时，重复提交与跨通道提交均被阻止，应先续查。
- 原通道明确 rejected / failed 后，单段命令允许另选 provider；批量命令按“即梦→RunningHub”自动兜底。RunningHub 无法确定是否终态的查询错误仍记为 unknown。
- 同一通道尝试记录不可覆盖。返修或有意重新生成时建立新版本任务ID/新账本，保留历史，不删除原账本来绕过重复提交保护。
- RunningHub 5–15秒，即梦适配器4–15秒；想两个通道通用，应在分段时采用5–15秒。不会偷偷补时长或删对白。
- 字段映射只绑定资产身份和上传顺序，不保证镜头美学、角色跨段稳定或口型准确。仍需逐段审核成片。

## 实测证据

- RunningHub 原任务：2112828951599730689。
- 即梦原任务：eb74d9e3-8470-42dd-92e8-2b09f0c6eaaf。
- 两通道统一适配器均已复用上述已有任务进行续查、下载和 ffprobe 验证，未为验适配器再次创建付费任务。
- 证据目录：`output/api_tests/runninghub_h3_20261021/`、`output/api_tests/dreamina_20261021/`、`output/api_tests/channel_adapter_verification/`。

官方 CLI 安装入口：https://jimeng.jianying.com/cli 。具体命令组合以本机 `dreamina <子命令> -h` 为准。
