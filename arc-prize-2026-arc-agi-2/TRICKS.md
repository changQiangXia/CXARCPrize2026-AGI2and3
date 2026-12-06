# ARC-AGI-2 核心算法与工程 Tricks 深度解读

本解读基于 `arc-prize-2026-arc-agi-2/src/` 下的实际实现源码，拆解主推最终方案 `candidate_arc2_evgen_structural_semantic` 及相关探索分支中使用的核心 Tricks。

---

## 一、总体架构：冻结 Attempt-1 + 分层叠加 Attempt-2

ARC-AGI-2 的官方评测指标为 **pass@2**（每题允许提交 `attempt_1` 和 `attempt_2` 两个网格，任一完全匹配即得分）。整个工程体系最核心的顶层 Trick 是**不对称保护策略**：

- **`attempt_1` 绝对冻结**：始终锁定为最强神经 TTT 基线（Pass-A `KGMon` top-1），后续所有选择器优化、符号专家、规则库**永不修改 `attempt_1`**。
- **`attempt_2` 串行精炼（Attempt-2-Only Pipeline）**：按风险从低到高、确定性从高到低依次对 `attempt_2` 做增量替换，且每一层都是 **fail-open**（异常或超时直接保留上一层结果）：

```text
Evgen V21 双 Pass TTT 候选池 (Pass A + Pass B)
   │
   ├─► attempt_1: 永久锁定 Pass-A KGMon Top-1
   │
   └─► attempt_2 精炼流水线（每层 fail-open）：
        1. Structural Diversity + Consensus3 选择器 (arc2_structural_diversity_selector.py)
        2. Horizontal Framed-Object 语义专家 (arc2_horizontal_motion_expert.py)
        3. Astra 符号/结构专家 (astra_bridge)
        4. Exact-Rule Union 唯一规则覆盖 (arc2_exact_rule_attempt2_overlay.py)
        5. 稀疏精确专家：Connector Assembly + 2x2 Code-Pack
           (arc2_connector_assembly_expert.py / arc2_code_pack_expert.py)
```

**为什么有效**：在 pass@2 赛制下，保护 `attempt_1` 可以把回归风险压到最低，而把 `attempt_2` 变成一个“高多样性对冲 + 高精度符号补漏”的专用槽位。

---

## 二、核心 Tricks 逐项源码解读

### Trick 1：双指标分歧对冲 + 结构差异最大化（Structural Diversity Selector）
- **源码**：[arc2_structural_diversity_selector.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_structural_diversity_selector.py)
- **痛点**：单纯按 `KGMon` 取 top-1 和 top-2 时，top-2 往往只是 top-1 改了几个像素的近似变体，在 pass@2 中浪费了第二次猜测机会。
- **实现细节**：
  1. 同时用两个互补打分函数对候选池排序：
     - `_kgmon`：`len(values) - mean(score_aug)`（偏好高频一致 + 低增强损失）；
     - `_probmul`：`sum(3.0 - beam_score) + mean(sum(3.0 - score_aug))`（偏好高 beam 似然与增强对数概率和）。
  2. **分歧分支（Disagreement Hedge）**：当 `KGMon` top-1 与 `probmul` top-1 **不一致**时，`attempt_2` 直接取 `probmul` 的首个不同候选（零参数对冲）。
  3. **一致分支（Structural Max-Diff）**：当两者 top-1 **一致**时，分别计算 `kg_second` 和 `pm_second` 与 `attempt_1` 的像素差异率 `_difference_ratio(cand, attempt1)`（形状不同直接记 `1.0`），优先选择**结构差异更大**的 runner-up 作为 `attempt_2`。若仍无合适候选，在 `base_kg[1:8]` 中兜底寻找差异率 `> 0.25` 的网格。

### Trick 2：严格 `3/4` 跨 Pass 共识三候选（`consensus3_stacked`）
- **源码**：[arc2_structural_diversity_selector.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_structural_diversity_selector.py#L84-L142)（`_consensus3_choice`）
- **实现细节**：
  - 将双 pass（`primary` / `secondary`）与双指标（`_kgmon` / `_augmentation_quality`）组合成 **4 份独立排名列表**（2 passes × 2 metrics）。
  - 只有同时满足以下 5 个严苛条件的候选，才允许替换当前的 `attempt_2`：
    1. 在 4 份排名中至少 **3 次进入 top-2**（`appearances >= 3`）；
    2. 至少有一次排在 **rank 1**（`best_rank == 1`）；
    3. **两个独立 pass 均有支持**（`pass_top2 == {0, 1}`）；
    4. 与现有 `attempt_1`、`attempt_2` 均不相同；
    5. 输出形状与 `attempt_2` 一致。
  - **效果**：在冻结 120 题池上把分数从 `31.8333` 推升至 `34.8333`（新增 `c7f57c3e_0`、`800d221b_0` 等精确解，且 7~8 个独立 panel 零损失）。

### Trick 3：高置信度视图支持门控的 Adapter 多样性（Anchored Adapter Novelty）
- **源码**：[arc2_structural_diversity_selector.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_structural_diversity_selector.py#L301-L324)、[arc2_consensus_diversity_selector.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_consensus_diversity_selector.py#L151-L160)
- **思路**：当使用额外的 LoRA adapter（`.p3` pass）时，绝不让它覆盖主干，仅在 `KGMon`/`probmul` 一致且 `attempt_1` 的视图支持率 `support / views >= 0.75` 时，才允许用 adapter 生成的、**基础池中完全未出现过（novel）**且形状合法的候选替换 `attempt_2`。
- 在 `anchored` 变体中进一步收紧：要求 adapter 的 top-1 必须精确锚定 primary top-1，证明 adapter 理解了该题基本语义，才采纳其新颖候选。

### Trick 4：演示完备 + 唯一解约束的“任务无关”符号专家群
这一系列专家共享一条黄金准则：**ID-blind（不硬编码题号）、Demonstration-Complete（必须在所有训练 demo 上 100% 精确重建，否则直接 `Abstain` 弃权）、Uniqueness（必须存在唯一解，歧义即弃权）**。

1. **Horizontal Framed-Object 语义专家**（[arc2_horizontal_motion_expert.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_horizontal_motion_expert.py)）
   - 识别带纯色边框与单一内部填充色的矩形框架对象，从 demo 中反推“按边框颜色决定向左/向右压缩靠拢”的规则，并在全部 demo 上做精确回放验证。
   - 实机 Evgen A/B 迁移验证中，在普通池化选择器丢失 `b5ca7ac4_0` 后将其精准捞回，8 个 panel 零损失。
2. **Connector Assembly 刚体拼接专家**（[arc2_connector_assembly_expert.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_connector_assembly_expert.py)）
   - 针对“多个离散色块通过共享连接点颜色拼合成单一刚体”的几何题：以最大实心非连接矩形所在块为锚点固定，对剩余块做有界约束搜索（每个连接点恰与另一块的连接点重合，非连接点绝不重叠）。
   - 仅当每个 demo 都有且仅有一个精确装配解时才触发。
3. **2x2 Code-Pack 多联骨牌密铺专家**（[arc2_code_pack_expert.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_code_pack_expert.py)）
   - 自动检查总面积是否为完全平方数且边长 ≤ 30，枚举全局镜像 + 4 方向旋转（`_orientations`），带节点上限（`max_nodes=200_000`）回溯搜索唯一密铺方案（发现 `len(results) >= 2` 立即剪枝并因不唯一而弃权）。
4. **Exact-Rule Union 唯一覆盖层**（[arc2_exact_rule_attempt2_overlay.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-2/src/arc2_exact_rule_attempt2_overlay.py)）
   - 汇总多种精确规则库的输出，通过 `_prediction_groups` 按网格 JSON 去重：仅当所有命中的规则**达成唯一一致（`len(groups) == 1`）**且不同于 `attempt_1` 时，才写入 `attempt_2`；并内置 `time_budget_seconds=180.0` 防超时。

### Trick 5：CRC32 确定性稳定种子（消除 `PYTHONHASHSEED` 漂移）
- **源码**：`build_arc2_koushik_v1_astra_stable_seed_candidate.py`、`build_arc2_koushik_object_union_stable_seed_candidate.py`
- **细节**：公开基线在增强打分（scoring augmentation）中使用了 Python 内置 `hash(bk)` 生成随机种子。由于 Python 每次进程启动都会随机化 `PYTHONHASHSEED`，导致同一份代码在不同运行间增强采样剧烈抖动。改为 `zlib.crc32` 确定性哈希后，彻底消除了进程级非确定性噪声。

---

## 三、经实证淘汰的“伪 Tricks”（保留作负面证据）

| 被淘汰路线 | 表面收益 | 淘汰原因 |
| --- | --- | --- |
| **高法定人数像素合成（Pixel Supermajority / Hedge）** | 冻结 Woguoat 池拉高至 `39.8333` | 实机 Evgen A/B 迁移失败（`3dc255db_0` / `4c7dc4dd_0` 均未复现），反而把错网格改成另一个错网格 |
| **Staged LOO 微调** | 理论提升泛化 | 在 source-bound 8 题控制组上从 `62.5` 掉到 `58.3333`，改用 no-LOO |
| **简单 DSL / LOO-DSL / Verified-Geometry** | 公开标题宣称 `33.89~35.9` | 独立压力测试 `LOO_verified=0`，命中题全部已被 Qwen TTT 或现有 exact-rule union 覆盖，净增益为 `0` |
| **像素级 ExtraTrees / RandomForest** | 40~67 题训练集 demo 100% 拟合 | 评估集留出输出精确率为 `0`（严重过拟合像素坐标） |
