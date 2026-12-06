# ARC3 AGI Boys Cache-Safe Stage-0 Dev Request

Recorded:

- UTC: `2026-10-26T09:01:27Z`
- UTC+8: `2026-10-26T17:01:27+08:00`
- Status: local preflight ready; no remote action executed

## Requested external action

After explicit user approval, push and run one matched Stage-0 dev pass for:

- treatment: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook`;
- control: `intoxicatinglips/arc3-agi-boys-public-control`.

This request is for private non-competition-rerun kernels only. It does not
authorize a competition submission or consume the daily scoring slot.

## Exact artifacts

Treatment:

- directory: `kaggle_kernels/candidate_duck_agi_boys_cache_safe/`;
- notebook bytes: `655158`;
- notebook SHA-256:
  `8e36353a80bdddfe96a92135b1476e78fbd1b104fe0ded32cab2ea4ef02f7d8b`;
- default profile: `agi_cache`.

Control:

- directory: `kaggle_kernels/arc3_agi_boys_public_control/`;
- notebook bytes: `654674`;
- notebook SHA-256:
  `c874848dca1ed5683dff89b6c81c7c7fee95dbc54c4fbb7a84d9bc1d91b36660`;
- default profile: `agi_control`.

The notebooks differ only in cells `[0, 30]`. All runtime cells are identical.

## Stage-0 protocol

- panel: `dev_default_10`;
- games:
  `lp85, sb26, tr87, ft09, tu93, re86, ar25, r11l, sc25, vc33`;
- one pass per arm;
- 45-minute per-game dev runtime;
- private kernel;
- internet disabled;
- no competition submission;
- no agent polling after launch.

Plan:

`research/experiments/plans/composite_cache_safe_playbook_stage0.json`

## Newly added safety and treatment behavior

Shared by both arms:

- SGLang is launched detached;
- `/kaggle/working/server_health.json` records launched/loading/ready/process
  exit/startup timeout;
- benchmark release does not block on full model startup;
- first analyzer request may wait up to 2400 seconds for SGLang;
- model files are precached immediately with 12 readers;
- startup preflight validates the real RTX, model indexes, every shard,
  wheelhouse, and source bundle before heavy setup;
- target and draft asset fingerprints match across both arms;
- one warmup RESET occurs before the analyzer is ready;
- per-agent first-request grace remains enabled.

Treatment only:

- append-only transition evidence;
- evidence-backed playbook;
- system playbook commits only at context trim;
- level/RESET facts demote to assumptions;
- one transition notice at a boundary;
- one bounded active-evidence delta in the next user prompt;
- durable/support-aware bounded playbook fact retention;
- bounded current-level recent action-effect digest at prompt render;
- plan-first prompt budgeting with explicit fact drops and evidence-ref caps;
- level/RESET plan invalidation with one-shot re-plan notices;
- latest-evidence-first rendering within bounded fact lines;
- normalized, scope-aware fact deduplication and idempotent retractions;
- load-time stale-plan invalidation for restored playbooks;
- fail-open playbook load recovery with retained pre-recovery backups;
- append-only event-log prefix recovery with retained pre-recovery backups;
- idempotent recovery markers that do not retrigger on healthy reloads;
- per-fact citation and observed-effect telemetry;
- unknown-fact and utility-shadow schema with no applied behavior change;
- pre-repair backup failure blocks destructive repair and appends;
- persistence errors are nonfatal and retryable;
- current-state action-effect hints are bounded, one-shot, and advisory;
- adoption and lifecycle telemetry.

## Pass criteria

- both kernels reach `COMPLETE`;
- all ten games present;
- no crashed/error/failed/exception game state;
- treatment has one evidence-loop telemetry file per game;
- both arms have one episodic telemetry file per game;
- `server_health.json` reaches `ready`;
- generated tokens are positive and actions exceed the warmup-only count;
- per-game request logs parse and control has no `known_noop` event;
- no level-1 coverage regression;
- no game loses two levels;
- no always-solved control game loses a level;
- profile and circuit-breaker status files are present;
- control reports evidence disabled;
- treatment reports evidence installed and enabled;
- adoption is non-inert on treatment;
- fact-ranking telemetry is present and distinguishes inert from active
  retention;
- effect-digest schema is present and reports render/event/character footprint;
- prompt-budget schema is present and reports rendered/dropped fact lines and
  omitted evidence references;
- plan-demotion schema is present and reports level/RESET plan clears;
- playbook load-recovery schema is present and reports dropped/downgraded facts;
- event-log recovery schema is present and reports recovered/discarded lines;
- fact-usage schema is present and reports citation/effect counters;
- utility-shadow schema is present and every entry has
  `behavior_change_applied=false`;
- repair-blocked, save-suppressed, and event-append-blocked telemetry is present;
- `playbook_save_errors` telemetry is present;
- state-effect hint schema and action-class counts are present;
- no competition submission is created.

Stage-0 does not call the candidate a finalist. Any score direction claim
requires four matched passes, then eight for serious promotion.

## Existing technical evidence

- base Python: `506/506`;
- isolated Kaggle Python: `506/506`;
- candidate/control static validator: pass;
- public v83/v86 source equivalence: pass;
- winner-path technical replay: `10/10` games, `1,439/1,439` transitions;
- winner-path integration: disabled pending explicit scorecard aggregation
  rules;
- hazard-model integration: rejected against a simpler baseline.

## Approval phrase

`批准 ARC3 AGI Boys cache-safe Stage-0 dev，两个 kernel 各 1 pass，不提交 scoring`

The prior scoring observation gate remains binding: the user owns the active
score result, and the agent must not poll it.
