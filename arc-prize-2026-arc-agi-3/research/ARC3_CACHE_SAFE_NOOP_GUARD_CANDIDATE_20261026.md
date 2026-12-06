# ARC3 Cache-Safe Noop Guard Candidate

Recorded: `2026-10-26T08:39:00Z`

## Decision

Create a local single-variable treatment over the current cache-safe candidate:

```text
control:   ARC3_NOOP_REPEAT_GUARD=0
treatment: ARC3_NOOP_REPEAT_GUARD=1
```

The current cache-safe candidate remains unchanged and becomes the control for
this attribution branch. No remote kernel was pushed and no scoring slot was
used.

Update `2026-10-26T09:55:00Z`: this branch is promoted as the next enhanced
candidate and frozen in
`research/ARC3_NOOP_GUARD_ENHANCED_FREEZE_20261026.json`. Promotion reflects
the replicated public switch and safe override contract; it is not a local
score claim.

## Why this change

The public scan reports that
`ARC3_NOOP_REPEAT_GUARD=1` added 16 levels on 25 public games and replicated in
the `yongjiehshi/arc3-duck-lab-t06` notebook.

The guard is not a generic no-progress threshold. It:

- records only `(level, full-frame state hash, action signature)` combinations
  observed to produce no gameplay change;
- uses `gameplay_changed=false`, which ignores HUD-border-only changes, but the
  default state identity keeps the full frame (`ARC3_STATE_IDENTITY_BORDER=0`);
- therefore HUD changes make otherwise similar states distinct, which is
  conservative and reduces rather than expands guard coverage;
- applies only from level 2, preserving free exploration on level 1;
- clears records on a level change;
- keeps valid records across death and RESET;
- removes a record if the same action later changes the game;
- allows the model to immediately reissue a blocked action once as an explicit
  override, so a hidden cooldown or animation effect cannot be permanently
  sealed off.

The known animation limitation is why the guard remains overridable rather than
an unconditional hard mask.

## Explicitly disabled

- `ARC3_REPEAT_STATE_GUARD=0`;
- `ARC3_DEATH_REPEAT_GUARD=0`;
- `ARC3_DEATH_LEDGER=0`;
- generic no-progress thresholds;
- context-drain checkpoints;
- prediction grammar;
- fork/retry;
- epistemic and goal-predicate controllers;
- scheduler, concurrency, model, and serving changes.

## Artifacts

- candidate:
  `kaggle_kernels/candidate_duck_agi_boys_cache_safe_noop_guard/`
- kernel:
  `intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard`
- notebook bytes: `654936`;
- notebook SHA-256:
  `fc72ea6eacb4180ee94a1a3492cf69f55eed5c9838a4ed0784f150afff6c1255`;
- metadata SHA-256:
  `20f9c5603cc1ec80208833d6abe19a471c02fb6751a81c25c235cdb1acf14a5e`;
- Stage-0 plan:
  `research/experiments/plans/cache_safe_noop_guard_stage0.json`;
- readiness:
  `research/ARC3_CACHE_SAFE_NOOP_GUARD_READINESS.json`;
- builder:
  `src/build_arc3_cache_safe_noop_guard_candidate.py`;
- validator:
  `src/validate_arc3_cache_safe_noop_guard_candidate.py`.

## Local verification

- candidate and parent differ only in title and profile cells `[0, 30]`;
- after replacing the single guard value `1 -> 0`, the profile cell is exactly
  the parent profile;
- runtime cells are otherwise identical;
- embedded patch contains the exact `NoopRepeatGuard` implementation once;
- behavior test confirms first matching no-op is blocked;
- immediate reissue overrides exactly once;
- third attempt is blocked again;
- successful override clears the record;
- level change clears records;
- mouse action signatures canonicalize across dictionary and display forms;
- no submission call or scoring authorization is present;
- startup preflight is present in both parent and variant;
- Stage-0 gate requires a ready preflight with correct RTX and complete model
  shard graphs for both arms;
- target/draft asset fingerprints must match exactly between matched arms;
- guard `0/1` is an explicit Stage-0 gate parameter;
- the gate parses per-game request logs for `known_noop`, blocked action,
  immediate override, and redirected-action telemetry;
- Stage-0 also requires a ready model server and positive model activity;
- Kaggle Python suite: `506/506`;
- base Python suite: `506/506`;
- static readiness: pass.

## Promotion boundary

This is a local candidate only. A one-pass matched dev comparison requires
explicit user approval after the requested waiting period. The first comparison
is safety and activation, not score promotion:

- both arms must reach the analyzer and issue actions;
- `startup_preflight.json` must report the expected RTX and complete model
  shard counts;
- all ten games must produce valid records;
- no level-1 coverage regression;
- no game may lose two levels;
- overrides may never exceed refusals;
- a successful override must remove the corresponding no-op record.

No model result, remote run, hidden score, or score claim exists.
