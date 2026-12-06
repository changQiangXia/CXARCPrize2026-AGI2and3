# ARC3 Local Horizon and Scheduler Simulation

Recorded:

- UTC: `2026-10-25T20:35:00Z`
- UTC+8: `2026-10-26T04:35:00+08:00`
- Evidence tier: E3 event-rate simulation

## Question

Can the missing-level problem after safe v3 be investigated locally, and does
more wall-clock budget by itself appear sufficient?

## Local capability

Available:

- RTX 4080 SUPER with `32,760 MiB` VRAM;
- host memory limit `62 GiB`;
- 25 exact public game environments;
- safe-v3 and V3-v4 matched event/request/benchmark artifacts;
- public multi-pass action profiles;
- scheduler, replay, RHAE, counterfactual, and policy unit-test tooling.

Not available locally:

- the exact Qwen3.8-Flash-Next production serving replica;
- 10 simultaneous 118K-token streams;
- the approximately `94.5 GiB` VRAM and `125.5 GiB` host-memory serving
  envelope reported for the production family.

Therefore, local execution can test mechanism logic, scheduling, replay,
classification, and score accounting. It cannot establish the exact production
model's per-turn policy behavior.

## Ten-game horizon simulation

Input:

- `remote_outputs/safe_noprog_stage0_v3`;
- eight unfinished games;
- 10 slots;
- observed action, token, context-growth, and wall-clock rates;
- leave-one-game-out Kaplan-Meier action-count proxy.

Artifact:

`research/ARC3_SAFE_V3_LOCAL_SCHEDULER_HORIZONS_20261026.json`

| Horizon | Projected current-level completions | Coverage at p >= 0.5 |
|---:|---:|---:|
| 25 min | 6.93 / 8 | 8 |
| 50 min | 7.69 / 8 | 8 |
| 54 min | 7.72 / 8 | 8 |
| 90 min | 7.89 / 8 | 8 |

At this panel size, all 10 games occupy slots at once, so FCFS, base, D-prime,
and coverage variants are indistinguishable. The projection suggests that
extra wall-clock may recover less than one current-level completion, but the
action-count survival proxy is too weak to treat that as a model-behavior
forecast.

## 110-game scheduler stress

To expose slot contention, the eight unfinished safe-v3 profiles were
replicated into a synthetic 110-game workload. This is a scheduler stress test,
not a hidden-game distribution estimate.

| Policy | All started | Min active | P10 active | Median active | Max active | Handovers |
|---|---:|---:|---:|---:|---:|---:|
| FCFS | yes | 2137s | 2749s | 3027s | 3105s | 315 |
| base | yes | 1491s | 1491s | 2282s | 6276s | 321 |
| D-prime | yes | 1465s | 1465s | 2219s | 10225s | 312 |
| coverage + FCFS, 300s slices | yes | 2711s | 2749s | 2985s | 3062s | 293 |
| coverage + D-prime, 300s slices | yes | 600s | 831s | 1619s | 13203s | 292 |

Observations:

- Every stress policy starts every game by 9 hours.
- FCFS gives the tightest allocation, but it does not exploit deeper games.
- D-prime creates a long tail: one game receives up to `10,225s`, while the
  bottom tenth receives about `1,465s`.
- A naive 300-second coverage round-robin pushes the minimum active time down
  to `600s` under D-prime and does not by itself solve fairness.

The simulator currently measures allocation, actions, tokens, handovers, and
coverage. It does not predict level completion or RHAE for policies different
from the recorded trajectory.

## Conclusion

Local experimentation is useful, but the next experiment must add a calibrated
completion/value model rather than tuning scheduler constants against action
counts.

Immediate local sequence:

1. fit a game-disjoint level-completion hazard model from public trajectories;
2. replace the instantaneous Kaplan-Meier proxy with that calibrated model;
3. compare policies by projected weighted RHAE and opportunity cost;
4. replay deterministic memory/action mechanisms through the exact public
   engines;
5. reserve the exact production model only for a final matched remote check.

## Claim boundary

The numbers above are E3 simulations. They are not measured model completions,
RHAE, or evidence that D-prime, coverage slicing, or extra wall-clock improves
the hidden leaderboard.
