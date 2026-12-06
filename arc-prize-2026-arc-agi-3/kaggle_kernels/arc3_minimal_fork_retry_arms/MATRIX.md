# ARC3 Minimal Fork/Retry Matched Arms

Created: `2026-10-25T16:17:28.537608+00:00`

Local matched-arm packaging only. Remote execution requires explicit approval. No current arm has a matched remote score.

## Unique arms

| Arm | Probe | RESET exposed | Fork | Retry |
|---|---:|---:|---:|---:|
| `memory_control` | `0` | `0` | `0` | `0` |
| `probe_reset_control` | `1` | `1` | `0` | `0` |
| `fork_only` | `1` | `1` | `1` | `0` |
| `retry_only` | `1` | `1` | `0` | `1` |
| `combined_stack` | `1` | `1` | `1` | `1` |

## Stage 1

- `memory_control` vs `probe_reset_control`: measures H14 plus RESET exposure.
- `probe_reset_control` vs `retry_only`: measures incremental level-1 retry.
- `memory_control` vs `retry_only`: measures the retry-first candidate.

## Stage 2

Run only if Stage 1 survives. Hold probe and RESET exposure fixed on, then compare the four-arm fork/retry 2x2: `probe_reset_control`, `fork_only`, `retry_only`, `combined_stack`.

## Stage 3

Run only after Stage 2 produces a serious finalist. Increase the same kernels to eight passes per arm and compare `probe_reset_control`, `retry_only`, and `combined_stack`. Do not change games, scheduler, model, serving, or time budget.

## Invariants

All non-title, non-activation notebook cells are byte-identical to the minimal candidate. The activation cell makes every setting an explicit direct assignment; only the four staged switch values vary across arms.

## Registration

- Plan: `research/experiments/plans/minimal_fork_retry_stage1_to_stage3.json`
- Ledger: `research/experiments/MINIMAL_FORK_RETRY_ARMS_LEDGER.json`
- Experiment card: `research/experiments/MINIMAL_FORK_RETRY_ARMS.md`
- Readiness: `research/ARC3_MINIMAL_FORK_RETRY_ARMS_READINESS.json`

No kernel has been pushed, executed remotely, polled, or submitted.
