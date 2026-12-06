# ARC2 Evgen V21 rule and sparse-expert composite

Recorded:

- UTC: `2026-11-02T05:20:00Z`
- UTC+8: `2026-11-02T13:20:00+08:00`

Status: `local_stability_finalist`

## Why this base

The live Koushik V1 + Astra Version 4 result was `28.47`. That matches a
typical original-family draw, not the single public `33.89` maximum.

The Evgen/Boyko dual-pass family has four public observations in
`31.81-32.64`, with the scored V21 source at `32.64`. It is therefore the
more defensible hidden-score base.

This candidate preserves all 20 source cells of the exact scored V21 notebook:

- source notebook SHA-256:
  `47b4c4705bae7a9ea7614421dadac32627b08f426878df32703e1bb35b810ade`;
- model, TTT, dual passes, scheduler and Astra finalizer unchanged.

## Added deterministic layers

After the original finalizer writes a structurally complete submission, three
fail-open layers may change only `attempt_2`:

1. exact-rule + object-remap + verified-search union;
2. connector assembly;
3. 2x2 code-panel packing.

Every layer independently preserves `attempt_1`.

### Exact-rule layer

- `82` exact outputs across `76/240` test-shaped tasks;
- task-normalized floor `31.6667`;
- full training audit: `346/346` exact, wrong `0`;
- public-evaluation activation: `0`;
- initial exact-rule skip: `68/240` tasks;
- verified search runs only on the remaining `172` tasks (4 workers);
- search result: `9` verified content entries, `43` tasks with fits,
  `0` timeouts, about `73s` wall time;
- final pre-starter skip: `76/240` tasks / `82` outputs, then the finalizer
  restores their exact grids;
- in the hidden rerun only, if the non-skipped work finishes with at least 10
  minutes remaining, a `rulehedge` Pass-A sweep revisits the skipped tasks as
  a model fallback; short dev runs never enter this branch;
- eight source modules (`725,449` bytes) are compressed to about `142 KB` of
  notebook payload and verified by SHA-256 after decompression.

Machine receipt:
`research/ARC2_EVGEN_RULE_PREFILTER_SMOKE_20261102.json`.

### Sparse-expert layer

Public frozen replay:

- connector assembly adds two exact outputs on `cbebaa4b`;
- code-panel packing adds one exact output on `f560132c`;
- combined replay `28.1944 -> 29.4444`, delta `+1.2500`;
- 3 gains, 0 known losses, 0 `attempt_1` changes.

## Candidate

- path:
  `kaggle_kernels/candidate_arc2_evgen_v21_sparse_experts/`;
- kernel:
  `intoxicatinglips/arc2-evgen-v21-sparse-experts`;
- notebook: `276,072` bytes;
- notebook SHA-256:
  `1bc522e212556abc1fb394099a786bb7986bfb7a4aba40de9eefc5e3d5765f0c`;
- metadata SHA-256:
  `b9d1bf5dfbde163d2d4619897a00520ed375963d1f900165c2112814c9a06ab0`;
- manifest SHA-256:
  `833927147ad9df0f4f36fa76174d36e7a71156229081802eddcbb965afdbce48`;
- validator: all checks pass;
- rule payload round-trip test: all five module hashes exact.

## Evidence boundary

The base score is a public hidden-rerun observation, not a local CV. The
deterministic layers are validated on available demonstrations and public
evaluation. No scoring submission is authorized.

No kernel push, remote dev, dataset upload or scoring was performed for this
candidate.

## Consensus-gated Evgen variant

Created a stable-base variant with the frozen `attempt_1` preserved:

`kaggle_kernels/candidate_arc2_evgen_consensus_sparse/`

Kernel:

`intoxicatinglips/arc2-evgen-consensus-sparse`

The finalizer now selects:

- `attempt_1`: KGMon top-1;
- `attempt_2`: KGMon top-2 when KGMon and full-probmul agree, otherwise the
  first distinct full-probmul candidate;
- exact-rule/object-remap/verified-search overlay;
- connector and code-pack overlays, all fail-open and attempt-2-only.

On the frozen 16-task adapter pool, the selector itself changed:

- KGMon: `9.8333 / 16`;
- full-probmul: `10.0000 / 16`;
- consensus attempt-2 gate: `10.3333 / 16`;
- gain: `36a08778_1`, no selected loss.

On the complete 120-task / 164-output local NVARC-A pool, the same
attempt-2-only gate changed the score from `31.8333` to `32.8333`, gaining
`a6f40cea_0` with no known loss. Only 16 outputs were in the disagreement
branch.

Paired task bootstrap for the gate: `+0.8333` points, 95% CI `[0.0, 2.5]`,
probability positive `0.63485`; one task gained and zero lost.

Machine receipt:
`research/ARC2_CONSENSUS_DIVERSITY_FULL_120_20261102.json`.

Notebook: `284,136` bytes; SHA-256
`95194e695c72024851a6ec3f684807ef67b93ea5aa99b06c0252ca7c8c02a6e2`.
The candidate has no remote or scoring authorization.

## Local runtime smoke

Two serial, one-worker local runs were executed against the actual embedded
solver:

| Task | Seconds | Outputs exact | `attempt_1` exact | `attempt_2` exact |
| --- | ---: | ---: | ---: | ---: |
| `8f3a5a89` | `178.3` | `1/1` | `0` | `1` |
| `36a08778` | `767.6` | `2/2` | `2` | `0` |
| `a6f40cea` | `156.3` | `1/1` | `1` | `0` |
| `c7f57c3e` | `451.3` | `0/1` | `0` | `0` |

All four tasks completed with return code `0`, no timeout, no invalid grid, and
no known loss. The selector stayed in the `kgmon_agreement` branch; the
composite did not alter a correct first attempt in these runs.

`c7f57c3e` is a generation miss: neither KGMon nor full-probmul top-four
contained the exact grid, so the remaining gap cannot be solved by another
selector. This reinforces the priority of new candidate generation.

Receipt:
`research/ARC2_EVGEN_CONSENSUS_LOCAL_SMOKE_20261102.json`.
