# ARC2 forced extra-view failure panel

Recorded: `2026-10-31T16:02:21Z`

Status: `reject_extra_view_mechanism_after_seed2_failure`

## Scope

Six evaluation tasks whose original A/B pool missed truth were run serially with
one worker:

```text
7ed72f31  2b83f449  8e5c0c38
3e6067c3  31f7f899  8b7bacbf
```

`LEVEL1_RHO` was set to zero and every output was forced through the extra-view
branch. This intentionally tested efficacy first, not deployability.

## Result

| Task units | Control | Extra views |
|---|---:|---:|
| Score | 16.667 | **25.000** |
| Solved outputs | 2 / 10 | **3 / 10** |
| Delta | - | **+0.5 task unit** |

Gained:

- `8e5c0c38_0`.

Lost: none. Attempt 1 stayed identical.

The base run had only one wrong candidate for `8e5c0c38_0`. Extra views added
the exact grid at rank 1; the bridge moved it to `attempt_2` while preserving
the control `attempt_1`.

The same task's second output was already solved by the control.

## Time budget

Five of six tasks hit their per-task budget. This makes the forced-all policy
unacceptable for deployment even though the paired gain is real.

The strict `base_c1 <= 4` gate:

- excludes `31f7f899` (`c1=11`);
- retains `8e5c0c38_0`;
- has zero losses.

This reduces unnecessary extra work but does not by itself prove runtime
feasibility on the hidden set.

## Decision

- Reject the forced-all-extra policy.
- Close the confidence-gated extra-view branch after the independent seed
  produced 14 `.x` files without timeout but failed to generate the exact
  `8e5c0c38_0` truth.
- Do not integrate or push the gated candidate.

The replication uses seed `307/3042/3002`, the original confidence gate and
one worker. No Kaggle API, push, dev, upload or scoring is authorized.

## Evidence

- machine report:
  `research/ARC2_EXTRA_VIEWS_FAILURE_PANEL_20261031.json`;
- runner:
  `src/run_arc2_woguoat_extra_views_panel.py`;
- plan:
  `research/experiments/plans/arc2_extra_views_failure_panel.json`;
- second-seed plan:
  `research/experiments/plans/arc2_extra_view_seed2_replication.json`.
