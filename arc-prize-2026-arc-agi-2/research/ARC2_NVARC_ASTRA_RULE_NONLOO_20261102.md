# ARC2 NVARC Astra/rule non-LOO fallback

Recorded:

- UTC: `2026-11-02T01:25:00Z`
- UTC+8: `2026-11-02T09:25:00+08:00`

Status: `safe_local_fallback_needs_remote_approval`

## Why this replaces the staged finalist

The staged compact candidate failed the larger 8-task confirmation:
`58.3333` versus control `62.5`. The source-bound LOO candidate lost
`b6f77b65_0` and `b6f77b65_2`. The staged LOO mechanism is therefore retained
as research evidence, not as the current scoring fallback.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_nvarc_astra_rule/`

Kernel:

`intoxicatinglips/arc2-nvarc-astra-rule`

Mechanism:

- source-bound NVARC adaptive base;
- ordinary task TTT and rank-fusion selection;
- stable CRC32 scoring seed;
- Pacer behavior preserved;
- compressed Astra/D4 and structural V23 experts;
- exact-rule + object-remap union;
- all overlays attempt-2-only and fail-open;
- staged LOO disabled (`if False` branch, no LOO training).

Candidate hashes:

- notebook SHA-256:
  `c5127ce22e14d1dcd8b013452b12a83510a294c2e6f746956598dea3c953fa34`;
- metadata SHA-256:
  `513e96428c7beb5c9c61f312cfe369c30d0b4ad02d4bdc70479ef79076196031`;
- manifest SHA-256:
  `b8e829f2f1165eaaace0ed133ba7d2ed1eeaa693453faf63ba833fc075266c59`;
- notebook size: `257,356` bytes.

## Evidence

The source-bound NVARC control has:

- four-task gain/preservation control `25`;
- eight-task confirmation control `62.5`;
- zero selected losses on the eight-task confirmation.

Independent overlays on the frozen 120-task NVARC-A pool:

| Arm | Task-normalized score | Solved outputs |
| --- | ---: | ---: |
| rank-fusion base | `26.9444` | `44` |
| Astra/D4 + structural V23 | `29.4444` | `47` |
| plus exact-rule union | `29.4444` | `47` |

The Astra/structural stage made three attempt-2 promotions and changed no
attempt-1 value. The rule union had zero public-evaluation activations and
remains a test-shaped hedge.

The b6 regression probe was rerun with staging disabled:

- `b6f77b65_0`: exact at rank `2`;
- `b6f77b65_1`: exact at rank `1`;
- `b6f77b65_2`: exact at rank `2`;
- all three selected outputs preserved.

## Validation

- static validator passed all construction checks;
- LOO staging is explicitly disabled;
- Astra/rule modules are compressed and materialized at notebook runtime;
- rule overlay is after Astra/V23;
- both overlays freeze `attempt_1` and fail open;
- full regression after the fallback and V23 challenger builds: `229 passed`.

No push, dev, scoring or upload was performed. Explicit user approval is
required.
