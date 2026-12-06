# ARC2 conditional-C full-pool audit

Recorded:

- UTC: `2026-10-30T15:42:36Z`
- UTC+8: `2026-10-30T23:42:36+08:00`

## Decision

`H_CONDITIONAL_C_FULLPOOL` is killed as evidence of a unique production gain.
The conditional-C selector remains shadow-only and must not replace the ARC2
Astra finalist.

No Kaggle kernel, dev run, retry, dataset upload, or competition submission was
performed.

## Matched full-pool result

The historical independent `.p2` tail was replayed as a synthetic `.p3` C
stream. Ground truth was used only after answer-free task routing and selection.
All arms use the same 120 evaluation tasks and two attempts per output.

| Arm | Score | Solved outputs |
|---|---:|---:|
| Primary KGMon | 26.1111% | 42 |
| Fixed-q0.4 rank fusion, equal 32-task budget | 26.9444% | 44 |
| Conditional-C q=0.4, support<=3, 32 tasks | 26.9444% | 44 |

The fixed and conditional arms recover exactly the same outputs:

- gained: `36a08778_1`, `8e5c0c38_1`;
- lost: none;
- conditional-only gains: none;
- conditional-only losses: none.

The paired conditional-vs-fixed delta is exactly `0.0` with a degenerate
`[0.0, 0.0]` 20,000-iteration bootstrap interval.

## Routing finding

The small exact selector panel selected only `b5ca7ac4`, but that does not
transfer to the full 120-task pool:

- its primary top-1 KGMon is `-4.634979`;
- the q=0.4 threshold is `-4.651521`;
- it is therefore just `0.016541` above the confidence cutoff;
- increasing the quantile makes it eligible but still does not move it into
  the first 32 task slots;
- none of the 72 pre-registered support-cap/quantile combinations selects it.

The default route also ranks six outputs with no primary candidate first. Those
uncovered tasks consume six of the 32 tail slots. The route then truncates the
remaining ranked set from 51 tasks to 32, omitting 19 eligible tasks.

This is a router-design failure, not evidence that a better independent C pass
cannot help. It does invalidate the current small-panel-to-full-pool assumption.

## Robustness grid

The audit enumerated six support caps (`1`, `2`, `3`, `4`, `8`, unbounded)
across twelve quantiles (`0.30` through `1.00`):

- no cell exceeds `26.9444%`;
- caps `2`, `3`, `4`, `8`, and unbounded all produce the same solved-output set
  as fixed-q0.4 on the same 32-task budget;
- cap `1` drops `8e5c0c38_1` and falls to `26.5278%`;
- no cell has a conditional-only solved output;
- the 32-task cap is saturated throughout the relevant grid.

## Consequence

Do not build another conditional-C promotion that merely changes the quantile
or support cap. The next routing experiment must solve at least one of these
problems without labels:

1. decide whether uncovered tasks deserve one of the scarce tail slots;
2. use primary candidate instability, top-1 disagreement, or margin features
   instead of a single global KGMon cutoff;
3. preserve targeted low-support tasks such as `b5ca7ac4` without assuming
   that their absolute confidence ranks in the global bottom 32;
4. evaluate task routing out of fold rather than fitting a rule to all 120
   oracle outcomes.

## Verification

- new audit unit tests: `3 passed`;
- complete ARC2 suite: `38 passed`;
- JSON parsed under a strict non-finite-number rejector;
- no remote or scoring authorization was created.

## Artifacts

- audit script: `src/audit_arc2_conditional_c_full_pool.py`;
- unit test: `tests/test_arc2_conditional_c_full_pool.py`;
- machine-readable report:
  `research/ARC2_CONDITIONAL_C_FULL_POOL_AUDIT_20261030.json`;
- experiment ledger:
  `research/experiments/arc2_plan.json`.
