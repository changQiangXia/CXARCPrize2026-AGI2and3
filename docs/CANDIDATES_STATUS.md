# 当前候选状态

## 最新快照（2026-11-02 20:45 Asia/Shanghai）

- Anchored adapter remote dev v1 已完成：
  - kernel `intoxicatinglips/arc2-adapter-rule-sparse-anchored` v1；
  - 120 tasks / 172 outputs，schema valid；
  - 3 个真实 GPU dev tasks 为 `31f7f899`、`8f3a5a89`、`6e453dd6`；
  - 仅 `8f3a5a89_0` exact，baseline/candidate 均 `1.0` task unit；
  - changed outputs `0`、attempt-1 changes `0`、known losses `0`；
  - 三个任务均 `adapter_anchor_in_primary=false`，adapter 分支未被触发；
  - 结论：链路成功，但 adapter 增益未被本次 dev 验证，降为 fallback；
  - receipt `research/ARC2_ADAPTER_ANCHORED_DEV_AUDIT_20261102.json`。
- 新增 local challenger：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_evgen_structural_sparse/`
  - exact Evgen V21 dual-pass base；
  - attempt 1 继续固定为 pass-A KGMon top-1；
  - top-1 agreement 时，attempt 2 取 KGMon/probmul 两者中结构差异更大的 runner-up；
  - 再叠加严格 `3/4` pass×metric top-2、两个独立 pass 均 supported、
    且至少一次 rank 1 的 consensus 第三候选；
  - exact-rule、connector、code-pack 均保留，且只改 attempt 2、各自 fail-open；
  - frozen 120-task NVARC-A pool：`31.8333 -> 32.8333 -> 33.8333 -> 34.8333`；
  - 新增 `c7f57c3e_0`、`800d221b_0`，零已知损失；
  - 七个独立 panel 全部 zero-loss，其中仅两个输出发生变化；
  - Astra 另给出 `+1.0`，sparse experts 另给出 `+1.5`
    task-normalized units，共四个 disjoint exact、零损失；
  - frozen local composite reference 为 `37.3333/120 = 31.1111%`；
  - 当前 notebook `289,575` bytes，SHA-256
    `9e6ebb87d3db2db1585ffe292183ef5c174b245dea102af2de250bf32ac8e25e`；
  - static validation 全通过，Kaggle runtime full regression `260 passed`；
  - 单卡串行 smoke 已完成（`821.49s`）：generic runner 只生成 pass A，
    `c7` 的 A 池无 truth；cache 中获胜候选实际是 pass B probmul rank 1，
    因此 `c7` 增益仍需线上 A+B 确认；
  - connector/code-pack 的 `cbebaa4b_0/_1`、`f560132c_1` 全部 exact，
    attempt-1 零改动，final smoke `0 -> 1.5` task units，零错误；
  - 随后补跑真实 Evgen A/B（`1817.47s`，A `931.90s`/B `885.57s`）：
    `c7` 在 A 缺失、B 三指标均 rank 1；`800d` 在 A 三指标均 rank 2；
    finalizer replay `2/2`，attempt-1 零改动，零 changed output；
  - 未 push、未 dev、未 scoring，需要用户明确批准。
- 新增半成本 schedule challenger：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_lux_structural/`
  - 来自 `luxluxshan/arc2-nvarc-v1` 的半成本双 pass 源；
  - 64 TTT sequences / 8 views，A/B 两套独立 seed；
  - 保留 public 源报告的 `33.89–35.97` LB 运行区间，但明确视为
    未由本包独立复现的 stochastic source claim；
  - attempt 1 固定为 pass-A KGMon top-1；
  - 使用同一个 structural + `3/4` consensus selector；
  - 不含 adapter、exact-rule 或 sparse experts，定位为 schedule A/B arm；
  - notebook `72,093` bytes，SHA-256
    `c15de1e6330536f0e6ca87107c516fa4212b7987d8d0c0cc1a50dcdb92ad8014`；
  - A/B 单卡 smoke 已完成（`1930.54s`）：A 14 shards/17 samples，
    B 16 shards/24 samples；`c7` A 缺失、B rank1，`800d` A rank2，
    最终 `2/2`，attempt-1 零改动；
  - 另有全复合 challenger
    `candidate_arc2_lux_expert_composite/`：已叠加 Astra、exact-rule、
    connector、code-pack；notebook `272,947` bytes，SHA-256
    `a84ddfa4bd00938889fd1f05b9bd30f02ab4660f7d3467282025e4f3b3d8b1f9`；
    static validator 全通过，A/B replay `2/2` 且零改动；
  - 未 push、未 dev、未 scoring。
- 公开 notebook 的 symbolic 组件已审计并淘汰：
  - 标题 `35.9` 的 LOO-DSL 在 public evaluation/独立 stress 上
    `LOO_verified=0`；test-shaped 的 19 个 exact 全部已被现有
    82-output exact-rule union 覆盖；
  - 标题 `33.89+` 的 verified-geometry 在 public evaluation 仅给出
    3 个已由 neural/Astra 解决的 exact，test-shaped 0 trigger；
  - 两者均没有净新增 coverage。
- 当前 dev 选择顺序（仍需用户批准）：
  1. `candidate_arc2_evgen_structural_sparse`：稳健主候选；
  2. `candidate_arc2_lux_expert_composite`：高上限挑战者；
  3. `candidate_arc2_evgen_consensus_sparse`：已验证 fallback；
  4. anchored adapter：integration-valid，但 dev 未触发 adapter 分支。

## 最新快照（2026-11-02 09:33 Asia/Shanghai）

- 新增完整 high-score challenger：
  `kaggle_kernels/candidate_arc2_koushik_object_union_stable_seed/`
  - Koushik/Astra/V23 + exact-rule/object-remap + verified-search + rule skip；
  - 仅把 process-random scoring seed 改成 CRC32；
  - notebook `923,073` bytes；
  - notebook SHA-256
    `013b8749190209adfc661650c7adeaad4e1b3b491acb428a2698202a00919267`；
  - static validator 全通过；
  - 控制公开血统记录为 `33.89`，尚未远程验证；
  - 比单独 V23 stable 更完整，作为 high-score challenger。
- 当前有两条待批准路线：
  - high-score：Koushik object-union stable seed；
  - safe fallback：NVARC Astra/rule non-LOO。

## 最新快照（2026-11-02 09:31 Asia/Shanghai）

- 新增 high-score challenger：
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_v23_stable_seed/`
  - exact Koushik/V1/Astra/V23 控制；
  - 仅把 scoring augmentation 的 `hash(bk)` 改成 CRC32 stable seed；
  - 不改模型、TTT、Astra、structural V23 或 attempt 顺序；
  - notebook `73,823` bytes；
  - notebook SHA-256
    `a300fdb6150c4fea542b1a739589e9d0d879826841c162fb5cf3bb5b7f1e01e4`；
  - 控制图像公开记录为 `33.89`，stable-seed 版本尚未线上验证；
  - static validator 全通过；
  - 仅作为 high-score challenger，需用户批准 dev，不可直接 scoring。

## 最新快照（2026-11-02 09:25 Asia/Shanghai）

- 新的 safe local fallback：
  `kaggle_kernels/candidate_arc2_nvarc_astra_rule/`
  - source-bound NVARC adaptive base；
  - staged LOO 明确禁用；
  - Astra/D4 + structural V23 + exact-rule/object-remap；
  - overlays 只改 `attempt_2`、冻结 `attempt_1`、fail-open；
  - notebook `257,356` bytes；
  - notebook SHA-256
    `c5127ce22e14d1dcd8b013452b12a83510a294c2e6f746956598dea3c953fa34`；
  - source-bound 8-task control 为 `62.5`，staged LOO 曾降到
    `58.3333`，因此采用 no-LOO；
  - no-LOO b6 regression probe：`b6f77b65_0/_1/_2` 全部 selected，
    truth ranks `2/1/2`；
  - frozen NVARC-A 120题 replay：
    `26.9444 -> 29.4444`，Astra/V23 3个 promotions，rule union 0；
  - static validator 全通过；尚未推送 dev/scoring。
- 该 fallback 优先级高于 compact staged candidate；后者仅保留为
  research artifact。

## 最新快照（2026-11-02 09:24 Asia/Shanghai）

- 重大非退化裁决：
  - source-bound staged compact candidate 在 8 题 confirmation 只有
    `58.3333`，control `62.5`；
  - `b6f77b65_0` 与 `b6f77b65_2` 在 staged pool 中均落到 rank 3，
    被淘汰；
  - staged LOO 不能再作为当前 finalist；
  - 4 题 `75` 不足以证明非退化，必须以 8 题/更大 panel 为准；
  - 报告
    `arc-prize-2026-arc-agi-2/research/ARC2_NVARC_CONFIRM8_REGRESSION_20261102.md`。
- 保留的可靠组件：
  - source-bound NVARC base + rank fusion；
  - Astra/D4；
  - structural V23；
  - exact-rule union；
  - stable scoring seed。
- 下一步转向“非-LOO Astra/rule”安全基线；没有新的 remote 授权。

## 最新快照（2026-11-02 09:21 Asia/Shanghai）

- 当前 compact 机制候选（已被 confirm8 淘汰为 staged finalist）：
  `kaggle_kernels/candidate_arc2_nvarc_staged_loo_astra_rule/`
  - source-bound NVARC staged LOO；
  - stable CRC32 scoring seed；
  - Pacer tail 默认开启；
  - 压缩嵌入 Astra/D4、structural V23、exact-rule/object-remap；
  - overlays 只改 `attempt_2`、冻结 `attempt_1`、fail-open；
  - notebook `257,355` bytes，远低于 1 MiB；
  - notebook SHA-256
    `7627302a8a95172222a849f0d1a6fcb0503c3ee31b1732f9cad239e36df19f1c`；
  - fixed staged panel：`25 -> 75`，零 selected loss；
  - full 120-task frozen NVARC-A replay：
    base `26.9444` -> Astra/V23 `29.4444` -> rule union `29.4444`，
    `3` 个 attempt-2 promotions，attempt-1 改动 `0`；
  - 尚未推送 dev/scoring；需要用户明确批准。
- 报告：
  `arc-prize-2026-arc-agi-2/research/ARC2_NVARC_STAGED_LOO_ASTRA_RULE_20261102.md`.

## 最新快照（2026-11-02 09:20 Asia/Shanghai）

- 新 canonical local finalist：
  `kaggle_kernels/candidate_arc2_nvarc_staged_loo_rule_structural/`
  - source-bound NVARC staged LOO；
  - stable CRC32 scoring seed；
  - Pacer tail 默认开启；
  - verified structural V23 experts；
  - exact-rule + object-remap union，后于 structural 执行；
  - 两个 overlay 都只改 `attempt_2`、冻结 `attempt_1`、fail-open；
  - notebook `995,549` bytes，距 1 MiB 上限 `4,451` bytes；
  - notebook SHA-256
    `3930da7d5eac793a266fd37aa9d2a9a7519b9b4add662bb114c83e05921814a1`；
  - static validator 全通过；
  - source-bound staged panel `25 -> 75`，两种调度运行均零 selected loss；
  - structural V23 公开审计 `+1.6667`，2 个新增 exact、0 loss；
  - frozen NVARC-A full 120-task CPU replay：
    rank-fusion `26.9444` -> structural `28.6111`，`0` attempt-1 change；
    rule union 在该 split 上 `0` 次触发；
  - 尚未推送 dev/scoring；需要用户明确批准。
- 详细报告：
  `arc-prize-2026-arc-agi-2/research/ARC2_NVARC_STAGED_LOO_RULE_STRUCTURAL_20261102.md`.

## 最新快照（2026-11-02 08:34 Asia/Shanghai）

- 发现并修复候选源绑定问题：
  - 本地 staged 实验使用
    `kaggle_kernels/candidate_nvarc_adaptive/local_work/`；
  - 旧远程 staged 包却由 Koushik 父 notebook 构建；
  - 旧包还存在 process-random `hash(bk)` scoring seed。
- 新本地 finalist：
  `kaggle_kernels/candidate_arc2_nvarc_staged_loo/`
  - 逐行绑定 NVARC adaptive 源；
  - staged LOO 无条件激活；
  - CRC32 stable scoring seed；
  - Pacer tail 默认启用；
  - notebook SHA-256
    `75f082a7d272220d33656a36e5241b8237ea609aeadb770ec1219817be37eb38`；
  - fixed panel A-only：control `25` -> candidate `75`，零 selected loss；
  - fixed panel tail-enabled：control `25` -> candidate `75`，零 selected loss；
  - two runs 的 exact 集互补：
    A-only `31f7f899/8f3a5a89/eee78d87`；
    tail-enabled `8f3a5a89/800d221b/eee78d87`。
- 新 rule-union finalist：
  `kaggle_kernels/candidate_arc2_nvarc_staged_loo_rule_union/`
  - 在 source-bound NVARC staged LOO 上加入 exact-rule/object-remap
    union，只改 `attempt_2`；
  - notebook `989,041` bytes，距 1 MiB 上限 `10,959` bytes；
  - notebook SHA-256
    `6ba627012192236a658129a1ced3fd45720496863eaef4573bcabae9e5ba3ce8`；
  - static validator 全通过，包含 rule modules、源码绑定、staged
    activation、stable seed、tail 和 fail-open 检查；
  - public-evaluation rule arm 触发 `0`，只作为 hidden test-shaped 的高精度
    hedge；
  - 尚未推送 dev/scoring，需用户明确批准。
- 该候选尚未推送 dev/scoring；需要用户明确批准。
- tail-reopen 调度变体：
  - 允许 A+B 对多候选输出继续重跑；
  - fixed panel 从 source-bound `75` 降到 `50`；
  - `800d` truth 在 A+B raw rank 3，未进 top two；`31f` A+B 均无 truth；
  - kill，不并入最终候选。
- 旧的 staged Koushik stable-seed 单改候选直接跑 panel 只有 `25`，仅保留为
  source mismatch 证据，不推进。
- 相关报告：
  `arc-prize-2026-arc-agi-2/research/ARC2_NVARC_SOURCE_BINDING_20261102.md`
  和
  `arc-prize-2026-arc-agi-2/research/ARC2_NVARC_STAGED_LOO_LOCAL_PANEL_20261102.md`.

## 最新快照（2026-11-02 06:57 Asia/Shanghai）

- staged-LOO remote dev v2：
  - kernel status `KernelWorkerStatus.COMPLETE`（`22:25:22Z`）；
  - `800d221b_0` 与 `eee78d87_0` exact；
  - `31f7f899_0` 未复现，dev `Reload score: 5.0`；
  - 输出结构有效、无规则 overlay 改动；
  - **不提交 scoring，不再重推该版本**；
  - receipt
    `arc-prize-2026-arc-agi-2/research/ARC2_STAGED_LOO_DEV_V2_RECEIPT_20261102.json`。
- staged-LOO 八题 / 十四输出 A-only preservation confirmation：
  - control `62.5`；
  - staged `62.5`；
  - 全部八个已解输出保留，零 selected loss，零 timeout；
  - staged 为 `d35bdbdc_1` 生成了新的 oracle candidate，但未能进入
    top two，因此本轮只确认非退化，不声称新增分数；
  - artifact
    `arc-prize-2026-arc-agi-2/research/ARC2_STAGED_LOO_CONFIRM8_A_ONLY_20261102.json`；
  - 报告
    `arc-prize-2026-arc-agi-2/research/ARC2_STAGED_LOO_CONFIRM8_20261102.md`。
- staged-LOO scope probes（固定四题，控制 `25`）：
  - `all`：`75`，新增 `31f7f899/800d221b`；
  - `no_embed_head`：`75`，新增 `31f7f899/8f3a5a89`，是互补臂；
  - `attention`：raw `50`，丢失 `eee78d87`，kill；
  - head-delta `0.5`：`25`，无增益，kill；
  - 结论：暂无可部署的单次 decode scope 同时保留全部已知增益。
- scoring 回执复核：
  - ref `57882265`；
  - `2026-11-01T21:56:09Z` 平台状态仍为 `SubmissionStatus.PENDING`；
  - 未查询或干涉 public/private score，用户继续负责线上观察。
- 新预注册 `H_STAGED_LOO_SCOPE_GUARD`：
  - `no_embed_head`：LOO continuation 冻结 `embed_tokens` 和 `lm_head`；
  - `attention`：只更新 `q/k/v/o`；
  - 目标是保留已见 staged 增益并减少输出漂移；
  - 已增加串行 runner 支持，并关闭本地 A-screen 后无必要的 B-tail；
  - localized tests 为 `6 passed`。
- 当前只运行一个本地 GPU 作业：
  `research/arc2_staged_loo_scope_nohead4_run`；未并行训练。

## 最新快照（2026-11-02 05:25 Asia/Shanghai）

- 新 primary local finalist：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_koushik_staged_loo_object_union_skip/`
  - kernel
    `intoxicatinglips/arc2-koushik-staged-loo-object-union-skip`；
  - 先跑 ordinary 128-sequence task TTT，再以 `1e-5` 继续跑 24 个
    leave-one-demonstration-out rows；
  - 相较于 mixed LOO，避免了重新打乱全局数据造成的已知解丢失；
  - fixed gain/preserve panel：control `25.0` -> staged `75.0`；
  - 新增 `31f7f899_0`、`800d221b_0`，保留 `eee78d87_0`，零损失；
  - notebook SHA-256
    `dd82856b94814098d5e26f8d495a6caa352c49c39d879d241b26071d35509a13`；
  - metadata SHA-256
    `e1a29ce29fcfce11f9424d326a1a55c3ad1ed5b5976524870762b84052e5f6d2`；
  - manifest SHA-256
    `8ac82780fafa4df45a2dd60fdc893bdd455d4d8dd75b3ea72296dd02c85ebb98`；
  - notebook `927,760` bytes；static validator 全通过；
  - dev 已推送：version 2，2026-11-01 21:25:58Z
    （version 1 为同一已验证包的首次推送）；
  - dev task 覆盖 `31f7f899`、`800d221b`、`eee78d87`。
- learning-rate probes：
  - `1e-5`：保留 `eee78d87`，新增 `31f7f899/800d221b`，未新增
    `8f3a5a89`；
  - `2e-5`：可命中 `8f3a5a89`、保留 `eee78d87`，但会丢失
    `31f7f899`，且不能稳定命中 `800d221b`；
  - adaptive `1e-5/2e-5` 路由没有带来可复现的额外收益，未采用。
- mixed-corpus LOO candidate：
  - dev version 1 已完成；
  - 因 `eee78d87` preservation 丢失，明确禁止 scoring；
  - 保留文件不删除，作为失败证据。
- 当前 scoring control：
  - `intoxicatinglips/arc2-koushik-astra-object-union-skip` version 1；
  - ref `57882265`，receipt 状态 `PENDING`；
  - 当日 scoring 名额已使用。
- 未上传数据；public model 与 private candidate 状态未改变。

## 最新快照（2026-11-02 04:20 Asia/Shanghai）

- 新 primary local challenger：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_koushik_task_loo_object_union_skip/`
  - kernel
    `intoxicatinglips/arc2-koushik-task-loo-object-union-skip`；
  - 在每题普通 128-sequence TTT 之外，对每个可见 demonstration
    做一次 leave-one-demonstration-out query，并为每个 holdout 增加一组
    D4/colour augmentation；
  - 三 demo 任务从 128 steps 增至 152 steps，约 `+18.75%` 训练；
  - notebook `926,531` bytes；
  - notebook SHA-256
    `628c40327a224b908e7d287ef6596adebbb05317af98fce35e0d1370f3ac686d`；
  - metadata SHA-256
    `9ee63c43d74478ca1c9d95d4e0b84ff892be67ab4522a16c4e99850aa9cb1d0f`；
  - manifest SHA-256
    `bb2d97df26cd1834fa958e1127ec3bcf1de98c57632317526d0ba941853ad03f`；
  - static validator 全通过；完整回归 `218 passed`；
  - version 1 已于 2026-11-01 20:12:59Z 推送 dev；
  - mixed-corpus LOO 在 preservation control `eee78d87` 上丢失正确
    attempt 1，故该版本**不得用于 scoring**；dev 仅作为链路检查。
- task-LOO fixed A-only screen：
  - control `0.0`；
  - LOO `75.0`；
  - exact：`8f3a5a89_0` rank 2、`31f7f899_0` rank 2、
    `800d221b_0` rank 1；
  - 四题均无 timeout、零 selected loss；
  - artifact
    `arc-prize-2026-arc-agi-2/research/ARC2_TASK_LOO_SCREEN4_A_ONLY_20261102.json`。
- dev control preservation `6e453dd6`：
  - control `100.0`；
  - LOO `100.0`；
  - attempt 1 正确且未丢失；
  - artifact
    `arc-prize-2026-arc-agi-2/research/ARC2_LOO_PRESERVATION_6E_A_ONLY_20261102.json`。
- 已推 scoring 的 control：
  - `intoxicatinglips/arc2-koushik-astra-object-union-skip` version 1；
  - submission ref `57882265`；
  - receipt 状态 `PENDING`；
  - 当日 scoring 名额已用尽。
- 本地 code-agent 支线已 kill：
  - `Qwen2.5-Coder-7B-Instruct` 在 4 题或单题 16 次采样中均提取到合法
    Python 程序，但没有任何程序复现全部 demonstrations；
  - 未上传模型、未构建 Kaggle candidate。
- full-data D4 adapter 4 题 screen：
  - control `0.0` -> adapter `25.0`；
  - 净新增 `8f3a5a89_0`，零损失；
  - 该增益与更早 holdout adapter 已知增益重叠；
  - `800d221b` truth 在 adapter A+B rank 3，但安全 75% 支持门未触发，
    因此未进入 selected submission。
- 未并行本地 GPU 任务；未上传数据。

## 最新快照（2026-11-02 02:32 Asia/Shanghai）

- 新建 primary local finalist：
  `kaggle_kernels/candidate_arc2_koushik_aggressive_object_union_skip/`
  - kernel
    `intoxicatinglips/arc2-koushik-astra-object-union-skip`；
  - 把 exact-rule + verified-search precompute 前移到模型 starter 之前；
  - starter 从 GPU queue 过滤所有完全规则覆盖 task；
  - test-shaped 预期跳过 `76/240` tasks、覆盖 `82` outputs；
  - verified search 预过滤 `67` tasks，实际搜索 `173`，得到 `9`
    个 cache 输出；
  - `attempt_1` 字节冻结，只允许唯一规则覆盖 `attempt_2`；
  - notebook `922,935` bytes；
  - notebook SHA-256
    `98ae73539edd31367215d005e0b90501837bba8d62223a60b0149d9a8957345f`；
  - metadata SHA-256
    `b01bb90f8b583d23bb8b91fc84b94d157ebe2401b1168b81deab75db7840564a`；
  - manifest SHA-256
    `7144232bfce29e9b89300924d327157ed11fc863fd6c5f9f92556dd69976d714`；
  - static validator 全通过；
  - `kaggle` conda 环境完整回归 `204 passed`；
  - 真实 precompute smoke：240 tasks、67 prefiltered、173 searched、
    9 entries、76 skip tasks、82 coverage outputs、0 error、101.9s；
  - public-evaluation/dev smoke：120 tasks、0 exact-prefiltered、
    120 searched、0 verified entries、0 skips；dev 路径完全回落到
    Koushik 模型；search 耗时 100.6s；
  - eval smoke SHA-256
    `55327156ec82ffb12d14a5a8e948148c7d70c481cd4568a4252c61882da8f527`；
  - smoke SHA-256
    `a38da3884adc38eb1e3016fcf6051f5e5b5a8bc50940ca4d293beeedb225d334`。
- 候选层级：
  - primary：Koushik object-union skip；
  - control：Koushik object-union（不 skip）；
  - challenger：triple-pass object-union。
- 新增 CPU-only deterministic fallback：
  `kaggle_kernels/candidate_arc2_rule_only_object_union/`
  - 无模型、无 GPU、无 model source；
  - notebook `843,906` bytes；
  - notebook SHA-256
    `623df6a7f86906e71c8cb4ff2958123023f5263a19e7a2347e3d1249356d904c`；
  - metadata SHA-256
    `bb6c48165488edaeaa292fea1eb5731491de6613081c3ddb8b9df6b230ee3097`；
  - manifest SHA-256
    `2d2c89dd8d8ac22249176f6058e3b49d2b496f9d9ec1bdf1f6b91ff3ad915fc1`；
  - runtime smoke：240 tasks / 259 outputs、76 covered tasks、
    82 covered outputs、173 searched、9 cache entries、0 schema error；
  - smoke SHA-256
    `6fd8399dc9d3afb7d9ed374e86a8fc07311eeb4f2c11a63121fa08ecc0b31772`。
- 未 push、未 dev、未 scoring、未上传数据。

## 最新快照（2026-11-02 02:20 Asia/Shanghai）

- 新建更轻量的 ARC2 Koushik/Astra object-union finalist：
  `kaggle_kernels/candidate_arc2_koushik_aggressive_object_union/`
  - kernel
    `intoxicatinglips/arc2-koushik-astra-object-union`；
  - 保留已知 public 血统的 Koushik v1 + D4 Astra + structural V23；
  - 在 finalizer 前增加 exact-rule + object-remap + verified-search
    union；
  - verified search 先做 exact-rule 预过滤：67 tasks 跳过，173 tasks
    实际搜索，得到 9 个安全输出；
  - `attempt_1` 字节冻结，只允许替换 `attempt_2`；
  - rule union test-shaped 为 `82` exact / `76` tasks /
    floor `31.6667`，wrong `0`；
  - notebook `920,742` bytes；
  - notebook SHA-256
    `94f2ead93646bea9bedf179fbe187a342ce39f9d9ae43c28baaa31622f903620`；
  - metadata SHA-256
    `40c3769019a5a31a6deb70a311b294ac246801c8b81fd0963239f87692a00b5d`；
  - manifest SHA-256
    `e700bf1762a670d33db3f6d9de8e5d4c960196abbe00d69cc6cc6223ad26db13`；
  - static validator 全通过；
  - `kaggle` conda 环境完整回归 `204 passed`；
  - 真实 precompute smoke：240 tasks、67 prefiltered、173 searched、
    9 cache entries、0 error、4 workers、76.0s；
  - smoke SHA-256
    `6cadb71a22144cdaf47007b9aa5ff3b4347ffd762b35c4475c0f2035eb074c33`。
- 选型：
  - Koushik object-union 作为低方差首选，notebook 余量更大、模型路径
    更少；
  - triple-pass object-union 保留为高方差 challenger。
- object-level D4 + translate/recolour 扩展已 kill：
  - test-shaped 只有 1 个唯一命中且与旧规则重叠；
  - public evaluation 120 题为 0 唯一命中；
  - 净新增 exact `0`，未并入任何候选。
- 未 push、未 dev、未 scoring、未上传数据。

## 最新快照（2026-11-02 01:52 Asia/Shanghai）

- 新 ARC2 rule-only 最强候选：
  `kaggle_kernels/candidate_arc2_rule_skip_object_remap_union/`
  - kernel
    `intoxicatinglips/arc2-rule-skip-object-remap-union`；
  - 在 verified-search union 基础上增加 object move/recolour programme；
  - programme 从 demonstrations 推断，只接受 1,000 题全量零错误的安全
    signature，不使用 task ID 或答案表；
  - test-shaped 精确规则从 `81/75` 提升到 `82/76`
    （output/task）；
  - task-normalized rule floor `31.2500 -> 31.6667`；
  - 新增精确输出 `342dd610_0`，wrong `0`；
  - 完整 training 为 `346` exact / `328` tasks / wrong `0`；
  - 独立 120 题 public evaluation / 172 outputs 上规则并集触发 `0`
    个唯一预测；因此规则增益只能由 test-shaped 审计证明，不能由线上
    dev 集合验证。
  - notebook SHA-256
    `d1e63504b050ea9d65e94c7a133a8435ce1453fa059493c1a0f920bd7f63db59`；
  - metadata SHA-256
    `109001c436d2b945d266fc2ed233a214db4661a13a4312e11abe7bd2044dc79d`；
  - manifest SHA-256
    `4fe42615df9345d3a72e837d371cd577dcb58e37203843ff0756494d48cf33d3`；
  - notebook `996,440` bytes，距离 1 MB 上限 `3,560` bytes；
  - extended modules 以 zlib 压缩嵌入，完整源码和 hash 记录在 manifest；
  - 静态 validator 全通过，`kaggle` conda 环境完整回归 `201 passed`。
- 发布前发现并修复 verified-search 数据依赖顺序问题：
  - 旧 notebook 在 `rule_data` 定义前调用 `build_cache`，异常会被
    fail-open 吞掉，导致线上搜索缓存为空；
  - 已把 search block 移到 `rule_data` 定义之后；
  - builder 和 validator 新增
    `rule_data_defined_before_search` 门禁；
  - 预计算还显式绑定 `ARC_VERIFIED_SEARCH_CACHE`，避免非 Kaggle cwd
    下 union 读不到刚写出的 cache；
  - 最终 notebook precompute cell 已本地端到端执行：
    exact-rule 预过滤 `67` tasks，实际 search `173` tasks，得到 `9`
    个 verified-search 唯一输出；最终 rule-skip `76/240` tasks、
    `82` exact outputs、wrong `0`；
  - runtime smoke：
    `research/ARC2_RULE_SKIP_RUNTIME_SMOKE_20261102.json`
    SHA-256
    `346fc86351b39414925e0c35f269a523f93680e226475fc3c2a59f445267fe63`；
  - 旧的未推送文件已移入
    `/root/arc2_artifacts/superseded_candidates/` 保留，不再用于候选。
- 新审计与结论：
  - `research/ARC2_EXTENDED_RULES_AUDIT_20261102.json`
    SHA-256
    `cd7cd36d8333a87b6e5a4bb73b46648927fbe3e922a7ee0134fde048132c19ca`；
  - `research/ARC2_OBJECT_REMAP_UNION_20261102.md`；
  - 公开情报刷新与来源 hash：
    `research/ARC2_PUBLIC_INTEL_20261102.md`；
  - 排序后的后续改进计划：
    `research/ARC2_IMPROVEMENT_PLAN_20261102.md`；
  - stdlib DSL test audit：10 个唯一输出、10 个精确；
  - 1,000 题 raw audit 暴露 `df9fd884` 错误，已按 programme signature
    排除。
  - `stdlib` depth-3、`2s/task` 复查仍只有同样的 10 个唯一精确输出，
    相对 depth-2 无新增覆盖。
- 本轮公开区/ skill 调研的负结果：
  - demo-swap / demonstration-consistency 在 172 outputs 上
    `S1_base 3W/12L`、`S1_ttt 2W/5L`，独立 checker OL 为
    `1W/5L`，拒绝作为独立 selector；
  - 只在 S0 两槽相同时填 demo-swap challenger 的数学安全版本也是
    no-op：172/172 outputs 的 S0 top2 已经不同，0 slots changed、0 gain；
  - decision-relevant cross-family P4 在真实 ARC 上为 identity，
    submission byte-identical，无增益；
  - 44-primitive symbolic synthesizer v2 虽有 24 个 output 的
    either-attempt exact，但 exact-program 仅 8 个，唯一组合增益 `0`，
    因低精度 fallback 拒绝。
  - object-level D4 + translate/recolour 并行搜索在 240 题上仅有 1 个
    唯一命中，且与既有 `25ff71a9` 规则重叠；净新增 exact `0`，
    已 kill，未并入候选。
  - 本地 3 题 fill-only deep pass 已完整跑完：3/3 terminal、0 timeout、
    attempt-1 changes `0`、loss `0`，但 net-new exact `0`；
    `f560132c_0` 只把一个 duplicate attempt 2 换成非 truth grid；
    预注册结论 `kill_starved_deep`。
- 未 push、未 dev、未 scoring、未上传数据。

## 最新快照（2026-11-02 01:10 Asia/Shanghai）

- 新建 ARC2 rule-skip + verified-search union 最终候选：
  `kaggle_kernels/candidate_arc2_rule_skip_frozen_union/`
  - kernel
    `intoxicatinglips/arc2-rule-skip-verified-search-union`；
  - 以 rule-skip frozen-primary exact-plus 为父候选；
  - 在 Pass A 前动态运行 MIT-0 公共 CPU verified search，再与
    base + supplemental exact rules 做唯一并集；
  - 公共搜索程序先经过 1,000 题全量审计，只保留“至少精确命中一次且
    零错误”的 46 个程序；
  - test-shaped 规则并集从 `72` 个 output / `67` 个 task 提升到
    `81` 个 output / `75` 个 task；
  - rule-only task-normalized floor 从 `27.9167` 提升到
    `31.2500`；
  - 净增 `9` 个精确 output、`8` 个全覆盖 task，wrong `0`；
  - 被全覆盖 task 的 A/B/C TTT 全部跳过，模型处理 task 的
    Pass-A top-1 仍字节冻结为 `attempt_1`；
  - 搜索失败时 fail-open，checkpoint daemon 持续保留并集答案；
  - notebook SHA-256
    `5fca4a824c7fa2ae611598878a490ead1ec6d621543023421d0484216d75f7e7`；
  - metadata SHA-256
    `52e6420f7810c0aec7d41989f5e38ab64e2da46515bea5e35ad41cc2a2e0641d`；
  - manifest SHA-256
    `8742f5dae5005cea3177d0f5c1cb7d3df8117feb036300440275fef2b1543472`；
  - notebook `992,384` bytes，距离 1 MB 上限仅 `7,616` bytes；
  - 静态验证全部通过；
  - `kaggle` conda 环境完整回归 `199 passed`。
- 新审计：
  - `research/ARC2_VERIFIED_SEARCH_UNION_20261102.json`
    SHA-256
    `1256eac827488579381b4d305bb3186b4b910175c307aaa603f26beb4146dd36`；
  - `research/ARC2_VERIFIED_SEARCH_CACHE_20261102.json`
    保存 46 程序白名单过滤后的 training + test cache；
  - 结论文档：
    `research/ARC2_VERIFIED_SEARCH_UNION_20261102.md`。
- 安全边界：
  - 推理不读取 task ID、答案表或 solution 文件；
  - cache key 是 demonstrations + test input 的 SHA-256；
  - RERUN 时 solution 读取分支关闭；
  - 新增候选未 push、未 dev、未 scoring、未上传数据。

## 最新快照（2026-11-01 23:41 Asia/Shanghai）

- 新增 rule-first skip 最终候选：
  `kaggle_kernels/candidate_arc2_rule_skip_frozen_plus/`
  - kernel
    `intoxicatinglips/arc2-rule-skip-frozen-primary-exact-plus`；
  - 在 Pass A 前计算 exact-rule 覆盖；
  - 当某 task 的所有 test output 都有唯一 exact rule 时，A/B/C TTT 全部跳过；
  - test-shaped 共跳过 `67` 个 task / `72` 个 output，释放约 `28%`
    task TTT 槽位给剩余难题；
  - 被跳过任务由唯一 exact rule 填 attempt 2；
  - 模型处理任务仍冻结 Pass-A top-1；
  - notebook SHA-256
    `19c2d94fafa4410d8087f68d1a8711c9015b5adf05badc58760a87a5403da74c`；
  - metadata SHA-256
    `2e98f5cc8c8779d382aaa7a08b5ffb07a3329be5c3395cf564f3ef31469a2b55`；
  - manifest SHA-256
    `ebf43db508550b6f87ce31c049f70196c3eb86b1337afe57570d6125d9a1a1d7`；
  - notebook `939,345` bytes，静态验证全部通过；
  - checkpoint daemon 也被补丁为持续写入 `rule_coverage.json` 的
    exact attempt 2，因此平台提前结束时，被跳过任务仍有规则答案。
- test-shaped rule-active 16 题 / 21 输出 half-cost A 已完成：
  - control `20/21`，task-normalized `93.75`；
  - safe duplicate rule gate：0 改动、0 增益、0 损失；
  - aggressive unique-rule attempt-2：`29623171_0` 新增精确命中，
    最终 `21/21`、`100.0`、零损失；
  - `239be575:0` 也被规则覆盖，但原 attempt 已正确，不增加分数；
  - 16/16 tasks、0 timeout、168 候选文件；
  - 报告：
    `/root/arc2_artifacts/reports/ARC2_EXACT_RULE_TEST_PANEL16_A.json`。
- 同面板 half-cost B 也已完成：16/16，无 timeout，1,065.2s task
  telemetry，168 个候选文件。
  - A control `93.75`；
  - pooled A+B `93.75`，零增益、零损失；
  - frozen A top-1 + pooled second `93.75`，零增益、零损失；
  - 再叠加 exact-rule-plus 后 `100.0`，仅新增 `29623171_0`、零损失；
  - B seed 没救回该题，但 exact rule 精确救回；
  - 报告：
    `/root/arc2_artifacts/reports/ARC2_TEST_PANEL16_AB_FINAL.json`。
- 通用规则枚举新发现 4 个高精度 color-mapped 规则：
  - `mark_double_background_vertical_separator_three`
  - `union_vertical_panels_across_separator_three`
  - `mark_double_background_horizontal_separator_eight`
  - `mark_double_background_horizontal_separator_three`
- 另从 Verantyx CEGIS 提取 2 个通用程序：
  `mod_copy_flip`、`fill_enclosed`。
- 全部 6 条规则按“演示全一致 + 唯一输出”硬门控：
  - training 1,000 题 / 1,076 输出：触发 `14`，唯一 `14`，精确 `14`，
    wrong `0`；
  - test-shaped 240 题 / 259 输出：触发 `5`，唯一 `5`，精确 `5`，
    wrong `0`；
  - 相对基础 exact-rule 库新增 training `7` 个、test-shaped `4` 个输出；
  - test-shaped exact-rule 覆盖由 `68` 升至 `72`。
  - base+supplement 规则组合自身的 test-shaped floor：
    72 个唯一精确输出、67/240 个 task、task-normalized `27.9167`、
    wrong `0`（尚未计入模型输出）。
- 模块：`src/exact_rule_library_plus.py`，SHA-256
  `0b8843b37c7942239110baaf6f26fcc727b6ba66e930c539a9fdeb4cdc1a4ae8`。
- 审计：
  `research/ARC2_EXACT_RULE_SUPPLEMENT_20261101.json`
  SHA-256
  `260029bb4632f7ef16376ff169d673596f018741dad363ed5d1614d04ec5cb60`。
- 新最强候选：
  `kaggle_kernels/candidate_arc2_koushik_aggressive_plus/`
  - kernel
    `intoxicatinglips/arc2-koushik-astra-aggressive-exact-plus`；
  - base 为 `33.89` 的 Koushik v1 + Astra + structural V23；
  - 叠加 base + supplement exact rules，test-shaped 覆盖 `72` 输出；
  - notebook SHA-256
    `660b75ba3d0a59deca3bc4dbe436e68901569f76ae369b8323ae8e897e0b5c45`；
  - metadata SHA-256
    `a93a466b87c1569b946bfd3e2672e7ba0d38ce467de18786f9344318d5bd51ac`；
  - manifest SHA-256
    `080b43120aa475a955ad4992a8461b6fd1a389fe1f5cab54db515ebd721ac370`；
  - notebook `858,676` bytes，静态验证全部通过。
- 另一新最强候选：
  `kaggle_kernels/candidate_arc2_triple_pass_frozen_plus/`
  - kernel
    `intoxicatinglips/arc2-triple-pass-frozen-primary-exact-plus`；
  - 基于 triple-pass frozen-primary exact 候选；
  - notebook SHA-256
    `6a54343e2c45e05c38e09d10838b0074d84138bdffcd121de2dbb0efe1c38b05`；
  - metadata SHA-256
    `a1692b1e611386c4dbe42e43aa049de4e39e795b8459d2f4c5b64fbcd6ae2eac`；
  - manifest SHA-256
    `6d54c8f566101cd4f1d8a7b3c8770290edc0d6a79e15e687bcd2bf6782808f19`；
  - notebook `934,478` bytes，静态验证全部通过。
- 该候选仍未 push、未 dev、未 scoring。
- 推荐 dev 双候选与选择理由：
  `research/ARC2_FINAL_CANDIDATE_SHORTLIST_20261101.md`
- 完整项目回归为 `195 passed`。

## 最新快照（2026-11-01 23:00 Asia/Shanghai）

- half-cost A/B seed-ensemble pilot 已自然结束并通过：
  - A `8/8`、`2,212.8s`；B `8/8`、`2,091.6s`；均无 timeout；
  - control `1.8333`；
  - A 单独 `2.8333`，新增 `31f7f899_0`、`8e5c0c38_0`，但丢
    `8e5c0c38_1`；
  - B 单独 `2.8333`，新增 `31f7f899_0`，零损失；
  - pooled A+B `3.3333`，两个新增、零损失；
  - 冻结 control full-cost A top-1 后仍为 `3.3333`，attempt-1 changes `0`；
  - 冻结 half-cost A top-1 后仍为 `3.3333`，但相对旧 control 有 7 个
    first-attempt 不同，因此需要独立 test-shaped 复验。
  - 文档：`research/ARC2_HALFCOST_PILOT8_RESULT_20261101.md`
  - 报告：
    `/root/arc2_artifacts/reports/ARC2_HALFCOST_PILOT8_FINAL.json`
- 新建立 test-shaped rule-active panel：
  `research/arc2_exact_rule_test_panel16/`
  - 16 题 / 21 输出；
  - 所有输出均有唯一 exact-rule 预测；
  - 与公开 training task 内容一一对应，可在推理结束后使用公开 labels 评分；
  - half-cost A 已串行启动，B 将在 A 自然退出后启动。
- 当前 GPU 只有一个 half-cost A 进程，未启动新的训练或并行实验。
- 新增 triple-pass frozen-primary 候选：
  `kaggle_kernels/candidate_arc2_triple_pass_frozen_exact/`
  - kernel
    `intoxicatinglips/arc2-triple-pass-frozen-primary-exact`；
  - 基于公开 triple-pass half-cost NVARC 源码（notebook SHA-256
    `a3cf139d6142c1e3661596ac4cded2c7a40ee64e0781188f24be37746a37ed2b`）；
  - Pass-A top-1 作为 attempt-1 硬冻结；
  - attempt-2 取 A/B/C pooled 中第一个不同候选；
  - 唯一 MIT-0 exact rule 随后可替换 attempt-2；
  - notebook SHA-256
    `db73fca51ce54e405b4d1606f61a4841abef35da63ebc81d8f1fba27d7cdcc88`；
  - metadata SHA-256
    `628991b3e0467d8d1ef2b1eb79f449d3e1459d91e8e9ce78dca16f3e3a5c5b53`；
  - manifest SHA-256
    `2abef66c5e1151533ee8afb2ce13cab6b6e239b6afb4f5085a5990f48584c360`；
  - notebook `925,192` bytes，静态验证全部通过；
  - upstream 的 `35.9 LB` 只作为来源标题记录，不归因给当前未评分候选。
- 完整项目回归为 `190 passed`。

## 最新快照（2026-11-01 22:53 Asia/Shanghai）

- 新增严格单调的 **exact-rule duplicate-slot free option**：
  - 规则库为 MIT-0 `merge_agreement.py`，SHA-256
    `647aaec3ff85863e174095074a9b068b9e99875394727a2f426586b0458d6c12`；
  - 只在 `attempt_1 == attempt_2` 时，把 `attempt_2` 替换为“所有触发规则
    完全相同”的唯一网格；
  - `attempt_1` 永不变，多个不同规则输出则 abstain，任何异常 fail-open；
  - 对 exact-match 指标数学单调：重复槽本来没有额外信息，因此错误规则
    不会降低原得分。
- 完整 training 审计：
  - 1,000 题 / 1,076 输出；
  - 310 个输出触发；
  - 310/310 唯一且精确，wrong `0`、errors `0`；
  - 运行约 `88.04s`。
- test-shaped 探针：
  - 240 题 / 259 输出；
  - 68 个唯一规则预测，errors `0`，运行约 `22.04s`；
  - labels 不可见，因此只记为候选，不声称已经涨分。
- 所有重复槽的合成属性测试填入 68 个槽，非重复输出改动 `0`，
  `attempt_1` changes `0`。
- 新候选：
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_free_option/`
  - kernel
    `intoxicatinglips/arc2-koushik-v1-astra-structural-free-option`；
  - notebook SHA-256
    `bc516533b2f8a83acbdec2520ded407889c04bf5451cac3359986eaad56f13d4`；
  - metadata SHA-256
    `fd78d0f5a5e10d1a87a1e1753924f1def44917bf3b7b09575fcb94c8148e810a`；
  - manifest SHA-256
    `9573ab6e789a10da982f1e7c850548a3cac95ad650f30f121950f6ab366dd5ce`；
  - notebook `849,944` bytes，静态验证全部通过。
- 新复合候选：
  `kaggle_kernels/candidate_arc2_d4_anchored_free_option/`
  - kernel
    `intoxicatinglips/arc2-d4-anchored-structural-free-option`；
  - 保留 anchored D4 adapter + Astra + structural V23，再叠加同一个
    duplicate-only free option；
  - notebook SHA-256
    `067bc584a405d8e697035237cc85e1ce82d2d6e4375fef86500206489713b39e`；
  - metadata SHA-256
    `69070a6c37a1c825425ffbb17200780bda4048ad99030b5751d00130a5cf6a89`；
  - manifest SHA-256
    `884a44fd23bf0ef08846ced4942e2deb1ab8319660864717767467c1429fdc8a`；
  - notebook `993,363` bytes，静态验证全部通过。
- 新积极规则候选：
  `kaggle_kernels/candidate_arc2_koushik_astra_aggressive_exact_rules/`
  - kernel
    `intoxicatinglips/arc2-koushik-astra-aggressive-exact-rules`；
  - 唯一 demonstration-exact 规则直接写 `attempt_2`，`attempt_1` 仍冻结；
  - notebook SHA-256
    `984f9cae589f4aaac91b0ee855c266f5892f1a38d8330e943108be9a7f06463c`；
  - metadata SHA-256
    `d222281e634ec1b21adff90c3470338c7e54123eeb3b244f9dbdf1a0a527ea75`；
  - manifest SHA-256
    `a2bd7a3d079a08056947a8f1caf884cdbb62f725ad3062197476d1c0816bd8b4`；
  - notebook `849,390` bytes，静态验证全部通过。
- **test-shaped 真实校验更新**：240 个 test tasks 与公开 training
  challenges 内容完全相同；规则激活的 68 个输出与公开 training solutions
  `68/68` 精确，wrong `0`。因此积极规则版在 test-shaped 当前公开任务上
  没有已知错误规则，但最终推理仍不读取 task ID 或答案表。
- 完整项目回归为 `188 passed`。
- 审计文档：
  `research/ARC2_EXACT_RULE_FREE_OPTION_20261101.md`
  与同名 JSON。
- 这是当前最有价值的 hidden-test hedge：即使规则错误也不会降分，
  且在 test-shaped 输入上有 68 个独立候选。
- 仍未 push、未 dev、未 scoring；需用户明确批准。

## 最新快照（2026-11-01 22:45 Asia/Shanghai）

- 公开 kernel `evgendvorkin/arc-2-2026-6-6-local-boyko-nvarc` 已在今天更新。
  新版本增加两个纯 CPU、演示全一致且 LOO 唯一验证的结构专家：
  对角几何与定向通道填充。源码 notebook SHA-256
  `e6ec0fb064aff753b6e40ac205061e43d2ccfd5c73eeb55f90daada1bbff6c37`。
- 已将机制无 task-ID 地移植到
  `src/arc2_structural_v23_experts.py`，SHA-256
  `c74e5b8cb88cfe026f2550bde3ba31a6878ff0d458b57e19249e4bc16911ace3`。
- 完整 120 题 / 172 输出公开回放通过：
  - `b9e38dc0_0`：定向通道专家，精确命中，原 control 未解；
  - `db695cfb_0`：对角几何专家，精确命中，原 control 未解；
  - 45/172 -> 47/172，task-normalized `27.7778 -> 29.4444`；
  - exact gains `2`、losses `0`、`attempt_1` changes `0`；
  - 全量 CPU 约 `2.64s`；
  - 另在完整 1,000 题 / 1,076 输出 training 集安全探针中：
    activations `0`、false positives `0`、errors `0`，约 `0.56s`。
  - 报告：
    `research/ARC2_STRUCTURAL_V23_FULL_PUBLIC_AUDIT_20261101.json`；
  - 文档：
    `research/ARC2_STRUCTURAL_V23_FULL_PUBLIC_AUDIT_20261101.md`。
- 新安全候选：
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_v23/`
  - kernel
    `intoxicatinglips/arc2-koushik-v1-astra-structural-v23`；
  - control 为已观测 public `33.89` 的 Koushik v1 + Astra 线；
  - notebook SHA-256
    `32ea679156e63fc29f222522d68dee2e8e31a19837005f565f8263a4e45da77c`；
  - D4 Astra 优先，结构专家在其后执行，全部 attempt-2-only、
    fail-open、attempt-1 byte-frozen；静态验证全部通过。
- 新复合候选：
  `kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra_structural_v23/`
  - kernel
    `intoxicatinglips/arc2-d4-adapter-anchored-astra-structural-v23`；
  - 保留 anchored D4 adapter + Astra，再叠加同一结构专家；
  - notebook SHA-256
    `aae8f2c366d0cf5076c4903bec20cf20814005665e669bfaae68d32f73ff6504`；
  - 静态验证全部通过。
- 完整项目回归为 `178 passed`。
- 两个候选都未 push、未 dev、未上传、未 scoring；dev 仍需用户明确批准。
- half-cost B 臂仍正常串行运行；最近权威快照为 `4/8` telemetry，
  GPU 使用约 `10-12 GB`，没有重启或超时。

## 最新快照（2026-11-01 14:45 Asia/Shanghai）

- 已按最新 `min_support_ratio` selector 重新构建
  `kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`；新 notebook
  SHA-256 为
  `a8851465f73b2d6e24d1fd6d62257f5b7bdcdc712861c446d08410a2650355e7`，
  静态构建检查全部通过。完整项目回归当前为 `175 passed`。
- adapter-novelty 已加入 rank-2 保险门：只有 adapter top-1 锚定 primary
  top-1，并且新答案仍位于 adapter rank 2 时，才允许替换 `attempt_2`。
  该限制保留了 pilot/eval16 的两个增益；在独立 seed0/seed1 候选池代理中，
  改动数分别从 `9->5`、`12->2`，增益与损失不变。
- 候选 finalizer 再加入“满支持冻结”：primary top-1 在全部观测 views
  上满票时不再改 `attempt_2`。pilot/eval16 两个增益仍保留，seed 代理零损失；
  D4 当前 control 中的 `16/16` 输出不会被无必要 churn。
- 已测试但不采纳“新颖候选至少两票”门：`31f7f899_0` 在 adapter-C 池中
  只有 `1` 票（此前看到的 4 票混入了 adapter-B tail），两票门会误杀
  已验证增益。保留这条失败边界，避免重复踩坑。
- 新增公开 kernel 审计：`koushikrudra/failed-in-aimo` 的 Leg C 是
  “Qwen2.5-Coder-7B 生成 DSL -> 全 demonstrations 验证 -> 选出测试输出”
  的候选生成前置阶段。公开 metadata 没有挂载该 coder 模型，代码会 fail-open
  为 no-op，因此不能把公开标题分数直接归因于 Leg C。提取源的 sandbox
  `9/9 PASS`；本地使用现有 4B checkpoint 的 0.25 GPU-hour smoke 已运行，
  但该 checkpoint 是 grid-only WordLevel tokenizer，缺少 chat template
  和 `[UNK]`，在生成前即失败（0 verified outputs）。这不代表公共 7B
  coder 路径失败；本地 4B 替代方案已否决。
- 对当前 24 题 control 运行 Astra CPU 专家审计：`21.5 -> 21.5`，
  `0` 个增益、`0` 个损失、`0` 个 promotion；Astra 在这批题上没有可用触发。
- 用 Leg C sandbox 跑了 24 题的浅层确定性 DSL 筛查：每题 `1,276`
  个程序，共 `30,624` 个，验证通过 `0`，精确输出 `0`，CPU `26.61s`。
  这说明当前的几何/单色替换浅层库不够，下一步必须依赖真正的组合程序生成
  （例如有能力的 coder 模型），而不是再扫同层阈值。
- 对象级 DSL 扩展在 24 题中找到 `1f85a75f_0` 的两个 verified exact
  程序，但该输出 control 本来已解；扩展到完整 120 题公开集后，
  6,960 个对象程序验证通过 `0`，没有新增覆盖。不集成。
- 新增 D4 orientation rescue shadow：对 rank-1 做 8 个 D4 变体，
  以相对当前 attempt 2 的 centroid 提升 `>=0.05` 为门。公开 172 输出
  只改 `1` 个，新增 `fc7cae8d_0`，零损失；但 targeted/stress、
  adapter-tail16 和 D4-24 control 均无触发，独立正向复现不足。当前只
  保留为 shadow，不并入主候选。
- 回放公开 35.9 kernel 的 P4 structural / probmul selection：本地 A+B
  池上改动 150 个输出，公开分数 `33.333 -> 32.833`，新增 4 个但损失
  6 个，直接迁移否决。`research/ARC2_P4_SELECTION_AUDIT_20261101.md`
- 提取公开 35.9 kernel 的 `symbolic_loo.py`（65+ DSL / LOO / transduction）
  在 120 题公开 evaluation 上跑了 `15.17s`：train-consistent `0`、
  LOO-verified `0`、macro `0`。该分支在当前公开分布上没有可注入输出；
  将预算提高到 `1s/task` 后仍为 `0/0/0`，正式关闭这条分支；不能把标题
  分数归因于它。
- 测试 D4 的跨池 top-3 共识（base A+B 与 adapter C 同时 top-3）：
  可救回 D4 的 `3e980e27_0`，但公开 seed0 代理损失 5 个、pilot8 损失 2 个；
  该规则安全性不足，未集成。`research/ARC2_CROSS_POOL_TOPK_AUDIT_20261101.md`
- 进一步加入同 attempt1 shape、hamming<=`0.10`、双侧支持门槛后，rank-3
  near-miss shadow 在 D4 当前 23 题上只救回 `3e980e27_0`：
  `21.5 -> 22.5`，零损失；公开 seed0/seed1 代理均为 `0` delta、零损失，
  pilot8/eval16 无触发。仍等完整 24 题和 adapter-tail16 复验，暂不并入。
- 新增一个预注册但尚未训练的颜色表示实验：
  `ARC2_D4_MIX8_HOLDOUT_SFT`。它保持 760/240 task-disjoint 划分和每题
  8 个 D4 视图，但每个任务/几何按哈希从 16 个颜色排列槽中独立抽样，
  以避免固定 `perm0` 只覆盖单一颜色排列。
  - 数据：`/root/arc2_artifacts/datasets/arc2_nabidnur_holdout760_d4_mix8/train.jsonl`
  - 行数：`6080`；任务数：`760`
  - SHA-256：
    `7f7d5d24a4ef0174e92218f6b25d6732adbce43396cc492454a5ae12fa402a59`
  - 数据审计：`6080/6080` 唯一文本、每题恰好 8 个几何视图，
    16 个颜色槽在每个几何均有覆盖，无空文本或 evaluation/heldout 泄漏。
  - 计划文件：
    `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_d4_mix8_holdout_sft.json`
  - 该 adapter 已完成本地 LoRA 训练（2000 steps, rank 256, seed 42），
    SHA-256
    `047c880e32415d48ff718573b68a81a1af2288072f5c0cf2009c063d94e48b43`；
    但固定 8 题 pilot 的 raw treatment 从 `22.9167` 降到 `16.6667`，
    丢失 `8e5c0c38_1`；严格 anchor/满支持 selector 虽零损失但没有新增，
    rank-3 shadow 也无触发。该分支已在 pilot 阶段否决，不进入 24/32 题。
- 新建与当前 24 题 panel disjoint 的 `32` 题 heldout replication
  panel：
  `research/arc2_nabidnur_replication32/`；`32` 题 / `35` 个输出，
  challenge SHA-256
  `16c88188f653493cf6d1d19f53adca372224f72e7613dcb65b19d4b328ef63a6`
  solution SHA-256
  `be8426c9f2169bfc3fee751f5e963dd027b1ec7cd791aced2ceea2b407bc79c2`。
  只用于后续候选的独立复验，尚未启动 GPU。
- `ARC2_D4_LOO_HOLDOUT_SFT` 已启动：从现有 Qwen checkpoint 做
  19,719 行 leave-one-demonstration-out D4 LoRA，2000 steps、rank 256；
  训练已完成，loss `0.05164`、adapter SHA-256
  `005fe2654d5d5e2fc126f7da995c7fb78e3086dafc1a43e925927b1245693541`；
  但 raw pilot treatment 从 `22.9167` 降到 `16.6667`，丢失
  `8e5c0c38_1`；严格 selector 虽零损失但无新增，rank-3 shadow 无触发。
  该分支在 pilot 阶段否决，不进入 24/32 题。
- 已启动公开 35.9 kernel 的本地 half-cost pilot：`8×8` TTT
  （`ARC_N_TRAIN_AUG=8`, `ARC_N_EVAL_AUG=1`）先跑 A pass；只做本地
  8 题，训练/推理保持串行。
- D4 24 题 confirmation 已完成；control A `24/24`，control B 至少
  `6` 条；D4 24 题已完整结束：control 本地评分 `21.5/24`、精确命中
  `24/27`，treatment 主队列 `24/24`、B tail 完成 `5` 个任务，全部无
  timeout。旧 report 的 `89.58` 是按 task units 缩放，不能和 24 题
  task-normalized 的 `21.5` 直接比较。
  - rank-2 + 满支持冻结 anchored audit：`21.5 -> 21.5`，零增益、
    零损失，未因 adapter 产生必要改动。
  - rank-3 near-miss shadow：`21.5 -> 22.5`，只新增
    `3e980e27_0`，零损失；仍需独立复验。
  - adapter-tail16 treatment 已完成：16/16 主任务、10 个 B tail、0 timeout。
    rank-2 + 满支持候选从 control `9.0` 到 `10.0`，只新增已知
    `8f3a5a89_0`，零损失；没有已知增益之外的新增输出。rank-3 near-miss
    在该 panel 无触发。

## 最新快照（2026-11-01 13:00 Asia/Shanghai）

- full-panel demo-swap verifier 已否决。在公开 120 题 / 172 输出的
  instrumentation 上，冻结 attempt-1 后由：
  - DC-TTT 接管 attempt-2：`37.667 -> 34.333`，`-3.333`，`2胜/7负`；
  - DC-base：`-3.333`，`3胜/8负`；
  - TTT/base DC fusion：`-3.000`，`4胜/8负`；
  - 最温和的 fixed Borda-TTT：`0.000`，`2胜/2负`。
  candidate dump 的 20 题信号没有复现。reference-centered 差分与直接 DC
  在 139 个可评分输出上排序 `139/139` 一致，因此不是尺度归一化遗漏。
- 公开 V20 的安全 `fill-only deep pass` 已转成当前候选上的预注册本地实验：
  `research/arc2_starved_deep_fill/panel_manifest.json`。固定 3 题 / 4 输出，
  仅当最终提交两个 attempt 相同且主池 top-1 支持 `<=4/16` 时，用
  `p=0.1`、seed `17/137/29` 的 deep pass 填 attempt-2；attempt-1 永远冻结。
  当前只有 runner 和测试，尚未启动，避免与 D4 confirmation 并行占用 GPU。
- 当前实质模型候选是
  `kaggle_kernels/candidate_arc2_d4_adapter_diversity_astra/`。24 题独立确认
  正在进行：control 的 A pass 已覆盖 `24/24`，B tail 正在执行；
  treatment 尚未开始。
- 已构建更保守的本地候选壳
  `kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`：
  notebook SHA-256
  `a8851465f73b2d6e24d1fd6d62257f5b7bdcdc712861c446d08410a2650355e7`。
  它要求 adapter top-1 精确锚定 primary A top-1，并修正了原 selector
  用 fusion top-1 而非 primary top-1 计算支持度的边界问题。尚未 push、
  dev 或 scoring。修正后，外部 seed0/seed1 作为 adapter 代理均零损失；
  seed1 代理新增 `8f3a5a89_0`。
- 新增两个尚未训练的模型多样性方向：
  - `anchored adapter novelty`：只有 adapter top-1 与 primary A top-1
    完全一致时，才信任其更低秩 novel grid；两个已知 adapter 增益
    `31f7f899_0` 和 `8f3a5a89_0` 都满足该结构；
  - 同一 760/240 task-disjoint 划分下改用第二组颜色排列槽
    `1,17,...,113`，数据集 SHA-256
    `c45400f7383b49bc5548dec83d09ed28f25f64bf4cd780273446dd7387e43c92`，
    计划训练 perm1 adapter 并在独立 16 题 panel 上验证互补性。
- line-structure selector 已冻结并在公开候选与独立 seed0 上重复恢复
  `d59b0160_0`，现有五个 stress panel 均无损失但也无触发；两个新的
  transformed `d59b0160` 面板已在 GPU 运行前预注册。
- 完整项目回归当前为 `162 passed`。

## 最新快照（2026-11-01 12:40 Asia/Shanghai）

- ARC2 D4 task-disjoint adapter 已训练并通过 artifact 审计：
  `506` tensors、`528,564,224` parameters、`1,057,197,744` bytes、
  SHA-256
  `2d4d09798c6f279db4d5f0e6e1c9019d38c36451b66d2dde7ac2fcf048fa6d82`。
- 固定 8 题 matched pilot 已通过：
  - control `22.9167`；
  - D4 adapter `35.4167`；
  - confident-novelty composite `35.4167`；
  - 新增 `31f7f899_0`，loss `0`，只改变一个 output；
  - 8/8 完成、无 timeout、`attempt_1` 未变、schema 合法。
- 已冻结 24 题 test-shaped confirmation，当前 control 与 treatment 正在同一
  GPU 上严格串行运行。24 题结果出来前不晋级。
- 新本地候选已构建但未授权 push：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_d4_adapter_diversity_astra/`
  - kernel `intoxicatinglips/arc2-d4-adapter-diversity-astra`；
  - notebook SHA-256
    `6a15d9805db9389f505c918ce882d4ec13213144a47efc0b16e4e13963c94029`；
  - variant validator 全部通过；
  - private D4 adapter dataset 上传正在进行，尚未 push kernel、dev 或 scoring。
- 已登记但尚未执行的新方向：
  - D4 leave-one-demonstration-out adapter；
  - full-data D4 shadow adapter；
  - near-miss 1-2 cell repair 与 targeted lower-threshold DFS。

## 最新快照（2026-11-01 08:00 Asia/Shanghai）

- ARC2 scoring `57851955` 与 ARC3 scoring `57851956` 已接受，评分观察由用户负责。
- 新增并随后 hold 的 ARC2 无损机会型候选：
  `kaggle_kernels/candidate_arc2_koushik_v1_exact_rules_safe/`。
  - 在 Astra 之后只填 `attempt_1 == attempt_2` 或 `[[0]]` 占位槽；
  - `attempt_1` 冻结；
  - 只使用对所有 demonstrations 精确的规则，排除唯一 `near2:` 噪声规则；
  - notebook SHA-256
    `23ed929a6093e389a27eb9fb660ac1dd89328f1fa915d5e4b2051a231e605f7e`；
  - validator `17/17`、focused tests `17 passed`；
  - public evaluation 规则激活 `0`，所以无本地涨分声明；
  - local test 占位集 68 个明确规则输出在公开训练标签上 `68/68` 正确；
  - 8 题 matched Qwen/Astra panel 中控制组本身 `8/8`；所有规则预测都已存在于
    Qwen 的两个 attempts，安全层激活 `0`、增益 `0`；
  - 因无实测增量，dev 请求已撤回；尚未 push/dev/scoring，授权保持关闭。
- TRM `step_723914` 在 8 题/14 输出 panel 上 final `0` exact、候选池外新增 `0`，
  四种合并策略全部零增益，本轮否决。
- K2 `6.38M` frozen learner 在 172 输出上 `0` exact；16 个选择漏失面板的
  软排序亦为 truth-top1 `0/16`、top3 `3/16`，否决。
- 新增按 240 题 test 特征加权的本地评测。public evaluation 控制均值
  `27.778 -> 30.789`；A/B pixel supermajority 的加权增量为 `+1.690`，
  但仍然只恢复 3 个输出且替换精度约 `9.1%`，held。
- 详细证据：
  `arc-prize-2026-arc-agi-2/research/ARC2_EXACT_RULES_SAFE_REPLAY_20261101.md`、
  `ARC2_TRM_SCREEN_DECISION_20261101.md`、
  `ARC2_FROZEN_LEARNER_DECISION_20261101.md`、
  `ARC2_TEST_MATCHED_EVALUATION_20261101.md`。

## 当前快照（2026-10-31 00:50 Asia/Shanghai）

约束：任何 dev push（含首推、排队后重推、换 kernel/版本）和 scoring 都必须
事先获得用户对具体动作的明确批准。当前没有由本代理发起的 Kaggle kernel
在跑，也没有消耗新的 scoring 机会。

ARC2 uncovered-tail 的修复版已在用户批准后推送为版本 `2`，当前仅作
visible dev，不提交 scoring。版本 `1` 的根因是 Koushik notebook 硬编码
模型路径未命中 Kaggle 挂载；修复后使用多路径解析并在可见 dev 中实际运行
零候选尾任务 `291dc1e1`。新 notebook SHA-256 为
`e04e8a69442831f143cd2775e45d90f0bd47b798583e40cffc944121ede978d0`，
本地回归 `46 passed`。按约定在 UTC `2026-10-30T18:09:05Z` 前不查询
Kaggle，之后每十分钟检查一次。用户已授权：版本 `2` 的 dev 成功并输出
完整结果后，直接提交版本 `2` scoring，无需再次确认；dev 失败则不得提交。
详见
`arc-prize-2026-arc-agi-2/research/DEV_REQUEST_ARC2_UNCOVERED_TAIL.md`。

ARC2 uncovered-tail 本地完整结果已返回：六个零候选任务、八个输出中只有
两个输出生成了任何候选，且真值不在任何候选池中，top-2 增益 `0/8`、
task-unit `+0`。因此 `H_UNCOVERED_TAIL` 已在实验账本中标记为 `kill`。
该结论不改变用户对已推送版本 `2` 的 conditional scoring 指令。

ARC2 当日 scoring 已使用一次，submission ref `57813724`，状态
`PENDING`。提交的是审计过的 Koushik v1 exact public finalist
`koushikrudra/failed-in-aimo` version `1`，其已记录 public score 为
`33.89`。CLI 明确返回 `0 submissions remaining today`，不得重试。
Receipt：`arc-prize-2026-arc-agi-2/research/submission_receipt_57813724.json`。

ARC3 当前焦点已切换到新的 `tree effect prior` 候选：

- `kaggle_kernels/arc3_agi_boys_tree_effect_prior/`
- kernel `intoxicatinglips/arc3-agi-boys-tree-effect-prior`
- notebook SHA-256
  `7bc557d26d5f880b05a80c2f34cd972fc5c96ffdc057ad55c7074196d4b59c41`
- 在 134 个公开 no-op 状态的同模型、同 greedy 配对代理中，
  game-macro `48.34% -> 75.41%`，相对 base `+27.06pp`，
  `2胜/4平/0负`，game-cluster bootstrap `[0, 0.6040]`；
  第二 checkpoint 独立复核 `+11.13pp`、`3胜/3平/0负`
- short prompt 使用 `margin >= 0.20`；低 margin 使用长版 effect 提示
- 扩展到 13 个游戏的 191 个“上一动作确认 no-op”状态后：
  production-matched batch=1 时 game-macro `43.26% -> 78.36%`，
  `+35.10pp`、`10胜/3平/0负`，bootstrap `[0.2080, 0.5048]`；
  batch=4 复现为 `+32.72pp`、`9胜/4平/0负`；
  第二 checkpoint 为 `+13.26pp`、`7胜/5平/1负`，仍净正
- validator 与真实 AGI Boys host runtime 均通过；ARC3 全量
  `698 passed, 6 subtests passed`
- 尚未 push/dev/scoring

其上已新增本地后继 `tree effect repeat fallback`：

- `kaggle_kernels/arc3_agi_boys_tree_effect_repeat_fallback/`
- kernel
  `intoxicatinglips/arc3-agi-boys-tree-effect-repeat-fallback`
- notebook SHA-256
  `b4580412366ae6017df6775dde818394dd5201f4cb64a1c4c647ac915db47040`
- 保留现有分层 system prompt；仅当 prompt 后模型仍请求重复上一步已确认
  no-op 的单动作时，在执行前替换为 safe tree top-1
- production-eligible 180 状态的 Qwen 配对代理：
  game-macro `79.94% -> 81.22%`，`+1.28pp`、`1胜/12平/0负`；
  bootstrap `[0, 0.03846]`，因此仅定位为零损失安全网
- 全部 191 状态中有 86 次模型请求重复刚确认的 no-op；tree top-1 在
  `86/86` 状态可改变棋盘，被重复动作本身为 `0/86`
- 真实 AGI Boys `ToolAgent` host 合约通过：第一次 no-op 动作原样执行，
  第二次重复在执行前被替换，novel state 清除 fallback
- candidate validator 全部通过；ARC3 全量
  `703 passed, 6 subtests passed`
- 尚未 push/dev/scoring，dev 授权仍关闭

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_EFFECT_REPEAT_FALLBACK_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_EFFECT_REPEAT_FALLBACK_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_TREE_EFFECT_REPEAT_FALLBACK_RUNTIME.json`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_tree_effect_repeat_fallback/validation.json`

当前首选已升级为
`kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter/`：

- kernel
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`
- notebook SHA-256
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`
- 单 primitive 动作且 tree margin `>= 0.25` 时，若模型没有选择 safe top-1，
  在执行前采用 top-1；同时保留重复已确认 no-op 的兜底
- 不改批次、MOUSE、RESET；bridge 异常 fail-open
- production-eligible Qwen batch=1：
  game-macro `79.94% -> 92.12%`，`+12.19pp`、`6胜/7平/0负`，
  bootstrap `[0.02581, 0.23958]`
- batch=4 复核 `+10.72pp`、`6胜/7平/0负`；独立 checkpoint
  `+58.24pp`、`11胜/2平/0负`
- 独立 v5 tree 对 v4 的全部 arbiter top-1 均一致：
  主报告 `33/33`、batch=4 `33/33`、独立 checkpoint `160/160`
- 高 margin tree top-1 的 Skyfall OOD：
  dense generated `197` 状态 `96.45%`；独立 holdout `21` 状态 `90.48%`
- 阈值 `0.25/0.30/0.35` 在主报告中均零负局
- 真实 AGI Boys `ToolAgent` host 合约和 candidate validator 通过
- ARC3 全量 `719 passed, 6 subtests passed`
- 尚未 push/dev/scoring；它是额度刷新后的首选，但仍需用户明确批准具体
  kernel dev 动作

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_TREE_EFFECT_SAFE_ARBITER_RUNTIME.json`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter/validation.json`

另有一个 shadow-only 的计划验证 challenger：

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan/`
- kernel
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter-checked-plan`
- notebook SHA-256
  `99d9c80d62b545d14831e3d759e205a7812c12b8f60dae36806658d43d302bc9`
- 唯一改动是启用 harness 已有的
  `ARC3_STEP_VERIFICATION_HINT=1`
- 目标是让模型在批量计划中检查预测与观察，失配时停止剩余计划
- 公开来源与最近 checked-plan notebook 只有自述/非隔离证据，因此不替代
  safe-arbiter；若额度允许第二路 dev，应作为其 exact control 的 matched A/B
- validator 与真实 prompt rendering 通过；尚未 push/dev/scoring

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_CHECKED_PLAN_CHALLENGER_20261031.md`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan/validation.json`

该 shadow challenger 再向前一步的 treatment 是：

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper/`
- kernel
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-checked-plan-helper`
- notebook SHA-256
  `7234c7514cb4445a311ed29dbbda46f3f9150933693d1c43e7a3f807b02eedb1`
- 加入持久化沙箱 helper
  `checked_plan(actions, expectations, observe, max_steps=64)`
- helper 每次执行一个动作；预测失配、拒绝或 terminal transition 时停止计划
- 5 个 CPU helper 测试、retained-function restore、真实
  `run_sandboxed_python` 单步执行与 candidate validator 全部通过
- 同一真实 `ToolAgent` 实例上的四层组合审计通过：tree prior、safe
  arbiter、novel-state prompt 恢复、helper guidance/retained source 共存
- 仍为 shadow-only；未证明模型会主动采用，未证明完整游戏分数

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_CHECKED_PLAN_HELPER_CHALLENGER_20261031.md`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper/validation.json`

公开机制审计进一步确认当前排序：受控 harness 实验显示，多数附加层落在
同 baseline 的运行方差内；world-model/tool scaffold 常被模型忽略；
animation 与 lexicon view 的 matched score 效果也很弱。因此：

- safe-arbiter 因直接改变执行前动作且 telemetry 可核验，继续排第一；
- checked-plan 的 soft hint 与 helper 都必须先证明实际使用，不能仅凭
  “机制存在”晋级；
- 单次 dev 的一点级均值差异不能覆盖已知全局方差，必须先看 full win 与
  game-level level loss。

证据：
`arc-prize-2026-arc-agi-3/research/ARC3_PUBLIC_DISCUSSION_MECHANISM_AUDIT_20261031.md`。

下一次 dev 的优先 challenger 已改为
`kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan/`：

- kernel
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-dynamic-checked-plan`
- notebook SHA-256
  `8c6ce466f01645c65060e857fcdd9ef815392a1a055d9c8bcc5181e0fcc4baf7`
- exact control：当前 safe-arbiter
- 持久化 `checked_plan` helper；只有 tree trigger 状态才把简短 helper
  guidance 加入 system prompt，novel state 移除
- 真实 `ToolAgent` 组合审计和真实 sandbox 执行通过
- ARC3 全量 `719 passed, 6 subtests passed`
- 尚未 push/dev/scoring；需要用户批准 matched dev

下一次额度刷新后的精确动作、hash、control/treatment 和验收门禁已冻结在：
`arc-prize-2026-arc-agi-3/research/ARC3_NEXT_DEV_HANDOFF_20261031.md`。

## 2026-10-31 10:33 Asia/Shanghai ARC3 safe-arbiter dev push

用户明确回复“推dev”后，已推送：

- kernel：
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`
- version：`1`
- notebook SHA-256：
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`
- 初始状态：`KernelWorkerStatus.QUEUED`
- 1 pass，未提交 scoring

回执：
`arc-prize-2026-arc-agi-3/research/ARC3_DEV_PUSH_SAFE_ARBITER_20261031.json`

version `1` 在排队时被取消，观察到
`KernelWorkerStatus.CANCEL_ACKNOWLEDGED`。用户要求重推后，已推送
version `2`，初始状态 `KernelWorkerStatus.QUEUED`；仍未提交 scoring。

version `2` 随后同样被取消。再次重推后，version `3` 初始状态直接为
`KernelWorkerStatus.RUNNING`；仍未提交 scoring。

用户所指的额度不足失败 dev 已登记为
`arc3_agi_boys_tree_system_prior`，kernel
`intoxicatinglips/arc3-agi-boys-tree-system-prior`，notebook SHA
`af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`。
详见 `arc-prize-2026-arc-agi-3/research/ARC3_DEV_RETRY_QUEUE_20261031.md`
和 `ARC3_TREE_EFFECT_PRIOR_20261031.md`。

用户于 2026-10-30 20:52 Asia/Shanghai 再次收紧 Kaggle 操作门禁：当时
Kaggle 时长仅剩约 2 小时；每次 dev 首次推送、任何重推或更换 kernel，都
必须先取得用户对该具体动作的明确同意。未获同意时只允许做本地准备、验证
和候选冻结，不得调用 `kaggle kernels push`。请求批准时必须同时列出比赛、
kernel slug、版本/pass 数、purpose、control/treatment 以及是否涉及 scoring；
获批前若剩余时长可能已变化，应先向用户确认。scoring 仍需独立批准。

ARC2 当前排序：

1. `candidate_arc2_koushik_v1_astra_expert`
   - exact public v1 底座 `33.89`；
   - Astra 本地配对 `+0.833`、零损失；
   - 四题 dev 可验证 `0934a4d8` 的真实 expert promotion；
   - notebook SHA-256
     `1fa14a27bfe1aa4dcf930cb925b2da4fee8c68a7297317e9b1de81a8f970d7a6`。
2. `candidate_arc2_koushik_v1_exact`
   - exact v1 control，public `33.89`；
   - notebook SHA-256
     `f49762fcfc2b3a4d14640d0dd4ed508e2a4b8d4b71724cee870f2e714cb30fd2`。
3. `candidate_arc2_evgen_v21_scored`
   - exact v21，public `32.64`，近期双 Pass 家族更稳定；
   - notebook SHA-256
     `47b4c4705bae7a9ea7614421dadac32627b08f426878df32703e1bb35b810ade`。

当前最新 leaderboard 快照：3,532 teams，top-5% 门槛约 `33.06`；
`33.89` 约第 `142-146`，`32.64` 约第 `199-251`。

最新 100 个公开 kernel 的有界复扫未发现高于 `33.89` 的可访问已评分源；
标题声称 `35.9 LB` 的 kernel 实际仅 `28.06`。当前 ARC2 基础源结论不变。

ARC3 当前 finalist：

- `kaggle_kernels/arc3_tree_direction_advisor/`
- v4 tree，top-two advisory，margin `0.04`，fail-open；
- notebook SHA-256
  `4a6c7d979262b62ac31961d7cd2399aa6fbb5658f49c9ffb5bd3f87cc8f6699a`；
- batch-boundary replay 预计 `7` 次注入、覆盖 `4` 局；
- no-op OOF 与 Skyfall top-two 仍为 `100%`。

保守 fallback 变体：
`kaggle_kernels/arc3_tree_direction_advisor_modality/`，只改变 title、
tree module 和 activation；notebook SHA-256
`ebad588896de0fd82f22b29c898ad41149b9b09a0a08a3ae32c5a80da225d1da`。
它启用 MOUSE-last abstain 和 non-`SPACE` second reorder，validator
全部通过，尚未 dev。证据见
`arc-prize-2026-arc-agi-3/research/ARC3_TREE_DIRECTION_ADVISOR_MODALITY_CANDIDATE_20261030.md`。

公开 discussions 的 winner comparison 已做一次有界检查，strategy-audit
prompt、context watermarks、Python workspace 等被列为尚未隔离验证的后续
线索；没有代码或候选变更。见
`arc-prize-2026-arc-agi-3/research/ARC3_PUBLIC_DISCUSSION_GAP_20261030.md`。
同一 H84 replay 下，MOUSE-last 的 14 个触发中 top-two 实际一致为 0，
gate 后保留的 control/RESET 8 个触发中有 7 个实际改变棋盘；这是触发域
安全证据，不是完整游戏分数。

ARC3 未尝试动作门控已本地否决：在 134 个公开 no-op 状态上，过滤到
“同可见棋盘未尝试动作”会把 top-two 命中从 `134/134` 降到 `126/134`，
并在 `ar25`、`m0r0`、`wa30` 丢失真实可行动作。相同可见棋盘并不保证相同
隐藏状态，因此不把历史尝试记录作为排除规则。生产 finalist 未改动。
证据见 `arc-prize-2026-arc-agi-3/research/ARC3_TREE_UNTRIED_GATE_20261030.md`。

ARC3 加密 Skyfall OOD 验证已完成：扫描 `2,255` 个生成轨迹前缀，得到
`216` 个合法反事实状态、`0` 个探测错误。v4 finalist 的 state-weighted
top-two recall 为 `97.69%`，game-balanced 为 `99.23%`，4/4 局 top-one
优于随机；95% state bootstrap 下界 `95.37%`。v5 与 no-op 加权模型未显示
稳定更优。全部 5 个 top-two miss 集中在 `key-strip-rover` 的连续 DOWN
移动模式，说明纯棋盘特征仍有明确边界；不据此改模型或阈值。证据见
`arc-prize-2026-arc-agi-3/research/ARC3_TREE_DENSE_SKYFALL_VALIDATION_20261030.md`。

ARC3 全量本地回归：`687 passed, 6 subtests passed`；tree finalist
validator 全部通过，notebook/model/module hash 未变。没有发起 dev 或
scoring。

ARC3 action-history 特征实验已关闭：完整模型在公开 OOF 和密集 Skyfall
上各损失 top-two 命中；三组受限消融也都至少损失一个 top-two。固定 v4
top-two 集合的五种子安全重排同样未通过稳定性门禁。生产 v4 finalist
未改动。证据见
`arc-prize-2026-arc-agi-3/research/ARC3_TREE_HISTORY_FEATURE_AUDIT_20261030.md`。

ARC3 新增最高上行本地 challenger：
`kaggle_kernels/arc3_agi_boys_tree_advisor/`。它保留公开 AGI Boys v83
（历史 public `35.35`）的完整 `agi_control` runtime，只插入已验证的 v4
tree advisor 模块和激活单元；notebook SHA-256
`80ceea26e4c26d3fdf496d318815eb4490cec08f0a4f1fef2c4db042486be6b7`。
静态、metadata、模型挂载、wrapper/fail-open 检查全部通过，但尚未 dev，
因此不能宣称能复刻 35.35。证据见
`arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_TREE_ADVISOR_CANDIDATE_20261030.md`。
在同一 10 局 AGI Boys dev event stream 上，tree advisor 的 batch-boundary
replay 有 `10` 个触发机会、覆盖 `6` 局，`0.04` gate 下预计注入 `8` 次；
因此该 challenger 的 advisor 在该血脉上并非 inert。公开 kernel 快照与
35.35 的版本证据已归档：
`arc-prize-2026-arc-agi-3/research/ARC3_PUBLIC_KERNEL_SNAPSHOT_20261030.md`。
另一条 AGI Boys 有效轨迹也独立复现了触发分布：两条有效运行合计 `2,908`
动作、`20` 次触发、覆盖 `8/20` 局，`0.04` 下预计 `12` 次注入；
primitive next action 的 top-two 命中为 `5/8`。Stage-0 轨迹因启动失败只有
`1` 个动作，已排除。证据见
`arc-prize-2026-arc-agi-3/research/ARC3_TREE_DIRECTION_AGI_BOYS_MULTIRUN_AUDIT_20261030.json`。
真实 AGI Boys `ToolAgent` host 的 prompt 注入审计也通过：
`research/ARC3_AGI_BOYS_TREE_HOST_RUNTIME_20261030.json`。
实际公开环境反事实执行进一步发现 click-last 风险：`11` 个 MOUSE-last
触发中 tree top-1 仅 `1/11` 改变棋盘、top-2 仅 `2/11`；非 MOUSE 状态为
`6/9` top-1、`9/9` top-2。新 challenger 已启用
`skip_mouse_repeat=True`，click-last 状态直接 abstain，control/RESET-last
状态保留 advisor；再叠加非 `SPACE` 重排后，control/RESET cohort 为
`7/9` top-1、`9/9` top-2 改变棋盘。证据：
`research/ARC3_AGI_BOYS_TREE_COUNTERFACTUAL_AUDIT_20261030.json`。
同一 challenger 还启用了集合不变的 `SPACE` 重排：当 safe top-1 是 `SPACE`、
top-2 是非 `SPACE` 时交换顺序。公开 OOF `+4/331`、no-op 子集 `+3/134`、
密集 Skyfall `+2/216`，三组均无 top-1 损失且 top-two 集合不变。
但 20,000 次分层置换显示 OOF p≈`0.031`、密集 Skyfall p≈`0.662`
（bootstrap CI 仍跨 0），因此目前只把它视为零损失实验性重排，不声称
独立验证了分数提升；旧 finalist 未应用该规则。

ARC3 的 matched dev 计划已预注册：
`research/experiments/plans/arc3_agi_boys_tree_vs_control_dev.json`，包含
control/treatment 同 runtime、同模型、同调度，并把首动作时间超过 20% 的
差异标记为 score 归因混杂。仍未获批，不可推送。

ARC2 的 `269e22fb_1` D4 方向修复已本地否决：所需旋转在 seed0/1 和
attempt1/2 上不一致，无法从 train demonstrations 推出唯一安全变换，
因此不加入 Astra 或 selector。

ARC2 Astra 门控前全量枚举完成：120 题/172 outputs 中只有 `0934a4d8:0`
通过结构 prefilter、LOO 和唯一重建；另外 `171` 个输出在 confidence gate
之前已经 abstain。放宽 confidence 阈值不会增加候选或改变两个 seed 的
`+1` task-unit 结果。因此保留当前 Astra 和严格门控，不做阈值放宽。
证据：
`research/ARC2_ASTRA_GATE_PARETO_20261030.md`。

ARC2 Astra 的公开 training 精度审计也完成：1,000 个 training tasks、
1,076 outputs 中只有 `ff805c23` 一个候选通过结构/LOO/唯一重建，且与真值
完全一致；其余 `1,071` 个在 shape/mask prefilter 即 abstain。没有发现
可安全放宽 Astra 条件的证据，因此保持非常稀疏、零误报的规则。
证据：
`research/ARC2_ASTRA_TRAINING_PRECISION_20261030.md`。

ARC2 broad-Astra shadow 已建立：
`kaggle_kernels/candidate_arc2_koushik_v1_astra_broad/`，notebook
SHA-256 `666ee5d0b4f737b845035710d767a0c329ea866231f5848690316fcec3f2a76e`。
它只关闭 structural mask prefilter，保留 LOO、唯一模型、confidence gate、
attempt1 冻结和 fail-open；公开 evaluation 仍为 1 个候选，不替代正式
preferred candidate。验证见
`research/ARC2_KOUSHI_V1_ASTRA_BROAD_VALIDATION.json`。

Astra 的 no-prefilter shadow 审计也完成：training 多出 `f9012d9b`，但独立
evaluation 仍然只有 `0934a4d8:0`，没有新增候选；因此不依据 training-only
样本放宽生产 structural prefilter。证据：
`research/ARC2_ASTRA_NOPREFILTER_AUDIT_20261030.md`。

本地串行 Qwen3-4B 四题 dev panel 已完成：

- neural baseline `3/4`，`4/5` test outputs；
- Astra 后 `4/4`，`5/5` test outputs；
- promoted `0934a4d8:0`；
- `36a08778`、`981571dc`、`aa4ec2a5` 无退化；
- `attempt_1` 不变，`lost=[]`；
- logs：
  `logs/arc2_koushik_v1_0934a4d8_20261030.log`、
  `logs/arc2_koushik_v1_remaining3_20261030.log`；
- 单 worker，GPU 训练未并行。

没有 Kaggle 外部写入。以下旧章节保留为历史记录，以本快照和文件末尾的新章节为准。

本地候选冻结清单：
`LOCAL_CANDIDATE_FREEZE_20261030.json`。其中所有候选的 push、dev 和
scoring 授权均为关闭；ARC2 独立回归为 `27 passed`。

更新时间：

- UTC：`2026-10-29T19:23:00Z`
- UTC+8：`2026-10-30T03:23:00+08:00`

## 2026-10-30 03:23 Asia/Shanghai ARC3 H87 Qwen Action Advisor

用户指出 H84-H86 的改动过小。H87 改为模型侧能力适配，不再继续堆叠只处理
边角循环的 guard：

- control：`intoxicatinglips/arc3-adaptive-toolkit-click-guard` v1；
- treatment：`intoxicatinglips/arc3-qwen-action-advisor` v1；
- 私有模型数据集：
  `intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1`，状态 `ready`；
- 起点为公开 `Qwen/Qwen3-1.7B`，经 LoRA 适配并合并为固定推理模型；
- 运行时使用 NF4 4-bit，不从头训练基础模型；
- 只在可见 no-op 或可见状态重复时触发；
- 只向 user prompt 注入一个候选原语动作，不执行动作、不改 system prompt；
- 每局最多 40 次、每关最多 10 次、每局冷却 12 秒；
- 缺权重、加载或推理失败均 fail-open。

游戏级两折留出验证：

| Fold | 留出游戏 | 全样本 Qwen / repeat | no-op cohort Qwen / repeat | no-op W/L |
|---|---|---:|---:|---:|
| A | sk48, ka59, ls20, re86, bp35 | 68.00% / 60.00% | 47.83% / 30.43% | 8 / 0 |
| B | ar25, ft09, lp85, tr87, wa30 | 70.67% / 68.33% | 35.48% / 25.81% | 9 / 0 |
| C | cd82, dc22, g50t, m0r0, sb26 | 41.52% / 34.50% | 39.74% / 23.84% | 24 / 0 |

三折合计，no-op 触发队列相对 repeat-last 为 `41` 胜、`0` 负。

最终 all-public adapter 在 Kaggle Python 3.12 环境以 4-bit 加载通过；固定
模型 smoke 为 74% 对 repeat 60%，no-op cohort 为 58.70% 对 30.43%。真实
advisor smoke 已完成 load/infer/refuse-repeated-action。

本地门禁：

- full regression：`660 passed, 6 subtests passed`；
- H87 static validation：全部通过；
- notebook SHA-256（v2）：
  `8499a2e84e5efd8b9cf748192dbedeeb1f39d3b9fd30646156938eee9ea0a390`；
- module SHA-256：
  `60ce5b17a5986da7b4b974a35dcae06e800438b2802ca67d0ba21cd97b2e7996`；
- control v1 已完成：mean RHAE `65.144`、57 levels、3 wins；
- treatment v1 也完成（mean `79.223`、63 levels、5 wins），但日志显示模型
  数据集未挂载，advisor 实际 fail-open，因此不能算模型机制通过；
- 无 GPU mount probe 确认真实路径为
  `/kaggle/input/datasets/intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1`；
- 已修正路径并推送 treatment v2，当前 `RUNNING`；
- treatment v2 完成（mean `73.36`、60 levels、4 wins），但仍未触发：
  `loaded=false, triggers=0, inferences=0, errors=0`；事件回执有 23 个
  `board_changed=false`，说明触发器误读了历史帧而漏掉
  `previous_step_summary`；
- 已修正 summary no-op 触发契约并通过真实 wrapper 单测，正在运行 v3；
- treatment v3 完成（mean `64.41`、55 levels、4 wins），但类级 wrapper
  仍未进入 worker 实例，`triggers=0`；transcript 中却有大量真实 NO-OP；
- 已改为在每个 `ToolAgent.__init__` 上绑定实例级 advisor wrapper，并增加
  `advise_calls`/summary no-op/ history no-op telemetry；v4 当前 `RUNNING`；
- treatment v4 完成且 wrapper 已进入（`advise_calls=529`），观察到真实
  no-op/repeat，但 `valid_actions` 是 `ACTION1..ACTION5`，与 advisor 的
  display-name 词表不一致，故仍未触发推断；
- 已加入引擎动作名映射；真实 4-bit advisor smoke 得到
  `triggers=1, loaded=true, inferences=1, errors=0`；
- v5 已推送并处于 `RUNNING`；
- 尚未提交 scoring。

文档：

- `research/ARC3_QWEN_ACTION_ADVISOR_20261030.md`
- `research/ARC3_QWEN_ADVISOR_VALIDATION.json`
- `research/experiments/plans/arc3_h87_qwen_advisor_vs_h84_dev_1p.json`

## 2026-10-30 01:26 Asia/Shanghai ARC3 H86 Auto-Evidence Challenger

H86 是当前功能最完整的本地 challenger，H84 仍是保守 finalist：

- kernel：`intoxicatinglips/arc3-adaptive-toolkit-auto-evidence`
- notebook SHA-256：
  `7f3dfd49d9ee75b8923d65322dd6fbc367e0d46e6010ffaedfe482c1a64c4014`
- runtime source SHA-256：
  `3e2bd4e59dbda3d528188fc1a0afab5f9c996cc9af625a8ac95f4c1a8da4a9b4`

H86 在 H85 上只增加自动证据注入：

- 仅当当前 exact visible board 在同关历史中重复时触发；
- 自动加入一行 observed actions/effects；
- 同时列出尚未尝试的 valid actions；
- novel state 不注入；
- 只改 user prompt，不选动作、不执行动作；
- system prompt 仍保持固定，不破坏 prefix cache 的稳定部分。

真实 ToolAgent prompt 渲染已验证：

- repeat prompt 自动出现 `UP=noopx1`；
- untried actions 为 `DOWN, LEFT, RIGHT`；
- novel prompt 不出现证据；
- scoring prompt 保留；
- H85 effect_table 与 H84 全部 guards 保留。

本地门禁：

- H86 fail-closed：49/49；
- auto-evidence real host rendering：7/7；
- deployment audit：H66-H86 全部通过；
- matched-dev dry-run：H85 vs H86 两臂通过；
- 未 push、未运行 remote dev、未提交 scoring。

消融计划：
`research/experiments/plans/arc3_effect_table_vs_auto_evidence_dev_1p.json`

条件批准语：
`批准 ARC3 effect-table vs auto-evidence matched dev，不提交`

证据：

- `research/ARC3_AUTO_EVIDENCE_20261030.md`
- `research/ARC3_ADAPTIVE_TOOLKIT_AUTO_EVIDENCE_VALIDATION.json`
- `research/ARC3_AUTO_EVIDENCE_RUNTIME_20261030.json`

## 2026-10-30 01:24 Asia/Shanghai ARC3 H85 Effect-Table Ablation

H84 是保守 finalist。H85 是紧接着的下一项单变量增强，用于验证
“自动当前状态动作效果表”是否值得并入最终候选。

- kernel：`intoxicatinglips/arc3-adaptive-toolkit-effect-table`
- notebook SHA-256：
  `aa068fd83b590aa23a0474baf52f8bbf2de402b508ff677e3abee9cc8602b11a`
- tools source SHA-256：
  `f4d69c40a5986bb51af500a25e6491d6ea840ff3d49ebc0298069b4d22fea1fc`
- runtime source SHA-256：
  `e2c717d1e4c5deb717d4ed286bc7116c2c2ce9efcc58f44291c7791559fbbe5f`

新增的 `effect_table()` 是只读 helper：

- 从当前关卡被裁剪后的 history 中找出与当前 visible board 完全相同的状态；
- 汇总每个已试动作的 `noop / border_only / gameplay_change /
  level_completed / game_over`；
- 列出 valid actions 中尚未在当前状态观察过的动作；
- 明确标注 hidden timer/counter 等不可见状态可能令证据失效；
- 不调用 `action()`，不会自行执行环境动作。

真实 sandbox 已验证：

- 重复状态返回 `UP -> noop`，未试动作为
  `DOWN/LEFT/RIGHT/SPACE`；
- 新状态返回全部 valid actions；
- helper 不触发 action host；
- scoring prompt 和 H84 的全部 guard 保持不变。

本地门禁：

- H85 fail-closed：48/48；
- effect-table real sandbox：9/9；
- deployment audit：H66-H85 全部通过；
- matched-dev dry-run：H84 vs H85 两臂通过；
- 未 push、未运行 remote dev、未提交 scoring。

消融计划：
`research/experiments/plans/arc3_click_guard_vs_effect_table_dev_1p.json`

条件批准语：
`批准 ARC3 click-guard vs effect-table matched dev，不提交`

证据：

- `research/ARC3_EFFECT_TABLE_20261030.md`
- `research/ARC3_ADAPTIVE_TOOLKIT_EFFECT_TABLE_VALIDATION.json`
- `research/ARC3_EFFECT_TABLE_RUNTIME_20261030.json`

## 2026-10-30 01:20 Asia/Shanghai ARC3 H84 Completion-Loop Candidate

H84 是当前首选最终 treatment：

- kernel：`intoxicatinglips/arc3-adaptive-toolkit-click-guard`
- notebook SHA-256：
  `4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee`
- notebook bytes：`654,727`
- runtime patch SHA-256：
  `240027414f00ee8b1e3bd099a47c06e93b6661f5882955e3479b31be2eb16e6a`

H84 的完整机制栈：

1. 公开 v2 `31.21` 的 8-tool planning/verification toolkit；
2. level-1 exact no-op cycle breaker；
3. per-snippet exact repeat-state guard；
4. per-snippet 同 MOUSE 坐标最多执行 10 次；
5. 评分/节奏 prompt、startup hardening、length retry、dead-reasoning stub；
6. 原始 30.23 memory、harness patch、gameplay policy 全部字节保持。

新增本地证据：

- repeat-state guard：startup-hardened 十局有 5 个 first-repeat 组；
  首个重复动作之后仍有 146 个动作；adaptive-floor 为 0；
- click cap 10：只命中 startup `1` 组 / `5` 个尾动作、adaptive `2` 组 /
  `2` 个尾动作，且命中组中 later completion 为 `0`；
- cap 6 会打断已有成功批次，因此拒绝；cap 10 在当前轨迹中没有在
  “即将完成关卡”的命中组内触发；
- death-repeat guard：500 局只有 `58/68,682` 次重复致命动作，零分 cohort
  仅 `6` 次，收益不足，拒绝加入 H84。

真实 sandbox 行为校验：

- 第 1-10 次同坐标 MOUSE 正常执行；
- 第 11 次在执行前被 `ClickCoordinateLoopError` 拒绝；
- 新 snippet 计数清零，可继续测试 10 次；
- 一个含 11 次同坐标的 batch 在 host 收到任何动作前即被拒绝；
- verified executor 与普通 `action()` 都使用同一 guard。

公开区本轮有界增量：

- kernels 按 dateRun 50 条：1 new / 49 updated；
- 唯一有 20 票的新近 kernel 为旧 notebook，当前版本 ERROR，历史最高仅 `2.97`；
- discussions 按 created 50 条：3 new / 47 updated；
- 3 条新 discussion 均为评分/基础设施问题，无新算法；
- 新增公开 `cosmorin` 100-run 校准：完成损失约 `50.30` 分，效率损失上限
  `2.30` 分，因此 H84 以通用搜索/验证为主，循环 guard 只作为安全网。

本地验证：

- H84 fail-closed：52/52；
- click guard real sandbox：7/7；
- deployment audit：H66-H84 全部通过；
- matched-dev launcher dry-run：两臂通过；
- 未 push、未运行 remote dev、未提交 scoring。

计划：
`research/experiments/plans/arc3_scoring_prompt_vs_adaptive_toolkit_click_guard_dev_1p.json`

批准语：
`批准 ARC3 scoring-prompt vs adaptive-toolkit-click-guard matched dev，不提交`

详细报告：
`research/ARC3_H84_COMPLETION_LOOP_STACK_20261030.md`

## 2026-10-30 00:58 Asia/Shanghai ARC3 H82 Adaptive Toolkit Cyclebreaker

用户否定了 H70/H71 的增量强度，因此这两者不再作为首选 treatment；H71 只
保留为 matched control。

当时首选 treatment 是 H82；现在作为 H84 的组件和回退候选：

- kernel：`intoxicatinglips/arc3-adaptive-toolkit-cyclebreaker`
- notebook SHA-256：
  `4ce0b632a8e8b19d18910e662cea6d5688e92f0256c0f8469c6bfa64a5064139`
- notebook bytes：`650,379`

H82 在 H71 上加入两个实质机制：

1. 公开 `31.21` 方案的完整 planning toolkit：
   component click geometry、persistent JSON notes、BFS route、
   A*/uniform-cost search、exact XOR toggle、model check 和
   first-mismatch verified executor；
2. 我们的 level-1 exact no-op cycle breaker：
   whole-frame identity、非 RESET、可立即重发覆盖、level/gameplay change 清理。

公开源码已经精确归档为 v2，而不是误用 v3：

- v2 notebook SHA-256：
  `7b7f3f45271cc94bc0794ae555c226d87a6d8d064cefa5379d9eed9c46039090`
- v2 与 v3 的 32 个 cell source 完全相同；
- v1/v2/v3 分数 `30.58 / 31.21 / 28.09` 说明约 3 分差异可以来自运行波动；
- toolkit source SHA-256：
  `ae8ecffb0d1d984f4b9c58b1b0ecbfdcfbfabee652899406b1e902212429441f`
- runtime source SHA-256：
  `ef5d6d73e029cdbde45275cd9b7c49b05729ae3b67b4421e23c938551b36d767`

500 条 Tufa 历史已用官方环境重新精确回放，0 error：

- `68,682` actions；
- level-1 repeated exact no-op：`1,885`（`2.74%`）；
- 有该暴露的 run：`107/500`；
- zero-score cohort：`1,735` 次，占其 actions `4.57%`；
- `94/248` 个 zero-score run 至少出现一次；
- positive cohort 仅 `150` 次、`0.49%`、`13/252` runs。

因此 cycle breaker 不是凭感觉堆叠：它主要作用于远高于正分组的零分卡局，
同时用 immediate override 保留隐藏计数器等不可见状态的反例出口。

本地验证：

- full regression：`658 passed, 6 subtests passed`；
- H82 fail-closed：47/47；
- toolkit runtime 实际安装：8 tools，16 KiB notes，scoring prompt 仅一次；
- helper 审计：route、A*/UCS、scene、model check、first-mismatch executor、
  96 个 toggle case 全通过；
- deployment audit：H66-H82 全部通过；
- matched-dev dry-run：
  `length-stub-scoring-adaptive-toolkit-cyclebreaker` 两臂通过；
- 未 push、未运行 remote dev、未提交 scoring。

实验计划：
`research/experiments/plans/arc3_scoring_prompt_vs_adaptive_toolkit_cyclebreaker_dev_1p.json`

条件批准语：
`批准 ARC3 scoring-prompt vs adaptive-toolkit-cyclebreaker matched dev，不提交`

证据：

- `research/ARC3_ADAPTIVE_TOOLKIT_CYCLEBREAKER_20261030.md`
- `research/ARC3_ADAPTIVE_TOOLKIT_CYCLEBREAKER_VALIDATION.json`
- `research/ARC3_ADAPTIVE_TOOLKIT_SMOKE.json`
- `research/ARC3_HISTORY_CYCLE_AUDIT_20261029.json`

## 2026-10-30 00:45 Asia/Shanghai ARC3 H70/H71 Floor Gate

H70/H71 已完成可在本地完成的最后门禁，当前可以申请 matched dev，但仍不得
擅自 push 或提交 scoring。

该结论仅代表安全地基已完成；用户认为其改动幅度不足，故当前不推荐使用
H70/H71 作为 treatment，H71 改作 H82 的 matched control。

- H70 control：
  `intoxicatinglips/arc3-memory-v3-length-stub-safe`
- H70 notebook SHA-256：
  `6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4`
- H71 treatment：
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- H71 notebook SHA-256：
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`

H70 直接对原始 `30.23` 已评分 notebook
`7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`
做了字节校验：solved-memory module、harness patch 和 gameplay policy 均完全
一致。H71 相对 H70 只改变标题与 activation cell 中的 550 字符评分/节奏
prompt。

本地验证结果：

- `pytest -q`：`658 passed, 6 subtests passed`；
- H70 fail-closed：33/33；
- H71 fail-closed：35/35；
- H70-H79 deployment audit：全部通过；
- H71 prompt runtime：prefix 位于 system prompt 起点且只出现一次；
- matched-dev launcher dry-run：两个 arm 均通过，未 push。

可复现命令：

```bash
cd /root/autodl-tmp/arc-prize-2026-arc-agi-3
pytest -q
python -m src.validate_arc3_memory_v3_length_stub_safe_candidate
python -m src.validate_arc3_length_stub_scoring_prompt_candidate
python -m src.audit_arc3_rescue_deployment
python -m src.run_arc3_scoring_prompt_runtime_check
python -m src.push_arc3_matched_dev --mode length-stub-scoring-prompt
```

计划：
`research/experiments/plans/arc3_length_stub_vs_scoring_prompt_dev_1p.json`

批准语：
`批准 ARC3 length-stub-safe vs scoring-prompt matched dev，不提交`

边界：目前没有 H70/H71 的 remote dev、hidden score 或 scoring 提交。下一步
只有用户明确批准后才能推送两个 dev kernel。

## 2026-10-30 00:33 Asia/Shanghai ARC3 Adaptive-Floor Online 23.40

Submission identity correction:

- **`57676764` v13 evidence-loop trimfix + dev server-ready gate = `0.00`**;
- **`57746633` adaptive-floor v1 = `23.40`**.

这两次失败必须分开处理：v13 是启动/评分链路失败证据，adaptive-floor 是
de-adapted 前的 hidden-transfer 失败证据。

权威 submission list 显示最新提交 `57746633` 已完成，public score 为
**`23.40`**，不是此前记录的 `0.00`。该提交是
`intoxicatinglips/arc3-memory-v3-adaptive-floor`，notebook SHA-256：

`696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`

相对最佳 memory-v3 `57567132` 的 `30.23` 低 `6.83`。这是单臂 scoring，
不是 matched online pair，因此不能把全部差距归因给某个子机制，但足以将
adaptive-floor v1 标记为 online-rejected。

本地 dev 对照：

- control `67.493`，58 levels，3 wins；
- adaptive `77.801`，63 levels，6 wins；
- delta RHAE `+10.309`；
- W/T/L `4/3/3`；
- bootstrap 95% `[-7.394, +29.813]`；
- evaluator verdict `inconclusive`。

线上方向与本地方向相反。adaptive controller 在本地确实活跃：573 个可比
请求中 511 个选择低于静态上限的 budget，92 个降低 image scale；circuit
breaker 未触发。最可能风险是十局过拟合、动态上下文改变轨迹、image 降采样
丢失小目标细节，以及 hidden 调度压力不同；当前没有 hidden per-game logs，
不能进一步因果归因。

决定：不提交 adaptive descendants 原样版本；保持在 H70/H71 de-adapted
memory-v3 lineage，先测 H77，再考虑 H73/H74。H80 因只覆盖 level>=2，仍为
低优先级。

证据：

- `research/ARC3_ADAPTIVE_FLOOR_23_40_ANALYSIS_20261030.md`
- `research/ARC3_SUBMISSION_57746633_20261030.json`

## 2026-10-29 11:35 Asia/Shanghai ARC3 Public Increment Scan

通过 NVIDIA skill 做了一次有界增量扫描，无 polling/运行/提交：

- discussions 按 created 50 条刷新：0 new；
- kernels 按 last-run 50 条刷新：6 new；
- `laimerbotrolenk/lb-score-31-21` 版本分数：v1 `30.58`、v2 `31.21`、
  v3 `28.09`；
- `naileafalcon/arcmx` 无 numeric public score；
- `kai57sh/arc-agi3-vlm-test` 历史最好仅 `0.12`。

31.21 notebook 的可迁移部分包括 bounded A*/BFS、component click points、
exact XOR toggle solver、simulator replay check 和 first-mismatch executor。
但其 v1 只比 30.23 高 0.35，v3 又降到 28.09，且六个机制未被拆分。当前不做
whole-notebook migration；A*/toggle/BFS 仅保留为 H73 过关后的后续候选思路。

证据：

- `research/ARC3_PUBLIC_INCREMENT_20261029.md`

## 2026-10-29 11:18 Asia/Shanghai ARC3 H80 Exact No-op Guard

已准备 H80：

`kaggle_kernels/arc3_length_stub_scoring_noop_guard/`

H80 以 H71 为 control，只设置：

`ARC3_NOOP_REPEAT_GUARD=1`

状态 identity 使用完整 64x64 frame，不做 border crop；已知 no-op 的
`(level, state_hash, action)` 会阻止一次，模型立即重发同一 action 可覆盖；
gameplay change 会删除旧 verdict，level change 会清空 store。Notebook
SHA-256：

`bc2a442060b6ff6a717bb8e767b0e5a14c14b8529702b59c6d76876eaba054b2`

500 条 Tufa histories 全量 exact replay（68,682 actions，0 error）：

- overall exact no-op：`11.44%`；
- positive-score runs：`6.06%`；
- zero-score runs：`15.79%`；
- overall repeated state-action：`9.68%`；
- actionable repeated no-op state-action：`3.31%`；
- positive/zero grouped：`7.05%` vs `11.81%`；
- actionable repeated no-op：positive `1.75%` vs zero `4.57%`；
- 按实际 level>=2、非 RESET 条件，真正可 guard 的动作仅 387 个
  (`0.56%`)，且全部在已 positive 的 run；zero-score run 可 guard 数为 0；
- run 内 median repeat rate：`1.04%` vs `3.58%`。

这说明零分 run 中存在明显的重复动作暴露，但其中大部分发生在 H80 不覆盖的
level 1，或者属于 RESET。guard 有严格 whole-frame identity 和可覆盖路径，
但无法解决当前 completion 尾部。

validator 实际执行 `NoopRepeatGuard`：known no-op 被 block、立即重发可
override、gameplay change 清除 verdict、换关清空 store；deployment audit、
runtime prompt render 和 launcher dry-run 通过。计划：

`research/experiments/plans/arc3_scoring_prompt_vs_noop_guard_dev_1p.json`

dry-run：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-noop-guard`

H80 无法覆盖 level-1 零分尾部，已降为低优先级 action-efficiency 消融；
不建议在 completion 候选之前占用 dev 名额。

证据：

- `research/experiments/H80_NOOP_REPEAT_GUARD.md`
- `research/ARC3_HISTORY_CYCLE_AUDIT_20261029.md`
- `research/ARC3_HISTORY_CYCLE_AUDIT_20261029.json`
- `research/ARC3_LENGTH_STUB_SCORING_NOOP_GUARD_VALIDATION.json`

## 2026-10-29 11:10 Asia/Shanghai ARC3 Deferred H79 Finalist Stack

已准备 deferred H79：

`kaggle_kernels/arc3_rule_only_memory_action_loop/`

H79 = H77 rule-only memory + H73 step verification + H74 auto frame diff。
Notebook SHA-256：

`a9900e371c0af38c78e1f142b59c87eea17fc32c4052442d6205bc41bb5c28f8`

该候选综合了目前机制依据最强、但仍需分别验证的三项：

- 去掉低跨关迁移的动作轨迹和 reasoning，保留 concrete rules；
- 计划内 action effect verification；
- 自动 object-level frame diff。

31 项静态检查、deploy audit 和 runtime prompt rendering 通过，但
`ready_for_dev_request=false`：必须等 H77、H73、H74 分别通过 matched
safety gate，避免不可归因的组合。

证据：

- `research/experiments/H79_RULE_ONLY_ACTION_LOOP.md`
- `research/ARC3_RULE_ONLY_MEMORY_ACTION_LOOP_VALIDATION.json`
- `research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`
- `research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`

## 2026-10-29 11:08 Asia/Shanghai ARC3 Exact Anchor State Replay

5,998 个 Tufa decision anchors 已全部在官方 public environment 上串行重放：

- `500/500` runs 完成，无 replay error；
- `5,998/5,998` 个 anchor 取得 exact board-state hash；
- `4,069` 个 unique full-board states；
- `1,929` 个 repeated state rows；
- level mismatch `0`；
- train/validation 之间共享 state hash `0`；
- 25 条 rich event trace 的 `300/300` 个 pre-action board 完全一致；
- 串行耗时约 `70` 秒。

这同时给出了原始决策面板与去重机制面板。重复状态来自 retry、RESET、
no-op/cycle 或相同开局，不计为独立样本。

证据：

- `research/ARC3_ANCHOR_STATE_REPLAY_20261029.md`
- `research/ARC3_EVENT_ANCHOR_STATE_REPLAY_ALL_20261029.json`
- `research/ARC3_EVENT_ANCHOR_STATE_REPLAY_P0_20261029.json`
- `research/ARC3_EVENT_ANCHOR_STATE_REPLAY_VALIDATION_20261029.json`
- `src/replay_arc3_event_anchor_states.py`
- `src/validate_arc3_anchor_state_replay.py`

## 2026-10-29 11:00 Asia/Shanghai ARC3 H78 and Action-Trace Transfer

已准备 H78：

`kaggle_kernels/arc3_length_stub_scoring_memory_no_reasoning/`

H78 以 H71 为 control，只设置：

`ARC3_SLM_REASONING_CHARS=0`

规则、成功动作数和动作轨迹保留；只去掉上一关获胜回合的 reasoning tail。
在现有 441 个 memory block 上，block token 总量下降 `44.66%`。Notebook
SHA-256：

`517ef0129d21b5208f3778e86899fd11a4b410540a1c81e7507a2fbc47d35a7d`

同时修正并固化跨关动作迁移审计。此前抽取器在 `level_completed` 后没有清空
当前序列，导致结果虚高；修正后 45 个相邻 transition：

- 上一关最后 30 步首动作命中下一关首动作：`17.78%`；
- 按动作分布随机命中基线：`14.35%`；
- 前 3 步位置一致率：`14.81%`；
- 前 30 步位置一致率：`14.56%`；
- 动作集合 overlap：`43.63%`，但顺序只到 `0.2395` similarity。

因此动作轨迹的“动作类型”有重叠，但跨关顺序迁移很弱。H77 rule-only 仍是
第一 memory-content 消融；H78 用于在 H77 失败或不确定时隔离 reasoning。

validator、真实 render behavior、deployment audit、runtime prompt render
和 launcher dry-run 均通过。计划：

`research/experiments/plans/arc3_scoring_prompt_vs_memory_no_reasoning_dev_1p.json`

dry-run：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-memory-no-reasoning`

条件批准语（H77 失败/不确定时使用）：

`批准 ARC3 scoring-prompt vs memory-no-reasoning matched dev，不提交`

证据：

- `research/experiments/H78_MEMORY_NO_REASONING.md`
- `research/ARC3_LENGTH_STUB_SCORING_MEMORY_NO_REASONING_VALIDATION.json`
- `research/ARC3_ACTION_TRACE_TRANSFER_20261029.{md,json}`
- `research/ARC3_MEMORY_ABLATION_TRIANGLE_20261029.md`

当前全量回归：`658 passed, 6 subtests passed`；deployment audit 覆盖
H66-H82。

## 2026-10-29 10:53 Asia/Shanghai ARC3 H77 Rule-Only Memory

已准备 H77：

`kaggle_kernels/arc3_length_stub_scoring_rule_only_memory/`

H77 以 H71 为 control，只设置：

`ARC3_SLM_FULL_LEVELS=0`

memory 仍启用，保留每关 rule 与成功动作数；不渲染成功动作序列和获胜
reasoning tail。Notebook SHA-256：

`d72ac18d43c5cfca6efc372b6d702f4dbd87bfcb8edfedb796be96b020fb75b9`

同一批 441 个实际 memory block 的分析：

- full memory 中位数 `5,225` chars / `1,607` tokens；
- rule-only 中位数 `1,996` chars / `526` tokens；
- block token 总量下降 `66.35%`。

validator 实际执行 embedded memory module，确认 rule/action-count 保留，
action trace/reasoning 不渲染；deployment audit、runtime prompt render 和
launcher dry-run 通过。计划：

`research/experiments/plans/arc3_scoring_prompt_vs_rule_only_memory_dev_1p.json`

dry-run：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-rule-only-memory`

H77 与 H76 是并列消融，不组合；均需先有 H71 稳定 control。未 push、未运行
remote dev、未提交。

最新全量回归：`638 tests` 全部通过；deployment audit 覆盖 H66-H78。

建议批准语：

`批准 ARC3 scoring-prompt vs rule-only-memory matched dev，不提交`

证据：

- `research/experiments/H77_RULE_ONLY_MEMORY.md`
- `research/ARC3_LENGTH_STUB_SCORING_RULE_ONLY_MEMORY_VALIDATION.json`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.{md,json}`
- `research/ARC3_MEMORY_ABLATION_TRIANGLE_20261029.md`

## 2026-10-29 10:40 Asia/Shanghai ARC3 H76 and Expanded Event Anchors

已准备 H76 solved-level memory-off attribution arm：

`kaggle_kernels/arc3_length_stub_scoring_memory_off/`

H76 以 H71 为 control，只修改标题与 cell `21`：

`ARC3_SOLVED_LEVEL_MEMORY=0`

scoring/pacing prompt、length retry、dead-reasoning stub、memory module、
model、scheduler、vision、harness patch 和 startup hardening 全部保持
byte-exact；summary 与 adaptive controller 仍关闭。Notebook SHA-256：

`ef4d4e1c149795d77f4f3af2055797e68ac432521fa01f14f8822f8683275d23`

本地执行了 embedded memory installer：off 返回 `disabled_by_config` 且不
patch hooks，on 正常 patch；37 项 fail-closed 检查、deployment audit、
runtime prompt render 与 launcher dry-run 全部通过。计划：

memory 曝光审计发现 836 个 dev 请求中 441 个带 memory block，单次块长中位数
`5,225` 字符 / 约 `1,607` tokens（Qwen3-1.7B tokenizer surrogate），占完整
请求 token 中位数 `1.77%`，最大 `4.97%`；10 局共只有 22 个 distinct block。
说明 H76 是实质性归因，而不是关闭空层。

`research/experiments/plans/arc3_scoring_prompt_vs_memory_off_dev_1p.json`

dry-run：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-memory-off`

H76 本地 ready，但排序上仍先等 H71 分支提供稳定 control；未 push、未运行
remote dev、未提交。

同时完成 Tufa 500 条完整历史的事件分层扩样：

- 25 个独立游戏簇；
- 500 runs（每局 20 passes）；
- 5,998 个 replayable decision anchors；
- 17 局 / 4,080 tune anchors；
- 8 局 / 1,918 locked holdout anchors；
- 500 条 benchmark history 与 25 条 rich event log 对齐。

证据：

- `research/ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json`
- `research/ARC3_EVENT_ANCHOR_BANK_AUDIT_20261029.json`
- `research/ARC3_EVENT_ANCHOR_BANK_20261029.md`
- `research/ARC3_SAMPLE_EXPANSION_20261029.md`
- `research/ARC3_LENGTH_STUB_SCORING_MEMORY_OFF_VALIDATION.json`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.md`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.json`
- `research/experiments/H76_SCORING_PROMPT_MEMORY_OFF.md`

## 2026-10-29 10:28 Asia/Shanghai ARC3 Deferred Action-Loop Stack

已准备 H75：

`kaggle_kernels/arc3_length_stub_scoring_action_loop/`

H75 = H71 + H73 的 `ARC3_STEP_VERIFICATION_HINT` + H74 的
`ARC3_AUTO_FRAME_DIFF`。逻辑上形成：

`自动对象变化 -> 计划预测 -> 代码核对 -> 首次有效失配停批`

Notebook SHA-256：

`1ff25d2ea1a2fd3d2ea3a45415f648050802183cd47b13ae5a0b26a53de1b4f4`

30 项静态检查、deployment audit 与真实 system-prompt 渲染通过；但
`ready_for_dev_request=false`。H73 与 H74 必须先分别通过 matched-safety
gate，否则 H75 不允许推进，避免两个 prompt 机制混合导致归因失败。

证据：

- `research/experiments/H75_ACTION_LOOP_STACK.md`
- `research/ARC3_LENGTH_STUB_SCORING_ACTION_LOOP_VALIDATION.json`
- `research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`

## 2026-10-29 10:25 Asia/Shanghai ARC3 H74 Auto Frame Diff

已孵化 H74：

`kaggle_kernels/arc3_length_stub_scoring_auto_diff/`

H74 相对 H71 只增加一个已有开关：

`ARC3_AUTO_FRAME_DIFF=1`

该开关使用 repository 内冻结的 object-level frame diff renderer，并在每轮
analyzer opener 自动加入紧凑文本变化摘要；per-action `frame_diff()` 工具和
diff image 仍保留。Notebook SHA-256：

`ee008c590d6c1a1039e46f73b13c96a46beaab37c1cba3fccc635fef6f703a10`

公开 Tufa 25 局、1,073 个 analyzer turn 的实际 settled frames 代理：

- 平均 `274.4` 字符、估计 `91.1` tokens；
- 中位数 `247` 字符；
- 最大 `897` 字符、估计 `299` tokens；
- 300-token budget 下仅 2 次 counts-only 降级；
- 现有 startup 请求里 `72/819 = 8.79%` 的 tool call 显式调用
  `frame_diff()`。

31 项静态检查、deployment audit、patched `ToolAgent` system-prompt 渲染和
launcher dry-run 通过。H74 不并入 H73；两者先分别和 H71 做单变量验证。

建议批准语：

`批准 ARC3 scoring-prompt vs auto-frame-diff matched dev，不提交`

launcher：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-auto-diff`

证据：

- `research/experiments/H74_AUTO_FRAME_DIFF.md`
- `research/ARC3_AUTO_FRAME_DIFF_AUDIT_20261029.md`
- `research/ARC3_LENGTH_STUB_SCORING_AUTO_DIFF_VALIDATION.json`

## 2026-10-29 10:07 Asia/Shanghai ARC3 arc-skill Transfer and H73

通过 AutoDL GitHub 加速一次性拉取公开 `pbshgthm/arc-skill`，固定 commit：

`aebfe39f4bcae4a5c9216fa422c3d26ee8ee31cf`

公开材料报告 frontier model 在 25 局完成 183/183 levels、7,627 次带预测
动作、443 misses；探索单步 miss `37.1%`，计划内序列 miss `2.9%`，
91.6% 动作用于计划。其核心机制是“计划级预测 + 首次失配停批 + 一页式
Verified/Assumed/Plan 笔记”。

没有直接搬完整 runtime。已孵化 H73，即 H71 + 本地 harness 已有开关：

`ARC3_STEP_VERIFICATION_HINT=1`

H73 要求多步计划在代码中核对实际 effect，失配使剩余计划失效时停止 batch；
不增加硬预测语法、外部 runtime、summary 或 adaptive controller。Notebook
SHA-256：

`658d0c1f34d292398a3f0dc39c952a661801dc92f6ba56a643d2934a6101d1e7`

30 项静态检查、deployment audit、patched `ToolAgent` prompt 渲染和 launcher
dry-run 通过。渲染检查中 system prompt 从 H71 的 13,750 字符增至 14,437
字符，step-verification 段符合预期。

真实日志进一步确认 H73 不是空机制：startup-hardened 中 `94.83%` 的 paid
actions 位于多动作计划内，action-bearing turns 中 `67.14%` 为多步计划；
adaptive-floor 对应为 `94.92%` 和 `69.20%`，两臂多步批次中位数均为 6。
详见 `research/ARC3_BATCH_PLAN_EXPOSURE_20261029.md`。

建议在 H71 之后批准：

`批准 ARC3 scoring-prompt vs step-verification matched dev，不提交`

launcher：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-step-verify`

证据：

- `research/experiments/H73_STEP_VERIFICATION_HINT.md`
- `research/ARC3_ARC_SKILL_TRANSFER_AUDIT_20261029.md`
- `research/ARC3_BATCH_PLAN_EXPOSURE_20261029.md`
- `research/ARC3_LENGTH_STUB_SCORING_STEP_VERIFY_VALIDATION.json`
- `research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`
- `research/public_arc3/arc_skill/`

## 2026-10-29 09:43 Asia/Shanghai ARC3 P3 Source and Runtime Audit

一次性下载并审计了公开 CC0 bundle
`gedouluhui/taaf-p3-bundle`（约 444 KB压缩、1.7 MB解压），没有运行或推送
Kaggle notebook。

该 bundle 的新增部分确认为：

- top-8 connected-component MOUSE perception hints；
- 评分公式/时间预算 prompt；
- ACTION7 标签修复。

本地用同一批 182 个公开成功路线点击 checkpoint 审计 P3 hint：hint 在
`182/182` 状态都出现，平均 8 个候选，但 exact 仅 `5/182 = 2.75%`，
within-2 仅 `27/182 = 14.84%`。相比之下，本地全部 component centers
within-2 为 `52.20%`，扩展区域池为 `91.21%`。因此 P3 hint 不作为确定性
候选生成器加入 H71；其 hidden `1.12 -> 1.43` 又没有与 prompt 分离，无法
证明 hint 单独有收益。

保留 P3 的 scoring/pacing prompt 结论，因为 H71 只迁移这一项；ACTION7
命名差异暂不叠加。

同时新增 patched `ToolAgent` 运行检查：H71/H72/H73/H74/H75 的 activation cell 执行后，
精确 550 字符 prompt 位于 13,750 字符 system prompt 起点且仅出现一次。
证据：

- `research/ARC3_P3_PERCEPTION_HINT_AUDIT_20261029.md`
- `research/ARC3_P3_PERCEPTION_HINT_AUDIT.json`
- `research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`
- `research/public_arc3/gedouluhui_p3_bundle/`

## 2026-10-29 09:15 Asia/Shanghai ARC3 Public Scan, H71, and Expanded Sampling

公开区复核确认四条可迁移/不可迁移信号：

- `743060`：评分公式 + 时间预算 prompt 在同为 Qwen3.8-27B FP8 的
  单次 hidden run 中报告 `1.12 -> 1.43`；属于作者自述单次证据；
- 同一 write-up 中，`32k -> 64k` context、温度 `0.6 -> 0.3` 和固定
  archetype playbook 都出现负迁移；
- `753007`：720 秒 server deadline 是近期大量 0 分的关键风险；H70/H71 已
  使用 `3300s` startup allowance 与 `3600s` gateway wait；
- `750885`：同代码 25 局 x 2 pass 两次公开均值 `47.30/48.92`，单局差
  SD `24.0`；再次证明十局单 pass 只能做低分辨率筛选。

据此孵化 H71：

`kaggle_kernels/arc3_length_stub_scoring_prompt/`

H71 相对 H70 只改变 title 与 activation cell，加入 550 字符的评分/节奏
system-prompt prefix。summary、adaptive controller、模型、调度器、memory、
vision、harness patch 和 startup 防护全部保持。Notebook SHA-256：

`97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`

31 项 fail-closed validation、deployment audit、真实 patched `ToolAgent`
system-prompt 渲染和 launcher dry-run 通过：

`python -m src.push_arc3_matched_dev --mode length-stub-scoring-prompt`

渲染检查确认 550 字符 prefix 位于 13,750 字符 system prompt 起点且仅出现一次：

`research/ARC3_SCORING_PROMPT_RUNTIME_CHECK.json`

plan：
`research/experiments/plans/arc3_length_stub_vs_scoring_prompt_dev_1p.json`

仍未 push、未运行 dev、未提交。建议批准语：

`批准 ARC3 length-stub-safe vs scoring-prompt matched dev，不提交`

summary 样本扩样器已升级为按游戏哈希预锁定 17/8 split。公开 Tufa
transcripts 已生成 `25 局 x 4 个位置 = 100` 个 checkpoint（68 tune /
32 holdout），并完成本地 Qwen3-1.7B 的 `compact` 对 `handoff` 串行评估：

- game-macro fact recall：`43.28% -> 61.21%`，`+17.93pp`；
- game-cluster 95%：`[+13.80pp, +21.99pp]`；
- field coverage：`45.86% -> 87.43%`，`+41.57pp`；
- locked holdout 8 局：fact `+18.78pp`，W/T/L `8/0/0`；
- locked holdout field：`+40.18pp`，W/T/L `8/0/0`。

4 个 384-token cap-hit checkpoint 已用 1024 cap 串行重跑。H63 handoff 无
cap hit，自然最大 `407` tokens；compact 仍有两个 case 达到 `1024`，输出
2,399/2,492 字符。因此 H68/H69 的 4096 output cap 在本机 surrogate 上约有
10x 余量，但线上 Flash-Next 仍需 dev。

同时准备了 deferred finalist H72：

`kaggle_kernels/arc3_balanced_summary_scoring_prompt/`

H72 = H69 的 12k summary + 4096 cap + handoff/CURRENT + H57/H58，再加 H71
的评分/节奏 prompt。33 项静态检查通过，但 `ready_for_dev_request=false`；
必须等 H71 和 H69/H68 两条单变量分支各自通过后，才允许测试这个组合。
SHA-256：

`52f54bbae2ca0607c459ddb6427e3bb6252167dcb70495531e5601ad4dd24002`

当前全量回归：`658 passed, 6 subtests passed`。H70/H71/H72/H73/H74/H75 均
未 push、未运行 remote dev、未提交 scoring。

交接摘要：

`research/ARC3_OVERNIGHT_HANDOFF_20261029.md`

证据文件：

- `research/experiments/H71_LENGTH_STUB_SCORING_PROMPT.md`
- `research/experiments/H72_BALANCED_SUMMARY_SCORING_PROMPT.md`
- `research/ARC3_LENGTH_STUB_SCORING_PROMPT_VALIDATION.json`
- `research/ARC3_BALANCED_SUMMARY_SCORING_PROMPT_VALIDATION.json`
- `research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_CASES_20261029.json`
- `research/ARC3_SUMMARY_TRANSCRIPT_EXPANDED_RESULTS_20261029.md`
- `research/ARC3_SUMMARY_TRANSCRIPT_CAP_HIGHCAP_EVAL_20261029.json`
- `research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`

## 2026-10-29 09:07 Asia/Shanghai ARC3 H70 Exposure and Startup Audit

H70 的公开配置、真实 retry 曝光和 scoring-start 防护已完成机器审计：

- `setup_env` 与 AGI Boys v83 public `35.35` 逐字一致；
- startup control 有 `7` 次 zero-tool `finish_reason=length`；
- 共浪费 `86,016` completion tokens；
- `7/7` 下一次 retry 都恢复为 tool call；
- retry prompt 增量中位数 `+13,272`；
- gateway wait `3600s`、game-list retry `5`、start-RESET retry `4`、
  keepalive `540s`、server startup `3300s` 均显式存在。

`length-stub-safe` 与 `summary-rescue` 两套 launcher 均只 dry-run，未调用
Kaggle。全量回归为 `607 passed, 6 subtests passed`。

## 2026-10-29 06:02 Asia/Shanghai ARC3 H70 Length/Stub Safe

公开高分 AGI Boys v83 实际保持 summary disabled，使用 base history/context
drain。为给 0 分后的第一发提供低风险路径，已孵化 H70：

`kaggle_kernels/arc3_length_stub_safe/`

H70 在 startup-hardened memory-v3 上只增加：

- H57 output-limit retry classification；
- H58 dead-reasoning stub。

summary、handoff prompt、CURRENT repair、adaptive context/image/controller
全部关闭或不存在。

Notebook 为 `619,900` bytes，SHA-256 为
`6f18fa265630cea0d500a52f4877ceb8e1399609f30409530bc40c220fb4b3a4`。
原 27 个 base cell 除 title 外逐字保留；H70 共 29 cells，extra index 为
`[7, 22]`。validator 29 项通过，并确认 `setup_env` 与公开 AGI Boys v83
逐字一致。

startup control 的 retry exposure 已量化：

- 7 次 zero-tool length，共浪费 `86,016` completion tokens；
- 7/7 下一次 retry 都恢复为 tool call；
- retry prompt 增量中位数 `+13,272` tokens；
- affected games：ar25、lp85、r11l、re86、tu93。

报告：
`research/ARC3_LENGTH_RETRY_EXPOSURE_20261029.md`

低风险 dev：

`research/DEV_REQUEST_ARC3_LENGTH_STUB_SAFE.md`

批准语：

`批准 ARC3 memory-v3-startup vs length-stub-safe matched dev，不提交`

已准备 launcher：

`python -m src.push_arc3_matched_dev --mode length-stub-safe`

plan：
`research/experiments/plans/arc3_startup_vs_length_stub_safe_dev_1p.json`

dry-run 通过，未调用 Kaggle。

## 2026-10-29 05:58 Asia/Shanghai ARC3 Rescue Dev Launcher Ready

已把首选 H68 vs startup control 做成 fail-closed matched dev 计划：

- plan：
  `research/experiments/plans/arc3_startup_vs_pure_summary_bounded_dev_1p.json`
- mode：
  `python -m src.push_arc3_matched_dev --mode summary-rescue`
- dry-run：通过；
- plan authorization：competition submission 明确为 false；
- 两臂 kernel、版本、panel、RTX、GPU、private/offline、BYOD 和 competition
  scope 全部校验通过。

没有 `--execute`，没有调用 Kaggle。readiness 记录：

`research/ARC3_RESCUE_DEV_READY_20261029.md`

## 2026-10-29 05:55 Asia/Shanghai ARC3 H69 Balanced Summary Interval

已固化 recorded-trace interval audit，并孵化 H69：

`kaggle_kernels/arc3_pure_summary_current_balanced/`

H69 与 H68 唯一差异：

`ARC3_SUMMARY_INTERVAL_TOKENS=12288`（H68 为 8192）

startup-hardened 正增长代理：

- 8k：234 次 / 10 局，均值 23.4，最忙局 30；
- 12k：168 次 / 10 局，均值 16.8，最忙局 21；
- 16k：129 次 / 10 局，均值 12.9；
- 24k：87 次 / 10 局，均值 8.7。

12k 将估算 summary 调用量降低 `28.2%`，同时仍保持较密集压缩。H69 保留
H68 的 4096 output cap 和 replacement。

Notebook 为 `628,981` bytes，SHA-256 为
`1d2b59c24331e02932bc800e91ba6221d949da94098f24cf29c7afc51ac3dbf1`。
validator 28 项通过。未 push、未 remote dev、未提交 scoring。

可选 interval A/B：

`research/DEV_REQUEST_ARC3_BALANCED_SUMMARY.md`

批准语：

`批准 ARC3 pure-summary-balanced vs bounded matched dev，不提交`

## 2026-10-29 05:51 Asia/Shanghai ARC3 Startup-Base Summary Transfer

此前 H63 prompt 证据来自 adaptive-floor 请求轨迹；H66/H68 已改用
startup-hardened base，因此从 `arc3_memory_v3_startup_hardened_v1` 重新抽取
40 个 checkpoint，用同一本地 Qwen 配对复验。

结果：

| Prompt | Fact recall | Field coverage | Mean chars |
|---|---:|---:|---:|
| generic | 22.10% | 50.36% | 1143.4 |
| H62 compact | 35.12% | 49.29% | 710.8 |
| H63 handoff | **46.11%** | **86.79%** | **587.1** |

H63 相对 H62：

- fact recall `+10.99pp`，cluster 95% CI `[+6.33pp, +15.49pp]`；
- field coverage `+37.50pp`，CI `[+33.21pp, +42.14pp]`；
- length ratio `0.826`。

CURRENT repair 在该 base 上再提升 fact recall `+2.17pp`，并清除了所有检测到
的 missing level/step 与 progress contradiction。过程中还发现并修复了
`Progress: successful` 未被旧 `success` 正则覆盖的边界。

结果为 `607 passed, 6 subtests passed` 时的 40-checkpoint 本地 surrogate，
不是完整游戏分数。报告：

`research/ARC3_SUMMARY_CONTROL_BASE_EVAL_20261029.md`

## 2026-10-29 05:35 Asia/Shanghai ARC3 H68 Bounded Summary Output

已孵化 H68：

`kaggle_kernels/arc3_pure_summary_current_bounded/`

H68 与 H66 唯一差异：

`ARC3_SUMMARY_MAX_GEN=4096`（原为 12288）

依据：65 个真实 H63 surrogate summaries 的平均 completion 为
`216-221` tokens；最初最大值恰好碰到本地评估的 `384` token cap，因此已把
4 个 cap-hit checkpoint 用 `1024` cap 重跑。H63 handoff 在重跑中无 cap hit，
自然最大为 `407` tokens；compact 仍有两个 case 达到 `1024` 并输出
2,399/2,492 字符。故 4,096 在本机 surrogate 上约有 10x 余量，也能截住
compact rambling；生产 Flash-Next 仍需 dev 确认。公开 `752191` 报告过一次
summary cap 相关空输出，因此不能把 4096 视为线上已证明的安全边界。

Notebook 为 `628,833` bytes，SHA-256 为
`2af8ddac66135d6924cc9ea4031cad2a90927703eb95e67e8ef8747a4e4badc6`。
validator 30 项通过；patched fake-agent runtime 也实际跑过 4096-token
replacement 分支。未 push、未 remote dev、未提交 scoring。

可选 matched dev：

`research/DEV_REQUEST_ARC3_BOUNDED_SUMMARY.md`

批准语：

`批准 ARC3 pure-summary-bounded vs pure-summary matched dev，不提交`

## 2026-10-29 05:28 Asia/Shanghai ARC3 H67 Conservative Compaction Rescue

已孵化与 H66 同源码的 conservative summary compaction：

`kaggle_kernels/arc3_pure_summary_current_compaction/`

与 H66 唯一差异：

`ARC3_SUMMARY_REPLACES_HISTORY=0`

它保留 summary checkpoint，不立即替换 transcript。Notebook 为 `628,814`
bytes，SHA-256 为
`2b6fcad489e29eb70ae98297d6bd866aad60e50c02fb606802f1b156acf80912`。
validator 28 项全部通过。

如果在 de-adapted base 上比较 summary loss policy，使用：

`research/DEV_REQUEST_ARC3_PURE_SUMMARY_COMPACTION.md`

批准语：

`批准 ARC3 pure-summary-compaction vs pure-summary-replacement matched dev，不提交`

未 push、未 remote dev、未提交 scoring。

## 2026-10-29 05:26 Asia/Shanghai ARC3 H66 Pure Summary/Current Rescue

H65 关闭了 adaptive controller，但仍保留 adaptive module、install cell 和
circuit breaker。逐 cell 差异审计后，已孵化更干净的 H66：

`kaggle_kernels/arc3_pure_summary_current/`

H66 直接以 startup-hardened memory-v3 为策略 base，只增加 4 个 cell：

- H57 pure-reasoning length retry patch；
- H63 handoff summary prompt patch；
- H64 deterministic CURRENT patch；
- 一个纯 summary env activation cell。

adaptive module、dynamic context/image/drain、adaptive breaker 和 capture
cell 全部移除，不再以 disabled dead code 形式保留。

Notebook 为 `628,660` bytes，SHA-256 为
`e8f0ec74774fda40750ee5d64d2804712fda9444f0bf97ac9c3270c86fa95763`。
原 startup-hardened 27 个 cell 除 title 外逐字保留，H66 为 31 cells，额外
cell index 为 `[7, 8, 9, 24]`。validator 的 37 项检查全部通过。

另用临时 patched harness + fake ToolAgent 实际执行 rolling-summary：

- H66 replacement 将 history 缩成 2 条 control messages；
- H67 compaction 将 summary pair 追加到 4 条 history；
- 两条路径都保留 handoff prompt，并把 CURRENT 修正为 `step 142`、
  `status=SAME_LEVEL`，同时保留模型写出的 gate 事实。

runtime artifact：
`research/ARC3_PURE_SUMMARY_RUNTIME_CHECK.json`

shared deployment audit 还确认 H66-H70 的 competition source、两份 source
dataset、Flash-Next target/drafter 模型、RTX PRO 6000、GPU-on、TPU-off、
private/offline 和 pinned BYOD 全部逐项一致；无 submit/download 命令或
secret pattern：

`research/ARC3_RESCUE_DEPLOYMENT_AUDIT.json`

同一审计还显式确认五条 scoring-start 防护均存在：gateway wait 3600s、
game-list retry 5、start-RESET retry 4、keepalive 540s、server startup
3300s。

首选直接 dev（H68 bounded）：

`research/DEV_REQUEST_ARC3_BOUNDED_SUMMARY_VS_STARTUP.md`

批准语：

`批准 ARC3 memory-v3-startup vs pure-summary-bounded matched dev，不提交`

H66/H67 的无 cap 对照和 loss-policy 对照仍保留，但不再作为第一发。

push dry-run、plan load 和双 kernel metadata 校验已通过：

`python -m src.push_arc3_matched_dev --mode summary-rescue`

计划为
`research/experiments/plans/arc3_startup_vs_pure_summary_bounded_dev_1p.json`；
paperwork/launcher 说明见
`research/ARC3_RESCUE_DEV_READY_20261029.md`。未调用 Kaggle。

H65 仅保留为中间 ablation，不再作为推荐候选。未 push、未 remote dev、
未提交 scoring。

## 2026-10-29 05:22 Asia/Shanghai ARC3 Adaptive-Floor Zero and H65 Rescue

用户已确认 scoring ref `57746633`
（`arc3-memory-v3-adaptive-floor` v1）线上得分 **`0.00`**。

这不是等待回分：adaptive-floor v1 的 10 局 dev `77.80 / 63 levels / 6 wins`
没有转移到 scoring。线上最佳基线恢复为 original memory-v3 `30.23`。
由于 hidden logs 不可见，不能把 0 分唯一归因到某个 adaptive 组件；但任何
adaptive-floor descendant 在再次推进前都必须先移除该 controller。

已孵化 H65 rescue：

`kaggle_kernels/arc3_summary_current_safe/`

H65 以 H64 为源码，只有一个安全变更：

`ARC3_ADAPTIVE_CONTEXT_BUDGET=0`

该开关使 adaptive context、dynamic drain 和 dynamic image scale 均不安装。
保留：

- startup/scorecard hardening；
- original memory-v3 gameplay policy；
- solved-level memory；
- length retry 与 dead-reasoning stub；
- summary replacement；
- H63 handoff prompt；
- H64 deterministic CURRENT repair。

Notebook 为 `677,499` bytes，SHA-256 为
`0586936636b1690765947aa885bd2417ad1c3466b74f90b96e89822699019709`。
validator 确认 adaptive config 为 `enabled=false`，且 H64 summary/current
patch、memory、harness patch 和 gameplay policy 保持原样。

推荐下一组 dev：

`research/DEV_REQUEST_ARC3_SUMMARY_CURRENT_SAFE.md`

批准语：

`批准 ARC3 memory-v3-startup vs summary-current-safe matched dev，不提交`

未 push、未 remote dev、未提交 scoring。

## 2026-10-29 05:20 Asia/Shanghai ARC3 H64 CURRENT Deterministic Repair

> Critical correction: scoring ref `57746633`
> (`arc3-memory-v3-adaptive-floor` v1) returned **`0.00`**. H64 inherits that
> exact adaptive base and therefore is not remotely ready. The CURRENT
> normalizer itself remains useful, but it must be transferred onto a de-adapted
> memory-v3 base before any dev/scoring push.

对 H63 的 65 个真实 summary 输出做了确定性 replay。新增的 H64 不改模型
请求，只在 summary 生成后用 harness `_last_step_summary` 修正 `CURRENT`：

- level；
- end action number；
- run-complete / level-advanced / level-reset / same-level status；
- latest executed action。

模型写出的非状态证据保留；缺失 CURRENT 时前置确定性 header；stale 或字段
不全时不做修改。

模拟结果相对于 H63：

| Panel | Fact recall | 95% cluster CI | Length |
|---|---:|---:|---:|
| dev 40 checkpoints / 10 games | **+1.95pp** | `[+0.59pp, +3.40pp]` | `+15.9` chars |
| holdout 25 games | **+5.33pp** | `[+1.00pp, +11.00pp]` | `+18.8` chars |

field coverage 不下降，900 字符预算通过率保持不变。

已孵化 H64：

`kaggle_kernels/arc3_adaptive_floor_handoff_current/`

H64 在 H63 逐字保留的基础上只新增一个 deterministic source-patch cell。
Notebook 为 `677,208` bytes，SHA-256 为
`d660e4d8f51252f57a550005ad42e3f945c7859398bc7ffc13737f49b9c23116`。

Builder、唯一 anchors、patched-source compile、packaged helper runtime、
module/source parity、package validator 和两组 simulation gate 均通过。
全量项目回归为 `607 passed, 6 subtests passed`。
未 push、未 remote dev、未提交 scoring。

旧请求文档（在 de-adapted 前不得执行）：

- 直接挑战当前 champion：
  `research/DEV_REQUEST_ARC3_HANDOFF_CURRENT_VS_INCUMBENT.md`
- 若需要隔离 deterministic post-processing：
  `research/DEV_REQUEST_ARC3_HANDOFF_CURRENT.md`

## 2026-10-29 05:01 Asia/Shanghai ARC3 H63 Handoff Summary

> Critical correction: H63 also inherits adaptive-floor v1. The summary prompt
> evidence is valid, but the candidate base is online-rejected after
> `57746633` returned `0.00`.

已将 summary-prompt 样本从 4 个受控案例扩展到两组真实 checkpoint：

- development：adaptive-floor matched dev 的 10 个游戏，每局 4 个时点，
  共 40 个案例；
- holdout：公开 Tufa transcript 的 25 个游戏，每局 1 个时点，共 25 个案例。

同一本地 `Qwen/Qwen3-1.7B`、greedy decoding、384-token 输出上限，配对比较
generic、H62 compact 和新 H63 handoff。按 game cluster bootstrap：

| Panel | H63 vs H62 fact recall | H63 vs H62 field coverage | Length ratio |
|---|---:|---:|---:|
| dev 10x4 | **+11.31pp** | **+32.14pp** | **0.784** |
| holdout 25x1 | **+12.27pp** | **+44.57pp** | **0.987** |

两组的 95% game-cluster bootstrap 区间均位于零以上。H63 在 dev 的长度为
generic 的 `53.56%`、为 H62 的 `78.41%`；900 字符预算通过率为 `97.5%`。
holdout 的 900 字符通过率为 `92%`，无 board dump。

另测试并拒绝两个更严格变体：

- 固定 `level=/action=/status=/last=` 语法的 strict prompt，dev fact recall
  下降 `26.09pp`；
- 仅追加“从最新状态复制 level/action/progress”的 status prompt，dev fact
  recall 下降 `4.36pp`，且 progress 矛盾从 4 增至 9。

因此七字段 H63 保留；后续只通过确定性 post-processing 演进为 H64。

已孵化 H63：

`kaggle_kernels/arc3_adaptive_floor_handoff_summary/`

H63 只替换 H62 的 summary prompt，要求固定七项：
`CURRENT / VERIFIED / REFUTED / OPEN / PLAN / BUDGET / LIMITS`。
H59 summary boundary、H60 replacement、adaptive floor、memory、harness
patch、模型、scheduler 和 gameplay policy 均保持逐字一致。Notebook 为
`671,488` bytes，SHA-256 为
`3551411ad6d6a11199a588e25b9ece3ee26d1c2b62ec0cc1b7140ef8329280fa`。

确定性 builder、unique-anchor activation replacement、patched notebook
compile、package/runtime validator、dev gate 和 external holdout gate 均通过。
全量项目回归为 `592 passed, 6 subtests passed`。
未 push、未 remote dev、未提交 scoring。

请求文档：

`research/DEV_REQUEST_ARC3_HANDOFF_SUMMARY.md`

## 2026-10-29 04:25 Asia/Shanghai ARC3 H62 Compact Structured Summary

已用本地公开 `Qwen/Qwen3-1.7B` instruction model 做摘要 prompt surrogate。
推理-only，无训练，4 个受控 ARC3 continuation histories，greedy decoding。

结果：

| Prompt | Fact recall | Field coverage | Mean chars |
|---|---:|---:|---:|
| generic | 0.8490 | 0.7500 | 688.3 |
| H61 structured | 0.9268 | 0.8929 | 1114.8 |
| H62 compact | **0.9545** | **0.8214** | **608.8** |

H61 虽然提高保留率，但摘要长度增加 `61.97%`，超过预注册 25% gate，
因此本地拒绝，不推送。

H62 相对 generic：

- fact recall `+10.56pp`；
- field coverage `+7.14pp`；
- summary length `-11.55%`。

已孵化 H62：

`kaggle_kernels/arc3_adaptive_floor_compact_summary/`

H62 在 H60 基础上增加 compact summary contract：7-10 个 bullet、禁止重复、
不输出 board dump、覆盖 7 类 continuation state，并以 900 字符为目标。
Notebook 为 `670,981` bytes，SHA-256 为
`fe3edd8afaab98d79f9e578d801441c0929c395b2de2b5f5ca8f5e1f96a54f3d`。

确定性 builder、唯一 anchor patch、patched-source compile、package/runtime
validator 和 local surrogate gate 均通过。未 push、未 remote dev、未提交
scoring。

结果文档：

`research/ARC3_SUMMARY_PROMPT_LOCAL_EVAL_20261029.md`

请求文档：

`research/DEV_REQUEST_ARC3_ADAPTIVE_FLOOR_COMPACT_SUMMARY.md`

## 2026-10-29 04:07 Asia/Shanghai ARC3 H60 Public-Parity Semantic Replacement

已继续审计公开实现
[`raimondasl/persistgym`](https://github.com/raimondasl/persistgym)
commit `a1d0e6195b64003b6554bffd68f3c88cb0ac9143`，并孵化了与公开
summary loss policy 更接近的 H60：

`kaggle_kernels/arc3_adaptive_floor_semantic_replacement/`

公开实现的关键事实：

- `MAX_CONTEXT_LENGTH=1,048,576`；
- summary trigger `175,000` provider tokens，占上下文 `16.6893%`；
- `summary_keep_recent_tokens=0`；
- 可用 summary 会替换之前 transcript；
- rolling-summary 模式下禁止 oldest-turn trim；
- S1 计数运行在 758 steps 中发生 120 次 compaction，平均每 `6.3` steps
  一次；
- 公开 4 局 mean RHAE：summary replacement `63.08`，direct truncation
  `9.24`；仍需保留“每配置一次、不同模型”的证据边界。

因此 H59 的 summary interval 校准为 `8192`。公开 S1 每 6.3 steps 压缩
一次；我们 10 局 adaptive-run 有 2,234 actions，`8192` 的历史增长代理
估算约 267 次压缩，即每局 26.7 次，接近公开每局约 30 次。H60 与 H59
只差一个开关：

`ARC3_SUMMARY_REPLACES_HISTORY=1`

H60 的 8,192 interval、H58 dead-reasoning stub、adaptive controller、
memory、harness patch、模型、scheduler、vision 和 gameplay policy 均保持
逐字一致。Notebook 为 `668,114` bytes，SHA-256 为
`cd49f7231af26aece2735dcb0f089795fbc8bcc4ecd6d75b66d71542c008edcf`。

确定性 builder、package validator 和真实 replacement-branch runtime test
通过。未 push、未 remote dev、未提交 scoring。

下一轮最高信息量配对：H59 conservative compaction vs H60 summary
replacement。请求文档：

`research/DEV_REQUEST_ARC3_ADAPTIVE_FLOOR_SEMANTIC_REPLACEMENT.md`

## 2026-10-29 03:52 Asia/Shanghai ARC3 H59 Semantic Compaction

已孵化 H59：

`kaggle_kernels/arc3_adaptive_floor_semantic_compaction/`

它在 H58 逐字不变的基础上，仅修改 title 和 activation cell，启用冻结
harness 已内置、但此前完全关闭的 rolling summary：

- `ARC3_SUMMARY_INTERVAL_TOKENS=8192`；
- `ARC3_SUMMARY_TURN_CONTEXT=1`；
- `ARC3_DRAIN_STOP_AT_SUMMARIES=1`；
- `ARC3_SUMMARY_REPLACES_HISTORY=0`；
- `ARC3_SUMMARY_ENABLE_THINKING=0`；
- `ARC3_SUMMARY_MAX_GEN=12288`。

这不是激进的“摘要立即替换全部历史”。只有在拿到可用摘要后，普通 drain
才可能停在摘要边界；摘要失败则回退到现有逐块淘汰行为。

公开 discussion `752191` 在 4 局上报告 summary compaction 相比 direct
truncation 的 mean RHAE 从 `9.24` 到 `63.08`，但只有每配置一次运行，且
模型不同，因此仅作为高价值机制线索。当时 incumbent（现已 online-rejected）
的 10 局匹配 dev 消耗
`1,417,793` completion tokens。公开 S1 在 758 steps 中压缩 120 次，约
每局 30 次。以正 prompt-token growth 的粗代理在 `8192` 间隔下估算，
adaptive 10 局约 267 个 summary interval，startup control 10 局约 294
个，合并为 561 个；对应每局约 28.1 次尝试，明显更接近公开压缩频率。
该数字不是精确 trajectory replay，但足以提醒实验重点检查 summary 请求
时延与 action starvation。

Notebook 为 `667,803` bytes，SHA-256 为
`b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1`。
确定性 builder、package validator 与真实 harness switch runtime check
通过；真实 summary 分支与 summary-aware trimmer 边界测试也通过。已准备
`src/audit_arc3_semantic_compaction_pair.py`，用于拿到 H58/H59 产出后自动
检查完整 panel、摘要接受数、致命日志、完成层数和丢胜局。当前全量测试
为 `607 passed`，score-climb doctor 为
`16 PASS / 1 allowed WARN / 0 FAIL`。未 push、未 remote dev、未提交
scoring。

若 H60 出现 summary 缺失、动作/时长饥饿或退层，则退回 H58/H59 保守路径。
H59 请求文档：

`research/DEV_REQUEST_ARC3_ADAPTIVE_FLOOR_SEMANTIC_COMPACTION.md`

## 2026-10-29 03:50 Asia/Shanghai ARC3 H58 Dead-Reasoning Context Stub

已孵化新的窄候选：

`kaggle_kernels/arc3_adaptive_floor_dead_reasoning/`

它保留 H57 的 `finish_reason=length` 分类和 shorter-reasoning retry prompt，
并通过现有开关 `ARC3_STUB_DEAD_REASONING=1`，把执行了零个 tool 的纯推理回复
替换为短上下文 stub；完整死推理仍保存在 transcript 中。

精确日志证据：

- adaptive-floor v1 有 5 个 `length` 零 tool 回复，共烧掉 `61,440`
  completion tokens；
- 两套同源 dev 日志合计有 14 个零 tool 回复（12 个 `length`、2 个正常
  `stop`），全部在下一回复恢复；零动作后的 prompt 增长中位数为 `12,943`
  tokens，最大 `13,363`；
- 其中两个发生在 `re86` 的不同位置，并非连续失败；
- 两个恢复请求的 prompt 分别增长 `12,927` 和 `12,959` tokens，证明截断的
  死推理被原样带入下一次请求；
- startup-hardened control 另有 7 个 `length` 和 2 个正常 `stop` 零 tool
  回复；
- 25 局 Tufa public one-pass 中有 1 个 `length` 和 7 个 `stop` 零 tool
  回复；
- 公开 discussion `743319` 独立报告：失败回合留在 recent context 中会诱发
  no-tool 模仿和长链空转。

候选只改 title 和 activation cell：[0, 25]。H57 source patch、adaptive
controller、solved memory、embedded harness patch 和 gameplay policy spans
均保持逐字一致。Notebook 为 `666,707` bytes，SHA-256 为
`e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e`。

静态 package validator 与真实 harness flag runtime check 通过。未 push
kernel、未跑 remote dev、未提交 scoring；所有授权字段均为 `false`。

最高信息量的下一次配对实验是 H57 vs H58。请求文档：

`research/DEV_REQUEST_ARC3_ADAPTIVE_FLOOR_DEAD_REASONING.md`

## 2026-10-26 04:45 UTC AGI Boys v83 Direct Migration

## 2026-10-26 04:45 UTC AGI Boys v83 Direct Migration

已完整审计公开 kernel
`romantamrazov/the-agi-boys-i-am-better` 的历史最佳 v83（public LB
`35.35`）和 URL 当前 v86（`0.00`）。两版的 23 个 annotated cell source
完全相同；v86 在 721 秒启动期限到达时 SGLang 尚未 ready，早段连接失败，
因此不能把 `0.00` 解释成算法退化。

现有候选基座已经直接包含 v83 的全部 16 个 changed files 和逐字相同的
`setup_env` 块。项目 patch 仅额外加入一项 sandbox 安全修复：不再把扩展后
的 bootstrap 通过单个 Linux `argv` 参数传入。

已孵化并进一步升级新的 matched pair：

- treatment：`kaggle_kernels/candidate_duck_agi_boys_cache_safe/`；
- control：`kaggle_kernels/arc3_agi_boys_public_control/`；
- treatment profile `agi_cache`，仅增加 cache-safe evidence lifecycle；
- control profile `agi_control`，保留 public-v83 harness/runtime，关闭项目
  自有可选层；
- 两者只差 cell `[0, 30]`，所有 runtime cells 一致；
- SGLang 改为后台健康监控，benchmark 不再等待完整模型加载才发出首个 action；
- active evidence delta 在下一轮 user prompt 中一次性显示最新事实，不修改
  system prefix；
- notebook bytes `637909` / `637425`，均低于 1MB。

缓存安全语义：普通 playbook 更新不重写 system prompt；仅 context trim 时
提交最新块；换关/RESET 将 level-local facts 降级为 assumptions；refuted
facts 保留；下一次 user prompt 仅收到一次 transition notice。

验证：

- public v83/v86 source equivalence、16-file patch inventory、exact
  `setup_env`、真实 `ToolAgent` install 全通过；
- candidate/control static validator 全通过；
- frontier factorial 已因共享 episodic source 更新而重建并重新通过；
- base Python `479/479`；
- isolated Kaggle Python `479/479`；
- `kaggle-score-climb` doctor：`16 PASS / 1 WARN / 0 FAIL`。
- winner-path 技术回放 `10/10` 局、`1,439/1,439` transitions 精确一致；
  因第二 run 计分规则未明确，尚未接入候选。

未推送任何 kernel，未提交 scoring。详细报告：

- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_NOTEBOOK_AUDIT_20261026.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_CACHE_SAFE_CANDIDATE_20261026.md`

## 2026-10-25 14:47 UTC Nonregressive Composite

已孵化
`kaggle_kernels/candidate_duck_memory_composite_nonregressive/`。

默认 `safe` profile 保留 memory-v3、frequency-gated success-UCB top3
prior、staged 一次 level-1 retry（120 早触发，170 回退）、
episodic evidence、runtime postprocess 和 phase failure guard；关闭 early
fork、prediction grammar、epistemic controller、goal verifier、学习型
effect/click 和 recovery hints。

top3 prior 现在增加 `Dirichlet(alpha=0.5)` posterior-mass gate，safe 默认
阈值为 `0.8`。真实 trace 审计中，public、memory-off、memory-on 分别把
注入数从 `7->6`、`14->11`、`15->12`，top3 命中率保持或略升。

随后把 top3 的**排序**改为 Jeffreys Beta(0.5, 0.5) 后验均值加
`0.5×SD` 的 success UCB；**门禁仍沿用原频次 top3 mass**，因此不会增加
注入。实际每关最近 30 个 action/effect 切片中，public、memory-off、
memory-on 的 gated hits 分别为 `2->2`、`8->8`、`10->11`，没有 top3 或
有效动作命中回退；memory-on 为 1 个 paired-game win、0 loss、9 tie，
bootstrap 下界仍为 `0.000`。这是 trace 方向证据，不是线上增益证明。

测试过的 posterior-dominance fallback gate 虽减少候选集合变化，但在
memory-on 15-action 稳健切片中损失 1 个 top3 hit，已按预注册 kill 规则
拒绝；当前仍使用原始 success-UCB。

phase failure guard 也升级为 Beta-Bernoulli 门限：safe 默认要求同一 key
至少两次失败，且 Jeffreys 后验成功概率不超过 `0.2`，并保留一次立即重发
override。support=2 在 public 保留 241 个潜在动作节省和 17 局覆盖；
memory-off 无 eligible group，memory-on 仅 1 个 group 且无潜在阻断。

retry 不再是单一阈值：safe 在首个 >= action 120 的 turn boundary 只评估一次最近 20 个
action/effect，若 `noop_hud20 >= 0.25` 就提前进入唯一一次 RESET，否则
回退 action 170。窗口不足时绝不提前。预注册 maximin 审计中，25 个
leave-one-game-out 中 24 折选择 `0.25`、1 折选择相邻的 `0.30`；相对纯
170，score proxy 为 `+0.1530` vs `+0.0750`，增益 `+0.0781`，W/L/T
`16/0/9`，bootstrap 下界 `+0.0659`，但有 2 个 late-success exposures。
full profile 仍保留 140。

后续测试了 `unique_state20 <= 0.45` 的状态多样性 veto：它消除了两个
late-success exposures，但相对纯 170 的增益降到 `+0.0409`，低于预注册
`+0.05` MDE，因此拒绝接入，当前 safe 仍使用 no-op-only gate。

optional helper tools 增加 risk-controlled abstention：按审计延迟的 4 倍
（5–20s 区间）设硬阈值，调用至少 3 次后用 95% Wilson 失败率下界控制
`0.1` 风险预算。被 abstain 的 tool snippet 不会执行；不含 blocked tool 的
基础动作路径不受影响。该实现是 empirical risk control，不冒充严格
conformal guarantee。

随后完成 20-payload（10 calibration + 10 validation）延迟校准，并追加
5 个剩余 public + 20 个 memory-dev payload 作为 external stress set。
原始 sub-second conformal 阈值被控制器的 5 秒 floor 接管；最终采用
`max(5s, 1×q)`。该阈值在 original 与 external 两套 validation 上所有工具
exceedance 均为 0。它是保守工程 guard，不冒充 hidden-score conformal
guarantee。

另外增加 runtime calibration drift monitor：每工具最近 8 次调用中，只要
至少 5 次观测且中位延迟达到 5 秒上限的 80%，就提前 abstain 该 optional
tool。drift block 从 120 秒 cooldown 开始，到期后清空 latency window 并
允许重新探测；若再次 drift，则 cooldown 指数翻倍到 600 秒封顶。
failure-budget block 不按时间自动解除。它不会提高 5 秒上限，也不会拦截
仅含基础 action 的 snippet。

Synthetic timer 审计覆盖单 spike、瞬时 drift、持续 drift 和 failure-budget：
单 spike 不误封；瞬时 drift 在 120 秒后恢复；持续 drift 按
`120 -> 240 -> 480 -> 600` 秒退避；failure-budget 即使等待 10,000 秒
也不解除。

`full` 可复现 aggressive composite，`v3` 可关闭全部可选层作为同源控制。
可选层安装失败现在全部 fail-open；所有 optional hooks 安装后还增加运行时
circuit breaker。若可选 analyze 链出现未捕获异常，会恢复 memory-v3 方法集、
关闭 optional flags 并继续当前回合。基础模型、输入、serving 和 memory 仍
fail-closed。

静态、fail-open、circuit breaker、success-UCB 和 staged-retry 专项测试
通过；base 与隔离 Kaggle 环境全量 `452/452` 测试通过。Notebook 为
`620,732` 字节，
SHA-256 为
`be7a65a2ea370fa84f14c1705df24702f0f876d850783962155add93a637dffd`。

尚未运行本地 panel 或远端 dev；非劣性 gate 未评估，当前
`noninferiority_passed=null`，不是通过。预注册计划为
`arc-prize-2026-arc-agi-3/research/experiments/plans/composite_nonregression_8p.json`。

已本地生成私有同源 v3 control：
`kaggle_kernels/arc3_nonregressive_v3_control/`，kernel ID 为
`intoxicatinglips/arc3-nonregressive-v3-control`。它与 safe 候选只差
title/identity 和默认 profile 两个 cell；readiness 与 hash 校验全部通过。
配对 Stage-0 请求见
`research/DEV_REQUEST_NONREGRESSIVE_COMPOSITE.md`，尚未 push 或运行。

Stage-0 门禁已实现于
`arc-prize-2026-arc-agi-3/src/arc3_nonregressive_stage0_gate.py`：
拿到两个 run 目录后自动检查 profile、circuit breaker、staged-retry
telemetry、记录有效性、level-1 coverage 和灾难性退层。单 pass RHAE 只作为
诊断值，不用于非劣性结论。当前状态为
`ready_waiting_for_run_directories`。

非劣性协议、Stage-0 gate、完整八 pass 计划、同源 control readiness 及其
文件哈希现已写入候选 `candidate_manifest.json`，避免后续运行与归档时
丢失评估契约。

V4 composite dev 已明确归类为 exploratory trial，不属于 nonregressive
候选、也不是候选优化证据。该试水暴露的并发 status 写 crash、worker
COMPLETE 假象和 crashed record 有效性漏洞均已修正；Stage-0 新增
`all_game_states_clean` 硬门禁。教训归档见
`research/ARC3_TRIAL_DEV_LESSONS_20261025.md`。

同一源码中新增了 opt-in `merged` profile，并孵化独立候选：
`kaggle_kernels/candidate_duck_memory_composite_merged/`，kernel ID 为
`intoxicatinglips/arc3-nonregressive-memory-composite-merged`。它保留
safe 的全部数学门禁和 retry 策略，叠加 early fork、prediction gate、
deterministic epistemic tools 与 goal verifier；学习型 effect/click 和
recovery hints 仍关闭。merged notebook 为 `620,669` 字节，SHA-256 为
`1c7a01612955104e732004fab461f8e1c492250d95d5baa7c80d495bc1296a55`，
静态校验通过。merged vs v3 Stage-0 尚未 push 或运行，授权仍为 `false`。

## 2026-10-25 11:58 UTC Memory Stage-0 结果

memory-off v1 与 memory-on v6 均完成 10 局单 pass：

- control mean dev RHAE：`48.238`；
- memory-on mean dev RHAE：`44.716`；
- observed-ten delta：`-3.522`，W/L/T `2/4/4`；
- telemetry、记录有效性、level-1 coverage 和“单局最多退一层”检查通过。

正式 Stage-0 **未通过**：实际运行 10 局，预注册 panel 是 9 局
`stable_screen`。缺少 `cd82/dc22/ls20`，多出 `ar25/r11l/sc25/vc33`。
因此不得扩到 4 passes，也不得因一次负向结果选择 memory-off。

报告：
`arc-prize-2026-arc-agi-3/research/ARC3_MEMORY_ATTRIBUTION_OBSERVED10_DIAGNOSTIC.md`。

## 2026-10-25 11:41 UTC 下一个组合候选

已孵化一个 score-first deterministic composite：

`kaggle_kernels/candidate_duck_memory_composite_top3_phase_goal_epistemic_lean/`

组合内容包括 solved-level memory、all-history top3 prior、level-1
fork/retry、frontier evidence/playbook、prediction queue、deterministic
epistemic tools、phase-aware failure memory 和 goal-predicate verifier。

学习型 effect/click prior、recovery hints、action-step-mod-4 phase key 和
R100 均未启用。静态、组合 runtime 集成、base 与隔离 Kaggle 环境全量
`383/383` 测试通过。

该候选**尚未跑过任何本地完整评测 panel**：`public_full`、
`stable_screen`、`hard_tail`、`parametric_25` 和 `skyfall_generated`
均无 candidate run。只有 runner/panel preflight 通过，不等于本地筛选通过。
精确生产 serving 无法可靠部署于本地 32 GiB vGPU。

该候选尚无完整游戏或远端分数，confirmed delta 仍为 `0.00`。
首次 push 因 notebook 超过 Kaggle 1 MB 限制被拒；无损压缩后 version 1
因继承的固定 input mount 路径不存在而 setup 失败。version 2 加入
`/kaggle/input` 多路径与 unique-marker 解析，但 competition wheels 仍走旧
mount，于安装 `arc-agi` 时失败。version 3 同时解析
`arc_agi_3_wheels` 和 `environment_files`，notebook 为 `595,057` 字节，
已推送。仍无 remote score 或 competition submission。
候选卡：
`arc-prize-2026-arc-agi-3/research/ARC3_COMPOSITE_CANDIDATE_20261025.md`。

## 2026-10-25 10:47 UTC 最新实验组合

ARC-AGI-3 的本地准备已经收敛为一个统一的 staged portfolio：

| 优先级 | 问题 | 状态 |
|---:|---|---|
| 1 | solved-memory on/off 是否改善 30.23 同源 notebook | local ready，未运行 |
| 2 | P0 retry 后的 all-history top3 prior | local ready，未运行 |
| 3 | context-3 vs action-step-mod-4 phase key | local ready，未运行 |

三个实验均采用：

1. Stage 0：1 pass/arm，只检查 activation、telemetry、record validity、
   level-1 coverage 和灾难性退层；
2. Stage 0 通过后复用该 pass，再补到 4 passes/arm；
3. 最后运行 paired score/safety gate。

当前 memory off 与 on 已通过真实 installer behavior 验证：off 不 patch，
on 安装 solved-memory hooks。top3 off/on 与 mod-4/context-3 也都只差声明
的单变量。

统一入口：

- `/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_PORTFOLIO_20261025.md`
- `/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_DEV_PORTFOLIO_READINESS.json`

验证：基础与隔离 Kaggle Python 均为 `378/378`；portfolio、
memory-attribution、P0-top3、phase-mod4、phase-context 与 frontier validator
全部通过。

门禁：`remote_execution_authorized=false`，`submission_authorized=false`。
每次 Kaggle dev 运行或 competition submission 仍需用户明确批准。相对已评分
`30.23` 的确认增益仍为 `+0.00`。

## 2026-10-25 06:20 UTC continuation audit

The mechanism-complete artifact remains
`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic`
because no newly incubated alternative passed the complete-game local gate.
Newly tested fallbacks and rankers are documented as rejected:

- modality-routed fallback;
- honest unified control/click ranker;
- CNN and 2D-action-attention policies;
- exact and coarse click heatmaps;
- high-specificity tree effect veto;
- goal-aware component-click route model.

The most useful new transferable finding is click candidate coverage: only
17.58% of verified route clicks are exact non-border component centers, while
off-by-one clicks often reach the same route-next state. See
`arc-prize-2026-arc-agi-3/research/ARC3_CLICK_TOLERANCE_AND_CANDIDATE_GENERATION_20261025.md`.

Follow-up H27 expanded the click pool with border anchors and a 4px layout grid.
Unranked coverage reached `91.21%` within Manhattan distance 2, but the existing
effect-model top5 ranking reduced it to `19.23%`. The bottleneck is
goal-conditioned semantic region selection, not pointwise effect scoring.

H28 built an exact public-route state oracle: 5,494 unambiguous state hashes,
zero wrong actions on 985 development checkpoints, and only two ambiguous
hashes excluded. It is useful for local regression/replay, but the 25 official
public games are not hidden leaderboard games, so it is not a hidden-score
mechanism.

The cached public Form-D1 scheduler was then reproduced and simulated under
matched fresh-first semantics. It was neutral at 2 hours, lost `2.91` projected
levels at 6 hours, and gained only `0.083` at 9 hours, below the `+1.0` MDE.
The scheduler remains rejected.

No remote dev, kernel push, submission, polling loop, or parallel training was
performed. Full test suite passes `261/261` in both the base and isolated
Kaggle Python environments.

The final seven-plan mechanism coverage matrix is available at
`arc-prize-2026-arc-agi-3/research/ARC3_SEVEN_PLAN_COVERAGE_AUDIT.md`: 64
mechanisms, of which 24 are implemented, 11 are advisory-only, 15 are locally
rejected, 11 are explicitly deferred, and 3 require approved remote dev.

The latest complete local validation report is
`arc-prize-2026-arc-agi-3/research/ARC3_LOCAL_VALIDATION_20261025.md`.
All engineering gates pass: full/lean candidates, six factorial arms, sandbox
integrations, 261 tests in both Python environments, and the 25-game
parametric exact-engine smoke. This remains local technical evidence only;
confirmed delta versus `30.23` is still `0.00`.

The next-round prioritized improvement plan is
`arc-prize-2026-arc-agi-3/research/ARC3_NEXT_IMPROVEMENT_PLAN_20261025.md`.
It focuses on semantic click regions, information-gain probes,
phase-conditioned barriers/HUD masks, Bayesian online calibration, adaptive
fork/retry timing, context/tool budgets, and a guarded UNDO speculative branch.

Second-order review identified the scored memory-v3 block as the most
under-ablated base mechanism. Saved v3 prompts contain 10 unique memory blocks
with mean `4,617.2` characters and max `5,522`; the maximum is `2.77x` the lean
epistemic prompt. Reasoning excerpts account for `54.84%` of memory-component
characters, versus `22.75%` for action tails and `22.41%` for compact rules.
New directions now prioritize memory factorization,
failure-aware memory, goal-predicate synthesis, counterexample-guided model
repair, and verified macros. See
`arc-prize-2026-arc-agi-3/research/ARC3_SECOND_ORDER_IMPROVEMENT_IDEAS_20261025.md`.

### New risk-reduced ARC3 arm

Created and locally validated:
`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean`.

It keeps roles/goals/routing/candidate generation/supervisor/world-model
verification, but sets `ARC3_EPISTEMIC_EFFECT_MODEL=0` and
`ARC3_EPISTEMIC_CLICK_MODEL=0`. The learned priors remain embedded behind
explicit switches. This arm is the recommended next remote comparison because
the full arm's learned policies failed local complete-game gates, while the
deterministic mechanisms remain auditable.

It is `local_ready_unmeasured`; it has not replaced the historical `30.23`
scored reference and no directional score claim is made.

## 2026-10-25 最新 ARC3 Goal-First Epistemic 候选

当前机制覆盖最强、但仍未取得 remote score 的本地候选为
`candidate_duck_memory_fork_retry_frontier_epistemic`。它完整保留
frontier controller，并增加：

- 基于精确组件平移证据的 functional role table；
- 带 transition evidence 的竞争 goal hypotheses；
- K4 到 K-1 的 exact-to-coarse effect lookup；
- 确定性 control/click/global/HUD/no-op scene route；
- 受边界约束的 object-signature/action/effect 倒排检索；
- 只读的 2-5 个合法候选生成器；
- 不可自主停止/reset 的五相位 supervisor；
- 必须精确 replay 观测历史后才可用于规划的 world-model verifier。
- 基于 2,259 条官方公开环境真实一步反事实动作的 effect safety prior。
- 基于 4,269 条真实点击反事实的小型 click-target safety prior。

本地公开 pass-0 的 3,720 个动作审计中，层级回退覆盖 `71.29%` 查询，
下一效果准确率 `84.65%`、有效/无效判断准确率 `90.50%`；方向动作中有
`95.08%` 获得精确同形状平移证据。最长 475 动作 payload 上，所有新工具
单次耗时 `0.45-5.37s`，低于 30 秒 sandbox 限制。

对象关系 Logistic/ExtraTrees ranker 的 game-held-out top-1 仅
`15.22%/19.50%`，repeat-last 为 `59.96%`，已拒绝。自主 role-navigation
fallback 在 parametric 三 seed 上净少 `13` 层，虽在 Skyfall 上净多 `1`
层，跨面板不稳健，同样只保留为 advisory tool。

新生成的 `arc3_public_counterfactual_v1` 包含 646 个 checkpoint、2,259 条
真实控制标签和 0 个 probe 错误。Logistic effect model 的 game-grouped
AUC `0.7488`、balanced accuracy `0.6680`，均显著高于 action-only
baseline；但 highest-probability 和 random-plus-veto 作为独立策略仍分别
在 parametric 净少 `6` 和 `4` 层，因此只作为 immediate-effect safety
prior，不自动选动作。

`arc3_public_click_counterfactual_v1` 又包含 18 局、439 个 checkpoint 和
4,269 条真实点击，0 错误。64-tree ExtraTrees 的 game-grouped AUC
`0.6776`，同 checkpoint top-1 有效点击率 `34.85%`，随机为 `27.05%`；
但自动 click 策略在 parametric 上净少 `5` 层，因此也只作为
goal-agnostic target prior。

六臂 matched factorial 位于 `kaggle_kernels/epistemic_factorial/`：
`control`、`role_goal`、`routing_supervisor`、`effect_model`、`full`、
`deterministic_lean`。静态矩阵和隔离安装通过，均保持同一模型、serving、
memory、fork/retry、evidence、prediction queue 和 runtime guard。

主候选 notebook SHA-256：
`fb44fd6afeec795ad72452c9bb3ecce256f88d5e0be59e4dbc20da5445d96473`；
`full` 与 `deterministic_lean` 两臂 notebook SHA-256 分别为
`b5b38831a427cf6c89f510e411372c8335418934885d02df630be2bf3567f86f`
和 `f8f7657d6636f0c95b1af69d5a27439b7750d91843f1cbfcf73a140302e6fa12`。
epistemic module SHA-256：
`0b831049a5efd701f117b20f99893d2c5e9896799ae22ffe2fa154ae43d42b77`。
Effect model SHA-256：
`10d749cab9e82fafd27fc1720270d5c5ebb1e9da55c39f0532870acaab305040`。
Click model SHA-256：
`bd39ca3b6ec8867dfec2f13bdcc395bab22f00e44a5f5b70d6d533b2eb7d9ea9`。

当前没有 kernel push、remote dev 或提交，因此不能声称高于历史最佳 ARC3
`30.23`。完整记录见
[ARC3_GOAL_FIRST_EPISTEMIC_EXPERIMENT_20261025.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_GOAL_FIRST_EPISTEMIC_EXPERIMENT_20261025.md)。

## 2026-10-25 ARC3 Frontier v1 本地候选

前序最强本地候选为
`candidate_duck_memory_fork_retry_frontier`，基线为未测量的
`candidate_duck_memory_fork_retry_stack`，再叠加：

- 无损逐局 transition/frame 账本与稳定 `T000001` 证据 ID；
- `history_search`、`inspect_frame`、`read_pixels`、
  `state_action_lookup`、`scene_profile`、`frontier_graph` 六类沙箱内
  检索/读取/前沿图能力；
- 只接受真实 transition ID 的持久化 evidence-linked playbook；
- level 变更或新 RESET 会把 level-specific 事实降级为反例/归档，generic
  game 事实保留；
- 单动作可探索、多动作必须逐步带预测的 action queue；首个 mismatch、
  HUD-only、关卡切换或终态即截断，正确预测的 no-op 默认保留一次恢复机会；
- 可覆盖一次的 no-op/HUD 同动作 latch、exact-state no-op guard、
  per-snippet repeat-state guard；
- 1,800 秒或连续两个无动作分析回合触发的首动作兜底，以及可审计状态产物。

本地结果：

- 全量 `232/232` 测试通过；
- 同一套测试在独立 `kaggle` 环境、Python `3.12.15`、NumPy `2.2.6`
  下也全部通过；
- candidate/factorial validator 现在会实际编译模块与 activation cell，
  Python 3.10 与 3.12 均通过；
- 静态 readiness 全部通过；
- 集成自测确认账本、playbook、证据校验、动作队列、首动作兜底和原分析结果
  保留均正常，并验证 playbook 可跨上下文驱逐、连续两个无动作回合可兜底；
- observed-state frontier graph 在最长公开 p0 轨迹上处理 475 个动作、240 个
  状态节点和 474 条边，多次运行端到端耗时 `0.87–0.99s`（含沙箱启动与
  8.0 MB payload）；
- frontier graph 作为自主 fallback 在 exact parametric 三 seed、75 个配对
  样本上净少完成 4 层，score 胜负平 `12/48/15`，因此只保留为模型主动检索
  工具，不自动接管动作；
- Skyfall 独立面板三 seed、33 个配对样本同样净少 4 层，score 胜负平
  `3/25/5`；
- “有效则延续、no-op 则轮换”的 stable fallback 在两个面板也都净少 7 层，
  同样不启用；
- 公开 25 局 pass-0 的 3,720 个动作审计显示，no-op/HUD 后重复同动作的下一步
  仍无效率为 `85.4%`，换动作仍无效率为 `45.1%`；
- `state_action_lookup` 已改为同时返回 interior 支持与 `% 8` 动作相位支持；
  相位键的效果一致性为 `89.59%`，高于无相位 `86.08%`，但仍只作为置信证据；
- 严格 any barrier 会触及 193 个批次、首个无产出动作后的 1,085 个动作，
  其中 1 个批次后续完成关卡，因此不作为默认；HUD-only barrier 只留下
  688 个后续动作且未观察到后续关卡完成损失；
- 小型 2D-attention 控制残差在 5 折按游戏分组验证中 top-1 仅 `49.62%`，
  低于 repeat-last `57.41%`，已拒绝；
- logistic completion hazard 的 AUC `0.703`，低于 level/action-count 基线
  `0.795`，已拒绝。

notebook SHA-256：
`1eed91a6ac87f537559c5974f10443283f57aa1ac13ed5227ef8cc83dcf24baf`。
当前仍未 remote dev、未提交，不能声称高于 `30.23`。完整记录见
[ARC3_FRONTIER_CONTROLLER_EXPERIMENT_20261025.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_FRONTIER_CONTROLLER_EXPERIMENT_20261025.md)。

已另外生成 matched factorial：
`kaggle_kernels/frontier_factorial/{control,evidence,guards,full}`。四个臂
均通过静态矩阵与隔离安装验证，队列默认 policy 为 `hud_only`；当前仍未推送
任何 Kaggle kernel。

## 2026-10-25 目标口径修订

ARC3 下一阶段明确以提升 hidden RHAE 为第一目标，当前 serving 速度已经满足
要求，只作为不得回退的工程护栏。候选是否推进不再由延迟、token 数或
canonical action/state match 单独决定，而必须由配对局上的完成层数和 RHAE
决定。完整决策与实验顺序见
[ARC3_SCORE_FIRST_PLAN_20261025.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_SCORE_FIRST_PLAN_20261025.md)。

已孵化本地候选 `candidate_duck_memory_early_fork`：

- level 1 第 8 个动作后最多一次早期目标分叉；
- probe 为 no-op 或 HUD-only 时最多一次反驳重试；
- 保留 H14 的上下文、周期、停滞与 action-effect 算子；
- 每关总 probe 仍不超过 2 个；
- 198/198 测试与 86/86 静态检查通过；
- 当前没有 remote dev 或提交，因此不能声称相对 `30.23` 的具体涨分。

候选卡见
[H15_EARLY_GOAL_FORK.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H15_EARLY_GOAL_FORK.md)，
审计见
[ARC3_EARLY_FORK_OPERATOR_AUDIT.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EARLY_FORK_OPERATOR_AUDIT.md)。

混合 control/click operator stack 已因严格执行审计未过门禁而拒绝：
matched v1/v2 any-state 为 `293 -> 302`（`+1.67` 点），rank-1 为
`243 -> 247`，game-cluster bootstrap 下界均小于零。该分支的候选覆盖看似
很大，但没有转化为稳健的 canonical-state 命中。复盘见
[ARC3_OPERATOR_STACK_REJECTION_20261025.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_OPERATOR_STACK_REJECTION_20261025.md)。

level-1 priority floor 已由 exact base-priority 扫描否决：floor `250-5000`
在 2 小时只启动 `95-97/110` 局，9 小时 completion proxy 与 base 持平。
因此 `candidate_duck_memory_early_fork_scheduler` 不再作为候选。

当前保留的未污染算子分支是 `candidate_duck_memory_early_fork`：

- early-fork 路由 rank-1 在 offset 4/8 分别从 `25.0%/20.9%` 升到
  `32.0%/37.9%`；
- 196/196 测试和 86/86 静态检查通过；
- 尚无 remote dev，不能声称比 `30.23` 高多少。

实验卡见
[H15_EARLY_GOAL_FORK.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H15_EARLY_GOAL_FORK.md)；
校正后的 offset 扫描见
[ARC3_EARLY_FORK_OFFSET_SUMMARY.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EARLY_FORK_OFFSET_SUMMARY.md)。

新增 `candidate_duck_memory_level1_retry`，目标是直接提升 level-1 完成覆盖：

- level 1 用满 `140` 个动作仍未完成时，强制且只执行一次 `RESET`；
- 每局最多一次 retry，失败假设作为反例保留；
- Tufa 25×20 独立尝试代理：预期 level-1 覆盖 `12.40 -> 15.35`，
  `+2.955` 局（`+23.8%`），game-bootstrap 下界 `+0.085`；
- 计入 RESET 和第二尝试动作成本后，level-1 score proxy
  `35.442 -> 35.834`，`20` 局改善、`0` 局退化、`5` 局持平；
- 这是独立 pass 代理，不等同于同上下文 RESET 的真实收益；
- 198/198 测试和 95/95 静态检查通过；
- 原生引擎中最多执行 100 个 level-1 路线动作后，`25/25` 局显式 RESET
  精确恢复初始帧并保持同一关；
- 尚未 remote dev 或提交。

实验卡见
[H18_LEVEL1_RETRY.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H18_LEVEL1_RETRY.md)。

已构建 2×2 factorial 的 stack 候选
`candidate_duck_memory_fork_retry_stack`：

- action-8 early goal fork；
- action-140 one-shot RESET retry；
- 修复了普通 probe 预算导致 retry 被早先 checkpoint 屏蔽的交互 bug；
- 198/198 测试与 99/99 静态检查通过；
- 本地机制的代理证据互补，但没有组合后的真实模型分数；
- 未 remote dev，未提交。

实验卡见
[H19_FORK_RETRY_STACK.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/H19_FORK_RETRY_STACK.md)。

训练前置数据已生成并审计：

- `datasets/arc3_goal_preference_v1/`；
- 5,996 条记录，17 train games / 8 validation games；
- 5,477 条成功路线偏好对，519 条真实 Tufa no-op 硬负例；
- 零 game leakage、零重复键、零 chosen/rejected 相同、零畸形棋盘；
- CPU pairwise control ranker 验证准确率仅 `60.9%`，低于重复上一控制的
  `70.6%` 基线，已拒绝；
- 尚未启动任何训练。

审计见
[ARC3_PREFERENCE_DATASET_AUDIT.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_PREFERENCE_DATASET_AUDIT.md)。
机器可读的候选取舍见
[CANDIDATE_PROMOTION_DECISIONS.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/CANDIDATE_PROMOTION_DECISIONS.json)。

两场正式提交均已完成评分：

- ARC2 ref `57568963`：public score `29.03`，公开榜 `1667/3269`；
- ARC3 ref `57567132`：public score `30.23`，公开榜 `650/4770`。

比赛提交硬约束：ARC-AGI-2 和 ARC-AGI-3 每天各只有一次 competition
submission。任何未被明确批准的尝试都可能浪费当天唯一机会；本地门禁未全部
通过时不得提交，失败请求也不得盲目重试。

## 2026-10-24 正式评分结果

- ARC2 的 `29.03` 正好处于公开榜中位数；top 10% 截止为 `31.81`，
  当前还差 `2.78`。本地完整 A+B 回放为 `26.944%`，线上高 `2.086`
  点，但本地与 hidden public test 不同分布，不能把差值当作确认增益。
- ARC2 的起始 `33.89` notebook 已经明显落后：同一 `mikelou1` 账号当前
  公开榜为 `69.72`，总榜最高为 `88.06`。下一候选应更换当前强基线，
  而不是继续微调旧 selector。
- ARC3 memory-only 的 `30.23` 相比上一版 D-prime `25.78` 提升 `4.45`。
  公开榜 top 10% 截止为 `30.89`，当前差 `0.66`；top 5% 截止为
  `32.21`，当前差 `1.98`。
- 已建立下一 ARC3 候选
  `candidate_duck_memory_hypothesis_probe`：在 memory-v3 上只增加
  context-drain、50-action no-progress 和持续周期触发的双假设复查，由控制器
  保存并续存目标/备选/预期观察，并在检查点自动注入连通对象、变化分类、
  HUD-only 边界检测、对象平移和近期循环等确定性棋盘证据；border-only/
  循环时会阻止一次完全相同的上一动作，但允许模型再次坚持覆盖；该回合只执行
  一个判别动作。action-effect 算子编译最近 32 个动作的控制/点击效果；无
  cycle、HUD-only 或 noop 时优先延续最后一个稳定 control，风险状态才回退到
  `mixed → changes → inferred → untried`。周期触发要求同周期连续确认
  4 次，最低 8 个本关动作。候选目标始终是完成层数，不是 serving 提速。
  公开 Tufa
  25×20 审计中 50 动作阈值共触发 `515`
  次，其中 `436`（`84.7%`）位于最终未通关关卡；本机完整测试
  `163/163` 通过，静态 readiness 通过。尚未进行 remote dev 或提交。
- 持续周期审计在该公开集上触发 `13/25` 个最终未完成关卡（`24` 次），
  仅触发 `5/17` 个完成关卡（`8` 次），最早触发动作位置为 `8`；这给失败尾部
  提供了早于 50 动作阈值的补充分支。当前 10 局 memory dev 中该严格规则
  只命中 `2/47` 个完成关卡和 `0/9` 个未完成关卡，因此跨模型收益仍未建立。
- 新证据算子在现有 13 次真实 context drain 上回放：基础棋盘证据平均
  `936.5` 字符、最大 `1094`；动作效果表平均 `186.7`、最大 `253`；合并
  证据平均 `1061.8`、最大 `1251`，不超过 `1600` 字符预算。共编译 `403`
  个转移，`7` 个 checkpoint 获得键盘控制效果、`9` 个获得点击结果、`4`
  个发现状态依赖的混合控制、`7` 个产生排序后的判别控制候选。在这 7 个
  控制型 checkpoint 上，排序第一的建议与轨迹实际下一动作有 `3` 次相同、
  `4` 次不同。逆对称算子还在 `2/7` 个控制型 checkpoint 中补出了 `3` 个
  本窗口未见的方向动作，例如由 `DOWN d=[3,0]` 推断 `UP d=[-3,0]`。
  用后续完整历史验证时，这 3 个推断共获得 `19` 次实际执行；其中 `2/3`
  至少出现一次与预测相反的位移，另 1 个推断未命中，因此候选只把它标成
  待验证假设，不直接执行。
  在 11 个可执行 Skyfall 游戏上又做了真实引擎反事实重放：`65` 个
  checkpoint、`95` 个最终暴露候选、零执行错误；控制优先并把候选限制为
  最多 2 个控制或 1 个纯点击后，棋盘改变率为 `89.47%`。更严格的
  canonical-state 目标是 `42/95 = 44.21%`，rank-1 为 `39/65 = 60.00%`；
  这比上一版 `36/95` 和 rank-1 `25/65` 更高。控制 rank-1/rank-2
  棋盘改变率为 `90.4%` / `86.7%`，纯点击 rank-1 为 `92.3%`。
  另用 CC-BY-4.0 的 25/25 世界纪录路径建立独立排序审计：24 局、623 个
  checkpoint，`m0r0` 因反事实动作超时被明确排除。无条件 alternate-probe
  rank-1 canonical-state 命中为 `24.6%`；条件化稳定延续为 `39.8%`，
  配对 game-cluster bootstrap 下界 `+8.8` 个百分点，`13` 局改善、
  `11` 局持平、`0` 局退化。该数据只有成功路径，不能验证 risky-state
  fallback，也不能作为 hidden score 证据。
- 点击算子也做了独立 native-engine 反事实：6 个点击密集游戏、701 个
  “下一动作已确认是 MOUSE”的窗口。旧最大对象中心命中 canonical
  future-state 为 `0/701`；HUD 过滤后的全组件 fallback 为 `210/701`；连续
  同形邻近目标延续后为 `218/701`，精确动作匹配 `86`、零执行错误。
  相对旧算子提升 `21.0` 个百分点，游戏 cluster bootstrap 下界
  `+6.1` 个百分点，`6` 局改善、`0` 局退化。点击 telemetry 会记录提出、
  实际执行、有效和 noop 次数。
- 混合 control/click 扩展在 12 局、1,298 个连续点击窗口上验证：当前
  control-first fallback 命中 `237/1298`；状态安全、当前无 `INTERACT`
  时允许 repeat-click 或“唯一同色同形后继”优先，可提升到 `315/1298`，
  精确下一动作 `154`，2 局改善、10 局持平、0 局相对当前退化。无条件的
  last-click-first 曾使 Skyfall canonical-state 从 `42/95` 降到
  `37/95`，因此被拒绝；最终守卫规则使 Skyfall 提升到 `48/95`，
  rank-1 为 `45/65`。
  `bp35` 因本地反事实审计超过 600 秒被明确排除；但无需动作反事实的重放显示
  其 152 次点击中 repeat 候选与 unique successor 均为 0，因此最终守卫规则
  在该局不会触发。
- 19 特征 listwise 点击排序器在 leave-one-game-out 下仅 `15.4%` top-1，
  低于 production fallback 的 `32.0%`，已拒绝且未嵌入候选。
  三次等步长点击外推只新增 1 个 noop 并降低有效率，已经删除。
  同时识别
  `2` 次 HUD-only、`3` 次循环和 `19` 个匹配对象平移。公开 p0 轨迹中，
  未完成关卡 no-op 率为 `15.6%`，完成关卡为 `6.2%`；未完成关卡 `9/25`
  存在周期尾部，完成关卡为 `0/17`。
- 该候选的精确 notebook SHA-256 为
  `8af63da75920b878da991fc69deb49e752f0812ff088343f81279212f7d918ab`；
  触发审计见
  `arc-prize-2026-arc-agi-3/research/ARC3_HYPOTHESIS_PROBE_TRIGGER_AUDIT.md`，
  算子回放见
  `arc-prize-2026-arc-agi-3/research/ARC3_STATE_EVIDENCE_AUDIT_20261024.md`，
  成功路径排序审计见
  `arc-prize-2026-arc-agi-3/research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md`，
  点击算子审计见
  `arc-prize-2026-arc-agi-3/research/ARC3_CLICK_OPERATOR_AUDIT.md`，
  混合模态审计见
  `arc-prize-2026-arc-agi-3/research/ARC3_CLICK_OPERATOR_MIXED_AUDIT.md`，
  学习排序器负结果见
  `arc-prize-2026-arc-agi-3/research/ARC3_CLICK_RANKER_AUDIT.md`，
  实验卡与预注册门禁见
  `arc-prize-2026-arc-agi-3/research/experiments/H14_HYPOTHESIS_PROBE.md`。
- ARC3 结果位于 `lalalia9` 同代码观测 `26.70–31.46` 区间内，且高于该
  小样本均值 `29.46`。但当前提交同时移除了 D-prime、加入 memory 并改变
  launcher，不能把 `+4.45` 全部归因给 memory。
- ARC3 dev 的 10 局均值 `49.28` 不是 hidden 估计；正式分比 dev 低
  `19.05`，仅说明 dev 用于集成检查更为合适。
- 提交复盘：
  `arc-prize-2026-arc-agi-2/research/SUBMISSION_57568963_ANALYSIS.md`、
  `arc-prize-2026-arc-agi-3/research/SUBMISSION_57567132_ANALYSIS.md`。

## 2026-10-23 历史覆盖状态

UTC `2026-10-23T19:27:00Z`

- ARC2 完整本地评测已经结束：A `120/120`、B tail `100/100`、零 timeout；
  A+B 默认选择回放 `26.944%`，selected coverage `164/172`。
- ARC2 私有 v1 dev 已被拒绝：32 分钟预算先于模型启动耗尽，训练 `0` 题、
  adaptive candidate `0` 个，最终全是 fallback，本地回放 `0%`。
- ARC2 v2 已修复 4 小时 dev 预算、working 输出目录和 fail-closed 候选门禁，
  实际训练了 4/4 题并生成 5 个 selected outputs，但终态 `ERROR`：新增
  dev guard 在父进程读取 `ARC_COMMIT_TASKS` 时得到 `KeyError`，发生在
  inference 完成之后。
- ARC2 已从失败运行下载全部候选并在本地回放：4 个已知正确输出全部复现，
  selected `5`、fallback `167`、`3.0` task units（`2.5%`）。说明候选、
  TTT 和 selector 正常，失败只是笔记本环境变量传播 bug。
- ARC2 notebook 已修复并通过 `25/25` 测试与静态 readiness，SHA 为
  `d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`；
  用户已批准新一轮 dev，v3 于 `2026-10-23T17:15:16Z` 推送，当前
  已 `COMPLETE`。
- ARC2 v3 dev 全部审计通过：4/4 题训练、5 selected、167 fallback、
  120/172 结构合法、零运行错误；四个已知正确输出全部复现，本地回放
  `3.0` task units（`2.5%`）。审计见 `research/ARC2_DEV_V3_AUDIT.json`。
- 用户已明确批准提交。ARC2 submission ref `57568963` 已创建，当前
  `COMPLETE`，public score `29.03`。
- ARC3 memory-only v3 已完成完整 dev：10/10 游戏存在真实动作，memory
  `installed=true`，47 次 record、48 次 ask、13 次 context-trim pin，
  日志无 fatal/traceback/CUDA/OOM，且未发起比赛提交。
- ARC3 的结论仅限 integration 链路成立；尚未做 matched base/memory control，
  不能据此声称涨分。
- 用户随后明确批准提交 ARC3 v3。Kaggle submission ref `57567132` 已创建，
  当前状态 `COMPLETE`，public score `30.23`。
- 已完成下一机制候选 `candidate_duck_memory_predgate`：在 memory 候选上
  只增加 mandatory prediction-gated action。缺少/格式错误预测消耗 0 个
  action，batch 在首个 mismatch 截断；本地 `105/105` 测试与静态 readiness
  通过。当前尚未推送 remote dev，也未提交。
- 已冻结独立的视觉上采样分支 `candidate_duck_memory_up4`：相对 memory
  baseline 只把 `MULTIMODAL_UPSCALE` 从 10 改为可切换的 4。v3 dev 中图像
  token 占 prompt `13.47%`；已预注册 stable-screen 4-pass A/B，尚未运行或
  提交。
- 公开 notebook 多轮审计后，下一实验优先级调整为：先验证 visual upscale
  4，再验证 prediction gate。前者只有一个运行时变量和直接 token 诊断；
  后者潜在收益更高，但模型格式遵循和额外工具干扰风险更大。
- 已完成 `lordhansolo` v293 的源 dataset 审计。当前快照为 Apache-2.0，
  已按 notebook 时间与 metadata source ID 定位到 dataset v297，source
  commit 为 `d660724`（14 并发、每局 3,900 秒）；它独立使用 upscale 4，
  并以 127,488 token analyzer window / 81,536 token trim target 运行。
  后续 dataset v305 / commit `ca1bd02` 才加入
  `Let the agent act without full certainty` 和 sandbox 传输优化，不能回填给
  `23.84`。记录见
  `arc-prize-2026-arc-agi-3/research/LORDHANSOLO_TAAF_SOURCE_AUDIT_20261024.md`。
- 已完成 `prvsiyan` v17（public `30.65`）的 exact source 审计：其 harness
  patch hash `07fd859e...ddf7f4f` 与 Franzen v1 和当前候选完全相同；MIT
  TAAF bundle 73/73 文件大小与 SHA 全部匹配。当前候选已经有 Action7/UNDO、
  priority scheduler、animation/diff image、stale/no-op guards 和 persistent
  functions，不应再把这些当作新增改进。
- 15 个归档 notebook 共享同一 patch；14 个 selected numeric scores 为
  `29.08–34.30`、mean `31.961`、population SD `1.530`。这是 selected-best
  样本且有选择偏差，但足以确认 base identity。记录见
  `arc-prize-2026-arc-agi-3/research/PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md`。
- 已重新核对官方 rules：外部数据和模型原则上允许，但须公开、同等可获取且成本
  合理；winner 要求 CC-BY 4.0 和开源系统/模型/权重，并对 license 不兼容的
  pretrained model 给出有限豁免。当前 `dfranzen/pennyroyal-v253` 在 Kaggle
  标记为 Unknown，Qwen 权重不是 Apache-2.0，因此现有候选可用于继续拿分实验，
  但在选 Final Submission 前必须解决或明确接受许可风险；记录见
  `arc-prize-2026-arc-agi-3/research/ARC3_RULES_AND_LICENSE_AUDIT_20261024.md`。
- Sujan v9（31.93）的代码拆解确认其中两项“升级”不可直接迁移：episodic
  memory 在 `ARC3_MEMORY_SECTIONS=off` 下读取错误的 title-case 键，实际退化为
  常量；watchdog 统计 prompt 构造次数，而非环境 action。保留研究的只能是
  level-1 priority floor。记录见
  `arc-prize-2026-arc-agi-3/research/SUJAN_V9_MECHANISM_AUDIT_20261024.md`。
- 该源包改变了 prediction-gate 的优先级：它鼓励预测和事后核对，但明确允许
  “不必完全确定即可行动”。因此 mandatory prediction gate 只保留为 ablation；
  更低风险后续是 soft prediction ledger + 首个已声明预测不符时截断。
- Skyfall 生成器已转成 `skyfall_generated` 本地 panel：11 局、85 关、
  2,266 canonical actions、3,111 帧全部逐帧复现，55/55 seed 启动确定，
  Arcade smoke 覆盖 11/11 局。package 只有成功轨迹且探索标签全空，因此只作
  OOD/工具压力测试，`training_allowed=false`。记录见
  `arc-prize-2026-arc-agi-3/research/SKYFALL_GENERATOR_AUDIT_20261024.md`。

本节覆盖下文较早的 ARC2 长跑状态和 ARC3 D-prime 历史快照；保留后文作为
实验演进记录。

## ARC-AGI-2

候选目录：

`arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_nvarc_adaptive/`

基线：

- 可复现的 33.89% NVARC lineage
- 原始候选数据：seed0 和 seed1 archives
- 120 个公开 evaluation tasks，172 个 test outputs

本地评测：

- seed0 top-2: `28.47%`
- seed1 top-2: `26.53%`
- rank-fusion gated selector（仅重排最低置信的 40%）：`30.56%`
- 相对上一版 strongest-pass selector：`+0.42` 点，三个输出新增命中、零丢失；
  五折任务 delta 为 `[+0.83, 0, 0, +1.25, 0]`
- 十输出本地匹配回放仍为 `5.0` task units；未比较跨 pass 的原始 kgmon
- 已加入固定 task folds、按任务汇总、oracle coverage 和逐策略报告
- 通用网格结构 reranker 的 5 折 OOF 最好仅 `29.72%`，低于当前选择器且
  有输出丢失，已拒绝；负结果见 `research/GRID_RERANKER_AUDIT.md`
- rank-fusion 的 q 敏感性在 `q=0.40–0.70` 形成无输出损失的 `30.56%` 平台；
  但按训练折重新选 q 的嵌套 OOF 为 `28.89%`，因此不把 `+2.08` 点当作无偏
  期望；见 `research/RANK_FUSION_SENSITIVITY.json`
- 用当前 local Pass A 叠加公开 seed1 作为伪第二 pass 的诊断回放为
  `26.944%`，相对完整 A pass `26.111%` 增加 2 个 output、无丢失；仅支持
  selector 方向，
  不代表真实本地 B pass 已确认，见 `research/LOCAL_SEED1_OVERLAY_AUDIT.json`
- 缺失 output 现在走显式、确定性、形状感知 fallback，并在本地报告中计数；
  不会把隐式 `[[0]]` 当作模型答案。完整 schema 与两个 attempt 在写出前断言
- 用 240 个 hidden test task 做了 fallback-only schema smoke：259 个 output 均
  有两个合法 attempt，见 `research/HIDDEN_SCHEMA_SMOKE.json`
- 已加入 [evaluate_full_local_candidate.py](/root/autodl-tmp/arc-prize-2026-arc-agi-2/src/evaluate_full_local_candidate.py)、
  [audit_run_provenance.py](/root/autodl-tmp/arc-prize-2026-arc-agi-2/src/audit_run_provenance.py)
  和 [smoke_hidden_submission_schema.py](/root/autodl-tmp/arc-prize-2026-arc-agi-2/src/smoke_hidden_submission_schema.py)，
  用于最终分数、配对 bootstrap、运行时间窗口 provenance 与 hidden schema 检查

当前 readiness：

- [CANDIDATE_READINESS.json](/root/autodl-tmp/arc-prize-2026-arc-agi-2/research/CANDIDATE_READINESS.json)
- 私有 kernel、离线、GPU、正确比赛、rank-fusion selector、120-task audit、
  fixed folds、零审计丢失、无凭据泄漏：全部通过
- 当前 candidate notebook SHA-256：
  `8ae5d70f75bbd86ef8144e22fee9880f15dd1d389bd10242b1d5df61a6eaaf80`
- 21 个本地单元测试通过

尚未完成：

- 本地完整 120 题串行 TTT 仍在运行；完成后必须重新用真实两 pass 输出验证
  rank-fusion selector
- 增量审计器优先读取本次运行专用日志，并保留“成功完成但零候选”的任务；
  当前 A pass 已完成 `120/120` 题、`172` 个输出，`42/172` top-2 命中、
  `54/172` oracle 覆盖，贡献 `26.111%`；A-only 完整 submission 已生成本地
  artifact（12 个显式 fallback），见
  [FULL_EVAL_PROGRESS.json](/root/autodl-tmp/arc-prize-2026-arc-agi-2/research/FULL_EVAL_PROGRESS.json)。
  随后正在运行 A+B tail；当前不确定性门禁筛出 `100` 个 B 候选任务。按
  L4 基线估算约 `20.2 GPU-hours`，本机首题的实际/估算比约 `1/3`，乐观
  `7–10h`、保守 `12–20h`；scheduler 会在剩余预算不足时跳过尾部任务。
  A-only 不是最终分数

最新只读快照（UTC `2026-10-22T17:34:13Z`）：

- B 已完成 `93/100`，当前正在 `b6f77b65`，剩 `7` 个；
- 无 timeout，主进程和 worker 均存活；
- 最近 10–20 个 B 任务均值约 `413–435s`，预计剩余约 `0.8–0.9h`；
- 当前 A+B：`q=0.4` 为 `26.944%`，`q=0.55–1.0` 为 `27.361%`；
- 相对 A-only 新增 `36a08778_1`、`8e5c0c38_1`，零丢失；
- q 目前只是敏感性平台，最终阈值仍需嵌套 OOF 与完整 B pass 审计。

## ARC-AGI-3

候选目录：

`arc-prize-2026-arc-agi-3/kaggle_kernels/candidate_duck_dprime/`

规则口径（2026-10-22）：Kaggle Code Requirements 页面把 CPU/GPU Notebook
commit 限制为 **9 小时**；但用户已澄清，**线上 scoring run 不受 Kaggle
平台的 notebook 限制**，不能把这 9 小时当作 host scoring 的总上限。Rules
页明确每天最多 1 次 competition submission、最终最多选 2 个 Final
Submissions。候选的每局 solver `532` 分钟是候选侧预算。

最近运行：

- 私有 dev kernel v7：`KernelWorkerStatus.COMPLETE`
- 15 局、1 pass、10 分钟/局、短预算 RHAE `7.008`
- 19 层、795 actions、630,794 full completion tokens、0 个完整游戏胜出

本地评测：

- v7 逐局 RHAE、coverage、request tokens、events、context usage 已复算
- 已生成 [V7_LOCAL_EVAL.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/V7_LOCAL_EVAL.json)
- 已加入事件级 scheduler 模拟器
  [arc3_scheduler_sim.py](/root/autodl-tmp/arc-prize-2026-arc-agi-3/src/arc3_scheduler_sim.py)
  和 [SCHEDULER_SIM_V7.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/SCHEDULER_SIM_V7.json)
- 模拟复现了 v7 的 600 秒现象：15 局不能全部获得槽位；1200～1800 秒
  才让全部开局并产生多次 trim。D-prime 在保守的当前关卡完成概率代理上
  只与 FIFO 基本持平，因此尚不能宣称 scheduler 涨分

v7 暴露并已修复的候选问题：

- 重复 `setup_env` 键曾把 batch limiter 和 re-grounding 覆盖为 `1`
- 已规范为单一 guard block，最终值为 `0/0/0`
- v7 中 outer concurrency 与 internal gate 都是 10，未真正测试 D-prime
  context-trim handover
- 当前 dev 配置改为 `DEV_CONCURRENCY = len(DEV_GAMES)`，内部 active gate
  保持 10
- dev 每局预算已从 600 秒提高到 1200 秒；E3 模拟显示 600 秒无法让最后
  5 局开始，1200 秒可让 15 局全部进入并产生 12～13 次 context trim

当前 readiness：

- [ARC3_CANDIDATE_READINESS.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CANDIDATE_READINESS.json)
- 私有 kernel、离线、RTX PRO 6000、正确比赛、唯一 env keys、guards关闭、
  priority patch、无提交调用、无凭据泄漏：全部通过
- 36 个本地单元测试通过

尚未完成：

- v8 已有真实 scheduler dev：15 局全部产生产物，均值 RHAE `8.342`、
  20 层、834 actions、25 次 gate handover，并观测到 context trim
- v9 已定向复核 v8 的唯一异常局 `g50t`：1800 秒内完成 1 关、191 个环境
  actions、RHAE `1.8629`，证明 v8 的零动作是 1200 秒边界问题
- 后续只读核对确认正式 submission 已存在：ref `57514138`，状态
  `COMPLETE`，public score `25.78`；逐项证据与归因见
  [SUBMISSION_57514138_ANALYSIS.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/SUBMISSION_57514138_ANALYSIS.md)
- 高分公开区审计已归档到
  [PUBLIC_HIGH_SCORE_RESEARCH_20261023.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/PUBLIC_HIGH_SCORE_RESEARCH_20261023.md)；
  教训和下一轮门禁见
  [LESSONS_LEARNED_20261023.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/LESSONS_LEARNED_20261023.md)
- 近期公开版本补充审计见
  [PUBLIC_RECENT_RESEARCH_20261023.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/PUBLIC_RECENT_RESEARCH_20261023.md)：
  `dennis6886` v2 与候选共享同一 D-prime priority cell，得分 `32.59`；
  `yukailiu` v25 共享同一 priority cell，得分 `30.80`。因此不能把
  `25.78` 唯一归因于 D-prime 公式失败。

## 外部动作门禁

以下动作仍需门禁或外部状态恢复：

- ARC2 Kaggle dev push/run
- ARC2 和 ARC3 的本轮 competition submission 均已完成评分；任何新候选提交
  仍需单独明确同意，不得为采样方差盲目重提。

当前结论：ARC2 `29.03` 已证明链路有效，但仅位于公开榜中位数，基础方案
已过时；ARC3 `30.23` 是有效的 memory-family 结果，并显著优于上一版
`25.78`，但仍在 top 10% 之外，且 memory 的因果贡献尚未隔离。

ARC3 高分审计后的更准确结论：公开最高 `34.30` 来自 Franzen 的基础调度
版本；同一 harness/基础代码的公开副本还出现 `32.60`、`31.73`，而相同
D-prime 实现对公开副本达到 `32.61`、`33.55`、`32.59`、`30.80`。因此
`25.78` 不能归因成单一代码 bug。后续 exact-source 审计已经确认候选使用
Franzen 的同一 patch，因此剩余解释是 **高方差单次 run、hidden transfer 与
scheduler 分配差异**；hidden 逐局分配日志缺失，仍不能排除 fresh-first
移除后的游戏饥饿。下一候选必须同时冻结 exact base 和 exact D-prime 两个
control，再单项测试 memory、priority floor 或 watchdog。当前最干净的 memory-only
公开版本为 `lalalia9` v1，得分 `31.46`；v2 的 11 个 code cells 与 v1
完全相同，权威终值为 `26.70`。旧快照里的 `0.00` 已过时，因此它是同代码
波动证据，仍不能确认 memory 收益。

2026-10-23 的前沿策略复核进一步确认：public-25 已接近饱和，同代码重跑和正式
运行链路差异足以造成大幅波动；下一阶段不再优先调 D-prime 常数，而是先做
prediction-gated action、无损视觉历史与主动 inspection、分层可反驳 memory，
再用新的 parametric-25 做 transfer validation。完整分析和实验门禁见
[FRONTIER_STRATEGY_20261023.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/FRONTIER_STRATEGY_20261023.md)。
目前没有新增 dev 或 submission 授权。

本地实验平台已升级到 `src/arc3_lab/`：已有固定 panel、严格预测门控、视觉证据
查询、分层 memory、goal hypothesis、重复 pass 管理和 game-cluster bootstrap。
固定 seed `10000` 的 parametric-25 环境已完成 25 局加载与 scorecard smoke。
平台尚未注入正式 TAAF notebook；下一步是适配线上 harness 后再做最小 dev。
使用说明见
[ARC3_EXPERIMENT_PLATFORM.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_EXPERIMENT_PLATFORM.md)。

ARC2 的待审批 dev 请求草案见
[DEV_REQUEST_ARC2.md](/root/autodl-tmp/arc-prize-2026-arc-agi-2/research/DEV_REQUEST_ARC2.md)。

## Dev 状态

1. ARC2：push/run 私有 `intoxicatinglips/arc2-nvarc-adaptive-candidate`，
   使用其非 competition-rerun 的短集成路径，不创建 competition submission。
   该 dev 尚未申请或执行，必须先完成本地完整 120 题评测。
2. ARC3：v8 全量 dev、v9 定向重验和 memory-v3 正式评分均已完成；
   memory-v3 取得 `30.23`，后续不再盲目重提同一候选。

ARC3 的冻结配置、哈希、通过/失败条件和批准口令见
[DEV_REQUEST_v8.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_REQUEST_v8.md)。
用户已批准并推送私有 kernel v8；运行记录见
[DEV_RUN_v8.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_RUN_v8.md)。
本次运行已完成：均值 RHAE `8.342`、20 层、834 actions；检测到 6 局 context
trim（汇总 `context_trim_observed=true`）和 25 次 gate handover。但 `g50t`
在时间片内没有产生第一个环境动作，违反预注册的全员至少一动作门禁，因此
没有使用 v8 提交。

按用户“先修/重验后再提交”的指示，已准备定向 `g50t`/1800 秒 v9
重验；见
[DEV_REQUEST_v9.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_REQUEST_v9.md)。
v9 已完成并通过门禁，运行记录、提交尝试及配额阻塞见
[DEV_RUN_v9.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_RUN_v9.md)。

## ARC3 Adaptive Public Portfolio（2026-10-29）

UTC `2026-10-28T16:27:13Z` / UTC+8 `2026-10-29T00:27:13+08:00`

已以线上最高 `30.23` 的 memory-v3 为冻结底座生成三个同源码候选：

- `kaggle_kernels/arc3_memory_adaptive_v3_control/`：`v3` exact control；
- `kaggle_kernels/candidate_duck_memory_adaptive_floor/`：
  `adaptive_floor`，只增加有界动态上下文/历史排水/图像预算；
- `kaggle_kernels/candidate_duck_memory_adaptive_public/`：
  `adaptive`，在 adaptive floor 上增加证据门控的公开高分机制。

自适应上下文控制：

- token 预算 `65,536..118,272`，初始 `106,496`，每次最多调整 `8,192`；
- 图像尺度 `4..10`，通过 per-agent `ContextVar` 设置，不修改全局 env；
- 根据 prompt pressure、trim rate、tokens/s、level progress 和
  tokens/turns without progress 调整；
- 无 hard action stop、无 hard token stop，唯一 hard drain 限幅为
  `4,096` tokens。

公开机制已做成 39 项 registry，并区分 `on / guarded / shadow / off /
ported_not_active`。默认 `adaptive` 开启 memory、posterior-gated top3 prior、
staged retry、no-op guard、scheduler、视觉/动画、persistent functions、
runtime postprocess、Beta phase guard、tool risk control 和自适应预算；
prediction gate、episodic evidence、goal verifier、death guard、winner replay
与 multi-pass ensemble 保持 shadow/off。

防劣化保险：

- 三个 variant 除默认 profile cell 外运行时源码逐 cell 相同；
- optional layer 安装 fail-open；
- 任一 optional layer 异常时现有 circuit breaker 恢复 memory-v3 方法集；
- v3 control 可直接作为 matched rollback；
- 高风险机制未默认启用。

验证：

- 完整 workspace suite `536 passed, 6 subtests passed`；
- 新增 focused suite `23 passed`；
- 三个静态 validator 全通过；
- variant identity audit 通过；
- 三遍本地候选审计 `72/72` checks 通过，独立重复三次输出哈希完全一致；
- 573 个 memory-v3 历史 request 回放显示 prompt token 压力分布、
  `13.47%` 图像 token 占比、`94.77%` prefix-cache 命中率和动态 token
  budget 调整；
- 历史流量中只有 1 个 prompt 超过静态 `118,272` budget；按 image-share
  策略回放，573 轮中有 92 轮会选择低于 10x 的尺度，涉及 2 局，但原始日志
  均为 10x，不能证明实际视觉收益或无损，因此 image dynamic 仍待线上验证；
- 尚无 adaptive profile 的 remote dev、submission 或相对 `30.23` 的确认增益。

报告与 dev 请求：

- [ARC3_ADAPTIVE_PUBLIC_IMPROVEMENT_PLAN_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_PUBLIC_IMPROVEMENT_PLAN_20261029.md)
- [DEV_REQUEST_ARC3_ADAPTIVE_PUBLIC_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_REQUEST_ARC3_ADAPTIVE_PUBLIC_20261029.md)
- [ARC3_ADAPTIVE_VARIANT_IDENTITY.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_VARIANT_IDENTITY.json)
- [ARC3_ADAPTIVE_CONTEXT_REPLAY_20261029.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_CONTEXT_REPLAY_20261029.json)
- [ARC3_ADAPTIVE_THREE_PASS_SCAN_20261029.json](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_THREE_PASS_SCAN_20261029.json)
- [ARC3_ADAPTIVE_THREE_PASS_REPEAT_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_THREE_PASS_REPEAT_20261029.md)
- [ARC3_ADAPTIVE_PUBLIC_IMPLEMENTATION_CARD.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/experiments/ARC3_ADAPTIVE_PUBLIC_IMPLEMENTATION_CARD.md)

下一步需要用户明确批准：先做 `v3 control` 与 `adaptive_floor` 的 matched
dev，再决定是否运行 `adaptive` public arm。不得自动推送或提交。

### ARC3 线上失败反向审计（2026-10-29）

已逐项审计四个非 `30.23` 线上提交：

- `57514138` D-prime `25.78`：主要结构风险是 fresh-first 移除后的 hidden
  game starvation；当前候选不含 D-prime replacement。
- `57641741` safe-v3 `27.83`：dev 聚合提升但 W/T/L `3/3/4`、CI 跨零；
  top3 prior 实际激活 4 次，staged retry、phase guard、tool-risk 均无行为
  触发。当前默认 `adaptive` 仍把同类多机制重新打包，存在重复风险。
- `57676764` v13 `0.00`：scoring 启动链无 keepalive/start-RESET/gateway
  retry，造成系统性零分；当前 KA/GW/preflight 已修复该主要路径。
- `57709835` v14 `19.63`：实际 profile 为 memory off、evidence/episodic on，
  retrieval=0、no-op activations=0；dev `72.26` 不代表 hidden。当前候选
  已改为 memory on、evidence off，但仍需避免十局 dev 选模与多层堆叠。

当前候选没有重新踩 D-prime、v13 启动链和 v14 evidence/memory-off 三个主坑；
但默认 `adaptive` 仍重复了 safe-v3 的“多机制合并”归因风险，并新增了行为上
显著的动态 context/image budget。573 个历史 request 反事实中：
`511/573` 会选择低于静态 ceiling 的 budget，`92/573` 会选择低于 10x 的
image scale，因此它不是被动优化。

另确认当前 `v3` control 的 memory 模块是 posterior-patched semantic
equivalent，不是原始 memory-v3 字节文件。关闭 action prior 时，render、
common trim fields 和 successful-level actions 的合成测试一致，但仍多执行
action-effect 记录，增加失败面。因此正式 matched dev 前应：

1. 使用原始 memory-v3 模块构建 exact control/floor；或
2. 在 action-prior off 时完全旁路额外 effect/prior 计算；
3. 只把 `adaptive` 作为实验臂，不作为默认 finalist；
4. 将 top3、no-op、retry、phase/tool-risk、dynamic context 分开验证。

完整证据、机制表和风险等级见
[ARC3_ONLINE_FAILURE_REVERSE_AUDIT_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ONLINE_FAILURE_REVERSE_AUDIT_20261029.md)。

## ARC3 Original Memory-v3 + Startup Hardening（2026-10-29）

已建立 `kaggle_kernels/arc3_memory_v3_startup_hardened/`，用于把已评分
`30.23` 的原始 memory-v3 与后来验证过的启动链硬化分开保存。

- 原始 v3 notebook SHA：`7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`
- 新 notebook SHA：`fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1`
- 原始 memory module SHA：
  `836d93c5f14fdfbbf24590068a0c4e1c40ae83e3f9b00d7869d64d006ccf9ba7`
- Franzen harness patch SHA：
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`

exactness 结果：

- solved-memory 模块 byte-exact；
- harness patch byte-exact；
- `setup_env` 与 scheduler policy spans exact；
- 只改了 5 个启动相关 cell；
- 没有 adaptive context、evidence loop、episodic、top3、staged retry、
  no-op/death guard、prediction/epistemic/goal/tool-risk 或 learned model。

启动硬化包含 startup preflight、BYOD 镜像、3300 秒 analyzer grace、
precache 调整、warmup/keepalive RETRY、3600 秒 gateway wait、
5 次 game-list retry 和 4 次 start-RESET retry。

本地 validator 全部通过。尚未 push、remote dev 或 competition submission。
下一步必须由用户明确批准：

`批准 ARC3 original memory-v3 + startup dev，不提交`

请求见
[DEV_REQUEST_ARC3_MEMORY_V3_STARTUP_HARDENED.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/DEV_REQUEST_ARC3_MEMORY_V3_STARTUP_HARDENED.md)，
说明见
[ARC3_MEMORY_V3_STARTUP_HARDENED_READY_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_MEMORY_V3_STARTUP_HARDENED_READY_20261029.md)。

验证结果：focused `15 passed`；完整项目测试 `538 passed, 6 subtests
passed`；notebook `615,307` bytes，低于上传限制。

## ARC3 Adaptive Floor Matched Dev and Scoring（2026-10-29）

- control：`intoxicatinglips/arc3-memory-v3-startup-hardened` v1；
- treatment：`intoxicatinglips/arc3-memory-v3-adaptive-floor` v1；
- treatment dev：mean `77.80`、63 levels、6 wins、1,417,793 tokens；
- control dev：mean `67.49`、58 levels、3 wins、1,543,773 tokens；
- delta：`+10.31` mean score、`+5` levels、`+3` wins、少 `125,980` tokens；
- adaptive 安装成功、10/10 游戏完成、breaker fallback `0`；
- treatment scoring submission ref：`57746633`，用户确认线上
  **`0.00`**；adaptive-floor v1 已 online-rejected；
- 当日 scoring 名额已用尽，没有第二次提交。

归因：

- 22 次 level-progress image restore 中，18 次在 5 turns 内被重新降档，
  21 次在 10 turns 内回退；
- 三次退化均接近每局 2700 秒墙钟边界，且 image scale 对 completion length
  的影响随 game/level 双向变化，不能归因成简单的“4x 有害”；
- 只在第 1–3 关使用 image=4 的当前 cohort 为 `r11l`（退化）、`sc25`
  （退化）、`re86`（改善），存在明确反例。

下一步候选（均未 push、未 remote dev）：

- H52 `arc3-memory-v3-adaptive-floor-stable-restore`：
  禁止 level progress 在观察 prompt 压力前恢复 image；image floor 仍为 4；
- H53 `arc3-memory-v3-adaptive-floor-early6`：
  第 1–3 关 image floor 为 6，第 4 关起恢复原 floor 4。

两份计划均已通过 `arc3_lab plan status`，完整 evidence 见
[ARC3_ADAPTIVE_FLOOR_ATTRIBUTION_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_FLOOR_ATTRIBUTION_20261029.md)。

## ARC3 Overnight Optimization（2026-10-29）

`arc3-memory-v3-adaptive-floor` v1 的 scoring ref `57746633` 已回传为
**`0.00`**，不再是 incumbent。当前最佳线上基线恢复为 original memory-v3
`30.23`。此后所有 adaptive-floor descendants 必须先 de-adapt 才能推进：

- H57 length-nudge：修复纯 reasoning 截断未进入 shortened-tool-call retry
  的问题；基于 adaptive v1 的 5 次 zero-tool length 响应和 `re86` 的两次
  连续 12,288-token 浪费。当前优先级 P0。
- H54 scoring prompt：显式平方动作效率/剩余时间/假设切换；公开 `743060`
  source-claimed hidden `1.12 -> 1.43`。当前 P1。
- H52 stable-restore：去掉 22 次 level-progress image restore 中无压力验证的
  回弹。当前 P2。
- H56 prefer-tools：启用已有 `ARC3_PREFER_TOOL_CALLS=1`，减少首次
  zero-tool 截断，但有 tool-call spam 风险。当前 P3。
- H53 early6：前 3 关 image floor 6，post-hoc cohort 小。当前 P4。

H55 winner-suffix replay 已拒绝：offline scorecard 支持同 game 多 run，但
competition mode 第二次 `RESET` 返回 HTTP 400，scorecard 仍只有一个 run。
离线可产生分数增益，但不能迁移到 scoring。

为提高本地/远程评测分辨率，已建立 25 局 evaluation-only 配对：

- control：`intoxicatinglips/arc3-v1-public25-eval`，SHA
  `b29d75af43e84a87001473b35fdbaed704acb120bfe3c755f7047a6eb4bb97ba`；
- treatment：`intoxicatinglips/arc3-h57-public25-eval`，SHA
  `cce8f2d9d7f1e452842cbba436b5bbd3fc2e6903af5cf95bde2aa0b4524796bf`；
- 两臂均包含全部 25 个公开游戏、10 streams、1 pass、每局 45 分钟；
- competition 分支逐字保留，validator 明确标记不可提交 scoring；
- 计划：`research/experiments/plans/h57_public25_eval_1p.json`；
- 尚未 push 或 remote run。

公开复核：

- AGI Boys v83 与 v84 的 23 个 cell source 完全相同，但分数分别为 `35.35`
  和 `29.58`；v86 后续也从 `0.00` 更新为 `29.01`。
- 同一 Franzen M2 harness 两次 public mean `47.30/48.92`，游戏级差 SD
  `24.0`；14 streams 与 110k stall cutoff 都是负结果。

优先级、风险和 dev 请求见
[ARC3_OVERNIGHT_CANDIDATE_SHORTLIST_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_OVERNIGHT_CANDIDATE_SHORTLIST_20261029.md)
及 [ARC3_WINNER_SUFFIX_COMPETITION_REJECTION_20261029.md](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_WINNER_SUFFIX_COMPETITION_REJECTION_20261029.md)。
当前完整回归为 `560 passed, 6 subtests passed`。

## ARC2 Astra Expert Candidate（2026-10-30）

当前 ARC2 incumbent 仍是 ref `57568963`，公开分 `29.03`。旧分析已确认
33.89 NVARC 家族明显过时，因此不再继续只调 selector 常数。

本轮从公开 `evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc`（审计时公开
kernel score `32.64`）移植了 ID 无关、CPU-only 的 D4 context-completion
专家：

- 只在 LOO demonstrations 和上下文置信门控全部通过时替换 attempt_2；
- attempt_1 永远不改；
- 异常或超时 fail-open 到原始神经 submission；
- hidden rerun 覆盖全部任务，dev 只覆盖已批准 commit tasks；
- 300 秒 CPU 预算。

120 题本地配对：

- before：`26.944%`、29 fully solved、7 partial；
- after：`27.778%`、30 fully solved、7 partial；
- `+0.833` point；
- 新增 `0934a4d8_0`，零输出损失；
- 完整审计耗时约 2.8 秒。

四任务 dev v3 replay：

- before `3.0` task units / `2.5%`；
- after `4.0` task units / `3.3333%`；
- 只新增 `0934a4d8_0`，无输出损失；
- promotion 位于已批准 commit scope 内。

两个独立公开 seed archive 也复现：

- seed0：`28.472% -> 29.306%`，`+0.833`；
- seed1：`26.528% -> 27.361%`，`+0.833`；
- 两边均只新增 `0934a4d8_0`，零损失。

证据：`arc-prize-2026-arc-agi-2/research/ARC2_ASTRA_TWO_SEED_AUDIT.json`。

新候选：

- notebook：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_astra_expert/`；
- kernel：
  `intoxicatinglips/arc2-nvarc-astra-expert-candidate`；
- notebook SHA-256：
  `258dfe56466fd9f6aa833cba8c5734fce6ee3a74a7568dc6e7bc8f44ca8fffdd`；
- validator：全部通过；
- ARC2 单元测试：`25 passed`。

详细证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_ASTRA_LOCAL_AUDIT.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_ASTRA_LOCAL_AUDIT_20261030.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_ASTRA_VALIDATION.json`

该候选尚未 push 或 remote dev；push/dev/scoring 授权全部为关闭状态。

## 2026-10-30 19:38 Asia/Shanghai ARC3 Direction Advisor 本地增强

用户从本轮开始要求：任何 dev 推送（包括因排队而重推）都必须事先单独批准。
本时间点没有推送任何 kernel，也没有提交 scoring。

公开区有界复核确认：

- `heliosli/try-merging-it-you-might-get-lucky-and-win-gold` 的 harness patch
  与当前 ARC3 底座 SHA-256 完全相同：
  `07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`；
- 该 kernel 的已核实公共分为 `32.6`；
- `leoprovorov/fable-astra-play-arc-3-handbook-harness` 的已核实公共分为
  `31.73`，其 Fable 层主要是 stuck-state fact/log 与 budget alert；
- 当前底座没有落后于上述公开 patch。

### H88 方向几何特征：拒绝

预注册实验：

- 台账：`arc-prize-2026-arc-agi-3/research/experiments/arc3_tree_geometry_ledger.json`
- 5 折、3 seeds、严格按游戏隔离，并加入独立 Skyfall holdout；
- 新特征包括动作方向边缘占用、bbox 余量、单格平移变化/碰撞等 6 项。

结果：

- top-1 `92.145% -> 92.447%`，仅 `+0.302pp`，低于预注册 `+1pp` MDE；
- top-2 `97.583% -> 96.979%`，退化 `0.604pp`；
- Skyfall top-2 `98.55% -> 97.10%`；
- `cd82`、`g50t` 出现分组 top-2 退化；
- 判定 `KILL`，不进入生产候选。

证据：
`arc-prize-2026-arc-agi-3/research/ARC3_DIRECTION_GEOMETRY_FEATURE_EXPERIMENT_20261030.json`

### ARC3 Tree Direction Advisor：激活门限修正

重放 H87 dev 的 10 局、1,785 个环境动作、338 个分析批次边界，重建
no-op/summary/visual-repeat 触发条件。由于事件文件无墙钟时间，未模拟
12 秒 cooldown。

在候选 6/game、2/level 上限下：

| margin | 可注入次数 | 覆盖游戏 |
|---:|---:|---:|
| 0.10 | 4 | 4 |
| 0.08 | 6 | 4 |
| 0.06 | 7 | 4 |
| 0.04 | 7 | 4 |
| 0.02 | 9 | 5 |

选择 `0.04`，因为：

- no-op OOF 保留 `130/134` 状态，top-2 仍为 `100%`；
- Skyfall 保留 `23/23` 状态，top-2 仍为 `100%`；
- retained no-op top-1 为 `92.31%`；
- 相对 `0.10` 增加候选激活机会；实际 H87 运行还有同一 prompt 重建和 cache
  hit，因此线上 advisor 调用数高于 338。

当前候选：

- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_tree_direction_advisor/`
- kernel：`intoxicatinglips/arc3-tree-direction-advisor`
- notebook SHA-256：
  `4a6c7d979262b62ac31961d7cd2399aa6fbb5658f49c9ffb5bd3f87cc8f6699a`
- validator：全部通过；
- push / remote dev / scoring 授权仍全部为 `false`。

ARC2 当前最优未变：

- `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_astra_expert/`
- kernel：`intoxicatinglips/arc2-nvarc-astra-expert-candidate`
- local paired delta `+0.833` point，零输出损失；
- `25 passed`，validator 全部通过；
- push / remote dev / scoring 授权仍全部为 `false`。

## 2026-10-30 19:50 Asia/Shanghai ARC2 exact V21 scored finalist

ARC3 后续两组模型实验均被证据否决：

- no-op 权重 `2/4/8/16` 扫描中，单 seed 的 `weight=2` 曾提高 top-1，但
  Skyfall top-2 从 `100%` 降至 `95.65%`；
- 为保住 top-2，固定 v4 的两个候选集合，只允许 weight-2 模型重排。5-seed
  确认后 no-op top-1 平均仅 `+0.15pp`，4 个含 no-op 状态的 fold 中只有
  1 个改善，低于预注册 `+0.5pp` MDE 和 `3/4` fold 胜率；
- 判定拒绝，生产模型继续使用 v4，不引入第二模型。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_SAFE_REORDER_CONFIRMATION_20261030.json`
- `arc-prize-2026-arc-agi-3/research/experiments/plans/arc3_tree_noopw2_safe_reorder_confirmatory.json`

ARC3 matched prompt proxy：

- 同一 Qwen3-1.7B、同一 134 个 no-op 状态、同一 greedy 解码；
- sample accuracy `36.57% -> 67.16%`；
- game-macro accuracy `48.34% -> 35.07%`；
- 配对 game W/T/L `1/3/2`，top-2 adherence `50.75%`，两臂均无 invalid；
- 未达到预注册 `+5pp` game-balanced MDE，判定 KILL；
- Qwen1.7B 不是线上 Flash-Next，因此不能直接证明生产伤害，但也足以否决
  在没有生产匹配验证时继续加强 prompt。

证据：
`arc-prize-2026-arc-agi-3/research/ARC3_TREE_PROMPT_PROXY_QWEN_20261030.json`

ARC2 新增 exact-source finalist：

- 候选：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_evgen_v21_scored/`
- proposed kernel：`intoxicatinglips/arc2-evgen-v21-scored`
- 打包 notebook SHA-256：
  `47b4c4705bae7a9ea7614421dadac32627b08f426878df32703e1bb35b810ade`
- 所有 notebook cell source 与已评分的公开 V21 完全一致；
- 版本历史已逐版核对：v17 `32.22`、v18/v19 `31.81`、
  v20/v21 `32.64`、v22 无公开分；
- v20 是 15-cell 双 Pass 底座，不含 Astra；v21 增加三个 Astra 模块后仍为
  `32.64`，所以不能把 32.64 归因给专家；
- 当前 V22 的 20 个 cell source 与 V21 完全相同，但 32.64 的证据属于
  v20/v21，不能写成 V22 已得分；
- validator 全部通过；项目测试 `25 passed`；
- embedded modules 与 finalizer 均编译通过；
- 依赖 exact Boyko BF16 checkpoint，本地当前只有不同的
  `qwen3_4b_grids15_sft139`，因此没有冒充本地完整复现；
- dev commit 合同为 4 题、75 分钟总预算；hidden rerun 为 12 小时减
  15 分钟写盘缓冲；
- push / remote dev / scoring 授权仍全部为 `false`。

当前 ARC2 四个选项：

1. `candidate_arc2_koushik_v1_astra_expert`：exact v1 高分底座
   `33.89` + Astra 本地 `+0.833`、零损失；当前最高上行 treatment；
   notebook SHA-256
   `1fa14a27bfe1aa4dcf930cb925b2da4fee8c68a7297317e9b1de81a8f970d7a6`；
2. `candidate_arc2_koushik_v1_exact`：exact v1 实测 `33.89`，当前榜单快照
   约第 `142-146/3532`，top `4.13%`；
3. `candidate_arc2_evgen_v21_scored`：v21 实测 `32.64`，近期区间
   `31.81-32.64`，已完成 exact-source、模块编译和静态接线审计；
4. `candidate_arc2_astra_expert`：旧 29.03 底座上的保守专家，本地 120 题
   配对 `+0.833`、零损失，两个 public seed 复现。

若只批准一次 ARC2 dev，建议检查 Koushik v1 + Astra treatment。公开 commit
记录约 25.8 分钟；四题 dev 中包含 expert 真实晋升的 `0934a4d8`，可同时
验证高分底座与专家激活。exact Koushik v1 是严格 control；V21 和旧底座 Astra
保留为回滚。旧 `candidate_arc2_evgen_v22_exact` 仅保留为 cell-equivalent
历史包。

详细审计：
- `arc-prize-2026-arc-agi-2/research/ARC2_EVGEN_V21_SCORED_AUDIT_20261030.md`
- `arc-prize-2026-arc-agi-2/research/DEV_REQUEST_ARC2_KOUSHI_V1_EXACT.md`
- `arc-prize-2026-arc-agi-2/research/DEV_REQUEST_ARC2_KOUSHI_V1_ASTRA.md`

## 2026-10-30 20:05 Asia/Shanghai ARC2 highest-public finalist

最新只读 leaderboard 快照：

- 3,532 teams；
- `33.89` 对应约第 `142-146` 名，top `4.13%`；
- 当前 top 5% 门槛约 `33.06`；
- `32.64` 对应约第 `199-251` 名，已落在 top 5% 外。

最高公开已评分源：

- `koushikrudra/failed-in-aimo` v1，9 cells，public `33.89`；
- v2 已取消，不计入证据；
- exact control notebook：
  `candidate_arc2_koushik_v1_exact`；
- exact control SHA-256：
  `f49762fcfc2b3a4d14640d0dd4ed508e2a4b8d4b71724cee870f2e714cb30fd2`；
- public commit 运行约 `1,548.2s`（25.8 分钟）。

当前首选 treatment：

- `candidate_arc2_koushik_v1_astra_expert`；
- v1 的 7 个前置核心 cell 与 control exact；
- 仅新增 Astra 三个模块及 finalizer 扩展；
- `attempt_1` 冻结，只允许改 `attempt_2`，异常 fail-open；
- treatment SHA-256：
  `1fa14a27bfe1aa4dcf930cb925b2da4fee8c68a7297317e9b1de81a8f970d7a6`；
- 本地 120 题 expert 配对 `+0.833`、零损失，两个 public seed 复现；
- 四题 dev 中包含 expert 实际晋升的 `0934a4d8`。

本地 exact v1 四题 dev panel：

- 神经 base `3/4`，`4/5` outputs；
- Astra finalizer 后 `4/4`，`5/5` outputs；
- promoted `0934a4d8:0`；
- task set、output count、grid schema 全部通过；
- `attempt_1` 全部不变，`lost=[]`；
- 证据：
  `research/ARC2_KOUSHI_V1_LOCAL_DEV4_AUDIT.json`。

本轮合成执行测试发现并修复了一个真实 finalizer 缩进 bug：此前 Astra 结果可能
被仍打开的 baseline 文件句柄覆盖。修复后成功路径与 fail-open 路径均通过真实
执行测试。

当前回归：

- ARC2：`27 passed`；
- Koushik exact、Koushik+Astra、Evgen V21、旧底座 Astra validator 全绿；
- ARC3：`669 passed, 6 subtests passed`；
- ARC3 tree advisor validator 全绿。

没有 push、remote dev、重推或 scoring。首选 dev 仍需明确批准：

`批准 ARC2 Koushik v1 + Astra dev，1 pass，不 scoring`

## 2026-10-30 22:49 Asia/Shanghai ARC3 strategy-audit challenger

用户仍在 2026-10-30 20:52 Asia/Shanghai 设定的门禁下：任何 dev 首推、
重推或换 kernel 都必须先获得明确批准；scoring 另需批准。本节没有任何
Kaggle 外部动作。

代码级复核修正了一项旧结论：AGI Boys v83 已经启用上下文水位和块状裁剪，
不是尚未激活的冠军机制。其公开配置为约 `118,272` token 有效输入预算、
`59,392` token drain、150 条 assistant 消息上限和 30 条深排空；v11 十局
日志中 8 局都出现一次约 `54k-66k` 的大幅 prompt 下降。

新增独立本地 challenger：

- candidate：
  `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_strategy_audit/`；
- kernel：`intoxicatinglips/arc3-agi-boys-strategy-audit`；
- control：`arc3_agi_boys_public_control`；
- 唯一新增机制：当前关经过本局初始运行预算 25% 后，向 user prompt 追加
  一次公开 Milestone 2 winner 的策略审计；
- 新关检测后重置计时；同一时间区间不重复注入；
- 不执行动作、不改 action list、不增加模型调用；
- 宿主/runtime/计时缺失时 fail-open；
- notebook SHA-256
  `c52239e2d7ee586b988e935f2e6a0784e4b0036563bb0f1ba56f2887c1b4a88d`；
- module SHA-256
  `b7f1179f9f2e7a5806155a3b22a1c8c746195f105dce73732c9dc82e39fdbb9b`。

真实 AGI Boys `ToolAgent` 宿主验证通过：

- 25% 到期后注入一次；
- 下一次同关调用不重复；
- level change 重置且不立即注入；
- base prompt 与 valid actions 保持；
- 缺宿主时返回 `host_unavailable`，不改变路径。

用 v11 十局回放做请求边界代理后，预计 10/10 局会触发，共 13 次：
7 局各 1 次、3 局各 2 次；9 局在第二动作前首次注入，`tu93` 因首个
`RESET` 在第三动作前首次注入。该结果只证明机制不会静止，不证明分数收益。
证据：
`arc-prize-2026-arc-agi-3/research/ARC3_STRATEGY_AUDIT_EXPOSURE_20261030.json`。

静态 validator 全部通过；notebook 48 cells、`687,324` bytes，低于 1 MB。
当前全量回归：

- ARC3：`691 passed, 6 subtests passed`；
- ARC2：`27 passed`。

该 challenger 尚未 push/dev，因此不能声称超过 AGI Boys v83 的 `35.35`。
来源胜者 `lordhansolo` 为 `23.84`，提醒我们不能把机制来源的分数直接迁移。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_STRATEGY_AUDIT_20261030.md`

### 2026-10-30 23:31 Asia/Shanghai ARC2 conditional C shadow

新增独立 shadow candidate：

- `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_koushik_v1_conditional_c/`
- kernel：`intoxicatinglips/arc2-koushik-v1-conditional-c`
- control：`candidate_arc2_koushik_v1_astra_expert`
- notebook SHA-256
  `8952b58a637d5530658f255d982a4c2f641e079cc86eb2cd77df045033951bc9`

机制：

- primary pass 完成后扫描无标签候选池；
- 只选择 KGMon 置信度处于最低 40% 且 top-1 support `<=3` 的输出；
- task 上限 32，剩余时间不足 1,800 秒则完全跳过；
- C pass seeds：train `31`、LoRA `211`、eval `47`、score `31047`；
- C pass 文件使用 `.p3` 后缀；
- selector 只选择“更高置信 pass 的完整 top-2”，不做跨 pass support 合并；
- C pass 启动、读取或时间失败时 fail-open。

exact 三题 panel 的门控只选中 `b5ca7ac4`：

- `6e453dd6` top support `5`，保留；
- `53fb4810` top support `10`，保留；
- `b5ca7ac4` top support `2`，进入 C pass。

历史 C pass 对该 output：

- 真值位于 KGMon rank `2`；
- C top-1 score `-3.6986` 高于 exact A 的 `-5.0950`；
- gated selection 成功恢复 `b5ca7ac4_0`。

验证：

- selector tests：`4 passed`；
- ARC2 全量：`35 passed`；
- candidate validator 全部通过；
- runtime-cell dry-run 通过：只选 `b5ca7ac4`、C seeds/suffix 正确、
  stale worker sentinel 清理、starter 仅调用一次；训练子进程被 stub；
- C-pass 恢复真值后，Astra overlay 仍保留真值且 `attempt_1` 不变；
- Astra 模块和 attempt-1 guard 保持 exact；
- 尚未执行完整 dual-pass runtime，也未推 dev/scoring，故仍是
  `shadow_only`，preferred ARC2 仍为 `candidate_arc2_koushik_v1_astra_expert`。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_CONDITIONAL_C_SHADOW_20261030.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CONDITIONAL_C_VALIDATION.json`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_conditional_c_shadow.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_STRATEGY_AUDIT_VALIDATION.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_STRATEGY_AUDIT_RUNTIME_20261030.json`

若用户以后批准一次独立 A/B，建议先批准：

`批准 ARC3 AGI Boys strategy-audit vs control matched dev，每组 1 pass，不 scoring`

## 2026-10-30 22:59 Asia/Shanghai ARC2 consensus selector

用户关于 dev 和 scoring 的逐次批准门禁保持不变。本节没有 push、remote dev、
重试或 scoring。

新增零额外算力 ARC2 候选：

- candidate：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_koushik_v1_consensus_astra_expert/`；
- kernel：`intoxicatinglips/arc2-koushik-v1-consensus-astra-expert`；
- matched control：
  `candidate_arc2_koushik_v1_astra_expert`；
- 唯一 selector 改动：
  - `kgmon` 与 `full-probmul` 的 top-1 一致时，保留 `kgmon` top-2；
  - top-1 分歧时，使用 `full-probmul` top-2；
- Astra 模块和 finalizer 保持 control exact；Astra 仍只改 `attempt_2`；
- 不增加训练、GPU 时间、模型调用或后处理预算；
- notebook SHA-256
  `968af688a15d6ad7fdaa0876bce52526fd9bc68bc1ee25e518857e6e9da44966`。

两个独立 120 题 public seed 档案结果：

| Seed | KGMon | Consensus | Astra+KGMon | Astra+Consensus |
|---|---:|---:|---:|---:|
| 0 | 28.472 | 28.472 | 29.306 | 29.306 |
| 1 | 26.528 | 27.361 | 27.361 | 28.194 |

- selector 平均 `+0.4167` 分；
- 两个 seed 均无已解 output 损失；
- seed1 新增 `53fb4810_0`，20k bootstrap `[0.0, 2.5]`，正值概率
  `0.63075`；
- 无条件 full-probmul 在 seed0 会一胜一负，因此 agreement gate 是必要的；
- 四题/五输出本地 dev 中 selector 不改结果，Astra 后两臂均 `5/5` solved；
- ARC2 全量回归 `31 passed`，候选 validator 全部通过。

外部旁证：medvax 公开 notebook 在同一 lineage 从 KGMon 换成
full-probmul 后，公开分由 `28.89` 升到 `29.72`。这不是本候选的线上证据。

这不是“已确认涨分”候选：agreement gate 是在观察两个 seed 的分歧后得出的
retrospective 规则，hidden transfer 仍未证明。

文档：

- `arc-prize-2026-arc-agi-2/research/ARC2_CONSENSUS_SELECTOR_AUDIT_20261030.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CONSENSUS_SELECTOR_AUDIT_20261030.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_KOUSHI_V1_CONSENSUS_ASTRA_VALIDATION.json`

如果之后要消耗一次 dev 名额验证 selector，需要单独批准精确动作。

### 2026-10-30 23:23 Asia/Shanghai selector exact-model TTT 复核

已在本地单 worker 串行运行 exact Qwen3-4B checkpoint，覆盖三个真正区分
selector 的任务：

- `6e453dd6`：`251.7s`；
- `53fb4810`：`358.6s`；
- `b5ca7ac4`：`572.1s`；
- 全部完成，无超时；没有并行训练。

结果：

- KGMon 与 full-probmul 在三个 output 上 top-1 全部一致；
- agreement gate 因此没有改动任何候选；
- 两种 selector 都解出 `6e453dd6`、`53fb4810`；
- 两者的 top-2 都没有生成正确的 `b5ca7ac4`；
- Astra 在该 panel 也没有额外 promotion；
- consensus vs KGMon：0 胜、0 负，exact 本地证据为中性。

这与此前基于 seed archive 的 `+0.4167` 不一致。原因是 seed archive 来自
四个并行 L4 worker，而本次 exact 复现是单个 RTX 4080 SUPER worker，随机
训练/调度环境不同，因此不能把 archive 结果当作 exact candidate 复现。

决策调整：

- `candidate_arc2_koushik_v1_astra_expert` 恢复为 ARC2 preferred candidate；
- `candidate_arc2_koushik_v1_consensus_astra_expert` 降级为
  `shadow_only`，不进入下一轮默认 dev；
- 没有删除 selector 实现，保留为将来拥有匹配候选池时的实验支路。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_CONSENSUS_TTT_PANEL_20261030.json`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_consensus_selector_ttt_panel.json`

### 2026-10-30 23:34 Asia/Shanghai ARC3 strategy-audit proxy

新增一项与 ARC3 策略审计候选直接对应的 matched prompt proxy。两臂使用同一
Qwen3-1.7B、同一 134 个 public no-op 状态、同一 greedy 配置：

| 指标 | Base | Strategy audit |
|---|---:|---:|
| Sample accuracy | 36.57% | 59.70% |
| Game-macro accuracy | 48.34% | 44.90% |
| Invalid outputs | 0 | 0 |

局级结果为 1 胜、4 平、1 负；game-cluster bootstrap
`[-0.25, +0.1468]` 跨零。提示改变了 `43/134` 个动作，但 `wa30`
损失一半状态，因此按预注册规则为 `inconclusive`，不能支持升级。

决策：`arc3_agi_boys_strategy_audit` 保持 `shadow_only`；当前最高上行
ARC3 challenger 仍是 `arc3_agi_boys_tree_advisor`。没有执行 Kaggle 动作。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_STRATEGY_AUDIT_PROMPT_PROXY_QWEN_20261030.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_STRATEGY_AUDIT_20261030.md`

## 2026-10-30 23:42 Asia/Shanghai ARC2 conditional-C 全量审计

用户关于 dev 和 scoring 的逐次批准门禁保持不变。本节没有 Kaggle push、
dev、重试、dataset upload 或 scoring。

在 120 题、172 outputs 的完整本地 A+B 候选池上，将历史独立 `.p2` 尾部
重放为 synthetic C，并强制与 fixed-q0.4 使用相同的 32-task 尾部预算：

| 方法 | 分数 | solved outputs |
|---|---:|---:|
| Primary KGMon | 26.1111% | 42 |
| Fixed-q0.4 equal-budget | 26.9444% | 44 |
| Conditional-C q0.4 / support<=3 | 26.9444% | 44 |

- 两者 solved-output 集合完全相同；
- 共同新增 `36a08778_1`、`8e5c0c38_1`，均无损失；
- conditional-C 独有增益为空，独有损失也为空；
- 72 个预注册 support-cap/quantile 组合均未超过 `26.9444%`；
- cap 1 会损失 `8e5c0c38_1`；cap 2/3/4/8/unbounded 与 fixed-q0.4 等价；
- 原小 panel 的目标 `b5ca7ac4` 在 q0.4 下仅高出阈值 `0.0165`，且在全部
  72 个组合中都没有进入前 32 个尾部任务；
- 默认路由先放入 6 个零候选任务，51 个 ranked eligible tasks 被截断到 32。

决策：

- `candidate_arc2_koushik_v1_conditional_c` 保持 `shadow_only`，不得以本次
  审计为依据升级或提交；
- ARC2 preferred candidate 仍是
  `candidate_arc2_koushik_v1_astra_expert`；
- 后续只继续研究经验证的 answer-free 路由，不再扫 q/support cap 本身；
- 下一轮路由必须在 task-disjoint/OOF 条件下评估，并重点解决 zero-candidate
  task 占位、32-task 截断和全局 confidence 无法保留局部 targeted task。

验证：新增审计单测 `3 passed`；ARC2 全量 `38 passed`；JSON strict parse
通过。证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_CONDITIONAL_C_FULL_POOL_AUDIT_20261030.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CONDITIONAL_C_FULL_POOL_AUDIT_20261030.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_conditional_c_full_pool.py`
- `arc-prize-2026-arc-agi-2/research/experiments/arc2_plan.json`

## 2026-10-31 00:40 Asia/Shanghai ARC2 unused-slot fallback 审计

用户关于 dev 和 scoring 的逐次批准门禁保持不变。本节没有 Kaggle push、
dev、重试、dataset upload 或 scoring。

针对完整候选池中 8 个无 KGMon 候选的 evaluation outputs，验证了仅填充空
attempt slot 的 deterministic greedy fallback。该操作理论上不会伤害已有
答案，因此是零退化风险支路。

两个本地串行实验均使用 exact Qwen3-4B checkpoint 和 8 个 D4/color views：

| 模式 | 时间 | 空 outputs | 全候选池出现真值 | top-2 命中 |
|---|---:|---:|---:|---:|
| zero-shot greedy | 1124.6s | 8 | 0 | 0 |
| per-task TTT + greedy | 1464.2s | 8 | 0 | 0 |

所有生成网格合法，但 8 个 output 的真值从未出现在任何 2–8 个候选之中。
因此这不是排序失败，不能靠改 KGMon、vote 或阈值恢复。

决策：

- 关闭 deterministic greedy unused-slot filler，不接入 Astra finalist；
- ARC2 preferred candidate 保持不变；
- 后续若要覆盖这些 output，需要不同模型家族、程序综合或独立结构 verifier，
  不再扩大同一 token decoder 的搜索；
- 本轮没有修改正式候选，也没有消耗 Kaggle 配额。

验证：新增 fallback 单测 `3 passed`；ARC2 全量 `41 passed`；GPU 已空闲。
证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_FALLBACK_GREEDY_AUDIT_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_FALLBACK_GREEDY_ZEROSHOT_AUDIT_20261030.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_FALLBACK_GREEDY_TTT_AUDIT_20261031.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_greedy_fallback.py`
- `arc-prize-2026-arc-agi-2/research/experiments/arc2_plan.json`

## 2026-10-31 00:50 Asia/Shanghai ARC3 tree-prior prompt variants

用户关于 dev 和 scoring 的逐次批准门禁保持不变。本节没有 Kaggle push、
dev、重试、dataset upload 或 scoring。

在同一 134 个 public no-op 状态上，对 v4 tree 的生产 top-two 顺序做了
6-arm matched Qwen3-1.7B 实验，共 804 次 greedy generation，耗时 87.9s：

| Arm | Sample | Game-macro | Adherence | 决策 |
|---|---:|---:|---:|---|
| Base | 36.57% | 48.34% | 5.97% | control |
| 当前 soft user prompt | 67.16% | 35.07% | 50.75% | KILL |
| explicit choose-one | 73.13% | 39.48% | 50.00% | KILL |
| JSON enum top-two | 93.28% | 66.67% | 100% | 仅 diagnostic |
| system-message prior | 49.25% | 50.94% | 6.72% | conservative lead |
| reverse order | 67.91% | 28.86% | 30.60% | KILL |

结论：

- 当前 AGI Boys tree challenger 使用的 soft user prompt 在弱模型 proxy 上
  game-macro `-13.27pp`，`1胜/3平/2负`，存在明确回归风险；
- JSON enum 虽把 sample 提升 `56.72pp`、game-macro 提升 `18.32pp`，但只有
  `3胜/1平/2负`，且 `ar25`、`wa30` 归零，因此不能据此强化；
- system-message prior 是唯一零负局 arm，game-macro `+2.60pp`、
  `1胜/5平/0负`，但未达到预注册 `+5pp` MDE；
- 不据本轮改动生产候选；若之后有 production-matched test，保守方向是把
  prior 放入 system message，而非继续加压 user prompt。

验证：新增 prompt-variant 单测 `3 passed`。证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_PROMPT_VARIANTS_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_PROMPT_VARIANTS_QWEN_20261031.json`
- `arc-prize-2026-arc-agi-3/src/eval_arc3_tree_prompt_variants_qwen.py`
- `arc-prize-2026-arc-agi-3/research/experiments/arc3_tree_prompt_proxy_ledger.json`

## 2026-10-31 00:54 Asia/Shanghai ARC3 tree system-prior challenger

用户关于 dev 和 scoring 的逐次批准门禁保持不变。本节没有 Kaggle push、
dev、重试、dataset upload 或 scoring。

新增保守 shadow challenger：

- candidate：`kaggle_kernels/arc3_agi_boys_tree_system_prior/`；
- kernel：`intoxicatinglips/arc3-agi-boys-tree-system-prior`；
- base：AGI Boys v83；
- notebook SHA-256
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`。

它保留原 tree 模块、模型、top-two 集合、margin、调用上限和 modality gate；
activation bridge 将 prior 从 user prompt 移到 system message，并在非触发/
MOUSE-skipped turn 自动移除。Bridge 失败会把 margin 置为不可达值，fail-open。

真实 AGI Boys `ToolAgent` host 已验证：system 注入、user 中无 prior、下一
novel state 清除 prior、基础 system prompt 恢复、valid actions/tool 指令
不变。候选 validator 全部通过，ARC3 全量 `696 passed, 6 subtests passed`。

状态仍为 `shadow_only`：weak-model proxy 只有 game-macro `+2.60pp`、
`1胜/5平/0负`，低于 `+5pp` MDE，且尚未 dev。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_CANDIDATE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_VALIDATION.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_HOST_RUNTIME.json`

### 2026-10-31 00:56 Asia/Shanghai ARC3 margin-aware arbiter

固定生产 margin `0.04` 的 hard tree-top1 override：

- sample accuracy `91.79%`；
- game-macro `60.00%`，相对 base `+11.66pp`；
- 但仅 `3胜/1平/2负`；
- `ar25`、`wa30` 两个游戏完全退化。

事后阈值 `0.25` 可做到零负局、game-macro `75.71%`，但只赢 `ls20`、
`sk48`，四局持平，不满足预注册的四胜门槛；leave-one-game-out 仍会在
`wa30` 负局。因此 hard arbiter 拒绝，不进入正式候选。

当前仍没有满足“远端 dev 成功 + 非退化证据 + 可 scoring”三项门禁的
treatment。证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_TREE_PROMPT_VARIANTS_20261031.md`
- `arc-prize-2026-arc-agi-3/research/experiments/arc3_tree_prompt_proxy_ledger.json`

## 2026-10-31 01:00 Asia/Shanghai ARC2 uncovered-tail dev push

用户明确批准本次 uncovered-tail candidate 首推 dev，并批准在 dev 成功后直接
提交对应 kernel version 到 competition scoring。

- kernel：`intoxicatinglips/arc2-koushik-v1-uncovered-tail`；
- pushed version：`1`；
- push time：`2026-10-30T17:00:51Z` /
  `2026-10-31T01:00:51+08:00`；
- notebook SHA-256：
  `365e152b0d42c6279a9a45fea667967b430f0cefcb413b050707a6bed09006bd`；
- treatment：仅对 primary 完全无候选的 output 跑一次独立 TTT+DFS tail；
- tail cap：12 tasks；seeds：`31/211/47/31047`；
- 既有 attempt 不改变，异常 fail-open；
- preflight validator 全部通过，ARC2 full suite `43 passed`，model load-only
  通过；
- 首次状态检查不早于 `2026-10-30T18:00:51Z`，之后每 10 分钟检查。

本记录更新时尚未提交 scoring。

## 2026-10-31 03:24 Asia/Shanghai ARC3 H84 scoring submission

按用户“把已提交过 dev、尚未 scoring、最有把握的候选交上去”的明确指令，
已使用当日唯一 ARC3 scoring 名额。

- submission ref：`57815385`；
- candidate：`kaggle_kernels/arc3_adaptive_toolkit_click_guard`；
- kernel/version：
  `intoxicatinglips/arc3-adaptive-toolkit-click-guard` version `1`；
- notebook SHA-256：
  `4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee`；
- 远端 version 1 与本机 notebook 的 31 个 cell source canonical-exact；
- dev 已完整结束：10 局、mean RHAE `65.14`、57 层、3 个全胜局；
- 初始 scoring 状态：`PENDING`，提交后剩余名额 `0`。

`arc3-qwen-action-advisor` v8 虽然 dev 完整结束，但 31 次触发经过置信度与
证据门控后实际注入 `0` 次，不能作为有效 treatment；因此本轮选择可执行且
稳定的 H84 finalist，而不是 v8。

Receipt：
`arc-prize-2026-arc-agi-3/research/ARC3_SCORING_SUBMISSION_57815385_20261031.json`

## 2026-10-31 11:48 Asia/Shanghai ARC3 safe-arbiter v3 and goal-reset audit

版本级只读核对确认：

- safe-arbiter v3：`COMPLETE`；
- safe-arbiter v4：`CANCEL_ACKNOWLEDGED`。

v3 已完整产出，无需再重推 v4。其 dev 为 10 局 5 胜，mean RHAE `71.082`，
median `76.07`，完成 `59/72` 层，总动作 `2334`，耗时 `45m23s`。arbiter
实际检查 `323` 次，发生 `3` 次 high-confidence 替换、`0` 次错误。

历史 composite 控制组 mean 为 `46.594`，对应 `+24.488`、game bootstrap
95% `[+10.443,+39.130]`，层数 `46 -> 59`。但该控制不是同一 AGI Boys v83
无 arbiter 父本，因此不能把差值因果归给 arbiter，也不能把它当作 hidden
score 估计。

goal-reset 方向：

- 公开 500 局中，adaptive 60-else-120 覆盖 43 个未完成关卡和 13 个完成
  关卡；固定 120 为 33 和 7，说明自适应门控更针对长停滞，但增益仍未证明；
- exact-state 7 分支用相同 60 步前缀和本地 Qwen3-1.7B 验证；
- prompt-only reset 首动作分歧 `0/7`，净增关卡 `0`，棋盘变化率不变；
- 强制不同探针首动作分歧 `7/7`，棋盘变化率 `0.907 -> 0.971`，净增关卡
  仍为 `0`；
- 因此 `arc3_agi_boys_safe_arbiter_goal_reset` 标记为 held，不申请 dev。

同时修复了真实集成缺陷：system-effect bridge 在实例级覆盖
`_build_user_prompt`，此前后安装的 reset 文本可能被静默绕过。修复后真实
`ToolAgent` 组合审计通过，并验证第 60 动作使用 adaptive early 路径、reset
文本可见、只允许一个动作、batch 被拒绝。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_DEV_V3_RESULT_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_GOAL_RESET_SCHEDULE_AUDIT.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_GOAL_RESET_PROXY_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_ADAPTIVE_GOAL_RESET_DECISION_20261031.md`

## 2026-10-31 12:05 Asia/Shanghai ARC3 resume-context compaction

safe-arbiter v3 的 terminal 审计显示，未完成局主要受 45 分钟预算限制。每局
只记录到一次最终 request timeout，因此“连续超时后强制动作”无法回收有效
工作，暂不采用。

对 v3 三个慢局的 258 个完整 request 做了离线 prompt replay：

- 1,402 个 `resume` control message；
- 1,402 个重复且未变化的棋盘图像；
- control 字符占全部日志消息字符 `13.2%`；
- 估算 prompt token 可减少 `9.0%`；
- prompt 超过 100k token 的次数 `48 -> 20`；
- prompt 超过 80k token 的次数 `120 -> 89`；
- r11l 单局估算减少 `15.0%`，>100k prompt `20 -> 0`。

真实 harness audit 在 258 个 request 上精确删除 1,402 个 control message；
另外按 alternation repair 规则删除 115 个 trailing user opener，均由下一
次 invocation 重新生成。未发现意外 non-control 丢失或 orphan tool result；
5,012 个 assistant tool call 保留。

新组件：

- candidate：
  `kaggle_kernels/arc3_agi_boys_safe_arbiter_resume_prune/`；
- kernel：
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-resume-prune`；
- notebook SHA-256：
  `63d87f08f7584b60fa754e28a54a4711ecc0e1c01a5fb3fd53cf9cad6f7e0fc7`；
- 唯一配置变化：`ARC3_PRUNE_CONTROL_CONTEXT=1`；
- 状态：`component_validated_not_dev_ready`。

尚未 push、dev 或 scoring。离线 replay 只能证明可删除的上下文压力和结构
完整性，不能证明 production model 的动作选择不变或线上分数提升，因此
不申请 dev。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_RESUME_CONTEXT_REPLAY_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_RESUME_PRUNE_RUNTIME.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_RESUME_PRUNE_COMPONENT_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_RESUME_PRUNE_PUBLIC_EVIDENCE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_RESUME_CONTEXT_IMPROVEMENT_PLAN_20261031.md`

## 2026-10-31 12:35 Asia/Shanghai ARC3 Qwen advisor safe gate

重新审计了已有的 H87 active-advisor dev。v7 是本项目少有的“真实机制已运行”
treatment：

- control mean RHAE `65.144`；
- v7 mean RHAE `77.183`，paired delta `+12.038`；
- score `5胜/4平/1负`，层数 `60 -> 61`；
- 498 次 advise、43 次 trigger、27 次 inference、23 次注入（含 cache）、
  0 错误；
- `tu93` 层数 `8 -> 5`，因此硬门禁失败。

将 v7 的 27 条 advisor artifact 与 exact event state 回溯匹配：

- 21 条唯一匹配，其中 13 条为 accepted；
- `tu93` 6 条、`sb26` 6 条、`sc25` 1 条；
- `tu93` 两条建议分别为 `RIGHT`、`LEFT`，其相同 action 在当前 evidence
  window 内已经明确出现过 `game_over`；
- 使用 margin `0.3` + no-op/game_over evidence veto + 单 control skip 后，
  2/13 保留：`sc25` 1、`tu93` 早期 1；`sb26` 6 条单 control 全部跳过，
  两条 game-over repeat 被 veto。
- 13 条 accepted 中只有 6 条推荐动作真正出现在下一次 analysis batch；
  margin/evidence gate 后保留其中 1 条：`tu93` 早期一条；两条被跟随的
  game-over repeat 均被 veto。

同时发现两个真实缺陷：

1. runtime game key 取父目录名，所有游戏通常都被记成 `artifacts`，导致预算、
   cooldown、cache 和指标串游戏；
2. advisor cache 未包含 game id，相同棋盘可跨游戏复用错误建议。

新候选：

- `kaggle_kernels/arc3_qwen_advisor_safe_gate/`；
- kernel：`intoxicatinglips/arc3-qwen-advisor-safe-gate`；
- notebook SHA-256：
  `e7346cdf50799fdcd15c803fe0a00acac1abff52c3427b714d4550fc33961608`；
- game id 从 runtime state 文件名解析，并进入 cache key；
- evidence veto：`noop`、`game_over`；
- margin `0.3`；单一 control 空间不做不可定义的 margin 拒绝；
- 每局 3 次、每层 2 次、12 秒 cooldown；
- 状态：`local_gate_validated_not_dev_ready`。

静态 validator 与 7 个 advisor 单测通过，包括跨游戏指标隔离和单 control
接受。尚未 push、dev 或 scoring；game-over 去除后的反事实分数仍未测量，
因此不申请 dev。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_H87_QWEN_ADVISOR_GATE_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_H87_QWEN_SAFE_GATE_CANDIDATE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/experiments/plans/arc3_qwen_advisor_safe_gate_matched.json`

## 2026-10-31 12:50 Asia/Shanghai ARC3 safe-arbiter + Qwen router

为避免 tree 与 Qwen 两个 advisor 在同一停滞状态给出冲突建议，构建了按置信度
分层路由的复合候选：

```text
tree margin >= 0.25 -> tree safe-arbiter 主导
tree margin <  0.25 -> Qwen safe advisor 才可介入
```

Qwen 仍保留 no-op/game_over evidence veto、margin `0.3`、单 control skip、
每局/每层调用上限，以及 game-scoped cache。

真实 AGI Boys `ToolAgent` 组合审计通过：

- tree、safe-arbiter、Qwen 三者依次安装；
- 高 tree margin 时 tree prior 注入、Qwen 被跳过；
- 低 tree margin 时 Qwen 推理并注入一次；
- tree 高置信度 action replacement 仍将 `UP` 改写为 `LEFT`；
- Qwen `tree_confidence_skips=1`、`inferences=1`、`injected=1`、errors=0。

进一步做了真实 H87 v7 路由重叠审计：13 条 exact accepted Qwen 决策与整局
唯一一次 tree high-confidence 动作（`ar25` action 18）完全不重合。因此分层
路由不会压掉这些已经观测到的 Qwen 介入，同时会额外保留 tree override。

候选：

- `kaggle_kernels/arc3_safe_arbiter_qwen_router/`；
- kernel：`intoxicatinglips/arc3-safe-arbiter-qwen-router`；
- notebook SHA-256：
  `67b09ca151d314330423cfa8fd8107d2db6d42ac85d904effab6685e930dad52`；
- advisor source SHA-256：
  `48967c816c558f7d7338821a684fb0ef0eb48ceab36ac6a8946b4e12c092d577`；
- 状态：`composite_validated_not_dev_ready`。

组件各自有证据，但组合轨迹未在 production model 上跑过，因此依然没有
push、dev 或 scoring。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_QWEN_ROUTER_RUNTIME.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_QWEN_TREE_ROUTING_OVERLAP_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_QWEN_ROUTER_20261031.md`
- `arc-prize-2026-arc-agi-3/research/experiments/plans/arc3_safe_arbiter_qwen_router_matched.json`

## 2026-10-31 13:05 Asia/Shanghai ARC3 Qwen attribution rejection

对 H87 v7 与无 advisor 的 H84 控制组做了相同 board/level 的下一批动作
对照，结果否定了此前的 advisor 因果归因：

- 13 条 exact accepted Qwen 决策中，6 条能找到 same-board control state；
- 5 条有可比较的 v7 下一批动作；
- 这 5 条中，v7 的第一个动作全部与控制组相同；
- 其中 4 条推荐被 v7 实际跟随，但这 4 条本来也是控制组在相同状态的首动作；
- observed causal action divergence = 0。

因此 H87 v7 的 aggregate `+12.038` 不能归因给 Qwen advisor，至少在上述
exact matched states 上没有任何行为改变证据。此前关于 game-over veto 的
“修复收益”也不能成立：v7 即使去掉 advisor 文本，大概率仍会选择同样动作。

决策：

- `arc3_qwen_advisor_safe_gate`：
  `rejected_attribution_no_behavioral_divergence`；
- `arc3_safe_arbiter_qwen_router`：
  `held_after_qwen_attribution_rejection`；
- tree safe-arbiter 的独立证据仍保留，但 Qwen/router 不能作为 dev 理由。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_QWEN_BEHAVIORAL_EFFECT_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_QWEN_BEHAVIORAL_EFFECT_20261031.md`

## 2026-10-31 12:28 Asia/Shanghai ARC3 H84 scoring result 22.47

用户报告 `ARC3 Adaptive Toolkit Click Guard - Version 1`（submission
`57815385`）已完成评分，public score `22.47`。这是完整评分，不是零分或
启动失败，但明显低于：

- memory-v3 `30.23`（`-7.76`）；
- nonregressive composite `27.83`（`-5.36`）；
- D-prime `25.78`（`-3.31`）；
- adaptive-floor `23.40`（`-0.93`）。

该候选同一次 dev 为 mean RHAE `65.144`、57 层、3 胜；hidden public score
比 dev mean 低 `42.67`，再次证明十局 public dev 只能验证链路，不能作为
hidden score 选择器。

更关键的是，H84 在最近的同 10 局 dev 对照中也没有净收益：

- H84 mean RHAE `65.14`，memory-v3 startup control `67.49`，
  delta `-2.35`；
- H84 完成 `57` 层，control 完成 `58` 层，delta `-1`；
- 双方均为 `3` 个 full-game wins；
- 配对结果为 `2胜 / 6平 / 2负`；
- `r11l` 少 3 层（`-57.14` 分），`sc25` 少 1 层（`-29.65` 分）；
- 增益集中在 `tu93`（`+20.28`）和 `vc33`（`+43.04`），不足以抵消损失。

行为审计更重要：toolkit 虽报告 `installed=true`、8 tools，但十局 dev 的
assistant tool-call 中，`scene`、`route`、`bounded_search`、`check_model`、
`follow_plan`、`solve_toggle` 均为 `0` 次实际调用；click-coordinate guard
也没有拒绝事件。实际大量使用的是基础 `board()`（11,887 次）和
`notes`（3,663 次）。因此本次没有证据把收益或损失归给高级 toolkit 或
click cap；更不能在此基础上继续叠加 helper。

决策：

- H84 adaptive-toolkit-click-guard：
  `online_rejected_as_finalist`，不再原样提交或继续加机制；
- 之后不能仅凭“remote dev 完成、产出 submission.parquet、10 局总分为正”
  选 finalist；必须先看最近同面板 control 的 paired delta、level wins、full
  wins 和低尾局，不能拿不同面板或不同时期的 dev mean 代替；
- memory-v3 `30.23` 仍是本项目最强 observed online baseline；
- safe-arbiter v3 保留为 dev-complete 候选，但 `71.082` 本身不足以晋级；
  下一步必须先证明三次 action replacement 在多步受控续走中具有实际优势，
  并建立可信 exact control；
- v4 仍保持取消，不重推。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_SCORING_ADAPTIVE_TOOLKIT_CLICK_GUARD_22_47_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_SCORING_ADAPTIVE_TOOLKIT_CLICK_GUARD_22_47_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_SCORING_SUBMISSION_57815385_20261031.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_H84_CONTROL_DEV_EVAL.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_MEMORY_V3_ADAPTIVE_FLOOR_MATCHED_DEV_RESULT_20261029.md`

ARC3 侧同时重新确认：

- H84 click guard `22.47` 保持 `online_rejected_as_finalist`，禁止原样重提；
- AGI Boys v83 exact23 静态验证全部通过，notebook SHA-256
  `b9d357bbda90da8190d4bb778b352db0d40334b816ffcd0f2a1de561775c78a9`；
- v83 startup-safe 仅改 cell `4` 和 `20`，outcome-independent 静态契约全部
  通过，notebook SHA-256
  `6939912fb8f202af9b1222710e27c7c7e466160c76d68c91a5ffc2eca7fb25c3`；
- ARC3 完整回归：`785 passed, 6 subtests passed`；
- worker admission 和 cold-start 仍只能由线上验证，当前没有 dev 请求。

## 2026-10-31 12:50 Asia/Shanghai ARC3 safe-arbiter breakthrough gate

safe-arbiter v3 的三次真实替换已完成 exact native-engine fork 审计：

- `sc25` action 2，`UP -> RIGHT`：相同续走在 1 步后完全汇合；
- `ar25` action 22，`SPACE -> RIGHT`：recorded suffix 下 replacement 到 6 层，
  requested 停在 1 层；但该 suffix 本身是在 `RIGHT` 之后生成的；
- `sc25` action 54（不是数组下标 55），`LEFT -> UP`：相同续走 4 步后完全
  汇合。

逻辑状态、score/level、terminal、action count 等联合审计表明，三次 fork
都能在每侧至多 2 个额外动作内重新汇合；`ar25` 的轨迹差不是不可逆能力差。

把审计扩展到当前全部 231 个 public event files、31,902 个动作后，严格满足
production arbiter 条件的只有 13 个状态，且全部在 `ar25` level 2，占全部
动作的 `0.041%`。其中 1 个已在 v3 实际触发，其余 12 个全部满足：

```text
UP then RIGHT == RIGHT
```

即 fallback 只是删除一个冗余 `UP`，最多节省 1 个动作。即使全部机会均命中，
总动作减少也只有约 `0.041%`，不足以构成下一次 dev 所需的突破。

本地 Qwen3-1.7B LoRA 作为独立续走策略时三例全部平局，但该模型在 32 步内
退化为重复上一动作，因此不能作为支持 arbiter 的证据。

单次有界公开区抽查：

- `heliosli/...win-gold`：`32.60`；
- `vickyfym/arc-agi-3-lalalia-final`：`33.94`；
- AGI Boys v83 历史已知 best：`35.35`。

完整 score 枚举超时一次，已停止，不轮询。`vickyfym` 源码还明确报告 prompt
压缩与 10->12 streams 在 hidden 上损失约 7–8 分，进一步支持保守 baseline。

决策：

- safe-arbiter v3：
  `dev_complete_insufficient_effect_for_next_dev`；
- 不再为单独的 safe-arbiter、小 guard、额外 helper 或 immediate-effect-only
  arbiter 申请 dev；
- 下一次 dev 前必须出现覆盖面明显更大的机制，或可测的整局 wall-clock
  收益，并有 exact control、多 pass 和 game-level non-loss 证据。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_BREAKTHROUGH_GATE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_V3_REPLACEMENT_FORK_AUDIT_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_MINED_REPLACEMENT_FORKS_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_SAFE_ARBITER_QWEN_BRANCH_POLICY_20261031.md`

## 2026-10-31 13:37 Asia/Shanghai ARC3 short-horizon recovery pilot

启动账本中此前 deferred 的 `2–5 step recovery/progress labels`：

- 预注册：game-disjoint 5-fold、MDE `+0.05`、必须胜过 repeat-last、
  game-cluster 下界 >0、至少 7 局为正、30 分钟成本上限；
- 首版 pilot 出现 post-action successor-board feature leakage，虚高的
  top-1 `62.69%` 已撤销并标记 `INVALIDATED`；
- 严格 pre-action-only 重跑：67 groups、307 candidates、12 games；
  OOF top-1 `47.76%`，random `29.18%`，repeat-last `50.75%`；
  no-action-one-hot ablation 恰为 `50.75%`；
- 完整 `offsets=2,4,8`、extra depth 4 达到 `30m30s`，超过预注册 30 分钟
  上限后终止，partial run 不作证据。

决策：

- 短程 recovery ranker：`rejected_first_pilot`；
- 不集成、不训练 adapter、不申请 dev；
- 后续若要重启，必须继续满足 pre-action-only、胜 repeat-last、action
  ablation 保留、成本上限和独立 OOD 五项门禁。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_SHORT_HORIZON_RECOVERY_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_SHORT_HORIZON_ROUTE_RECOVERY_PREACTION_PILOT_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_SHORT_HORIZON_ROUTE_RECOVERY_LEAKY_PILOT_20261031.md`

## 2026-10-31 13:45 Asia/Shanghai ARC3 rich recovery features rejected

在无泄漏 recovery 数据上追加纯事前对象/关系特征：

- connected components、size/color bins、bbox；
- horizontal/vertical/180/transpose symmetry；
- HUD/interior occupancy；
- 最近 8 次 observed action/effect；
- candidate-specific prior noop/interior/change statistics。

game-disjoint OOF 结果与 repeat-last 完全持平：

- top-1 `50.75%`；
- repeat-last `50.75%`；
- game W/T/L vs repeat-last `0/12/0`；
- cluster bootstrap 95% `[0,0]`；
- no-action-one-hot ablation 仍为 `50.75%`。

决策：

- `arc3-route-recovery-rich-preaction-features`：
  `rejected_ties_repeat_last`；
- 关闭当前 tabular short-horizon ranking 线；
- 后续除非更换标签/策略目标，否则不再做同类特征或树模型微调；
- 不训练 adapter、不集成、不申请 dev。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_ROUTE_RECOVERY_RICH_FEATURES_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_ROUTE_RECOVERY_RICH_FEATURES_20261031.json`
- `arc-prize-2026-arc-agi-3/research/experiments/plans/arc3_route_recovery_rich_features_prereg.json`

## 2026-10-31 13:45 Asia/Shanghai ARC3 reset-retry plan similarity audit

扫描当前 231 个 public event files，共 1,243 个 attempt，找到 126 对
same-level、reset-separated retry：

- next-attempt success `63.49%`；
- first-action same `69.05%`；
- first action same 时下一 attempt 成功 `64.37%`；
- first action changed 时为 `61.54%`；
- high-similarity 轨迹成功 `64.44%`；
- low-similarity 轨迹成功 `62.96%`。

因此“RESET 后强制换首计划”没有证据支持，反而会阻断大量本来成功的相同
重试。`wa30` 的 6 对长前缀重试成功率仅 `16.7%`，但样本过小且只覆盖一局，
不能成为 hidden 规则。

决策：

- `arc3_reset_retry_plan_change_rule`：
  `reject_global_plan_change_rule`；
- 不创建 candidate，不申请 dev。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_RESET_RETRY_SIMILARITY_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_RESET_RETRY_SIMILARITY_20261031.json`

## 2026-10-31 13:57 Asia/Shanghai ARC3 production action-twin gate

为判断能否训练 Qwen 行为孪生体作为本地反事实评测器，先用强表格模型做
低成本准入：

- 231 个 public production event files；
- 14,009 个原始 keyboard state；
- 去重后 10,452 个 state signatures；
- 14 个 games 做 game-disjoint 5-fold。

结果：

- model top-1 `47.21%`；
- repeat-last `63.93%`；
- game W/T/L vs repeat-last `1/0/13`；
- mean game delta `-11.90pp`；
- cluster bootstrap 95% `[-31.87pp,-3.34pp]`。

唯一正局 `sb26` 不足以抵消系统性退化。

决策：

- `arc3-production-action-twin-gate`：
  `rejected_below_repeat_last`；
- 不训练 Qwen LoRA 行为孪生体；
- 不使用 learned action classifier 作为本地反事实 policy；
- 不创建 candidate、不申请 dev。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_PRODUCTION_ACTION_TWIN_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_PRODUCTION_ACTION_TWIN_GATE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_PRODUCTION_ACTION_TWIN_GATE_20261031.json`

## 2026-10-31 14:08 Asia/Shanghai ARC3 completion-hazard rejected

使用 231 个 production event files，每 20 个动作采样后续是否还能新增层级：

- 1,600 个 game-disjoint samples；
- positive rate `85.69%`；
- 最小 score/level/actions 基线 AUC `0.7024`；
- rich board/dynamics 模型 AUC `0.4814`；
- AUC delta `-0.2209`；
- game W/T/L `3/1/11`；
- cluster bootstrap 95% `[-0.2336,-0.0166]`。

额外 board/action dynamics 特征系统性破坏完成预测信号。

决策：

- `arc3-production-completion-hazard`：
  `rejected_below_baseline`；
- 不基于该模型构建 scheduler；
- 不用它驱逐、降权、RESET 或终止任何 game；
- 不创建 candidate、不申请 dev。

现有日志中的 completion hazard 路线关闭。后续 scheduler 若重启，必须依赖
新的反事实 outcome 标签或 production telemetry，而不是继续换特征模型。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_PRODUCTION_COMPLETION_HAZARD_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_PRODUCTION_COMPLETION_HAZARD_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_PRODUCTION_COMPLETION_HAZARD_20261031.json`

## 2026-10-31 14:16 Asia/Shanghai ARC3 public score ranking

一次 `scoreDescending` CLI 查询并按分数抽查前五项：

| Public score | Kernel |
|---:|---|
| **35.35** | `romantamrazov/the-agi-boys-i-am-better` |
| 34.30 | `dfranzen/arc-agi-3-milestone-2-solution` |
| 33.94 | `vickyfym/arc-agi-3-lalalia-final` |
| 33.78 | `yongjiehishi/arc3-duck-lab-t06` |
| 33.59 | `evgendvorkin/arc-3-checkedplan-sc25-47-6-tu93-22-2` |

AGI Boys v83 仍是可访问公开 notebook 的最高分来源。未发现更高分 checked-plan、
memory、D-prime 或 merge 方案超过它。该证据支持继续以 v83 为冻结 control，
但不构成 hidden-score 估计，也不授权 push/dev/scoring。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_PUBLIC_SCORE_RANKING_20261031.md`

## 2026-10-31 14:24 Asia/Shanghai ARC3 parametric tree OOD safety

在 parametric-25 seed `10000`（evaluation-only，未参与训练）上：

- 25 games、334 个 verified-route checkpoints、offsets `2/4/8`；
- immediate gameplay-effect top-1 `96.41%`、top-2 `98.50%`；
- route action effect `100%`；
- high-confidence 不同动作 `166` 个；
- actual route fork 成功 `100%`；
- tree replacement route fork 成功仅 `1.81%` (`3/166`)。

这说明 immediate-effect 分类很好，但“board changed”不是“goal progress
safe”。safe-arbiter 在当前 OOD 路线上不安全：

- `arc3-agi-boys-tree-effect-safe-arbiter`：
  `held_route_unsafe_ood`；
- 不因 96% immediate-effect 或 v3 dev score 申请 dev；
- 若恢复 tree 方向，必须加短程 progress/safety gate，不能再单独用
  immediate-effect margin。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_PARAMETRIC_TREE_OOD_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_PARAMETRIC_TREE_OOD_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_PARAMETRIC_TREE_OOD_20261031.json`

## 2026-10-31 15:05 Asia/Shanghai ARC3 budget sensor: validated, prompt rejected

本轮完成了“动作预算边条”从检测到本地闭环验证的全链路：

- parametric-25 三个 seed、75 个 game-seed 中检测到 54 个 route counter；
- 53 个通过同级重复动作耗尽到 `GAME_OVER` 确认；
- 唯一未按零值确认的是 `2d8d` 变体，其边条稳定停在 10 像素底座；
- 整体 remaining-action MAE `0.799`，`96.15%` 误差不超过 1 步；
- confidence `>=0.75` 时 MAE `0.663`，`98.65%` 误差不超过 1 步。

公开日志 prospective 扫描：

- 1,186 个至少 5 帧的 attempt；
- 61 个首次低预算触发，占 `5.14%`；
- 31 个随后 `GAME_OVER`；
- 触发时中位数剩余 `9` 步；
- 触发后相邻动作 exact-repeat rate `0.509`。

随后建立 `datasets/arc3_public_low_budget_v1/`：

- 393 个低预算状态，188 个唯一 exact state；
- 6 个 public games；
- 0 replay error、0 probe error；
- training allowed=false。

闭环 prompt 对照：

- base Qwen3-1.7B：base/neutral/urgent 均 `0/18` 完成，
  budget-fact `1/18`；
- 唯一正例为 `ar25` level 6 剩余 6 步，budget-fact 选择
  `DOWN, DOWN, DOWN` 并完成；
- 微调 action advisor：四臂均 `2/18`，轨迹完全一致，预算提示零行为效果。

决策：

- 视觉预算传感器保留为只读 observability component；
- 静态 prompt-only budget reminder 关闭；
- 不创建 candidate，不申请 dev；
- 只有未来把它们做成 active rule，并在 matched multi-step panel 上同时
  提升 level completion、且无低尾回归时，才重新进入候选池；
- 不得把 gauge 的“非零终点”硬编码成失败。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_BUDGET_SENSOR_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_BUDGET_SENSOR_AUDIT_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_BUDGET_SENSOR_PUBLIC_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_BUDGET_ROLLOUT_QWEN_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_BUDGET_ROLLOUT_ADVISOR_QWEN_20261031.md`

## 2026-10-31 15:10 Asia/Shanghai ARC3 AGI Boys solved-memory v3 frozen

新增了一个干净的单变量候选：

- kernel：`intoxicatinglips/arc3-agi-boys-solved-memory-v3`
- notebook SHA-256：
  `4e21b26d58fd1fa34e13e34d50e22a8a601c3ad03153128b922459c92bd94a27`
- control：`intoxicatinglips/arc3-agi-boys-public-control`
- public lineage：AGI Boys v83，历史 public `35.35`。

该候选相对 control 只改变 cell `0`（身份）和 cell `30`（默认 profile
`agi_control -> v3`），其余 43 个 cell source 完全一致。`v3` 只启用
solved-level memory，action prior、evidence loop、episodic memory、
hypothesis、prediction gate、runtime postprocess、phase/tool/epistemic
各层均关闭；模型、调度器、并发、prompts、vision 和 guards 不变。

公开 family 证据为 solved-memory submissions `31.46/35.79/33.94`，但
不是这个 exact AGI Boys 组合的结果。此前 memory-v3 online `30.23` 也说明
hidden transfer 仍不确定。

本地验证：

- 45/45 cells accounted；
- 仅 cells `[0,30]` 改变；
- memory module byte-exact，installer 恰出现一次；
- metadata private/offline/RTX/BYOD pinned；
- notebook `673191` bytes；
- no submit call、nbformat valid；
- focused tests `15 passed`；
- full isolated regression `785 passed, 6 subtests passed`；
- validator 全过。

状态：

- `held_public_memory_family_within_noise`；
- 未 push、未 dev、未 scoring；
- 继续保持用户门禁，不因单一 memory profile 立即索取 dev；
- 若之后明确选择，必须以 `arc3_agi_boys_public_control` 做同面板
  matched control，并优先看 levels/full wins 不退化。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_SOLVED_MEMORY_V3_CANDIDATE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_SOLVED_MEMORY_V3_VALIDATION.json`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_solved_memory_v3/candidate_manifest.json`

## 2026-10-31 15:22 Asia/Shanghai ARC3 relational goal transfer rejected

为给 tree replacement 增加 route-safe progress signal，审计了从已通过关卡
自动推断、并迁移到下一关的 observable goal predicates：

- 25 个 exact public optimal routes；
- 5,502 个 pre-action frames；
- 183 个 level boundaries；
- 0 replay errors；
- 只用同游戏前序 levels 训练，要求至少 2 boundaries + 11 negatives；
- 在 untouched next level 上验证。

比较三类特征：

| Family | candidates | candidate exact | targets any exact | successful games |
|---|---:|---:|---:|---:|
| static 35 | 69 | 92.75% | 10 | 2 |
| relational 1,428 | 993 | 33.54% | 25 | 7 |
| combined 1,463 | 1,062 | 37.38% | 25 | 7 |

关系特征确实扩大了跨游戏覆盖，但候选精度低，而且没有任何 target-valid
方法从大量 history-perfect predicates 中选出正确那一个。静态特征的高
precision 仍只集中在 `ls20`、`sb26`。

决策：

- `arc3-relational-threshold-goal-transfer`：
  `rejected_for_route_safety`；
- 不用 blind one-feature thresholds 作为 safe-arbiter 的 progress gate；
- 不继续增加同族特征、不创建 candidate、不申请 dev；
- 不否定 model-authored semantic predicates；只否定自动阈值综合。

未来若要重启，必须同时满足语义约束、leave-one-prior-level-out、至少五局
成功、高 candidate precision，以及不依赖 target 的选择规则。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_GOAL_RELATIONAL_TRANSFER_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_GOAL_RELATIONAL_TRANSFER_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_GOAL_RELATIONAL_TRANSFER_20261031.json`

## 2026-10-31 15:30 Asia/Shanghai ARC3 exact negative memory rejected

为验证 open memory idea `record of what was tried and what it did`，关联了
request-token drops 与 exact event outcomes：

- 24 个完整 run dirs；
- 25,118 个 actions；
- 276 个 abrupt context cuts；
- 189 个 game traces；
- state identity 去除外圈 4 像素 HUD；
- action identity 包含精确 MOUSE 坐标。

只统计真正可自动执行的负记忆机会：同一 exact state/action 先前 confirmed
no-op，之后跨 context cut 再次执行。

结果：

- exact noops `798`；
- repeated state/actions `1,157`；
- repeats of refuted state/actions `17`；
- post-cut refuted repeats **`1`**；
- opportunity rate **`0.00398%`**；
- 唯一机会重复后 `GAME_OVER`，没有完成 level。

决策：

- `arc3-exact-post-cut-negative-memory`：
  `rejected_sparse_exposure`；
- 不创建 candidate、不申请 dev；
- exact no-op 类问题继续由现有 guard/cycle-breaker 路线处理；
- 更广义的 semantic “refuted belief” memory 仍 open，但它需要
  model-authored facts 与 prompt compliance，无法用本次 exact 机制代替。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_NEGATIVE_MEMORY_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_NEGATIVE_MEMORY_EXPOSURE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_NEGATIVE_MEMORY_EXPOSURE_20261031.json`

## 2026-10-31 15:42 Asia/Shanghai ARC3 shallow goal trees rejected

在单特征 goal transfer 失败后，预注册并测试了 depth-1/2/3/4 decision trees：

- 只用同游戏前序 levels；
- 至少 2 boundaries + 11 negatives；
- 下一关完全留出；
- 特征族为 static 35、relational 1,428、combined 1,463；
- promotion gate：prior-exact >=80%、mean target AUC >=0.75、至少 8 局
  AUC>=0.75、target exact >=0.50。

最佳覆盖结果：

| Family/depth | Prior-exact | Mean AUC | AUC>=.75 | Top1 | Exact | Games AUC>=.75 |
|---|---:|---:|---:|---:|---:|---:|
| static/2 | 20/128 | 0.795 | 12 | 10 | 10 | 3 |
| relational/1 | 35/128 | 0.773 | 20 | 17 | 17 | 8 |
| relational/2 | 64/128 | 0.736 | 32 | 21 | 21 | 10 |
| combined/2 | 65/128 | 0.728 | 33 | 21 | 21 | 11 |

树更深只会增加对历史数据的拟合，未提高目标关的排序质量。

决策：

- `arc3-shallow-goal-tree-transfer`：`rejected`；
- 不用来作为 safe-arbiter progress gate，不定义 completion/route safety；
- 停止 blind automatic goal-feature synthesis；
- 不创建 candidate、不申请 dev；
- 后续 goal 路线只能是语义受约束、model-authored、且经过
  observed-history 与 untouched-target double gate 的 predicate。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_GOAL_TREE_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_GOAL_TREE_TRANSFER_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_GOAL_TREE_TRANSFER_20261031.json`

## 2026-10-31 15:50 Asia/Shanghai ARC3 AGI Boys exact23 control frozen

发现此前所有 AGI Boys 派生的候选都使用 45-cell 扩展 notebook，而历史
`35.35` 来自原始 23-cell v83。禁用 optional modules 并不等于去掉它们的
启动与执行开销，尤其 v83/v86 已经证明同一 source 也可能因冷启动而变成
`0.00`。

因此新增高保真控制：

- kernel：`intoxicatinglips/arc3-agi-boys-v83-exact23`
- directory：`kaggle_kernels/arc3_agi_boys_v83_exact23/`
- notebook SHA：
  `b9d357bbda90da8190d4bb778b352db0d40334b816ffcd0f2a1de561775c78a9`
- bytes：`594,829`
- original v83 source SHA：
  `8221f1e64ad7d4c8b3ecbbcbd83f68c9469707246484b0bbcaa5254da809905e`
- canonical 23-cell source SHA：
  `fd2aacbce9d12da74fc884fbf52f49a1b982aa22980226222b46fa2af3b9ef49`
- historical public：`35.35`

仅移除 outputs、execution counts 和 papermill metadata；23 个 cell source
逐字一致。harness patch、setup_env、模型、serving、prompt、vision、
scheduler、runner 与 diagnostics 均未改变。

验证全部通过：

- 23/23 cell source exact；
- canonical source hash exact；
- setup_env exact；
- nbformat valid；
- private/offline/RTX；
- under 1MB。

状态：

- `held_exact_public_reproducibility_control`；
- 这是未来 AGI Boys dev 的 preferred control，不应继续把 45-cell 扩展版
  当作“exact public”；
- 它不是新涨分机制，且 v86 cold-start failure 风险仍在；
- 未 push、未 dev、未 scoring。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_EXACT23_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_EXACT23_VALIDATION.json`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_v83_exact23/candidate_manifest.json`

## 2026-10-31 16:00 Asia/Shanghai ARC3 AGI Boys exact23 + startup safe frozen

基于 exact23 新增了只处理部署左尾的 matched treatment：

- kernel：`intoxicatinglips/arc3-agi-boys-v83-startup-safe`
- directory：`kaggle_kernels/arc3_agi_boys_v83_exact23_startup_safe/`
- notebook SHA：
  `6939912fb8f202af9b1222710e27c7c7e466160c76d68c91a5ffc2eca7fb25c3`
- bytes：`597,286`
- control：`arc3-agi-boys-v83-exact23`

只改变 cell `4` 和 `20`：

- server startup timeout `720 -> 3300s`；
- HTTP retry initial `900 -> 3300s`；
- gateway wait `600 -> 3600s`；
- game-list retry 5 次；
- live start RESET retry 4 次；
- 按原提交 deadline 对 per-game runtime 做上限保护。

harness patch、模型、draft、serving、prompt、vision、scheduler formula、
ten-stream concurrency、memory、guards、action policy 与 benchmark mechanics
均不变；offline dev 路径不变。

这是目前最干净的 startup A/B：exact23 control vs exact23+submission
reliability。它针对已观察到的同 source 冷启动 `0.00` 左尾，而不是 gameplay
机制。由于本地无法证明 worker admission/cold-start 恢复，且 healthy path
不应改变分数，状态保持：

- `held_startup_reliability_treatment`；
- 未 push、未 dev、未 scoring。

ready-time 证据：31 个不同观测值，min `514s`、median `1357s`、
max `2479s`；`26/31` 超过原 `720s`，并有一条真实的 720s early-release
deadline。`3300s` 覆盖观测最大值并保留约 `821s` 余量。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_V83_STARTUP_SAFE_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_AGI_BOYS_V83_STARTUP_SAFE_VALIDATION.json`
- `arc-prize-2026-arc-agi-3/kaggle_kernels/arc3_agi_boys_v83_exact23_startup_safe/candidate_manifest.json`
- `arc-prize-2026-arc-agi-3/research/ARC3_STARTUP_READY_DISTRIBUTION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_STARTUP_READY_DISTRIBUTION_20261031.json`

## 2026-10-31 16:20 Asia/Shanghai ARC3 stuck-state autonomous scouting rejected

在 repeated state / previous no-op 的 3,159 个 public trigger 上，从 exact
pre-action state 对所有 primitive alternatives 做反事实探测：

- 2,054 个 unique scoped states；
- 1,405 个至少存在 safe effective action，占 `68.4%`；
- 1,218 个存在 safe novel-state action，占 `59.3%`；
- 0 probe errors；
- immediate level completion 为 0。

单动作可实现策略：

| Policy | States | Safe effective | Safe novel | Game over |
|---|---:|---:|---:|---:|
| cycle next | 1,413 | 1,323 | 684 | 11 |
| least frequent level | 1,413 | 1,314 | 780 | 12 |
| least recent | 1,413 | 1,314 | 804 | 11 |
| tree top-1 | 1,017 | 1,002 | 367 | 5 |
| tree top-1 margin>=.25 | 633 | 628 | 225 | 4 |

immediate safety 很高，但 route match 很低：

- cycle next `45/270 = 16.7%`；
- least recent `31/270 = 11.5%`；
- tree top-1 high-margin `9/86 = 10.5%`。

这意味着“棋盘发生变化”或“进入 novel state”仍不是 goal progress。相同可见
board 可能隐藏 counter/inventory/cooldown/goal。

决策：

- `arc3-stuck-state-autonomous-scouting`：
  `rejected_autonomous_scouting_override`；
- 不自动替换 repeated/no-op 动作；
- 不把 high-margin tree 用作 safe-arbiter；
- 不创建 candidate、不申请 dev；
- scouting 仅保留为 model-directed hypothesis test 的上界证据。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_STUCK_SCOUTING_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_STUCK_SCOUTING_ALTERNATIVES_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_STUCK_SCOUTING_ALTERNATIVES_20261031.json`

## 2026-10-31 16:35 Asia/Shanghai ARC3 stuck-novel learned ranker rejected

构建了 game-disjoint learned scouting ranker：

- 231 public event files exact replay；
- 2,054 unique repeated/no-op states；
- 944 个具备完整候选动作标签的评估状态；
- 14 games、5 个 game-disjoint folds；
- 特征为纯动作前对象/颜色关系、动作 identity 和近期 history；
- label：safe visible action 且进入当前 level 未见状态。

结果：

| Arm | safe effective | safe novel | immediate death | route match |
|---|---:|---:|---:|---:|
| learned | 94.60% | **64.41%** | 0.32% | **10.00%** |
| least-recent | 94.60% | 56.57% | 0.64% | 9.23% |

配对 safe-novel：`165胜 / 688平 / 91负`，均值 `+7.84pp`，未达到预注册
`+10pp` 门槛。更重要是 route match 仍只有 `13/130 = 10%`。

决策：

- `arc3-stuck-novel-ranker`：`reject_stuck_novel_ranker`；
- 不自动覆盖动作、不作为 progress/route-safety signal、不与 safe-arbiter
  组合；
- 不创建 candidate、不申请 dev；
- 泛化 novelty 确实存在，但 novelty 不是 goal progress；
- 后续自动化必须增加 semantic goal verification 或 closed-loop outcome
  evaluation，不能继续加 novelty classifier。

证据：

- `arc-prize-2026-arc-agi-3/research/ARC3_STUCK_NOVEL_RANKER_DECISION_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_STUCK_NOVEL_RANKER_20261031.md`
- `arc-prize-2026-arc-agi-3/research/ARC3_STUCK_NOVEL_RANKER_20261031.json`

## 2026-10-31 16:10 Asia/Shanghai ARC2 cross-pool selector held

将 Koushik-lineage 的 Astra control 与两个独立 NVARC seed candidate pools
合并做离线审计。120 tasks / 172 outputs 上，control 为 `27.778`：

- seed0 oracle `38.333`，比 control 多 19 outputs；
- seed1 oracle `34.583`，多 11 outputs；
- 两 seed union oracle `41.667`，多 23 outputs。

候选选择规则结果：

- seed0 top-1 直接替换：`30.694` / `+2.917`，但 1 个正确输出丢失；
- directional cross-seed support：两个方向均为 `29.028` / `+1.250`，
  零公开输出损失；
- 双 seed top-1 一致：`28.194` / `+0.417`，仅新增 `7ed72f31_0`；
- 双 seed top-3 + local second-pass top-2：`29.861` / `+2.083`，
  新增 `7ed72f31_0`、`800d221b_0`、`b5ca7ac4_0`，零公开损失；
- 该强规则修改 17 个 outputs，其中仅 3 个已知正确；bootstrap
  `[0.000, 5.000]`；
- 对 top-k 做 task-disjoint nested 选择后，从 full-panel `29.861` 回落到
  `29.028`，真实可确认增量只有 `+1.250`。

没有达到预注册的 `2.5` 点 MDE，也没有通过 bootstrap 下界大于 0 的门禁。
因此状态为 `held_no_dev_request`：不创建 candidate、不请求 dev、不提交
scoring。

后续禁止继续在同一 120 题上微调 quantile/top-k/probability threshold。
下一步必须提供独立 transformed/held-out panel、显著更高的 verifier
precision，或候选生成本身的收益。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_CROSS_ARCHITECTURE_POOL_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CROSS_ARCHITECTURE_POOL_20261031.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_cross_architecture_pool.py`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_cross_architecture_pool.json`

## 2026-10-31 16:13 Asia/Shanghai ARC2 cross-pool reranker held

在 2,776 个候选行（172 outputs，72 个 positive rows）上训练低容量
task-disjoint logistic selector。特征只包含 incumbent A/B rank、NVARC
seed0/seed1 rank、exact-grid support、score margin、source coverage 和
两 attempt 标记，不把 task ID 或 truth 作为特征。

10 个独立 salted task-disjoint fold partitions：

| C | Gate | mean delta | min delta | max losses | precision |
|---:|---|---:|---:|---:|---:|
| 0.01 | open | +3.125 | +2.500 | 2 | 5.6% |
| 0.01 | any seed top-2 | +3.278 | +2.778 | 1 | 5.7% |
| 0.01 | both seeds top-2 | +1.250 | +1.250 | 0 | 6.8% |

canonical open arm：`30.972` / `+3.194`，100 个 attempt_2 替换、6 个正确
替换、1 个已知丢失；task bootstrap `[+0.417, +6.667]`。

分数对 C 较稳定，但替换精确率仅约 6%。公开零损失/低损失部分依赖
`attempt_1` 本来已经正确，不能据此证明 hidden safety。且尚未在
transformed/held-out panel 验证。

决策：

- `ARC2_CROSS_POOL_RERANKER`：`held_requires_independent_panel`；
- 不创建 candidate、不申请 dev、不提交；
- 禁止继续在同一 120 题上调 probability threshold/top-k；
- 下一步只接受 transformed/held-out panel、更高 precision verifier，或
  在保持收益时显著降低 churn/loss 的集成方案。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_CROSS_POOL_RERANKER_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CROSS_POOL_RERANKER_20261031.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_cross_pool_reranker.py`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_cross_pool_reranker.json`

## 2026-10-31 16:30 Asia/Shanghai ARC2 pixel-consensus held; transformed panel running

新增纯 CPU 的像素级共识后处理：每 seed 取 KGMon top-2，只保留与 incumbent
`attempt_2` 同 shape 的候选，逐像素多数投票，平票回到 incumbent 像素。
`attempt_1` 和已知 Astra promotion 保持不变。

public 120-task / 172-output:

- control `27.778`；
- consensus `31.111`，delta `+3.333`；
- 61 个 attempt_2 变化；
- 新增 `7ed72f31_0`、`800d221b_0`、`80a900e0_0`、`8e5c0c38_0`、
  `8f3a5a89_0`；
- 0 loss；
- bootstrap `[+0.833, +6.667]`，P(delta>0)=`0.994`；
- 增益分布在 3/5 task folds；
- changed outputs 中 4 个 incumbent attempt_1 已正确、0 个 incumbent
  attempt_2 正确。

这是目前比通用 logistic reranker 更强、更可解释的新机制，但替换精确率仍只有
`8.2%`，不能据此申请 dev。

已在本地启动 transformed independent panel：

- 3 个 evaluation task；
- task-wide color permutation + D4；
- 4 outputs；
- 两个独立 NVARC TTT seed；
- 单 worker 串行，每 seed 上限 90 分钟；
- 不使用 Kaggle。

transformed panel 同时检验 directional cross-seed support 和 pixel
consensus。若 consensus 在 transformed panel loss 或零 gain，则 kill；若通过，
只晋级到更大独立 panel，仍不申请 dev。

状态：

- `ARC2_PIXEL_CONSENSUS`：`held_requires_independent_panel`；
- `ARC2_TRANSFORMED_SUPPORT_PANEL`：`running_local`；
- dev/scoring authorization 均未创建。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_PIXEL_CONSENSUS_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_PIXEL_CONSENSUS_20261031.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_pixel_consensus.py`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_transformed_support_panel.json`

## 2026-10-31 16:45 Asia/Shanghai ARC2 A+B pixel-consensus deployability audit

把 pixel consensus 改用当前 adaptive candidate 实际可运行的 Pass A +
conditional Pass B：

- control `27.778`；
- treatment `29.861`，delta `+2.083`；
- 新增 `7ed72f31_0`、`800d221b_0`、`b5ca7ac4_0`；
- 39 个 attempt_2 替换；
- 3 个正确替换；
- 0 loss；
- bootstrap `[0.000, +5.000]`，P(delta>0)=`0.953`。

这证明该后处理规则可以在现有 A+B 候选结构上部署，不需要两个完整独立
seed；但 bootstrap 下界为零，仍不足以请求 dev。

transformed 第一 seed 已完成 primary A：

- 4 outputs 中仅 `txed4335411c_0`（原 `800d221b`）有 oracle；
- 该 oracle 已在 top-2，因此 recoverable oracle 为 0；
- 该随机面板无法判断 selector，不作为 kill 证据；
- seed X 的 Pass B tail 与 seed Y 仍在运行。

额外预注册 targeted panel（原 public 有真实 oracle gain 的
`7ed72f31,800d221b,80a900e0,8e5c0c38`），仅在首面板无 recoverable
oracle 时执行。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_ADAPTIVE_AB_PIXEL_CONSENSUS_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_ADAPTIVE_AB_PIXEL_CONSENSUS_20261031.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_adaptive_ab_pixel_consensus.py`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_targeted_support_panel.json`

## 2026-10-31 16:48 Asia/Shanghai ARC2 first transformed panel inconclusive; targeted panel running

首个随机 transformed panel 的 seed X primary 已完成：

- 3 tasks / 4 outputs；
- 仅 `800d221b` 的变换版有 oracle；
- 该 oracle 已经进入 seed X 的 KGMon top-2；
- 其余 3 outputs 无 oracle；
- 因此 recoverable oracle 数量为 `0`。

该面板只能测试“无机会时不动作”，不能测试 pixel consensus 或 directional
support 的选择能力。为避免继续消耗无判别力的 B tail / seed Y GPU 时间，
已按 PID 组 `233932` 终止本地进程；termination 后 GPU 回到 `1 MiB / 0%`。
原始 candidate files、log、telemetry 均已保留。

已启动预注册 targeted transformed panel：

- 源任务 `7ed72f31,800d221b,80a900e0,8e5c0c38`；
- 4 transformed tasks / 6 outputs；
- task-wide color permutation + D4；
- 两个串行 seed；
- 单 GPU worker；
- PID `238215`，driver
  `research/targeted_support_panel/driver.log`；
- 仍不访问 Kaggle，不创建 dev。

另启动本地后处理 watcher PID `240169`，每 `300s` 检查一次 `238215`；
两个 seed 结束后自动运行 directional/simple/supermajority 和 A+B
deployable overlay 审计，不启动第二个训练，也不访问 Kaggle。

随机面板状态：

- `inconclusive_no_recoverable_oracle`；
- 不作为 pixel consensus 的 kill 证据。

targeted 面板只有在出现 recoverable oracle 后，才能对 pixel consensus 作出
有意义的判断。若通过，只进入更大独立 panel；仍不申请 dev。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_TRANSFORMED_SUPPORT_PANEL_PARTIAL_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_TRANSFORMED_SUPPORT_PANEL_PARTIAL_20261031.json`
- `arc-prize-2026-arc-agi-2/research/targeted_support_panel/driver.log`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_targeted_support_panel.json`

## 2026-10-31 16:50 Asia/Shanghai ARC2 pixel supermajority control

对 pixel consensus 做误改防护消融：逐像素要求至少 `3/4` 个独立候选支持
同一替代颜色，否则保留 incumbent `attempt_2` 像素。

| Candidate source | Score | Delta | Changed | Gain/loss | Bootstrap |
|---|---:|---:|---:|---:|---:|
| two full seeds | 30.278 | +2.500 | 53 | 4/0 | `[+0.417,+5.417]` |
| adaptive A+B | 29.861 | +2.083 | 33 | 3/0 | `[0.000,+5.000]` |

full-seed gains：`7ed72f31_0`、`800d221b_0`、`8e5c0c38_0`、
`8f3a5a89_0`；A+B gains：`7ed72f31_0`、`800d221b_0`、
`b5ca7ac4_0`。两边 changed outputs 中均没有 incumbent attempt_2
本来正确的情况。

这比 simple majority 更保守：full-seed churn `61 -> 53`、A+B churn
`39 -> 33`，A+B 分数保持不变。状态仍为
`held_requires_transformed_panel`，不申请 dev。

额外 edit-ratio 上限消融：

- full seed 在 changed-pixel ratio `<=0.05` 时仍为 `+2.500`，churn
  `53 -> 37`；
- adaptive A+B 要到 `<=0.20` 才保留 `+2.083`，churn `33 -> 31`；
- 两者没有共同可迁移阈值，因此 edit-ratio cap 被拒绝，只保留 3/4
  supermajority 作为冻结规则。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_PIXEL_SUPERMAJORITY_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_PIXEL_SUPERMAJORITY_20261031.json`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_pixel_supermajority.py`

## 2026-10-31 17:23 Asia/Shanghai ARC2 targeted panel seed-X primary A complete

targeted transformed panel 的 seed X primary A 已完成，6 outputs 结果：

- `5/6` 有 oracle；
- `5/6` 已在 KGMon top-2；
- recoverable oracle 为 `0`；
- 5 个 oracle 中 4 个为 rank-1、1 个为 rank-2；
- 唯一无 oracle 的输出是 `tx1dd56dfa9f_0`（原 `80a900e0`）；
- 当前 Pass B tail 尚未完成，seed Y 尚未启动。

这说明 transformed candidate generation 本身覆盖很好，但 seed-X control 已解决
全部已生成 oracle，selector 还没有可回收空间。最终结论必须等 seed Y，
因为 Y 可能在 `tx1dd56dfa9f_0` 上提供唯一可回收机会。

partial artifact：

- `arc-prize-2026-arc-agi-2/research/ARC2_TARGETED_SUPPORT_PANEL_XA_20261031.json`

## 2026-10-31 17:44 Asia/Shanghai breakthrough-only dev gate and screen-confirm panel

将用户当前目标写入共享项目原则和发布清单：仅安装机制、只有未配对本地均值、
或只在已检查过的 public panel 上出现的小幅变化，均不得触发 dev 请求。任何
dev 请求前必须同时具备实际行为触发、匹配 control、独立 task/game-disjoint
证据、弱尾无实质退化和可复现正增益。

同时预注册新的 ARC2 screen-confirm 本地面板：

- 8 个源 task / 12 outputs；
- 源 task 均满足“incumbent 未解，但两个公开 NVARC seed 的 top-2 union 至少
  一个含 exact truth”；
- 使用新 salt 的 task-wide color permutation + D4；
- 对至少拥有 3 个 demonstration 的源 task 确定性留一例，并始终保留至少
  2 例。该扰动是制造候选分歧的压力测试，不是 hidden-test 无偏估计；
- seed X 只负责筛出 A/B top-2 中有 recoverable oracle 的 task；
- seed Y 在未参与筛选的新 run 上确认冻结的 A+B 3/4 pixel supermajority；
- 若 seed X 无可回收机会则直接 inconclusive，不启动 seed Y；
- 即使通过，也只进入更大独立面板，不申请 dev。

本地已完成：

- 面板静态检查：8 tasks / 12 outputs，challenge、solution、output count 一致；
- source-selection validator 从 public candidate pools 重新推导出同一组
  8 个 task / 8 个 eligible outputs；
- 留一例后所有压力 task 均保留 2 个 demonstrations；
- runner、plan、stress manifest 和纯函数测试已建立；
- 面板身份哈希已区分动态 `created_at`，stage X 到 stage Y 之间会校验
  plan、transform、留例结果和 solution 均未改变；
- focused tests：`11 passed`，完整回归：`80 passed`；
- 未启动第二个训练进程；当前仍只有 targeted runner PID `238215` 在运行。

证据：

- `PROJECT_PRINCIPLES.md`
- `RELEASE_CHECKLIST.md`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_screen_confirm_support_panel.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_SCREEN_CONFIRM_SUPPORT_PANEL_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_ATTEMPT1_WRONG_ORACLE_AUDIT_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_ATTEMPT1_WRONG_ORACLE_AUDIT_20261031.json`
- `arc-prize-2026-arc-agi-2/src/run_arc2_screen_confirm_support_panel.py`
- `arc-prize-2026-arc-agi-2/src/launch_arc2_screen_confirm_panel.sh`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_attempt1_oracle.py`
- `arc-prize-2026-arc-agi-2/tests/test_arc2_screen_confirm_support_panel.py`
- `arc-prize-2026-arc-agi-2/tests/test_audit_arc2_attempt1_oracle.py`

另预注册 lower-rank support verifier，但在当前 GPU runner 结束前不启动任何
CPU model fitting。静态候选构建已通过：`989` rows、`22` positive rows、
`28` answer-free features。该静态检查之后已完成串行拟合并拒绝，见文末
`19:04` 结果。

证据：

- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_support_verifier_reranker.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_SUPPORT_VERIFIER_RERANKER_20261031.md`
- `arc-prize-2026-arc-agi-2/src/audit_arc2_support_verifier.py`
- `arc-prize-2026-arc-agi-2/tests/test_audit_arc2_support_verifier.py`

## 2026-10-31 18:36 Asia/Shanghai ARC2 targeted panel seed-Y first recoverable opportunity

seed Y 的 Pass A 完成后仍无 recoverable oracle；Pass B 第一个 task
`tx1dd56dfa9f` 完成后出现唯一可验证机会：

- `tx1dd56dfa9f_0`（原 `80a900e0`）的 incumbent A/B 均未解；
- exact truth 是 Pass B rank-1，Pass A 无 exact candidate；
- candidate union 确实含 oracle；
- frozen A+B top-two 3/4 rule 修改了该 output，但 replacement 不是 truth；
- incumbent `attempt_2` 距 truth 7 个像素；3/4 replacement 修正其中 6 个，
  最终仍差 1 个像素，因此没有 exact gain；
- 因而在当前 partial 证据下没有 gain，也没有 loss。

这不是最终 kill：其余两个含 B-tail 的 task 尚未完成。若最终没有其他
recoverable hit，则 frozen pixel-supermajority 应被判 kill，不再启动
pixel-rule screen stress panel；方向转向已预注册的 lower-rank support
verifier。没有 dev 或 Kaggle 操作。

随后 `tx4707ff7a5d_0` 也出现 recoverable oracle，并被 frozen 3/4 rule
正确恢复。部分 seed-Y 结果变为：

- recoverable outputs `2`；
- gained `tx4707ff7a5d_0`；
- lost `0`；
- 另一个机会 `tx1dd56dfa9f_0` 仍差 1 个像素。

因此该面板不再倾向于 kill，而是达到“进入更大独立面板”的条件。最终仍需
等待最后一个 B-tail task；即使最终保持 1 gain / 0 loss，也只启动已预注册的
stress panel，不申请 dev。

最终校正：`tx4707ff7a5d_0` 只是 seed Y 相对自身 control 的新增，seed X
本来已经解出该 output，因此它不是正式 X-control 面板上的净新增。按统一
X-control 计算：

- deployable overlay control `75.0`；
- 唯一真正 recoverable output 是 `tx1dd56dfa9f_0`；
- simple majority 与 A+B 3/4 supermajority 都未恢复它；
- 两者均 `0 gain / 0 loss`；
- final decision：`kill_transformed_support_mechanisms`。

因此 pixel-supermajority 当前形态被 kill；不启动
`ARC2_SCREEN_CONFIRM_SUPPORT_PANEL`。该确认面板保留为 lower-rank selector
未来需要时的预注册资产，但不能用来复活已失败的同阈值规则。下一方向转为
support verifier，仍不请求 dev。

完整结果：

- `arc-prize-2026-arc-agi-2/research/ARC2_TARGETED_SUPPORT_PANEL_RESULT_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_TARGETED_SUPPORT_PANEL_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_TARGETED_DEPLOYABLE_OVERLAY_20261031.json`

## 2026-10-31 19:04 Asia/Shanghai ARC2 support verifier rejected

在 targeted GPU runner 完全退出、GPU 为 `1 MiB / 0%` 后，才串行启动
CPU-only support verifier 的完整 10 个 task-disjoint partitions。

结果：

- mean delta `+0.861`；
- min / max partition delta `+0.833 / +1.111`；
- 每个 partition 都为正；
- output loss `0`；
- replacement precision `21.0%`；
- 稳定新增只有 `b5ca7ac4_0`，10 个 partition 中仅 1 个额外恢复
  `b6f77b65_0`；
- min net-new outputs `1`；
- pre-registered gate 要求 mean `>= +2.5` 且至少 3 个 net-new。

决策：`rejected_public_oof`。不降低概率阈值、不增加 top-k、不在同一 120
题上重新拟合来救结果；没有 candidate、dev 或 scoring 请求。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_SUPPORT_VERIFIER_RERANKER_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_SUPPORT_VERIFIER_RERANKER_20261031.json`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_support_verifier_reranker.json`

## 2026-10-31 19:06 Asia/Shanghai ARC2 frozen rank-fusion stress panel started

对已经冻结、且当前 notebook 默认已使用的 Pass A/B rank-fusion `q=0.4`
做独立的 post-kill diagnostic：

- seed X：control `75.0`，q0.4 `75.0`，0 gain / 0 loss；
- seed Y：control `62.5`，q0.4 `100.0`，新增
  `tx1dd56dfa9f_0`、`tx4707ff7a5d_0`，0 loss；
- 这属于已完成面板上的探索性观察，不作为确认证据。

因此预先登记新的本地压力面板，而不是直接升 dev：

- 8 个源 task / 12 outputs；
- 新 salt + D4/color permutation；
- 至少 3 个 demonstration 的 task 留一例，保留至少 2 例；
- seed X 必须在 8 tasks 上先得到至少 2 个无损正 task delta；
- 若 seed X 出现任一 loss，立即 kill；
- seed Y 只在冻结的 X task 子集上确认，零 loss 且至少 gain 1 才能进入更大面板。

该规则是现有 frozen policy，不新增 quantile、top-k 或阈值。当前本地 runner
PID `254430`，单 GPU 进程，无网络；没有 dev/scoring 授权。

证据：

- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_rank_fusion_q04_stress_panel.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_RANK_FUSION_Q04_STRESS_PANEL_20261031.md`
- `arc-prize-2026-arc-agi-2/src/run_arc2_rank_fusion_stress_panel.py`
- `arc-prize-2026-arc-agi-2/src/launch_arc2_rank_fusion_stress_panel.sh`
- `arc-prize-2026-arc-agi-2/tests/test_run_arc2_rank_fusion_stress_panel.py`
- `arc-prize-2026-arc-agi-2/research/rank_fusion_stress_panel/manifest.json`

## 2026-10-31 19:30 Asia/Shanghai ARC2 strategy pivot to verified 31.94 triple-pass

停止旧 29.03 基座上的 q0.4 stress 跑，保留 seed-X 的 79 个 partial candidate
文件；进程组已终止，GPU 回到 `1 MiB / 0%`。停止原因有明确的分差证据：

- 当前 Kaggle 公开实测
  `woguoat/arc2-nvarc-full-cost-sota-triple-pass` = `31.94`；
- 我们已提交的 NVARC adaptive control = `29.03`；
- 差值为 `+2.91`；
- 该 kernel 使用同一个本地已有的 Qwen3-4B checkpoint，不需要下载新的
  foundation model；
- 另一个高热 8.27B agent 当前公开分只有 `15.69`，且本机单卡/磁盘不适合
  作为主路径。

已归档 triple-pass 最好得分版本：

- source notebook：
  `research/kernels/woguoat-full-cost-triple-pass-best/v001__scriptVersionId-361430924/source.ipynb`
- notebook SHA-256：
  `97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb`
- public LB：`31.94`；
- kernel version：`1`；
- script version id：`361430924`；
- model：
  `sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1`；
- 11 cells：完整 NVARC TTT、调度器、三重/二重 pass、selection 和提交链路。

这条来源属于同一 NVARC 数学、相同模型，改动集中在吞吐、调度、residual
tail pass 和错误隔离。下一步不是直接 dev，而是：

1. 冻结 exact 31.94 source 作为 control；
2. 检查与本地 candidate 的逐 cell 差异；
3. 选择只改变 selection 或 task coverage 的单一 treatment；
4. 在本地可复现 task panel 和已有 seed archives 上做 paired audit；
5. 未过 breakthrough gate 前不请求 dev。

后续完成：

- 已归档 exact control 11 cells 与 metadata；
- q=0.4 rank-fusion treatment 在相同 A+B pooled control 上为
  `-0.417`，丢 `7ed72f31_0`，已拒绝；
- hierarchical pixel guard（先 10/12 high quorum，否则 top-2 3/4）：
  `+1.667`，gains `3dc255db_0`、`b5ca7ac4_0`，0 loss；
- Astra expert：`+0.833`，gain `0934a4d8_0`，0 loss；
- 三 gain 不相交，composite：`+2.5`，3 gains，0 loss，bootstrap
  `[0, +5.833]`；
- 若多层 pixel guard 退化为 incumbent，且 A/B top-1 相同，则使用 Pass-A
  rank-2 fallback；该结构性修复在 120-task replay 保持零 loss。

已构建并静态验证 composite：

- `kaggle_kernels/arc2_woguoat_triple_pass_pixel_astra/`；
- 14 cells；
- notebook SHA-256
  `953fe52425bc9624c50cf6e73883d0029a38c3b007d7c6d7dfc25143eaf93ed2`；
- model、TTT、DFS、scheduler、starter、diagnostics 保持 control；
- attempt 1 不变；
- Astra 先运行；pixel overlay 只合并未由专家 promotion 的 outputs；
- pixel 不硬编码任何 public task ID，Astra promotions 使用动态集合保护；
- 两个 overlay 都 fail-open，submission 在所有 merge 后统一落盘。

当前启动本地四 task 单 worker smoke（PID `258590`），用于验证实际 TTT 输出
能走完整链路；仍没有 dev/scoring 授权。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_PIXEL_ASTRA_COMPOSITE_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_PIXEL_ASTRA_COMPOSITE_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_TRIPLE_PASS_PIXEL_ASTRA_VALIDATION.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_PIXEL_STRESS_PANEL_20261031.json`
- `arc-prize-2026-arc-agi-2/research/experiments/plans/arc2_woguoat_pixel_stress_panel.json`
- `arc-prize-2026-arc-agi-2/research/DEV_REQUEST_ARC2_WOGUOAT_PIXEL_ASTRA_20261031.md`

本地四 task TTT smoke 已完成：

- main queue `4/4`；
- tail reruns `3`；
- candidate files `130`；
- no timeout；
- control `3/4` / `75%`；
- pixel-only `3/4` / `75%`；
- composite `4/4` / `100%`；
- Astra promotion：`0934a4d8:0`，confidence `101 vs 9`；
- attempt 1、grid/schema、row/output count、fail-open 全部通过；
- GPU 已回到 `1 MiB / 0%`；
- 完整测试 `81 passed`。

独立 transformed stress panel 也已完成：

- 4 tasks / 5 outputs；
- control `25.0`；
- pixel treatment `50.0`；
- gained `tx17fafab979_0`（原 `b5ca7ac4`）；
- lost `0`；
- decision `advance_pixel_mechanism`。

第一次 stress 暴露了纯 pixel guard 未激活的问题；加入 rank-2 structural
fallback 后恢复该 output，同时完整 120-task paired replay 仍保持原收益和
零 loss。

第二个独立 A/B seed stress 未能复现：

- control `25.0`；
- pixel treatment `25.0`；
- 仍有一个 recoverable oracle，但 truth 仅在 Pass-A rank-5、Pass-B 中缺失；
- rank-2 fallback 无法触达；
- gained `0`，lost `0`；
- decision `kill_seed2_no_replication`。

因此 dev readiness 已撤销。当前候选不得请求或执行 dev，除非出现能处理
低秩候选的新 verifier 并通过新的独立确认。

当前状态：

- control kernel：
  `intoxicatinglips/arc2-woguoat-triple-pass-exact`
- treatment kernel：
  `intoxicatinglips/arc2-woguoat-triple-pass-pixel-astra`
- 两者均为 private/offline/NvidiaL4；
- 尚未 push、dev 或 scoring；
- machine gate：
  `research/ARC2_WOGUOAT_PIXEL_ASTRA_READINESS.json`；
- decision：`held_seed2_failed_replication`；
- `ready_for_user_matched_dev_review=false`；
- 没有 dev/scoring 授权。

## 2026-10-31 22:43 Asia/Shanghai ARC2 low-rank diagnostic and semantic expert

第三个独立 seed 已完成，但没有恢复 rank-2 selector：

- Pass A truth rank `4`；
- Pass B truth rank `3`；
- 两个 top-2 均未覆盖 truth；
- control 未解出；
- decision：`inconclusive_truth_below_top2`。

因此现有 pixel / Pass-A rank-2 fallback 路线关闭。readiness 更新为
`held_seed3_truth_below_top2`，仍未创建任何 push/dev/scoring 授权。

随后发现并实现了一个真正处理低秩病因的符号专家：

- `src/arc2_horizontal_motion_expert.py`；
- 无 task ID、无 truth 特征；
- 学习“带单色内芯的矩形按边框颜色向左右滑动并堆叠”的规则；
- 只有在所有 demonstrations 都逐像素复现时才启用，否则 abstain。

验证结果：

- 120 个 public evaluation tasks 中只触发 `b5ca7ac4`，且 test exact；
- public paired control `27.361 -> 28.194`，`+0.833`，零 loss；
- expert + Astra：`29.028`，`+1.667`，gains `0934a4d8_0`、
  `b5ca7ac4_0`，零 loss；
- 三个独立 transformed TTT seeds 均把 `tx17fafab979_0` 从未解出变为
  精确解出，全部零 loss。

该组件明显优于失败的低秩 ranker，但 public gain 只有两个 output，仍低于
`+2.5` / 三个 gain 的 dev 门禁。状态为
`validated_component_not_dev_ready`，下一步只做本地 semantic portfolio、
真实四题串行 smoke 和更多 demonstration-complete expert 搜索。

现已构建本地候选
`kaggle_kernels/arc2_woguoat_triple_pass_semantic_pixel_astra/`：

- 15 cells；
- SHA-256
  `96dda86fe361afe8924cdb89a62af20222c34657ba2b85ae2dd9974aeb37b93a`；
- 执行顺序：KGMon control -> horizontal semantic expert -> Astra ->
  guarded pixel；
- horizontal 和 Astra 已 promotion 的 output 不受 pixel 覆盖；
- 静态 validator 全部通过；
- 用现有四题真实 TTT 输出 replay：control `3/4`，新 composite `4/4`，
  Astra promotion 为 `0934a4d8:0`，attempt 1 不变，schema/row/grid 全通过。

状态仍为 `local_integration_complete_not_dev_ready`。原因不是包装不完整，
而是语义增益目前集中于一个 underlying public task family，尚缺真正
task-disjoint holdout；`ready_for_user_matched_dev_review=false`。

随后完成 provided-test coverage gate，结论推翻该候选的 promotion：

- public evaluation：`1/120` trigger，且该题 exact；
- training：`0/1000` trigger；
- provided local test split：`0/240` trigger。

本地 test 文件的 240 个 ID 与 test examples 全部来自 public training，
因此它不是 private rerun 的直接证明；但语义专家在这份 schema-test sample
上零触发，仍不足以支持 promotion。候选状态改为
`reject_no_provided_test_coverage`；保留为负结果，不得申请 dev。

同一 coverage 审计也覆盖了既有 Astra expert：240 个 provided-test tasks、
259 个 test outputs，confident prediction 为 `0`，全部 abstain，错误为
`0`。因此这个 composite 的两个符号增益都只存在于公开 evaluation，
provided-test 触发覆盖为 `0`，候选退出 promotion。

另完成严格 simple-program 组合审计：

- 在 1,000 training 上触发 `18`，全部 exact；
- 在 120 public evaluation 上触发 `0`；
- 在 240 provided local test 上触发 `7`，全部 exact；
- 对其中 6 个有覆盖任务做了真实串行 Qwen TTT；
- baseline 和 symbolic expert 都是 `6/6`；
- incremental gain `0`，loss `0`。

因此简单 DSL 规则虽然 demonstrate-complete，但只会覆盖模型已经会做的
任务，状态为 `reject_simple_program_hybrid`。不集成、不申请 dev。

另一条本地 selector 研究得到较正向但不足以晋级的证据：

- KGMon 与 augmentation-NLL 两个 top-2 集合做零参数共识；
- public A/B replay：`27.361 -> 29.444`，`+2.083`；
- gains：`4c7dc4dd_0`、`800d221b_0`、`b5ca7ac4_0`，loss `0`；
- task bootstrap `[0, +5.0]`；
- targeted seed panel：`75 -> 100`，gain `tx1dd56dfa9f_0`，loss `0`；
- transformed seeds：seed1 `+25`，seed2/3 neutral，全部 zero loss。

但它改变 `45` 个 attempt 2，只有 `3/45` 为正确变化，独立增益也不一致。
因此状态为 `held_component_needs_independent_task_panel`，不单独集成、
不申请 dev。证据：
`research/ARC2_METRIC_CONSENSUS_20261031.md`。

另外完成 same-shape 任务的局地传统 ML 审计：

- ExtraTrees / RandomForest；
- 半径 1 或 2 的颜色邻域与位置特征；
- 只接受在全部 demonstrations 上 100% 拟合的模型；
- train-exact 模型数分别为 `56/40/67/49`；
- 在 120 个 public evaluation tasks 上，四组模型 held-out exact 都是 `0`。

局地像素 ML 只记住了 patch，没有学到对象/全局关系，状态
`reject_local_cell_ml`。不集成、不申请 dev。

forced extra-view 实验已结束：

- 六题面板 control `16.667`、extra `25.0`；
- gained `8e5c0c38_0`，lost `0`，attempt 1 不变；
- `8e5c0c38_0` 在 base pool 只有 1 个错误候选，extra view 生成了
  rank-1 truth；
- 五个任务触发 budget timeout，因此 forced-all policy 不可部署；
- 严格 `base c1 <= 4` gate 可排除 `31f7f899` 并保留该 gain。

当前状态 `partial_gain_requires_seed_replication`。已启动独立 seed
`307/3042/3002` 的单任务复现，仍只做本地验证。

基于 matched extra candidates 的组合模拟得到当前最强本地结果：

- exact control：`27.361`；
- metric consensus + extra candidates：`29.861`，`+2.5`，4 gains，0 loss；
- 再叠加 Astra：`30.694`，`+3.333`，5 gains，0 loss；
- task bootstrap `[+0.833, +6.667]`；
- gains：`0934a4d8_0`、`4c7dc4dd_0`、`800d221b_0`、
  `8e5c0c38_0`、`b5ca7ac4_0`。

这是 CPU simulation，不是完整 120 题端到端 run；forced-all extra 面板有 5 个
budget timeout，且第二 seed 尚未完成。状态为
`held_pending_extra_view_seed_replication_and_runtime`，不申请 dev。

已构建对应本地 candidate：

- `kaggle_kernels/arc2_woguoat_triple_pass_gated_metric_astra/`；
- 15 cells；
- notebook SHA-256
  `cd1d2a68d900a19fa96b226759ec89b30a9b7d5ace930c790940d34ca0ecf429`；
- exactly `LEVEL1_RHO=0`，但保留原 `output_confident` gate；
- attempt 1 固定为排除 `.x` 的 base selection；
- attempt 2 由 metric consensus 生成；
- Astra 最后运行并 fail-open；
- 静态 validator 全部通过；
- 现有四题真实 TTT 输出 replay：control `3/4`，composite `4/4`，
  attempt 1、schema、row 和 grid 校验全部通过。

第二个 extra-view seed 已闭环：

- extra views 正常触发，14 个 `.x` files；
- 无 timeout；
- control `50.0`，treatment `50.0`；
- `8e5c0c38_0` truth 仍未生成；
- gain `0`，loss `0`；
- decision `reject_extra_view_replication`。

因此 gated-extra 机制未复现，先前 `30.694` 组合模拟不能作为 candidate
预期分。**不推送该 candidate dev**。你给出的 conditional dev 授权不用于
这个不合格候选。
readiness：
`research/ARC2_WOGUOAT_GATED_METRIC_ASTRA_READINESS.json`。

runtime 投影已完成：

- 120 题 A-run 实测 `12.164 GPU-h`；
- 按 240 题线性外推 base `24.328 GPU-h`；
- 原 confidence gate 预计触发 94 tasks / 128 outputs；
- 用强制 extra 的四次实测 extra/base 比例外推：
  median total `34.632 GPU-h`，conservative total `35.518 GPU-h`；
- 4×L4×12h 预算为 `48 GPU-h`，conservative 占 `74.0%`。

因此 runtime 只是“可行待实测”，不是保证；第二 seed 复现失败后，runtime
证据也不再足以支持提交。

证据：

- `arc-prize-2026-arc-agi-2/research/ARC2_HORIZONTAL_MOTION_EXPERT_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_HORIZONTAL_MOTION_COMPOSITE_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_LOWRANK_SEED3_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_SEMANTIC_PIXEL_ASTRA_READINESS.json`
- `arc-prize-2026-arc-agi-2/kaggle_kernels/arc2_woguoat_triple_pass_semantic_pixel_astra/local_work/local_semantic_composite_replay.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_SEMANTIC_TEST_COVERAGE_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_SIMPLE_PROGRAM_PORTFOLIO_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_SIMPLE_PROGRAM_COVERAGE_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_SIMPLE_PROGRAM_TEST_PANEL_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_SIMPLE_PROGRAM_GRAVITY_PANEL_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_LOCAL_CELL_ML_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_METRIC_CONSENSUS_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_EXTRA_VIEW_FAILURE_PANEL_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_EXTRA_VIEWS_FAILURE_PANEL_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_COMBINED_SELECTOR_SIMULATION_20261031.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_COMBINED_SELECTOR_SIMULATION_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_GATED_METRIC_ASTRA_READINESS.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_WOGUOAT_GATED_METRIC_ASTRA_VALIDATION.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_GATED_EXTRA_RUNTIME_20261031.json`
- `arc-prize-2026-arc-agi-2/research/ARC2_EXTRA_VIEW_SEED2_REPLICATION_RETRY_20261031.json`
- `arc-prize-2026-arc-agi-2/kaggle_kernels/arc2_woguoat_triple_pass_gated_metric_astra/local_work/local_gated_metric_astra_replay.json`

## 2026-11-01 04:56 Asia/Shanghai ARC2 global meta-SFT pilot

在现有 Qwen3-4B checkpoint 上完成 256-step、rank-256 LoRA 全局
meta-SFT：

- 数据只取 training split，严格排除 120 evaluation 和 240 provided-test；
- 256 个 leave-one-demonstration-out 样本；
- dataset SHA-256
  `4d2cfeb76def8e4a9570a897627929bf6121c4de41edd0be34f666e77b1b091d`；
- training loss `0.07137`，耗时 `143.47s`，GPU peak `12,003 MiB`；
- 只保存 `1,057,197,744` bytes adapter，未生成 merged base；
- adapter SHA-256
  `bd15f75a5ddee436116a021e1a67d595ffb5bcdfef40674ee4ddf09034862ef5`；
- 506 个 adapter tensors 在一个真实 task A/B TTT smoke 中成功加载。

固定八题 evaluation panel 已启动，当前仅本地训练/评测，没有 dev 或 scoring
授权。训练报告：
`research/ARC2_GLOBAL_META_SFT_TRAINING_20261031.md`。

## 2026-11-02 10:13 Asia/Shanghai ARC2 scoring receipt check

按用户要求只读检查线上回执，不查询公开/私榜分数：

- submission ref `57882265`
  `ARC2 Koushik Astra Object Union Skip v1` 仍为
  `SubmissionStatus.PENDING`；
- 更早的 finalist ref `57851955` 也仍为 `SubmissionStatus.PENDING`；
- 当日剩余 submission 名额保持为 `0`；
- 最新检查已写回
  `arc-prize-2026-arc-agi-2/research/ARC2_SCORING_RECEIPT_57882265.json`，
  时间戳 `2026-11-02T02:13:01Z`。

本轮没有重新 push、dev、dataset upload 或第二次 scoring。后续只做本地优化，
不再继续轮询线上状态；分数由用户观察。

### ARC2 cheap-first scheduler candidate

已新增并验证：

- candidate：
  `arc-prize-2026-arc-agi-2/kaggle_kernels/candidate_arc2_koushik_object_union_scheduled/`
- kernel：
  `intoxicatinglips/arc2-koushik-object-union-scheduled`
- notebook SHA-256：
  `cbd5010ec0edb62d16876f0b370baf105e19e9b24b4ed521dbf3bd38875333ab`
- 单一 treatment：按可见 grid 总面积升序执行任务；
- 21 项静态门禁全部通过；
- notebook `923,668` bytes，低于 Kaggle 1 MB 限制；
- 全量本地回归：`231 passed in 35.00s`；
- push/dev/scoring 授权仍全部关闭。

本地证据表明可见面积与耗时只有中等相关（18 题 `r=0.736`,
Spearman `0.571`；8 题 `r=0.740`, Spearman `0.691`）。在 240 个
provided test tasks 上以面积为代理、四 worker 模拟时，cheap-first
把平均完成成本降低 `42.2%`，makespan 反而增加 `0.9%`。因此它是对
wall-clock 截断的保险，不是已证明的涨分机制；若做远端实验，必须使用
stable-seed control 与 scheduled treatment 的 matched pair。

详细报告：
`arc-prize-2026-arc-agi-2/research/ARC2_KOUSHIK_OBJECT_UNION_SCHEDULED_20261102.md`。

## 2026-11-02 13:15 Asia/Shanghai ARC2 sparse exact experts and Version 4 score

### Version 4 online result

用户报告 `ARC2 Koushik V1 Astra Expert - Version 4` 线上得分 `28.47`
（submission ref `57851955`）。

- 相对公开来源单次最高 `33.89` 低 `5.42` 分；
- 与独立 local NVARC seed-0 `28.4722` 几乎完全一致；
- 与公开原始 family 的多次观测 `28.47 / 28.89 / 29.72 / 30.56` 一致；
- 因此 `33.89` 应视为有利 seed/runtime draw，而不是期望值；
- Astra 的 `+0.833` 公开增益没有在这次 hidden scoring 中显现。

分析：
`arc-prize-2026-arc-agi-2/research/ARC2_VERSION4_SCORE_ANALYSIS_20261102.md`。

### Third-seed zero-candidate experiment

对两个独立 full-public seed 均为零候选的 7 题 / 12 outputs，串行运行
第三种子的 wider-search pass：

- 7/7 terminal，无 time budget hit；
- 59.99 分钟，19 candidate shards；
- 0 个 exact output，0 个新 selected output；
- 5 个 output 产生了错误 unique candidates。

决策：reject third-seed reseed as score lever。

报告：
`arc-prize-2026-arc-agi-2/research/ARC2_RESEED_ZERO_CANDIDATE_20261102.md`。

### Connector assembly expert

从上述盲区中发现并实现 task-agnostic connector assembly：

- 拼片为 8-connected multi-color components；
- 所有拼片共享 connector color；
- 每个 connector cell 必须且只能与另一拼片的一个 connector cell 重叠；
- 非 connector cells 禁止重叠；
- 最大实心非-connector rectangle 唯一确定 anchor；
- bounded deterministic search 必须完全耗尽且只剩一个 assembly。

公开 evidence：

- `cbebaa4b` 的 2/2 training exact；
- 2/2 held-out public outputs exact；
- 1,000 training tasks：0 trigger，0 wrong；
- full replay 只改两个 `attempt_2`，gained 2，lost 0。

### 2x2 code-panel packing expert

第二类从同一失败族中恢复：

- 一个多色组件含 2x2 code panel；
- 三个 monochrome rigid pieces，总面积恰为正方形；
- 唯一无重叠 polyomino packing；
- template、TR、BL、BR 分别使用 code panel 的四个颜色；
- 只有所有 demonstrations 都被唯一复现时才启用。

公开 evidence：

- `f560132c` 的 2/2 training exact；
- `test 1` exact；
- `test 0` 因 3x3 panel 自动 abstain；
- 1,000 training tasks：0 trigger，0 wrong。

两者还通过了 64 组独立 D4+颜色置换压力测试：
connector `128/128` outputs exact，code-pack `64/64` exact。

### Combined public replay

| Arm | Score |
|---|---:|
| pre-expert | 28.1944 |
| connector expert | 29.0278 |
| connector + code-pack | **29.4444** |

合计 `+1.2500` percentage points，3 个 outputs gained，0 known losses；
所有 `attempt_1` 保持不变。

生产本地候选：

- `kaggle_kernels/candidate_arc2_koushik_object_union_connector/`
- notebook `954,438` bytes；
- notebook SHA-256
  `1476caae236b15814c694180e8af9be8c008240983995c6dde0bd4090e86d977`；
- manifest SHA-256
  `f4e34814e6d48618191164f6546508e6bd74e0c532f4f6383de26df84d4afc51`；
- validator 全通过；
- full regression `240 passed`。

报告：

- `arc-prize-2026-arc-agi-2/research/ARC2_CONNECTOR_ASSEMBLY_20261102.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CODE_PACK_EXPERT_20261102.md`
- `arc-prize-2026-arc-agi-2/research/ARC2_CONNECTOR_OVERLAY_AUDIT_20261102.json`

### Dev usage

用户授权两次 dev，均已使用且没有 scoring：

1. production connector candidate v1：
   `intoxicatinglips/arc2-koushik-object-union-connector`
2. `cbebaa4b` activation diagnostic v1：
   `intoxicatinglips/arc2-connector-dev-diagnostic`

两者随后均为 `COMPLETE`，output return code 为 0；submission 均为
120 tasks / 172 outputs，`attempt_1` 改动 0，connector 精确恢复
`cbebaa4b:0` 和 `cbebaa4b:1`，5 个 changed outputs 全部 exact，known loss
为 0。Production v1 是 connector-only 快照 `306f113e...`；当前 code-pack
composite 尚未远端验证。scoring authorization 保持关闭。

### Dual-pass sparse-expert portfolio

官方列表于 `2026-11-02T05:36Z` 确认 deadline 为
`2026-11-02 23:59:00Z`，当前共 `3,595` 队，本账号快照 rank `278`。
剩余约18小时，优先级转为 finalist 集成、运行余量与规则预过滤。

鉴于 Version 4 的 `28.47` 更接近单次模型 draw，而 Evgen dual-pass family
在公开区有 `31.81–32.64` 的重复观测，已构建第二个本地 finalist：

- `kaggle_kernels/candidate_arc2_evgen_v21_sparse_experts/`
- kernel `intoxicatinglips/arc2-evgen-v21-sparse-experts`
- exact scored V21 cell sources，notebook SHA-256
  `1bc522e212556abc1fb394099a786bb7986bfb7a4aba40de9eefc5e3d5765f0c`
- exact-rule/object-union、connector、code-pack 三层 appended after the
  original finalizer；
- 三层均只改 `attempt_2`、独立 fail-open、attempt-1 guard；
- 规则源码以 zlib+base85 压缩嵌入，解压后 SHA-256 全部复验；
- public evaluation 上 rule layer 0 触发，test-shaped floor `31.6667`；
- pre-starter 规则预过滤 initial 68 tasks；对剩余 172 tasks 运行
  verified search 后 final 移除76 tasks /82 outputs；
- 4-worker search 实测约73秒，9 cache entries，0 timeout；
- 剩余至少10分钟时运行 opportunistic `rulehedge` 模型兜底；
- notebook `276,072` bytes；
- static validator 全通过；
- 未 push、未 dev、未 scoring。

该候选把公开稳定基座与 `+1.25` 的本地 sparse-expert replay 组合，作为
Koushik 单次高分 lineage 之外的稳定性对冲。

详细报告：
`arc-prize-2026-arc-agi-2/research/ARC2_EVGEN_V21_SPARSE_EXPERTS_20261102.md`。
机器回执：
`arc-prize-2026-arc-agi-2/research/ARC2_EVGEN_RULE_PREFILTER_SMOKE_20261102.json`。

### Dev watcher

两次已授权 dev 正在运行。已启动无 scoring 权限的后台 watcher：

- PID/session output:
  `/root/autodl-tmp/arc2_connector_dev_watch/`
- first poll not before:
  `2026-11-02T06:16:09Z`
- poll interval: 600 秒；
- watcher 只读取 status 和 outputs，绝不调用 competition scoring。

### ARC2 consensus and adapter composites — 2026-11-02T06:05Z

本轮新增的可验证增量是一个**attempt-2-only consensus gate**：

- attempt 1 固定为 KGMon top-1；
- KGMon 与 full-probmul top-1 一致时，保留 KGMon second；
- 两者不一致时，attempt 2 取 full-probmul 的第一个 distinct candidate；
- 不修改模型、不新增训练。

在完整 120-task / 164-output NVARC-A pool 上：

- KGMon `31.8333`；
- consensus gate `32.8333`；
- gained `a6f40cea_0`；
- lost `0`；
- disagreement branch 仅 16 outputs。

机器回执：
`arc-prize-2026-arc-agi-2/research/ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json`。

新增本地候选：

- `kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`
  `284,136` bytes，notebook SHA-256
  `95194e695c72024851a6ec3f684807ef67b93ea5aa99b06c0252ca7c8c02a6e2`；
  stable Evgen V21 + consensus gate + exact rules + connector/code-pack；
- `kaggle_kernels/candidate_arc2_adapter_rule_sparse/`
  `289,898` bytes，notebook SHA-256
  `baf97deb5aac9b2fa800e6462f099136a3d635d73e4b608227ffaa26dce2a7f2`；
  adapter-C diversity + consensus gate + exact rules + sparse experts。

两者均未 remote dev、未 scoring；全部 overlay 保持 attempt-1 guard 和
independent fail-open。当前 stable baseline composite 被列为第一本地
finalist，adapter composite 保留为更高 upside challenger。

### Local solver smoke — 2026-11-02T06:43Z

对 `candidate_arc2_evgen_consensus_sparse` 的 embedded solver 做了两次串行、
单 worker 本地验证：

- `8f3a5a89`：`1/1` exact，`attempt_2` 命中，耗时 `178.3s`；
- `36a08778`：`2/2` exact，两题均在 `attempt_1`，耗时 `767.6s`；
- `a6f40cea`：`1/1` exact，`attempt_1` 命中，耗时 `156.3s`；
- 总输出 `4/4`，0 timeout、0 invalid grid、0 known loss；
- 两次运行都没有触发 scoring 或 Kaggle API。

回执：
`arc-prize-2026-arc-agi-2/research/ARC2_EVGEN_CONSENSUS_LOCAL_SMOKE_20261102.json`。

公开区补查的
`guoxiangwangs/arc-agi2-lb33-89-perfpatch-v3-envrepair` 仍是环境/perfpatch
派生，没有新的可迁移候选生成或后处理机制；已记录在
`ARC2_PUBLIC_INTEL_20261102.md`。

### Adapter-C actual smoke — 2026-11-02T07:15Z

对 adapter composite 的 `31f7f899` 单任务实际运行：

- 506 个 adapter tensors 成功加载；
- A pass `222.5s`，C pass `246.4s`，总耗时 `496.6s`；
- selector 走 `adapter_diversity`，top-1 support `12/16`；
- `attempt_1` 不是 exact，`attempt_2` exact；
- 0 timeout、0 invalid grid、0 known loss。

这是 adapter-C 首次在本地真实候选池中补出 base 没有的 exact grid。回执：
`arc-prize-2026-arc-agi-2/research/ARC2_ADAPTER_C_SMOKE_20261102.json`。

对 `c7f57c3e` 的 forced adapter-C 诊断则未恢复 truth：A/C 分别
`516.2s`/`357.4s`，合并池 top-eight 无 exact，selector 仍为
`kgmon_agreement`，0 timeout、0 known loss。说明 adapter-C 并非万能修复器，
应按任务族和能力信号选择性使用。回执：
`arc-prize-2026-arc-agi-2/research/ARC2_ADAPTER_C7_FORCE_C_20261102.json`。

随后使用 full-data D4 adapter 对同一 task 重跑时，adapter 的 p3 rank-1
实际产生了 exact grid；但 base top-1 support 仅 `2/13`，当前 confidence gate
选择 abstain，所以最终 submission 仍非 exact。这是值得保留的 shadow
低支持 fallback 信号，但单独一个 task 不足以改变正式 selector。回执：
`arc-prize-2026-arc-agi-2/research/ARC2_ADAPTER_FULL_D4_C7_20261102.json`。

### Adapter selector risk audit — 2026-11-02T10:56Z

对已冻结的 holdout adapter 输出做三 panel 离线审计后，发现当前
`candidate_arc2_adapter_rule_sparse` 的 aggressive selector 在
`arc2_adapter_tail_public16` 上净增分为正，但并非零损失：

- `pilot8`：control `1.8333` -> `2.8333`，gain `31f7f899_0`，loss 0；
- `eval16`：control `5.0000` -> `6.0000`，gain `8f3a5a89_0`，loss 0；
- `public16`：control `9.0000` -> aggressive `10.5000`，gains
  `31f7f899_0`、`8f3a5a89_0`，但 loss `d8e07eb2_0`。

损失原因是 aggressive selector 在 adapter rank 3+ 使用了 novel grid；
`d8e07eb2_0` 的 adapter anchor 与 primary 一致，truth 已在 base rank 2。
已新增 anchored/rank-2-or-3/no-full-support 修正版：

- `kaggle_kernels/candidate_arc2_adapter_rule_sparse_anchored/`
- notebook SHA-256
  `3cbd0cf86ff51eb2237f9ce92b320a99fb23ac6902922991c802ae899a75a1d0`；
- `public16`：`9.0000 -> 11.0000`，保留 `31f7f899_0` 和
  `8f3a5a89_0` 两个增益，零已知损失；
- `pilot8` 与 `eval16` 均保留原有增益且零损失；
- `251 passed`；
- `8f3a5a89` 真实 A/C 本地运行耗时 `166.1s + 149.2s = 344.1s`，
  506 个 adapter tensors 加载成功；truth 在 A rank 3、C rank 2，
  anchored selector 选择 C rank 2 后 `attempt_2` exact，零已知损失。
- `31f7f899` 真实 A/C 本地运行耗时 `241.1s + 215.1s = 483.4s`，
  truth 在 A rank 3、C rank 2，最终同样由 C rank 2 恢复 exact；
  两条实际输出路径都没有 timeout 或 known loss。

正在运行的线 v1 仍是 aggressive 快照，没有修改或重推；修正版仅本地，
未消耗新的 dev 机会，scoring 仍未授权。

### ARC2 Adapter Rule Sparse remote failure — 2026-11-02T11:21Z

`intoxicatinglips/arc2-adapter-rule-sparse` v1 已返回
`KernelWorkerStatus.ERROR`。远程日志在 `In [10]` 第 58 行报：

- `SyntaxError: positional argument follows keyword argument`

根因是 generated dev setup 写成了
`env = dict(ARC_GLOBAL_ADAPTER_FILE=adapter_file, os.environ, ...)`，把位置
参数放在关键字参数后。已修正 builder 为
`env = dict(os.environ, ..., ARC_GLOBAL_ADAPTER_FILE=adapter_file, ...)`，
并加入生成 cell 的 `compile()` 门禁。

修正后的本地 aggressive/anchored candidates 已重建；失效版本、日志、根因和
修正哈希记录在：

`arc-prize-2026-arc-agi-2/research/ARC2_ADAPTER_RULE_SPARSE_FAILURE_20261102.json`

- aggressive fixed notebook SHA-256:
  `c9f0152be83710a440157c6e9fd609377a78b4981bd8458facdb74b3a4f1ba4f`；
- anchored fixed notebook SHA-256:
  `3cbd0cf86ff51eb2237f9ce92b320a99fb23ac6902922991c802ae899a75a1d0`。

没有重推 dev，也没有 scoring 提交。

### ARC2 anchored adapter dev push — 2026-11-02T11:43Z

用户明确授权后，已推送修正版：

`intoxicatinglips/arc2-adapter-rule-sparse-anchored` v1

- 初始状态 `KernelWorkerStatus.RUNNING`；
- candidate SHA-256：
  `3cbd0cf86ff51eb2237f9ce92b320a99fb23ac6902922991c802ae899a75a1d0`；
- watcher PID `127836`；
- first poll `2026-11-02T12:43:00Z`，之后每 10 分钟；
- no scoring authorization.

### ARC2 Evgen Consensus Sparse dev success — 2026-11-02T11:33Z

`intoxicatinglips/arc2-evgen-consensus-sparse` v1 已成功完成：

- 120 tasks / 172 outputs；
- `attempt_1` changes `0`；
- changed outputs：`0934a4d8_0`、`cbebaa4b_0`、`cbebaa4b_1`、
  `f560132c_1`；
- 四个 changed outputs 全部 exact，known losses `0`；
- full local task units `3.0 -> 5.5`；
- four-task dev units `3.0 -> 4.0`；
- connector `ok:2`、code-pack `ok:1`、Astra `1`（`0934a4d8_0`）、
  exact rules `0`；
- pass A `18.9m`、pass B `17.3m`，剩余 `36.1m`，无 timeout。

回执：
`arc-prize-2026-arc-agi-2/research/ARC2_EVGEN_CONSENSUS_DEV_SUCCESS_20261102.json`

这是当前最强且经过远端 dev 验证的 finalist；120 题文件中的非 dev 题是
fallback，因此上述 task units 不是完整池 CV，完整池参考仍是
`ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json`（NVARC-A local selector
pool，不是完整 Evgen 模型运行）。另外的
`ARC2_KOUSHIK_ASTRA_SPARSE_FULL_120_20261102.json` 是 Koushik/Astra
full-pool replay，不属于 Evgen finalist。仍未 scoring。

### d8 anchored local A-pass — 2026-11-02T11:48Z

`d8e07eb2` 的 anchored adapter 本地 A pass 已完成，耗时 `1435.0s`，
输出选择为：

- `d8e07eb2_0`：attempt 2 exact；
- `d8e07eb2_1`：attempt 1 exact；
- A-pass 证据中无新增 known loss。

C pass 超出有用实验窗口后已停止，GPU 已释放；该记录不能表述为完整 A/C。
回执：
`arc-prize-2026-arc-agi-2/research/ARC2_ADAPTER_ANCHORED_D8_PARTIAL_20261102.json`。
