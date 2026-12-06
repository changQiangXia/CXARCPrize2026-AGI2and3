# H2E: Stagnation-Conditioned Staged Retry

Recorded:

- UTC: `2026-10-25T13:17:48Z`
- UTC+8: `2026-10-25T21:17:48+08:00`

## Pre-registration

Control: unconditional one-shot retry at action `170`.

Treatment family:

- early checkpoint `120`, `130`, or `140`;
- late fallback exactly `170`;
- early trigger only when `noop_hud20` or `noop_hud40` crosses a declared
  threshold.

Features are recomputed from the trajectory prefix at each early checkpoint.
The retry remains one-shot and level-1-only.

Primary metric: game-clustered reachability-corrected level-score proxy.

- H0: the staged policy does not beat pure `170`.
- H1: the staged policy beats pure `170` by at least `0.05`.
- Selection: among policies with no training-game loss, maximize the minimum
  per-game delta, then mean delta.
- Confirmation: leave one game out and apply the selected policy to the held
  out game.

## Kill rule

Reject on any all-data game-level loss, any held-out game loss, less than
`+0.05` gain over pure `170`, or a gain concentrated in one or two games.

## Status

Completed. Kept for safe-profile integration. No remote dev, push,
submission, Kaggle polling, or training was performed.

### Measurement amendment

The first provisional audit sampled features at the exact action-120 and
action-170 prefixes. That is not deployable when one model turn executes a
multi-action batch. The amended audit uses the first observed turn boundary at
or after each threshold, computes the latest-20 effect window at that actual
boundary, and charges that actual boundary as the reset cost.

The policy family, threshold, one-shot semantics, maximin objective,
leave-one-game-out protocol, and keep/kill rules are unchanged. Provisional
results are superseded and are not used for promotion.

## Result

The corrected turn-boundary audit chose the following policy:

```text
if noop_hud20 >= 0.25 at action 120:
    RESET once
else:
    RESET once at action 170
```

Global selection:

| Policy | Mean delta | W/L/T | Bootstrap lower | Late-success exposures |
|---|---:|---:|---:|---:|
| pure 170 | `+0.0750` | `14/0/11` | `+0.0331` | `0` |
| staged 120/170 | `+0.1530` | `16/0/9` | `+0.0659` | `2` |

The staged policy gains `+0.0781` over pure 170. Leave-one-game-out held-out
performance is W/L/T `16/0/9`, mean `+0.1503`, bootstrap lower `+0.0657`.
Threshold `0.25` is selected in 24 folds and the adjacent `0.30` threshold
once.

All preregistered keep checks passed. The two late-success exposures are an
explicit cost of earlier stopping and remain visible in the audit.

Reports:

- `research/ARC3_STAGED_RETRY_AUDIT.json`
- `research/ARC3_STAGED_RETRY_AUDIT.md`
- `research/experiments/plans/staged_retry_safe_170.json`

## Claim boundary

This is an offline proxy over independently sampled passes. A reset on the
same model/context is not an independent attempt.
