# H17: Early Fork plus Level-1 Coverage Scheduler

Registered:

- UTC: `2026-10-24T20:37:00Z`
- UTC+8: `2026-10-25T04:37:00+08:00`

Status: **rejected by local scheduler sensitivity scan**.

## Hypothesis

The tested branch combined the early level-1 goal fork with a conservative
scheduler floor. They target different score sources:

- the fork changes the first few decisions of an attempt;
- the floor protects fresh-game discovery with a priority floor of `250` for
  level 1 during the first `75` actions.

The mixed control/click v2 stack is excluded because its strict matched audit
did not establish a robust canonical-state gain.

## Candidate

- Directory:
  `kaggle_kernels/candidate_duck_memory_early_fork_scheduler/`
- Global switch: `ARC3_HYPOTHESIS_PROBE=1`
- Fork control/treatment:
  `ARC3_HP_EARLY_FORK=0` / `ARC3_HP_EARLY_FORK=1`
- Scheduler control/treatment:
  `ARC3_LEVEL1_PRIORITY_FLOOR=0` / `ARC3_LEVEL1_PRIORITY_FLOOR=1`

The model, serving stack, memory layer, scheduler formula outside level 1,
active stream count, context limits, and inherited v1 operators are unchanged.

## Offline evidence

Early-fork route selection:

| Offset | Checkpoints | Current rank-1 | Fork rank-1 |
|---:|---:|---:|---:|
| 4 | 172 | 0.250 | 0.320 |
| 8 | 153 | 0.209 | 0.379 |

Skyfall offset 8:

- `9/16` rank-1 probes reach the verified canonical state;
- zero execution errors.

Coverage scheduler, 110 replicated profiles:

| Horizon | Base started | Coverage started | Base projected levels | Coverage projected |
|---:|---:|---:|---:|---:|
| 2h | 96 | 110 | 85.30 | 88.03 |
| 6h | 110 | 110 | 104.91 | 105.34 |
| 9h | 110 | 110 | 107.38 | 107.36 |

Exact base-priority floor sensitivity:

| Horizon | Base priority | Floor 250 | Floor 1000 | Floor 5000 |
|---|---:|---:|---:|---:|
| 2h projected levels | 84.60 | 84.49 | 83.41 | 85.30 |
| 2h started games | 97 | 97 | 97 | 96 |
| 6h projected levels | 106.16 | 106.14 | 106.21 | 106.16 |
| 9h projected levels | 107.12 | 107.12 | 107.12 | 107.12 |

No tested floor approaches the hard coverage policy's `110/110` admission.
The floor therefore fails its primary early-coverage objective. The hard-slice
coverage policy improves the 2-hour proxy but is approximately neutral by the
6-9 hour horizon and requires a much larger scheduler rewrite.

## Factorial protocol

Use four arms with the same notebook and fixed panel:

| Arm | Fork | Scheduler floor |
|---|---:|---:|
| Base | 0 | 0 |
| Fork | 1 | 0 |
| Scheduler | 0 | 1 |
| Stack | 1 | 1 |

Four paired passes per arm for screening; eight passes before finalist status.

Promotion:

- at least `+1.0` mean paired RHAE for one arm;
- at least `+2` net completed levels;
- higher level-1 coverage than the base arm;
- no loss of two or more levels in any game;
- game-cluster bootstrap lower bound above zero;
- scheduler status installed and at least 90% of eligible games observed;
- zero timeout, first-action, action-contract, or artifact regressions.

Early kill:

- if the scheduler floor does not install, stop;
- if the scheduler arm does not increase started/covered games by the 2-hour
  checkpoint, stop the scheduler branch;
- if the fork or stack loses level-1 coverage, reject the stack;
- if gains depend on one game or one pass, reject;
- if neither arm clears the MDE after four passes, return to model adaptation
  instead of adding another prompt layer.

## Local gate

- Full suite: `186/186` tests pass.
- Static readiness: candidate validation passes all checks.
- Notebook SHA-256:
  `1d2861977ef41d6bc3048b47fe592268007581e97dc0e15410ba819c4ea63fcd`.
- Priority module SHA-256:
  `cc91e6b49c78bc346c7d067945840a55fec807e7b293190073d5951aa5bb17c6`.

No remote dev or competition submission has been performed.

## Decision

Reject `candidate_duck_memory_early_fork_scheduler`. Keep only the
`candidate_duck_memory_early_fork` branch as an unmeasured operator candidate.
Do not spend a remote dev run on the floor scheduler.
