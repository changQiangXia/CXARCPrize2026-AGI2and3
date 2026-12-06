# ARC2 P4 structural selection audit

Recorded:

- UTC: `2026-11-01T06:37:00Z`
- UTC+8: `2026-11-01T14:37:00+08:00`

Status: `reject_naive_public_p4_transfer`

## Source

The public kernel `sushanthtiruvaipati/arc-agi-2-triple-pass-nvarc-sota-35-9-lb`
describes:

- a probmul-family attempt-2 hedge;
- P4 structural distinctness requiring at least `25%` cell difference or a
  shape change;
- an attempt-2 fallback from the KGMon top candidates.

## Local replay

Applied the selection idea to the frozen local A+B candidate pool with
`attempt_1` protected:

- public outputs: `172`;
- changes: `150`;
- score: `32.8333` versus `33.3333`;
- delta: `-0.5000`;
- gains: `7ed72f31_0`, `800d221b_0`, `c7f57c3e_0`, `dfadab01_0`;
- losses: `0934a4d8_0`, `2ba387bc_0`, `36a08778_1`, `4c3d4a41_1`,
  `8e5c0c38_1`, `d8e07eb2_0`.

The public kernel's larger triple-store pool and attempt-1 behavior are not
available in this replay. The naive transfer is therefore rejected; it cannot
be used as a local selector without a stronger gate.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
