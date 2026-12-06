# ARC3 Eight-Day Improvement Execution Record

Recorded:

- UTC: `2026-10-26T04:55:39Z`
- UTC+8: `2026-10-26T12:55:39+08:00`
- Base candidate: `kaggle_kernels/candidate_duck_agi_boys_cache_safe/`
- Base control: `kaggle_kernels/arc3_agi_boys_public_control/`
- Upstream reference: public AGI Boys v83, public LB `35.35`
- Current gate: strict finalist gate A
- Predecessor scoring result: submission `57641741`, public score `27.83`

## Decision

The remaining eight days are optimization and validation time, not a second
architecture search. No foundation model will be trained from scratch. Changes
are promoted only when they are local-first, single-variable, reversible, and
supported by matched evidence.

Priority order:

```text
P0 execution timing
  > P1 winner-path replay
  > P2 active memory usefulness
  > P3 completion-hazard scheduling
  > P4 one low-risk public guard/image switch
  > P5 auxiliary model work
```

## P0: Execution Timing

### Diagnosis

Public v83 and v86 have identical cell source. v83 became ready at 535 seconds;
v86 reached its 721-second startup deadline still loading and produced a
`0.00` public result. The current deployment had replaced the 720-second
blocking wait with a 3300-second blocking wait. That preserves server loading
but risks delaying the first environment action beyond the platform's
action-deadline tolerance.

### Implemented direction

- launch SGLang detached;
- start a background health monitor;
- write `/kaggle/working/server_health.json` with launched/loading/ready/
  process-exited/startup-timeout state;
- release the benchmark without waiting for full model loading by default;
- retain one warmup RESET before analyzer readiness;
- retain the existing per-agent first-request grace and retry loop;
- provide `ARC3_SERVER_PREBENCH_WAIT_SECONDS` for an optional short bounded
  pre-benchmark wait.

### Acceptance

- first environment action is independent of full model readiness;
- health status is explicit per run;
- missing/failed server does not masquerade as a scoring result;
- Stage-0 treats `process_exited`, timeout, or missing health telemetry as a
  failure.

Status: implementation and static tests pass; remote timing remains unmeasured.

### First remote timing result

Treatment version 3 reached Kaggle `COMPLETE` but failed Stage-0:

- server health never left `loading`;
- model precache took `1095.99s`;
- target weight load took `1104.91s`;
- first analyzer grace was only `900s`;
- all games exhausted analyzer retries before SGLang readiness;
- result: one warmup action, zero model tokens, ten zero-score games.

This invalidated the first nonblocking implementation. Corrective configuration:

- first analyzer grace: `2400s`;
- precache starts immediately;
- precache model readers: `12`;
- only one precache start remains;
- dev game runtime: `45m`.

The earlier cache audit established that remote and local cell sources were
identical. The failure was startup timing and retry exhaustion, not stale code
or source cache.

## P1: Winner-Path Replay

The public lead retains successful level actions and replays them in a second
run over the same scorecard. It is potentially the highest score-only
post-processing gain because it reuses a known successful route with fewer
model judgments.

Before promotion:

- obtain explicit official confirmation that multiple runs per scorecard and
  maximum-score aggregation are allowed;
- validate deterministic replay on all 25 public environments;
- compare settled frame hashes at every transition, not only final score;
- cover animations, camera changes, RESET, GAME_OVER, and level transitions;
- isolate failure so a replay mismatch returns control to the primary run;
- count replay actions in RHAE.

The current official-rule audit confirms one submission per day and the host's
score calculation, but does not explicitly establish second-run max
aggregation. Replay must therefore remain a separate unaudited branch, not a
hidden assumption in the current treatment.

Technical replay audit completed:

- `10/10` recorded public game streams replayed exactly;
- `1,439/1,439` action transitions matched board, state, and completed-level
  count;
- `49` successful level segments were identified;
- replay remains ineligible for integration until the scorecard contract is
  explicit.

## P2: Active Memory Usefulness

The cache-safe playbook avoids system-prefix churn, but waiting until a context
trim can make a new fact invisible for dozens of turns. The treatment now
adds an ephemeral user-prompt delta:

- stable facts remain in the cached system playbook;
- facts changed since the previous prompt appear once as `ACTIVE EVIDENCE
  DELTA`;
- the delta is bounded to 420 characters by default;
- the delta does not alter the system prefix;
- reinforcement of the same fact appears once;
- retractions and bounded plans are included;
- inactive facts do not silently influence decisions.
- bounded retention ranks `scope=game` facts first, then support count and
  recency, so durable/reinforced facts are not evicted solely by insertion
  order.
- a bounded current-level action-effect digest is generated only when the
  playbook prompt is rendered, preserving exact transition evidence across
  history eviction.
- prompt assembly reserves the current plan and footer before ranked facts,
  caps rendered evidence refs, and records every dropped fact line.
- level/RESET boundaries clear level-scoped plans and emit one observable
  re-plan notice.
- bounded fact evidence lists prefer the newest numeric evidence IDs while
  retaining the omitted-reference count.
- playbook writes normalize evidence IDs and deduplicate claims case-insensitively
  within scope; repeated retractions are counted as redundant.
- restoring a persisted playbook on another level clears the stale plan at
  load and requests a fresh plan.
- corrupt or malformed persisted playbooks are backed up and reduced to a
  sanitized safe fact subset; recovery counts are emitted as telemetry.
- truncated or malformed event JSONL is backed up and reduced to the
  contiguous valid prefix before future appends.
- sanitization markers are removed before each load and only describe the
  current recovery, preventing repeated backups on healthy reloads.
- per-fact citations and downstream action/effect counters are recorded without
  changing current fact ranking.
- a smoothed utility shadow computes future-ranking eligibility only; every
  shadow entry explicitly marks behavior change as not applied.
- no playbook overwrite or event append is allowed after a failed pre-repair
  backup; blocked state is telemetry-visible.
- playbook persistence exceptions are nonfatal, leave in-memory state usable,
  and retry on the next write event.
- a one-shot current-state effect dictionary surfaces prior progress/no-op
  actions as advisory text without hard masking.

Required telemetry:

- delta emissions and included fact count;
- retrieval/fact reference turns;
- action and gameplay effect after retrieval;
- facts repeatedly written but never cited;
- facts cited before a contradiction or regression.

### Kill criteria

- facts remain injected but never cited;
- memory use increases tokens-per-completed-level by more than 10%;
- any stable control game loses a level;
- no completed-level directional gain after four matched passes.

Status: implementation and unit tests pass; remote model adoption remains
unmeasured.

## P3: Completion-Hazard Scheduling

The v83 scheduler estimates expected remaining value from level, action/token
spend, and a declining continuation proxy. A local auxiliary model may improve
allocation only if it remains game-disjoint.

Candidate observable features:

- current level and spend on that level;
- recent gameplay-change rate;
- no-op/HUD-only ratio;
- retry count and deepest level reached;
- progress volatility;
- estimated actions remaining from a Kaplan-Meier or monotone hazard model.

Prohibited:

- game-ID lookup;
- hidden metadata;
- thresholds fit on the same games used for evaluation;
- replacing the ten-stream boundary;
- hard cutoffs from a single failed trajectory.

### Kill criteria

- leave-one-game-out direction is unstable;
- one game supplies the aggregate gain;
- hard-tail games are starved by three hours;
- local score proxy improves while completed levels fall.

Status: deferred until P1/P2 evidence is available.

The pre-existing game-disjoint completion-hazard audit reached holdout AUC
`0.703`, but a level/action-spend baseline reached `0.795`. Its recorded
decision is `reject_no_increment_over_level_action_baseline`. No hazard model
will be added to the candidate from this evidence.

## P4: One Low-Risk Public Switch

The public harness already contains these disabled mechanisms:

- exact-state known-no-op guard;
- fatal-repeat guard;
- animation peak/composite image;
- automatic object-level frame diff;
- level inventory.

Only one mechanism may be enabled per branch:

1. known-no-op guard;
2. fatal-repeat guard;
3. animation image.

`ARC3_NOOP_REPEAT_GUARD=1` has the strongest replicated public lead among these
switches, but also previously produced mixed/negative evidence in another
notebook. It therefore needs its own matched branch and may not be bundled into
the cache-safe treatment.

Status: a separate local branch now enables only
`ARC3_NOOP_REPEAT_GUARD=1` over the unchanged cache-safe candidate. It differs
from its parent only in the title and profile cell, passes behavior checks and
both `506/506` Python suites, and remains unauthorized for remote execution.
It is now the promoted revision-4 enhancement candidate over the revision-3
cache-safe treatment.
See `research/ARC3_CACHE_SAFE_NOOP_GUARD_CANDIDATE_20261026.md`.

The shared startup path now fails before heavy setup on a wrong GPU, incomplete
target/draft shard graph, missing wheelhouse, or missing source bundle. Stage-0
also parses per-game request logs to quantify `known_noop` refusals, immediate
override execution, redirected actions, and guard inertness. See
`research/ARC3_STARTUP_PREFLIGHT_20261026.md` and
`research/ARC3_NOOP_GUARD_OUTPUT_AUDIT_20261026.md`.

The Stage-0 gate also rejects zero-token/warmup-only runs by requiring
`server_health.json` to reach `ready`, positive generated tokens, and model
actions beyond the warmup count. See
`research/ARC3_MODEL_ACTIVITY_GATE_20261026.md`.

The predecessor safe-v3 submission completed at `27.83`. It is below the
earlier memory-v3 score `30.23` but within the observed repeated-family noise;
it does not establish a causal regression. See
`research/SUBMISSION_57641741_ANALYSIS.md`.

## P5: Auxiliary Models

Traditional ML is allowed only after the deterministic and replay branches:

- no-op/death risk classifier;
- click-target reranker;
- action-effect classifier;
- bounded LoRA for format or local decision policy.

Model work must export a fixed checkpoint and preserve the existing serving
stack. Model architecture changes, RoPE variants, and attention replacement are
outside the eight-day critical path.

Status: deferred.

## Execution Snapshot

Completed local work:

- nonblocking server health monitor and bounded optional pre-benchmark wait;
- one-shot active evidence delta;
- exact winner-path technical replay audit;
- completion-hazard integration rejection;
- focused tests for all new logic.

Still required before remote dev:

- explicit user approval for a private, non-scoring Stage-0 push/run.

Completed verification:

- base and isolated Kaggle suites pass `506/506`;
- candidate/control rebuild and static validation pass;
- Stage-0 request:
  `research/DEV_REQUEST_ARC3_AGI_BOYS_CACHE_SAFE.md`.

## Eight-Day Mapping

| Day | Improvement work | Promotion boundary |
|---|---|---|
| D0 | P0 timing fix and P2 active delta | static/full tests pass |
| D1 | P1 replay legality/determinism audit | exact frame parity; otherwise no integration |
| D2 | freeze one memory treatment and one replay treatment | no new method after freeze |
| D3 | one-pass Stage-0 after explicit approval | safety and telemetry only |
| D4 | four matched passes | gate-A direction required |
| D5-D6 | eight matched passes | strict gate A only |
| D7 | finalist/control freeze | user owns scoring slot |

## Current Claim Boundary

The implementation improves execution safety and memory observability. It does
not prove a score increase. No kernel push or scoring submission is authorized
by this record.
