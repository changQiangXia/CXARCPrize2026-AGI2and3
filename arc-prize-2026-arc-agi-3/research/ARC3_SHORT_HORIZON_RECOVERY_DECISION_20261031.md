# ARC3 Short-Horizon Recovery Decision

Recorded:

- UTC: `2026-10-31T05:37:00Z`
- UTC+8: `2026-10-31T13:37:00+08:00`

## Decision

Reject the first short-horizon route-recovery ranker. It failed two independent
gates:

1. the full preregistered depth/search configuration exceeded the 30-minute
   cost ceiling and was terminated;
2. the cheaper leakage-free pilot ranked below the repeat-last baseline.

No adapter, candidate integration, Kaggle push, dev run, or scoring submission
was performed.

## Leakage audit

The first cheap pilot reported OOF top-1 `62.69%` versus random `29.18%` and
repeat-last `50.75%`.

That result is invalid. Candidate features included the successor board after
executing the candidate action. The runtime does not possess that board before
choosing an action. The report was renamed with `LEAKY` and its decision was
changed to `invalidated_post_action_feature_leakage`.

Evidence:

- `research/ARC3_SHORT_HORIZON_ROUTE_RECOVERY_LEAKY_PILOT_20261031.md`
- `research/ARC3_SHORT_HORIZON_ROUTE_RECOVERY_LEAKY_PILOT_20261031.json`

## Leakage-free pilot

After restricting features to pre-action observables:

- current board;
- candidate action;
- prior actions;

the pilot retained:

- 67 checkpoint groups;
- 307 candidate actions;
- 90 positive recovery candidates;
- 12 games.

Game-disjoint OOF:

| Metric | Result |
|---|---:|
| Model top-1 | 47.76% |
| Random-hit | 29.18% |
| Repeat-last | **50.75%** |
| Mean game delta vs random | +17.77pp |
| Game W/T/L vs random | 9 / 1 / 2 |
| Game-cluster 95% CI vs random | [+6.59pp, +28.75pp] |
| No-action-one-hot ablation top-1 | 50.75% |

The model beat random but did not beat the trivial repeat-last baseline, and
removing action one-hot features collapsed it exactly to repeat-last behavior.
This is not actionable for a runtime arbiter.

Evidence:

- `research/ARC3_SHORT_HORIZON_ROUTE_RECOVERY_PREACTION_PILOT_20261031.md`
- `research/ARC3_SHORT_HORIZON_ROUTE_RECOVERY_PREACTION_PILOT_20261031.json`

## Cost gate

The full preregistered offset/search configuration:

```text
offsets = 2, 4, 8
extra recovery actions = up to 4
```

was terminated at `30m30s`, after the 30-minute ceiling. Its partial run
produced no report and cannot be used as evidence.

## Updated evidence boundary

The deferred “2–5-step recovery/progress labels” direction is now marked
`rejected_first_pilot`, not merely `deferred`.

Any future attempt must:

1. use only pre-action observables;
2. beat repeat-last, not only random;
3. preserve performance in an action-one-hot ablation;
4. complete within the declared cost ceiling;
5. pass independent OOD evaluation before integration.

## Verification

- full isolated project suite:
  `744 passed, 6 subtests passed` in the Python 3.12 Kaggle environment;
- all recovery reports and the preregistration JSON parse successfully;
- no recovery-search process remains running;
- no Kaggle push, dev, or scoring action was made.

## Rich-feature follow-up

A second preregistered pilot used only pre-action observables plus:

- connected-component size and color summaries;
- horizontal, vertical, 180-degree and transpose symmetry;
- interior versus HUD occupancy;
- recent observed action/effect summaries;
- candidate-specific prior effect statistics.

Result:

- top-1 `50.75%`;
- repeat-last `50.75%`;
- game W/T/L versus repeat-last `0/12/0`;
- game-cluster 95% CI `[0.0000, 0.0000]`;
- no-action-one-hot ablation also `50.75%`.

The richer representation collapses exactly to repeat-last. This closes the
current tabular short-horizon ranking line; another attempt requires a
fundamentally different label or policy, not another feature tweak.

Evidence:

- `research/ARC3_ROUTE_RECOVERY_RICH_FEATURES_20261031.md`
- `research/ARC3_ROUTE_RECOVERY_RICH_FEATURES_20261031.json`
- `research/experiments/plans/arc3_route_recovery_rich_features_prereg.json`
