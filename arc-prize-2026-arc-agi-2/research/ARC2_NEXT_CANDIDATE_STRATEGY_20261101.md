# ARC2 next-candidate strategy

Recorded:

- UTC: `2026-11-01T01:36:00Z`
- UTC+8: `2026-11-01T09:36:00+08:00`

Status: `independent_adapter_confirmation_running`

## Decision from the current evidence

Stop spending submissions on another standalone reranker threshold. The
candidate-selection space is saturated:

- full-probmul gains two public outputs but changes 37 outputs at 5.4%
  replacement precision;
- probability/vote interleaving adds no unique output;
- the public `kgmon + 0.5 shape-prior` claim gains one output only when both
  attempts are reranked, changes 74 outputs, and loses one output as an
  attempt-2-only overlay;
- feature reranking, reverse verifiers, frozen learners and symbolic overlays
  were already rejected in prior audits.

The next useful delta must add candidate generation.

## Strongest current mechanism

The public-corpus completion-only LoRA passed the fixed eight-task panel:

| Arm | Score | Solved |
| --- | ---: | ---: |
| base TTT | `22.9167` | 3/12 outputs |
| global adapter + TTT | `35.4167` | 4/12 outputs |

It gained `31f7f899_0`; no selected or oracle output was lost. The adapter also
created `1ae2feb7_1` in the raw candidate pool.

The adaptive merge rule changed only one output:

1. run base and adapter candidate pools;
2. keep the base attempt 1;
3. when base top-1 appears in at least 75% of its views, allow attempt 2 to
   come from the best adapter grid absent from the entire base pool;
4. require compatible output shape and distinct grids.

This is model diversity in the second slot, not another global threshold.

## Planned hidden-runtime architecture

The finalist should avoid paying for two independent full passes:

- use the base checkpoint for the main A pass;
- preserve the established base-seed B tail for ordinary low-confidence
  outputs;
- add an adapter C tail only for "confident but contested" outputs;
- rank each pass independently;
- freeze base attempt 1;
- use the confident-novelty rule for attempt 2;
- run Astra only after the merge, still attempt-2-only and fail-open.

This keeps the existing four-worker/full-task coverage pattern while making the
second pass genuinely different rather than merely another seed.

The scheduler also needs a bounded change: do not label an output "settled"
solely because one candidate has high vote support. A confidently repeated
wrong grid is observed (`31f7f899_0` had 12/16 base support but no truth in the
base pool). Residual candidate multiplicity should remain eligible for a small
number of adapter tails.

The prepared builder is:

- `src/build_arc2_adapter_diversity_candidate.py`
- output target:
  `kaggle_kernels/candidate_arc2_adapter_diversity_astra`
- staged private adapter dataset:
  `kaggle_datasets/arc2_nabidnur_sft_rot4_r256_upload`;
- uploaded private dataset:
  `intoxicatinglips/arc2-nabidnur-sft-rot4-r256`

The adapter tail intentionally uses the same TTT/eval seeds that generated the
observed adapter candidate. Model initialization, rather than seed noise,
provides the third-pass diversity. Tail priority combines ordinary residual
uncertainty with a "confident but contested" term:

```text
residual = 1 - c1/views + 0.25 * min(unique, 4) / 4
contested = (c1/views) * (1 - c2/c1), only when c1/views >= 0.75
priority = residual + 0.75 * contested
```

On the eight-task replay this moves `31f7f899_0` from completely settled into
the adapter-tail queue. The candidate source is written and passes its static
validator, but it is not authorized for dataset upload, kernel push or dev.

## Gate before candidate build

The new 16-task independent public-evaluation panel is running against the
already frozen control pool. No kernel, dataset upload, dev run or scoring
submission is authorized until that panel has:

- at least one exact gain;
- zero exact losses;
- frozen attempt 1;
- all tasks terminal;
- no timeout;
- valid submission schema.

## Deferred experiments

- D4-complete, task-disjoint retraining;
- legal-grid DFS fixed-panel ablation;
- two-adapter averaging or model soup;
- synthetic curriculum mixing.

These are only worth running after the core adapter-diversity mechanism clears
independent confirmation.
