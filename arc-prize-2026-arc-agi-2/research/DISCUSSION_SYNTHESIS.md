# ARC-AGI-2 当前讨论结论与未决问题

保存时间：

- UTC：`2026-10-21T19:30:26Z`
- UTC+8：`2026-10-22T03:30:26+08:00`

本文件持久化当前 ARC-AGI-2 的讨论结果、执行边界和本地就绪状态。保存时
没有启动 TTT、没有访问 Kaggle、没有执行 dev kernel，也没有提交。

## 一、两个比赛共享的不变原则

1. 合理利用资源：本地承担主要开发、训练、推理、回放和评测；线上算力只做
   本地无法完成的最小 dev 或集成检查。
2. 以公开 notebook/solver 为 baseline：固定来源、版本、模型、配置和基线分数，
   先复现再做单变量改进。
3. 建立紧致的本地评测：实现官方指标，固定 task/game holdout，做同条件配对
   比较，并同时报告 coverage、方差、尾部失败和资源消耗。

共享原则的正式记录见 `PROJECT_PRINCIPLES.md`。

## 二、用户确认的执行决策

### 2.1 Kaggle 操作边界

- 本地尽可能把前置工作做完备。
- 任何 Kaggle dev push/run 都需要用户事先同意。
- 任何 competition submission 都需要用户事先同意。
- 不轮询线上运行；用户接手的线上任务由用户提供结果。

### 2.2 Baseline

同意先锁定 33.89% 的 NVARC notebook 路线作为可复现 baseline：

- `research/kernels/mikelou1-lb3389/`
- 选择原因：候选池和复现证据相对完整。
- 35.9% triple-pass notebook 继续作为调度、额外 pass 和 selector 思路来源，
  但只移植能够通过本地配对评测的机制。

### 2.3 本地评测投入

- 当前九题面板不足以做最终判断。
- 使用完整 120 道公开 evaluation 输出做最终本地确认。
- 可先维护固定的小型 screening panel，但确认集不能参与 selector 调参。
- 最少记录 `oracle@pool`、selected pass@2、任务级胜负、bootstrap CI、
  TTT 步数、视图、seed、耗时和未完成项。
- 可借助 skills 和公开比赛经验，但必须回到本赛的同任务配对验证。

### 2.4 私有增量顺序

- 优先利用公开模型、源码、候选池和经验。
- 先复现公开候选生成和评分。
- 再分别改进：
  - 候选生成和 coverage；
  - top-2 selector/reranker；
  - 选择性额外 TTT pass；
  - task-level 计算调度。
- 新建生成器、合成数据和更大规模微调保留为后手。
- 除比赛规则和许可证外，用户暂未增加数据来源限制。

### 2.5 第一份完整候选

希望尽快得到一份完整、可审计的候选，但不能草率。完整候选至少需要：

- 固定 baseline 来源和 hash；
- 本地可运行的 TTT/推理/选择路径；
- 120 题运行所需的完整接线；
- 单元测试和 schema 校验；
- 候选生成与选择的可复放产物；
- fallback 路径；
- 无凭据泄漏；
- 本地 smoke 结果和残余风险清单；
- 在外部动作前再次获得用户批准。

## 三、从 ARC-AGI-3 迁移的结论

### 3.1 可直接迁移

- 本地优先、线上最后；
- 公开 baseline 先复现再改进；
- 固定 holdout、同条件配对和任务级 bootstrap；
- 同时报告均值、coverage、方差和尾部失败；
- 为每次实验保存完整 provenance 和配置；
- 将总体指标拆成相互独立的瓶颈；
- 用动态预算分配替代均匀消耗；
- 没有机制和对照的私有改动按 0 增益处理。

### 3.2 ARC2 的对应拆分

ARC3 的“完成层数 vs 动作效率”在 ARC2 中对应：

- 候选池是否存在正确答案：`oracle@pool`；
- 最终两个尝试是否选中正确答案：selected pass@2；
- 候选生成、选择器和运行时是否分别是瓶颈。

ARC3 的 game-level scheduler 在 ARC2 中对应 task-level 预算分配：

- 优先投入仍有新增候选覆盖潜力的任务；
- 在 TTT loss 平台、候选重复或无新增覆盖时止损；
- 把预算转给距离新增正确答案更近的任务。

### 3.3 不能直接迁移

- RHAE 公式、动作数、关卡、HUD、动画、UNDO 和交互状态规则；
- ARC3 的人类 replay 和 game environment；
- 具体 10/16 game concurrency 设置；
- Flash-Next 的 MoE、显存和 serving 配置；
- 任何依赖 ARC3 本地引擎特权的结论。

## 四、当前本地就绪状态

### 已验证

- 本地 NVARC Qwen3-4B checkpoint 已完整下载并通过 MD5/SHA-256 校验。
- 候选 Python 单元测试：6/6 通过。
- candidate notebook、kernel metadata 和三个 submission JSON 均可解析。
- 三个 submission JSON 的 task/output 结构与 `attempt_1/attempt_2` schema 合法。
- 未发现 Kaggle token、API key 或私钥字符串泄漏。

### 尚未就绪

- `submission_gated_best_pass.json` 覆盖 120 题、172 个 test output，但其中
  162 个 output 仍是 `[[0]]` 占位符。
- `submission_gated_union.json` 有 163 个占位 output。
- 这些文件是局部验证/fallback 产物，不是完整候选的推理结果。
- 尚未在完整 120 题上完成串行 TTT 本地评测。
- selector 的 public `+1.67` 点估计仍触及 bootstrap 0，不算确认。
- 当前九题本地面板只有 5 题完全解决，规模不足。

## 五、仍存在的疑问

1. ARC2 最终竞赛 run 中的 per-task TTT 是否明确归类为“竞赛推理的一部分”。
   如果不允许，在最终运行中执行，路线必须改成固定 checkpoint，竞争力会显著
   改变。
2. 120 题完整本地 TTT 的实际耗时和可承受实验频率尚未测量。
3. 先优化候选生成还是 selector，需要先完成 oracle/selection 分解。
4. 33.89% baseline 与 35.9% 路线融合后，增益是否超过 seed/task 方差。
5. 动态 task budget 是否真的提升 coverage，而不是只改变运行顺序。
6. 是否需要、以及何时引入合成数据微调。
7. 当前公开候选池原始 archive 尚未全部落到统一本地 artifact。
8. 银牌对应分数和第一份候选的目标截止时间尚未量化。

## 六、当前状态

按用户要求，技术推进暂停在文档阶段：

- 不继续修改 evaluator；
- 不启动 TTT；
- 不进行 Kaggle dev run；
- 不查询线上状态；
- 不提交。

关联文档：

- `PROJECT_PRINCIPLES.md`
- `research/EXECUTION_DECISIONS.md`
- `research/LOCAL_VALIDATION.md`
- `research/SELECTION_AUDIT.md`
- `research/RESEARCH_BRIEF.md`
- `MODEL_TRAINING_POLICY.md`
