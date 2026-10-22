# 并发批量与兜底验收（2026-10-21）

## 用户确认的最终策略

1. 即梦 Seedance 2.0 Mini（CLI参数seedance2.0mini）、720P、16:9优先。
2. 即梦明确报错、积分不足或生成失败时，用RunningHub应用2085304953094107137、720P、16:9兜底。
3. 两个通道均明确失败则记录该段为skipped，继续下一段。
4. 即梦初始并发2，遇明确的并发限制降1；RunningHub并发5。
5. 每段秒数来自提示词“总时长N秒”，清单字段仅作原始记录，不覆盖提示词。

## 核实事实与边界

- 官方Dreamina CLI1.4.21对Mini480P返回gen_status=fail、空submit_id，fail_reason为video_resolution 480p requires model_version seedance2.5。没有创建生成任务；用户随后明确改为Mini720P。
- RunningHub队列接口返回concurrentLimit=5，当前运行0、排队0。证据：RUNNINGHUB_QUEUE_CAPACITY_20261021.json。
- 即梦官方CLI没有公开本账户的并发额度查询。并发2是可调整的初始策略，尚未用付费任务验证同时生成能力；错误触发降1。
- 本轮只进行了只读检查、无任务的参数拒绝验证、离线测试和清单预览，没有启动新的付费批量或重新生成样例。
- 历史两条成功生成分别是即梦默认VIP720P与RunningHub480P，不能冒充本轮Mini720P/RunningHub720P的付费验收结果。

## 实现

- mecha_tools/video_batch.py：两通道独立并发槽覆盖完整任务生命周期；片段级异常隔离；余额/登录错误熔断新提交；明确失败自动兜底；不确定受理结果留待续查；逐段与汇总报告落盘；续跑优先恢复已有兜底任务，防止重复支付主通道。
- mecha_tools/video_channels.py：保留明确拒绝与未知受理结果的区别；处理CLI退出码为0却返回fail的情况；支持按提示词取整段总时长，拒绝内部矛盾、非整数与不支持的范围，不按CUT时间窗求和。
- video_generate.py batch：默认预览；加--execute才产生付费提交。支持并发与等待参数覆盖。
- config/video_channels.json：持久保存Mini720P→RunningHub720P、16:9相关通道参数、2/5并发、20秒轮询、1800秒单段等待预算、连续查询错误3次后留待续查。
- BATCH_REPORT.json：success/skipped/deferred数量、逐段尝试与错误、有效并发。单段错误不会使整个队列退出。
- 可能已受理的超时、反复查询或下载错误不会另交平台重复付费；该段标deferred并释放槽位继续后续。已有submit_id仅续查。

## 验证

- 全量回归：376 passed、8 skipped（包未附原始run）、1个既有Starlette弃用警告，23.49秒。
- 最新定向用例：41 passed，覆盖正常主通道并发2、余额不足后RunningHub真实线程上限5、双失败跳段、下一段继续、未知提交不重复支付、续跑已有兜底任务、生成终态失败兜底、查询错误留待续查、并发限制降1、时长冲突跳段、提示词总时长覆盖清单等。
- 线程测试使用离线模拟服务，不产生费用。两通道使用中文路径的batch dry-run成功，保存BATCH_DRY_RUN_20261021.json；示例任务参数均按提示词5秒，Mini720P及RunningHub720P选择正确。

运行方式见docs/VIDEO_CHANNELS.md；没有收到整集生产清单，当前仅完成调度与策略配置。
