# ARC2 D4 24-task confirmation result

Recorded:

- UTC: `2026-11-01T08:05:00Z`
- UTC+8: `2026-11-01T16:05:00+08:00`

Status: `completed_rank2_no_gain_rank3_shadow_gain`

## Run

- control and treatment: all `24/24` tasks terminal;
- control B tails: `6`;
- treatment B tails: `5`;
- control timeouts: `0`;
- treatment timeouts: `0`;
- reports:
  - `/root/arc2_artifacts/reports/ARC2_D4_CONFIRMATION24_20261101.json`
  - `/root/arc2_artifacts/reports/ARC2_D4_ANCHORED_CONFIRMATION24_20261101.json`

The legacy report's `89.58` is a task-unit-scaled diagnostic, not the
task-normalized `21.5/24` score used by the candidate audit.

## Results

The current strict candidate path:

- rank-2 anchored novelty;
- full-support `attempt_2` freeze;
- `attempt_1` byte-frozen;

scored `21.5 -> 21.5` on the fixed 24-task panel. No output was changed and
no solved output was lost.

The independent rank-3 near-miss shadow:

- control `21.5`;
- treated `22.5`;
- gain `3e980e27_0`;
- loss `0`;
- base rank `3`, support `3`;
- adapter rank `3`, support `2`;
- attempt1 hamming `0.0473`.

The rank-3 component remains shadow-only until adapter-tail16 confirms it. The
strict candidate shell remains safe but has no demonstrated 24-task gain from
the rank-2 gate alone.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
