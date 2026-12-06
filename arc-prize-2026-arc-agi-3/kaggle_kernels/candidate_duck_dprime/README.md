# ARC-AGI-3 Duck D-Prime Candidate

> **Model policy:** the project does not build a foundation model from scratch.
> This development candidate uses a fixed Qwen checkpoint with inference,
> prompting, scheduling, and post-processing. Fine-tuning from an existing
> checkpoint is allowed, but must be a separate serial experiment.

Source notebook:

- `shiiin9/affectify-arc-31-54-in-a-single-sub`
- https://www.kaggle.com/code/shiiin9/affectify-arc-31-54-in-a-single-sub

This is Daniel Franzen's Duck milestone-2 solution with a replacement slot
priority scheduler (`D'`). It serves Qwen3.8-Flash-Next through Pennyroyal
SGLang and dynamically allocates inference slots to games based on expected
score, pace, patience, and remaining levels.

Evidence and risk:

- The D-prime notebook reports `31.54` on one submission.
- Franzen's unchanged notebook was observed between `27.62` and `31.47`.
- Copies of the same notebook had mean `25.77`, standard deviation `3.93`, and
  median `26.19`.
- A single `31.54` result is therefore encouraging but not statistically
  sufficient to prove a stable improvement.
- The model and runtime need an RTX PRO 6000-class 96 GiB accelerator and cannot
  run on the local 32 GiB vGPU.

Status:

- Private candidate package only.
- Private Kaggle kernel v1 pushed for a non-submission development run.
- Kernel: `intoxicatinglips/arc3-duck-d-prime-candidate`
- v1 failed before serving because the custom CUDA 13 venv selected an
  unusable bundled driver stub.
- v2 replaced both `libcuda` names with the host driver, isolated
  `sitecustomize`, and reached model serving. It was stopped by the original
  12-minute startup deadline while loading checkpoint shards.
- v3 increases only the startup timeout and completed a non-submission dev run.
- v3 server became ready after 2479 seconds; the five-minute public demo game
  reached 4/6 levels with RHAE 47.62 using 52 actions and 36,541 tokens.
- v4 adds a level-2+ stagnation batch limiter: at 120/180 actions or
  80k/160k generated tokens without a level increase, one action executes and
  the remainder of that batch is refused.
- v4 was tested on `wa30` for 20 minutes. The game used 245 single-action calls,
  reached 1/9 levels, and never gave the batch limiter a multi-action batch to
  shorten.
- The v4 hypothesis is killed; `ARC3_STAGNATION_BATCH_LIMIT` now defaults to
  `0` in the local candidate. The patch remains available as opt-in research
  infrastructure.
- v5 keeps batch shortening off and enables one-shot stagnation re-grounding:
  at 120/180 actions or 80k/160k tokens, one action is refused so the model
  must summarize evidence and state a new hypothesis before acting.
- v5 reached 2/9 levels with RHAE `4.26`, versus v4's 1/9 and `2.22`. One
  no-action re-grounding refusal fired at the hard threshold.
- v6 fixed same-snippet action counting and ran the same `wa30`
  confirmation configuration.
- v6 fired at the corrected soft threshold but returned to 1/9 levels and RHAE
  `2.22`; the v5 gain did not reproduce.
- Both stagnation interventions now default to disabled. Their code and tests
  remain as opt-in experimental infrastructure.
- v7 was intended as a 15-game, 10-concurrency, 10-minute-per-game
  non-submission baseline with both stagnation interventions disabled.
- v7 completed successfully on 2026-10-21: mean short-budget RHAE `7.008`,
  19 levels, 795 actions, and no full-game wins.
- v7 did not reach context trim, so it did not exercise D-prime's main
  context-trim handover path. The outer concurrency also matched the internal
  10-slot gate, leaving five games outside scheduler admission.
- v7's notebook had duplicate stagnation environment keys whose final effective
  values enabled batch limiting and re-grounding. The current candidate has
  been normalized to one guard block, disables all three stagnation controls
  again, and has a static test that rejects duplicate keys.
- This dev run does not train model weights and does not submit to the
  competition.
- Requires explicit user approval before any competition submission.
- This candidate is inference-only on the remote Kaggle RTX PRO 6000
  environment. Any local fine-tuning experiment must be separately scoped and
  run one job at a time.
