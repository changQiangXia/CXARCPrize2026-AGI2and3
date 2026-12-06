# ARC-AGI-3 核心算法与工程 Tricks 深度解读

ARC-AGI-3 是交互式网格环境探索赛（评价标准结合**通关数**与**动作效率 RHAE**，在受限推理时间与动作预算内探索未知游戏规则）。本解读基于 `arc-prize-2026-arc-agi-3/src/` 下的实际实现源码，拆解本项目沉淀的核心 Tricks。

---

## 一、基础设施级 Trick：消除“启动超时 0 分”的左尾灾难

### Trick 1：Exact23 最小侵入启动加固 + Live Start RESET 猴补丁
- **源码**：[build_arc3_agi_boys_v83_startup_safe_candidate.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/build_arc3_agi_boys_v83_startup_safe_candidate.py)
- **痛点**：高分公开血统 `AGI Boys v83`（`35.35`）在同一份代码的 `v86` 运行中拿了 `0.00`，根因是模型加载耗时超过了 `720s` 硬超时。本地统计 31 次远程日志模型就绪时间：中位数 `1357s`、最大值 `2479s`，**26/31 次都超过了原本的 `720s` 限制**。
- **实现细节**：
  1. **严格保真（Exact23）**：完整保留原 notebook 23 个 cell、prompt、调度公式、10-stream 并发与动作策略，**仅修改 Cell 4 和 Cell 20**。
  2. **放宽启动宽限期**：通过 `_replace_once` 精确将 `SERVER_STARTUP_TIMEOUT` 与 `ARC3_HTTP_RETRY_INITIAL_SECONDS` 提升至 `3300s`（相对实测最大值留出约 `821s` 余量），网关等待 `_wait_for_gateway` 提升至 `3600s`。
  3. **Live Start RESET 重试猴补丁（`_gw_make_with_retry`）**：在真实计分模式下包装 `arc_agi.Arcade.make`，若首次初始化 `observation_space is None`，复用同一个 `env` 对象重试 `env.reset()` 最多 4 次（间隔 `5s`），避免新建重复环境或直接关闭共享计分卡。

---

## 二、记忆与上下文管理 Tricks

### Trick 2：Cache-Safe Solved-Level Memory-v3（已计分 `30.23` 核心组件）
- **源码**：[solved_level_memory.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/solved_level_memory.py)
- **痛点**：长局探索中上下文窗口会被截断（context trim/drain），导致 Agent 忘掉前面关卡已经总结出的核心游戏机制（如按键映射、胜负条件、机关交互）。
- **实现细节**：
  1. **只记成功轨迹，重置自动清空**：`level_actions()` 在提取某关动作序列时，遇到 `RESET` 立即清空前序失败动作，只保留真正通关的那一次干净序列。
  2. **兼容推理链字段提取**：`message_text()` 统一兼容 `content`、`reasoning_content`、`reasoning` 三种模型返回格式，自动抽取模型自己总结的规则结论。
  3. **严格字符预算与滚动窗口**：通过 `MemoryConfig` 限制 `full_levels=3`、`max_actions=30`、`reasoning_chars=900`、`rule_chars=600`、`max_block_chars=8000`，防止记忆块反噬上下文，同时保持前缀缓存友好（cache-safe）。
  4. **消融三角设计（H71/H76/H77/H78）**：将记忆拆分为 `full` / `rule-only` / `no-reasoning` / `off` 四个严格单变量分支，量化规则摘要 vs 动作轨迹 vs 推理尾部的各自贡献。

---

## 三、交互决策与防卡死 Tricks

### Trick 3：Trigger-Only 假设探针 + “单步动作契约” Fail-Closed 拦截
- **源码**：[arc3_hypothesis_probe.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/arc3_hypothesis_probe.py)
- **核心思想**：**平时完全不打扰模型，只在可观测的“失控节点”介入强制复盘**。
- **三大触发器**：
  1. **上下文耗尽（Context Drain）**：刚发生上下文裁剪时注入决策重置块；
  2. **持续内部循环（Persistent Cycle）**：在关卡至少执行 8 步后，连续 4 次观测到相同内部棋盘周期（`cycle_min_actions=8`, `cycle_confirmations=4`）；
  3. **长期无进展（No-Progress）**：连续 50 步未过关（`no_progress_actions=50`），且每关最多触发 2 次（`max_probes_per_level=2`），防止过度干预。
- **单步动作契约（One-Action Contract）**：
  - 在检查点回合，注入 `=== DECISION RESET: UNCERTAINTY CHECKPOINT ===` 决策重置块，并**硬性限制模型本回合最多只能执行 1 个环境动作**（违反即抛出 `ProbeConstraintError` 拦截），强迫模型先观察单步反馈再继续批量规划，并把上一次检查点动作的实际结果回传给下一次检查点（`probe_feedback_enabled=True`）。

### Trick 4：确定性网格证据提取、HUD 过滤与动作效应表
- **源码**：[arc3_state_evidence.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/arc3_state_evidence.py)
- **实现细节**：
  1. **内部区域裁剪与大跨度 HUD 过滤**：`_interior()` 剥离外框，过滤掉占跨度过大的 HUD/状态栏色块，再用 BFS 枚举所有 4 邻域颜色连通域（`_components_for_color`），提取精确像素数、包围盒与二进制形状指纹，总量严格压在 `1,600` 字符以内。
  2. **滚动 32 步动作效应表（Action Effect Table）**：自动编译最近 32 次状态转移，归类每个控制键/点击是“稳定移动 / 无效 no-op / 仅改 HUD / 状态依赖混合效应”，并从稳定移动中**自动推断尚未尝试的反方向控制键**（标记为假设而非指令）。
  3. **点击续行与 `INTERACT` 门控（Modal Arbitration）**：
     - 摒弃“盲目点击最大物体”，改为全组件枚举 + 紧凑边缘物体支持 + 空间重复点击续行 + 唯一同色同形后继点击；
     - 引入 `INTERACT` 门控：仅当状态安全且无 `INTERACT` 可用时，才允许重复点击优先于方向键兜底（将 623 个公开检查点的 rank-1 规范状态命中率从 `24.6%` 提升到 `39.8%`，1,298 个连续点击窗口命中从 `237` 升至 `315` 且零回归）。

### Trick 5：代码级预测门禁与逐步验错停批（Prediction Gate）
- **源码**：[build_arc3_predgate_candidate.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/build_arc3_predgate_candidate.py)（封装 `arc3_prediction_gate.py`）
- **痛点**：统计显示两套真实运行中约 `94.8%` 的付费动作都发生在多步批量计划（multi-step batch）里。一旦模型的前提假设错了，一整批动作都会白白烧掉动作预算。
- **实现细节**：
  - 要求每个付费动作必须附带可由代码自动判定的可见结果预测；
  - 在消耗第一个付费动作前，先一次性解析整批预测（格式缺失/错误直接拒执，不花环境步数）；
  - **逐步执行、遇错即停（Stepwise Stop-on-Mismatch）**：一旦某一步的实际帧变化与预测不符，立即中止剩余队列，把控制权交回模型修正理论。

### Trick 6：早期分叉探索（Action-8 Early Fork）+ 有界首关重试（Level-1 Retry）
- **源码**：[arc3_early_fork_probe.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/arc3_early_fork_probe.py)、[arc3_level1_retry_probe.py](file:///root/autodl-tmp/arc-prize-2026-arc-agi-3/src/arc3_level1_retry_probe.py)
- **实现细节**：
  - **Early Fork**：在 Level 1 执行完前 8 步后，强制模型列出两个竞争假设并执行 1 步**最具区分度的试探动作**；仅当该试探为 no-op 或仅改 HUD 时允许重试一次。
  - **Level-1 Retry**：当首关陷入僵局达到阈值（如 140 步）时，触发一次性显式 `RESET` 重开（已在 25/25 公开原生引擎上验证 `RESET` 能 100% 精确还原初始帧且不跳关），在 Tufa 25×20 代理评估上将首关覆盖率从 `12.40` 提升到 `15.35`（`+23.8%`）。

---

## 四、经实证淘汰的“伪 Tricks”（保留作负面证据）

| 被淘汰路线 | 问题与实证数据 |
| --- | --- |
| **H84 Click-Guard（计分提交 `57815385`）** | 公开分跌至 `22.47`（低于基线 `30.23`），已明确否决 |
| **19 特征 Listwise 学习型点击排序器** | 留一游戏交叉验证（LOGO）top-1 仅 `15.4%`，远低于规则启发式兜底的 `32.0%` |
| **Top-8 物体组件提示（P3 Perception Hint）** | 在 182 个真实路线点击上精确命中仅 `2.75%`（within-2 仅 `14.84%`），噪声大于收益 |
| **无约束“上次点击优先”策略** | 在原生 Skyfall 审计上导致规范状态命中率从 `42/95` 下降到 `37/95` |
| **缓存版 Form-D1 调度公式** | 虽精确复现了单次公开高分，但匹配 6 小时仿真反而少解 `2.91` 关 |
