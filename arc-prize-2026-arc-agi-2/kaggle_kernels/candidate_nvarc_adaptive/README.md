# ARC-AGI-2 NVARC Adaptive Candidate

> **Model policy:** the project does not build a foundation model from scratch.
> This candidate starts from an existing public pretrained Qwen checkpoint and
> may use per-task LoRA TTT, which is allowed under the clarified policy.
> Training must run serially, and submission still requires explicit approval.

Source notebook:

- `mayankraaz/arc-agi-2-triple-pass-nvarc-sota-35-9-lb`
- https://www.kaggle.com/code/mayankraaz/arc-agi-2-triple-pass-nvarc-sota-35-9-lb

The notebook is a modified NVARC pipeline. It uses the public
`sorokin/qwen3_4b_grids15_sft139` model, per-task LoRA test-time training,
augmented-view DFS decoding, confidence-based ranking, dynamic task scheduling,
and additional decoding for uncertain outputs.

Local selection change:

- candidates from the primary and tail passes are kept as separate calibrated
  pools;
- for low-confidence outputs, selection switches to the tail pass only when its
  top-1 `score_kgmon` is stronger;
- the winning pass keeps its own top two intact, avoiding cross-pass support
  amplification.

Submission completeness:

- Every expected test output is either backed by a real decoded candidate or
  by an explicit deterministic, shape-aware fallback.
- Fallback keys are recorded by the local evaluator; implicit `[[0]]`
  placeholders are not treated as predictions.
- If only one real candidate exists, the second attempt duplicates that real
  candidate rather than leaving a placeholder.
- Submission validation checks every task/output slot and both attempt grids
  before writing the final JSON.
- A fallback-only hidden-set schema smoke produced `240` tasks and `259` test
  outputs with matching sample task IDs; see
  `research/HIDDEN_SCHEMA_SMOKE.json`.

Relevant evidence and counterexamples are in
`research/SELECTION_AUDIT.md` and `research/LOCAL_VALIDATION.md`.

The public notebook title reports `35.9%` public LB. Repeated public NVARC runs
are known to vary substantially, so this result is a single observation rather
than a stable estimate.

Status:

- Active research candidate based on fine-tuning an existing checkpoint.
- Not pushed to Kaggle after the local selector change or submitted.
- Requires explicit user approval before any externally visible action.
- Final local reporting uses task units and percentage separately; the
  underlying validator returns task units on the 120-task evaluation set.
- The upstream notebook is designed for Kaggle `NvidiaL4` and four worker
  processes. That parallel training form is not approved under the current
  resource policy; validate new TTT work with one local worker.
- The current consensus reserves Kaggle online compute for dev validation.
