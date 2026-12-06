# ARC3 Adaptive Public Portfolio Improvement Plan

Recorded:

- UTC: `2026-10-28T16:27:13Z`
- UTC+8: `2026-10-29T00:27:13+08:00`
- Competition: `arc-prize-2026-arc-agi-3`
- Frozen scored base: submission `57567132`, memory-v3, public `30.23`
- Status: local implementation complete; no remote dev or scoring request made

## 1. Diagnosis

The score is the weighted ARC-AGI-3 level score. Completion dominates the
headroom: the public oracle calibration attributes about `50.30` points to
unfinished levels and only `2.30` points to action inefficiency. Therefore a
context policy must improve useful completion and should not impose a hard
action/token stop.

The `30.23` candidate is the strongest internally reproduced base:

- exact Franzen v1 harness lineage;
- solved-level memory;
- 10 active streams;
- the model/serving bundle already used by the scored submission.

The `19.63` v14 result combined that family with several additional policy
layers. It is not a valid reason to alter the memory-v3 base, and its dev mean
of `72.26` reinforces that the ten-game panel is not a hidden-score estimator.

## 2. Public Evidence Used

| Source family | Transferable mechanism | Evidence boundary |
|---|---|---|
| Tufa / Franzen | Duck REPL, prompt state, visual grid, context eviction, persistent helpers | Multiple high-score descendants; no single-run causal proof |
| AGI Boys | priority scheduler, RESET/UNDO exposure, no-op/stale batches, diff image, animation, persistent functions | Best public version `35.35`; same-family runs vary from `18.20` to `35.35` |
| Lalalia / M85 | cache-safe solved-level memory | Best public version history `33.94`; small same-code sample remains noisy |
| Milestone serving variants | context/concurrency tradeoffs, token-rate instrumentation, cache health | More streams alone are not a win; KV pool and context must match |
| CPU paper and arc-skill | prediction, probes, plan checks, context trimming | Strong mechanism lead, but mandatory action gating is high risk |
| Duck Lab | no-op guard and negative concurrency/stall results | Keep ten streams; no hard progress cutoff |

No notebook is copied wholesale. The scored memory-v3 base remains authoritative,
and public mechanisms are ported behind independent switches.

## 3. Implementation

### Adaptive context controller

Module: `src/arc3_adaptive_context_budget.py`

The controller is per agent, not process-global. It wraps `analyze`,
`_ensure_session`, `_trim_messages_for_context`, and
`_note_history_evicted`.

Token budget:

- floor: `65,536`;
- ceiling: analyzer context minus output reserve and safety margin
  (`118,272` under the frozen `131,072 - 12,288 - 512` envelope);
- initial: `106,496`;
- adjustment step: `8,192` tokens;
- minimum adjustment interval: two turns;
- at most eight budget changes per level, reset on level progress;
- context drain is proportional to the active budget (`49%`), bounded to
  `24,576..58,368`, using a per-agent `ContextVar`;
- extra drain is limited to `4,096` tokens.

Image scale:

- bounded to `4-10` using the official Tufa 4x guidance and popular 10x forks;
- selected through a `ContextVar`, so one game cannot mutate another game's
  environment;
- restored on level progress when throughput is healthy;
- reduced under sustained context pressure/slow throughput.
- reduced after two consecutive prompts with image-token share at or above
  `17%`, or immediately under `20%` image share/high context pressure;
- limited to two downgrades per level, so 10x cannot fall below 6x through
  proactive image savings alone;
- restore operations have a four-turn cooldown after a downgrade to prevent
  image-scale oscillation.

Signals:

- prompt pressure against the current budget;
- recent trim rate;
- served prefix-cache hit ratio from `cached_tokens`;
- generated tokens per second relative to the agent's own EMA;
- generated tokens and turns since level progress;
- level transition;
- current image scale and bounded adjustment state.

The controller never:

- stops a game or action;
- raises into the agent path;
- writes a global environment flag per turn;
- deletes raw event evidence;
- changes the system prompt or scoring formula.

Every decision is appended under
`/kaggle/working/adaptive_context_budget/<game>.jsonl`.

### Public trick registry

Module: `src/arc3_public_trick_portfolio.py`

The registry contains 39 mechanisms. Each has a public source family, risk
tier, guard, and runtime mode:

- `on`: active;
- `guarded`: active only behind evidence/confidence gates;
- `shadow`: code/telemetry present, behavior disabled;
- `off`: ported but inactive;
- `ported_not_active`: contract documented but intentionally not integrated.

The `adaptive` profile activates only:

- solved-level memory;
- posterior-gated top3 action prior;
- one staged level-1 retry;
- no-op guard with immediate override;
- ten-stream priority scheduler;
- RESET/UNDO exposure;
- current-grid/diff/game-over visuals;
- animation timeline;
- game-scoped persistent helpers;
- context/history hysteresis;
- deterministic runtime postprocessing;
- Beta-gated phase failure guard;
- calibrated optional-tool risk control;
- adaptive token/history/image budgets.

The following are ported but shadow/off in the default profile:

- death-repeat guard;
- animation image;
- history image window;
- Tufa world-model sections;
- active evidence delta;
- mandatory prediction gate;
- epistemic tool bundle;
- goal-predicate verifier.

Winner-path replay and multi-pass ensembling remain `ported_not_active` or
`off`: one competition scorecard rejects repeated game IDs, and two local
passes mix selection with stochastic game behavior.

Deliberately outside the default runtime:

- 14/16-stream variants: the matched SGLang control regressed and the
  milestone serving profiles use different KV/cache geometry;
- video/multi-frame input: public Tufa evidence says the smaller coding model
  struggles to use this effectively;
- tested persistent modules: kept `ported_not_active` until the broader
  sandbox contract is validated;
- SFT/STaR/RL/LoRA and REAP pruning: no adapter or trained artifact is attached,
  and local compute cannot validate Flash-Next end to end before the deadline;
- automatic model-family switching: no local hidden-like evidence.

## 4. Variants

Three same-source artifacts were generated:

| Profile | Purpose | Notebook SHA-256 | Bytes |
|---|---|---|---:|
| `adaptive` | adaptive floor + evidence-gated public mechanisms | `ba4661c07dd30237aad0098d37304d4b62a687e6b8f326432bfd043ee83b5eff` | 672,465 |
| `adaptive_floor` | v3 plus context/image controller only | `5f28760ed1ac738368d7e31e145c1aef74526ae087505979f15b09c655143dd6` | 672,471 |
| `v3` | exact memory-v3 control | `c6984381214cc8dd5a52c97215c840a19ac9a43ea32c425a0eaca7ecae910d36` | 672,459 |

Variant identity audit:

- all variants have the same number of cells;
- every runtime cell is byte-identical;
- exactly one cell differs between the control and each adaptive variant;
- that cell is the default `ARC3_COMPOSITE_PROFILE`.
- the `v3` profile explicitly sets `ARC3_ADAPTIVE_CONTEXT_BUDGET=0`.

Artifacts:

- `kaggle_kernels/candidate_duck_memory_adaptive_public/`
- `kaggle_kernels/candidate_duck_memory_adaptive_floor/`
- `kaggle_kernels/arc3_memory_adaptive_v3_control/`
- `research/ARC3_ADAPTIVE_VARIANT_IDENTITY.json`

## 5. Degradation Insurance

1. `v3` control is generated from the same source, not a separate codebase.
2. `adaptive_floor` isolates context/image changes as one variable.
3. Optional-layer activation is fail-open.
4. The existing circuit breaker captures the memory-v3 method set and restores
   it after an optional-layer exception.
5. The circuit breaker is installed after all optional wrappers; fallback also
   disables learned models, prediction checks, episodic evidence, and phase
   hints.
6. High-risk public mechanisms remain shadow/off by default.
7. Context changes are bounded, hysteretic, and have no hard stop.
8. Image scale uses per-agent context variables rather than global env writes.
9. All variants retain the BYOD/startup hardening and fail-closed startup
   preflight inherited from the candidate chain.
10. High-risk winner replay and multi-pass ensembling are not active.

## 6. Registered Hypotheses

Plan:
`research/experiments/plans/arc3_adaptive_public_portfolio_20261029.json`

| ID | Hypothesis | MDE | Kill condition |
|---|---|---:|---|
| H1 | adaptive controller is fail-open and preserves v3 levels | 0.0 | any complete-game regression or activation error |
| H2 | adaptive budget improves tokens per completed level without level loss | 0.5 | fewer level wins or no directional gain |
| H3 | evidence-gated public profile adds net levels over adaptive-floor | 0.5 | no directional gain after four matched passes |
| H4 | portfolio has zero stable-game regression and no two-level loss | 0.0 | any stable loss or two-level loss |
| H5 | dynamic image budget lowers image-token share by at least 20% without level loss | 0.2 | level loss or <20% image-token reduction |
| H6 | no-op guard blocks exact repeats without extra token cost/level loss | 0.0 | guard inert, token cost rises, or level loss |

All remain `PENDING`. Static tests and implementation do not count as score
evidence.

## 7. Verification

Completed:

- workspace suite: `536 passed, 6 subtests passed`;
- new focused suite: `23 passed`;
- all three profile cells execute successfully;
- adaptive controller tests cover bounds, hysteresis, image-scale changes,
  fail-open installation, telemetry, and breaker fallback;
- all three static validation reports pass;
- same-source identity audit passes;
- `kaggle-score-climb/scripts/doctor.py`: `16 PASS / 1 allowed WARN / 0 FAIL`.
- complete three-pass candidate audit: `72/72` checks passed;
- the audit was repeated three times with byte-identical output hash
  `af58724956b010426a9eebdb1b45e0e842f67a0c7001f4f0fde47e47b732ae77`.

Recorded memory-v3 replay:

- 10 games;
- 573 completed requests;
- 37,990,006 prompt tokens;
- 917,084 completion tokens;
- prefix-cache hit share `94.77%`;
- image-token share `13.47%`;
- only one observed prompt exceeded the static `118,272` budget;
- the controller's token budget moved across its full bounded range;
- image-share simulation reduced scale below 10 in two games;
- 92 of 573 historical turns selected a scale below 10, bounded to 4-10.

The replay is evidence for budget mechanics and pressure calibration, not for
score improvement. H5 remains unvalidated because recorded request payloads
were produced at 10x and cannot prove the completed-level effect of dynamic
image scaling.

Not completed:

- no remote dev with the adaptive profile;
- no remote dev with the adaptive-floor profile;
- no remote v3 matched rerun;
- no competition submission;
- no confirmed score delta over `30.23`.

## 8. Next Gate

The first remote dev pair should be:

1. `ARC3 Memory Adaptive V3 Control`;
2. `ARC3 Memory Adaptive Floor`.

This pair isolates the adaptive context controller. Only after both are healthy
should `ARC3 Memory Adaptive Public Portfolio` run. Dev is an integration and
activation test, not a hidden-score estimator.

Required dev evidence:

- exact RTX PRO 6000 or fail early;
- model server reaches `ready`;
- ten games produce model actions;
- memory and context controllers report active;
- adaptive telemetry exists for every game;
- image scale and token budget remain bounded;
- no circuit-breaker fallback unless explicitly explained;
- no crash, missing game, empty action stream, or traceback.

No kernel push, remote dev, or competition submission is authorized by this
document.
