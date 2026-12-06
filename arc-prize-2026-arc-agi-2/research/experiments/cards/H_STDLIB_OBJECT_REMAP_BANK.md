# Experiment Card：H_STDLIB_OBJECT_REMAP_BANK

- 日期：2026-11-02
- 假设：从 demonstrations 推断的 object move/recolour programme
  signature 能在完整训练审计中增加至少一个 exact output，且所有保留
  signature 的错误为零。
- 主指标 + MDE：task-normalized exact pass@2；MDE `0.8333`。
- 改动：只增加 object-remap programme bank；verified-search union、
  model TTT、attempt-1 冻结和其他规则保持不变。
- 折文件 / 种子：完整 1,000 题 training 与 240 题 test-shaped；
  deterministic programme search，无随机种子。
- 对照版本：`candidate_arc2_rule_skip_frozen_union`。
- 成本预算：`0.2h` CPU。
- Kill 标准：无新增 exact output；任一唯一组合预测错误；任一旧 exact
  output 丢失。

## 结果

- Test-shaped before / after：`81 -> 82` exact outputs，
  `75 -> 76` tasks，floor `31.2500 -> 31.6667`。
- Full training：`346` unique predictions、`346` exact、
  `328` tasks、floor `32.75`、wrong `0`。
- 新增：`342dd610_0`。
- 被排除的错误 signature：`df9fd884` object-remap。
- 稳健性：所有 accepted signature 都从 demonstrations 重新推断，
  并重新验证所有 train pairs；没有 task-ID 或答案表。

## 决策

- keep：通过精确性、无损失和完整训练门禁。
- 原因：增加 `+1` 个 exact output，且 1,000 题 wrong `0`。
- 下一实验：模型侧候选生成或与 generator 真正独立的 verifier；
  不再扫 likelihood-only selector。
- 产物：
  `research/ARC2_EXTENDED_RULES_AUDIT_20261102.json`；
  `kaggle_kernels/candidate_arc2_rule_skip_object_remap_union/`。
