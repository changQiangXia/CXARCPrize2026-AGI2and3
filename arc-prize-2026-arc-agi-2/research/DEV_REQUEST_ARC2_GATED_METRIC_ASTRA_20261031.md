# ARC2 gated metric/Astra dev request

Recorded: `2026-10-31T20:33:00Z`

Status: `withdrawn_extra_view_seed2_failed`

User instruction: “有适合的可提交dev的就交吧。”

This is treated as conditional permission for one non-scoring dev run only
after the candidate clears its local evidence gates. It does not authorize
competition scoring.

## Exact candidate

- directory:
  `kaggle_kernels/arc2_woguoat_triple_pass_gated_metric_astra`;
- kernel:
  `intoxicatinglips/arc2-woguoat-gated-metric-astra`;
- notebook SHA-256:
  `cd1d2a68d900a19fa96b226759ec89b30a9b7d5ace930c790940d34ca0ecf429`;
- model:
  `sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1`;
- private, offline, NvidiaL4.

## Requested action

1. push this private kernel once;
2. execute one normal non-rerun commit;
3. retrieve and audit outputs;
4. do not create a competition submission or scoring attempt.

## Gate that must be true immediately before push

- second-seed `8e5c0c38` gain replicated;
- static validator passes;
- four-task replay passes;
- runtime projection remains below budget;
- no process or version mismatch remains.

The second-seed gate failed: extra views triggered without timeout but did not
recover `8e5c0c38_0`. This request is withdrawn and must not be executed.
