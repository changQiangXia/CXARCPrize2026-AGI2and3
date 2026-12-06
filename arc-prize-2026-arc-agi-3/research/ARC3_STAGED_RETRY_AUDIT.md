# ARC3 Staged Retry Audit

Created: `2026-10-25T13:32:17.602618+00:00`

Offline independent-pass proxy at deployable model-turn boundaries. A same-context RESET remains unobserved and this is not a hidden-score estimate.

Checkpoint semantics: first observed model-turn boundary at or after the threshold, with the latest 20 settled effects at that boundary.

## Global selection

- Control policy: `(170, 170, 'none', 0.0)`
- Selected policy: `(120, 170, 'noop_hud20', 0.25)`
- Control mean delta: `+0.0750`
- Selected mean delta: `+0.1530`
- Gain over pure 170: `+0.0781`
- Selected W/L/T: `16/0/9`
- Selected minimum game delta: `+0.0000`
- Selected bootstrap lower: `+0.0659`
- Late-success exposures: `2`

## Leave-one-game-out

- Held-out mean delta: `+0.1503`
- Held-out W/L/T: `16/0/9`
- Held-out bootstrap lower: `+0.0657`

## Decision

Keep staged retry: `True`

```json
{
  "gain_over_pure_170_meets_mde": true,
  "no_leave_one_game_out_heldout_loss": true,
  "selected_bootstrap_lower_positive": true,
  "selected_has_no_all_data_game_loss": true
}
```

## State-diversity veto

| Policy | Mean delta | W/L/T | Late exposure | Bootstrap lower |
|---|---:|---:|---:|---:|
| `noop_hud20+unique_state20<=0.45` | +0.1159 | 16/0/9 | 0 | +0.0535 |
| `noop_hud20+unique_state20<=0.40` | +0.1125 | 16/0/9 | 0 | +0.0528 |
| `noop_hud20+effective_change20<=0.60+unique_state20<=0.45` | +0.1061 | 16/0/9 | 0 | +0.0492 |

Keep state veto: `False`
Fallback: noop_hud20-only staged retry

- Veto LOO mean: `+0.1159`
- Veto LOO W/L/T: `16/0/9`
- Veto LOO bootstrap lower: `+0.0535`
- Selected policy counts: `{"(120, 170, 'noop_hud20+unique_state20<=0.45', 0.25)": 25}`

## Late-success exposures

| Game | Run | L1 actions | Early trigger | noop20 | noop40 | effective20 | unique20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| ar25 | 16 | 155 | 127 | 0.250 | 0.475 | 0.750 | 0.800 |
| bp35 | 7 | 127 | 122 | 0.550 | 0.350 | 0.450 | 0.500 |
