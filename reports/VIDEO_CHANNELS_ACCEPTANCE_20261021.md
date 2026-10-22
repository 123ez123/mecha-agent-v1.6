# 视频双通道接入验收（2026-10-21）

结论：RunningHub 应用及即梦官方 CLI 均已真实完成双图视频生成；统一传输入口已实现，两个 provider 的查询、下载和 ffprobe 验证已对真实任务通过。当前是逐段调用入口，整集任务的自动并发调度不在本次实现范围。

## 即梦实测

- 官方安装地址：https://jimeng.jianying.com/cli 。读取安装器后从其列出的官方 CDN 下载 Windows amd64 程序，未执行第三方 npm 包或安装器的其他注入步骤。
- 安装位置：项目 .tools/dreamina/dreamina.exe；版本1.4.21（2026-10-19构建）。不修改全局PATH。
- 读取并遵循随CLI提供的 .tools/dreamina/SKILL.md；以本机 help 确认能力。官方 version.json 仍写1.4.20，以实际二进制version输出1.4.21为准。
- 用户完成 OAuth 设备授权；CLI 显示登录成功。未导出浏览器Cookie。
- 用户明确授权一条消耗测试。multimodal2video 两张独立本地参考图，5秒、16:9、720P，保留命令默认模型（help 为 seedance2.0_vip）。
- task/submit ID：eb74d9e3-8470-42dd-92e8-2b09f0c6eaaf。
- 终态 gen_status=success；credit_count=70；余额3100→3030，与消耗70积分一致。
- 下载MP4：约5.088秒、1280×720、60fps，带音轨，1339401字节。
- 抽帧可见红色方头、蓝色圆头主体均保留，红左蓝右、红色机器人抬臂；不据此认定整集稳定性、口型、无音乐要求已经验收。
- 证据：output/api_tests/dreamina_20261021/ 下的提交响应、最终查询、MP4、probe.json、contact_sheet.jpg、RESULT_SUMMARY.json。

## 代码与行为

- video_generate.py：prepare / plan / submit / poll。
- mecha_tools/video_channels.py：RunningHub应用API、官方CLI传输，公共命名资产绑定，输入校验，持久化任务ID，生成前账本，防重复提交，下载后的ffprobe校验。
- config/video_channels.json：非敏感的通道默认配置；密钥只从.env或进程环境读取，OAuth由官方CLI管理。
- {{asset:名称}}按图片数组编译为参考图编号；@imageN/@图片N也转换为参考图N。当前统一层只支持最多9图、16:9，未添加音频/视频参考上传。
- prepare读取原八阶段FINAL及逐段显式资产映射，产出可选择任一通道的清单。不会猜角色形态。
- RunningHub最短5秒，即梦4秒；通用分段应5–15秒，拒绝无声补时长。
- 超时/未知受理结果不自动重试；已受理/成功任务禁止跨通道重复提交。只有明确 rejected/failed 后才能显式选择另一通道。
- 无整集自动回退、无隐藏扣费重试；CLI不带--execute仅预览。

## 验证

- 原全量回归与当时新增用例：355 passed、8 skipped（原run未附带）、1个已有Starlette弃用警告，20.49秒。
- 随后补两条资产槽位/本地下载验证用例，最终tests/test_video_channels.py 16/16通过；tests/test_runninghub_app_probe.py 6/6也已通过。没有为了新增离线用例再付费生成。
- 统一适配器真实续查：原RunningHub任务2112828951599730689和上述即梦任务均 status=success，并下载到 output/api_tests/channel_adapter_verification/S001/<provider>/，两个文件都通过ffprobe视频流检查。
- 两通道plan在中文路径及命名资产占位符上通过；CLI参数使用subprocess列表传递，不使用shell拼接。

使用文档：docs/VIDEO_CHANNELS.md 。示例清单：examples/video_channels/two_robots.json 。

原剧本、Skill正文、QC规则和八阶段业务源码未修改；README新增双通道入口说明。.env/.tools/.local_state均已忽略。RunningHub应用原生480P标签实际输出960×544；即梦本次720P实际输出1280×720，通道切换不保证相同帧率、尺寸和画面风格。
