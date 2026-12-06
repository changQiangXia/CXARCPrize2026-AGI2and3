# H2F: State-Diversity Veto for Staged Retry

Recorded:

- UTC: `2026-10-25T13:30:37Z`
- UTC+8: `2026-10-25T21:30:37+08:00`

## Motivation

The selected no-op-only staged retry has two late-success exposures. Their
visible `unique_state20` values at the early turn boundary are `0.80` and
`0.50`, indicating that the trajectories still produced relatively many
distinct states.

## Pre-registration

Test only three deterministic vetoes on top of the existing
`noop_hud20 >= 0.25` gate:

1. `unique_state20 <= 0.45`
2. `unique_state20 <= 0.40`
3. `effective_change20 <= 0.60 and unique_state20 <= 0.45`

The checkpoint and late fallback remain the first model-turn boundaries at or
after actions `120` and `170`.

Keep only if a policy:

- removes both late-success exposures;
- has no game-level loss;
- retains at least `+0.05` proxy gain over pure 170;
- has no leave-one-game-out held-out loss;
- is selected consistently across folds.

Otherwise retain the current no-op-only staged retry.

## Status

Completed. Rejected. The no-op-only staged retry remains unchanged.

## Result

All three vetoes removed both observed late-success exposures and retained
zero game losses. The best was:

```text
noop_hud20 >= 0.25 and unique_state20 <= 0.45
```

| Policy | Mean delta | Gain over pure 170 | W/L/T | Late exposure |
|---|---:|---:|---:|---:|
| current no-op only | `+0.1530` | `+0.0781` | `16/0/9` | `2` |
| unique20 <= 0.45 | `+0.1159` | `+0.0409` | `16/0/9` | `0` |
| unique20 <= 0.40 | `+0.1125` | `+0.0376` | `16/0/9` | `0` |
| effective20<=0.60 + unique20<=0.45 | `+0.1061` | `+0.0311` | `16/0/9` | `0` |

The best veto was selected in all 25 leave-one-game-out folds and had zero
held-out losses. However, its gain over pure 170 is only `+0.0409`, below the
preregistered `+0.05` MDE.

Decision: reject the veto and retain the current no-op-only staged retry.
Removing both late-success exposures costs too much expected proxy gain.

Reports:

- `research/ARC3_STAGED_RETRY_AUDIT.json`
- `research/ARC3_STAGED_RETRY_AUDIT.md`
