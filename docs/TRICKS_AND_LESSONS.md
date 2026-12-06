# ARC Prize 2026 双赛通用工程 Tricks 与反面教训总览

本文档从代码实现出发，提炼本工作区在 **ARC-AGI-2** 与 **ARC-AGI-3** 两场竞赛中沉淀下来的**跨赛通用工程 Tricks**、**架构设计模式**以及**经实验证伪的反面教训**。各场比赛的算法细节见对应子目录的专题解读：

- ARC-AGI-2 深度解读：[arc-prize-2026-arc-agi-2/TRICKS.md](../arc-prize-2026-arc-agi-2/TRICKS.md)
- ARC-AGI-3 深度解读：[arc-prize-2026-arc-agi-3/TRICKS.md](../arc-prize-2026-arc-agi-3/TRICKS.md)

---

## 一、跨赛通用的 6 个核心工程 Tricks

### 1. 程序化构建 Notebook + 锚点精确替换（Builder + Anchor Patching）
在 Kaggle 竞赛中手工改 `.ipynb` 极易引入隐藏状态、单元格漂移或不可复现的 diff。本项目全部核心候选均采用 **`build_*_candidate.py` 脚本程序化生成**：
- 通过 `_replace_once(text, before, after)` 强断言补丁锚点在源 notebook 中**恰好出现一次**，防止静默误替换或版本漂移。
- 生成前固定校验上游 control notebook 的 **SHA-256 哈希**，确保 treatment 与 control 之间只存在预期的单变量差异（例如 ARC-AGI-3 的 `exact23_startup_safe` 精确锁定只修改 Cell 4 和 Cell 20）。
- 使用 `%%writefile` 将模块化 `.py` 源码自动注入 notebook 单元格，并调用 Python 内置 `compile(..., "exec")` 在本地静态编译检查语法错误，清空 `execution_count` 和 `outputs`。

### 2. 双模式导入兼容（Package + Kaggle Top-Level Fallback）
很多核心模块同时要支持：
1. 本地 `pytest`（以 `from src.xxx import ...` 或相对导入运行）；
2. Kaggle 运行时（通过 `%%writefile` 写入 `/kaggle/working/` 顶层目录直接导入）。

代码中普遍采用 `try ... except ImportError` 双导入兜底，保证**同一份 `.py` 文件既是本地可测源码，也是线上单文件注入模块**，杜绝“本地改了一份、notebook 里忘了同步”的经典事故。

### 3. Fail-Open 容错 + Fail-Closed 校验（不对称安全设计）
- **线上运行时 Fail-Open**：所有新增外挂层（ARC2 的规则/语义/Astra 专家、ARC3 的 `solved_level_memory` 与 `hypothesis_probe` 安装钩子）都包裹异常捕获与独立时间预算（如 `time_budget_seconds=180/300`）。一旦超时或异常，静默退回基线输出，绝不拖垮整场 Kaggle 计分运行。
- **契约与发布前 Fail-Closed**：
  - 本地 `validate_*_candidate.py` 对 notebook 字节数（<1 MB）、metadata 私有离线配置、哈希锚点、模块注入次数、schema 合法性做硬门禁；
  - ARC3 的 `hypothesis_probe` 与 `prediction_gate` 在运行时对模型输出格式/单步动作契约做 Fail-Closed 拦截（不合法直接拒执，不消耗付费环境动作）。

### 4. 基础设施加固与提分机制严格解耦
在 [PROJECT_PRINCIPLES.md](PROJECT_PRINCIPLES.md) 中明确确立：**启动超时保护、挂载兜底、日志诊断、哈希锁定只降低掉分/0 分风险，不等同于算法提分**。
- ARC-AGI-3 专门把启动超时修复做成独立的 `exact23_startup_safe` 控制组实验，不与 prompt/memory 改动混在一起；
- ARC-AGI-2 专门把 `hash()` 改成 `CRC32` 稳定种子做成单变量对照，不与专家层混测。

### 5. 离线冻结池回放 + 零损失（Zero-Loss）与多 Panel 交叉验证
Kaggle 线上 GPU 额度昂贵且存在显著随机波动（同一 notebook 版本间可波动数分）。项目建立了一套低成本本地防过拟合验证体系：
- **ARC-AGI-2**：在冻结的 120 题 / 172 输出 / 4,548 样本池上回放选择器与专家叠加，并同步在 7~8 个独立/变换/多随机种子 panel 上检验，要求**零已知损失（0 regressions）** + 成对 Bootstrap 置信区间显著为正。
- **ARC-AGI-3**：构建 5,998 个可回放事件锚点库与 17/8 游戏不重叠（game-disjoint）固定划分，要求分组 CV、固定 split 与完整游戏仿真三者方向一致才允许晋级。

### 6. 环境变量热开关（Zero-Code Control/Treatment A/B）
ARC3 的 memory、probe、predgate 与 ARC2 的专家层均通过环境变量（如 `ARC3_SOLVED_LEVEL_MEMORY=0/1`、`ARC3_PREDICTION_GATE=0/1`、`ARC3_SERVER_STARTUP_TIMEOUT_S`）控制开关，使同一份代码能够一键切换 control 与 treatment，并输出独立 JSON 诊断回执（`*_diagnostics.json` / `*_status.json`），方便事后精准归因。

---

## 二、两场比赛沉淀的关键反面教训（避坑指南）

这些经过真实实验证伪的路线，往往比正结果更有参考价值：

1. **代理指标上涨 ≠ 真实任务提分**
   - ARC3 中多个学习型排序器（如 19 特征 listwise 点击排序器、部分树模型）在离线代理指标上表现亮眼，但放入完整游戏策略或留一游戏交叉验证（LOGO CV）后反而掉分（top-1 仅 `15.4%` vs 规则启发式 `32.0%`）。
2. **候选召回率（Recall）必须先于排序器（Ranker）审计**
   - ARC3 审计发现纯连通域中心点击仅覆盖 `17.58%` 的真实路线点击；在召回率不足的候选集上训练再强的排序器也无法转化为分数。
3. **跨调度/跨模型池的“伪迁移”陷阱**
   - ARC2 中高赞激进分支（`high-quorum pixel synthesis` + `secondary dual-metric hedge`）在冻结 Woguoat 池上拉高到 `39.8333`，但在真实 Evgen A/B 调度实机验证时完全未迁移，反而产生无效改动，最终被果断降级。
4. **不要把神经网络已经会做的简单规则塞进混合系统**
   - ARC2 审计表明，简单 DSL 规则集虽能 100% 精确解出部分样例，但在实机 Qwen TTT 上基线本身就是 `6/6`，叠加后净增益为 `0`，徒增系统复杂度。
5. **警惕单次高分公开 Notebook 的方差与左尾灾难**
   - ARC3 中 `AGI Boys v83` 曾拿过 `35.35`，但源码完全一致的 `v86` 因模型加载超过 `720s` 超时直接拿了 `0.00`；实测 31 次加载时间有 `26/31` 超过 `720s`（最长 `2479s`）。消除左尾故障比微调 prompt 更具确定性收益。
