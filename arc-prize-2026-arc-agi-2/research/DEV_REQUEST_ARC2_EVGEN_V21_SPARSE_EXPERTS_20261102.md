# Dev request: ARC2 Evgen V21 rule/sparse composite

Recorded:

- UTC: `2026-11-02T05:24:00Z`
- UTC+8: `2026-11-02T13:24:00+08:00`

Status: `awaiting_future_authorization`

Candidate:

`kaggle_kernels/candidate_arc2_evgen_v21_sparse_experts/`

Kernel:

`intoxicatinglips/arc2-evgen-v21-sparse-experts`

Requested action, only after explicit future approval:

- one `NvidiaL4` dev run of the exact candidate;
- inspect terminal status, rule prefilter counts, rule diagnostics,
  connector/code-pack diagnostics, schema and output receipt;
- do not submit scoring without separate approval.

Acceptance requirements:

- the original Evgen V21 base source hash remains exact;
- rule prefilter writes `rule_skip_tasks.json`;
- early exact rules start at 68 covered test-shaped tasks;
- verified-search cache has 9 entries and zero timeouts;
- final prefilter count is 76 test-shaped tasks / 82 outputs;
- connector and code-pack layers are independently fail-open;
- every `attempt_1` is unchanged;
- `submission.json` covers every task and both attempts;
- all grids are rectangular and within 30x30 / colors 0..9;
- no traceback, OOM, mount error or competition submission.

This document does not consume or authorize one of the two earlier dev
opportunities; those were already used on the connector-only production and
diagnostic kernels.
