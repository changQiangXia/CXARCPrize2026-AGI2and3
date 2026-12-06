# ARC3 Level-1 Retry Dev Request

Status: local-ready; remote request not authorized.

## Question

Does one forced level-1 RESET after 140 actions improve level-1 coverage and
paired RHAE relative to the same H14 policy without retry?

## Exact pair

- Control: `ARC3_HYPOTHESIS_PROBE=1`, `ARC3_HP_LEVEL1_RETRY=0`
- Treatment: `ARC3_HYPOTHESIS_PROBE=1`, `ARC3_HP_LEVEL1_RETRY=1`

## Required telemetry

- retry trigger and action-contract status;
- number of RESET actions executed;
- post-reset level-1 completion;
- level-1 time/actions before and after reset;
- any successful level-1 pass reset after the threshold;
- tokens, actions, timeout, and artifact status.

## Early stop

- RESET contract fails;
- more than 5% of retry checkpoints are blocked;
- any first-action/artifact regression;
- no level-1 coverage improvement at the first two-hour checkpoint.

Do not push, run, or submit without explicit approval.
