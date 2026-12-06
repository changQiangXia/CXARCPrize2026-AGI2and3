# ARC3 Early Fork plus Scheduler Dev Request

Status: local-ready; remote request not authorized.

## Question

Do the early level-1 goal fork and the level-1 priority floor improve paired
RHAE and level-1 coverage independently or together?

## Factorial arms

- Base: `ARC3_HP_EARLY_FORK=0`, `ARC3_LEVEL1_PRIORITY_FLOOR=0`
- Fork: `ARC3_HP_EARLY_FORK=1`, `ARC3_LEVEL1_PRIORITY_FLOOR=0`
- Scheduler: `ARC3_HP_EARLY_FORK=0`, `ARC3_LEVEL1_PRIORITY_FLOOR=1`
- Stack: `ARC3_HP_EARLY_FORK=1`, `ARC3_LEVEL1_PRIORITY_FLOOR=1`

All arms use the same notebook with `ARC3_HYPOTHESIS_PROBE=1`.

## Early stopping

- stop a remote run that fails floor/probe installation;
- stop the scheduler branch if the first two-hour checkpoint does not show
  higher fresh-game coverage;
- stop if any arm produces a first-action or artifact regression;
- do not submit any arm without a separate explicit approval.
