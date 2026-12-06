# ARC2 matched dev request: Woguoat exact vs Pixel-Astra

Recorded:

- UTC: `2026-10-31T12:37:12Z`
- UTC+8: `2026-10-31T20:37:12+08:00`
- Status: `withdrawn_seed2_failed_replication`

## Scope

This request is for:

1. pushing two private offline kernels;
2. running one non-scoring dev pass for each kernel;
3. local audit of the two dev outputs.

It does **not** authorize competition scoring or submission.

## Exact control

- directory:
  `kaggle_kernels/arc2_woguoat_triple_pass_exact/`
- kernel:
  `intoxicatinglips/arc2-woguoat-triple-pass-exact`
- notebook SHA-256:
  `97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb`
- verified public source score: `31.94`
- model:
  `sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1`

## Treatment

- directory:
  `kaggle_kernels/arc2_woguoat_triple_pass_pixel_astra/`
- kernel:
  `intoxicatinglips/arc2-woguoat-triple-pass-pixel-astra`
- notebook SHA-256:
  `953fe52425bc9624c50cf6e73883d0029a38c3b007d7c6d7dfc25143eaf93ed2`
- exact control plus:
  - hierarchical 10/12 then 3/4 pixel guard;
  - Astra structural expert with fail-open;
  - dynamic expert-promotion protection;
  - attempt 1 preserved.

## Matched configuration

Both kernels use:

- private, offline execution;
- NvidiaL4;
- exact Qwen3-4B model;
- commit tasks:
  - `0934a4d8`;
  - `36a08778`;
  - `981571dc`;
  - `aa4ec2a5`;
- one dev pass each;
- no scoring.

## Local evidence

- exact public control: `31.94`;
- private 120-task paired delta: `+2.5`;
- three gains: `0934a4d8_0`, `3dc255db_0`, `b5ca7ac4_0`;
- zero losses;
- task bootstrap: `[0.0, +5.833]`;
- independent transformed stress panel: control `25.0`, treatment `50.0`,
  one gain `tx17fafab979_0`, zero losses;
- local four-task TTT smoke:
  - control `3/4`;
  - treatment `4/4`;
  - 130 candidates;
  - three tail reruns;
  - valid schema and attempt-1 preservation;
  - `80` local tests pass.

## Withdrawal after second stress seed

The same transformed stress panel was rerun with a second A/B seed pair:

- control `25.0`;
- pixel treatment `25.0`;
- one recoverable candidate oracle;
- zero gain and zero loss;
- decision `kill_seed2_no_replication`.

The truth was Pass-A rank-5 and absent from Pass-B on this seed, so the
rank-2 fallback could not apply. Dev readiness is revoked. This request must
not be approved or executed in its current form.

## Dev audit gates

A dev pass is valid only if:

- both kernels reach a terminal successful status;
- neither times out before candidate generation/persistence;
- treatment has complete task/output rows and valid grids;
- attempt 1 in the final treatment submission matches the treatment's base
  selection everywhere except any explicitly diagnosed expert output;
- expert promotion leaves a structured diagnostic;
- pixel changes are counted, not inferred from aggregate score;
- no exception silently replaces the entire treatment with an empty fallback.

The dev outputs are used only to verify remote integration and mechanism
activation. They are not a hidden-score estimate.

## Approval question

No approval is requested at this time. The previous draft text is retained
only as a record of the withdrawn request:

```text
批准 ARC2 Woguoat exact vs Pixel-Astra matched dev，仅各 1 pass，不 scoring
```
