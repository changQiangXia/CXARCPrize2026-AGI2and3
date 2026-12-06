# ARC2 Astra expert local audit

Timestamp: `2026-10-30T11:20Z` / `2026-10-30T19:20+08:00`

## Source

Public notebook:

- `evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc`
- verified public kernel score at audit time: `32.64`;
- new mechanism: conservative, ID-independent D4 context-completion expert;
- expert runs after neural selection, preserves `attempt_1`, and only replaces
  `attempt_2` after leave-one-out demonstration checks and context confidence.

Local audit implementation:

`src/audit_arc2_astra_expert.py`

## Paired 120-task result

Baseline:

- existing local A+B rank-fusion submission;
- 29 fully solved tasks;
- 7 partially solved tasks;
- 32.333 task units, or `26.944%`.

Astra expert:

- promoted one output: `0934a4d8_0`;
- outputs gained: `0934a4d8_0`;
- outputs lost: none;
- 30 fully solved tasks;
- 7 partially solved tasks;
- 33.333 task units, or `27.778%`;
- paired delta: `+0.833` points.

Audit artifacts:

- `research/ARC2_ASTRA_LOCAL_AUDIT.json`
- `research/submission_local_astra.json`

Runtime:

- CPU-only;
- approximately 2.8 seconds on the complete 120-task public evaluation set.

## Dev v3 replay

Replaying the expert on the already-validated four-task dev v3 submission
confirms the integration path:

- before: `3.0` task units / `2.5%`;
- after: `4.0` task units / `3.3333%`;
- promoted exactly `0934a4d8_0`;
- no outputs lost;
- the promoted task is inside the configured dev commit scope.

Artifacts:

- `research/ARC2_ASTRA_DEV_V3_REPLAY.json`
- `research/submission_arc2_dev_v3_astra.json`

## Two public-seed replication

The same expert was applied to both independent public NVARC seed archives:

| Seed | Before | After | Delta | Gained | Lost |
|---|---:|---:|---:|---|---|
| seed 0 | 28.472% | 29.306% | +0.833 | `0934a4d8_0` | none |
| seed 1 | 26.528% | 27.361% | +0.833 | `0934a4d8_0` | none |

Both runs promoted only `0934a4d8_0`. This is a replicated action, not a
single-run threshold artifact. Artifacts:

- `research/ARC2_ASTRA_TWO_SEED_AUDIT.json`
- `research/ARC2_ASTRA_SEED0_AUDIT.json`
- `research/ARC2_ASTRA_SEED1_AUDIT.json`

## Safety checks

- exactly one output promoted;
- `attempt_1` unchanged for every task/output;
- task set and output counts unchanged;
- every resulting grid is rectangular, nonempty, at most 30x30, and uses colors
  0..9;
- no exception or timeout.

## Decision

Keep this expert as a candidate postprocessor. The local gain is small but
clean and operationally cheap. It remains unvalidated on hidden tasks and does
not justify a dev or scoring run without user approval.
