# ARC3 Nonregressive Merged Candidate

Recorded:

- UTC: `2026-10-25T14:46:00Z`
- UTC+8: `2026-10-25T22:46:00+08:00`

## Purpose

Merge the aggressive
`candidate_duck_memory_composite_top3_phase_goal_epistemic_lean` mechanisms
into the safe nonregressive candidate without discarding improvements proven
on trace-level controls.

## Merge contract

The merged source differs from safe in only two cells:

1. title/identity;
2. default profile `safe -> merged`.

All runtime modules are identical.

Safe improvements retained:

- Jeffreys success-UCB top3 with frequency-mass gate;
- staged retry at first boundary `>=120`, fallback `>=170`;
- Beta phase guard requiring support two and posterior success <= `0.2`;
- tool risk control;
- episodic/runtime controls.

Aggressive layers added:

- early fork;
- prediction gate;
- deterministic epistemic tools;
- goal predicate verifier.

Learned effect/click policies and recovery hints remain disabled.

## Failure-prevention carryover

The V4 exploratory trial exposed a concurrent status `.tmp` collision. The
merged candidate includes:

- per-path locks and unique temporary files;
- telemetry-only runtime status failure;
- invalid crashed/error states;
- Stage-0 `all_game_states_clean`;
- no push before explicit approval.

## Evaluation order

1. merged vs same-source v3 control, one-pass Stage-0;
2. only if clean, the eight-pass merged-vs-v3 noninferiority plan;
3. merged vs safe as a separate attribution plan if remote budget permits.

Plans:

- `research/experiments/plans/composite_merged_stage0.json`
- `research/experiments/plans/composite_merged_nonregression_8p.json`
- `research/experiments/plans/composite_merge_attribution_8p.json`

## Stage-0 result: rejected

Both private version-1 kernels completed on 2026-10-25 UTC. The matched
10-game dev result was:

- v3 control mean RHAE: `50.29`;
- merged mean RHAE: `41.44`;
- paired delta: `-8.85`;
- completed levels: `48 -> 42`;
- actions: `1344 -> 1196`;
- wins: `2 -> 1`.

The completed-layer ceiling fell by `8.59`, while action-efficiency loss
increased by only about `0.26`. The regression is therefore driven by missing
levels, not by action-count inefficiency.

With the corrected `dev_default_10` gate, the current rejection conditions are:

- `ft09` and `tu93` each lost two levels;
- the historical merged run retained only one shared file for each of
  hypothesis, episodic, and prediction telemetry instead of one file per game.

The earlier Stage-0 report also requested staged-retry telemetry because a
whole game exceeded 120 actions. The corrected gate uses level-1 actions:
level-1 counts in this run were `4-38`, so no game was retry-eligible.

Evidence:

- `research/ARC3_MERGED_STAGE0_REJECTION_REPORT_20261026.json`
- `remote_outputs/v3_control_stage0_v1/benchmark.json`
- `remote_outputs/merged_stage0_v1/benchmark.json`

Decision: do not advance merged. The next matched comparison uses the
conservative `safe` profile in
`research/DEV_REQUEST_SAFE_MATCHED_20261026.md`.

## Claim boundary

The version-1 merged run was a public matched dev, not a hidden score.
It failed Stage-0 and does not establish non-inferiority relative to the
scored `30.23` memory-v3 result.

Local artifact:

- notebook SHA-256:
  `1c7a01612955104e732004fab461f8e1c492250d95d5baa7c80d495bc1296a55`
- size: `620669` bytes
- base/isolated tests: `452/452` each
- static validator: pass
- merged Stage-0 readiness:
  `research/ARC3_NONREGRESSIVE_MERGED_STAGE0_READINESS.json`
