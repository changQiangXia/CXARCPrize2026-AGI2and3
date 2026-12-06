# ARC3 negative-memory exposure audit

Recorded: `2026-10-31T07:14:49.578771+00:00`

## Method

- runs: `24`
- game traces: `189`
- join abrupt prompt-token drops with exact event action outcomes
- state identity: border-cropped by `4` pixels
- opportunity: repeat a state/action that previously produced no interior gameplay change, after a context cut

## Results

| Metric | Value |
|---|---:|
| Context cuts | 276 |
| Actions | 25118 |
| Repeated state/actions | 1157 |
| Refuted state/action repeats | 17 |
| Post-cut refuted repeats | 1 |
| Opportunity rate | 0.000040 |
| Effective on repeat | 0 |
| Game over on repeat | 1 |
| Level complete on repeat | 0 |
| Runs with opportunity | 1 |
| Games with opportunity | 1 |

Observed request/event traces only. It measures exposure for a state-grounded negative-memory reminder, not causal score gain or production-model compliance.

