# Experiment Card: H2C_STAGNATION_REGROUND

- Date: 2026-10-22 UTC
- H0: A one-shot no-action re-grounding request does not improve RHAE.
- H1: At sustained single-step stagnation, refusing one action and forcing an
  explicit re-grounding turn produces a better hypothesis or preserves more
  compute than continuing the unfocused tail.
- Primary metric: RHAE on `wa30`.
- MDE: `+1.0` versus the v4 run.
- Change: at 120 actions or 80k tokens without level progress, refuse one
  action with a concise diagnosis and planning instruction. Allow a second
  report after a 60-action/40k-token cooldown, then stop reporting.
- Control: private v4 `wa30` run: RHAE `2.22`, 1/9 levels, 245 actions.
- Budget: 1.0 remote GPU-hour.
- Kill: no report occurs, the model repeats the same plan without changing its
  hypothesis, or it fails to exceed RHAE `2.22`.

## Mechanism

The v4 run used 189 single-action calls on level 2 and already tried every
basic action. A batch limiter cannot alter that trajectory. Re-grounding
instead interrupts the repeated one-action loop with an explicit request to
summarize action/effect evidence and name the unsupported assumption.

The intervention does not select or replace an action. The refused call spends
zero environment actions.

## Results

- Private v5 patch applied cleanly and the server reached ready in 880 seconds.
- `wa30`: RHAE `4.26`, 2/9 levels, 273 actions, 133,631 tokens.
- v4 control: RHAE `2.22`, 1/9 levels, 245 actions.
- One `stagnation_reground` refusal fired at 181 actions and spent zero
  environment actions. The model re-grounded and subsequently completed level
  2.
- All actions were single-action calls, confirming that batch shortening was
  the wrong intervention.
- The soft 120 threshold was skipped because several `action()` calls inside a
  single Python snippet were not counted until the snippet ended. A fix adds
  the per-snippet executed action count to the stagnation state.

## Decision

- Promote for one confirmation run after the counting fix.
- Do not treat this single +1 level observation as a stable gain.
