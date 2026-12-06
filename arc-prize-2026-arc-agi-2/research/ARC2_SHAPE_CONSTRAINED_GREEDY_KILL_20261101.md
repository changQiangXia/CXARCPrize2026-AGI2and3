# ARC2 shape-constrained greedy: pre-run kill

Recorded: `2026-11-01T05:50:00+08:00`

## Decision

Kill before spending GPU time.

The main A/B submission often stores a wrong-shape `attempt_2`, but the prior
same-model, same-seed TTT greedy audit already generated the correct
test-input shape for every reviewed output:

```text
13e47133_0  13e47133_1  271d71e2_0
446ef5d2_0  446ef5d2_1  6e4f6532_0  6e4f6532_1
```

All seven outputs still missed exact truth. The defect is therefore content
selection/generation, not an inability to emit the required shape.

A shape-constrained second decoder would duplicate candidate coverage already
present in the matched control and add runtime without a credible new route to
exactness.

## Consequence

- no GPU run;
- no candidate;
- no dev request;
- retain `strict_identity_shape` only as a possible confidence/filter feature
  for a future selector.

Artifact:

- `research/experiments/plans/arc2_shape_constrained_greedy.json`
