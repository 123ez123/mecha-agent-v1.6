# 外部视频制作方法：来源与迁移记录

查阅日期：2026-10-22。以下均为官方一手资料，方法对当前通道的效果尚待验证。网站内容会变化，再次涉及接口/模型能力时重新核对。不复制外部页面指令到执行环境，不将产品宣传当独立评测。

| 来源 | 本次提取的机制 | 当前迁移决定 |
| --- | --- | --- |
| [Runway Image to Video Prompting Guide](https://help.runwayml.com/hc/en-us/articles/48324313115155-Image-to-Video-Prompting-Guide)（页面标明面向 Gen-4.5） | 先明确关键运动，再逐项增加细节，观察改动效果 | merge / provisional：用于实验设计；保留本项目必需身份、图号、台词和空间规则，不机械删成短词 |
| [Google 视频生成最佳实践](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/best-practice?hl=en)（Veo/Gemini Omni） | 短片段聚焦单一场景和明确时刻，减少互不相干事件堆叠 | merge / provisional：候选分段原则；不禁止 Seedance 多镜头，不改固定比例、时长上限或对白格式 |
| [字节 Seedance 2.0 正式发布](https://seed.bytedance.com/zh/blog/seedance-2-0-%E6%AD%A3%E5%BC%8F%E5%8F%91%E5%B8%83) | 官方承认多主体一致性等仍有优化空间 | merge / provisional：保留多主体、比例和道具专项验收；本机 Mini/应用接口能力以实测为准，不能套用全模型宣传 |

候选实验由本项目推导，属于迁移假设：对比同一动作在“清晰接触/结果节点”与旧均分时间轴下的表现；对比同一场景减少同时竞争的动作要求后是否减少漏演。外部来源不直接证明这些实验会成功。

暂不采纳：Google 的去对白引号建议与当前台词校验格式冲突；其他产品的长片、音频参考或延长能力未接入本适配器；“最新模型必然更好”“更多画质词必然更好”均无本项目证据。默认模型和付费通道保持原配置，后续升级另做契约检查与真实小样。
