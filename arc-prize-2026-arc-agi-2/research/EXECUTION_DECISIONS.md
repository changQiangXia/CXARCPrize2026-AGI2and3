# ARC-AGI-2 Execution Decisions

Recorded:

- UTC: `2026-10-21T19:25:17Z`
- UTC+8: `2026-10-22T03:25:17+08:00`

These decisions turn the project-wide resource and evaluation principles into
the current ARC-AGI-2 execution plan.

The complete current discussion snapshot is in
`research/DISCUSSION_SYNTHESIS.md`. Technical execution is paused at the
documentation stage until the user requests continuation.

## Resource boundary

- Complete as much development, TTT experimentation, candidate replay,
  selector evaluation, and packaging validation locally as possible.
- Do not access, push, or run a Kaggle development kernel without explicit user
  approval.
- Do not submit to the competition without explicit user approval.
- Run at most one training or TTT job at a time.
- Use public models, code, datasets, and validated public experience before
  building new candidate generators.

## Baseline decision

Lock the 33.89% public NVARC notebook lineage as the reproducible baseline:

- Source: `research/kernels/mikelou1-lb3389/`
- Why: it has the strongest available reproducible evidence, raw candidate
  archives, and a clear TTT/augmented-view/DFS/reranking structure.

The 35.9% triple-pass notebook remains the primary source of incremental ideas,
especially:

- dynamic pacing;
- confidence-triggered tail work;
- additional independent TTT passes;
- strongest-pass selection.

Features from the higher-score lineage are admitted only after paired local
evaluation against the 33.89% baseline.

## Local evaluation scope

- Use the full 120-task public evaluation set for final local confirmation.
- Maintain a smaller fixed screening panel only for cheap iteration; its
  membership must be fixed and separate from confirmation tasks.
- Track `oracle@pool`, selected pass@2, candidate rank, confidence, seed,
  augmentation view, TTT cost, and final selection.
- Report task-level paired deltas, bootstrap intervals, tasks gained/lost,
  and incomplete/timeout tasks.
- Use task-disjoint split logic for any learned selector or reranker.
- Record all active prompts, seeds, augmentation settings, TTT steps, runtime
  flags, model hashes, and source versions.

The existing nine-task local panel is useful evidence but is not large enough
for the final acceptance decision.

## Private edge

The first private edge should come from combining and improving public
resources:

1. reproduce the public candidate generation and scoring;
2. improve selector/reranker only after separating generation from selection;
3. use extra TTT passes selectively where candidate coverage is missing;
4. consider new candidate generators as a later fallback.

New synthetic data and larger fine-tuning remain allowed. No additional source
restriction applies beyond official competition rules and licensing, but every
external dependency must have provenance.

### Current selector edge and guards

- The retained selector is rank fusion only on the least-confident 40% of
  primary outputs; confident outputs keep the primary calibrated top two.
- Public threshold sensitivity is a no-loss `q=0.40-0.70` plateau. Nested
  threshold selection is weaker (`28.89%`), so the fixed prior gate is kept
  with that caveat rather than retuned on the full panel.
- A diagnostic pseudo-second-pass overlay of local Pass A with public seed1
  gained five outputs and lost none; this is directional evidence, not local
  TTT confirmation.
- Missing output slots are filled by an explicit deterministic shape-aware
  fallback and recorded in the selection manifest. The hidden-set schema smoke
  covers 240 tasks / 259 outputs and matches the sample submission contract.

## First deliverable

Produce one complete, auditable candidate package without external Kaggle
actions:

- pinned baseline source and hashes;
- exact RHAE-independent pass@2 evaluator with tests;
- local candidate-generation and selection reports;
- packaged inference/TTT path;
- fallback candidate;
- no-secrets and metadata checks;
- local smoke or dry-run result;
- a readiness report listing residual risks.

Speed matters, but an incomplete or unaudited package does not count as a
complete candidate.

## Approval gates

The following actions require a separate explicit approval:

1. pushing or running a private Kaggle dev kernel;
2. running a scored competition submission;
3. any action that consumes a submission slot;
4. any change that enables per-task TTT on Kaggle if it is classified as
   online training rather than inference-time adaptation.

Local file edits, local tests, public-data research, and local replay do not
require approval.

## Latest readiness snapshot

Recorded after the discussion:

- unit tests: 6/6 passed;
- candidate notebook and JSON artifacts: valid;
- no credential strings found in the candidate package;
- the existing local submission files are not final predictions:
  `submission_gated_best_pass.json` has 162 placeholder outputs out of 172
  test outputs, and `submission_gated_union.json` has 163;
- no full 120-task serial TTT validation has been completed;
- no Kaggle action has been taken.

Technical work is paused pending the user's next instruction.
