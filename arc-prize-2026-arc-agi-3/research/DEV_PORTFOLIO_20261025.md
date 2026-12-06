# ARC-AGI-3 Dev Portfolio

Created: `2026-10-25T10:46:00Z`

All remote runs require explicit user approval. No submission is authorized by
this document.

| Priority | Experiment | Control | Treatment | Status |
|---:|---|---|---|---|
| 1 | Solved-memory attribution | `arc3-memory-attribution-off` | `arc3-memory-attribution-on` | complete; formal panel mismatch |
| 2 | P0 top3 prior | `arc3-p0-top3-off` | `arc3-p0-top3-on` | local ready |
| 3 | Phase key mod 4 | `arc3-phase-guard-retry-on` | `arc3-phase-mod4-diagnostic` | local ready |

## Shared protocol

1. Stage 0: one pass per arm; check activation, telemetry, record validity,
   level-1 coverage, and catastrophic loss. Do not promote on the Stage-0
   score.
2. If Stage 0 passes, reuse that pass and add three passes per arm.
3. Apply the experiment-specific paired score and safety gate.
4. Stop on mount/model/runtime failure; never infer a modeling result from a
   zero-score infrastructure incident.
5. Do not poll Kaggle. The user controls online monitoring and approval.

## Why this order

Memory attribution is first because `30.23` is currently treated as the base
without a same-source memory-off control. Top3 is second because it has the
larger action-selection mechanism and tests a candidate set rather than a
forced rule. Mod-4 is third because its guard affects a narrower repeated
no-op/HUD state space and has one known phase-timed conflict.

## Readiness artifacts

- `research/ARC3_MEMORY_ATTRIBUTION_READINESS.json`
- `research/ARC3_P0_TOP3_ARMS_READINESS.json`
- `research/ARC3_PHASE_MOD4_DIAGNOSTIC_READINESS.json`

The matched memory-attribution pair was pushed as version 1 at
`2026-10-25T10:57Z`. The later top3-off push was rejected before creating a
version because the platform limit of two batch GPU sessions had been reached.
No kernel has been polled or submitted. See
`research/ARC3_DEV_PUSH_20261025.json` for the run ledger.

## Stage-0 result

Both final kernel versions completed. The treatment retry is
`arc3-memory-attribution-on` version 6.

- control: 10 games, 2 wins, mean dev RHAE `48.238`;
- memory-on: 10 games, 2 wins, mean dev RHAE `44.716`;
- control memory off and treatment memory enabled: both verified;
- all ten records and event files valid;
- no level-1 coverage regression and no game lost two levels.

The formal gate does not pass because the run used ten games while the
preregistered panel was nine-game `stable_screen`. Missing games were
`cd82`, `dc22`, and `ls20`; extra games were `ar25`, `r11l`, `sc25`, and
`vc33`.

Posthoc observed-ten delta RHAE is `-3.522`, with W/L/T `2/4/4`.
This is one pass and is not promotion evidence. The observed
stable-screen intersection has delta RHAE `-1.449` with a confidence interval
crossing zero. Do not extend to four passes under the preregistered label and
do not treat memory-off as a supported rollback.

Reports:

- `research/ARC3_MEMORY_ATTRIBUTION_STAGE0_REPORT.json`
- `research/ARC3_MEMORY_ATTRIBUTION_OBSERVED10_DIAGNOSTIC.json`
- `research/ARC3_MEMORY_ATTRIBUTION_OBSERVED10_DIAGNOSTIC.md`
