# H38: Promote Exact No-op Guard

Promoted: `2026-10-26`

## Hypothesis

Blocking an immediate exact-state known no-op once, with an unconditional
same-action override, improves action efficiency and may preserve enough budget
to complete additional levels.

## Control

Revision-3 cache-safe playbook with `ARC3_NOOP_REPEAT_GUARD=0`.

## Treatment

The same notebook with only:

```text
ARC3_NOOP_REPEAT_GUARD=1
```

All memory, startup, model, scheduler, concurrency, and serving behavior is
shared.

## Guard contract

- key: level, whole-frame state hash, canonical action signature;
- whole-frame state identity retains the conservative border `0`;
- applies from level 2;
- one refusal is overridable by immediately reissuing the same action;
- a successful override removes the record;
- level changes clear the store;
- death and repeat-state guards remain disabled.

## Evidence

Public replicated observation:

- `yongjiehshi/arc3-duck-lab-t06`;
- reported `+16` levels on 25 public games with the no-op guard.

Local counterfactual:

- 111 event files;
- 15,082 actions;
- one potential whole-frame guard block;
- zero later-success conflicts at state border `0`.

The local opportunity is small. Promotion is justified by the replicated public
mechanism and the overridable failure path, not by a local score estimate.

## Validation

- treatment/control differ only in cells `[0, 30]`;
- behavior tests cover block, override, third-attempt block, success
  invalidation, level clearing, and mouse signature normalization;
- Stage-0 requires guard refusal/override telemetry;
- base and Kaggle Python suites pass `499/499`.

## Decision

Freeze as the next enhanced candidate. Do not claim a gain; require explicit
user approval for matched Stage-0.
