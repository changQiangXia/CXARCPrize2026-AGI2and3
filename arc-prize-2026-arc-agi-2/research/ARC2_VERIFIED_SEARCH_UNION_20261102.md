# ARC2 verified-search union

Recorded:

- UTC: `2026-11-01T17:08:35Z`
- UTC+8: `2026-11-02T01:08:35+08:00`

Status: `constructed_and_locally_validated`

External authorization: `none`

Update `2026-11-02T01:25+08:00`: superseded as the rule-only control by
`candidate_arc2_rule_skip_object_remap_union`, which adds one audited object
move/recolour programme and reaches `82` exact outputs / `76` tasks with
floor `31.6667` and wrong `0`. See
`research/ARC2_OBJECT_REMAP_UNION_20261102.md`.

Update `2026-11-02T01:40+08:00`: an unpublished `rule_data` ordering defect
was found and fixed. The old artifact is preserved under
`/root/arc2_artifacts/superseded_candidates/`; the hashes below are the
corrected rebuild.

## What changed

The previous rule-only finalist used the exact-rule base plus six supplemental
rules:

- `72` unique exact test-shaped outputs;
- `67/240` fully covered tasks;
- task-normalized rule floor `27.9167`.

This candidate adds the MIT-0 public CPU verified-search programs from:

- `ruicodex/rc-arc2-cpu-verified-search`
- notebook SHA-256:
  `9fb0dab7875aa2744e5c51c4052614354e1dad1db8c158956b2038278c285239`

The public solver searches for programs that reproduce every demonstration
exactly. The candidate accepts an output only when all verified fits agree on
one grid.

## Program-level safety gate

The first raw union contained false positives from programs that happened to
fit one task but failed on another. I therefore audited every agreed program
across all `1,000` public training tasks.

Only programs with both of these properties entered the runtime allowlist:

1. at least one exact public prediction;
2. zero wrong public predictions.

This produced `46` allowed programs. Seven raw program chains were rejected,
including:

- `mirror_du |> most_common_obj`;
- `symmetrize_rot180 |> symmetrize_diag`;
- `outline |> fill_enclosed |> colour_map`;
- `rays_udlr |> abstract_rule[box]`.

The allowlist is program-level. It contains no task ID and no stored answer.
At runtime the search is recomputed from demonstrations and test inputs, and
cache keys are SHA-256 hashes of task demonstrations plus the test input.

Allowlist digest:

`ea7d09e3df84545e614dae203ad09324ca7f673295d77db03f169cff2a746f8d`

## Full audit

Test-shaped search:

- `240` tasks;
- raw unanimous outputs: `22`;
- rejected by program allowlist: `2`;
- retained unanimous outputs: `20`;
- timed-out tasks: `10`;
- retained cache predictions wrong: `0`.

Training search:

- `1,000` tasks / `1,076` outputs;
- raw unanimous outputs: `76`;
- rejected by program allowlist: `8`;
- retained unanimous outputs: `68`;
- timed-out tasks: `14`;
- retained cache predictions wrong: `0`.

Audit artifact:

- `research/ARC2_VERIFIED_SEARCH_UNION_20261102.json`
- SHA-256:
  `1256eac827488579381b4d305bb3186b4b910175c307aaa603f26beb4146dd36`

The audit used 8 CPU workers. The candidate uses 4 workers at runtime.
The 4-worker and 8-worker runs produced the same safe union counts.

## Union result

| Portfolio | Exact outputs | Tasks | Task-normalized floor | Wrong |
| --- | ---: | ---: | ---: | ---: |
| Base + supplemental rules | `72` | `67/240` | `27.9167` | `0` |
| Rule + allowlisted verified search | **`81`** | **`75/240`** | **`31.2500`** | **`0`** |

Net gain over the previous finalist:

- `+9` exact outputs;
- `+8` fully covered tasks;
- `+3.3333` task-normalized points;
- `0` exact-rule losses;
- `0` wrong unique predictions.

The nine new exact outputs are:

- `0c786b71_0`;
- `1190e5a7_0`;
- `1a2e2828_0`;
- `1c786137_0`;
- `1d61978c_0`;
- `21f83797_0`;
- `31d5ba1a_0`;
- `31d5ba1a_1`;
- `34b99a2b_0`.

This is a rule-only floor. It does not claim a leaderboard score and does not
include model predictions on uncovered tasks.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_rule_skip_frozen_union/`

Kernel:

`intoxicatinglips/arc2-rule-skip-verified-search-union`

Mechanism:

1. embed the public primitives, solver, content-key bridge, and union;
2. run verified search before Pass A with 4 workers and fail-open behavior;
3. compute the union of unique exact rules and allowlisted search outputs;
4. skip A/B/C TTT for every task whose outputs are all uniquely covered;
5. write exact union answers to `attempt_2`;
6. keep the model Pass-A top-1 as a byte-frozen `attempt_1` for model tasks;
7. keep rule answers in the checkpoint daemon so an early platform stop still
   preserves them.

The exact union now fully covers `75` tasks / `81` outputs, or `31.25%` of
task TTT slots, up from `67` tasks / `72` outputs.

Artifacts:

- notebook SHA-256:
  `5fca4a824c7fa2ae611598878a490ead1ec6d621543023421d0484216d75f7e7`
- metadata SHA-256:
  `52e6420f7810c0aec7d41989f5e38ab64e2da46515bea5e35ad41cc2a2e0641d`
- manifest SHA-256:
  `8742f5dae5005cea3177d0f5c1cb7d3df8117feb036300440275fef2b1543472`
- notebook size: `992,384` bytes

Static validation passed all checks. Full regression with the `kaggle` conda
environment:

`199 passed`

## Remaining risk

- the notebook is only `8,907` bytes below the 1 MB limit;
- verified search adds CPU work before GPU inference;
- the program allowlist reduces false positives but is based on public data;
- model-processed tasks are outside the `31.25` rule-only floor;
- local labels cannot estimate hidden model-selection variance.

No kernel push, remote dev, scoring submission, or dataset upload was
performed. Any external action requires explicit user approval.
