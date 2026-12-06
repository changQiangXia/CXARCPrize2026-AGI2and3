# ARC-AGI-2 竞赛资产说明

目录位置：`/root/autodl-tmp/arc-prize-2026-arc-agi-2`

本目录保存 Kaggle **ARC Prize 2026 - ARC-AGI-2** 的全部代码、验证测试、本地微调模型、候选提交 notebook、远程 dev 运行记录及研究报告。所有 59 个候选 kernel 均原位保留，下方按角色清晰分层。

> **最终成绩**：Private LB **`23.33`** ｜ 排名 **1,147**（▼ 876）｜ 共 **3** 次提交

---

## 核心方案分层索引

### 一、主推最终方案与已验证备选（Finalists & Validated Fallbacks）

| 角色 | Kernel 目录 | 核心机制 | 关键证据 |
| --- | --- | --- | --- |
| **Safe Primary（首选主候选）** | `kaggle_kernels/candidate_arc2_evgen_structural_semantic/` | Evgen V21 双 pass + structural/consensus3 + horizontal semantics + Astra + exact-rule + connector + code-pack（均仅改 `attempt_2`、fail-open） | 冻结 120 题参考 `38.3333/120 = 31.9444%`，8 个独立 panel 零已知损失；实机 A/B 恢复 `b5ca7ac4_0` |
| **Validated Fallback 1** | `kaggle_kernels/candidate_arc2_evgen_structural_sparse/` | 同上（不含 horizontal semantics） | 冻结 120 题参考 `37.3333/120 = 31.1111%`，7 个 panel 零损失，A/B smoke `2/2` |
| **Validated Fallback 2** | `kaggle_kernels/candidate_arc2_evgen_consensus_sparse/` | Evgen V21 + 既有 consensus + sparse experts | 远程 dev `COMPLETE`（120/172 schema valid，4 exact changes，零损失） |
| **High-Upside Challenger** | `kaggle_kernels/candidate_arc2_lux_expert_composite/` | Lux 半成本双 pass + structural/consensus3 + 全套专家 | A/B smoke `2/2`，Pass B 补齐 `c7`，静态验证全通过 |
| **已计分基线提交** | `kaggle_kernels/candidate_nvarc_adaptive/` 等早期血统 | NVARC 自适应 TTT 基线 | submission `57568963` 公开分 `29.03` |

### 二、对照 / 影子 / 备选探索分支（Shadow & Research Arms）

- `kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`：激进影子分支（含 synthetic pixel guard，Woguoat 池 `39.8333`，但实机 Evgen 调度下未迁移，已降级）。
- `kaggle_kernels/candidate_arc2_lux_structural/`：Lux 半成本调度纯对照组（不含专家层）。
- `kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`：anchored D4 adapter 路线（远程 dev 链路跑通但未触发 adapter 分支，降为 fallback）。
- `kaggle_kernels/candidate_arc2_koushik_object_union_stable_seed/`：Koushik/Astra/V23 + CRC32 稳定种子挑战者。
- 其余 `kaggle_kernels/*` 目录均为迭代过程中的单变量消融、公开基线复现与历史候选（保留作可复现证据）。

---

## 目录结构说明

| 子目录 | 大小 | 用途 |
| --- | ---: | --- |
| `models/` | ~14 GB | `qwen3_4b_grids15_sft139`（13 GB）、`arc2_global_meta_sft_rank256`（1 GB）、`arc2_nabidnur_sft4000_steps2000_rank256`（1 GB） |
| `kaggle_datasets/` | ~1.8 GB | 打包上传 Kaggle 的依赖/模型/代码数据集 |
| `research/` | ~446 MB | 决策矩阵、公开情报、独立 panel 回放结果与实验预注册方案 |
| `kaggle_kernels/` | ~52 MB | 59 个候选与对照 Kaggle notebook 工程 |
| `remote_outputs/` | ~57 MB | 远程 Kaggle dev 输出与下载的日志；`dev_runs/` 下统一归档了原散落于工作区根目录的 8 个 `arc2_*` dev watch/运行目录 |
| `src/` | ~8.3 MB | 296 个源码模块（候选构建器、静态校验器、选择器、符号/规则专家、评测与回放脚本） |
| `input/` | ~7.1 MB | 竞赛官方输入数据（training / evaluation / test） |
| `tests/` | ~2.3 MB | 130 个测试文件（核心模块单测与候选发布回归测试） |
| `logs/` | ~1.6 MB | 本地训练与验证日志 |
| `scripts/` | ~128 KB | 远程 dev 监控与辅助执行脚本 |
| `submissions/` | ~332 KB | 本地生成的验证提交样例（`symbolic_eval.json`） |
| `configs/` | 4 KB | 实验配置文件 |

> **关联外部目录**：`/root/arc2_artifacts/`（4.9 GB，位于系统盘）保存了 D4 rank-256 adapter、full-D4 / D4 perm1 数据集与部分确认实验产物。

---

## 推荐阅读顺序

1. [TRICKS.md](TRICKS.md)（核心算法、选择器与符号专家 Tricks 源码解读）
2. `research/ARC2_CANDIDATE_DECISION_20261102.md`（最终候选决策矩阵）
3. `research/ARC2_STRUCTURAL_SEMANTIC_20261102.md`（主推方案详细验证报告）
4. `research/ARC2_FINALIST_DECISION_20261102.md`（入围方案横向对比）
5. `../docs/CANDIDATES_STATUS.md`（完整迭代日志）
