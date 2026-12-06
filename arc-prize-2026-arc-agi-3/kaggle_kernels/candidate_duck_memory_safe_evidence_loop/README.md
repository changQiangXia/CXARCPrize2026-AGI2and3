# ARC3 Safe Evidence Loop

Local-only treatment candidate derived from safe v3.

Added layer:

- bounded lossless episodic evidence store;
- evidence-linked playbook with level/RESET invalidation;
- on-demand history, frame, pixel, and state-action retrieval helpers;
- retrieval/evidence/fact adoption telemetry.

Not enabled:

- generic no-progress threshold;
- context-drain checkpoint;
- prediction grammar;
- early fork;
- epistemic controller;
- goal-predicate verifier;
- scheduler/concurrency changes;
- model training.

The candidate is not pushed. It remains blocked on the user-reported result for
scoring submission `57641741`.

Readiness:

`research/ARC3_EVIDENCE_LOOP_CANDIDATE_READINESS.json`

Plan:

`research/experiments/plans/composite_safe_evidence_stage0.json`
