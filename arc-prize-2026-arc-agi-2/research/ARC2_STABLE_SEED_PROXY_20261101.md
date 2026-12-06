# ARC2 stable scoring-seed CPU proxy

Recorded: `2026-11-01T06:10:00+08:00`

## Scope

The Koushik+Astra local candidate pool was inspected without GPU. The proxy
recomputed candidate KGMon rankings from the first four versus last four
entry values of each existing `score_aug` vector. This is not the same as
rerunning the model with a new augmentation seed, but it measures ranking
sensitivity to the scoring views.

## Observation

Across five local candidate outputs:

- top-1 changed on `1/5` outputs;
- top-2 membership changed on `0/5`;
- the sensitive output was `36a08778_1`.

For `36a08778_1`, the all-views ranking selected the exact truth at rank 1,
while the first-half proxy selected a wrong rank 1 and the last-half proxy
selected the exact truth. The result shows that the scoring-view seed can
matter for at least one local task, but it is not evidence that CRC32 improves
the exact score.

## Decision

Keep the stable-seed candidate behind a matched local run. Do not push it or
claim an improvement from determinism alone. The checks are:

- no output losses versus Koushik+Astra;
- non-negative task-unit delta;
- `attempt_1` unchanged;
- Astra promotion remains present.
