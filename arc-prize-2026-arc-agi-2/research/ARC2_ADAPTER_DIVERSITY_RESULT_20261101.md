# ARC2 adapter-diversity independent result

Recorded:

- UTC: `2026-11-01T03:00:00Z`
- UTC+8: `2026-11-01T11:00:00+08:00`

Status: `confirmed_pending_user_dev_approval`

## Independent panel

The 16-task panel was fixed before the treatment run. Selection used
challenge-only test-matched features and excluded all eight pilot tasks.

| Arm | Score | Solved outputs |
| --- | ---: | ---: |
| frozen base control | `31.25` | 5 |
| full adapter treatment | `31.25` | 5 |
| confident-slot diversity composite | **`37.50`** | **6** |

The full adapter treatment gained `800d221b_0` and `8f3a5a89_0`, but lost
`6e453dd6_0` and `eee78d87_0`. This confirms that unconditional adapter use is
not safe.

The adaptive composite:

- froze base `attempt_1`;
- retained the normal base second attempt;
- used an adapter grid absent from the full base pool only when base top-1 had
  at least `75%` view support;
- changed one output only, `8f3a5a89_0`;
- gained it exactly, with zero loss.

For that output:

- base top-1 support: `15/16`;
- base pool contained no truth;
- adapter truth rank: 2;
- adapter truth was the first adapter grid absent from the base pool.

The eight-task pilot supplies the independent second mechanism case:
`31f7f899_0`, also a confidently repeated base error recovered by the adapter.

## Candidate

- kernel: `intoxicatinglips/arc2-adapter-diversity-astra`;
- source:
  `kaggle_kernels/candidate_arc2_adapter_diversity_astra/`;
- notebook SHA-256:
  `98ad76eca297a3e5a3dc7951150cf3b15789ce688142a571bd9b2cf3143a0b16`;
- static validator: `28/28`;
- full project regression: `142 passed`.

Hidden runtime:

- base A main pass;
- base-seed B tail for ordinary uncertainty;
- adapter C tail only for confident-but-contested tasks;
- adapter C uses the seeds that generated the observed candidate;
- base A+B attempt 1 is frozen;
- Astra runs last as attempt-2-only, fail-open.

The dev panel is `31f7f899,8f3a5a89,6e453dd6`, covering both gains and
preservation of a base solve.

## Adapter artifact

Private dataset:

`intoxicatinglips/arc2-nabidnur-sft-rot4-r256`

Kaggle accepted the lossless gzip and exposes the expanded
`adapter_model.safetensors`, size `1,057,197,744`; its known SHA-256 is
`e975ff4847fba125b210546ea9090d4466fabab22828dc108eb37b49ac3b8546`.

The original `www.googleapis.com` upload route stalled. Replacing only the
host with the sibling GCS endpoint `storage.googleapis.com` raised transfer to
about `3.26 MiB/s`; the complete compressed artifact was uploaded.

## Decision

The candidate is eligible for one explicit-approval dev run. No kernel push,
dev execution or scoring submission has been performed.
