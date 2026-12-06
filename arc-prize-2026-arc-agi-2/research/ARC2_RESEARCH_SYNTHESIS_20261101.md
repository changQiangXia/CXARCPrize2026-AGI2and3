# ARC2 public and skill research synthesis

Recorded:

- UTC: `2026-11-01T03:37:00Z`
- UTC+8: `2026-11-01T11:37:00+08:00`

## Public-frontier evidence

The public notebooks that outperform the incumbent share one structure:

1. an ARC-specialized pretrained Qwen3-4B checkpoint;
2. per-task LoRA adaptation;
3. augmented DFS with several geometrical views;
4. augmentation-based candidate rescoring;
5. task-level scheduling and fail-open submission assembly.

The current Koushik/Woguoat lineage already contains these components. Public
seed reruns vary by roughly `±2–4` leaderboard points, so another threshold sweep
on the same 120-task pool is not a credible source of private edge.

## What transfers

Evidence from ARC Prize 2025 and the newer NVARC fine-tuning report supports:

- in-domain synthetic training followed by task-specific adaptation;
- D4 transformation coverage;
- multiple checkpoints/adapters when their errors are complementary;
- high-precision exact-rule fallbacks;
- candidate generation before reranking;
- adaptive runtime scheduling.

Evidence from the same sources limits the expected size:

- a 342K-example LoRA improved novel generated-rule outputs but did not improve
  the real ARC-AGI-2 leaderboard;
- the six-layer expanded model also failed to beat the base end to end;
- repeated NLL thresholds and extra decoding rounds did not yield stable gains;
- local CV gains often failed to transfer to LB.

Therefore, an adapter is promoted only after a fixed task-disjoint exact-output
panel, not from loss, novelty, or near misses.

## What does not transfer

- large-scale private synthetic factories are not reproducible at this compute
  scale;
- a new foundation model or 27B agent is dominated by the current Qwen lineage
  under the available runtime;
- adding TRM, frozen learners, generic rerankers, broad pixel consensus, or
  another threshold does not solve the generation gap;
- public claims embedded only in notebook titles are not evidence.

## Score-axis diagnosis

The incumbent misses `111/127` public outputs because no exact grid exists in
its candidate pool. The remaining failures include exact candidates that the
ranker misses and several one/two-pixel generation misses.

Consequences:

- primary priority: candidate generation;
- secondary priority: a verifier or repairer with high changed-output precision;
- selector-only changes have a low expected gain;
- task coverage and runtime remain first-class score variables because score
  drops have been reported across identical or near-identical code when the
  server or data-loading path is slow.

## Current experimental ordering

1. D4 task-disjoint global adapter;
2. a task-disjoint leave-one-demonstration-out D4 adapter;
3. full-data shadow adapter if either independent adapter family passes;
4. selective low-threshold DFS on frozen near-miss outputs;
5. high-precision line/region repair or mutation rescoring.

The first three change representation or candidate generation. The fourth
reopens a bounded search only where the current pool is already close. The
fifth is admitted only if it changes one or two cells and passes a no-loss
stress panel.

## Hard constraints

- no scratch foundation training;
- one GPU training/TTT job at a time;
- no online dev or scoring without explicit user approval;
- no task-ID lookup;
- no evaluation answers in inference;
- no public score declared from training loss or a small non-independent panel.
