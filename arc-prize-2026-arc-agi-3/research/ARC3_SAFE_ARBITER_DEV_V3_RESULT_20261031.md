# ARC3 Safe Arbiter Dev v3 Result

Recorded: `2026-10-31T03:48:21Z`

## Version status

- version 3: `KernelWorkerStatus.COMPLETE`;
- version 4: `KernelWorkerStatus.CANCEL_ACKNOWLEDGED`;
- re-pushing v4 would not add information because v3 already produced the
  complete benchmark and submission artifacts.

## Complete dev result

| Metric | Result |
|---|---:|
| Games | 10 |
| Full wins | 5 |
| Mean score | 71.082 |
| Median score | 76.07 |
| Completed levels | 59 / 72 |
| Actions | 2,334 |
| Generated tokens | 1,486,816 |
| Duration | 45m 23s |

| Game | Score | Levels |
|---|---:|---:|
| ar25 | 58.333 | 6 / 8 |
| ft09 | 97.883 | 6 / 6 |
| lp85 | 100.000 | 8 / 8 |
| r11l | 28.571 | 3 / 6 |
| re86 | 40.976 | 5 / 8 |
| sb26 | 100.000 | 8 / 8 |
| sc25 | 77.136 | 6 / 6 |
| tr87 | 100.000 | 6 / 6 |
| tu93 | 32.920 | 5 / 9 |
| vc33 | 75.000 | 6 / 7 |

## Arbiter execution

- 323 safe-arbiter checks;
- 3 high-confidence replacements;
- 0 repeat-noop replacements;
- 0 errors;
- all three replacements were high-confidence:
  `UP -> RIGHT` at margin `0.36526`,
  `SPACE -> RIGHT` at margin `0.318689`,
  `LEFT -> UP` at margin `0.295139`.

The runtime therefore exercised the new mechanism rather than merely loading
it.

## Attribution boundary

Compared with the historical composite-family control
`remote_outputs/v3_control_safe_match_v2`, v3 is:

- mean score `46.594 -> 71.082`, paired delta `+24.488`;
- game-bootstrap 95% CI `[+10.443, +39.130]`;
- full wins `1 -> 5`;
- completed levels `46 -> 59`;
- score outcomes `6 wins / 3 ties / 1 loss`;
- level outcomes `6 wins / 4 ties / 0 losses`.

However, the historical run is not an exact AGI Boys v83 parent without the
arbiter. It belongs to the nonregressive composite family. The `+24.488`
difference therefore cannot be assigned causally to the arbiter and is not a
hidden-score estimate.

## Decision

Keep v3 as the strongest complete dev evidence in the current tree-effect
lineage, but do not re-push the cancelled v4 and do not spend scoring without
explicit approval. The next evidentiary need is an exact same-lineage control
or a denser local matched evaluation.

## Post-dev fork audit

The exact native-state audit and the history-wide opportunity scan are now
complete:

- all three runtime replacements were restored exactly;
- the `ar25` same-suffix divergence is real but policy-biased;
- all three forks can rejoin a common durable state within two extra actions
  in each branch;
- only 13 strict replacement opportunities occur across 31,902 archived
  actions (`0.041%`), all in `ar25` level 2;
- 12 previously uninstrumented `UP -> RIGHT` opportunities are one-action
  shortcuts, not capability changes.

Decision: `dev_complete_insufficient_effect_for_next_dev`.

## Parametric OOD safety result

The v4 tree model was evaluated on parametric-25 at seed `10000` without
training on that set:

- immediate-effect top-1: `96.41%`;
- high-confidence replacements: `166`;
- route-preserving replacement forks: `1.81%` (`3/166`);
- actual route forks: `100%`.

The model therefore predicts immediate board change very well but is not a
progress-safe action arbiter on unseen generated games. The safe-arbiter
candidate is now `held_route_unsafe_ood`; its v3 dev result does not justify
promotion.

Evidence:

- `research/ARC3_SAFE_ARBITER_BREAKTHROUGH_GATE_20261031.md`
- `research/ARC3_SAFE_ARBITER_V3_REPLACEMENT_FORK_AUDIT_20261031.md`
- `research/ARC3_SAFE_ARBITER_MINED_REPLACEMENT_FORKS_20261031.md`
