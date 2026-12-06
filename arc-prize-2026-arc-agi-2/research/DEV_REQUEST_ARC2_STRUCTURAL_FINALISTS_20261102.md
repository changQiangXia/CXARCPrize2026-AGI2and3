# ARC2 structural finalist dev request

Recorded:

- UTC: `2026-11-02T12:20:00Z`
- UTC+8: `2026-11-02T20:20:00+08:00`

Status: `ready_pending_user_approval_no_push`

## Recommended primary

`kaggle_kernels/candidate_arc2_evgen_structural_sparse/`

Kernel:

`intoxicatinglips/arc2-evgen-structural-sparse`

Current notebook SHA-256:

`9e6ebb87d3db2db1585ffe292183ef5c174b245dea102af2de250bf32ac8e25e`

Why:

- scored Evgen V21 dual-pass base;
- remote-dev-validated consensus/sparse predecessor;
- frozen pool `31.8333 -> 34.8333` before sparse experts;
- structural + strict consensus adds `c7f57c3e_0` and `800d221b_0`;
- seven independent panels are zero-loss;
- attempt 1 is always restored to pass-A KGMon top-1;
- exact-rule, connector, and code-pack overlays are attempt-2-only and
  fail-open;
- three-task sparse smoke is exact, with zero attempt-1 changes.
- matched two-task Evgen A/B completed in `1817.47 s`: `c7` was recovered at
  rank 1 in Pass B, `800d` was already rank 2 in Pass A, and finalizer replay
  was `2/2` with no changes.

Known caveat:

- the two-task panel confirms candidate-generation parity but not full
  120-task score parity;
- the full 4xL4 pool must be checked using dev diagnostics and pool counts.

## Secondary challenger

`kaggle_kernels/candidate_arc2_lux_expert_composite/`

Kernel:

`intoxicatinglips/arc2-lux-expert-composite`

Current notebook SHA-256:

`a84ddfa4bd00938889fd1f05b9bd30f02ab4660f7d3467282025e4f3b3d8b1f9`

Why:

- genuinely different half-cost A/B schedule;
- public source reports `33.89-35.97` in long runs;
- local A/B smoke passed `2/2`; Pass B produced `c7` truth after it was
  absent in Pass A;
- uses the same nonregressive selector;
- includes Astra, exact-rule, connector, and code-pack overlays;
- small enough notebook (`272,947` bytes) and lower per-pass cost.

Caveat:

- public source is highly stochastic;
- full 120-task A/B parity is not established;
- exact-rule prefilter changes schedule by skipping covered tasks.

## Approval boundary

No command below may be run without explicit user approval. Approval must state
which candidate(s) may consume dev slots. It does not authorize scoring.

After approval:

```bash
cd /root/autodl-tmp/arc-prize-2026-arc-agi-2
kaggle kernels push -p kaggle_kernels/candidate_arc2_evgen_structural_sparse
kaggle kernels push -p kaggle_kernels/candidate_arc2_lux_expert_composite
```

Dev acceptance:

- kernel reaches a terminal status;
- `120` tasks / `172` outputs;
- attempt-1 changes are zero;
- every changed output is exact against public evaluation;
- zero changed-wrong outputs;
- no timeout, OOM, traceback, missing mount, or malformed grid;
- pool counts prove that the intended A/B pass ran.

Scoring remains a separate manual approval because only one scoring slot is
available per day.
