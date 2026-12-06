# ARC3 multi-action plan exposure

Recorded at `2026-10-29 10:11 Asia/Shanghai`.

## Question

H73 adds a prompt that asks the model to verify effects during multi-action
plans and stop when a mismatch invalidates the remaining steps. That mechanism
only matters if the base model actually uses multi-action plans.

## Method

For every consecutive response pair in the recorded ten-game request logs,
parse the next user update's executed-action count:

- `code executed N actions`;
- `executed NO actions`.

This is trace-derived exposure, not a prediction of score gain.

## Results

| Run | All parsed turns | Action-bearing turns | Multi-action turns | Batch actions / total |
|---|---:|---:|---:|---:|
| startup-hardened | 796 | 563 | 378 | `3395/3580 = 94.83%` |
| adaptive-floor | 854 | 578 | 400 | `3323/3501 = 94.92%` |

Startup-hardened:

- `47.49%` of all parsed turns contain a multi-action plan;
- `67.14%` of action-bearing turns contain one;
- median multi-action batch size is `6`;
- maximum batch size is `80`.

Adaptive-floor:

- `46.84%` of all parsed turns contain a multi-action plan;
- `69.20%` of action-bearing turns contain one;
- median multi-action batch size is `6`;
- maximum batch size is `42`.

The conclusion is stable across two different controllers: the overwhelming
majority of paid actions occur inside multi-action plans.

## Per-game startup distribution

| Game | Multi-action / action-bearing | Batch action share | Max batch |
|---|---:|---:|---:|
| `re86` | 86.0% | 98.8% | 80 |
| `lp85` | 79.1% | 96.4% | 16 |
| `tr87` | 78.0% | 98.7% | 52 |
| `tu93` | 69.0% | 95.0% | 33 |
| `sc25` | 68.0% | 89.6% | 9 |
| `r11l` | 66.7% | 91.7% | 12 |
| `sb26` | 65.5% | 93.1% | 19 |
| `ar25` | 61.0% | 92.6% | 51 |
| `ft09` | 59.4% | 94.6% | 21 |
| `vc33` | 43.1% | 81.1% | 21 |

## Decision

Keep H73 as the next low-risk prompt candidate after H71. The exposure is large
and replicated across controller configurations, so inertness is unlikely to
be caused by the base never batching.

The remaining uncertainty is behavioral: whether the smaller target model
actually writes expectation checks in code and stops early. A future dev must
inspect traces rather than infer activation from the prompt switch alone.

## Artifact

`research/ARC3_BATCH_PLAN_EXPOSURE_20261029.json`

Claim boundary: multi-action execution exposure does not prove that H73 improves
score or that batches currently lack verification.
