# ARC-AGI-3 下一阶段提分路线

保存时间：

- UTC：`2026-10-22T17:06:20Z`
- UTC+8：`2026-10-23T01:06:20+08:00`

## 结论先行

比赛 3 继续围绕 D-prime 的几个常数微调，预期收益很低。下一步最值得投入的方向不是
“再写一段更聪明的提示词”，而是把外部 harness 做成一个受约束的学习与验证系统：

1. 模型每次行动前必须提交可被代码验证的结果预测；
2. 预测错误立即终止计划和批量动作，并形成反例；
3. 保存全部可观察历史，尤其是中间动画帧，并允许模型按需回看和局部读取；
4. 把 memory 分成“已证实规则、当前关卡地图、未决假设、计划”四层；
5. 目标是先解决早期目标判断，再优化动作效率；
6. 用新的 parametric-25 作为第二验证集，避免在已经饱和的 public-25 上自欺；
7. 在这些机制完成受控验证前，不消耗新的 daily submission。

本文只做研究和方案设计，没有运行 Kaggle dev、没有提交、也没有修改候选实现。

## 一、先修正对比赛的真实认识

### 1.1 Public-25 已经不能作为主要预测器

公开讨论有三组关键证据：

- Daniel Franzen notebook 的公开副本，在线分布为 mean `25.77`、SD
  `3.93`、median `26.19`；单个公开分主要是抽样，而不是稳定能力。
  [讨论 745062](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/745062)
- 同一个 Franzen M2 配置在 public-25 上两次得到 `47.30` 和 `48.92`，
  但 per-game 差的 SD 达到 `24.0`；同一版本在线上还出现过两个 `0.00`。
  [讨论 750885](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/750885)
- 有报告称 public practice `46.90`，正式提交却在不到一小时内得到 `0.00`；
  也有相同版本从 `32.76` 降到 `24.03` 的报告。
  [讨论 751631](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/751631)
  [讨论 750981](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/750981)

因此：

- public-25 单次均值不能外推到 hidden；
- dev 短窗口分数不能外推到完整评分；
- 一次正式提交不能用于测随机方差；
- 必须先修评分链路、输入挂载和运行完成度，再讨论算法涨分。

另有一篇 2026 预印本对 public-25 的有效性提出更强警告：它声称所有 25 局都能
被非智能策略走通，其中包括盲走、重复单一 action、短预算探索以及一个
library-level null-coordinate 漏洞；作者据此认为 public-25 不能区分真正探索，
private 55 局才是有意义的测试。

来源：
[Explore Before You Solve, arXiv 2605.25931](https://arxiv.org/abs/2605.25931)

该结论是预印本自述且包含 benchmark critique，不能当作 hidden 真值；但它与
公开讨论中 public `46.90` 对 private `0.00`、public copies 的宽分布完全同向。
实际决策是：**public-25 只做回归和定性诊断，不作为“是否智能/是否能拿牌”的主证据。**

### 1.2 失败更像“早期目标判断错误”，不是单纯动作不够多

公开受控实验发现，卡住的轨迹和成功的轨迹通常在关卡开始后几步内就出现分叉；
重复动作、停滞时长和动作计数在错误发生时预测力很弱，等信号明显时预算已经消耗。
作者把这种现象称为“lottery effect”，并认为进一步提高主要依赖更好的模型或训练，
而不是堆叠外围 prompt。

来源：
[讨论 743723](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743723)

这与 RHAE 的结构一致：

- 未完成关卡得 0；
- 完成行为优先，动作效率只在完成后计分；
- 公开轨迹审计中，多完成一层约对应更大的分数增量，减少 10% 动作的收益明显更小；
- 62% 的动作可能投入某一局唯一没理解的关卡。

所以下一阶段的主问题是：

> 怎样更早发现当前目标假设是错的，并低成本切换到另一个可检验假设？

而不是：

> 怎样让同一个错误假设再多走几十步？

### 1.3 当前 25.78 的身份边界

我们的 harness patch 与基础公开版本相同，D-prime priority cell 与近期得到
`32.59` 和 `30.80` 的版本相同。因此：

- 不能把 25.78 直接归因于 D-prime 公式错误；
- 也不能因为它只是低抽样，就跳过后续验证；
- 真正缺的是完整 hidden 运行中的每局启动、动作、token、trim 和完成层数。

## 二、公开 notebook 的源码级结论

本轮复核了 14 个关键归档版本，并对可执行 cell 和 patch 做了哈希核对。

| 家族 | 代表版本 | 最好公开分 | 真正差异 | 结论 |
|---|---|---:|---|---|
| Franzen base | `dfranzen` v1/v3 | 34.30 / 33.68 | 基础 10-stream、context trim、动态换槽 | 必须保留为 exact control |
| Base copies | `heliosli`, `leoprovorov`, `jingshuifu`, `bang1850` | 29.08–32.60 | 主要是包装、demo、路径和运行配置 | 高票不等于新算法 |
| D-prime | `shiiin9`, `weitaoguo/form-d1`, `tantan0327`, `dennis6886`, `yukailiu` | 30.80–33.55 | 核心 priority cell 高度一致，少量 launcher/server 差异 | D-prime 仍是有效 hypothesis，但单次结果噪声很大 |
| Memory + rules | `lalalia9` | 31.46 | solved-level memory only | 最干净的 memory 单变量来源 |
| Memory + watchdog + floor | `Sujan` v9 | 31.93 | 三项同时启用 | 无法拆分因果 |
| D-prime + memory | `weitaoguo` memory | 无分 | 组合，尚未评分 | 只能作为代码参考 |
| Runtime hardening | `prvsiyan` v17 | 30.65 | 输入 hash、watchdog、timing、artifact checks | 防止零分，不是已确认的 RHAE 增量 |

最重要的反直觉结论是：大多数高分并没有证明一个新机制，只是在同一模型的宽分布中
取到较高的一次。下一步必须从“找最强 notebook”转为“寻找未被基础 harness 覆盖的
机制差分”。

## 三、当前前沿研究给出的新线索

以下论文均按 `2026-10-23` 时可获得的公开预印本/报告处理，属于强假设来源，
不是 hidden 泛化的证明。

### 3.1 Visual memory：优先级最高

VISTA 在同一公开 25 局上逐层增加能力。以 GPT-5.6 Sol 为后端：

- 纯文本 grid：RHAE `13.33`；
- 替换为图像：`47.32`；
- continuous conversation/native compaction：`65.82`；
- 加可修订 notes：`70.05`；
- 加无损 visual memory + active inspection：`94.10`；
- 加 exact pixel readout：`100.00`。

同一 harness 使用 open-weight GLM-5.3 Flash 320B 仍达到 `66.93`。
这说明“可回看历史视觉证据”不是只对闭源模型有效。

来源：
[VISTA, arXiv 2610.02200](https://arxiv.org/abs/2610.02200)

对 ARC3 的直接含义：

- 只把当前最终帧塞进 context 不够；
- 中间动画帧可能包含最终帧不存在的关键信息；
- 应保存原始帧和动画链，但默认只向模型发送最终帧；
- 模型通过 `inspect_frame(action_id, bbox)` 和 `read_pixels` 主动回看；
- 图像不能无脑全量注入，否则每 action 的 token 成本会挤掉行动次数。

VISTA 也给出实用成本点：`4x` 图像与 `8x` 性能接近，但图像 token 少约
`75%`，`16x` 没有进一步收益。我们当前 base 配置是 `MULTIMODAL_UPSCALE=10`，
因此 4x/8x 本身就是一个值得单变量测试的性价比杠杆。

### 3.2 Programmatic memory：比“追加笔记”更可靠

AWS 的 ARC3 轨迹分析发现：

- 关卡专用脚本很少跨关复用，630 次引用中仅 33 次跨关；
- 模型会重写脚本，保留通用规则并丢掉关卡局部常量；
- 74% 的旧脚本在关卡边界后被放弃；
- notes 通常是 append-only，不会删除失效事实，容易累积矛盾；
- 最昂贵的错误是把旧关卡硬编码常量带入新关卡。

来源：
[Tracing the Thoughts of a Coding Agent Playing ARC-AGI-3, arXiv 2610.11450](https://arxiv.org/abs/2610.11450)

PRO-LONG 提出保存完整、结构化的 interaction log，并用程序化工具检索；
在 ARC3 public set 上报告平均提高 `18.0` 个点，同时 token 用量少
`4.2–5.8x`。

来源：
[PRO-LONG, arXiv 2607.20064](https://arxiv.org/abs/2607.20064)

对 ARC3 的直接含义：

- notes 必须可删除、可反驳、带证据 ID；
- game-level 通用规则和 level-specific 事实必须分开；
- 应提供搜索事件日志的工具，而不是把整个 history 放进 prompt；
- 每次进入新关卡，自动把旧关卡事实标为 `assumed`，只有验证后才能恢复；
- 不能简单把 `ARC3_MEMORY_SECTIONS` 从 off 改成 fully on；当前 base 的注释已经
  表明完整 section 机制曾产生大量未修订的陈旧内容，后改为 `slim`/`medium`
  设计。

### 3.3 Executable world model 有价值，但不能无条件上

近期结果：

- Schema：同一 base model，ARC3 RHAE `58.7 → 99.2`；
- Twin：base model `7.8 → 93.3`；它认为“建世界模型”比“推断正确目标”更容易；
- Memento 3：自然语言 rulebook 编译为代码，exact replay 验证后用于规划；
- OPINE-World：Opus 4.8 high 从 `1.5%` 提升到 `78.40%`；
- Kepler：Opus 5 公开集 `100.00`，但明确报告 source leakage、无效控制和
  planner repair masking；
- Tycho：actor 按需请求 model builder 最好（`88.49`）；自动 repair 仅 `83.07`。

来源：

- [Schema, arXiv 2609.39140](https://arxiv.org/abs/2609.39140)
- [Twin, arXiv 2608.14490](https://arxiv.org/abs/2608.14490)
- [Memento 3, arXiv 2610.11794](https://arxiv.org/abs/2610.11794)
- [OPINE-World, arXiv 2607.01531](https://arxiv.org/abs/2607.01531)
- [Kepler, arXiv 2610.00834](https://arxiv.org/abs/2610.00834)
- [Tycho, arXiv 2607.28287](https://arxiv.org/abs/2607.28287)

但另一项直接 ablation 给出重要反例：

- “可执行世界模型”不是普遍优于 textual harness；
- 简化有帮助但不稳定；
- exact replay verification 通常最好，但资源成本高；
- 模型能力和 reasoning effort 的收益经常大于 harness 变体差异；
- GPT-5.6 Sol 的纯文本版本也能在公开集完成全部关卡。

来源：
[Do Coding Agents Need Executable World Models..., arXiv 2607.15439](https://arxiv.org/abs/2607.15439)

结合公开讨论中“模型经常忽略 world-model scaffold，生成的 simulator 对新 transition
并不优于 no-op baseline”，我们的结论是：

> 不把“写完整 simulated game”作为默认动作。只建立小型、可验证的 transition
> hypothesis；当且仅当它能预测未执行动作并帮助选动作时保留。

### 3.4 Verification 和 executive 比自由发挥更重要

`The LLM Proposes, the Executive Disposes` 将 belief 的拥有权交给确定性 executive，
LLM 只能提交 typed proposal；proposal 必须在执行前登记预测，执行后由代码核验。
论文虽然在 ARC3 任务上没有通关，但清楚区分了 commitment drift 与 binding error，
说明“让模型自己维护真假状态”本身就是风险。

来源：
[arXiv 2608.04066](https://arxiv.org/abs/2608.04066)

已归档的 `arc-skill` 也采用了同一思想：

- 每次 action 必须带 cell/move/vanish/region/level/win 等可证伪预测；
- harness 用真实下一帧自动判分；
- plan 中每一步都有预测，第一次失败立即截断剩余动作；
- 一页 notes 只保留 `Verified`、`Assumed / open questions`、`Plan`；
- 只有已证明的机制允许 batch；
- 完整规则模拟器是最后选项，不是默认选项。

该 skill 在 Claude Opus 5 上报告 25/25 games、183/183 levels、RHAE `100`。
这是公开自述/技能报告，不是我们模型的复现；但“预测门控”这个机制非常契合
讨论区发现的早期目标误判问题。

### 3.5 多 agent 有用，但当前性价比低

DreamTeam 在协议匹配条件下只把 `36%` 提升到 `38.4%`，虽然动作少 `31%`。
test-time communication 在足够算力时可以用 k 个通信 agent 达到 4k 个独立 agent
的成功率，但在 compute 有限或没有清晰 progress signal 时会失效。

来源：

- [DreamTeam/Workspace Optimization, arXiv 2605.09650](https://arxiv.org/abs/2605.09650)
- [Scaling Discovery through Test-Time Communication, arXiv 2609.21032](https://arxiv.org/abs/2609.21032)

而公开讨论中的 5 角色 observer/theory/action/advisor 方案也报告约 5 倍调用量，
没有明确涨分。因此我们不应为每个游戏复制多个 agent；最多在当前假设出现矛盾时，
做一次低成本的 shadow critique。

### 3.6 反馈和继续控制应自动化

`Improving Environment-Agnostic Agents: The Role of Scaffolding` 发现，仅让模型主动
报告困难并把控制权交回自动 continuation，就能提高 ARC3 和 AGI Maze 的均值；
把 reset 决策移入脚本化 controller 又能恢复部分专业 harness 的优势，但 token
成本上升。

来源：
[arXiv 2610.22289](https://arxiv.org/abs/2610.22289)

这支持一个具体设计：不让模型自行“决定是否继续”，而由 harness 在固定检查点
要求它提交状态摘要；当预测失败率上升时，executive 自动进入 VERIFY/EXPLORE，
而不是继续沿当前计划执行。

## 四、建议的新架构：Executive-Verified Agent

### 4.1 四层状态

每局维护四个分离状态：

1. `evidence.jsonl`：完整、append-only 的真实 observation/action/transition；
2. `GAME.md`：已验证的长期规则，如控制语义、目标形式、跨关不变量；
3. `LEVEL.md`：当前关卡地图、局部常数、已验证动作、当前计划；
4. `HYPOTHESES.md`：未证实假设、每个假设的支持/反证、下一条区分性 probe。

关键约束：

- 只有代码确认的 observation 才能进入 `Verified`；
- 每个结论带 `event_id`；
- 新关卡自动把旧关卡的局部事实降级为 `Assumed`；
- `notes` 可以删除被反证的事实，禁止无限追加；
- 进入下一关时归档整个 notes，而不是覆盖。

### 4.2 行动前预测

建议把 action API 改为强制形式：

```python
action(
    actions=[...],
    predictions=["cell 12,5=4; move ...", "noop", "level+1"],
    because="which hypothesis this discriminates",
)
```

执行规则：

- 单个或 batch 的每一步必须一一对应预测；
- prediction parser 失败时不扣 game action，只返回格式错误；
- 预测成功才允许继续 batch；
- 首个 mismatch 立即截断剩余计划；
- mismatch 后自动增加对应 hypothesis 的反证，并触发一次 evidence lookup；
- 第一关或新关卡的第一次 action 只做不可逆风险低的 probe。

这不是额外一次 LLM 调用，只是给现有 tool call 增加结构化字段，因此不会像
多角色方案那样把调用量扩大 5 倍。真实成本是每个 action 多几十个输出 token，
必须与减少的错误假设和完成层数一起评估。

### 4.3 无损视觉记忆

实现三个只读工具，不默认把大量图片塞进 context：

```text
inspect_frame(event_id, bbox=None, scale=1)
animation(event_id, max_frames=8)
read_pixels(event_id, bbox)
```

当前帧仍作为默认视觉输入；只有当代码检测到：

- transient pixels 明显；
- 最终帧没有变化但动画有变化；
- 模型预测失败；
- 新关卡出现未知对象；

时，才把紧凑动画摘要或局部 crop 自动注入。

同时做一个独立的低成本实验：`MULTIMODAL_UPSCALE=4` 对 `10`。VISTA 的证据
支持 4x/8x 的 token 效率，但这不保证 Qwen3.8-Flash-Next 保持同样的视觉精度。

### 4.4 Goal hypotheses 和 information gain

每关开头只生成 2–3 个目标/机制假设，不从固定游戏类型库硬套：

- 假设格式包含：预计 goal、可观察 success signal、下一条 distinguishing probe；
- 每个动作要预测不同假设下的结果；
- 选择能最大程度区分当前假设的动作；
- 连续两次预测失败即降级当前假设，不再用停滞计时器“劝模型换思路”；
- 当预测成功率足够高时进入 exploit/plan 阶段；否则保持短步探索。

这与 Twin 的核心发现一致：构建 transition model 可能不是最难，难点是 goal inference。

### 4.5 按需 executable rules

完整 `rules.py` 只在两种情况下启用：

1. 某关已有足够多 transitions，但当前计划连续失败；
2. 模型明确请求一个固定接口的 model builder。

固定接口只允许：

```text
initial(grid, context)
step(state, action)
actions(state)
goal(state)
observe(state)
render(state)  # optional
```

验证要求：

- 对完整历史做 retrodiction；
- 对未见 state-action 做预测；
- 预测不正确就记录 gap，不能把“拟合了历史”冒充“理解规则”；
- model 只用于搜索/规划，不直接替模型消费真实 action。

这比“让模型自由写一个大 simulator”更可审计，也对应 Schema、Kepler、Memento 与
Tycho 的共同有效部分。

## 五、实验顺序与门槛

### P0：运行完整性门禁

必须先完成，不计作算法涨分：

- 检查模型、tokenizer、draft、token map 和关键代码的 hash；
- 支持两种 Kaggle input mount layout；
- server health 未通过时 fail closed，不能在模型未 ready 时放行 benchmark；
- 确认 competition game 数 > 0；
- 确认至少一个 game 完成 reset + 一次环境 action；
- 确认 artifact 路径可写；
- 记录 server startup、每局启动、首动作、actions、tokens、level ups 和结束原因。

近期多次 `0.00`、4 小时提前结束、dataset loading 失败说明这一层的期望收益
可能高于任何 prompt 改动。

### P1：视觉 token 成本

单变量：`MULTIMODAL_UPSCALE=4` vs `10`。

- 期望：同样 wall-clock 下更多动作，或同等动作下更长有效 history；
- 辅助指标：tokens/action、actions/game、trim 次数、完成层数；
- kill：稳定局完成度下降，或图像误读造成的首关失败增加；
- 注意：这是低成本配置实验，不改变算法。

### P2：硬预测门控

- 先做解析、batch 截断、异常 fallback 的确定性测试；
- 用 Tufa 500 条事件日志做离线重放，证明 grader 能区分 cell/move/no-op/level；
- 要求 prediction coverage ≥ 99%，格式修复最多一次；
- 正式门禁：至少 `+1.0` mean RHAE 或 `+2` completed levels；
- kill：tokens/action 增加超过 15% 且完成层数不增，或 0 起始动作/超时增加。

### P3：无损视觉记忆

- 默认仅发最终帧；
- 按需检索历史帧、动画和局部像素；
- 先验证工具实际调用率，不能重复“提供了但模型不用”的失败；
- 如果调用率低，改为 harness 在预测失败后自动注入局部证据；
- 正式门禁同 P2，并额外要求 hard-tail 至少多完成 1 层。

### P4：分层 memory

- 测试 `slim` 或自定义 `GAME/LEVEL/HYPOTHESES`；
- 与 P2/P3 分开测试，不能一次组合三项；
- 监控 memory token 占比、陈旧事实数、反证后修订率；
- kill：memory token 占用上升但 prediction accuracy/level completion 不升；
- 不允许只凭“写出更多规则”判定成功，必须检查规则使用日志。

### P5：active goal hypothesis

- 目标是在每个新关卡的早期 10–30 actions 内区分 competing goals；
- 观察 fork 点：错误 hypothesis 持续超过 N 个动作时能否自动切换；
- MDE：`+2` completed levels 或 hard-tail 中至少 1 个新通关；
- kill：增加 deliberation 导致全局面 coverage 下降；
- 这是最接近当前公开失败机制的方向，但实现成本高于 P2/P3。

### P6：按需 world model

- 仅对已经出现重复状态、但尚未理解的关卡启用；
- 至少要求 retrodiction 覆盖率、unseen prediction accuracy 和 planner 收益；
- 如果没有超越 no-op predictor，直接关闭；
- 不把 public-25 上的 100 当作 hidden 证据。

### P7：STaR / LoRA fine-tuning

- 只从已有 checkpoint 微调，不从头训练；
- 只使用成功轨迹做 rejection sampling；
- assistant-token-only loss；
- game-disjoint holdout；
- 先做 dense 小模型训练栈 pilot，再考虑 Flash-Next；
- 必须比较 tokens/action、latency 和 completion，不只看训练 loss；
- 当前不优先，因为公开报告对训练收益和稳定性不一致。

## 六、验证集设计

### 6.1 三层面板

1. **Stable screen**：public-25 中跨 pass 稳定的游戏，用于快速回归；
   例如 `lp85`, `sb26`, `tr87`, `ft09`, `tu93`, `cd82`, `re86`, `dc22`,
   `ls20`。
2. **Hard-tail guard**：`wa30`, `lf52`, `bp35`, `sk48`, `g50t`, `sp80`；
   不用于调参，只用于拒绝“平均变好但难局更差”的候选。
3. **Transfer set**：新发布的 parametric-25，固定 seed edition（优先
   `10000`，复核用 `10001`/`10002`）；该集合目前明确禁止训练，只能做验证。

Parametric-25 来源：
[GitHub](https://github.com/definitelynotrussellkirk-bit/arc-agi-parametric-25)
[讨论 751526](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/751526)

### 6.2 重复次数

- 1 pass：仅 smoke，不做胜负判断；
- 4 passes：粗筛；
- 8 passes：严肃 finalist 的最低要求；
- 16–20 passes：两个候选接近、或需要判定 hard-tail 时使用。

所有比较必须同游戏、同 seed 集、同模型、同 server 配置、同 token/wall-clock 预算。
报告：

- mean/median RHAE；
- completed levels；
- games with score > 0；
- full-game wins；
- actions/level；
- tokens/action；
- context trims/handovers；
- per-game paired delta 和 bootstrap CI；
- 失败分类：早期目标误判、重复循环、hidden state、动画、HUD、runtime。

### 6.3 通过标准

对候选的最终建议：

- 在固定 public panel 上至少 `+1.0` mean RHAE，或至少 `+2` completed levels；
- 在 parametric-25 上方向一致，不能只提升 public；
- hard-tail 不允许净损失；
- tokens/action 增加不超过 15%，除非 completion 有明确收益；
- 0-action、timeout、artifact-missing、empty-game 必须为 0；
- 若 CI 接近 0，保留但标注为 hypothesis，不进入正式 submission。

## 七、明确不做的事

- 不增加 stream 到 14；公开实验显示吞吐从约 600–620 tok/s 跌到 280–470
  tok/s，分数也明显下降。
- 不以 110k-token 停滞为理由提前结束游戏；公开 A/B 平均下降 `9.1`。
- 不把 public-25 的高分当作 hidden 预测。
- 不盲目启用 append-only memory；陈旧假设会污染后续关卡。
- 不把完整 executable simulator 作为默认；公开 ablation 不支持无条件收益。
- 不堆多角色 agent；算力有限时通信/分工可能负收益。
- 不用游戏源码、hidden 私有状态或本地特权动作来伪造结果。
- 不因为一个 notebook 的标题或最高分就复用其阈值。
- 不在没有 paired evidence 时消耗每日唯一 submission。

## 八、如果只能做一件事

先做 **prediction-gated action**。

理由是：

- 它直接针对讨论区发现的“早期目标误判”；
- 不需要训练；
- 不增加 LLM 调用次数；
- 能自动生成反例；
- 能阻止错误 batch 继续消耗动作；
- 能在本地用历史事件和 mock observation 完整测试；
- 为后续 memory、visual inspection 和 world model 提供统一的证据接口。

第二个单项是 **lossless visual memory + active inspection**。

第三项才是完整 executable world model。

这三项都通过后，再考虑 fine-tuning。D-prime 参数、prompt 文案和 scheduler 常数
应暂时冻结，避免把可迁移机制和噪声混在一起。

## 九、证据等级与限制

- 官方规则/评分：高。
- 我们的本地哈希、公开版本分数和归档代码：高。
- 公开笔记本的单次 LB 分数：中低，因为方差巨大。
- 讨论区的受控实验：中，受单模型、小面板限制。
- VISTA/Schema/Twin/Kepler/Memento/OPINE 等预印本：中高作为机制线索，
  低作为 hidden 泛化证明；多数使用比我们的模型更强或更新的后端。
- public-25 的全部 100 分不能证明 private set 表现；多篇论文也明确警告
  public set 已饱和或存在污染风险。
