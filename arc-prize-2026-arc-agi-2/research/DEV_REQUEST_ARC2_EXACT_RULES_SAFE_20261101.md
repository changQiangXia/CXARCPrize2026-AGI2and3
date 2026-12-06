# ARC2 exact-rules safe dev request

Recorded:

- UTC: `2026-10-31T23:40:00Z`
- UTC+8: `2026-11-01T07:40:00+08:00`

Status: `withdrawn_no_matched_gain`

## Proposed external action

Push exactly one private Kaggle kernel dev run, with no competition submission:

- competition: `arc-prize-2026-arc-agi-2`;
- kernel:
  `intoxicatinglips/arc2-koushik-v1-exact-rules-safe`;
- notebook:
  `kaggle_kernels/candidate_arc2_koushik_v1_exact_rules_safe/candidate_arc2_koushik_v1_exact_rules_safe.ipynb`;
- notebook SHA-256:
  `23ed929a6093e389a27eb9fb660ac1dd89328f1fa915d5e4b2051a231e605f7e`;
- passes: `1`;
- scoring: prohibited.

## Control and treatment

Control:

- Koushik v1 plus the already validated Astra expert;
- exact public baseline identity `33.89`.

Treatment:

- same model, TTT, DFS, selection, Astra and runtime budget;
- after Astra, fill only duplicate or literal `[[0]]` attempt-2 slots;
- the prediction must be the unique exact rule output for that task;
- every rule must reproduce all demonstrations exactly;
- the only noisy `near2:` rule is excluded;
- `attempt_1` is immutable;
- any rule/schema error restores the pre-overlay submission.

## What the dev run can establish

- the 820 KB notebook packages and imports on the official Kaggle image;
- the Qwen model mount and unchanged solver still start;
- the CPU rule module loads after the GPU task;
- Astra and exact rules compose without breaking the final submission;
- `attempt_1` remains immutable and output schema remains valid.

The dev run cannot demonstrate hidden rule activation: the public evaluation
split activates zero exact rules. Activation behavior is covered by local
tests on 310 public training outputs and 68 placeholder-test outputs, all exact.

## Local gates already passed

- candidate validator: `17/17`;
- focused tests: `17 passed`;
- public evaluation activation: `0`;
- placeholder and training rule precision: `1.0`;
- finalizer replay: pre/post identical when activation is zero;
- no hidden labels, internet dependency, external upload or new model.

## Approval requested

Approve one private non-scoring dev push of the exact kernel and notebook hash
above. A separate approval remains required for any competition scoring
submission.

## Withdrawal

This request was withdrawn before any push. The subsequent preregistered
eight-task matched Qwen/Astra panel completed `8/8` without the overlay, and
every exact-rule prediction was already present in Qwen's two attempts. The
safe overlay activated zero times and gained zero outputs.

Decision record:
`research/ARC2_EXACT_RULE_QWEN_PANEL_DECISION_20261101.md`.
