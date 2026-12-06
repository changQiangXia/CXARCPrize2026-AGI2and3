# ARC3 Phase Guard Matched Arms

Created: `2026-10-25T14:27:57.976567+00:00`

Local four-arm packaging for a later matched phase-guard test. No kernel has been pushed or run remotely.

| Arm | Retry | Phase guard |
|---|---:|---:|
| `probe_guard_off` | `0` | `0` |
| `probe_guard_on` | `0` | `1` |
| `retry_guard_off` | `1` | `0` |
| `retry_guard_on` | `1` | `1` |

## Design

- Probe and RESET exposure are fixed on.
- Early fork is off.
- Hints, immediate-repeat latch, and first-action guard are off.
- Four arms cross retry on/off with phase failure memory on/off.

## Registration

- Plan: `research/experiments/plans/phase_guard_factorial_4p.json`
- Ledger: `research/experiments/PHASE_GUARD_ARMS_LEDGER.json`
- Experiment card: `research/experiments/PHASE_GUARD_ARMS.md`
- Readiness: `research/ARC3_PHASE_GUARD_ARMS_READINESS.json`

No kernel has been pushed, run remotely, polled, or submitted.
