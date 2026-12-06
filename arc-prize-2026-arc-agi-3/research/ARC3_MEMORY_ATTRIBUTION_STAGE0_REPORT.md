# ARC3 Memory Attribution Stage-0 Gate

One-pass/arm readiness gate only. Score noise is not used for memory attribution.

- Passes per arm: `1`
- Advance to four passes: `False`

## Checks

- `control_config_disabled`: `True`
- `control_status_disabled`: `True`
- `treatment_config_enabled`: `True`
- `treatment_status_enabled`: `True`
- `treatment_recorded_level`: `True`
- `panel_complete`: `False`
- `records_valid`: `True`
- `no_level1_coverage_regression`: `True`
- `no_game_lost_two_levels`: `True`
