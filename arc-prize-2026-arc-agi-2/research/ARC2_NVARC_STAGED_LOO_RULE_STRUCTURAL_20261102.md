# ARC2 NVARC staged LOO rule and structural finalist

Recorded:

- UTC: `2026-11-02T01:20:00Z`
- UTC+8: `2026-11-02T09:20:00+08:00`

Status: `local_finalist_needs_remote_approval`

## Mechanism

The candidate is built on the source-bound NVARC staged-LOO solver and adds
two CPU-side, attempt-2-only overlays:

1. verified structural V23 experts (diagonal geometry and directional
   channels);
2. exact-rule + audited object-remap union.

Structural V23 runs first. The exact-rule union runs last, so a unique exact
rule output takes precedence. Both overlays fail open and preserve
`attempt_1`.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_nvarc_staged_loo_rule_structural/`

Kernel:

`intoxicatinglips/arc2-nvarc-staged-loo-rule-structural`

- notebook: `995,549` bytes;
- notebook SHA-256:
  `3930da7d5eac793a266fd37aa9d2a9a7519b9b4add662bb114c83e05921814a1`;
- metadata SHA-256:
  `4d9df4b35026bfeb57205b59e19d4fa8bfd17a5383677d7aa4230216bd6623d4`;
- manifest SHA-256:
  `0aefae2b669156cbf94630090b2f8ab261750f671d5b1a9e689cd7eef8453360`.

The notebook is below the 1 MiB limit with 4,451 bytes of margin.

## Evidence

Source-bound staged local panel:

- control `25`;
- A-only `75`;
- tail-enabled `75`;
- zero selected losses in both runs.

Structural V23 full public audit:

- control `27.7778`;
- structural treatment `29.4444`;
- `+1.6667` task-normalized;
- two exact gains (`b9e38dc0_0`, `db695cfb_0`);
- zero output losses;
- zero attempt-1 changes.

Exact-rule union audit:

- test-shaped `82` exact outputs / `76` tasks / floor `31.6667`;
- full training `346` exact / `328` tasks / wrong `0`;
- public-evaluation activation `0`.

The overlays are additive hedges for hidden test-shaped work; their public
panel interaction cannot be measured because the public evaluation does not
activate the rule union and does not contain our four local panel tasks.

A full 120-task CPU replay of the frozen NVARC-A pass produced:

| Arm | Score / 120 | Solved outputs |
| --- | ---: | ---: |
| rank-fusion base | `26.9444` | `44` |
| structural overlay | `28.6111` | `46` |
| rule union after structural | `28.6111` | `46` |

The structural overlay made `2` attempt-2 promotions, changed `0` attempt-1
values, and the subsequent rule union activated `0` outputs on this public
split. This is consistent with the independent structural audit's `+1.6667`.

## Validation

Static validator passed every check:

- source-bound NVARC modules;
- unconditionally active staged LOO;
- stable scoring seed;
- Pacer tail enabled by default;
- exact-rule modules and overlay;
- structural payload and overlay order;
- both overlays attempt-2-only and fail-open;
- notebook below one MiB.

No push, dev, scoring or upload was performed. Remote action requires explicit
user approval.
