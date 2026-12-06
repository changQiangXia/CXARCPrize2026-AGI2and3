# ARC3 AGI Boys tree effect prior

Recorded:

- UTC: `2026-10-30T19:04:37Z`
- UTC+8: `2026-10-31T03:04:37+08:00`

## Finding

The earlier system-message prior improved the weak-model game-macro proxy by
only `+2.60pp` (`1 win / 5 ties / 0 losses`). The prior was tightened to a
direct stalled-state instruction: the previous action caused no visible
change, the effect model supplies two high-probability board-changing
candidates, and the agent should test one before repeating the no-op. At tree
margin `>= 0.20` the concise instruction is used; below that threshold the
softer evidence sentence is retained.

The matched Qwen3-1.7B proxy used the same:

- 134 public no-op states;
- six games;
- tree model and top-two candidate set;
- greedy decode;
- prompt output contract;
- non-SPACE second-choice reorder.

## Prompt result

| Arm | Sample | Game macro | W/T/L | Adherence |
|---|---:|---:|---:|---:|
| base | 36.57% | 48.34% | - | 5.97% |
| old system prior | 49.25% | 50.94% | 1/5/0 | 6.72% |
| effect evidence | **61.94%** | **64.04%** | **2/4/0** | **41.79%** |
| effect short, all margins | 93.28% | 83.03% | 3/2/1 | 90.30% |
| effect short, margin>=0.20 | 91.79% | 75.41% | 2/4/0 | 86.57% |
| tiered short/long | **91.79%** | **75.41%** | **2/4/0** | **88.06%** |
| effect unordered | 68.66% | 60.17% | 2/4/0 | 26.87% |
| effect scored | 70.90% | 58.00% | 2/4/0 | 9.70% |
| effect narrow | 67.91% | 54.77% | 1/5/0 | 13.43% |

The short-effect arm without a gate reaches the highest sample accuracy, but
it loses one `ar25` state. Requiring tree margin `>= 0.20` removes that loss
while retaining the `ls20` and `sk48` gains. The selected arm therefore
combines `+27.06pp` game-macro, `2 wins / 4 ties / 0 losses`, 86.57%
adherence, and a paired game-cluster bootstrap 95% interval of
`[0, 0.6040]`.

The stronger `explicit_choice`, `json_enum`, `system_narrow`, and
`system_unordered` variants were rejected because each lost at least one game.

Raw report:
`research/ARC3_TREE_PROMPT_TIERED_QWEN_20261031.json`.

An independent checkpoint, the merged Qwen3-1.7B generic action-advisor model,
was also evaluated with the same selected tiered arm. Its absolute action
accuracy is much lower, but the treatment remained strongly positive:

- expanded game-macro delta `+13.26pp`;
- `7 wins / 5 ties / 1 loss`;
- game-cluster bootstrap 95% `[0.0280, 0.2513]`;
- invalid outputs `0`.

This independently reproduced positive action-selection transfer and zero
losses on a different Qwen3-1.7B checkpoint. It remains a proxy rather than
production Flash-Next evidence.

## Candidate

- directory: `kaggle_kernels/arc3_agi_boys_tree_effect_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-effect-prior`;
- notebook SHA-256:
  `7bc557d26d5f880b05a80c2f34cd972fc5c96ffdc057ad55c7074196d4b59c41`;
- metadata SHA-256:
  `3064335bf203a4d00846abba9884ade992200406eb2f3271ae16858d9255e901`;
- base: the quota-blocked system-prior candidate above;
- public lineage: AGI Boys v83, historical public score `35.35`;
- changed components: title, a margin marker in the embedded tree module, and
  the system-prompt bridge in activation cell `41`; every other source segment
  is byte-exact with the base candidate.

Runtime invariants:

- system-message channel only;
- runtime trigger margin `0.04`;
- concise-prior threshold `0.20`;
- cached candidates retain the original margin and therefore the same tier;
- MOUSE-last abstain;
- non-SPACE second reorder;
- six calls per game and two per level;
- never executes an action;
- missing model or bridge failure is fail-open.

## Verification

- candidate validator: all checks pass;
- actual AGI Boys `ToolAgent` host audit: pass;
- summary-noop and history-noop injection: pass;
- cached and fresh advisories choose the same prompt tier: pass;
- novel state removes the prior: pass;
- MOUSE-last removes the prior: pass;
- base system prompt restoration: pass;
- ARC3 full suite: `698 passed, 6 subtests passed`.

Cross-check report:
`research/ARC3_TREE_PROMPT_TIERED_EXPANDED_ADVISOR_QWEN_20261031.json`.

## Expanded semantic-no-op validation

The selected arm was then evaluated on every unique state in the two public
counterfactual datasets whose immediately preceding action is explicitly marked
as a no-op:

- 191 states;
- 13 games;
- tree predictions remain game-disjoint OOF;
- both models and all prompts match the production candidate.

| Model | Base | Candidate | W/T/L | Paired bootstrap 95% |
|---|---:|---:|---:|---:|
| generic Qwen3-1.7B, batch=4 | 48.39% | 81.11% | 9/4/0 | `[0.1801, 0.4892]` |
| generic Qwen3-1.7B, batch=1 | 43.26% | **78.36%** | **10/3/0** | `[0.2080, 0.5048]` |
| action-advisor Qwen3-1.7B | 18.90% | 32.16% | 7/5/1 | `[0.0280, 0.2513]` |

The production-matched `batch_size=1` arm is the primary result: `+35.10pp`
game-macro, ten game wins, zero losses, and a strictly positive bootstrap
lower bound. `batch_size=4` reproduces the direction with `+32.72pp` and
`9 wins / 4 ties / 0 losses`. The advisor checkpoint remains net positive with
seven wins against one loss.

Evidence:

- `research/ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_BATCH1_QWEN_20261031.json`
- `research/ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_QWEN_20261031.json`
- `research/ARC3_TREE_PROMPT_TIERED_EXPANDED_ADVISOR_QWEN_20261031.json`

No Kaggle push, dev, scoring, or dataset upload was performed.

## Claim boundary

The `+35.10pp` batch=1 expanded result is a Qwen3-1.7B prompt-adherence proxy, not the production
Qwen3.8-Flash-Next and not a complete-game RHAE estimate. It is sufficient to
promote this candidate above the old system prior for a future dev check, not
to claim a leaderboard improvement.
