# ARC-AGI-3 当前讨论结论与未决问题

保存时间：

- UTC：`2026-10-21T19:21:41Z`
- UTC+8：`2026-10-22T03:21:41+08:00`

本文件是当前讨论状态的持久化快照。内容来自本地实验、用户共识、公开
discussion、公开 GitHub artifact 和 Kaggle dataset metadata。它不是线上
Kernel 状态快照；保存时没有查询 v7，也没有提交。

## 一、总体共识

- 目标是具备银牌竞争力，而不是复制公开 notebook 的单个高分。
- 公开方案作为能力底座，私有增量应来自微调、context/memory、调度、推理和
  后处理等可验证机制。
- 私有不等于有效。没有同游戏、同配置、同预算对照的改进，不视为证据。
- 本机是主要开发、微调、推理和评测环境；Kaggle 线上算力只用于提交前的最小
  dev 验证。
- 训练任务必须串行。允许在已有预训练 checkpoint 上微调，不从随机初始化开始
  训练基础模型。
- 线上运行和 v7 由用户接手；不轮询、不擅自查询、不提交。

## 二、已经明确的技术事实

### 2.1 RHAE 口径

官方评分中，每关分数为：

```text
level_score = min(115, (median_human_actions / agent_actions)^2 * 100)
```

未完成关卡得 0。最终分数按关卡序号加权，并受完成关卡权重上限约束。

官方说明已将人类基线从“第二好人类”更新为“每关中位人类”，单关上限为
115。`human_actions` 可以作为评分基准，但不应默认暴露给 agent；公开讨论中
关于运行期是否能读取该字段的问题没有得到权威回答。

直接推论：

- 完成更深的关卡通常比优化早期关卡的最后几个动作更重要。
- 失败关卡消耗的动作不直接扣分，但会消耗全局时间预算。
- 动作效率只在关卡完成后产生价值，并且按平方关系影响该关分数。
- 调度和预算分配必须同时考虑当前关的完成概率、score cap 和剩余全局时间。

### 2.2 本地评测必须隐藏本地特权

公开游戏源码允许：

- `copy.deepcopy(game)` 和状态回退；
- `_get_valid_actions()`，包括具体合法点击坐标；
- 直接读取 `baseline_actions`。

线上隐藏环境不提供这些能力。任何使用它们的本地分数只能视为乐观上界。
评估器必须有 hidden-parity 模式，并分别报告“带特权”和“无特权”结果。

### 2.3 现有本地实验

- v4 的 batch shortening 在 `wa30` 失效：全部 188 个 level-2 动作都是
  batch size 1，没有可截短的批次。
- v5 一次 re-grounding 得到 2/9 层、RHAE 4.26，但 v6 确认时为 1/9 层、
  RHAE 2.22。
- 因此 v5 的单次提升不能归因于 re-grounding；两种 stagnation 干预当前均
  默认关闭。
- v6 同一 job 中 `ft09` 达到 6/6、RHAE 100，不能作为 `wa30` 干预有效的
  证据。
- 公开 100 条 D-prime 家族轨迹中，动作数区分完成关卡与未完成尾段的 AUC 为
  0.820，而人类动作倍数 AUC 只有 0.531。绝对动作数有一定信号，但不足以上线
  默认启用停滞规则。

### 2.4 公开评测资源

- 本地有 25 个公开游戏的完整环境代码。
- `public_audit_100.json` 有 25 局 × 4 pass，但只有汇总，没有完整动作/事件序列。
- Tufa Duck 公开了 25 局 × 20 pass、共 500 条完整事件、transcripts、prompts
  和 benchmark，总计约 2.78 GiB。
- Tufa example 的 `benchmark.json` 为 16.5 MiB，包含逐 action token、
  wall-clock、关卡和分数；500 份 events 约 1.72 GiB。
- Tufa example 没有明确的 repo-level 数据许可证，只适合本地研究引用，许可
  澄清前不应再分发。
- 官方公开了 342 条 25 个公开游戏的人类 replay；这比 25 局单 replay 的
  scraped GT dataset 更权威。
- 保存时官方人类数据短链接返回过一次 HTTP 429，未重试。
- 官方 `arc-agi-3-benchmarking` 为 MIT；官方 Kaggle Starter 提供本地
  `play-local` 和打包路径。
- 当前 Qwen3.8 家族有一个 Apache-2.0、25 局 × 1 pass 的公开 run artifact，
  含 benchmark、transcripts、prompts、scheduler events 和 serving logs。
  它的 benchmark 均分约 6.888，只能用于 schema/行为分析，不能做稳定 A/B。

### 2.5 重复次数与方差

- 公开 D-prime 100 条轨迹中，局内分数标准差中位数为 11.39，而四个 pass
  的整体均值只相差约 1.87。
- Tufa 25 × 20 数据的 pass-level resampling 显示，对完整 20-pass 游戏均值的
  排名相关性：4 pass 约 0.880，8 pass 约 0.921，20-pass resample 约 0.957。
- 这些是同一 job 内的重采样，低估了跨 job 方差。
- 当前协议：4 pass 只做粗筛；8 pass 是严肃 finalist 的最低要求；接近噪声线
  时使用 16–20 pass。
- 固定 game holdout 不能看到结果后重抽。17 局 tune、8 局 holdout 是可借鉴的
  公开设计。
- 每次必须同时报告：RHAE 均值、coverage、总完成层数、非零局数、token、
  action、wall-clock、方差和尾部回归。
- wall-clock 截断的 run 是无效配对结果，不能静默当普通完成样本平均。

### 2.6 当前高分方案的证据

- D-prime 的单次 `31.54` 不能视为稳定提升。复制家族公开统计约为：
  mean 25.77、SD 3.93、median 26.19。
- 同一 Franzen 版本重跑曾从 27.80 降到 21.01。
- rellik13 自述：25 局练习 37 分对应 LB 9.98；练习 32 分对应 LB 13.40。
  这是单次自述，但说明公开练习与 LB 可能严重不同向。
- Daniel Franzen 的 write-up 报告调度衰减使用 725 个 level attempts 校准：
  557 个完成、168 个未完成。优先级来自真实关卡风险，不应凭阈值猜测。
- 高分 write-up 普遍显示 context/history retention、prefix cache、显存分配
  和调度是重要杠杆。增加 prompt 文本可能挤掉当前局历史，导致降分。
- `UNDO` 命名、动画帧、对象级 diff、HUD 识别和持久 Python helper 是有潜力
  的通用改进，但必须做单变量对照。

### 2.7 微调的当前证据

- 可以从已有 checkpoint 做 SFT、LoRA/QLoRA、adapter、TTT 等微调，但训练必须
  串行。
- 公开 `arc3-sft-trajectories` 只有 22 条对话、12 个匿名游戏，其中 20 条只
  完成 1 层、2 条完成 2 层，不足以单独训练通用 solver。
- 公开 LoRA adapter 约 339 MB，基于 Qwen3.6-27B 多模态架构，不能直接视为
  Qwen3.8-Flash-Next 的收益证明。
- 有公开自述称 Qwen3.8-Flash-Next 的 MoE SFT/RL 不稳定，而 Qwen3.8-27B
  更易训练；这是单一用户报告。
- rellik13 的小型 Qwen3.8-27B LoRA 试验得分较差；另一个公开 fine-tune
  没有每 token 优势且解码更慢。
- 结论：微调仍是潜在私有优势，但必须先验证训练栈、merge/serve、game-disjoint
  泛化和相对 token 效率。

## 三、当前工作判断

1. 不能把公开 25 局均分当作 hidden LB 的可靠预测。
2. 不能继续主要依赖提示词和简单停滞规则；证据显示收益有限且容易挤占 history。
3. 最有价值的方向是：
   - 精确 RHAE 和 hidden-parity evaluator；
   - event-level scheduler/预算仿真；
   - context、history、prefix-cache 和长局记忆；
   - 通用 HUD、计数器、状态循环和无效动作识别；
   - 在 game-disjoint 条件下的小型稠密模型 SFT pilot。
4. 线上只验证本地无法回答的精确运行时问题；不能用于小差异 A/B。

## 四、仍然存在的疑问

1. 本地 evaluator 尚未统一实现，也尚未证明其排序与 remote/hidden 同向。
2. v7 已完成逐局分析，但没有真正触发 context-trim handover，且实际环境键
   启用了两个本应关闭的 stagnation guard；详见 `DEV_RUN_v7.md`。
3. 本地可运行模型对 Qwen3.8-Flash-Next 的结论能迁移多少，尚未校准。
4. Flash-Next 能否稳定进行 LoRA/SFT，以及最合适的本地稠密模型是什么。
5. 微调数据如何组合官方人类 replay、Tufa 成功轨迹和私有日志，才能避免
   game-specific memorization。
6. 调度器的最优目标函数和风险曲线是否能在 25 局上稳定预测 hidden。
7. context/memory 改动能否在完整 96 GiB runtime 上重现公开 write-up 的收益。
8. 哪种早期 progress/HUD 信号真正能降低失败尾段，而不误杀正常动画和计时器。
9. 银牌对应的目标分数和当前排名门槛，需要由用户持续观察。
10. 官方 342-replay 数据的实际下载、schema 和训练许可边界尚需落地。
11. 当前 skill shell 没有 Kaggle token，最新 Kernel/writeup API 和 discussion
    刷新仍存在访问限制。

## 五、下一步顺序

1. 锁定官方 RHAE 口径和 `arc-agi` 版本。
2. 定义统一 `TrajectoryRecord`，接入 benchmark、events、transcripts。
3. 先缓存 Tufa `benchmark.json` 和分层事件子集，不先拉完整 2.78 GiB。
4. 接入官方人类 replay（链接恢复后一次性下载）。
5. 实现固定 17/8 game split、paired bootstrap、coverage 和 hidden-parity。
6. 构建 scheduler/HUD/停止策略事件模拟器。
7. 用模拟器筛选候选，再做最小远端 release check。
8. 并行度不用于训练；微调实验必须串行且先跑稠密模型 pilot。

## 六、关联文档

- `research/LOCAL_EVALUATION.md`
- `research/PUBLIC_EVALUATION_RESEARCH.md`
- `research/IMPROVEMENT_PLAN.md`
- `research/POSTPROCESS_AUDIT.md`
- `research/RESEARCH_BRIEF.md`
- `MODEL_TRAINING_POLICY.md`

## 七、v7 完成后补充

记录时间：

- UTC：`2026-10-21T19:38:52Z`
- UTC+8：`2026-10-22T03:38:52+08:00`

- v7 状态为 `KernelWorkerStatus.COMPLETE`，15 局技术链路完整成功。
- 短预算均值 RHAE 为 `7.008`，完成 19 层、795 个动作，无整局胜利。
- 完整响应 completion tokens 为 630,794，比 benchmark 的逐 action 记录多
  40,835（6.5%）。
- 5 局在第二批启动；这是外层 concurrency=10 的排队结果，不是它们获得
  20 分钟连续算力。
- 全部游戏最大 prompt 为 57,756–94,684，低于约 118k 的有效上下文预算，
  因此没有发生 context trim，也没有验证 D-prime 的核心换槽逻辑。
- 重复环境键的最终有效值为 batch limit `1`、re-grounding `1`，但本次没有
  guard 触发记录；该配置仍必须在后续候选前修正。
- 11 条唯一 analyzer timeout 集中在 600s/1200s 切点，12/15 局请求日志各有
  一个未完成请求，属于停止边界取消，而不是服务端宕机。

详细分析见 `DEV_RUN_v7.md` 和 `V7_PANEL_AUDIT.json`。
