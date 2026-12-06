# ARC3 Action-Phase Mod-4 Diagnostic

Created: `2026-10-25T10:27:00Z`

Status: local notebook ready; remote execution not started.
Updated: `2026-10-25T10:46:00Z`

## Question

Does a level-local action-step `mod 4` phase key improve the reversible
phase-failure guard relative to the packaged context-3 key when retry, probe,
and RESET exposure are held fixed?

## Evidence

Against context 3, mod 4 has:

- model panel: `143` failure groups, `394` potential actions,
  `+2.59pp` paired action-rate delta, game-cluster 95% CI
  `[+1.08pp,+4.25pp]`, W/T/L `12/10/3`, one later-success conflict;
- human panel: `24` failure groups, `25` potential actions,
  `+0.08pp` paired action-rate delta, 95% CI
  `[+0.01pp,+0.15pp]`, W/T/L `6/18/1`, zero later-success conflicts;
- the model conflict is `sk48`: `UP` is a no-op at action step 205 and
  succeeds at step 209 in the same phase.

This supports a paired diagnostic, not a replacement claim.

## Arms

| Arm | Kernel | Key |
|---|---|---|
| control | `intoxicatinglips/arc3-phase-guard-retry-on` | context-3 |
| treatment | `intoxicatinglips/arc3-phase-mod4-diagnostic` | action step mod 4 |

Both arms fix probe and RESET exposure on, level-1 retry at 140 on, fork off,
hints off, immediate-repeat latch off, first-action guard off, phase history
`3`, and phase memory at `128` keys.

## Promotion gate

- paired RHAE delta at least `+1.0`;
- positive game-cluster bootstrap lower bound;
- no level-1 coverage regression;
- no game loses two levels;
- no timeout, first-action, schema, or artifact regression;
- successful explicit overrides are not repeatedly blocked;
- phase key mode telemetry is `action_phase`, period `4`;
- hints, immediate-repeat latch, and first-action guard remain inactive;
- phase memory remains bounded to `128` keys.

## Sequential resource plan

Run one pass per arm first. Stage 0 only checks that the context control is
inactive, action-phase treatment is active, at least one phase block occurs,
the panel and records are valid, and there is no level-1 or catastrophic level
regression. Only then add the remaining three passes per arm for score
promotion.

## Kill rule

Reject the mod-4 key if the score gate fails, the known `sk48` phase-timed
success causes an additional level loss, the block/override behavior depends
on one game or pass, or any unrelated guard activates.

## Local validation

- notebook readiness: `38/38` checks;
- the only notebook differences from `retry_guard_on` are the title and phase
  activation cell;
- runtime mode resolves to `action_phase`, period `4`, with the control
  resolving to `context`;
- base and isolated Kaggle Python suites both pass `378/378`;
- prompt-injection, remote-run, polling, and submission checks remain
  fail-closed.

No kernel has been pushed, run remotely, polled, or submitted.
