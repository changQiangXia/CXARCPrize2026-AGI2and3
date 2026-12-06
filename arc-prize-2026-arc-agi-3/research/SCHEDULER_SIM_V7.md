# ARC-AGI-3 Scheduler Simulation from v7

Recorded:

- UTC: `2026-10-21T19:59:28Z`
- UTC+8: `2026-10-22T03:59:28+08:00`

Evidence tier: E3 offline event-rate simulation.

## Inputs

- `remote_outputs/candidate_duck_dprime_v7/benchmark.json`
- the 15 v7 per-game request logs and action event logs;
- `research/public_audit_100.json`;
- the D-prime priority formula embedded in the candidate notebook;
- candidate context budget `118,272` tokens and trim target `58,880`.

For every game, the simulator measures actions/second, generated-token/second,
context-growth/second, level, actions/tokens spent on the current level, and
mean completed-level token cost. It then advances those rates through the
10-slot gate and performs a handover only when the simulated context reaches
the trim threshold.

Projected current-level completion uses leave-one-game-out Kaplan-Meier curves
from the public action counts. It is a scheduling proxy, not a prediction of
hidden RHAE.

## Results

| simulated horizon | policy | all games started | context trims | projected current-level completions | coverage at p>=0.5 | minimum active time |
|---:|---|---:|---:|---:|---:|---:|
| 600s | FIFO, 10 slots | no | 1 | 9.41 | 10 | 0s |
| 600s | D-prime, 10 slots | no | 0 | 9.87 | 11 | 0s |
| 1200s | FIFO, 10 slots | yes | 13 | 12.69 | 15 | 471s |
| 1200s | D-prime, 10 slots | yes | 12 | 12.64 | 15 | 148s |
| 2400s | FIFO, 10 slots | yes | 41 | 14.31 | 15 | 1226s |
| 2400s | D-prime, 10 slots | yes | 40 | 14.26 | 15 | 990s |

The first projected context trim occurs between roughly `548s` and `997s`
across the 15 games. This explains why the 600-second v7 configuration cannot
exercise the scheduler: the last five sessions wait behind the first ten, and
their short slices begin only after those slots release.

## Decision

- Reject another 600-second scheduler check as uninformative.
- Set the minimal dev slice to `1200s` per game while keeping outer
  concurrency at 15 and the internal active gate at 10.
- Use this one dev run only to verify all-session admission, real context
  trim, priority handover, clean guard settings, and artifact completion.
- Do not claim that D-prime improves score. The corrected fresh-queue
  semantics give a local proxy of `12.64` versus FIFO's `12.69` at 1200
  seconds and `14.26` versus `14.31` at 2400 seconds. The conservative model
  assumes no unobserved future level progress, so this is not a score verdict,
  but it provides no local evidence for a scheduler gain.
- A local score claim still requires a trajectory-aware replay or a separately
  approved replicated remote comparison.

## Reproduction

```bash
python3 src/arc3_scheduler_sim.py \
  --run-dir remote_outputs/candidate_duck_dprime_v7 \
  --public research/public_audit_100.json \
  --horizons 600 1200 2400 \
  --slots 10 \
  --output research/SCHEDULER_SIM_V7.json
```
