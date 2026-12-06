# ARC3 AGI Boys plus tree advisor challenger

Recorded:

- UTC: `2026-10-30T13:41:22Z`
- UTC+8: `2026-10-30T21:41:22+08:00`

## Public signal

A single bounded public-kernel snapshot ranked:

| Kernel | Public score |
|---|---:|
| `romantamrazov/the-agi-boys-i-am-better` | 35.35 |
| `dfranzen/arc-agi-3-milestone-2-solution` | 34.30 |
| `vickyfym/arc-agi-3-lalalia-final` | 33.94 |
| `tantan0327/arc3-franzen-dprime` | 33.55 |
| `jingshuifu/arc3-m2-solution` | 33.22 |

The AGI Boys score belongs to historical version 83. The source currently
resolved by the kernel URL is version 86 with score `0.00`, so the version
identity remains essential.

The source has already been migrated as
`kaggle_kernels/arc3_agi_boys_public_control`. That package preserves the
public v83 harness and uses the `agi_control` profile with optional layers
disabled.

## Local challenger

New package:

- `kaggle_kernels/arc3_agi_boys_tree_advisor/`;
- notebook SHA-256:
  `80ceea26e4c26d3fdf496d318815eb4490cec08f0a4f1fef2c4db042486be6b7`;
- kernel id: `intoxicatinglips/arc3-agi-boys-tree-advisor`;
- metadata attaches the verified RTX PRO 6000 image, public models/source
  bundles, competition, and private tree dataset.

The package preserves all AGI Boys control cells except the title and inserts
exactly three cells immediately before the monitor section:

1. a one-section description;
2. the exact `arc3_tree_direction_advisor.py` module;
3. a fail-open activation cell.

The tree advisor remains:

- pure NumPy;
- advisory only;
- triggered only after observed no-op or repeated visible state;
- limited to six calls per game and two per level;
- margin `0.04`;
- skips primitive advice when the last action was `MOUSE`;
- if the safe top-1 is `SPACE` and the second is not, swaps the two
  displayed actions without changing the candidate set;
- fail-open when the model dataset is absent.

No AGI Boys scheduler, context, vision, animation, action, or optional-layer
profile was changed.

## Matched event replay

The exact AGI Boys 10-game dev event stream was replayed locally at analysis
batch boundaries:

- `1,077` actions;
- `10` games;
- `10` trigger opportunities across `6` games;
- at margin `0.04`, `8` accepted injections;
- at margin `0.10`, `4` accepted injections;
- `2/4` primitive next actions were in the tree top-two.

This confirms that the advisor is not inert on the stronger public lineage.
It does not prove that prompting the primary model with these actions improves
complete-game score.

A second independent AGI Boys run was added:

| Run | Actions | Trigger calls | Triggered games | Accepted at 0.04 | Primitive next actions | Top-two agreement |
|---|---:|---:|---:|---:|---:|---:|
| AGI Boys no-op guard v5 | 1,831 | 10 | 5/10 | 4 | 4 | 3/4 |
| AGI Boys cache-safe v11 | 1,077 | 10 | 6/10 | 8 | 4 | 2/4 |
| Aggregate | 2,908 | 20 | 8/20 | 12 | 8 | 5/8 |

The earlier H84 tree replay had only `1/4` top-two agreement on its primitive
triggered events. This is useful trigger-domain evidence in favor of trying
the AGI Boys lineage, but remains non-causal.

## Validation

`src/validate_arc3_agi_boys_tree_advisor_candidate.py` passes all checks:

- exact 48-cell count (`45 + 3`);
- control head and shifted tail cells exact;
- embedded module and model hashes exact;
- exactly one module cell and one activation cell;
- competition, public source bundle, both public models, and private tree
  dataset attached;
- private GPU kernel with internet disabled, RTX PRO 6000;
- runtime wrapper install, top-two injection, and missing-model fail-open all
  pass;
- the real AGI Boys `ToolAgent._build_user_prompt` and `_ensure_session`
  signatures match the wrapper bindings;
- the advisor binds the actual host class hooks, not only a generic mock;
- both the history-noop and `previous_step_summary` no-op paths inject;
- repeated same-state advice is served from the advisor cache without a
  second inference;
- all authorization flags closed.

## Counterfactual modality audit

The audit restored all `20` AGI Boys trigger states in the exact public engine
and executed tree top-one/top-two actions against the restored boards:

| Cohort | States | Top-1 changed board | Top-2 any changed |
|---|---:|---:|---:|
| all triggers | 20 | 7/20 | 11/20 |
| last action MOUSE | 11 | 1/11 | 2/11 |
| last action control/RESET | 9 | 6/9 | 9/9 |

This justified a conservative modality gate: when the last action is MOUSE,
the advisor abstains rather than recommending a primitive control. The gate
keeps the much stronger control/RESET cohort and removes the weak click-last
cohort. It is enabled only in this AGI Boys challenger.
After applying the later non-`SPACE` reorder, the remaining control/RESET
cohort reaches `7/9` top-1 changed and `9/9` top-2 changed.

## Non-SPACE reorder

A deterministic candidate-set-preserving reorder was also tested offline:
when the v4 safe top-1 is `SPACE` and the second safe action is not, put the
non-`SPACE` action first.

| Cohort | Base top-1 | Reordered top-1 | Gain | Loss | Top-2 |
|---|---:|---:|---:|---:|---:|
| public OOF | 305/331 | 309/331 | +4 | 0 | unchanged |
| public no-op | 122/134 | 125/134 | +3 | 0 | unchanged |
| dense Skyfall | 207/216 | 209/216 | +2 | 0 | unchanged |

The rule is enabled only in the AGI Boys challenger. It is a semantic reorder,
not a new model; the top-two candidate set remains exact.

A stratified 20,000-permutation robustness check was added:

| Cohort | Observed gain | Loss | One-sided p | Bootstrap mean-delta 95% CI |
|---|---:|---:|---:|---:|
| public OOF | +4 | 0 | 0.0312 | [0, 0.786] |
| dense Skyfall | +2 | 0 | 0.6617 | [0, 1.5] |

The public OOF labels were used to discover the rule, so that p-value is not
independent confirmation. The dense-panel result is not statistically
distinguishable from its permutation null. The reorder is retained only as a
zero-loss experimental gate in this challenger, not as a proven score gain.

Machine report:
`research/ARC3_AGI_BOYS_TREE_ADVISOR_VALIDATION.json`.
Actual-host runtime audit:
`research/ARC3_AGI_BOYS_TREE_HOST_RUNTIME_20261030.json`.
Replay:
`research/ARC3_TREE_DIRECTION_AGI_BOYS_REPLAY_20261030.json`.
Multi-run evidence:
`research/ARC3_TREE_DIRECTION_AGI_BOYS_MULTIRUN_AUDIT_20261030.json`.
Counterfactual execution:
`research/ARC3_AGI_BOYS_TREE_COUNTERFACTUAL_AUDIT_20261030.json`.
Reorder robustness:
`research/ARC3_TREE_SPACE_REORDER_ROBUSTNESS_20261030.json`.

## Claim boundary

`35.35` is public historical source evidence, not a measured score for this
treatment. The package has not been pushed, run, or submitted.

This is the highest-upside local ARC3 challenger, but the existing memory-tree
finalist has stronger local no-op/Skyfall evidence. Any remote dev remains
subject to explicit user approval.

No Kaggle push, dev run, or scoring submission was performed.
