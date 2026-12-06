# ARC3 P0 Top3 Minimal Matched Arms

Created: `2026-10-25T10:33:00Z`

Status: local two-arm matrix ready; remote execution not started.
Updated: `2026-10-25T10:46:00Z`

## Question

Does an all-history top3 control candidate prior improve the P0 retry-only
candidate when both arms use the same solved-memory implementation?

## Arms

| Arm | Kernel | Action prior |
|---|---|---|
| control | `intoxicatinglips/arc3-p0-top3-off` | `0` |
| treatment | `intoxicatinglips/arc3-p0-top3-on` | `1` |

Both arms fix probe and RESET exposure on, retry at 140 actions on, fork off,
phase guard off, and all other H14 branches off. The two notebooks differ only
by title and `ARC3_SLM_ACTION_PRIOR`.

## Prior contract

- source is all solved-level action tails in the current game;
- maximum three non-click controls;
- suppressed until 30 prior control observations;
- raw action tails remain present;
- prior is labeled evidence, not a command;
- only observed control families are ranked;
- ties are broken by recency.

Public exact-route proxy: control-leading top3 recall `80.0%`, support-gated
`81.7%`, versus random control `23.9%`. Top1 transfer was only `40.0%`, so the
prior must not become a forced action.

Actual pass-0 model adoption audit:

- 30-gate injections: `7/42` level starts across `5/25` games;
- control-leading first actions after injection: `6`;
- top3 contains the observed first action: `5/6` (`83.3%`);
- top1 contains it: `0/6`;
- top3 matching actions with immediate gameplay effect: `4/5`.

The prior is therefore sparse in live-style traces and concentrated on deeper
levels, where RHAE weight is higher. Matching is not causal adoption or gains.
The lower gates expand coverage slightly but are not adopted without a separate
matched result.

## Sequential resource plan

Remote development is gated in two stages:

1. Stage 0 runs one pass per arm and checks only integration, prior activation,
   record validity, level-1 coverage, and catastrophic level loss;
2. Stage 1 reuses that pass and adds three more per arm only if Stage 0 passes,
   then applies the `+1.0` RHAE promotion gate.

A Stage-0 score difference is recorded but is not used for promotion. This
avoids spending a full four-pass pair on a broken or inactive prior.

## Promotion gate

- paired RHAE delta at least `+1.0`;
- positive game-cluster bootstrap lower bound;
- no level-1 coverage regression;
- no game loses two levels;
- no timeout, schema, or artifact regression;
- control telemetry confirms prior off;
- treatment telemetry confirms prior on, limit `3`, gate `30`;
- treatment records at least one active prior injection;
- rendered memory remains within `8,000` characters.

## Kill rule

Reject if the score gate fails, the prior is treated as a command, click
coordinates enter the candidate set, raw tails are dropped, the prior fires
without 30 control observations, or any gain depends on one game/pass.

## Local validation

- each arm passes `18/18` checks and the matrix passes `16/16`;
- off renders no prior line; on renders a bounded top3 evidence line;
- only title and action-prior activation differ between arms;
- H14 retry/fork/exposure settings match the retry-only base exactly;
- active-injection telemetry is embedded and only fires for a nonempty prior;
- base and isolated Kaggle Python suites both pass `378/378`.

No kernel has been pushed, run remotely, polled, or submitted.
