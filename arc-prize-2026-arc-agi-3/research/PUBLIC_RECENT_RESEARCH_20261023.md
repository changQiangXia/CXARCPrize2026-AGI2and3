# ARC-AGI-3 近期公开高分方案补充审计

保存时间：

- UTC：`2026-10-22T16:37:37Z`
- UTC+8：`2026-10-23T00:37:37+08:00`

本轮使用 NVIDIA Kaggle skill 做了一次有边界的公开区快照：

1. 按 `dateRun` 拉取比赛作用域内的最近 100 个 public kernels；
2. 对有新机制或较高票数的候选核对全部版本和 public score；
3. 下载并冻结其中最高分的具体版本，而不是只保存最新版。

本轮没有 push、run dev、创建新 submission 或重新提交旧 submission。

## 一、与 25.78 直接相关的身份结论

| 对象 | version | public score | 与候选的关系 |
|---|---:|---:|---|
| `dfranzen/arc-agi-3-milestone-2-solution` | v1 | **34.30** | 最高公开基础调度观察 |
| `tantan0327/arc3-franzen-dprime` | v1 | **33.55** | 较干净的 D-prime 实现 |
| `jingshuifu/arc3-m2-solution` | v1 | **33.22** | 基础代码，仅 demo config 不同 |
| `weitaoguo/affectify-arc-dfranzen-form-d1` | v1 | **32.61** | 与候选相同的 D-prime priority cell |
| `heliosli/try-merging-it-you-might-get-lucky-and-win-gold` | v1 | **32.60** | 基础代码的公开副本 |
| `dennis6886/arc3-d-prime-public-base` | v2 | **32.59** | **与候选的 D-prime priority cell byte-identical** |
| `sujanmajhisuzan/arc-agi-3-m2-top-submission` | v9 | **31.93** | memory + watchdog + level-1 floor 的组合 |
| `leoprovorov/fable-astra-play-arc-3-handbook-harness` | v1 | **31.73** | 基础代码的公开副本 |
| `shiiin9/affectify-arc-31-54-in-a-single-sub` | v1 | **31.54** | 候选 D-prime 来源 |
| `lalalia9/arc3-franzen-v19` | v1 | **31.46** | **只加 solved-level memory**，10 streams |
| `yukailiu/arc-agi-3-champion-solution` | v25 | **30.80** | 与候选相同的 D-prime priority cell，另含 server/input 差异 |
| `prvsiyan/arc-agi-3-stock-taaf-action7-shadow` | v17 | **30.65** | 基础算法 + 输入校验、watchdog、timing instrumentation |
| `bang1850/arc-prize-2026-sovereign-agent` | v4 | **29.08** | 主要是基础代码包装，标题中的“Sovereign”不是独立提分算法 |
| 我们的 submission `57514138` | kernel v9 | **25.78** | 与 `dennis`、`yukailiu` 共享同一 D-prime cell |

关键哈希：

- harness patch body：`07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`
- D-prime priority cell：
  `7e04e8042a9a47688e07deb8785299e4690b6a0641b47da6fee531b017665e76`

该 harness patch 在目前已归档的 14 个高相关方案中完全相同。我们的候选、
`dennis6886` v2 和 `yukailiu` v25 的 D-prime priority cell 也完全相同；三者
public score 分别为 `25.78`、`32.59`、`30.80`。

因此，`25.78` 首先说明：

1. 这不是“某个 D-prime 公式必然失败”的证据；
2. 也不是“候选代码已证明优于公开基线”的证据；
3. 在缺少 hidden 逐局 telemetry 的情况下，无法把低分唯一归因到 scheduler、
   context trim、游戏饥饿或某个 guarded action。

## 二、最近版本分数仍在剧烈波动

近期最有价值的证据不是单个最高值，而是同 kernel 的完整版本曲线：

- `dennis6886`：v1 error；v2 `32.59`。
- `lalalia9`：v1 `31.46`；v2 的可执行 cell 完全相同，当前终值为 `26.70`
  （早先本地快照中的 `0.00` 已过时）。
- `yukailiu`：v23 `28.91`、v25 `30.80`、v26 `21.88`、v28 `20.86`、
  v31 `25.78`、v35 `30.22`、v36 `28.40`。
- `prvsiyan`：v16 `27.83`、v17 `30.65`；之后的版本多为无分或 error。
- `bang1850`：最佳 v4 `29.08`，其他已评分版本出现 `19.22`、`21.90`、
  `3.13`、`22.13`、`24.61`、`8.06`、`19.15`。

所以“最近运行”“当前最新版”“历史最高分”“稳定期望值”是四个不同概念。
以后必须同时记录 version、source hash、run date 和 score history。

## 三、近期方案中真正可借鉴的机制

### 3.1 Solved-level memory

`lalalia9` v1 是当前最干净的 memory-only 证据：

- 基于未改动的 `dfranzen` prompt/服务；
- 使用 10 streams；
- 关卡完成后保存关卡号、动作数、最后 30 个动作、清关回合的推理尾部；
- 让模型输出一行 `Rule for level N:`；
- 把最多 3 个关卡的完整记录和全部关卡的规则固定在 system prompt 末尾；
- 只在 conversation 本来就要 trim/re-read 时重写该块，以尽量保持 prefix cache；
- 任一步异常时保持原回合不变。

归档位置：

`research/public_arc3/lalalia9/v001__scriptVersionId-360154020/source.ipynb`

证据等级：单次 public score `31.46`，低于基础版最高观察 `34.30`；同一作者
v2 的执行代码完全相同，当前得分为 `26.70`，构成同代码跨 run 波动证据。
原作者注释引用 M85 自述的 `+2.8`，但当前没有独立对照。
因此这是**值得单变量测试的机制**，不是已确认收益。

`weitaoguo` 的 D-prime + solved-level memory 仍未获得 public score，不能把
它当成 memory 有效的第二个独立证据。Sujan v9 的 memory 与 watchdog、
level-1 priority floor 同时启用，也不能把 `31.93` 拆给 memory。

### 3.2 D-prime 与近似 D-prime 的差异

`dennis6886` v2 是最新的严格 D-prime 对照：它与候选共享同一 priority cell，
得到 `32.59`。`yukailiu` v25 也共享该 cell，得到 `30.80`，但其 launcher、
模型输入、server 参数和 SGLang 配置不同。

可借鉴的是“冻结所有运行时输入、检查模型/tokenizer/token map 哈希、明确
fallback”，而不是从这些公开分数推出某个 server 参数带来了确定涨分。
训练/推理吞吐改善可能改变调度和截断行为，因此必须作为独立实验处理。

### 3.3 工程可复现性

`prvsiyan` v17 提供了一套低风险工程模板：

- 同时在两种 Kaggle mount layout 中解析输入；
- 在 GPU work 前检查每个输入文件的大小和 SHA-256；
- 检查 token map 与 tokenizer 是否匹配；
- 记录 server startup、每 stream 请求耗时和 teardown 状态；
- 在 placeholder/submission artifact 缺失时 fail closed；
- 为 9 小时 notebook commit 设置自有 watchdog。

这些措施主要降低零分事故和不可复现性，当前没有证据证明它们直接增加 RHAE。

### 3.4 持久 Python 与动画 schema

`yukailiu` 后续工程版还包含每关卡隔离的 persistent Python interpreter、
空动画 schema 修复和路径修复。设计上可以减少跨动作重复建环境、避免工具
result 不完整。但最高分 v25 与这些后续改动不是同一版本，因此不能把 v25 的
`30.80` 归因给它们。

### 3.5 Tactical watchdog 与 level-1 priority floor

Sujan v9 在 action 18/30/45 注入战术审计，并在 level 1 的 75 个动作内把
priority 至少抬到 250。`31.93` 是两个机制与 memory 的组合结果，且后续
版本出现过 `27.24`、`26.92`、`20.65`。两者都必须单独测试：

- watchdog 可能打破局部循环，也可能浪费动作或诱发过早 RESET；
- priority floor 可缓解新游戏饥饿，也可能从已有进展的游戏抽走 slot。

## 四、对 `25.78` 的三轮归因结论

### 第一轮：是否提交错了代码

没有发现代码错配。候选的 harness patch 和 D-prime cell 均为已知公开实现。
候选不是 weitaoguo memory 版，也不是 Sujan 的组合版；但这种情况已经明确
记录在 submission 分析中。

### 第二轮：是否是 D-prime 回归

不能这样下结论。与候选共享 D-prime cell 的近期公开版本得到 `30.80` 和
`32.59`。但也不能反向认定 `25.78` 只是随机低分，因为 hidden 逐局日志缺失，
无法排除 fresh-first 移除造成的游戏饥饿或更长 run 的截断。

### 第三轮：当前最可能的原因排序

1. **公开分数高方差 + hidden-set 差异**：证据最强，已由多个同源版本证明。
2. **fresh-first 移除后的 hidden 游戏饥饿**：机制合理，但当前缺 hidden
   start time / action allocation 日志，不能证实。
3. **context trim、late-run truncation 或 serving 差异**：可能，但现有
   dev 只验证短窗口链路，无法复现完整 110 局调度。
4. **某个 guard 或 prompt 细节**：低到中等，因为共享核心代码的公开版本
   已多次进入 30+。
5. **提交失败/上传错误**：低；receipt 为 `COMPLETE`，不是零分事故。

永久结论：下一次低分先做 identity check，再做 exact control，再做单变量
对照；不要先叠加更多 prompt 或规则。

## 五、下一候选的执行顺序

### Gate 0：冻结两个 control

1. exact `dfranzen` v1 基础调度；
2. exact D-prime cell（候选/`dennis` v2）作为 scheduler control；
3. 记录 notebook、harness patch、模型/tokenizer/token map、依赖、配置和
   每个输入 dataset 的 hash。

### Gate 1：先测 memory only

基于 exact base，只加入 `lalalia9` 的 solved-level memory。预注册：

- 至少 8 passes 的固定 25-game panel；
- 主指标为 mean RHAE，辅助指标为 completed levels、coverage、actions、
  tokens、trim 次数和尾部回归；
- MDE 沿用已有门禁：至少 `+1.0` mean RHAE，或至少多完成 2 个 level；
- kill：mean RHAE 下降超过 `0.5`，或成功游戏数/完成层数出现同向回归；
- wall-clock 截断和不完整 run 标为 censored，不能当普通样本平均。

### Gate 2：再测 level-1 priority floor

memory 未通过前不组合。之后单独测试 `max(priority, 250)` 的前 75 actions，
重点看 fresh-game coverage 是否提升、已有进度游戏是否被饥饿。

### Gate 3：最后测 tactical watchdog

只在 memory 或 priority floor 有稳健收益后测试。必须报告 watchdog 触发次数、
触发后动作、RESET 次数、完成层数和误触发尾部。

### Gate 4：只做必要 remote dev

本地完成静态、schema、异常路径和 event-replay 检查后，remote dev 只回答：

- 真实模型与 server 是否可加载；
- persistent tool/schema 是否兼容；
- memory 是否在真实 trim 点写入；
- 所有游戏是否获得第一个环境动作并产出 artifact。

dev 短窗口分数不作为 full hidden score 的预测值。

## 六、本轮新增归档源码

| Source | Public score | SHA-256 |
|---|---:|---|
| `research/public_arc3/dennis6886/v002__scriptVersionId-360053805/source.ipynb` | 32.59 | `64a106b48be38a5c71bd4226e54b470b4ff987faa7484ca752a6945b6e21401f` |
| `research/public_arc3/lalalia9/v001__scriptVersionId-360154020/source.ipynb` | 31.46 | `b92f0e033cdd4ef9e12d114284fc5a46f6e783ceb4e4973e92fc5bb44f5d5d8f` |
| `research/public_arc3/yukailiu/v025__scriptVersionId-357880261/source.ipynb` | 30.80 | `b0f6be1190fb45506f144c9297e839cc9ff6606059a5d41e94724ee600b07b0f` |
| `research/public_arc3/prvsiyan/v017__scriptVersionId-356491543/source.ipynb` | 30.65 | `600caad15c466ae529377e246e14a78b3edf459a3a96ca903c186c9e0b87f825` |
| `research/public_arc3/bang1850/v004__scriptVersionId-354439061/source.ipynb` | 29.08 | `060b9d51fccee7bed074dbf87006e7f3c2d96170b8f6ac2bbc75be9a724d1543` |

## 七、跨赛经验迁移核对

`kaggle-score-climb` 对当前问题的直接结论：

- 验证不可信时，模型/技巧结论作废；
- public LB 是带噪测量，不用于微差选模；
- 任何技巧必须通过同折/同局、同 seed、同预算的对照；
- 一次只改一个变量；
- 先修 submission/metric/schema 口径，再谈模型；
- 对比公开方案时，要区分共同基线、未经验证的差异化技巧和不可迁移的
  公榜硬编码。

`lux-ai-season-3` 的可迁移结构类比是“部分可观测环境中的预算分配与
隐藏参数估计”，不是模型架构照搬。对应到 ARC3：

- 先把 hidden-run 的资源分配做成可观测 telemetry；
- 将 fresh-game coverage、already-progressing-game exploitation 和
  remaining-level value 分开建模；
- 任何新调度策略必须在多局 panel 上与 exact control 配对；
- 公开排名高的架构不是默认答案，规则/种子 baseline 与小范围机制差分
  往往更便宜。

`ai-agent-security-multi-step-tool-attacks` 的 action-cost 经验只有可迁移的
方法层面：先按 `prefill`、`decode`、tool hops 和 wall-clock 分别测量成本，
再决定优化哪个环节。它的具体秒数公式不能迁移到本机或 Kaggle ARC runtime。
