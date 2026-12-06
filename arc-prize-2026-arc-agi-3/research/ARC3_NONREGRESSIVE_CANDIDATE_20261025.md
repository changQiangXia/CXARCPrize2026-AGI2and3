# ARC3 Nonregressive Memory Composite

Recorded:

- UTC: `2026-10-25T18:58:00Z`
- UTC+8: `2026-10-26T02:58:00+08:00`

## Purpose

Produce a locally ready candidate derived from the score-first deterministic
composite that reduces the probability of catastrophic or unnecessary
degradation relative to `ARC3 Franzen Memory Candidate` version 3.

This is a risk-reduction candidate, not a guarantee of score
non-inferiority.

## Candidate

Directory:

`kaggle_kernels/candidate_duck_memory_composite_nonregressive/`

Submitted version-3 notebook SHA-256:

`8ac2075ed5961e60e6c3cb000a8db8b7b91029efbcac4d633cb64cca4e14742e`

Submitted version-3 notebook size:

`622457` bytes.

The current local candidate has since been rebuilt to `622557` bytes with
SHA-256
`5fd02fd17c5dc3456c20013e374c483cbd7710fd9722c0b250f8ab9584701a73`.
The online result below applies only to submitted version 3, not to the current
local rebuild.

## Safe default

The default `safe` profile retains:

- rule-only solved-level memory;
- frequency-gated success-UCB top3 candidate prior;
- staged one-shot level-1 retry at action 120 with action-170 fallback;
- reversible runtime postprocess;
- phase-aware failure memory with Beta-Bernoulli support gating.
- risk-controlled abstention for optional helper tools.
- rolling latency-drift abstention for sustained runtime slowdown.

It disables:

- solved-level action transcripts and turn reasoning;
- episodic prompt injection;
- context-drain forced-action checkpoints;
- generic no-progress probes;
- level-1 early fork;
- mandatory prediction grammar;
- epistemic controller;
- goal-predicate verifier;
- learned effect/click policies;
- recovery hints.

`full` reproduces the aggressive composite. `v3` disables all optional layers
while retaining solved-level memory.

`merged` is an opt-in superset retaining every safe control while enabling
early fork, prediction checks, deterministic epistemic tools, and the goal
verifier. A separate merged kernel defaults to this profile; the main
candidate defaults to safe.

## Failure containment

- optional-layer activation failures are logged and ignored;
- a runtime circuit breaker restores the captured memory-v3 method set and
  disables optional layers after an uncaught exception in analyze or an
  optional prompt/history/normalization/context-trim hook;
- intentional `ProbeConstraintError` guard failures remain fail-closed and are
  not swallowed by the circuit breaker;
- concurrent runtime/episodic status writes use per-path locks and unique
  temporary files;
- hypothesis, episodic, and optional prediction metrics use the runtime state
  filename, so games sharing the same `artifacts` directory retain separate
  telemetry files;
- runtime status persistence is telemetry-only, so I/O failure cannot abort a
  game session;
- `crashed/error/failed/exception` game states are invalid evaluation records;
- Stage-0 contains an explicit all-game-state-clean hard gate;
- activation profiles are written to
  `/kaggle/working/composite_profile_status.json`;
- circuit-breaker state is written to
  `/kaggle/working/composite_circuit_breaker_status.json`;
- model, serving, input resolution, and base memory remain fail-closed at
  infrastructure boundaries;
- no optional mechanism may bypass the frozen solver action path.

## Validation

- static validator: pass;
- underlying composite validator: pass;
- fail-open activation checks: pass;
- non-regression gate unit tests: pass;
- base Python suite: `455/455`;
- isolated Kaggle Python suite: `455/455`;
- local panel evaluation: not performed;
- V3 and safe differ in exactly two source cells: title/identity and profile;
- matched safe-v3/V3-v4 dev is running;
- matched Stage-0 passed;
- competition submission: ref `57641741`, `COMPLETE`, public score `27.83`;
  score observation was reported by the user.

## Non-inferiority gate

Preregistration:

`research/experiments/plans/composite_nonregression_8p.json`

Implementation:

`src/arc3_nonregression_gate.py`

Required evidence:

- exact v3 and safe-composite runs on the same panel;
- at least eight paired passes;
- valid records;
- no level-1 coverage regression;
- no game loses two levels;
- paired RHAE 95% confidence lower bound no lower than `-0.5`.

The gate is not evaluated because no matched run directories exist.
`noninferiority_passed` is therefore `null`, not true.

The Stage-0 safety evaluator is at
`src/arc3_nonregressive_stage0_gate.py`; its preregistration is
`research/experiments/plans/composite_safe_noprog_stage0.json`. It checks
profile/circuit-breaker status, staged-retry telemetry, record validity,
per-game telemetry completeness, level-1 coverage, and catastrophic level
loss. It does not use one-pass score as non-inferiority evidence.

The Stage-0 panel is now `dev_default_10`, the exact set of games run by the
offline dev branch. Staged-retry execution is required only when level 1
itself reaches 120 actions; whole-game action count is no longer used.

The candidate manifest now embeds the Stage-0 gate, Stage-0 plan, full
eight-pass plan, same-source control readiness, and all of their hashes under
`noninferiority_protocol` / `files`, so evaluation artifacts remain
self-describing when archived.

## Safe vs V3 Stage-0 result: rejected

The matched version-2 V3 and version-1 safe runs completed all 10 games.
Stage-0 failed the pre-registered `no_game_lost_two_levels` gate:

- V3 mean RHAE: `46.594`;
- safe mean RHAE: `43.521`;
- paired delta: `-3.073`;
- paired 95% CI: `[-23.492, +17.431]`;
- completed levels: `46 -> 44`;
- maximum single-game loss: four levels.

The score result was 4 wins, 2 ties, and 4 losses. Safe improved `ft09`,
`lp85`, `tu93`, and `vc33`, but `sb26` fell from `8/8` to `4/8` and `r11l`
fell from `3/6` to `1/6`. Excluding `sb26`, the remaining mean delta is
`+5.574`, so the negative aggregate is dominated by one extreme game.

The safety gate still requires rejection. Safe is not promoted to the
eight-pass comparison.

Evidence:

- `research/ARC3_SAFE_VS_V3_STAGE0_REPORT_20261026.json`
- `research/ARC3_SAFE_VS_V3_STAGE0_ANALYSIS_20261026.md`
- `remote_outputs/v3_control_safe_match_v2/benchmark.json`
- `remote_outputs/safe_stage0_v1/benchmark.json`

## Safe-rule-only Stage-0 result

The low-disturbance rebuild fixed the `sb26` failure and improved the
aggregate, but Stage-0 still failed on a different game:

- V3 mean RHAE: `35.256`;
- safe-rule-only mean RHAE: `41.495`;
- delta: `+6.239`;
- paired 95% CI: `[-4.585, +15.219]`;
- completed levels: `41 -> 43`;
- outcomes: seven gains, two ties, one loss;
- `sb26`: fixed, `8/8`, RHAE `93.92`;
- remaining failure: `ft09 4/6 -> 2/6`.

The generic no-progress probe fired once on `ft09`, captured no checkpoint,
and blocked three oversized batches. The candidate remains rejected and is
not promoted to the eight-pass gate.

Evidence:

- `research/ARC3_SAFE_RULEONLY_VS_V3_STAGE0_REPORT_20261026.json`
- `research/ARC3_SAFE_RULEONLY_VS_V3_STAGE0_ANALYSIS_20261026.md`
- `remote_outputs/v3_control_ruleonly_match_v3/benchmark.json`
- `remote_outputs/safe_ruleonly_stage0_v2/benchmark.json`

A private same-source v3 control is now locally ready:

- directory: `kaggle_kernels/arc3_nonregressive_v3_control/`;
- kernel id: `intoxicatinglips/arc3-nonregressive-v3-control`;
- notebook SHA-256:
  `911e857e2c854b082bb9096348aa58f646adf86c72922a215cc4fbff4334d3c2`;
- exactly two source cells differ from safe: title/identity and default
  profile `safe -> v3`;
- readiness: `research/ARC3_NONREGRESSIVE_V3_CONTROL_READINESS.json`;
- paired request: `research/DEV_REQUEST_SAFE_NOPROG_20261026.md`;
- readiness: `research/ARC3_NONREGRESSIVE_STAGE0_READINESS.json`;
- pushed as V3 version 4 and safe version 3;
- both matched offline runs are running;
- no competition submission is authorized until Stage-0 passes and the
  single daily slot receives a final eligibility check.

## Safe no-progress-probe removal

Safe version 3 makes one behavioral change from safe-rule-only version 2:

```text
ARC3_HP_NO_PROGRESS_ACTIONS=1000000000
ARC3_HP_REPEAT_ACTIONS=0
```

This disables the generic 50-action no-progress interruption that produced
the checkpoint-less `ft09` regression. The staged level-1 retry at 120
actions with a 170-action fallback remains enabled, as do all other safe
controls.

The matched panel is `dev_default_10`, one pass per arm. Competition scoring
has one daily slot and is not auto-submitted.

## Online result

Submission `57641741` completed with a public score of `27.83`.

That is `-2.40` versus the earlier memory-v3 result `30.23`, but the two
entries are different candidates and the repeated-copy family has a
one-run standard deviation of roughly `3.93`. The difference is `0.61`
standard deviations and does not establish a causal regression.

The submission is also `+2.05` above the earlier D-prime result `25.78`.
Neither comparison is controlled at the hidden-score level.

The one-pass Stage-0 panel favored safe over V3 (`54.721` versus `49.808` mean
RHAE), but its confidence interval crossed zero and the local ordering did not
transfer to the full hidden run. Treat this as evidence that the local
10-game gate is a safety gate, not a reliable score selector.

Full analysis: `research/SUBMISSION_57641741_ANALYSIS.md`.

## Posterior gate

The safe profile keeps the original frequency-based eligibility gate: a
`Dirichlet(alpha=0.5)` posterior over five canonical controls must give the
frequency-ranked top3 a posterior mass of at least `0.8`.

The emitted candidate set is now ranked separately by a Jeffreys
Beta(0.5, 0.5) success UCB:

```text
score(action) = posterior_mean(action)
              + 0.5 * posterior_sd(action)
```

It uses at most the latest 30 action/effect pairs per completed level. The
effect is classified from frame diffs as `gameplay_change`, `level_completed`,
`hud_only`, `noop`, or `shape_change`; only the first two count as successes.
This lets the top3 cover a successful but underexplored control without
increasing the number of gated injections.

Observed gate behavior:

- public Tufa: `7 -> 6` injections, top3 hit rate `83.3%`;
- memory-off v1: `14 -> 11` injections, top3 hit rate `100%`;
- memory-on v6: `15 -> 12` injections, top3 hit rate `81.8%`;
- effective-after-hit rate remained `80%`, `100%`, and `100%`.

Those counts come from the original retained-history gate audit. The runtime
candidate now uses the same latest-30-actions-per-level window as the existing
memory tail, so the success-UCB table below is the operational comparison.

This gate is a conservatism control, not a score-promotion claim. Audit:

- `research/ARC3_TOP3_POSTERIOR_GATE_AUDIT.json`
- `research/ARC3_TOP3_POSTERIOR_GATE_AUDIT.md`

Success-UCB audit over the actual 30-action tail:

- public Tufa: gated top3 hits `2 -> 2`;
- memory-off v1: `8 -> 8`;
- memory-on v6: `10 -> 11`;
- no dataset/tail slice regressed in top3 or effective hits;
- the only aggregate gain is one paired game with zero observed paired-game
  losses, so the bootstrap lower bound remains `0.000`.

Reports:

- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.json`
- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.md`

This is observed trace evidence, not model adoption or hidden-score uplift.

A posterior-dominance switch gate reduced behavior-changing UCB sets but lost
one top3 hit in the memory-on 15-action robustness slice, so it was rejected.
The plain success-UCB ranker remains enabled.

## Beta-Bernoulli phase gate

The safe profile no longer blocks on a single failure observation. It requires:

- at least two observed no-op/HUD failures for the same phase key;
- Jeffreys Beta(0.5, 0.5) posterior success probability no greater than `0.2`;
- the existing one-immediate-reissue override;
- immediate invalidation after contradicting gameplay success.

Observed support-two behavior:

- public Tufa: 62 groups across 17 games, 241 potential redundant actions,
  zero later-success conflicts;
- memory-off v1: zero eligible groups;
- memory-on v6: one eligible group but zero potential blocks because it has
  exactly the minimum support.

Audit:

- `research/ARC3_PHASE_BETA_GATE_AUDIT.json`
- `research/ARC3_PHASE_BETA_GATE_AUDIT.md`

## Staged retry

The safe profile evaluates a single observable stagnation checkpoint:

```text
if at the first turn boundary >=120 the latest 20 effects contain
   >=25% noop/border_only:
    force one RESET now
else:
    force one RESET at the first turn boundary >=170
```

The checkpoint is evaluated once, requires all 20 observations, and fails
toward the 170 fallback when evidence or configuration is incomplete. The
full profile retains its historical action-140 retry.

Preregistered public proxy results:

- pure 170: mean delta `+0.0750`, W/L/T `14/0/11`;
- staged 120/170: mean delta `+0.1530`, W/L/T `16/0/9`;
- gain over pure 170: `+0.0781`;
- staged bootstrap lower bound: `+0.0659`;
- late-success exposures: `2`;
- leave-one-game-out selected threshold `0.25` in 24 folds and the adjacent
  `0.30` threshold once, with zero held-out game losses.

A follow-up state-diversity veto removed both late-success exposures, but its
gain over pure 170 fell to `+0.0409`, below the preregistered `+0.05` MDE, so
the veto was rejected and is not enabled.

Reports:

- `research/ARC3_STAGED_RETRY_AUDIT.json`
- `research/ARC3_STAGED_RETRY_AUDIT.md`
- `research/experiments/H2E_STAGED_RETRY.md`

## Optional-tool risk control

Optional helpers use per-tool latency limits and a 95% Wilson
lower-confidence failure-rate budget of `0.1`, with a minimum of three calls.
A blocked optional tool returns a structured abstention response without
executing that snippet. Ordinary base action snippets remain unaffected.

Raw conformal thresholds below five seconds are overridden by the
controller's five-second floor. The selected policy is `max(5s, 1×q)`.
It had zero observed exceedance on both the original 10-payload holdout and an
external set of 5 remaining public plus 20 memory-dev payloads. This is a
conservative empirical guard, not a hidden-score conformal guarantee.

The controller also monitors a rolling window of the latest eight calls. If
the median reaches 80% of the limit after at least five observations, that
optional tool is blocked for a 120-second cooldown. The latency window is
cleared after cooldown; repeated drift doubles the cooldown to a 600-second
cap. This allows recovery from transient timer spikes without changing the
5-second hard cap. Failure-rate blocks do not expire by time.

Synthetic timer validation passed for isolated spikes, transient drift,
persistent degradation, and permanent failure-budget blocks. The cooldown
sequence is `120 -> 240 -> 480 -> 600` seconds. Report:
`research/ARC3_DRIFT_POLICY_SIMULATION.md`.

Audit:
`research/ARC3_TOOL_RISK_CONTROL_20261025.md`

## Claim boundary

The candidate has no complete-game or remote score. Confirmed delta versus the
scored `30.23` reference remains `0.00`. Fail-open engineering reduces
catastrophic failure risk but cannot establish score non-inferiority.
