# Project-wide Model Development and Training Policy

Recorded and clarified: 2026-10-22 UTC

This policy applies to both:

- ARC Prize 2026 ARC-AGI-2
- ARC Prize 2026 ARC-AGI-3

**边界：不从随机初始化开始训练基础模型，也不自行预训练一个基础模型；允许
从已有预训练 checkpoint 出发，进行力所能及的微调和适配。** 本机具备
16 vCPU、62 GiB RAM 和 32 GiB vGPU，可以在可验证、可承担的范围内使用这些
算力。

## Decision history

- 2026-10-22: the earlier interpretation that prohibited all model-weight
  updates was too broad and is superseded by this policy.
- The user clarified that “we do not train” means not building a base model
  from scratch. Fine-tuning and other feasible adaptations of existing
  pretrained checkpoints are explicitly allowed.
- 2026-10-25: a 14-feature Logistic immediate-effect model was trained and
  exported locally from real official-public counterfactual controls. This is
  a small traditional-ML safety prior, not a foundation-model training run;
  complete-game tests rejected it as an autonomous policy and it remains
  advisory-only.
- 2026-10-25: a compact 64-tree ExtraTrees click-effect scorer was trained
  locally from 4,269 real official-public click counterfactuals. It remains a
  goal-agnostic advisory target prior because autonomous click reranking did
  not improve complete-game outcomes.
- 2026-10-25: additional small diagnostic models were trained serially:
  160-tree control effects, a goal-aware component-click Logistic scorer, plus
  sub-million-parameter CNN/2D-attention policy screens. None passed the
  complete-game gate; the neural screens were coarse-killed without further
  seeds. This is within the auxiliary-model boundary and did not train or
  replace the foundation/serving model.

## Out of scope

- Training a foundation model from random initialization.
- Building a new base model as the project's primary objective.
- Large-scale pretraining whose cost or expected competition value is not
  justified by a separately reviewed plan.

## Allowed model development

The permitted starting point is an existing pretrained checkpoint. Depending on
available compute and evidence, allowed operations include:

- full-parameter fine-tuning;
- supervised fine-tuning (SFT);
- LoRA, QLoRA, adapters, and per-task/per-game test-time training (TTT);
- preference or reinforcement-style fine-tuning from an existing checkpoint;
- knowledge distillation when the student starts from an existing checkpoint;
- LoRA merge and export of a resulting inference checkpoint;
- prompt engineering, tool use, planning, search, verifiers, scheduling,
  post-processing, reranking, and ensembling.

Allowing a technique does not make it a default. Each training experiment needs
a stated hypothesis, expected gain, compute budget, validation protocol, and
kill condition.

## Resource and execution constraints

- Run at most one training job at a time. Do not parallelize training.
- The local server is the primary environment for development, training,
  inference, evaluators, replay, and candidate iteration.
- Kaggle online compute is a scarce pre-submission dev-verification channel.
  It is not a routine experimentation environment, baseline farm, tuning
  cluster, or model-training resource.
- Before any online run, reproduce as much of the logic as possible locally,
  pass static checks and offline replay, and define one minimal question that
  the run must answer.
- Avoid routine online sweeps, seed grids, repeated retries, and multi-candidate
  comparisons. One online run should answer one concrete release-blocking
  question.
- Record the base checkpoint, changed parameters/adapters, seeds, data,
  configuration, logs, and resulting checkpoint for every training run.
- Training artifacts and the final inference checkpoint belong in the
  competition's `models/`, `logs/`, and experiment ledger.
- After training, freeze/export the chosen checkpoint and run validation or
  submission inference from that fixed artifact.

## Local-first escalation ladder

Use the least expensive environment that can answer the question:

1. Static analysis, unit tests, schema checks, and deterministic mocks.
2. Replay of recorded actions, model outputs, token counts, and environment
   transitions.
3. Event-level simulation of concurrency, scheduling, budgets, and failure
   paths.
4. A local end-to-end smoke test with a smaller surrogate model or reduced
   configuration. This validates plumbing, not the production score or timing.
5. A minimal Kaggle dev run for exact remote model/runtime behavior that cannot
   be reproduced locally.

Escalate to step 5 only when all of the following hold:

- the remaining uncertainty requires the exact remote model, GPU, serving
  stack, or platform integration;
- all lower-cost checks have passed and their evidence is recorded;
- the run has one concrete pass/fail question, a minimum configuration, and a
  hard stop condition;
- the resulting artifacts will be reused for offline analysis rather than
  triggering another exploratory run.

## Competition implications

### ARC-AGI-2

The NVARC lineage starts from a public pretrained Qwen checkpoint and performs
per-task LoRA TTT. This is now policy-eligible as a fine-tuning/adaptation
route. Existing local and public selection evidence remains usable, but the
current candidate still requires validation and explicit submission approval.

### ARC-AGI-3

The current Duck/D-prime development candidate is inference-only. Fine-tuning a
smaller local model or adapting an existing checkpoint is permitted as a
separately scoped experiment, provided it can fit the local GPU serially and
has a credible path to closing the gap with the remote 96 GiB baseline.

## Submission gate

Before any external run or submission, verify that the candidate:

1. starts from a documented pretrained checkpoint rather than from scratch;
2. has a recorded and reproducible fine-tuning lineage when training was used;
3. uses one exported, fixed inference checkpoint;
4. respects the serial local-training constraint;
5. receives explicit user approval before any competition submission.
