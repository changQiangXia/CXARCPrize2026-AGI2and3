# ARC Prize 2026 双赛资产库（ARC-AGI-2 & ARC-AGI-3）

本工作区（`/root/autodl-tmp`）集中归档了 Kaggle **ARC Prize 2026** 两场竞赛的完整工程、实验、模型与研究资产。所有历史实验均按原路径保留，不破坏既有脚本引用；核心最终方案与历史探索通过本索引与各赛目录 `README.md` 清晰分层。

---

## 目录总览

```text
/root/autodl-tmp/
├── README.md                          # 本文档：双赛资产总入口
├── DIRECTORY_STRUCTURE.md             # 完整目录演进与资产登记说明
├── docs/                              # 双赛共享治理、原则、复盘与过程记录
│   ├── TRICKS_AND_LESSONS.md          # 双赛通用工程 Tricks 与反面教训总览
│   ├── PROJECT_PRINCIPLES.md          # 双赛共享实验原则与评审门禁
│   ├── MODEL_TRAINING_POLICY.md       # 模型训练与算力串行约束
│   ├── CANDIDATES_STATUS.md           # 候选方案全量时间线快照
│   ├── RELEASE_CHECKLIST.md           # 发布、验证与提交核对清单
│   ├── SKILL_TRANSFER_DEEP_PASS_20261101.md
│   └── LOCAL_CANDIDATE_FREEZE_20261030.json
├── arc-prize-2026-arc-agi-2/          # 竞赛 1：ARC-AGI-2（约 16 GB，详见子目录 README.md）
├── arc-prize-2026-arc-agi-3/          # 竞赛 2：ARC-AGI-3（约 34 GB，详见子目录 README.md）
├── models/                            # 共享基础模型权重（约 15 GB）
│   └── qwen2_5_coder_7b_instruct/     # Qwen2.5-Coder-7B-Instruct 基础模型
└── data/                              # 共享辅助数据
    └── discussions.db                 # Kaggle 讨论区本地数据库（324 KB）
```

> **外部系统盘资产登记（保持原位未移动）**
> - `/root/arc2_artifacts/`（约 `4.9 GB`）：ARC-AGI-2 阶段为避免占满数据盘而存放于系统盘的大体积产物，包含 `models/`（4.0 GB，含 D4 rank-256 adapter 等）、`datasets/`（852 MB，full-D4 / D4 perm1 等）、`runs/`（81 MB）、`remote_outputs/`、`runtime_smoke/`、`panels/` 与公开 kernel 备份。

---

## 双赛最终成绩与核心方案速览

| 竞赛 | 最终 Private 排名 | 奖牌 | Private 分数 | 提交次数 | Shake-up |
| --- | --- | --- | ---: | ---: | --- |
| **ARC-AGI-3** | **410 / 4,923**（Top 8.3%） | 🥉 **Bronze Medal** | **34.17** | 8 | ▲ +490 |
| **ARC-AGI-2** | **1,147** | — | **23.33** | 3 | ▼ -876 |

### 1. ARC-AGI-2（`arc-prize-2026-arc-agi-2/`）

- **最终成绩**：Private LB **`23.33`**，排名 **1,147**（▼ 876，共 3 次提交；历史公开计分参考 `57568963` = `29.03`）。
- **主推最终方案（Safe Primary）**：
  - `kaggle_kernels/candidate_arc2_evgen_structural_semantic/`
  - 基于 Evgen V21 双 pass，结合 structural + `3/4` consensus3 选择器、horizontal framed-object semantics、Astra、exact-rule union、connector 与 2x2 code-pack（全部仅作用于 `attempt_2` 且 fail-open）。
  - 冻结 120 题本地参考分：**`38.3333 / 120 = 31.9444%`**（8 个独立 panel 零已知损失）。
- **已验证备选（Validated Fallbacks）**：
  - `kaggle_kernels/candidate_arc2_evgen_structural_sparse/`（本地参考 `37.3333/120 = 31.1111%`）
  - `kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`（已完成线上 dev 端到端验证）
- **高上限挑战者（High-Upside Challenger）**：
  - `kaggle_kernels/candidate_arc2_lux_expert_composite/`（Lux 半成本双 pass + 全套专家）
- **核心决策文档**：
  - `arc-prize-2026-arc-agi-2/research/ARC2_CANDIDATE_DECISION_20261102.md`
  - `arc-prize-2026-arc-agi-2/research/ARC2_STRUCTURAL_SEMANTIC_20261102.md`
  - `arc-prize-2026-arc-agi-2/research/ARC2_FINALIST_DECISION_20261102.md`

详见：[arc-prize-2026-arc-agi-2/README.md](arc-prize-2026-arc-agi-2/README.md)

---

### 2. ARC-AGI-3（`arc-prize-2026-arc-agi-3/`）

- **最终成绩**：🥉 **Bronze Medal（铜牌）**，Private LB **`34.17`**，排名 **410 / 4,923**（Top 8.3%，Private 阶段大幅上升 **▲ 490** 名，共 8 次提交）。
- **历史公开计分快照**：
  - `57567132`（`candidate_duck_memory`）：公开得分 **`30.23`**（记录排名 `650/4770`）
  - `57514138`：公开得分 **`25.78`**
  - `57815385`（H84 click-guard，已淘汰）：公开得分 **`22.47`**
- **核心候选方案**：
  - **已计分主线**：`kaggle_kernels/candidate_duck_memory/`（solved-level memory-v3）
  - **启动可靠性主线（AGI Boys v83 血统）**：`kaggle_kernels/arc3_agi_boys_v83_exact23_startup_safe/`（仅改 Cell 4/20，解决 720s 模型加载超时左尾风险，回归测试 `785 passed`）
  - **机制探索候选**：
    - `kaggle_kernels/candidate_duck_memory_hypothesis_probe/`（trigger-only 假设探针 + 点击续行，`163/163` 测试通过）
    - `kaggle_kernels/arc3_length_stub_scoring_prompt/`（H71：startup-hardened + length retry + 评分节奏 prompt）
    - `kaggle_kernels/candidate_duck_memory_fork_retry_stack/`（action-8 fork + action-140 retry 组合栈）
- **核心决策文档**：
  - `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_V83_STARTUP_SAFE_20261031.md`
  - `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_SOLVED_MEMORY_V3_CANDIDATE_20261031.md`
  - `docs/RELEASE_CHECKLIST.md`

详见：[arc-prize-2026-arc-agi-3/README.md](arc-prize-2026-arc-agi-3/README.md)

---

## 资产规模统计

| 位置 | 占用空间 | 主要内容 |
| --- | ---: | --- |
| `arc-prize-2026-arc-agi-2/` | ~16 GB | 59 个 kernel、296 个源码文件、130 个测试、14 GB 本地模型、1.8 GB Kaggle 数据集 |
| `arc-prize-2026-arc-agi-3/` | ~34 GB | 103 个 kernel、435 个源码文件、247 个测试、15 GB 模型、8.2 GB 远程日志、5.3 GB 外部资产 |
| `models/` | ~15 GB | `qwen2_5_coder_7b_instruct` 共享基础权重 |
| `data/` | 324 KB | `discussions.db` |
| `docs/` | 412 KB | 双赛共享治理、状态与清单文档 |
| `/root/arc2_artifacts/`（系统盘） | ~4.9 GB | ARC-AGI-2 外置模型（4.0 GB）、D4 数据集（852 MB）及运行缓存 |

---

## 本地测试与复现入口

在对应比赛目录下运行 `pytest` 即可执行单元测试与候选静态校验：

```bash
# ARC-AGI-2
cd /root/autodl-tmp/arc-prize-2026-arc-agi-2 && pytest

# ARC-AGI-3
cd /root/autodl-tmp/arc-prize-2026-arc-agi-3 && pytest
```
