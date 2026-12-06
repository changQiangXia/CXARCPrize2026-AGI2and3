# 当前目录结构说明

工作区根目录：`/root/autodl-tmp`

这个目录用于在当前服务器上分别管理两个 Kaggle 竞赛的数据、推理候选、
微调实验和提交文件。

文档更新时间：`2026-12-06`（资产整理归档）。

## 最新整理说明（2026-12-06 UTC+8）

在不删除核心资产、不破坏历史实验原位路径的前提下，完成以下目录归档：

- **新增导航入口**：新增顶层 `README.md`、以及 `arc-prize-2026-arc-agi-2/README.md` 与 `arc-prize-2026-arc-agi-3/README.md`，明确区分核心最终方案与历史实验。
- **根目录文档归拢**：将原根目录的 6 份共享治理/状态文档（`PROJECT_PRINCIPLES.md`、`MODEL_TRAINING_POLICY.md`、`CANDIDATES_STATUS.md`、`RELEASE_CHECKLIST.md`、`SKILL_TRANSFER_DEEP_PASS_20261101.md`、`LOCAL_CANDIDATE_FREEZE_20261030.json`）统一移入 `docs/`。
- **散落运行目录归位**：将原散落在根目录的 8 个 ARC-AGI-2 远程 dev 监控与运行目录（`arc2_*_dev_watch`、`arc2_adapter_dev_failure`、`arc2_evgen_dev_success`）统一归位至 `arc-prize-2026-arc-agi-2/remote_outputs/dev_runs/`。
- **缓存与冗余清理**：清理了 `.pytest_cache/`、`__pycache__/`、`unsloth_compiled_cache/`、根目录 2 个 0 字节 launcher 日志，以及 `arc-prize-2026-arc-agi-2/exact_rule_attempt2_overlay.py`（与 `src/arc2_exact_rule_attempt2_overlay.py` 完全一致的重复副本）。
- **大体积共享与外置资产**：`models/qwen2_5_coder_7b_instruct`（15 GB）、`data/discussions.db` 与系统盘 `/root/arc2_artifacts/`（4.9 GB）均保持原位不动并在 `README.md` 中登记。

---

## 历史增量记录（2026-11-01 13:26 UTC+8）

ARC-AGI-2 当前新增：

- `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_d4_adapter_diversity_astra/`
  - D4 task-disjoint adapter + base A/B + Astra 的本地候选壳；
- `.../kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`
  - 更严格的 anchored adapter novelty：adapter top-1 必须精确锚定
    primary A top-1；
- `.../research/arc2_starved_deep_fill/`
  - 预注册的公开 V20 fill-only deep pass；
- `.../research/arc2_adapter_tail_public16/`
  - 当前 candidate 会触发 adapter 尾的 16 题 / 25 输出公开确认 panel；
- `.../research/experiments/plans/`
  - demo-swap、anchored novelty、line-structure、D4 perm1 adapter 的
    pre-registration；
- `.../research/ARC2_CANDIDATE_PORTFOLIO_20261101.md`
  - 当前可构建候选、已否决路线和待跑实验的统一入口。

`/root/arc2_artifacts/`（系统盘，避免占满 50 GB 数据盘）当前保存：

- D4 rank-256 adapter 与训练 manifest；
- full-D4、D4 perm1 等大型数据集；
- 24 题 confirmation run、公开 instrumentation 缓存和待审计 panel。

当前本地硬件：`16 vCPU`、约 `62 GiB` RAM、`vGPU-32GB (32 GiB)`；
训练和 TTT 严格串行。Kaggle 线上仅做 dev 验证，提交仍需用户逐次批准。

## 最新增量（2026-10-29 11:35 UTC+8）

ARC-AGI-3 新增：

- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_length_stub_scoring_memory_off/`
  - H76：H71 的 solved-level memory-off 单变量归因分支；
- `.../kaggle_kernels/arc3_length_stub_scoring_rule_only_memory/`
  - H77：H71 的 rule-only memory 中点消融，保留规则与成功动作数、去掉动作
    轨迹和 reasoning tail；
- `.../kaggle_kernels/arc3_length_stub_scoring_memory_no_reasoning/`
  - H78：保留规则、动作数和动作轨迹，只去掉 winning reasoning tail；
- `.../research/ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json`
  - Tufa 500 条完整历史生成的 5,998 个可回放事件 anchor，保留 25 个游戏簇和
    17/8 固定 split；
- `.../research/ARC3_EVENT_ANCHOR_BANK_20261029.md` 与
  `ARC3_EVENT_ANCHOR_BANK_AUDIT_20261029.json`
  - 扩样方法、来源边界和 19 项结构审计；
- `.../research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.{md,json}`
  - memory-v3 的 836 个 dev 请求中有 441 个带 memory block，量化其上下文和
    token 占比；
- `.../research/ARC3_MEMORY_ABLATION_TRIANGLE_20261029.md`
  - H71 full、H77 rule-only、H78 no-reasoning、H76 off 的实验顺序和结果
    分支；
- `.../research/ARC3_ACTION_TRACE_TRANSFER_20261029.{md,json}`
  - 修正 level-boundary reset 后量化 45 个相邻关 transition 的动作序列迁移；
- `.../research/ARC3_EVENT_ANCHOR_STATE_REPLAY_ALL_20261029.json`
  - 5,998 anchors 的 exact board-state hash；4,069 unique states，300 个
    rich event board 全匹配；
- `.../research/ARC3_ANCHOR_STATE_REPLAY_20261029.md`
  - state replay 方法、重复状态解释和 15 项机器审计；
- `.../kaggle_kernels/arc3_rule_only_memory_action_loop/`
  - H79 deferred finalist：H77 rule-only memory + H73 step verification +
    H74 auto frame diff；组件门禁前禁止 dev；
- `.../kaggle_kernels/arc3_length_stub_scoring_noop_guard/`
  - H80：H71 + 可覆盖的 exact whole-frame no-op repeat guard；
- `.../research/ARC3_HISTORY_CYCLE_AUDIT_20261029.{md,json}`
  - 500 条 history、68,682 actions 的 no-op/cycle 统计；零分 run no-op
    15.79% vs 正分 run 6.06%；
- `.../research/ARC3_PUBLIC_INCREMENT_20261029.md`
  - NVIDIA skill 有界增量扫描；31.21 Adaptive Duck 的版本波动和可迁移
    A*/toggle/verified-executor ideas；
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_length_stub_safe/`
  - H70：startup-hardened memory-v3 + length retry + dead-reasoning stub；
- `.../kaggle_kernels/arc3_length_stub_scoring_prompt/`
  - H71：H70 + 550 字符评分/节奏 prompt；当前低风险首选单变量候选；
- `.../kaggle_kernels/arc3_length_stub_scoring_step_verify/`
  - H73：H71 + 本地已有计划级 effect-verification prompt；
- `.../kaggle_kernels/arc3_length_stub_scoring_auto_diff/`
  - H74：H71 + 本地已有自动 textual frame diff；
- `.../kaggle_kernels/arc3_length_stub_scoring_action_loop/`
  - H75：H73 + H74 的 deferred action-loop stack，组件过关前禁止 dev；
- `.../kaggle_kernels/arc3_balanced_summary_scoring_prompt/`
  - H72：H69 summary 分支 + H71 prompt；deferred finalist，组件门禁前禁止
    dev；
- `.../research/ARC3_PUBLIC_RESCAN_20261029.md`
  - 最新公开区复核：启动 deadline、评分 prompt、重复 run 噪声、14 streams/
    硬停等负结果；
- `.../research/ARC3_SAMPLE_EXPANSION_20261029.md`
  - 本地扩样口径：稀有事件、checkpoint、反事实和完整轨迹四层；
- `.../research/ARC3_OVERNIGHT_HANDOFF_20261029.md`
  - 当前候选、证据、批准语与下一步的一页式交接；
- `.../research/public_arc3/gedouluhui_p3_bundle/`
  - CC0 公开 P3 source bundle；只作来源审计，不作为运行依赖；
- `.../research/public_arc3/arc_skill/`
  - 固定 commit 的公开 arc-skill 源码副本；无根 LICENSE，仅作 doctrine
    审计，不复制代码；
- `.../research/ARC3_P3_PERCEPTION_HINT_AUDIT_20261029.md`
  - top-8 组件提示在 182 个路线点击上 exact `2.75%`、within-2 `14.84%`，
    因而拒绝加入生产候选；
- `.../research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`
  - H71/H72/H73/H74/H75 activation 后 patched `ToolAgent` 的 prompt 起点与唯一性检查；
- `.../research/ARC3_ARC_SKILL_TRANSFER_AUDIT_20261029.md`
  - arc-skill 的预测/停批/一页笔记机制审计与 H73 单点迁移说明；
- `.../research/ARC3_BATCH_PLAN_EXPOSURE_20261029.md`
  - 两套真实运行中 `94.8%/94.9%` paid actions 位于多步计划内，支持 H73
    机制有足够曝光；
- `.../research/ARC3_AUTO_FRAME_DIFF_AUDIT_20261029.md`
  - 1,073 个分析回合的平均约 91-token 自动 diff 成本与现有
    `frame_diff()` 使用率；
- `.../research/ARC3_LENGTH_RISK_BANK_20261029.json`
  - 830 个真实 response 中 7 个 length 正例及匹配控制；
- `.../research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_CASES_20261029.json`
  - 25 局 x 4 个 checkpoint = 100 个 summary 样本，预锁定 17/8 游戏 split；
- `.../research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_RESULTS_20261029.md`
  - handoff 事实召回 `+17.93pp`、字段覆盖 `+41.57pp`，8 局 holdout 全胜；
- `.../research/ARC3_SUMMARY_TRANSCRIPT_CAP_HIGHCAP_EVAL_20261029.json`
  - 4 个 cap-hit checkpoint 的 1024-token 重跑；handoff 最大 407 tokens；
- `.../research/experiments/H71_LENGTH_STUB_SCORING_PROMPT.md`
  - H71 evidence、风险和 matched-dev plan；
- `.../research/experiments/H72_BALANCED_SUMMARY_SCORING_PROMPT.md`
  - H72 静态验证与延后条件。

当前 H71 的 31 项 fail-closed validation、deployment audit 和 launcher
dry-run 通过；H76 的 37 项 validation、memory-off installer 行为、deployment
audit、runtime prompt render 和 launcher dry-run 也通过；H77 的同一套验证
和实际 rule-only rendering 检查通过。
H70/H71/H72/H73/H74/H75/H76/H77/H78/H79/H80 均未 push、未运行 remote dev、
未提交 scoring。

## 最新增量（2026-10-26 04:45 UTC）

ARC-AGI-3 新增：

- `arc-prize-2026-arc-agi-3/research/external_notebooks/the_agi_boys/`
  - 保存公开 kernel `romantamrazov/the-agi-boys-i-am-better` 的 v83
    （历史最佳 `35.35`）、v86（当前源 `0.00`）、逐 cell 源码、完整 patch、
    输出和 86 个版本分数表；
- `.../kaggle_kernels/candidate_duck_agi_boys_cache_safe/`
  - public-v83 harness + cache-safe evidence playbook treatment；
- `.../kaggle_kernels/arc3_agi_boys_public_control/`
  - 与 treatment 匹配的 public-v83 control；
- `.../research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT_20261026.md` 与配套 JSON；
- `.../research/ARC3_AGI_BOYS_CACHE_SAFE_CANDIDATE_20261026.md`；
- `.../research/ARC3_EIGHT_DAY_IMPROVEMENT_EXECUTION_20261026.md`；
- `.../research/ARC3_WINNER_REPLAY_AUDIT.json`；
- `.../research/ARC3_EIGHT_DAY_SPRINT_20261026.md`。

当前候选/control 只差 cell `[0, 30]`，即标题与 profile；所有运行单元一致。
服务启动改为后台健康监控；记忆更新通过一次性 active delta 立即进入下一
轮 user prompt。两份 notebook 均低于 1MB。基础 Python 与隔离 Kaggle Python
测试均为 `479/479`。Stage-0 dev 已按批准推送，尚未占用 scoring。

## 最新增量（2026-10-25 10:47 UTC）

ARC-AGI-3 当前新增了三个按 Stage-0 → 4-pass 顺序执行的本地实验组：

- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_memory_attribution_arms/`
  - `memory_off/` 与 `memory_on/`：同一 scored memory-v3 源码，只差
    `ARC3_SOLVED_LEVEL_MEMORY=0/1`；
  - 当前优先级 1，用于确认 30.23 的 memory 归因。
- `.../kaggle_kernels/arc3_p0_top3_arms/`
  - `top3_off/` 与 `top3_on/`：同一 P0 retry-only 源码，只差 all-history
    top3 control prior；
  - 当前优先级 2。
- `.../kaggle_kernels/arc3_phase_mod4_diagnostic/`
  - 与 `arc3_phase_guard_arms/retry_guard_on/` 配对；
  - 当前优先级 3，只差 phase key `context-3` vs `action-step mod 4`。

另外保留：

- `.../kaggle_kernels/arc3_phase_guard_arms/`：context-3 四臂；
- `.../kaggle_kernels/arc3_minimal_fork_retry_arms/`：P0 memory/probe/fork/
  retry 五臂；
- `.../research/DEV_PORTFOLIO_20261025.md`：统一线上选择入口；
- `.../research/ARC3_DEV_PORTFOLIO_READINESS.json`：机器可校验 readiness；
- `.../research/experiments/MEMORY_ATTRIBUTION_ARMS.md`；
- `.../research/experiments/P0_TOP3_MINIMAL_ARMS.md`；
- `.../research/experiments/PHASE_MOD4_DIAGNOSTIC.md`；
- `.../research/ARC3_PUBLIC_REFRESH_20261025T1038Z.md`。

当前基础与隔离 Kaggle Python 测试均为 `378/378`。所有实验仍要求逐次明确
批准；portfolio readiness 不代表 remote 执行或提交授权。

**模型开发边界（2026-10-22 澄清）：不从随机初始化开始训练基础模型，也不
自行预训练基础模型。** ARC-AGI-2 和 ARC-AGI-3 均允许从已有预训练权重出发，
进行力所能及的 SFT、LoRA/QLoRA、adapter、per-task/per-game TTT、蒸馏或其
他微调，并以导出后的固定 checkpoint 做推理。训练任务必须串行，当前不在
Kaggle 线上训练，线上只做 dev 验证。

**算力分工共识：** 本机是开发、训练、推理评测、回放和候选迭代的主环境；
Kaggle 线上算力极其有限，只用于提交前的最小化 dev 验证。线上不承担常规
基线、参数搜索、seed 扫描或反复试跑。

## 目录树

```text
/root/autodl-tmp/
├── .autodl/                          # AutoDL 平台自动生成的文件，请勿手动修改
│   ├── autopanel.monitor.db
│   └── autopanel.security.db
├── arc-prize-2026-arc-agi-3/         # ARC Prize 2026: ARC-AGI-3
│   ├── .gitignore                    # 忽略凭据、数据、模型和生成产物
│   ├── configs/
│   │   ├── baseline.yaml             # baseline 配置模板
│   │   └── arc3_panels.json          # public/stable/hard-tail/parametric/Skyfall fixed panels
│   ├── external/
│   │   ├── arc-agi-parametric-25/    # 参数化验证游戏仓库与隔离 venv
│   │   ├── parametric_env_seed10000/ # 固定 seed 的官方兼容验证环境
│   │   ├── skyfall_arc_agi_3_games/  # Apache-2.0 游戏生成器源码与 11 局 shelf
│   │   └── skyfall_environment_files/ # 仅源码/metadata 的 offline Arcade panel
│   ├── input/                        # 原始数据与只读输入
│   ├── kaggle_datasets/              # 只读输入、代码与导出权重的打包目录
│   ├── datasets/
│   │   ├── arc3_public_counterfactual_v1/ # 官方公开环境真实一步效果标签
│   │   └── arc3_public_click_counterfactual_v1/ # 真实 component-click 效果标签
│   ├── kaggle_kernels/
│   │   ├── arc3_length_stub_safe/ # H70 length retry + dead-reasoning stub
│   │   ├── arc3_length_stub_scoring_prompt/ # H71 low-risk score/pacing prompt
│   │   ├── arc3_balanced_summary_scoring_prompt/ # H72 deferred finalist stack
│   │   ├── candidate_duck_dprime/    # D-prime 调度候选与正式提交 lineage
│   │   ├── candidate_duck_memory/    # solved-level memory 候选
│   │   ├── candidate_duck_memory_up4/ # visual upscale 4 单变量分支
│   │   ├── candidate_duck_memory_hypothesis_probe/ # 停滞/周期双假设复查分支
│   │   ├── candidate_duck_memory_early_fork/ # level-1 早期目标分叉
│   │   ├── candidate_duck_memory_level1_retry/ # 一次性 140-action RESET retry
│   │   ├── candidate_duck_memory_fork_retry_stack/ # fork + retry 2×2 组合
│   │   ├── candidate_duck_memory_predgate/ # prediction-gate 历史分支
│   │   ├── candidate_duck_memory_fork_retry_frontier/ # evidence/frontier controller
│   │   ├── candidate_duck_memory_fork_retry_frontier_epistemic/ # goal/role/router/world-model verifier
│   │   ├── candidate_duck_memory_fork_retry_frontier_epistemic_lean/ # deterministic tools, learned priors off
│   │   ├── frontier_factorial/      # control/evidence/guards/full 四臂 matched kernel
│   │   └── epistemic_factorial/     # control/role_goal/routing/effect/full/lean 六臂
│   ├── logs/                         # 串行训练、推理与 dev 运行日志
│   ├── models/
│   │   ├── arc3_counterfactual_effect_logistic_v1.json # 14 特征 effect safety prior
│   │   ├── arc3_counterfactual_effect_extratrees_v1.json # 高特异度诊断 prior
│   │   ├── arc3_click_effect_extratrees_v1.json # 64-tree click-target scorer
│   │   └── arc3_click_route_equivalence_v1.json # route-equivalent click diagnostic
│   ├── notebooks/                    # 微调、推理、验证与探索性 Notebook
│   ├── oof/                          # 离线回放与候选预测
│   ├── remote_outputs/               # 从 Kaggle 下载的推理结果
│   ├── research/
│   │   ├── RESEARCH_BRIEF.md         # 公开方案与评论区研究结论
│   │   ├── DISCUSSION_SYNTHESIS.md   # ARC-AGI-3 当前共识与未决问题快照
│   │   ├── POSTPROCESS_AUDIT.md      # 100 轨迹与 v3 事件流后处理审计
│   │   ├── POSTPROCESS_AUDIT.json    # 可机器复算的后处理证据
│   │   ├── LOCAL_EVALUATION.md       # 本地评测口径、分层与晋级门槛
│   │   ├── PUBLIC_EVALUATION_RESEARCH.md # 公开轨迹、评测和许可调研
│   │   ├── PUBLIC_HIGH_SCORE_RESEARCH_20261023.md # notebook 分数与源码身份
│   │   ├── PUBLIC_RECENT_RESEARCH_20261023.md # 近期公开版本补充审计
│   │   ├── LESSONS_LEARNED_20261023.md # submission 57514138 教训
│   │   ├── FRONTIER_STRATEGY_20261023.md # 2026 前沿与下一阶段路线
│   │   ├── ARC3_EXPERIMENT_PLATFORM.md # 本地实验平台使用说明
│   │   ├── PUBLIC_NOTEBOOK_STRATEGY_20261023.md # notebook 决策、筛选和实验排序
│   │   ├── PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md # exact 30.65 base 身份审计
│   │   ├── LORDHANSOLO_TAAF_SOURCE_AUDIT_20261024.md # vLLM 源 dataset 审计
│   │   ├── LALALIA9_MEMORY_RESCORE_AUDIT_20261024.md # 同代码 31.46/26.70 纠正
│   │   ├── SUJAN_V9_MECHANISM_AUDIT_20261024.md # 31.93 多机制拆解与伪实现
│   │   ├── SKYFALL_GENERATOR_AUDIT_20261024.md # 11 局生成 game panel 审计
│   │   ├── ARC3_RULES_AND_LICENSE_AUDIT_20261024.md # 官方规则与许可风险
│   │   ├── ARC3_SOURCE_IDENTITY_20261024.json # base/patch/dataset/model 精确身份
│   │   ├── ARC3_RESEARCH_EXHAUSTION_AND_PORTFOLIO_20261024.md # 信息边界与候选组合
│   │   ├── ARC3_GOAL_FIRST_EPISTEMIC_EXPERIMENT_20261025.md # role/goal/router/supervisor/world-model 第二波实验
│   │   ├── ARC3_COUNTERFACTUAL_EFFECT_DATA_20261025.md # 公开环境反事实数据与 effect model
│   │   ├── ARC3_COUNTERFACTUAL_EFFECT_MODEL_AUDIT.json # game-grouped effect model 审计
│   │   ├── ARC3_COUNTERFACTUAL_POLICY_AUDIT.json # highest-probability 策略负结果
│   │   ├── ARC3_COUNTERFACTUAL_POLICY_SKYFALL_AUDIT.json # Skyfall 策略复核
│   │   ├── ARC3_COUNTERFACTUAL_GUARDED_POLICY_AUDIT.json # veto 策略负结果
│   │   ├── ARC3_COUNTERFACTUAL_GUARDED_POLICY_SKYFALL_AUDIT.json # Skyfall veto 复核
│   │   ├── ARC3_PUBLIC_CLICK_COUNTERFACTUAL_20261025.md # click 数据、模型与负策略记录
│   │   ├── ARC3_CLICK_EFFECT_MODEL_AUDIT.json # click effect/ranking 审计
│   │   ├── ARC3_CLICK_MODEL_POLICY_AUDIT.json # 自动 click 策略负结果
│   │   ├── ARC3_CLICK_MODEL_POLICY_SKYFALL_AUDIT.json # Skyfall click 策略复核
│   │   ├── ARC3_EPISTEMIC_SIGNAL_AUDIT.json # lookup/role/route 前向信号审计
│   │   ├── ARC3_EPISTEMIC_PERFORMANCE.json # 新工具的 sandbox 时延
│   │   ├── ARC3_OBJECT_RANKER_AUDIT.json # 对象关系型 Logistic/ExtraTrees 负结果
│   │   ├── ARC3_ROLE_EXPLORER_AUDIT.json # autonomous role fallback 的 parametric 负结果
│   │   ├── ARC3_ROLE_EXPLORER_SKYFALL_AUDIT.json # 同一 fallback 的 Skyfall 复核
│   │   ├── ARC3_EPISTEMIC_CANDIDATE_READINESS.json # epistemic 候选 readiness
│   │   ├── ARC3_EPISTEMIC_FACTORIAL_READINESS.json # epistemic 四臂 readiness
│   │   ├── ARC3_EPISTEMIC_INTEGRATION.json # epistemic 安装集成验证
│   │   ├── ARC3_EPISTEMIC_FACTORIAL_INTEGRATION.json # 四臂开关矩阵验证
│   │   ├── ARC3_CLICK_TOLERANCE_AND_CANDIDATE_GENERATION_20261025.md # click 容差与候选召回
│   │   ├── ARC3_CLICK_TOLERANCE_AUDIT.json # 182 checkpoints 的 click offset parity
│   │   ├── ARC3_CLICK_ROUTE_MODEL_AUDIT.json # route-equivalence click 预检
│   │   ├── ARC3_REGION_CLICK_CANDIDATE_AUDIT.json # 组件/背景/边界区域点击候选
│   │   ├── ARC3_PUBLIC_ROUTE_STATE_INDEX.json # 5,494 个公开路线精确状态
│   │   ├── ARC3_PUBLIC_ROUTE_ORACLE_20261025.md # 公开路线 oracle 的规则边界
│   │   ├── ARC3_FORM_SCHEDULER_AUDIT.json # fresh-first base vs Form-D1
│   │   ├── ARC3_FORM_SCHEDULER_AUDIT.md # Form-D1 中性/负向调度结论
│   │   ├── ARC3_SCHEDULER_TRACKER.json # scheduler 专用预注册台账
│   │   ├── ARC3_SEVEN_PLAN_COVERAGE_AUDIT.json # 64 项机制覆盖矩阵
│   │   ├── ARC3_SEVEN_PLAN_COVERAGE_AUDIT.md # 七份专题逐项实现/否决/延期
│   │   ├── ARC3_LOCAL_VALIDATION_20261025.json # 本地工程验证机器报告
│   │   ├── ARC3_LOCAL_VALIDATION_20261025.md # 候选/矩阵/smoke/性能总报告
│   │   ├── ARC3_NEXT_IMPROVEMENT_PLAN_20261025.md # 下一轮 7 个上分方向与 kill 标准
│   │   ├── ARC3_SECOND_ORDER_IMPROVEMENT_IDEAS_20261025.md # memory/goal/world-model 二阶方向
│   │   ├── ARC3_MEMORY_TOKEN_AUDIT.json # solved-level memory 体积与重复审计
│   │   ├── ARC3_UNIFIED_CANDIDATE_RANKER.json # honest control/click 排名负结果
│   │   ├── ARC3_CONTROL_POLICY_AUDIT_COARSE.json # CNN/2D attention/D4 负结果
│   │   ├── ARC3_TREE_VETO_POLICY_SMOKE.json # 高特异度 tree veto 负结果
│   │   ├── ARC3_ROUTE_CLICK_POLICY_AUDIT.json # route click 完整面板负结果
│   │   ├── ARC3_IMPROVEMENT_TRACKER.json # H21-H28 预注册、kill 与待测结论
│   │   ├── experiments/H27_REGION_CLICK_CANDIDATES.md # 扩展点击池与排序失败
│   │   ├── experiments/H28_PUBLIC_ROUTE_STATE_LOOKUP.md # 公开 exact route oracle
│   │   ├── experiments/H29_FORM_D1_SCHEDULER.md # cached Form-D1 matched simulation
│   │   ├── DEV_REQUEST_EPISTEMIC.md # 待批准的 epistemic 四臂远程 dev 请求
│   │   ├── PARAMETRIC_ENV_SMOKE_20261023.json # parametric-25 环境 smoke
│   │   └── parametric_env_seed10000_smoke.json # 官方 scorecard smoke
│   │   ├── V7_LOCAL_EVAL.json        # v7 逐局离线评测
│   │   ├── SCHEDULER_SIM_V7.md       # v7 调度模拟结论与边界
│   │   ├── SCHEDULER_SIM_V7.json     # FIFO/D-prime 反事实调度报告
│   │   ├── DEV_REQUEST_v8.md         # 待批准的 15 局/1200 秒调度 dev
│   │   ├── DEV_RUN_v8.md             # 已推送的私有调度 dev 记录
│   │   ├── DEV_REQUEST_v9.md         # v8 边界异常的定向 revalidation
│   │   ├── DEV_RUN_v9.md             # g50t/1800 秒重验运行记录
│   │   ├── SUBMISSION_57567132_ANALYSIS.md # memory-v3 30.23 提交后复盘
│   │   ├── ARC3_CANDIDATE_READINESS.json # ARC3 候选静态 readiness
│   │   ├── IMPROVEMENT_PLAN.md       # ARC-AGI-3 后处理实验计划
│   │   ├── DEV_RUN_v3.md             # 成功 dev run 的记录
│   │   ├── DEV_RUN_v4.md             # batch limiter 反例
│   │   ├── DEV_RUN_v5.md             # 首次 re-grounding 实验
│   │   ├── DEV_RUN_v6.md             # re-grounding 确认失败
│   │   ├── DEV_RUN_v7.md             # 15 局短预算基线与调度归因
│   │   ├── V7_PANEL_AUDIT.json       # v7 逐局 RHAE 与公开基线对照
│   │   ├── public_audit_100.json     # 从公开 notebook 提取的 100 条轨迹
│   │   ├── stagnation_batch_guard.patch # D-prime H2b 停滞 batch 限流补丁
│   │   ├── experiments/              # ARC-AGI-3 预注册假设与实验卡
│   │   ├── kernels/                  # 高分候选 notebook 原始副本
│   │   ├── public_arc3/              # 精确版本的公开 notebook 与 patch 归档
│   │   └── vendor/                   # exact TAAF、D-prime、v297/v305 lordhansolo 快照
│   ├── src/
│   │   ├── config.py                 # 统一路径和常量
│   │   ├── model_dispatcher.py       # 模型注册入口
│   │   ├── train.py                  # 串行微调入口骨架
│   │   ├── adaptive_postprocess.py   # ARC-AGI-3 后处理决策原型
│   │   ├── stagnation_batch_guard.py # H2b 单步恢复 batch guard
│   │   ├── arc3_local_eval.py        # ARC3 benchmark/events 离线评测
│   │   ├── arc3_scheduler_sim.py     # E3 gate/trim/handover 调度模拟
│   │   ├── validate_arc3_candidate.py # ARC3 候选静态 readiness 审计
│   │   ├── audit_arc3_postprocess.py # 100 轨迹 + v3 回放审计
│   │   ├── extract_arc3_public_audit.py # 提取公开 100 轨迹数据
│   │   ├── configure_arc3_dev.py     # 面板 dev 配置工具
│   │   ├── patch_arc3_stagnation_candidate.py # 同步 H2b 到候选 notebook
│   │   ├── patch_remote_cuda.py      # 远端 serving CUDA 修复脚本
│   │   ├── arc3_epistemic_controller.py # role/goal/route/supervisor/world-model tools
│   │   ├── arc3_counterfactual_effect.py # pure-NumPy effect inference
│   │   ├── build_arc3_public_counterfactual_effects.py # 官方公开环境一步反事实 builder
│   │   ├── audit_arc3_counterfactual_effect_model.py # game-disjoint effect audit
│   │   ├── train_arc3_counterfactual_effect_model.py # 小模型训练与导出
│   │   ├── arc3_click_effect.py # click ExtraTrees 纯 NumPy 推理
│   │   ├── build_arc3_public_click_counterfactual.py # click 反事实 builder
│   │   ├── audit_arc3_click_effect_model.py # click effect/ranking 审计
│   │   ├── train_arc3_click_effect_model.py # click tree 模型训练与导出
│   │   ├── audit_arc3_unified_candidate_ranker.py # 不含 oracle click 的统一排名预检
│   │   ├── audit_arc3_control_policy.py # residual CNN/2D attention 控制策略预检
│   │   ├── audit_arc3_click_tolerance.py # click offset 与 route-state parity
│   │   ├── audit_arc3_region_click_candidates.py # 区域点击候选召回与延迟
│   │   ├── build_arc3_public_route_state_index.py # 公开路线 exact hash/action 索引
│   │   ├── audit_arc3_form_scheduler.py # matched fresh-first Form-D1 审计
│   │   ├── audit_arc3_seven_plan_coverage.py # 七份专题机制覆盖门禁
│   │   ├── audit_arc3_memory_blocks.py # scored memory prompt 审计
│   │   ├── arc3_counterfactual_effect_trees.py # control tree prior 纯 NumPy 推理
│   │   ├── train_arc3_counterfactual_effect_trees.py # 高特异度 control tree 导出
│   │   ├── arc3_click_route_model.py # route-equivalence click 纯 NumPy 推理
│   │   ├── train_arc3_click_route_model.py # goal-aware click route 模型导出
│   │   ├── build_arc3_frontier_epistemic_candidate.py # epistemic 候选 builder
│   │   ├── build_arc3_frontier_epistemic_lean_candidate.py # deterministic lean arm builder
│   │   ├── build_arc3_epistemic_factorial.py # epistemic 六臂 builder
│   │   ├── validate_arc3_frontier_epistemic_candidate.py # epistemic 候选 validator
│   │   ├── validate_arc3_epistemic_factorial.py # epistemic 六臂 validator
│   │   ├── verify_arc3_epistemic_integration.py # 安装与 sandbox 集成验证
│   │   ├── verify_arc3_epistemic_lean_integration.py # lean 开关与工具集验证
│   │   ├── verify_arc3_epistemic_factorial.py # 六臂 switch matrix 验证
│   │   ├── audit_arc3_epistemic_signals.py # lookup/role/route 审计
│   │   ├── audit_arc3_object_ranker.py # 对象关系型传统 ML 预检
│   │   ├── benchmark_arc3_epistemic_tools.py # epistemic tool benchmark
│   │   └── arc3_lab/                 # model-free 本地实验平台
│   │       ├── predictions.py        # 严格 prediction parser/grader/batch gate
│   │       ├── evidence.py           # history/animation/crop/pixel 证据
│   │       ├── memory.py             # verified/assumed/hypothesis/plan memory
│   │       ├── panels.py             # 固定评测 panel
│   │       ├── experiments.py        # pass matrix 与 paired bootstrap
│   │       ├── environment.py        # parametric 环境准备与 smoke
│   │       ├── skyfall.py            # Skyfall panel 构建、复现和三层审计
│   │       ├── session.py            # action/evidence/memory 一体化 session
│   │       ├── random_smoke.py       # 无模型环境与 scorecard smoke
│   │       └── cli.py                # `python3 -m src.arc3_lab`
│   └── submissions/
├── arc-prize-2026-arc-agi-2/         # ARC Prize 2026: ARC-AGI-2
│   ├── .gitignore
│   ├── configs/
│   │   └── baseline.yaml
│   ├── input/
│   ├── kaggle_datasets/              # 只读输入、代码与导出权重的打包目录
│   ├── kaggle_kernels/
│   │   └── candidate_nvarc_adaptive/ # NVARC + per-task TTT 研究候选
│   ├── logs/                         # 串行训练、离线与远端推理日志
│   ├── models/                       # 基础权重、微调权重与导出 checkpoint
│   ├── notebooks/                    # 微调、推理、验证与离线分析
│   ├── oof/                          # 离线回放与候选预测
│   ├── remote_outputs/               # 远端推理与 dev 结果
│   ├── research/
│   │   ├── RESEARCH_BRIEF.md         # 公开方案与评论区研究结论
│   │   ├── DISCUSSION_SYNTHESIS.md   # ARC-AGI-2 共识、迁移结论与未决问题
│   │   ├── EXECUTION_DECISIONS.md    # ARC-AGI-2 当前执行边界与候选路线
│   │   ├── LOCAL_VALIDATION.md       # 本地串行验证结果
│   │   ├── SELECTION_AUDIT.md        # pass-aware 候选选择审计
│   │   ├── SELECTION_AUDIT.json      # 可机器复算的选择器结果
│   │   ├── GRID_RERANKER_AUDIT.md    # 网格特征重排负结果
│   │   ├── GRID_RERANKER_AUDIT.json  # 5 折 OOF 重排审计
│   │   ├── FULL_EVAL_PROGRESS.json    # 全量 TTT 已完成任务的增量审计
│   │   ├── SUBMISSION_57568963_ANALYSIS.md # 线上 29.03 提交后复盘
│   │   ├── CANDIDATE_READINESS.json  # ARC2 候选静态 readiness
│   │   ├── experiments/              # 预注册假设、实验卡与台账
│   │   ├── kernels/                  # 高分候选 notebook 原始副本
│   │   └── vendor/                   # 可复现研究工具与候选产物
│   ├── src/
│   │   ├── config.py
│   │   ├── model_dispatcher.py
│   │   ├── symbolic_baseline.py      # 可解释符号基线
│   │   ├── prepare_nvarc_local.py    # 从候选 notebook 提取本地源码
│   │   ├── audit_nvarc_candidates.py # 原始候选的离线选择审计
│   │   ├── audit_grid_reranker.py    # 答案无关网格特征重排审计
│   │   ├── audit_full_eval_progress.py # 长 TTT 完成任务的增量审计
│   │   ├── validate_arc2_candidate.py # ARC2 候选 readiness 审计
│   │   ├── sync_adaptive_selector.py # 同步经验证的本地选择器
│   │   └── train.py                  # 串行微调入口骨架
│   └── submissions/
│       └── symbolic_eval.json        # 符号基线的本地验证产物
├── DIRECTORY_STRUCTURE.md            # 本说明文档
├── PROJECT_PRINCIPLES.md             # 两场比赛共享的资源、baseline与评测原则
├── CANDIDATES_STATUS.md              # 两个候选包的当前状态与外部动作门禁
├── RELEASE_CHECKLIST.md              # dev 前后的统一发布与验收清单
└── MODEL_TRAINING_POLICY.md          # 两场比赛共用的模型开发与微调政策
```

## 比赛目录

| 本地目录 | Kaggle URL |
|---|---|
| `arc-prize-2026-arc-agi-3/` | https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3 |
| `arc-prize-2026-arc-agi-2/` | https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-2 |

## 各子目录用途

- `input/`：存放比赛原始数据和只读输入，不建议直接修改。
- `notebooks/`：用于数据探索、微调实验、推理、可视化和离线分析。
- `src/`：存放可复用的微调、推理、验证、搜索、调度和工具代码。
- `configs/`：存放微调、推理和离线评估配置。
- `models/`：存放已有基础权重、微调权重、adapter 和导出 checkpoint。
- `oof/`：存放离线预测、回放结果和候选输出，便于评估、融合和选择。
- `submissions/`：存放符合比赛格式的提交文件。
- `logs/`：存放串行训练、推理/dev 运行日志、回放记录和错误信息。
- `kaggle_kernels/`：存放需要提交到 Kaggle 运行的 Notebook/Kernel。
- `kaggle_datasets/`：存放需要打包为 Kaggle Dataset 的只读输入、代码和
  已导出的权重产物。
- `remote_outputs/`：存放从 Kaggle 远端 dev/推理任务下载的日志和预测结果。

## 使用约定

- 两个比赛的数据、代码、模型和提交文件分别放在各自目录中，避免混用。
- 两场比赛都不从零训练基础模型；允许从已有预训练权重出发进行微调。
- `input/` 中的数据保持只读；派生数据应写入其他明确命名的目录。
- `.env`、Kaggle 凭据、数据、模型、日志和提交文件已被各目录中的 `.gitignore` 排除。
- `src/` 和 `configs/` 中的文件目前是通用骨架，需要根据比赛实际规则和提交格式实现。
- 两个比赛目录中的 `src/train.py` 均为微调入口骨架；使用前必须补齐数据、
  预算、验证和恢复设计，并确保同一时间只运行一个训练任务。
- Kaggle CLI 应通过独立的 `kaggle` Conda 环境调用：

```bash
conda run -n kaggle kaggle <command>
```

## 当前运行环境

- CPU：16 vCPU
- 内存：62 GiB
- GPU：vGPU-32GB（显存 32 GiB）
- 本地存储：`/root/autodl-tmp` 挂载点当前约 50 GiB，可容纳两个比赛的数据和当前研究产物。

模型权重政策：

- 不从随机初始化开始训练基础模型，也不自行预训练基础模型。
- 允许从已有预训练权重出发进行全参微调、SFT、LoRA/QLoRA、adapter、
  per-task/per-game TTT、蒸馏、偏好优化和 LoRA merge。
- 允许冻结权重推理、prompt、搜索、上下文管理、调度、重排和后处理。
- 现有 ARC-AGI-2 NVARC 候选包含 per-task LoRA TTT，可以作为研究候选继续
  验证和优化；未经明确许可仍不得提交。
- 现有 ARC-AGI-3 Duck/D-prime 路线是当前 dev 基线，采用固定权重推理；
  后续也可以另立微调实验，但不能并行训练。
- 如果安装 PyTorch，必须安装与本机 CUDA 兼容的 GPU 版本，不能安装 CPU-only wheel。
- 长时间训练或推理任务应使用日志、checkpoint 和应用级恢复记录，不要依赖
  前台进程一直保持连接；训练任务必须严格串行。

当前本地 GPU 软件栈：

- PyTorch：`2.8.0+cu128`
- torchvision：`0.23.0+cu128`
- FlashAttention：`2.8.2`
- Unsloth：`2025.9.7`
- Transformers：`4.55.4`
- CUDA 实测：RTX 4080 SUPER 可用，GPU 矩阵运算与 FlashAttention 前向验证通过
- NVARC 本地模型：`qwen3_4b_grids15_sft139` 已完整下载、校验和解压。
  名称中的 `sft139` 来自上游已有权重，不代表本项目做过 SFT。
- 本地 9 题 TTT 验证：5/9 任务完全命中；TTT 现在属于允许的微调路线，
  但仍需更多验证后才能晋升最终版本。
- 公开两 seed 回放：最强 pass 门控选择由 28.47% 提升到 30.14%，无输出回退；
  配对 bootstrap 区间触及 0，仍需更多独立任务确认
- 随后加入最低置信 40% 的 rank-fusion 选择器，公开回放提升到 30.56%，
  相对上一版新增 3 个输出命中且无丢失；10 个本地匹配输出保持 5.0 task
  units。
- 当前正在运行完整 120 题、严格串行的本地 NVARC TTT 确认；完成后才能判断
  完整本地候选的真实选择质量。
- 答案无关网格特征 reranker 的 5 折 OOF 最好为 29.72%，低于 rank-fusion，
  已作为负结果拒绝，不进入候选。

## 当前校验状态

- `arc-prize-2026-arc-agi-3`：Kaggle API 已确认比赛存在。
- `arc-prize-2026-arc-agi-2`：Kaggle API 已确认比赛存在，并成功读取比赛数据文件列表。
- ARC-AGI-3 submission `57514138` 已完成，public score `25.78`；
  memory-only submission `57567132` 已完成，public score `30.23`，
  public rank `650/4770`。
- ARC-AGI-2 submission `57568963` 已完成，public score `29.03`，
  public rank `1667/3269`。
- ARC-AGI-2 NVARC 路线依赖 per-task LoRA TTT；本地完整回放、dev v3 审计和
  正式提交均已完成，线上 `29.03` 处于公开榜中位数。
- ARC-AGI-3 私有 dev kernel v1 已 push 并运行，但在 CUDA 初始化处报错；完整日志已保存到 `remote_outputs/`。
- ARC-AGI-3 v2 已修复 serving venv 的 CUDA 驱动选择；模型加载因原 12 分钟启动上限被提前终止。
- ARC-AGI-3 v3 非提交 dev 验证成功：server 约 41 分钟就绪，5 分钟 demo 完成 4/6 层，RHAE 47.62。
- ARC-AGI-3 v4 私有非提交 dev 已完成：`wa30` 运行 20 分钟，达到 1/9 层、
  RHAE 2.22。第 2 层 188 个动作全部是单步调用，batch limiter 没有可截断
  的多动作批次，因此 H2b 被判 KILL，并在本地候选默认关闭。
- ARC-AGI-3 v5 私有非提交 dev 完成：`wa30` 达到 2/9 层、RHAE 4.26，
  相比 v4 的 1/9 层、2.22 多完成一层；一次 zero-action re-grounding
  在 hard 阈值触发。
- ARC-AGI-3 v6 确认完成：修复后的 counter 在 soft 阈值触发且不耗动作，
  但 `wa30` 回到 1/9 层、RHAE 2.22；同一 job 中 `ft09` 达到 6/6、
  RHAE 100。由于主指标未复现，v5 的 re-grounding 增益不被采信，两种
  stagnation 干预在本地候选均默认关闭。
- ARC-AGI-3 v7 是 15 局、10 并发、每局 10 分钟的多游戏非提交基线；
  stagnation 干预关闭。线上运行由用户接手，本机不再查询或轮询该 Kernel。
- ARC-AGI-3 已加入 E3 调度模拟器：600 秒无法让最后 5 局开始，1200 秒可让
  15 局全部进入并产生 context trim。修正版 dev 配置准备为外层 15、
  内层 10 slots、每局 1200 秒，但仍等待用户明确批准。
- ARC-AGI-3 后处理离线审计：period 1 在 v3 产生 2 次误报，已排除；
  120 动作阈值在公开 100 轨迹中触发 14 个未完成尾段，其中 8 个有同局
  其他 replicate 完成，成功关卡误报率约 2.2%。
- ARC-AGI-3 本地完整测试集当前为 `105/105` 通过，其中包含实验平台的预测门控、
  视觉证据、memory、panel、重复 pass 和 paired bootstrap 测试。
- parametric-25 seed-10000 环境已成功加载全部 25 局并完成官方 scorecard smoke。
- 任何 Kaggle 比赛提交都必须先获得用户明确许可。

## ARC3 自适应候选目录（2026-10-29 新增）

`arc-prize-2026-arc-agi-3/` 下新增：

- `kaggle_kernels/candidate_duck_memory_adaptive_public/`
  - 默认 `adaptive` profile；
  - memory-v3 + adaptive context/image budget；
  - 证据门控公开机制；
  - 高风险机制默认 shadow/off。
- `kaggle_kernels/candidate_duck_memory_adaptive_floor/`
  - 默认 `adaptive_floor`；
  - 与主候选同源码，只保留动态上下文/图像预算；
  - 用于隔离上下文收益。
- `kaggle_kernels/arc3_memory_adaptive_v3_control/`
  - 默认 `v3`；
  - 与主候选同源码的 exact memory-v3 控制。
- `src/arc3_adaptive_context_budget.py`
  - per-agent 有界 token、trim 和 image budget 控制器。
- `src/arc3_public_trick_portfolio.py`
  - 39 项公开机制 registry 与模式/风险/保险说明。
- `src/build_arc3_adaptive_public_portfolio_candidate.py`
  - 三 variant 构建器。
- `src/validate_arc3_adaptive_public_portfolio_candidate.py`
  - 静态、顺序、配置与 fail-open 门禁。
- `src/audit_arc3_adaptive_variants.py`
  - 验证三个 variant 只有默认 profile cell 不同。
- `src/audit_arc3_adaptive_context_replay.py`
  - 用已记录的 memory-v3 request 日志回放动态 budget 决策。
- `src/audit_arc3_adaptive_candidate_three_pass.py`
  - 对三个 variant 执行结构、打包运行时、部署策略三阶段审计。
- `research/ARC3_ADAPTIVE_PUBLIC_IMPROVEMENT_PLAN_20261029.md`
  - 机制、证据、实验计划和 claim boundary。
- `research/DEV_REQUEST_ARC3_ADAPTIVE_PUBLIC_20261029.md`
  - 待批准的 control/floor public matched dev 请求。
- `research/experiments/plans/arc3_adaptive_public_portfolio_20261029.json`
  - H1-H6 预注册台账。
- `research/ARC3_ADAPTIVE_CONTEXT_REPLAY_20261029.json`
  - 10 局、573 个 request 的上下文预算回放证据。
- `research/ARC3_ADAPTIVE_THREE_PASS_SCAN_20261029.json`
  - 三阶段审计机器报告。
- `research/ARC3_ADAPTIVE_THREE_PASS_REPEAT_20261029.md`
  - 三次独立审计一致性与修复记录。
- `research/ARC3_ONLINE_FAILURE_REVERSE_AUDIT_20261029.md`
  - 四个非 30.23 线上提交的失败归因、当前候选复盘和晋级建议。
- `kaggle_kernels/arc3_memory_v3_startup_hardened/`
  - 原始评分 v3 玩法策略 + 仅启动生命周期硬化。
- `src/build_arc3_memory_v3_startup_hardened_candidate.py`
  - 从已评分 v3 notebook 构建 startup-only 候选。
- `src/validate_arc3_memory_v3_startup_hardened_candidate.py`
  - 验证 memory module、harness patch 和 gameplay policy 完全一致。
- `research/ARC3_MEMORY_V3_STARTUP_HARDENED_READY_20261029.md`
  - exactness、改动范围和验证结果。
- `research/DEV_REQUEST_ARC3_MEMORY_V3_STARTUP_HARDENED.md`
  - 待用户批准的 private dev 请求。
- `research/experiments/ARC3_ADAPTIVE_PUBLIC_IMPLEMENTATION_CARD.md`
  - 本地实现、验证、决策与回退条件。

这些文件均保存在本地；尚未 push kernel、运行 remote dev 或创建 submission。
