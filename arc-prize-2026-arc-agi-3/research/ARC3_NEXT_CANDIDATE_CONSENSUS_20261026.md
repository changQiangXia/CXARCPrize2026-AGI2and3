# ARC3 Next-Candidate Consensus

Recorded:

- UTC: `2026-10-26T03:46:38Z`
- UTC+8: `2026-10-26T11:46:38+08:00`
- Status: binding working agreement for the next candidate
- Applies to: ARC Prize 2026 ARC-AGI-3
- Latest scoring submission: `57641741`, public score `27.83`

## 1. User decisions

1. The user owns online scoring observation. The agent must not poll the score.
2. The next candidate must maximize completed levels without reducing model
   capability.
3. The online result is now known (`27.83`). A remote candidate still requires
   explicit user approval.
4. Branch instability must be treated as a first-class regression. For the
   previous controls, the treatment should, as far as possible, have more
   per-game wins than losses.
5. Use the available local compute as much as possible. Competitors ahead of us
   are not assumed to have comparable compute.
6. Local evaluation resolution is a structural limitation of this competition.
   This is exactly why spending the limited online submission is risky.
7. Scheduler behavior must be handled with nuance rather than one global
   priority constant or hard stop.
8. Memory and context handling must be closed-loop in the next candidate.
9. Coarse trigger thresholds are not acceptable. Interventions should be
   evidence-driven, adaptive, and reversible.
10. Use local compute to build useful evaluation, replay, and auxiliary-model
    infrastructure.
11. Exact-model fine-tuning, LoRA, and RL are deferred.
12. The online score gate is closed; runtime/infrastructure changes remain
    deferred until a matched candidate is ready.

## 2. Primary objective

Optimize:

```text
stable completed-level gain without per-game capability regression
```

The candidate should not be promoted because of one of the following alone:

- higher aggregate mean;
- lower average action count;
- higher token throughput;
- more enabled mechanisms;
- better tool-call or action-accuracy diagnostics;
- a single public run with a large score.

Completed levels are the primary capability endpoint. RHAE remains the final
score metric because action efficiency determines the score of each completed
level.

## 3. Promotion gate for the next candidate

The following gate applies after a new candidate has completed local
validation. The predecessor score gate is closed: submission `57641741`
completed at `27.83`.

### Safety and validity

- all selected games in the panel are present;
- no crashed/error/failed/exception game state;
- no game loses two levels against control;
- no always-solved control game loses a level;
- profile, circuit-breaker, memory, and per-game telemetry are complete;
- every enabled mechanism proves that it was actually adopted or invoked.

### Stability and direction

- completed-level wins must be greater than completed-level losses;
- RHAE wins must be greater than RHAE losses;
- net completed levels must be positive;
- paired mean RHAE must not decrease;
- a gain concentrated in one game or one pass is rejected;
- if the result is mixed or near the noise floor, add passes instead of
  loosening the gate.

### Evaluation scope

- four matched passes are the minimum coarse screen;
- eight matched passes are required before a serious promotion decision;
- results must be reported per game as well as in aggregate;
- report wins/ties/losses for both completed levels and RHAE;
- report game-cluster paired bootstrap intervals;
- keep stable, volatile, and hard-tail cohorts separately visible.

## 4. Current baseline and its interpretation

Safe v3 versus V3-v4 on `dev_default_10`:

| Metric | V3 v4 | Safe v3 |
|---|---:|---:|
| Mean RHAE | 49.808 | 54.721 |
| Completed levels | 47 | 51 |
| RHAE wins / ties / losses | - | 3 / 3 / 4 |
| Level wins / ties / losses | - | 3 / 5 / 2 |
| Maximum level loss | - | 1 |

Decision:

- safe v3 preserves level direction and fixes both prior hard regressions;
- its RHAE win/loss record is still unstable;
- it is an exploratory submitted candidate, not proof of a stable improvement;
- the next candidate must improve the win/loss structure, not only the mean.

The subsequent hidden result was `27.83`. It is `-2.40` versus the earlier
memory-v3 score `30.23`, but remains within the observed repeated-family noise.
It does not establish either a gain or a causal regression for safe v3.
See `research/SUBMISSION_57641741_ANALYSIS.md`.

## 5. Adaptive intervention contract

No default rule may be triggered only by a fixed action or token count.

Allowed evidence sources include:

- predicted versus observed action effect;
- gameplay-state novelty or lack of novelty;
- repeated HUD-only or no-op transitions;
- contradiction of the active goal hypothesis;
- loss of a previously productive control effect;
- memory retrieval followed by a wrong or stale action;
- context compaction that drops a fact later shown to be necessary;
- expected completion value falling below the opportunity cost of the slot.

Every intervention must:

- declare its evidence;
- have a confidence/calibration signal;
- be reversible;
- be logged with a reason code;
- have an explicit deactivation condition;
- avoid permanently blacklisting an action or game from a single observation.

The removed 50-action no-progress rule is not to be reintroduced. It caused
`ft09` to regress from `4/6` to `2/6` in the matched control history. The 110k
token hard cutoff and 14-stream concurrency are also negative results.

## 6. Memory and context closure

The next candidate must instrument the full memory lifecycle:

```text
observe -> store -> retrieve -> use -> validate -> invalidate or reinforce
```

Bounded prompt retention must prefer durable `scope=game` facts and repeatedly
supported facts before applying recency, so valid long-lived knowledge is not
evicted solely by insertion order.

At history eviction, a bounded digest of recent current-level action effects
should retain exact evidence IDs and outcomes without adding an action
constraint.

Required telemetry:

- facts written, retrieved, and cited in successful/failed actions;
- whether retrieved facts were eventually contradicted;
- level-scoped versus cross-level facts;
- stale coordinates/rules removed at transition;
- compaction failures and deterministic fallback use;
- context size, compression ratio, and retained evidence IDs;
- whether a missing fact can be recovered from lossless history.

Required safeguards:

- evidence-linked facts rather than unsupported prose;
- level transitions invalidate level-local claims;
- failed compaction does not discard the raw evidence store;
- on-demand retrieval is preferred over unconditional prompt injection;
- memory that is never retrieved or never changes behavior is disabled.

## 7. Scheduler direction

The scheduler should eventually estimate:

```text
value(game) =
    completion_probability
  * expected marginal RHAE at current depth
  - opportunity cost
  - runtime risk
```

Requirements:

- preserve a minimum coverage attempt for every game;
- use soft priority decay rather than hard stopping;
- keep 10 active model streams unless a matched test proves otherwise;
- avoid 300-second round-robin slicing that can starve productive games;
- use context-trim or explicit game boundaries for handover;
- never infer completion probability from action count alone;
- validate any scheduler change with game-level event replay and completion
  hazard, not with aggregate action totals.

## 8. Work allowed while waiting for the online score

Allowed and encouraged:

- replay public events and assess per-level failure patterns;
- build game-disjoint early-failure and completion-hazard models;
- improve the local paired evaluation and win/loss reporting;
- prototype adaptive evidence rules behind independent switches;
- test memory invalidation and compaction accounting;
- test deterministic action-effect tables and batch validation;
- instrument mechanism adoption without changing the submitted kernel;
- build a smaller surrogate smoke environment.

Not allowed without the user's result/approval:

- another remote candidate;
- another kernel push;
- another scoring submission;
- polling the active submission;
- exact-model fine-tuning or training;
- runtime/infrastructure changes to the submitted kernel.

## 9. Local/remote boundary

Local hardware:

- NVIDIA RTX 4080 SUPER, 32GB VRAM;
- approximately 62GiB accessible host memory;
- 16 vCPU.

Local can answer:

- game-engine determinism and transition behavior;
- replay and RHAE calculation;
- scheduler and coverage mechanics;
- action-effect/table correctness;
- memory lifecycle correctness;
- game-disjoint auxiliary-model performance;
- schema, crash, and fallback behavior;
- smaller-model adoption smoke tests.

Local cannot exactly answer:

- the 10-stream Qwen3.8-Flash-Next behavior at the production context/replica
  envelope;
- exact server startup and scheduling behavior;
- final hidden-game score.

The last point is an accepted competition risk, not a reason to spend online
attempts on small or noisy deltas.

## 10. Immediate local sequence

1. Finish the completion-hazard/early-failure data contract.
2. Build and validate the game-disjoint hazard model.
3. Upgrade the scheduler simulator from action-count proxies to expected
   marginal RHAE.
4. Implement the memory lifecycle audit and adaptive intervention switches.
5. Replay completed and failed levels to identify where an extra level should
   have been recoverable.
6. Run a four-pass local screen with the surrogate where appropriate.
7. Wait for the user's online result before choosing the next remote
   candidate.

Pre-registered hypotheses:

- `research/experiments/ARC3_SAFE_V3_NEXT_plan.json`

Related design record:

- `research/ARC3_SAFE_V3_NEXT_IMPROVEMENT_POOL_20261026.md`
- `research/ARC3_LOCAL_HORIZON_SIM_20261026.md`
