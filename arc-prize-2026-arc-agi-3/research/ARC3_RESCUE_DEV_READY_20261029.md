# ARC3 rescue matched-dev readiness

Recorded at `2026-10-29 05:58 Asia/Shanghai`.

## Plan

`research/experiments/plans/arc3_startup_vs_pure_summary_bounded_dev_1p.json`

- plan id: `arc3-startup-vs-pure-summary-bounded-dev-1p`;
- panel: `dev_default_10`;
- passes: one per arm;
- seeds: `[0]`;
- RTX PRO 6000;
- no scoring authorization.

## Arms

| Arm | Kernel | Notebook SHA-256 |
|---|---|---|
| control | `arc3-memory-v3-startup-hardened` v1 | `fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1` |
| treatment | `arc3-memory-v3-pure-summary-current-bounded` v1 | `2af8ddac66135d6924cc9ea4031cad2a90927703eb95e67e8ef8747a4e4badc6` |

## Dry-run evidence

`python -m src.push_arc3_matched_dev --mode summary-rescue`

passes:

- plan has `competition_submission_authorized=false`;
- control and treatment kernel IDs match;
- both kernels are private, GPU enabled, internet disabled;
- both use `NvidiaRtxPro6000`;
- both use the verified pinned BYOD digest;
- both target only `arc-prize-2026-arc-agi-3`.

The launcher prints `DRY RUN` and does not invoke Kaggle without `--execute`.
Execution additionally fails closed until both kernel-push and remote-dev
authorization flags are explicitly true.

## Plan status

`python -m src.arc3_lab plan status --plan ...` loads:

- ten-game panel;
- seed 0;
- one target pass.

## Required approvals

User launch phrase:

`批准 ARC3 memory-v3-startup vs pure-summary-bounded matched dev，不提交`

This authorizes only the two non-competition kernel pushes and one pass.
Competition scoring remains separately prohibited.
