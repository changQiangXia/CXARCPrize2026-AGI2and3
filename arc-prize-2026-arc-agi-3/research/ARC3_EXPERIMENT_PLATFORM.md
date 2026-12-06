# ARC-AGI-3 本地实验平台

更新时间：

- UTC：`2026-10-24T16:55:00Z`
- UTC+8：`2026-10-25T00:55:00+08:00`

## 范围

`src/arc3_lab/` 是模型无关的本地实验平台。它负责：

- 固定 public、hard-tail 和 parametric 三套 panel；
- 严格解析和代码判定 action prediction；
- 在 batch 第一次预测失败时自动截断后续 action；
- 查询完整 event history、动画链、局部 crop 和像素；
- 维护可反驳的 game/level/hypothesis/plan 分层记忆；
- 管理 1、4、8、16 或任意数量的重复 pass；
- 按 game 配对、执行 game-cluster bootstrap 并输出 release gate；
- 生成本地证据日志和可直接回看的 PNG。

它不负责启动正式大模型，也不会访问 Kaggle 提交接口。

## 当前最佳基线与下一候选

`kaggle_kernels/candidate_duck_memory/` 是从 exact `dfranzen` v1 base
构建的 solved-level-memory-only 候选：

- control：`ARC3_SOLVED_LEVEL_MEMORY=0`
- treatment：`ARC3_SOLVED_LEVEL_MEMORY=1`
- readiness：`research/ARC3_MEMORY_CANDIDATE_READINESS.json`
- evidence：`research/ARC3_SOLVED_MEMORY_AUDIT.md`
- 8-pass A/B plan：`research/experiments/plans/memory_ab_8p.json`

候选只改变 completed-level memory；没有 D-prime priority replacement、
stagnation guard、额外 streams 或 stall cutoff。

该候选的正式提交 ref `57567132` 已完成评分，public score `30.23`，
public rank `650/4770`。相较上一版 D-prime `25.78` 提升 `4.45`，但两次提交
同时改变了 scheduler/memory，不能把差值全部归因给 memory。

## Prediction-gate 下一实验

`kaggle_kernels/candidate_duck_memory_predgate/` 在 memory 候选上增加唯一
行为变量：每个 paid action 必须携带 code-graded prediction。

- control：`ARC3_PREDICTION_GATE=0`
- treatment：`ARC3_PREDICTION_GATE=1`
- 缺少或格式错误预测时，在第一个 action 前失败，消耗 `0` 个环境动作
- batch 逐 action 执行，首个 prediction mismatch 立即丢弃剩余动作
- 真实 `dprime-base` sandbox 已完成 subprocess 级测试
- 建立时为 `105/105` 本地测试通过，静态 readiness 全部通过；当前全量为
  `163/163`
- 预注册计划：`research/experiments/plans/prediction_gate_memory_ab_4p.json`
- 实验卡：`research/experiments/H12_PREDICTION_GATE.md`
- dev 请求：`research/DEV_REQUEST_PREDGATE.md`
- 尚未运行 remote dev，也未提交

## Visual-upscale 独立候选

`kaggle_kernels/candidate_duck_memory_up4/` 是 memory 候选上的第二个单变量
分支，只改变 `MULTIMODAL_UPSCALE`：

- control：`ARC3_MULTIMODAL_UPSCALE=10`
- treatment：`ARC3_MULTIMODAL_UPSCALE=4`
- v3 memory dev 的图像 token 占 prompt `13.47%`
- 预注册计划：`research/experiments/plans/memory_up4_ab_4p.json`
- 实验卡：`research/experiments/H13_VISUAL_UPSCALE4.md`
- readiness：`research/ARC3_UP4_CANDIDATE_READINESS.json`
- 尚未运行 remote dev，也未提交

## Trigger-only hypothesis probe 候选

`kaggle_kernels/candidate_duck_memory_hypothesis_probe/` 在 memory-v3 上增加
唯一行为变量：context drain、持续内部周期，或 50 个环境动作无新关卡时，
下一回合要求比较两个目标假设，并且只执行一个判别动作。

- control：`ARC3_HYPOTHESIS_PROBE=0`
- treatment：`ARC3_HYPOTHESIS_PROBE=1`
- 第二个 checkpoint 在再经过 180 动作后，单关最多 2 次
- 周期触发要求同周期连续确认 4 次且本关已有至少 8 个动作；同一动作回合
  的重复 inspect 不会重复计数
- 不使用强制 prediction 语法，不因不确定而 RESET
- checkpoint 自动注入连通对象、最大对象 bbox/click center、局部/全局/
  border-only 变化、最多 3 个对象平移向量和 period-1..4 内部状态循环
- action-effect 算子编译最近 32 个转移：控制方向/效果、点击结果、未尝试
  控制、状态依赖的混合效果、方向逆对称推断，以及最多 3 个判别控制候选
- 无 cycle、HUD-only 或 noop 时优先延续最后一个稳定 control；风险状态
  才回退到 `mixed → changes → inferred → untried`
- 点击状态排除覆盖大段边界的 HUD 组件，但允许紧凑的边缘对象；枚举其余
  连通组件。连续两次命中同色同形且空间相近的组件后，优先提出最近同形组件的
  `repeat click target` 假设
- 混合 control/click 状态中，只有状态安全且当前没有 `INTERACT` 时，重复
  点击目标才可优先于 control fallback；存在 `INTERACT` 时保留 control-first
- checkpoint 后回带上一次判别动作的真实效果，形成 close-the-loop 反馈
- 每个并发 game 独立写
  `/kaggle/working/hypothesis_probe_metrics/<runtime-dir>.json`
- 触发审计：`research/ARC3_HYPOTHESIS_PROBE_TRIGGER_AUDIT.md`
- 实验卡：`research/experiments/H14_HYPOTHESIS_PROBE.md`
- readiness：`research/ARC3_HYPOTHESIS_PROBE_CANDIDATE_READINESS.json`
- 公开周期审计命中 `13/25` 个未完成关卡、仅命中 `5/17` 个完成关卡
- 当前 `163/163` 本地测试通过，尚未运行 remote dev 或提交

### 真实引擎反事实审计

Skyfall 的 11 个可执行游戏可精确恢复 canonical trajectory 的任意前缀状态。
以下命令在真实 `arcengine` 上执行算子排序候选，而不是只做历史相关性分析：

```bash
/tmp/skyfall-py312/bin/python -m src.audit_arc3_operator_counterfactual \
  --output-json research/SKYFALL_OPERATOR_COUNTERFACTUAL.json \
  --output-markdown research/SKYFALL_OPERATOR_COUNTERFACTUAL.md
```

当前 65 个 checkpoint、95 个最终暴露候选、零执行错误：

- 棋盘改变率 `89.47%`；
- canonical-state 命中 `42/95 = 44.21%`，rank-1 命中 `39/65 = 60.00%`；
- 条件化稳定延续在 623 个已验证成功路径 checkpoint 上，把 rank-1
  canonical-state 命中从 `24.6%` 提到 `39.8%`；按游戏配对 bootstrap
  下界为 `+8.8` 个百分点，`13` 局改善、`11` 局持平、`0` 局退化；
- 三次等步长点击外推只增加 noop，已按 kill 规则移除。

该面板只用于 OOD 和动作效果验证，不是 hidden score 估计。

成功路径审计使用 CC-BY-4.0 的
`maoxin123/arc3-25-optimal-solutions`，覆盖 `24` 局、`623` 个 checkpoint；
`m0r0` 因一个反事实动作超过本地引擎审计超时被明确排除。该数据只含成功
轨迹，不能验证 risky-state fallback，因此只用于排序选择，不作为 promotion
证据。报告见 `research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md`。

点击算子另在 6 个点击密集游戏、701 个“下一动作已确认是 MOUSE”的真实窗口
上做了独立 native-engine 反事实：

- 旧最大对象中心：canonical future-state 命中 `0/701`；
- HUD 过滤后的全组件 fallback：`210/701`；
- 空间重复点击算子：`218/701`，精确动作匹配 `86`，执行错误 `0`；
- 相对旧算子提升 `21.0` 个百分点，游戏 cluster bootstrap 下界
  `+6.1` 个百分点，`6` 局改善、`0` 局退化。

成功轨迹仍然不能证明 hidden score；该结果用于选择点击算子。报告见
`research/ARC3_CLICK_OPERATOR_AUDIT.md`。

混合模态扩展现有 12 局、1,298 个“连续点击”窗口：当前 fallback 命中
`237/1298`，加入 `INTERACT` 守卫的 repeat/unique-successor-first 为
`315/1298`，精确下一动作 `154`，相对当前 fallback 为 `2` 局改善、`10` 局持平、
`0` 局退化。无条件的 last-click-first 曾在 native Skyfall 上把
canonical-state 从 `42/95` 降到 `37/95`，因此被拒绝；加入守卫后 Skyfall
恢复到 `42/95`，unique-successor 分支又提升到 `48/95`。`bp35` 因本地
反事实运行超过 600 秒被排除；不过无需动作反事实的重放显示，其 152 次点击
中 repeat 候选和 unique successor 均为 0，因此该规则在 `bp35` 上不会触发。
在公开混合 panel 上，unique-successor 相对 repeat 分支增加 `9` 个
canonical hits，全部来自 `dc22`，无 game 退化。

一个 19 特征的 listwise 点击排序器在 leave-one-game-out 下只有 `15.4%`
top-1，明显低于 production fallback 的 `32.0%`，已拒绝并记录在
`research/ARC3_CLICK_RANKER_AUDIT.md`。混合模态报告见
`research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md`。

## Serving 性能剖析

已有 SGLang 日志可以在不启动 GPU、不加载 torch 的情况下转为统一报告：

```bash
python3 -m src.arc3_lab profile-serving \
  --serve-log remote_outputs/candidate_duck_dprime_v8/serve.log \
  --benchmark remote_outputs/candidate_duck_dprime_v8/benchmark.json \
  --request-log-dir remote_outputs/candidate_duck_dprime_v8 \
  --graph-bs 1,2,4,7,8,9,10 \
  --output-json research/serving_profile_v8.json \
  --output-markdown research/serving_profile_v8.md
```

报告包括请求缓存率、prefill/post-prefill/queue 时间占比、CUDA graph
覆盖率、decode batch shape 分布、投机解码接受率，以及模型调用占整场动作
墙钟的比例。该命令只读日志。涉及模型服务或 CUDA kernel 的实测门禁见
`research/CUDA_ACCELERATION_PLAN.md`。

两份 profile 可以按固定口径比较：

```bash
python3 -m src.arc3_lab compare-serving \
  --control research/serving_profile_control.json \
  --treatment research/serving_profile_treatment.json \
  --output-json research/serving_comparison.json \
  --output-markdown research/serving_comparison.md
```

如果请求数、输入/输出 token、游戏数和动作数相差超过 2%，报告会明确标记为
“不可归因的负载差异”，不能当作 CUDA 加速的 A/B 证据。

固定 shape 的 SGLang 算子微基准由受控 runner 生成：

```bash
python3 -m src.arc3_lab operator-bench \
  --repo /path/to/pinned/sglang \
  --python /path/to/pinned/venv/bin/python \
  --output-dir research/operator_runs/dry-run
```

默认只做 dry-run。只有显式加入 `--execute` 才会先通过 GPU gate，再启动
benchmark subprocess。

任何 GPU 加速实验启动前必须通过：

```bash
python3 -m src.arc3_lab gpu-gate --max-used-mib 512
```

它同时检查显存、compute application 和仍在运行的 ARC2 进程。GPU 瞬时
utilization 为 0 不足以判定空闲。

## 快速检查

```bash
cd /root/autodl-tmp/arc-prize-2026-arc-agi-3

python3 -m src.arc3_lab panels
python3 -m src.arc3_lab environment verify-parametric \
  --path external/parametric_env_seed10000
```

当前固定 panel：

- `public_full`：25 局完整回归；
- `stable_screen`：9 局稳定/响应性较好的公开游戏，用于便宜筛选；
- `hard_tail`：6 局锁定难尾，只用于拒绝回归；
- `parametric_25`：25 局 transfer validation，固定 seed `10000`，目前明确禁止训练；
- `skyfall_generated`：11 局、85 关独立生成游戏，用于 OOD 和工具/解析回归。

## 运行前门禁

```bash
python3 -m src.arc3_lab preflight \
  --panel parametric_25 \
  --environment-dir external/parametric_env_seed10000 \
  --artifact research/evidence/preflight-smoke \
  --event-log remote_outputs/candidate_duck_dprime_v8/artifacts/cn04-2fe56bfb_p0_events.jsonl \
  --output research/evidence/preflight.json
```

可加入：

- `--model-dir <path>`：检查 config、tokenizer 和至少一个权重文件；
- `--model-sha file=sha256`：精确校验模型输入；
- `--server-url <url>`：只做一次 health GET；
- `--artifact <path>`：检查输出目录可写。

任何 `fail` 都使命令返回非零；`skip` 与 `pass` 分开记录。

## 重复 pass 管理

初始化 8-pass 计划：

```bash
python3 -m src.arc3_lab plan init \
  --id prediction-gate-8p \
  --panel public_full \
  --passes 8 \
  --output research/experiments/plans/prediction-gate-8p.json
```

每完成一次 run，将其登记到对应 variant：

```bash
python3 -m src.arc3_lab plan record \
  --plan research/experiments/plans/prediction-gate-8p.json \
  --variant control \
  --pass-id p00 \
  --run-dir remote_outputs/control-p00

python3 -m src.arc3_lab plan record \
  --plan research/experiments/plans/prediction-gate-8p.json \
  --variant treatment \
  --pass-id p00 \
  --run-dir remote_outputs/treatment-p00
```

查看剩余 pass：

```bash
python3 -m src.arc3_lab plan status \
  --plan research/experiments/plans/prediction-gate-8p.json
```

当两个 variant 都达到计划要求后：

```bash
python3 -m src.arc3_lab plan compare \
  --plan research/experiments/plans/prediction-gate-8p.json \
  --control control \
  --treatment treatment \
  --mde 1.0 \
  --bootstrap 5000 \
  --output-json research/experiments/reports/prediction-gate-8p.json \
  --output-markdown research/experiments/reports/prediction-gate-8p.md
```

`plan` 只登记已经存在的 run directory。正式模型任务仍由受控 runner 启动，不进入自动提交链路。

## 直接比较已有 run

```bash
python3 -m src.arc3_lab compare \
  --panel stable_screen \
  --control remote_outputs/control-p00 \
  --control remote_outputs/control-p01 \
  --treatment remote_outputs/treatment-p00 \
  --treatment remote_outputs/treatment-p01 \
  --minimum-passes 2 \
  --mde 1.0 \
  --output-json comparison.json \
  --output-markdown comparison.md
```

比较使用每局 multi-pass 均值，然后对 game 做 paired bootstrap。报告包含：

- mean/median RHAE；
- completed levels；
- win/loss/tie；
- MDE、置信区间和 verdict；
- panel completeness；
- 缺失 pass/game。

## Prediction gate

支持的 claim：

```text
noop
change
cell X,Y=V
move X,Y DX,DY
vanish X,Y
region X0:X1,Y0:Y1
level+1
win
```

坐标统一为 `x=column, y=row`。空预测、自由文本、反向 region 和未知语法都会在第一个 paid
action 前失败，因此不会消耗环境 action。

代码入口：

```python
from src.arc3_lab import Step, execute_plan

result = execute_plan(
    [
        Step("ACTION1", "cell 12,5=4", because="test vertical movement"),
        Step("ACTION1", "move 12,6 0,-1"),
    ],
    execute_action,
)
```

若第二步预测失败，`result.discarded_steps` 会明确记录被丢弃的后续 action。

## 视觉证据

从已有 TAAF event log 查询：

```bash
python3 -m src.arc3_lab evidence list \
  --events remote_outputs/candidate_duck_dprime_v8/artifacts/cn04-2fe56bfb_p0_events.jsonl \
  --level 1 --limit 20

python3 -m src.arc3_lab evidence inspect \
  --events remote_outputs/candidate_duck_dprime_v8/artifacts/cn04-2fe56bfb_p0_events.jsonl \
  --event 2 \
  --bbox 0:16,0:16 \
  --scale 8 \
  --output-dir research/evidence/cn04
```

可用查询：

- `inspect`：最终帧或完整动画链；默认最多返回 8 帧；
- `pixels`：指定区域的精确 0-15 数值；
- `list`：按 level、action、是否改变筛选；
- `grade`：用一条 prediction 对真实历史 transition 判分。

例如：

```bash
python3 -m src.arc3_lab evidence grade \
  --events remote_outputs/candidate_duck_dprime_v8/artifacts/cn04-2fe56bfb_p0_events.jsonl \
  --event 2 \
  --prediction change
```

## 分层 memory

默认记忆模型分为：

1. `Verified game rules`：有 event id 支持的长期机制；
2. `Assumed game rules`：尚未在新关卡重新验证的规则；
3. `Level facts`：当前关卡布局和局部常数；
4. `Hypotheses`：目标/机制候选及正反证据；
5. `Plan`：下一步。

示例：

```bash
python3 -m src.arc3_lab memory init \
  --game cn04 --level 1 --output runs/cn04/memory.json

python3 -m src.arc3_lab memory add-fact \
  --memory runs/cn04/memory.json \
  --id rule-1 \
  --text "ACTION1 moves the player up one cell" \
  --scope game --verified --evidence e12

python3 -m src.arc3_lab memory add-hypothesis \
  --memory runs/cn04/memory.json \
  --id goal-exit \
  --text "the goal is to reach the top-right door" \
  --prediction "ACTION1=player moves up" \
  --prediction "ACTION5=door changes"

python3 -m src.arc3_lab memory rank-probes \
  --memory runs/cn04/memory.json
```

进入下一关：

```bash
python3 -m src.arc3_lab memory level-change \
  --memory runs/cn04/memory.json --level 2
```

这会归档当前关卡数据、清空 level facts/hypotheses/plan，并把已验证 game rules 降级为
`assumed`，防止旧常数直接污染新关卡。

## Python session API

`ExperimentSession` 将 prediction gate、event ledger、memory 和 checkpoint 组合在一个游戏中：

```python
from pathlib import Path

from src.arc3_lab import ExperimentSession, Step

session = ExperimentSession("cn04", Path("runs/cn04"))
session.start(initial_board, level=1)
session.memory.add_hypothesis("h1", "ACTION1 changes the board")

result = session.execute(
    [Step("ACTION1", "change", hypothesis_id="h1")],
    execute_action,
)
```

每次 transition 都会写入 append-only `events.jsonl`，memory 自动 checkpoint 到
`memory.json` 和 `MEMORY.md`。崩溃后可用
`ExperimentSession.resume("cn04", Path("runs/cn04"))` 恢复。

## Parametric-25

已创建固定 seed 环境：

```text
external/parametric_env_seed10000/
```

独立运行环境：

```text
external/arc-agi-parametric-25/.venv/bin/python
```

如需免去每条命令的 `--python`，可设置：

```bash
export ARC3_PARAMETRIC_PYTHON="$PWD/external/arc-agi-parametric-25/.venv/bin/python"
```

环境与 scorecard smoke：

- source commit：`52771f57d7a11187805b2168292aeb0719831af1`
- seed：`10000`
- 25 局全部加载成功；
- random agent 每局 3 actions；
- `1/172` level，0 wins，mean score `0.142857`。

该 smoke 只证明环境和计分闭环，不是模型基线。许可当前为
CC BY-NC 4.0 + No-Training Notice，禁止用于任何训练、微调、蒸馏或训练数据。

## Skyfall generated panel

来源为 Apache-2.0 的
[Skyfall ARC-AGI-3 game generator](https://github.com/Skyfall-Research/arc-agi-3-games)，
固定 commit `ac03407fdf00d5fc5df674bfd13547b24f4813d6`。

已生成仅含源码和 metadata 的 Arcade 兼容版：

```text
external/skyfall_environment_files/
```

它不复制每个 package 中重复的胜利 TSV，因此只有约 `464 KB`。短 ID 和类名
映射以及所有源文件 hash 记录在：

```text
research/SKYFALL_GENERATOR_EDITION.json
```

可复现命令：

```bash
python3 -m src.arc3_lab.skyfall static-audit \
  --repo external/skyfall_arc_agi_3_games \
  --output research/SKYFALL_GENERATOR_STATIC_AUDIT.json

python3 -m src.arc3_lab.skyfall prepare \
  --repo external/skyfall_arc_agi_3_games \
  --environment-dir external/skyfall_environment_files

python3 -m src.arc3_lab.skyfall verify \
  --environment-dir external/skyfall_environment_files
```

Python 3.12 runtime 重放和 Arcade smoke：

```bash
/tmp/skyfall-py312/bin/python -m src.arc3_lab.skyfall runtime-audit \
  --repo external/skyfall_arc_agi_3_games \
  --output research/SKYFALL_GENERATOR_RUNTIME_AUDIT.json

/tmp/skyfall-py312/bin/python -m src.arc3_lab.skyfall arcade-audit \
  --repo external/skyfall_arc_agi_3_games \
  --environment-dir external/skyfall_environment_files \
  --output research/SKYFALL_GENERATOR_ARCADE_AUDIT.json

/tmp/skyfall-py312/bin/python -m src.arc3_lab.skyfall taaf-smoke \
  --environment-dir external/skyfall_environment_files \
  --taaf-src research/vendor/taaf-bundle/src/tufa-arc-agi-framework/src \
  --output research/SKYFALL_GENERATOR_TAAF_SMOKE.json

/tmp/skyfall-py312/bin/python -m src.arc3_lab.random_smoke \
  external/skyfall_environment_files \
  --panel skyfall_generated \
  --max-actions 3 \
  --seed 0 \
  --output research/SKYFALL_GENERATOR_RANDOM_SMOKE_SCORECARD.json
```

验证结果：

- 11/11 局可加载；
- 85 关；
- 2,266 个 canonical actions 与 3,111 个渲染帧逐帧一致；
- 11/11 最终 `WIN`；
- 55/55 validated seed 两次启动结果一致；
- canonical actions 通过 `arc_agi` 官方 offline Arcade 和 scorecard 重放，
  11/11 完成，panel score `100.0`；
- 通过 exact MIT TAAF `GameAPI` 对 11 局分别执行 start/action/finish/score，
  11/11 无错误；
- Arcade 随机 smoke 覆盖 11 局、每局 3 actions。

该 panel 只有一个胜利轨迹/局，失败、反例和恢复标签未随 package 发布，因此
`training_allowed=false`，只用于本地 OOD、动作/动画/计分接口和工具回归。它
不能预测 Kaggle hidden score。

## 测试

```bash
python3 -m unittest discover -s tests -p 'test_arc3_lab_*.py' -v
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

平台测试覆盖：

- claim parser 和所有 grader；
- parse fail before paid action；
- mismatch batch truncation；
- event/animation/crop/pixel/Png；
- layered memory、probe ranking 和 level transition；
- 固定 panel；
- game-cluster bootstrap 和 pass 不足 verdict；
- RunMatrix 持久化；
- ExperimentSession resume 与 memory evidence 连接。

当前完整测试集为 `163/163` 通过。
