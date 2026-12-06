# ARC-AGI-3 竞赛资产说明

目录位置：`/root/autodl-tmp/arc-prize-2026-arc-agi-3`

本目录保存 Kaggle **ARC Prize 2026 - ARC-AGI-3** 的全部源码、评测回归测试、微调模型、公开基线档案、候选 Kaggle notebook、远程运行日志与研究分析。全部 103 个候选 kernel 原位保留，下方按角色分层索引。

> **最终成绩**：🥉 **Bronze Medal（铜牌）** ｜ Private LB **`34.17`** ｜ 排名 **410 / 4,923**（Top 8.3%，▲ 490）｜ 共 **8** 次提交

---

## 核心方案分层索引

### 一、已计分提交与核心候选（Scored & Core Candidates）

| 角色 | Kernel 目录 | 核心机制 | 关键证据 |
| --- | --- | --- | --- |
| **最佳已计分提交** | `kaggle_kernels/candidate_duck_memory/` | Franzen/Duck 基线 + solved-level memory-v3 | submission `57567132` 公开分 **`30.23`**（记录排名 `650/4770`）；10 dev games 全跑通，47 solved levels |
| **启动可靠性主线（AGI Boys v83）** | `kaggle_kernels/arc3_agi_boys_v83_exact23_startup_safe/` | exact 23-cell AGI Boys v83（历史公开 35.35 血统），仅修改 Cell 4/20 将启动与网关超时放宽至 3300s/3600s 并加 RESET 重试 | 覆盖 31 次实测最大加载时间（2479s），消除 720s 超时 0 分左尾风险；回归测试 `785 passed` |
| **exact23 严格对照组** | `kaggle_kernels/arc3_agi_boys_v83_exact23/` | AGI Boys v83 逐 cell 精确复刻控制组 | 与 `startup_safe` 构成最干净的启动可靠性 A/B |
| **已计分早期基线** | （历史基线提交 `57514138`） | 早期 Duck 基线 | 公开分 **`25.78`** |
| **已淘汰计分实验** | H84 click-guard 分支 | 点击保护实验 | submission `57815385` 公开分 **`22.47`**（已明确否决） |

### 二、重点机制探索分支（Key Research Candidates）

- `kaggle_kernels/candidate_duck_memory_hypothesis_probe/`：trigger-only 假设探针（上下文耗尽/持续循环/无进展时触发，含组件证据与点击续行，`163/163` 测试通过）。
- `kaggle_kernels/arc3_length_stub_scoring_prompt/`（H71）：startup-hardened memory-v3 + length retry + dead-reasoning stub + 评分节奏 prompt（及配套 H76/H77/H78 memory 消融三角）。
- `kaggle_kernels/candidate_duck_memory_fork_retry_stack/`：action-8 goal fork + action-140 one-shot retry 2x2 因子栈（`198/198` 测试通过）。
- `kaggle_kernels/candidate_duck_memory_predgate/`：强制代码校验预测门禁（`105/105` 测试通过）。
- 其余 `kaggle_kernels/*` 目录均为调度器模拟、memory 消融、点击排序器与公开 notebook 审计分支（保留作完整实验证据）。

---

## 目录结构说明

| 子目录 | 大小 | 用途 |
| --- | ---: | --- |
| `models/` | ~15 GB | Qwen3-1.7B action advisor / counterfactual direction merged & LoRA 模型、ExtraTrees/direction 树模型 |
| `remote_outputs/` | ~8.2 GB | 74 组 Kaggle 远程运行完整日志、事件流与请求轨迹 |
| `external/` | ~5.3 GB | 外部公开基准代码、历史轨迹与参考工具 |
| `kaggle_datasets/` | ~3.6 GB | 打包上传 Kaggle 的模型与辅助代码数据集 |
| `artifacts/` | ~1.2 GB | 本地评测与离线回放中间产物 |
| `research/` | ~122 MB | 事件锚点库（5,998 anchors）、状态回放、启动分布统计与实验决策报告 |
| `input/` | ~92 MB | 官方公开游戏环境与评测输入 |
| `kaggle_kernels/` | ~87 MB | 103 个候选与对照 Kaggle notebook 工程 |
| `datasets/` | ~69 MB | 本地构造的 SFT / counterfactual / summary 训练评测数据集 |
| `src/` | ~18 MB | 435 个源码模块（本地回放引擎、调度器仿真、候选构建器、静态校验器、记忆与探针模块） |
| `tests/` | ~6.5 MB | 247 个测试文件（含 785+ 用例完整回归集） |
| `public_notebooks/` | ~1.1 MB | 归档的公开高分 notebook 源码 |
| `data/` | ~980 KB | 局部结构化元数据 |
| `logs/` | ~264 KB | 本地运行日志 |
| `configs/` / `scripts/` | ~24 KB | 配置文件与运行脚本 |

---

## 推荐阅读顺序

1. [TRICKS.md](TRICKS.md)（启动加固、记忆层、假设探针与点击门控 Tricks 源码解读）
2. `research/ARC3_AGI_BOYS_V83_STARTUP_SAFE_20261031.md`（v83 启动可靠性主线与证据）
3. `research/ARC3_AGI_BOYS_SOLVED_MEMORY_V3_CANDIDATE_20261031.md`（memory-v3 候选说明）
4. `research/ARC3_MEMORY_ABLATION_TRIANGLE_20261029.md`（H71/H76/H77/H78 消融设计）
5. `../docs/RELEASE_CHECKLIST.md`（完整验证清单与已计分记录）
