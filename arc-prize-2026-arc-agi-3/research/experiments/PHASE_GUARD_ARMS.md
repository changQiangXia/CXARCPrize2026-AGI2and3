# Minimal Phase-Aware Repeat Guard Arms

Created: `2026-10-25T10:02:00Z`
Updated: `2026-10-25T10:46:00Z`

Status: local matrix ready; remote execution not started.

## Hypothesis

After a no-op or HUD-only action, blocking an immediate exact repeat once may
prevent wasted actions without preventing a deliberate reissue.

Human replay evidence:

- 992 no-op/HUD opportunities;
- exact immediate repeats: `19.4%`;
- exact repeats that became effective: `7.3%`;
- switching the exact action became effective: `69.0%`.

This supports an immediate-repeat behavioral signal, not the current
context-3 runtime key. A dedicated audit of 14,671 human transitions found
only `4` repeated-failure groups and `6` potential redundant actions under
context 3, across `4` games and with no mouse actions. Its potential-action
rate is `0.041%`, only `0.502%` of the model pass-0 rate. This is a
model-specific hypothesis, not a human-validated policy.

Action-phase `mod 4` is the leading alternative key. It has `143` groups and
`394` potential actions on the model panel, versus `62` and `303` for
context 3. Human replay retains `24` groups and `25` potential actions with
zero conflicts, roughly four times the context-3 opportunity count. The one
model conflict is `sk48`: `UP` is a no-op at action step 205 and succeeds at
step 209 in phase 1. This may represent a real cooldown/rhythm mechanic, so
mod 4 remains a diagnostic alternative rather than a drop-in replacement.
Against context 3, its paired potential-action-rate delta is `+2.59pp`
(game-cluster 95% CI `[+1.08pp,+4.25pp]`, W/T/L `12/10/3`) on the model panel
and `+0.08pp` (`[+0.01pp,+0.15pp]`, W/T/L `6/18/1`) on human replay.

The alternative is packaged separately as
`kaggle_kernels/arc3_phase_mod4_diagnostic/`, paired with
`retry_guard_on`. Its plan is
`research/experiments/plans/phase_mod4_diagnostic_4p.json`. It has not been
pushed or run remotely.

Recovery hints are not part of the treatment. On 62 exact block points,
inverse direction (`77.3%`), other direction (`75.4%`), and INTERACT switching
(`55.6%`) all underperformed the random legal-action immediate-effect
expectation (`77.2%`).

## Arms

| Arm | Retry | Phase guard |
|---|---:|---:|
| `probe_guard_off` | `0` | `0` |
| `probe_guard_on` | `0` | `1` |
| `retry_guard_off` | `1` | `0` |
| `retry_guard_on` | `1` | `1` |

All arms fix probe and RESET exposure on and disable fork, recovery hints,
immediate-repeat latch, and first-action guard.

## Factorial comparisons

- `probe_guard_off` vs `probe_guard_on`: isolated phase-guard effect;
- `retry_guard_off` vs `retry_guard_on`: guard add-on after retry;
- `probe_guard_off` vs `retry_guard_off`: retry control replication;
- `probe_guard_on` vs `retry_guard_on`: retry after guard.

Each arm requires four `stable_screen` passes.

## Promotion gate

- mandatory paired RHAE promotion margin `+1.0`;
- positive game-cluster bootstrap lower bound;
- no level-1 coverage regression;
- no game losing two levels;
- phase hints remain zero;
- phase memory remains bounded to 128 keys;
- immediate-repeat latch and first-action guard remain zero;
- no timeout, first-action, tool-schema, or artifact regression.

## Kill rule

Reject if hints or unrelated guards activate, a successful override is
repeatedly blocked, memory exceeds its bound, the effect depends on one game or
pass, or score/safety gates fail.

No kernel has been pushed, run remotely, polled, or submitted.

## Local behavior validation

- `probe_guard_off` and `retry_guard_off` pass directly through to the
  original action guard; the seeded phase-failure record causes no block.
- `probe_guard_on` and `retry_guard_on` block the first matching failure and
  allow the immediate explicit reissue.
- Mouse signatures are canonicalized across execution summaries and guard
  entry: `MOUSE(ROW=r, COL=c)`, `MOUSE(r,c)`, and dictionary coordinates all
  resolve to the same key.
- hints and fallback hints remain inactive in every arm;
- the immediate-repeat latch, first-action guard, and early fork remain
  inactive;
- history remains `3`, phase failure memory remains bounded to `128` keys;
- each arm passes `25/25` readiness checks and the matrix passes `20/20`;
- base Python `3.10.8` and isolated Kaggle Python `3.12.15` both pass
  `378/378` tests.

This closes the local assembly and wrapper-behavior gap. It does not provide a
complete-game score or remote validation. The sparse human context-3 coverage
means phase guard remains below retry in experiment priority.

## Result gate

Provide a manifest with `stage`-independent arm paths and run:

```bash
python -m src.arc3_phase_guard_gate \
  --manifest /path/to/run-manifest.json \
  --output-json research/experiments/reports/phase-guard.json \
  --output-markdown research/experiments/reports/phase-guard.md
```

The gate evaluates the four factorial comparisons and selects one of
`retry_guard_on`, `retry_guard_off`, `probe_guard_on`, or no finalist. Missing
arms or passes fail closed.
